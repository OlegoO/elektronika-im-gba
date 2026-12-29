"""Imports your own firmware dumps: python tools/import_roms.py <file.bin | set.zip | folder> ...
Dumps are recognised by CRC32 whatever their name; LCD artwork (<id>.svg) found next to them is taken too, nupogodi.svg becomes assets/nupogodi/lcd.svg. Nothing is downloaded."""
import json, sys, zipfile, zlib
from pathlib import Path
sys.stdout.reconfigure(encoding='utf8')
ROOT = Path(__file__).resolve().parent.parent
reg = json.loads((ROOT/'games.json').read_text('utf8'))
by_crc = {p['crc']: p['file'] for p in reg['firmware'].values()}; ids = {g['id'] for g in reg['games'] if 'tape' in g}

def files(p):
    if p.is_dir():
        for q in sorted(p.rglob('*')):
            if q.is_file() and q.suffix.lower() in ('.zip', '.bin', '.svg', ''): yield from files(q)
    elif p.suffix.lower() == '.zip':
        try:
            with zipfile.ZipFile(p) as z:
                for i in z.infolist():
                    if i.file_size <= 4 << 20: yield Path(i.filename).name, z.read(i)
        except zipfile.BadZipFile: print('skipped, not a zip:', p)
    elif p.stat().st_size <= 4 << 20: yield p.name, p.read_bytes()

if len(sys.argv) < 2: sys.exit(__doc__)
found = 0
for a in sys.argv[1:]:
    for name, d in files(Path(a)):
        crc = f'{zlib.crc32(d):08x}'; stem = Path(name).stem.lower()
        if len(d) == 0x740 and crc in by_crc: dst = ROOT/by_crc[crc]
        elif name.lower().endswith('.svg') and stem in ids: dst = ROOT/f'assets/mame/{stem}.svg'
        elif name.lower() == 'nupogodi.svg': dst = ROOT/'assets/nupogodi/lcd.svg'
        else: continue
        dst.parent.mkdir(parents=True, exist_ok=True); dst.write_bytes(d); found += 1; print(f'{name} -> {dst.relative_to(ROOT)}')
print(f'imported: {found}')
for g in reg['games']:
    f = reg['firmware'][g['firmware']]
    if not (ROOT/f['file']).exists(): print(f"missing: {g['model']} {g['title']} - {f['file']}, crc32 {f['crc']}")
