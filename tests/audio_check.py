"""Bit-exact audio test: resumes the GBA processor state on the JS reference core and compares the R1 pin with captured PCM."""
import subprocess, sys, wave
from collections import Counter
from pathlib import Path
import numpy as np
R = Path(__file__).parent.parent; E = R/'build/e2e'
js = """const S=require('./tests/reference_sm5a.cjs'),fs=require('fs');const c=new S(fs.readFileSync('roms/im-02.bin'));
const b=fs.readFileSync('build/e2e/state.bin');const w=i=>b.readUInt32LE(i*4);
['pc','stack','op','previousOp','param','acc','bl','bm','carry','mx','bp','r','cb','div','gamma','wait','ticks','keys'].forEach((n,i)=>c[n]=w(i));c.keys&=255;
c.skip=!!w(18);c.halt=!!w(19);c.subroutine=!!w(20);c.ram.set(b.subarray(88,216));c.o.set(b.subarray(216,225));c.ox.set(b.subarray(225,234));c.decay.set(b.subarray(234,306));
const n=32768*32,a=new Float32Array(n);c.run(n,a);fs.writeFileSync('build/ref_r1.bin',Buffer.from(Array.from(a,x=>x>0?1:0)));"""
subprocess.run(['node', '-e', js], cwd=R, check=True)
ref = np.fromfile(R/'build/ref_r1.bin', np.uint8).astype(int); pcm = np.fromfile(E/'audio.pcm', np.int8).astype(int)
ref = np.r_[np.full(2048, ref[0]), ref]          # capture may also start a few blocks before the dump
d = np.diff(pcm); up, dn = d > 60, d < -60; rd = np.diff(ref); best = None
for off in range(0, 6144, 512):                     # capture may start a few blocks after the state dump
    n = min(len(d), len(rd) - off); bad = int(((rd[off:off+n] == 1) != up[:n]).sum() + ((rd[off:off+n] == -1) != dn[:n]).sum())
    if best is None or bad < best[0]: best = (bad, off, n)
bad, off, n = best; w = Counter(np.diff(np.flatnonzero(up | dn)).tolist())
print(f'{n} samples ({n/32768:.1f} s), {int((up|dn).sum())} edges, mismatching edges: {bad}, offset {off-2048}')
print('tones, Hz:', sorted({round(16384/k) for k, v in w.items() if v > 20 and k < 200}))
with wave.open(str(E/'audio.wav'), 'wb') as f: f.setnchannels(1); f.setsampwidth(1); f.setframerate(32768); f.writeframes((pcm+128).astype(np.uint8).tobytes())
ok = bad == 0 and (up | dn).sum() > 500
print('AUDIO OK' if ok else 'AUDIO DIFFERS'); sys.exit(not ok)
