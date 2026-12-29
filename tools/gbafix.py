"""Fills the GBA cartridge header (boot logo, title, code, checksum) and pads the ROM. python gbafix.py rom.gba TITLE CODE"""
import sys
LOGO = bytes.fromhex('24FFAE51699AA2213D84820A84E409AD11248B98C0817F21A352BE199309CE2010464A4AF82731EC58C7E83382E3CEBF85F4DF94CE4B09C194568AC01372A7FC9F844D73A3CA9A615897A327FC039876231DC7610304AE56BF38840040A70EFDFF52FE036F9530F197FBC08560D68025A963BE03014E38E2F9A234FFBB3E0344780090CB88113A9465C07C6387F03CAFD625E48B380AAC7221D4F807')
assert len(LOGO) == 156
p, title, code = sys.argv[1:4]; d = bytearray(open(p, 'rb').read())
d[4:160] = LOGO; d[160:172] = title.encode().ljust(12, b'\0')[:12]; d[172:176] = code.encode(); d[176:178] = b'01'; d[178] = 0x96
d[179:192] = bytes(13); d[189] = (-(sum(d[160:189]) + 0x19)) & 255
while len(d) % 1024: d.append(255)
open(p, 'wb').write(d); print(p, len(d), 'bytes')
