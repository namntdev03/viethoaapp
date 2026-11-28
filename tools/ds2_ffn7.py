import struct
from PIL import Image, ImageDraw
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
d = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.ffn", "rb").read()
tex = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.tg4d", "rb").read()
atlas = Image.frombytes("RGBA", (512, 512), tex[:512 * 512], "bcn", 3).getchannel("A")
n = 340
recs = [struct.unpack_from("<6I", d, 0x454 + 24 * i) for i in range(n)]
print(" idx  cp    adv | w1lo w1hi | w2lo w2hi |  w3  | w4lo w4hi")
for i in list(range(0, 14)) + list(range(26, 32)):
    w = recs[i]
    print(f"{i:4d} {w[0]&0xffff:#06x} {w[0]>>16:3d} | {w[1]&0xffff:4d} {w[1]>>16:4d} | {w[2]&0xffff:5d} {w[2]>>16:4d} | {w[3]:5d} | {w[4]&0xffff:5d} {w[4]>>16:4d}")
# contact sheet: crop each of the first 24 glyphs under hypothesis  x=w3/16, y=(w4lo)/16, size = 21 x 46
tiles = []
for i in range(24):
    w = recs[i]
    x, y = w[3] // 16, (w[4] & 0xffff) // 16
    crop = atlas.crop((x, y, x + 24, y + 46)).convert("RGB")
    tiles.append((chr(w[0] & 0xffff), (x, y), crop))
sheet = Image.new("RGB", (24 * 30, 60 + 56), (40, 40, 40))
dr = ImageDraw.Draw(sheet)
for k, (ch, pos, crop) in enumerate(tiles):
    sheet.paste(crop, (k * 30, 4))
    dr.text((k * 30 + 4, 56), ch, fill=(255, 255, 0))
sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST)
sheet.save(SCR + r"\ds2_contact1.png")
print("saved contact sheet")
