"""Clean vector LCD figures that replace rough tape segments. NAME(box, size, ss) -> {segment: 0..255 mask}; shapes are in tape pixels, labels in GBA pixels."""
import math
import numpy as np
from PIL import Image, ImageDraw
# Letters of the real LCD (vector outline from assets/nupogodi/lcd.svg, same type on all photos), hinted to whole pixels: 2-pixel stems, taller last sign
FONT = {
    'И': '##..## ##..## ##.### ##.### ###.## ###.## ##..## ##..##', 'Г': '#### ##.. ##.. ##.. ##.. ##.. ##.. ##..',
    'Р': '####. ##.## ##.## ##.## ####. ##... ##... ##...', 'А': '..##.. .####. .#..#. .#..#. ##..## ###### ##..## ##..##',
    '=А': '..###.. ..###.. .##.##. .##.##. .##.##. ##...## ####### ##...## ##...##', '=Б': '######  ##.... ##.... #####. ##..## ##..## ##..## ##..## #####.',
    '=1': '..## .### #### ..## ..## ..## ..## ..## ..##', '=2': '.####. ##..## ....## ....## ...##. ..##.. .##... ##.... ######'}

class Glass:
    def __init__(s, box, size, ss): s.b, s.ss, s.z = box, ss, 4; s.im = Image.new('L', (size[0]*ss*4, size[1]*ss*4)); s.d = ImageDraw.Draw(s.im); s.k = ss*4*box[2]/256
    def at(s, p): return [((s.b[0]+x*s.b[2]/256)*s.ss*s.z, (s.b[1]+y*s.b[3]/160)*s.ss*s.z) for x, y in p]
    def fill(s, p, v=255): s.d.polygon(s.at(p), fill=v)
    def line(s, p, w, v=255):
        q, r = s.at(p), w*s.k/2; s.d.line(q, fill=v, width=max(1, round(2*r)))
        for x, y in q: s.d.ellipse((x-r, y-r, x+r, y+r), fill=v)
    def mask(s): return np.asarray(s.im.resize((s.im.width//s.z, s.im.height//s.z), Image.BOX))

def label(text, x, y, size, ss):                                 # pixel-exact, y = top of the 9-pixel line, last sign is the tall one
    a = np.zeros((size[1], size[0]), np.uint8); *word, last = text.replace(' ', '')
    for n, c in enumerate(word+['='+last]):
        g = np.array([[(v == '#')*255 for v in r] for r in FONT[c].split()], np.uint8); x += 2 if word and n == len(word) else 0
        a[y+9-len(g):y+9, x:x+g.shape[1]] = g; x += g.shape[1]+1
    return a.repeat(ss, 0).repeat(ss, 1)

def okhota(box, size, ss):
    def arm(turn, sx, sy, mirror):                               # drawn for the raised right arm, shoulder at (155.5, 95)
        c, n = math.cos(turn), math.sin(turn); g = Glass(box, size, ss)
        def T(p):
            o = [(sx+(x-155.5)*c-(y-95)*n, sy+(x-155.5)*n+(y-95)*c) for x, y in p]; return [(258.7-x, y-1) for x, y in o] if mirror else o
        g.fill(T([(153.2, 93.6), (158.6, 90.4), (165.5, 86.6), (167.6, 84.6), (171, 87.6), (167.8, 91), (157.4, 97.4), (153.2, 98.4)]))   # sleeve
        g.line(T([(158.6, 90.6), (160, 87.4), (165, 84), (169, 79.8)]), 1.1); g.line(T([(170.6, 87.8), (173.4, 84.2), (174, 81)]), 1.1)
        ring = [(173.6+3.5*math.cos(t/24*math.tau), 78+3.5*math.sin(t/24*math.tau)) for t in range(25)]; g.line(T(ring), 1.1)
        g.line(T([(170.2, 81.6), (175.6, 76.2)]), 2.2)                                                                            # stock in the hand
        (x, y), = g.at(T([(175.7, 75.9)])); x, y = round(x/ss/4), round(y/ss/4); m = -1 if mirror else 1                         # two barrels: three walls, whole GBA pixels
        far, off = ((13, -13), ((-2, -2), (-1, 0), (1, 1))) if not turn else ((17, -6), ((-1, -2), (0, 0), (1, 2)))
        px = Image.new('L', size); d = ImageDraw.Draw(px); ends = [(x+m*(a+far[0]), y+b+far[1]) for a, b in off]
        for (a, b), e in zip(off, ends): d.line([(x+m*a, y+b), e], fill=255)
        d.line([ends[0], ends[2]], fill=255); return np.maximum(g.mask(), np.asarray(px).repeat(ss, 0).repeat(ss, 1))
    up, low = (0, 154, 96), (math.radians(25), 154, 102)
    return {15: arm(*up, False), 11: arm(*up, True), 14: arm(*low, False), 8: arm(*low, True), 20: label('ИГРА 1', 44, 144, size, ss), 3: label('ИГРА 2', 166, 144, size, ss)}
