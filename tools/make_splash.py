"""Start-up picture, 240x160: arts/cover.png (3:2) + title -> assets/splash/splash.png. Run by hand after changing the art.
The line on the red foot is drawn by the game, see splash_line in gen_strings.py."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont
root = Path(__file__).resolve().parent.parent; out = root/'assets/splash'; out.mkdir(parents=True, exist_ok=True)
K = 4; CREAM, NAVY, RED = (255, 240, 208), (16, 24, 60), (222, 42, 36)      # K = supersampling
font = lambda s: ImageFont.truetype('C:/Windows/Fonts/arialbi.ttf', int(s*K))
im = Image.open(root/'arts/cover.png').convert('RGB').resize((240*K, 160*K), Image.LANCZOS); d = ImageDraw.Draw(im)
a1, a2 = 'Настоящая', '«Электроника»'; f1, f2 = font(13), font(17); w1, w2 = d.textlength(a1, f1), d.textlength(a2, f2); x = (240*K - w1 - w2 - 9*K)/2
d.polygon([x+w1+4*K, 2*K, x+w1+w2+15*K, 2*K, x+w1+w2+10*K, 20*K, x+w1-1*K, 20*K], fill=RED)
d.text((x, 17*K), a1, font=f1, fill=CREAM, anchor='ls', stroke_width=K, stroke_fill=NAVY); d.text((x+w1+7*K, 17*K), a2, font=f2, fill=CREAM, anchor='ls', stroke_width=K, stroke_fill=NAVY)
im = im.resize((240, 160), Image.LANCZOS).filter(ImageFilter.UnsharpMask(.6, 60, 0)); d = ImageDraw.Draw(im)
d.rectangle([0, 146, 239, 159], fill=(206, 34, 30)); d.line([0, 146, 239, 146], fill=CREAM)      # a slightly higher foot, so the line of text fits
im.save(out/'splash.png')
