"""usage: container stem out.png scale "line1" "line2" ..."""
import sys, struct
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, ds2font as F
from PIL import Image
cont, stem, out, S = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); lines = sys.argv[5:]
prefix, files = ds2lib.read_container(open(cont, "rb").read())
by = {f["path"]: f["data"] for f in files}
inf, tg, hd = by[rf"shared\fonts\{stem}.inf"], by[rf"shared\fonts\{stem}.tg4d"], by[rf"shared\fonts\{stem}.tg4h"]
w, h = struct.unpack_from("<HH", hd, 0x20)
atlas = Image.frombytes("RGBA", (w, h), tg[:w * h], "bcn", 3).getchannel("A").point(lambda v: v if v >= 12 else 0)
rec = {cp: F.Ffn.fields(r) for cp, r in F.Ffn(inf).by_cp().items()}
LH = 64; W = max(sum(rec[ord(c)]["adv"] if ord(c) in rec else 10 for c in l) for l in lines) + 40
sheet = Image.new("L", (W, LH * len(lines) + 10), 20)
for li, text in enumerate(lines):
    x = 10
    for ch in text:
        r = rec.get(ord(ch))
        if r is None: x += 10; continue
        cell = atlas.crop((round(r["x0"]), round(r["y0"]), round(r["x1"]), round(r["y1"])))
        sheet.paste(255, (x + r["xoff"], 6 + li * LH + r["yoff"]), cell); x += r["adv"] + (0 if ch != " " else 6)
sheet.resize((sheet.width * S, sheet.height * S), Image.NEAREST).save(out); print("saved")
