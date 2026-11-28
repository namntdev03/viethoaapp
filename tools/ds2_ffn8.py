import struct
from PIL import Image, ImageDraw
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
d = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.ffn", "rb").read()
tex = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.tg4d", "rb").read()
atlas = Image.frombytes("RGBA", (512, 512), tex[:512 * 512], "bcn", 3).getchannel("A")
n = 340
def rec(i):
    w = struct.unpack_from("<6I", d, 0x454 + 24 * i)
    return dict(cp=w[0] & 0xffff, adv=w[0] >> 16, h=w[1] & 0xffff, c=w[1] >> 16, xoff=struct.unpack("<h", struct.pack("<H", w[2] & 0xffff))[0],
                yoff=struct.unpack("<h", struct.pack("<H", w[2] >> 16))[0], x0=w[3] & 0xffff, y0=w[3] >> 16, x1=w[4] & 0xffff, y1=w[4] >> 16, w5=w[5])
R = [rec(i) for i in range(n)]
bycp = {r["cp"]: r for r in R}
print("fields: cp adv h c xoff yoff | x0 y0 x1 y1 (px) w5")
for ch in "AaÁáÂâÃãOÔgyÀ":
    r = bycp[ord(ch)]
    print(f"{ch} {r['cp']:#06x} adv={r['adv']:2d} h={r['h']:2d} c={r['c']} xoff={r['xoff']:2d} yoff={r['yoff']:2d} | {r['x0']/16:6.2f} {r['y0']/16:6.2f} {r['x1']/16:6.2f} {r['y1']/16:6.2f} w5={r['w5']}")
sheet = Image.new("RGB", (14 * 44, 120), (40, 40, 40)); dr = ImageDraw.Draw(sheet)
for k, ch in enumerate("AaÁáÂâÃãOÔgyÀ"):
    r = bycp[ord(ch)]
    x0, y0, x1, y1 = round(r["x0"] / 16), round(r["y0"] / 16), round(r["x1"] / 16), round(r["y1"] / 16)
    crop = atlas.crop((x0, y0, x1, y1)).convert("RGB")
    sheet.paste(crop, (k * 44 + 2, 2)); dr.text((k * 44 + 4, 100), ch, fill=(255, 255, 0))
sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST); sheet.save(SCR + r"\ds2_contact2.png")
# all rects inside the atlas and non-overlapping?
maxy = max(r["y1"] for r in R) / 16; maxx = max(r["x1"] for r in R) / 16
print("max rect y1 =", maxy, "| max x1 =", maxx, "| records:", len(R))
print("header metrics:", [struct.unpack_from('<I', d, o)[0] for o in (0x14, 0x18, 0x1c)])
print("distinct 'c' values:", sorted({r['c'] for r in R}), "| distinct w5:", sorted({r['w5'] for r in R}))
