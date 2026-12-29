"""Builds build/assets.c + build/assets.h from games.json. Usage: python tools/build_assets.py [--preview]"""
import os
from concurrent.futures import ProcessPoolExecutor
import json, re, subprocess, sys, gzip, hashlib, zlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, str(Path(__file__).parent))
import tape_art, figures
ROOT = Path(__file__).resolve().parent.parent; B = ROOT/'build'; B.mkdir(exist_ok=True)
W, H, SS = 240, 160, 4                      # GBA screen, supersampling factor
INK = (26, 28, 32)
# Window of the IM-02 artwork that becomes the GBA screen, unit.png coordinates: exactly the glass, so no strip of the case shows.
UX, UY, UW, UH = 749, 418, 1284, 813
ART = ROOT/'assets/nupogodi'

def svg_segments(svg, box):
    """72 coverage planes at SSx. box = where the SVG canvas lands, GBA pixels (x,y,w,h)."""
    key = hashlib.sha1(svg.read_bytes() + repr((box, SS)).encode() + (ROOT/'tools/render_svg.mjs').read_bytes()).hexdigest()[:12]
    out = B/f'svg_{svg.stem}_{key}.gz'
    if not out.exists():
        subprocess.run(['node', str(ROOT/'tools/render_svg.mjs'), str(svg), str(out), str(W*SS), str(H*SS),
                        *[str(v*SS) for v in box]], check=True)
    return np.frombuffer(gzip.decompress(out.read_bytes()), np.uint8).reshape(72, H*SS, W*SS).copy()

def shrink(a):
    return np.asarray(a, float).reshape(H, SS, W, SS).mean((1, 3))

def smooth(mask, box, k=8, sigma=.5, thr=.42):
    """1-bit pixel art -> smooth outline at SSx on the GBA canvas; box = dest of the 256x160 source area."""
    im = Image.fromarray((mask[:160]*255).astype(np.uint8)).resize((256*k, 160*k), 0).filter(ImageFilter.GaussianBlur(sigma*k))
    x, y, w, h = [v*SS for v in box]
    im = im.transform((W*SS, H*SS), Image.AFFINE, (256*k/w, 0, -x*256*k/w, 0, 160*k/h, -y*160*k/h), Image.BILINEAR)
    return (np.asarray(im) > thr*255).astype(np.uint8)*255

def bbox(a):
    ys, xs = np.nonzero(a > 127)
    return (xs.min(), ys.min(), xs.max()+1, ys.max()+1)

def mame_fit(vec, one):
    """Robust scale and shift between a MAME drawing and the tape one, from the edges of segments present in both."""
    p = [(*(bbox(t*np.uint8(255))), *(v/SS for v in bbox(a))) for a, t in zip(vec, one) if (a > 127).any() and t.any()]; p = np.array(p, float); out = []
    for k in (0, 1):
        t, v = np.r_[p[:, k], p[:, k+2]], np.r_[p[:, k+4], p[:, k+6]]; w = np.ones(len(t), bool)
        for _ in range(8): c = np.polyfit(t[w], v[w], 1); r = abs(np.polyval(c, t)-v); w = r < max(1.2, 2*np.median(r))
        out += list(c)
    return out

def digit_clusters(ref):
    """7-segment digits of the IM-02 glass: the same pins drive the digits of every sibling game."""
    items = []
    for i in range(72):
        if ref[i].max() < 128: continue
        x0, y0, x1, y1 = bbox(ref[i])
        if y1 < .27*H*SS and x0 > .53*W*SS: items.append((x0, x1, i))
    items.sort(); groups = []; right = -99
    for x0, x1, i in items:
        if x0 > right + 1: groups.append([])
        groups[-1].append(i); right = max(right, x1)
    return [g for g in groups if len(g) in (1, 7)]

def fit_digits(seg, ref, groups, area, box):
    """Other firmwares wire digits to other pins: match 7-segment strokes to IM-02 glyphs by position inside the digit."""
    x0, y0, x1, y1 = [(v*box[2+i%2]/(256, 160)[i%2] + box[i%2])*SS for i, v in enumerate(area)]
    items = []
    for i in range(72):
        if seg[i].max() > 127:
            b = bbox(seg[i])
            if b[0] >= x0-2 and b[1] >= y0-2 and b[2] <= x1+2 and b[3] <= y1+2: items.append((b[0], b[2], i))
    items.sort(); cl = []; right = -99
    for a, b, i in items:
        if a > right + 1: cl.append([])
        cl[-1].append(i); right = max(right, b)
    glyph = next(g for g in groups if len(g) == 7); one = next((g for g in groups if len(g) == 1), None); gb = bbox(ref[glyph].max(0))
    def rel(a, b): t = bbox(a); return np.array([((t[0]+t[2])/2-b[0])/(b[2]-b[0]), ((t[1]+t[3])/2-b[1])/(b[3]-b[1])])
    for g in cl:
        b = bbox(seg[g].max(0)); b = (b[0]-2, b[1]-2, b[2]+2, b[3]+2)
        if len(g) == 1 and one and (b[3]-b[1]) > 12*SS: pairs, a = [(g[0], one[0])], bbox(ref[one[0]])
        elif 5 <= len(g) <= 7: a = gb; pairs = [(i, min(glyph, key=lambda j: abs(rel(seg[i], b)-rel(ref[j], gb)).sum())) for i in g]
        else: continue
        if len({j for _, j in pairs}) != len(pairs): continue           # ambiguous: keep the original strokes
        sx, sy = (a[2]-a[0])/(b[2]-b[0]), (a[3]-a[1])/(b[3]-b[1])
        for i, j in pairs:
            seg[i] = np.asarray(Image.fromarray(ref[j]).transform((W*SS, H*SS), Image.AFFINE, (sx, 0, a[0]-b[0]*sx, 0, sy, a[1]-b[1]*sy), Image.BILINEAR))

def unit_crop(img, x, y, sx, sy):
    c = Image.new('RGBA', (2782, 1654), (0, 0, 0, 0)); c.alpha_composite(img.resize((sx, sy), Image.LANCZOS), (x, y))
    return c

def own_unit():
    """Plain casing drawn here, for a build without the MAME artwork: same canvas and same places of the glass, buttons and title."""
    c = Image.new('RGBA', (2782, 1654), (0, 0, 0, 0)); d = ImageDraw.Draw(c); f = lambda s: ImageFont.truetype(FONT, s); dark = (38, 40, 46, 255)
    d.rounded_rectangle((10, 10, 2771, 1643), 90, fill=(30, 40, 78, 255)); d.rounded_rectangle((46, 46, 2735, 1607), 66, fill=(203, 203, 197, 255))
    a = np.asarray(c).astype(float); m = (a[..., 0] == 203) & (a[..., 3] > 0)
    a[..., :3] += (np.random.default_rng(1).normal(0, 5, (1654, 1)) + np.linspace(7, -9, 1654)[:, None])[..., None]*m[..., None]      # brushed metal
    c = Image.fromarray(a.clip(0, 255).astype(np.uint8)); d = ImageDraw.Draw(c)
    d.rounded_rectangle((UX-110, UY-52, UX+UW+110, UY+UH+110), 50, fill=(30, 40, 78, 255)); d.rectangle((UX, UY, UX+UW-1, UY+UH-1), fill=(0, 0, 0, 0))
    d.text((1391, 1478), 'электроника', font=f(120), fill=dark, anchor='mm')
    for x in (334, 2446):
        for y in (1110, 1400): d.ellipse((x-103, y-103, x+103, y+103), fill=(120, 24, 28, 255)); d.ellipse((x-90, y-94, x+90, y+86), fill=(214, 44, 48, 255)); d.ellipse((x-62, y-74, x+34, y+2), fill=(232, 92, 92, 255))
    return c

def unit_art():
    return Image.open(ART/'unit.png').convert('RGBA') if (ART/'unit.png').exists() else own_unit()

def backdrop_im02(src=None):
    src = src or next((f for f in (ROOT/'assets/backdrops/nupogodi.png', ART/'background.png') if f.exists()), None)
    if not src: return plain_reflector()
    unit = unit_art()
    c = unit_crop(Image.open(src).convert('RGBA'), 716, 385, 1351, 881); c.alpha_composite(unit)
    return c.crop((UX, UY, UX+UW, UY+UH)).resize((W*SS, H*SS), Image.LANCZOS).convert('RGB')

def backdrop_tape(bg, box, paint, plain, clip):
    """Un-dithers the 1-bit backdrop into solid shapes and prints them in colour on the IM-02 reflector."""
    k = 8; src = bg.copy(); src[:clip[1]] = src[clip[3]:] = src[:, :clip[0]] = src[:, clip[2]:] = False
    im = Image.fromarray((src[:160]*255).astype(np.uint8)).resize((256*k, 160*k), 0).filter(ImageFilter.GaussianBlur(.95*k))
    x, y, w, h = [v*SS for v in box]
    im = im.transform((W*SS, H*SS), Image.AFFINE, (256*k/w, 0, -x*256*k/w, 0, 160*k/h, -y*160*k/h), Image.BILINEAR)
    mask = np.asarray(im) > 62
    out = np.asarray(plain, float).copy()
    sh = Image.fromarray((mask*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))
    sh = np.roll(np.asarray(sh, float)/255, (6, 4), (0, 1)); out *= (1 - .33*sh)[..., None]
    done = np.zeros_like(mask); rng = np.random.default_rng(2); grain = 1 + rng.normal(0, .035, mask.shape)
    for col, x0, y0, x1, y1 in paint:
        sel = np.zeros_like(mask)
        X = lambda v: int(round((box[0] + v*box[2]/256)*SS)); Y = lambda v: int(round((box[1] + v*box[3]/160)*SS))
        sel[max(0, Y(y0)):Y(y1), max(0, X(x0)):X(x1)] = True; sel &= mask & ~done; done |= sel
        out[sel] = (np.array([int(col[i:i+2], 16) for i in (1, 3, 5)])[None]*grain[sel][:, None])
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))

def backdrop_photo(png, win, plain):
    """Printed inlay restored from photos: RGBA, 4 px per tape pixel, margins 24 and 18 around the 256x160 area."""
    c = Image.open(png).convert('RGBA').transform((W*SS, H*SS), Image.AFFINE, ((win[2]-win[0])*4/(W*SS), 0, (win[0]+24)*4, 0, (win[3]-win[1])*4/(H*SS), (win[1]+18)*4), Image.BICUBIC)
    a = np.asarray(c, float); m = a[..., 3]/255; base = np.asarray(plain, float)
    if m.min() < .99:
        sh = np.asarray(Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), float)/255
        base = base*(1 - .3*np.roll(sh, (6, 4), (0, 1)))[..., None]
    return Image.fromarray((base*(1-m[..., None]) + a[..., :3]*m[..., None]).clip(0, 255).astype(np.uint8))

def plain_reflector():
    """Empty LCD reflector: a clean patch of the IM-02 backdrop + the frame shadow."""
    if (ART/'background.png').exists(): p = Image.open(ART/'background.png').convert('RGB').crop((440, 160, 820, 600))
    else:                                                          # no artwork: grey-green paper with a fine grain
        n = np.random.default_rng(3).normal(0, 2.2, (440, 380, 1)); p = Image.fromarray((np.array([148, 158, 146]) + n).clip(0, 255).astype(np.uint8))
    t = Image.new('RGB', (W*SS, H*SS))
    for j in range(0, H*SS, 440):
        for i in range(0, W*SS, 380):
            q = p.transpose(Image.FLIP_LEFT_RIGHT) if i//380 % 2 else p
            t.paste(q.transpose(Image.FLIP_TOP_BOTTOM) if j//440 % 2 else q, (i, j))
    a = np.asarray(t, float); y = np.arange(H*SS)[:, None]; x = np.arange(W*SS)[None]
    edge = 1 - .38*np.exp(-y/9) - .18*np.exp(-x/7) - .14*np.exp(-(W*SS-1-x)/7)
    return Image.fromarray((a*edge[..., None]).clip(0, 255).astype(np.uint8))

def rgb555(im):
    a = np.asarray(im.convert('RGB')).astype(float)
    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])/16 - .47
    d = np.tile(bayer, (a.shape[0]//4, a.shape[1]//4))[..., None]
    v = (a/255*31 + d*.8 + .5).clip(0, 31).astype(np.uint16)
    return v[..., 0] | v[..., 1] << 5 | v[..., 2] << 10

FONT = next(p for p in ('C:/Windows/Fonts/arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') if Path(p).exists())

def unit_case(case):
    """IM-02 casing redrawn for another model. case: trim = edging colour, buttons = 2 (large, arrows above), labels = [left, right]."""
    unit = unit_art()
    if not case: return unit
    a = np.asarray(unit).astype(np.float32); rgb = a[..., :3]
    if 'trim' in case:                                            # navy plastic -> edging colour, shading kept
        t = np.array([int(case['trim'][i:i+2], 16) for i in (1, 3, 5)], np.float32); lum = rgb.mean(-1)
        k = np.clip((rgb[..., 2] - np.maximum(rgb[..., 0], rgb[..., 1]) - 6)/12, 0, 1)[..., None]
        rgb[:] = rgb*(1-k) + (t*(lum/68)[..., None]).clip(0, 255)*k
    u = Image.fromarray(a.clip(0, 255).astype(np.uint8)); knob = u.crop((224, 1290, 444, 1510))
    face = u.crop((90, 460, 460, 940)); tall = Image.new('RGBA', (370, 960)); tall.paste(face, (0, 0)); tall.paste(face.transpose(Image.FLIP_TOP_BOTTOM), (0, 480))
    def wipe(x, y0, y1):                                          # covers old controls with clean metal
        q = tall.crop((0, 480-(y0-460) % 480, 370, 480-(y0-460) % 480 + y1-y0)) if y1-y0 <= 480 else tall.crop((0, 0, 370, y1-y0))
        tone = np.asarray(u.crop((x+30, 770, x+340, 900)).resize((1, 1), Image.BOX), float) - np.asarray(q.crop((30, 0, 340, 60)).resize((1, 1), Image.BOX), float)
        q = Image.fromarray((np.asarray(q, float) + [*tone.ravel()[:3], 0]).clip(0, 255).astype(np.uint8))
        m = Image.new('L', q.size, 0); ImageDraw.Draw(m).rectangle((12, 12, q.width-12, q.height-12), fill=255)
        u.paste(q, (x, y0), m.filter(ImageFilter.GaussianBlur(5)))
    d = ImageDraw.Draw(u); black = (30, 30, 32, 255)
    if case.get('buttons') == 2:
        wipe(100, 930, 1560); wipe(2308, 930, 1560)
        disc = Image.new('L', (220, 220), 0); ImageDraw.Draw(disc).ellipse((8, 8, 212, 212), fill=255)
        big = knob.resize((284, 284), Image.LANCZOS); disc = disc.resize((284, 284), Image.LANCZOS)
        for x, side in ((296, -1), (2486, 1)):
            u.paste(big, (x-142, 1213-142), disc)
            d.polygon([(x+side*76, 1022), (x-side*68, 984), (x-side*68, 1052)], fill=black)
    if 'labels' in case:
        f = ImageFont.truetype(FONT, 62)
        old = u.copy(); wipe(100, 900, 1130); wipe(2308, 900, 1130)
        for x in (334, 2446):                                     # the wipe also touches the upper buttons: put them back
            m = Image.new('L', u.size, 0); ImageDraw.Draw(m).ellipse((x-103, 1007, x+103, 1213), fill=255); u.paste(old, (0, 0), m)
        for x, t in zip((300, 2486), case['labels']): d.text((x, 940), t, font=f, fill=black, anchor='mm')
    return u

def unit_picture(title, lcd, case=None):
    """Handheld with its title and a live LCD picture, 240x143, for the game menu."""
    unit = unit_case(case); c = Image.new('RGBA', unit.size, (24, 25, 40, 255))
    c.paste(lcd.resize((UW, UH), Image.LANCZOS), (UX, UY)); c.alpha_composite(unit)
    if title:
        d = ImageDraw.Draw(c); d.rectangle((1050, 250, 1735, 344), fill=(203, 203, 197, 255))
        f = ImageFont.truetype(FONT, 88 if len(title) < 13 else 62)
        d.text((1391, 296), title, font=f, fill=(222, 60, 66, 255), anchor='mm')
    return c.resize((240, 143), Image.LANCZOS)

def c_array(name, a, t):
    a = np.asarray(a).ravel(); s = [f'const {t} {name}[{len(a)}] = {{']
    s += [','.join(map(str, a[i:i+24])) + ',' for i in range(0, len(a), 24)]
    return '\n'.join(s) + '\n};\n'

def build_game(job):
    g, ready, prev, ref, digits, plain = job[:6]
    out, table = [], []
    gid = g['id']; h = min(160., 240*1080/g['mame_w']); mame = ROOT/f'assets/mame/{gid}.svg'
    if g.get('svg'):
        seg, back = ref, backdrop_im02(); src = 'vector'
    else:
        bg, one = tape_art.load(ROOT/g['tape']); srch = min(160., 256*1080/g['mame_w'])
        box = (0, (160-h)/2, 240, h*160/srch); back = backdrop_tape(bg, box, g['paint'], plain, g.get('clip', [0, 0, 256, 160]))
        photo = ROOT/g.get('photo', f'assets/backdrops/{gid}.png')
        if photo.exists():                                    # the whole visible window, a little wider than the tape picture
            win = g.get('window', [-4, -3, 260, 163]); ww, wh = win[2]-win[0], win[3]-win[1]
            box = (-win[0]*W/ww, -win[1]*H/wh, 256*W/ww, 160*H/wh); back = backdrop_photo(photo, win, plain)
        if mame.exists():
            mb = (0, (160-h)/2, 240, h)
            if photo.exists():                                # vector position on the unit canvas = tape*k + d, so it lands where the tape figures (and the backdrop) are
                kx, dx, ky, dy = mame_fit(svg_segments(mame, mb), one); sx, sy = box[2]/256/kx, box[3]/160/ky; mb = (box[0]-dx*sx, box[1]+(mb[1]-dy)*sy, 240*sx, h*sy)
            seg = svg_segments(mame, mb); src = 'vector (mame)'
            seg = np.clip(np.arange(256)*(255/max(1, int(seg.max()))), 0, 255).round().astype(np.uint8)[seg]      # MAME draws the ink half transparent; a lit segment here is solid
        else:
            seg = np.stack([smooth(m, box) if m.any() else np.zeros((H*SS, W*SS), np.uint8) for m in one]); src = 'tape'
            if ref is None: pass                                  # no IM-02 glass to borrow digits from
            elif 'digits' in g: fit_digits(seg, ref, digits, g['digits'], box)
            else:
              for grp in [d for d in digits if all(seg[i].any() for i in d)]:                              # crisp digits: IM-02 glyphs fitted to this glass
                  a, b = bbox(ref[grp].max(0)), bbox(seg[grp].max(0)); b = (b[0]-2, b[1]-2, b[2]+2, b[3]+2)
                  sx, sy = (a[2]-a[0])/(b[2]-b[0]), (a[3]-a[1])/(b[3]-b[1])
                  for i in grp:
                      im = Image.fromarray(ref[i]).transform((W*SS, H*SS), Image.AFFINE,
                           (sx, 0, a[0]-b[0]*sx, 0, sy, a[1]-b[1]*sy), Image.BILINEAR); seg[i] = np.asarray(im)
    if g.get('figures'):                                      # clean drawings instead of rough tape segments
        for i, m in getattr(figures, gid)(box, (W, H), SS).items(): seg[i] = m
    for i, (text, x, y) in g.get('labels', {}).items(): seg[int(i)] = figures.label(text, x, y, (W, H), SS)   # same crisp 7-pixel letters in every game
    cov = np.stack([np.round(shrink(s)/255*31) for s in seg]).astype(int)
    tot = cov.sum(0); over = tot > 31                       # overlapping ink may not exceed full black
    cov[:, over] = cov[:, over]*31//tot[over]
    if job[6:]: return cov, back.resize((W, H), Image.BOX)       # approval sheets
    start, px = [0], []
    for s in cov:
        p = np.flatnonzero(s); px += [int(i) | int(s.flat[i]) << 16 for i in p]; start.append(len(px))
    small = back.resize((W, H), Image.BOX)
    def shot(on):
        a = cov[list(on)].sum(0)[..., None]/31; return Image.fromarray((np.asarray(small)*(1-a) + np.array(INK)*a).astype(np.uint8))
    allon = shot(range(72)); up = unit_picture(None if gid == 'nupogodi' and (ART/'unit.png').exists() else g['title'], allon, g.get('case'))
    pic = Image.new('RGB', (240, 160), (24, 25, 40)); pic.paste(up.convert('RGB'), (0, 0))
    if ready: out += [c_array(gid+'_bg', rgb555(small), 'unsigned short'), c_array(gid+'_pic', rgb555(pic), 'unsigned short'),
            c_array(gid+'_start', start, 'unsigned short'), c_array(gid+'_px', px, 'unsigned int')]
    if ready: table.append(f'{{"{gid}",{["red","pins","lr","slalom"].index(g.get("keys", "red"))},fw_{g["firmware"]},{gid}_bg,{gid}_pic,{gid}_start,{gid}_px}}')
    log = (f'{gid}: {src}{"" if ready else " (PREVIEW ONLY, no firmware)"}, {sum(1 for i in range(72) if start[i+1]>start[i])} segments, {len(px)} px, overlap {int(over.sum())}')
    if prev: small.save(B/f'{gid}_bg.png'); allon.save(B/f'{gid}_all.png'); pic.save(B/f'{gid}_pic.png')
    return out, table, log

def main():
    reg = json.loads((ROOT/'games.json').read_text('utf8')); prev = '--preview' in sys.argv
    games = [g for g in reg['games'] if g['enabled'] or '--all' in sys.argv]
    k = 240/UW; ref = digits = None
    if (ART/'lcd.svg').exists(): ref = svg_segments(ART/'lcd.svg', ((756-UX)*k, (418-UY)*160/UH, 1272*k, 813*160/UH)); digits = digit_clusters(ref)
    else: print('assets/nupogodi/lcd.svg not found: IM-02 is skipped, digits of the other games come from the tapes'); games = [g for g in games if not g.get('svg')]
    out = ['// Generated by tools/build_assets.py\n#include "assets.h"\n']; table = []; plain = plain_reflector()
    out.append(c_array('splash_art', rgb555(Image.open(ROOT/'assets/splash/splash.png')), 'unsigned short'))
    fw = {}
    for name, p in reg['firmware'].items():
        f = ROOT/p['file']
        if not f.exists(): print(f"firmware {name}: {p['file']} not found, its games are skipped"); continue
        d = f.read_bytes(); crc = f'{zlib.crc32(d):08x}'
        if len(d) != 0x740 or crc != p['crc']: sys.exit(f"{p['file']}: wrong dump (size {len(d)}, crc {crc}; expected 1856, {p['crc']})")
        fw[name] = d; out.append(c_array('fw_'+name, list(d), 'unsigned char'))
        print('firmware', name, hashlib.sha1(d).hexdigest())
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:       # one game per process, results in list order
        for arrays, row, log in pool.map(build_game, [(g, g['firmware'] in fw, prev, ref, digits, plain) for g in games if prev or g['firmware'] in fw]):
            out += arrays; table += row; print(log)
    if not table: sys.exit('No games to build: put your firmware dumps into roms/, see tools/import_roms.py')
    ink = INK[0] >> 3 | (INK[1] >> 3) << 5 | (INK[2] >> 3) << 10
    out.append('const Game games[GAME_COUNT] = {\n' + ',\n'.join(table) + '\n};\n')
    (B/'assets.c').write_text('\n'.join(out), 'ascii')
    (B/'assets.h').write_text(f'''// Generated by tools/build_assets.py
#pragma once
#define GAME_COUNT {len(table)}
#define INK_COLOR {ink:#x}
typedef struct {{ const char *id; unsigned keys; const unsigned char *rom; const unsigned short *bg, *pic, *start; const unsigned int *px; }} Game;
extern const Game games[GAME_COUNT];
extern const unsigned short splash_art[240*160];
''', 'ascii')
if __name__ == '__main__': main()
