"""Contact sheet of build/e2e screenshots: python tests/sheet.py out.png name..."""
import sys; from PIL import Image; from pathlib import Path
e = Path(__file__).parent.parent/'build/e2e'; n = sys.argv[2:]; c = 3
o = Image.new('RGB', (c*484, -(-len(n)//c)*324))
for i, k in enumerate(n): o.paste(Image.open(e/f'{k}.png').convert('RGB').resize((480, 320), 0), (i % c*484, i//c*324))
o.save(sys.argv[1])
