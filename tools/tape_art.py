"""Reads LCD artwork from SANYALnet ZX Spectrum tapes (MIT): 256x192 background + 72 one-bit segments."""
import numpy as np

def _turbo_blocks(d):
    p = 10
    while p < len(d):
        t = d[p]; p += 1
        if t == 0x10: p += 4 + int.from_bytes(d[p+2:p+4], 'little')
        elif t == 0x11:
            n = int.from_bytes(d[p+15:p+18], 'little'); yield d[p+18:p+18+n]; p += 18 + n
        elif t == 0x32: p += 2 + int.from_bytes(d[p:p+2], 'little')
        elif t in (0x30, 0x21): p += 1 + d[p]
        elif t == 0x20: p += 2
        elif t != 0x22: raise ValueError(f'unknown TZX block {t:#x}')

def _xy(a):
    a -= 0x4000
    return (a & 31) * 8, ((a >> 8) & 7) | ((a >> 2) & 0x38) | ((a >> 5) & 0xc0)

def load(path):
    """-> background[192,256] bool, segments[72,192,256] bool, indexed group*8 + bit*2 + common."""
    mem = list(_turbo_blocks(open(path, 'rb').read()))[2]      # main block, loads at 0x6000
    bits = lambda v: [v >> (7-b) & 1 for b in range(8)]
    bg = np.zeros((192, 256), bool); seg = np.zeros((72, 192, 256), bool)
    for a in range(0x1800):
        x, y = _xy(a + 0x4000); bg[y, x:x+8] = bits(mem[a])
    g = lambda a: mem[a - 0x6000]
    for i in range(72):                                        # pointer table at 0x8800
        p = g(0x8800 + i*2) | g(0x8801 + i*2) << 8
        if not p: continue
        out = seg[(i >> 3) * 8 + (i & 3) * 2 + (i >> 2 & 1)]   # tape order -> LCD pin order
        n = g(p); p += 1
        for _ in range(n):
            x, y0 = _xy(g(p) | g(p+1) << 8); w, h = g(p+2), g(p+3); p += 4
            for y in range(y0, y0 + h):
                for c in range(w):
                    out[y, x+c*8:x+c*8+8] |= np.array(bits(g(p)), bool); p += 2
    return bg, seg
