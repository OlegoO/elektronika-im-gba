"""Colour backdrops from your own MAME artwork: python tools/import_backdrop.py <folder with <id>.zip | <id>.zip> ...  Nothing is downloaded.
The place of the scan under the figures comes from the archive's own default.lay, the figures' place on the tape canvas from assets/mame/<id>.svg.
Paper is removed, print texture is flattened to the inks listed here. Result: assets/backdrops/<id>.png. The printed "window" belongs into games.json (the 14 games known here already have it)."""
import io, json, re, sys, zipfile
from pathlib import Path
import cv2, numpy as np
from PIL import Image
import build_assets as b, tape_art
INKS = {'ehockey': [(100, 134, 157), (199, 45, 20), (206, 137, 4)], 'okhota': [(8, 8, 8), (0, 87, 0), (135, 0, 0), (152, 152, 146)],
        'vfutbol': [(60, 62, 66), (31, 123, 31), (203, 54, 52), (205, 192, 38)], 'krybolov': [(5, 5, 8), (16, 108, 31), (20, 58, 126)],
        'biathlon': [(223, 59, 60), (60, 150, 76), (50, 45, 45)], 'kvakazad': [(12, 10, 8), (9, 84, 5), (118, 58, 28)],
        'nochnyev': [(0, 38, 134), (226, 10, 5), (236, 178, 10)], 'morataka': [(4, 44, 138), (234, 184, 2), (74, 6, 4)],
        'atakaast': [(203, 180, 153), (0, 0, 99), (192, 148, 6)], 'ecircus': [(118, 22, 24)], 'auslalom': [(28, 28, 28), (67, 122, 38), (172, 50, 30)],
        'taynyoke': [(101, 99, 102), (153, 38, 42), (48, 89, 142), (33, 123, 39), (211, 143, 44)],
        'vespovar': [(23, 23, 23), (163, 94, 23), (158, 24, 22), (46, 102, 27)], 'rkosmosa': [(16, 13, 13), (74, 91, 102), (112, 50, 55), (72, 40, 50)]}
# Batches were printed in different paints: the shapes come from the scan, these colours from photos of real devices (same order as INKS).
PAINT = {'krybolov': [(122, 66, 42), (26, 118, 88), (44, 100, 150)], 'kvakazad': [(12, 10, 8), (14, 80, 34), (178, 122, 22)],
         'nochnyev': [(14, 44, 130), (214, 86, 26), (236, 186, 30)], 'rkosmosa': [(24, 24, 28), (66, 118, 146), (150, 84, 86), (80, 86, 104)],
         'atakaast': [(203, 180, 153), (32, 22, 34), (186, 152, 24)]}
BLUR = {'rkosmosa': 2.6}                                                # halftone print, scan px
W, H = 1216, 784                                                        # tape (x, y) -> ((x+24)*4, (y+18)*4)

def layout(z):
    """Scan rectangle and figure rectangle in the same units."""
    t = re.sub(r'<!--.*?-->', '', z.read('default.lay').decode('utf8', 'replace'), flags=re.S)
    v = re.search(r'<view name="Background Only \(No Shadow\)">(.*?)</view>', t, re.S)[1]
    box = lambda pat: [float(re.search(pat + r'[^>]*>\s*<bounds ([^/]*)/>', v)[1].split(f'{k}="')[1].split('"')[0]) for k in ('x', 'y', 'width', 'height')]
    return box('ref="BackgroundNS"'), box('<screen')

def convert(path):
    gid = path.stem; z = zipfile.ZipFile(path); blur = BLUR.get(gid, 0)
    g = next(g for g in json.loads((b.ROOT/'games.json').read_text('utf8'))['games'] if g['id'] == gid)
    s = np.asarray(Image.open(io.BytesIO(z.read('BackgroundNS.png'))).convert('RGB')).copy(); sh, sw = s.shape[:2]
    (bx, by, bw, bh), (cx, cy, cw, ch) = layout(z)
    h = min(160., 240*1080/g['mame_w']); _, one = tape_art.load(b.ROOT/g['tape'])
    kx, dx, ky, dy = b.mame_fit(b.svg_segments(b.ROOT/f'assets/mame/{gid}.svg', (0, (160-h)/2, 240, h)), one)
    # backdrop px -> tape -> figure canvas -> layout -> scan px, one axis at a time
    X = lambda p: (cx + ((p/4-24)*kx+dx)/240*cw - bx)*sw/bw
    Y = lambda p: (cy + ((p/4-18)*ky+dy-(160-h)/2)/h*ch - by)*sh/bh
    M = np.float32([[X(1)-X(0), 0, X(0)], [0, Y(1)-Y(0), Y(0)]]); 
    # the glass: from the middle outwards to where the printed frame starts, tape units
    if blur: s = cv2.GaussianBlur(s, (0, 0), blur)
    s = cv2.bilateralFilter(s, 9, 40, 5).astype(np.float32); soft = lambda a, k: cv2.GaussianBlur(a.astype(np.float32), (0, 0), k)
    mid = s[sh//10:-sh//10, sw//10:-sw//10].reshape(-1, 3); q = (mid//12).astype(int); n = q@[1, 64, 4096]
    v, c = np.unique(n, return_counts=True); paper = np.median(mid[n == v[c.argmax()]], 0)                    # the commonest tone in the middle
    d = np.linalg.norm(s-paper, axis=-1)
    t = lambda v, F: (v-F(0))/(F(1)-F(0))/4                                     # scan px -> tape: the glass with a hair of its printed frame
    win = [round(float(v), 1) for v in (t(24, X)-24, t(26, Y)-18, t(sw-24, X)-24, t(sh-26, Y)-18)]
    win = [max(win[0], -10), max(win[1], -8), min(win[2], 266), min(win[3], 168)]; print(gid, 'window', win)     # a wider one makes the figures too small
    # every shade is paper mixed with one ink: find which one and how much of it (shades of an edge stay on the line paper -> ink)
    pal = np.float32(INKS[gid]); e = pal-paper; t = np.clip(((s-paper)@e.T)/(e*e).sum(1), 0, 1.1)
    miss = np.linalg.norm((s-paper)[:, :, None]-t[..., None]*e, axis=-1) + 14*(1-np.minimum(t, 1)); near = miss.argmin(-1)
    ink = np.take_along_axis(t, near[..., None], -1)[..., 0]*(d > 14)
    vote = np.stack([soft((near == i)*ink, 1.6) for i in range(len(pal))]); flat = np.float32(PAINT.get(gid, INKS[gid]))[vote.argmax(0)]
    warp = lambda a, f: cv2.warpAffine(a, M, (W, H), flags=f | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    a = np.clip((warp(soft(ink, .8), cv2.INTER_CUBIC)-.35)/.3, 0, 1)
    out = b.ROOT/f'assets/backdrops/{gid}.png'; out.parent.mkdir(exist_ok=True)
    Image.fromarray(np.dstack([warp(flat.astype(np.float32), cv2.INTER_NEAREST), a*255]).round().clip(0, 255).astype(np.uint8), 'RGBA').save(out)
def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    for a in map(Path, sys.argv[1:]):
        for p in sorted(a.glob('*.zip')) if a.is_dir() else [a]:
            if p.stem not in INKS: print('skipped, no inks for', p.name); continue
            if not (b.ROOT/f'assets/mame/{p.stem}.svg').exists(): print(f'{p.stem}: import {p.stem}.svg first, see tools/import_roms.py'); continue
            convert(p)
if __name__ == '__main__': main()
