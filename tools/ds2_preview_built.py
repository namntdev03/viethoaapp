"""Render sample Vietnamese text from a built container exactly the way the game would (records + atlas). usage: container stem out.png [scale]"""
import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, ds2font as F
from ds2_buildfont import atlas_dims
from PIL import Image, ImageDraw
cont, stem, out = sys.argv[1:4]; S = int(sys.argv[4]) if len(sys.argv) > 4 else 2
prefix, files = ds2lib.read_container(open(cont, "rb").read())
by = {f["path"]: f["data"] for f in files}
inf, tg = by[rf"shared\fonts\{stem}.inf"], by[rf"shared\fonts\{stem}.tg4d"]
import struct
hd = by[rf"shared\fonts\{stem}.tg4h"]; w, h = struct.unpack_from("<HH", hd, 0x20)
atlas = Image.frombytes("RGBA", (w, h), tg[:w * h], "bcn", 3).getchannel("A").point(lambda v: v if v >= 12 else 0)
rec = {cp: F.Ffn.fields(r) for cp, r in F.Ffn(inf).by_cp().items()}
lines = ["Chơi đơn  Tiếp tục  Cài đặt  Thoát", "Việt Nam: ấầẩẫậ ếềểễệ ốồổỗộ", "ớờởỡợ ứừửữự ăắằẳẵặ ỉĩị ỳýỷỹỵ", "ĐƠN ẤẦẨẪẬ ẾỀỂỄỆ ỐỒỔỖỘ ỚỜỞỠỢ ỨỪỬỮỰ", "Tôi muốn thấy thật nhiều dấu: Ặ Ẳ Ẵ Ỷ Ỹ Ỵ"]
LH = 64
sheet = Image.new("L", (900, LH * len(lines) + 10), 20)
for li, text in enumerate(lines):
    x = 8
    for ch in text:
        r = rec.get(ord(ch))
        if r is None:
            x += 12; print("missing", ch); continue
        cell = atlas.crop((round(r["x0"]), round(r["y0"]), round(r["x1"]), round(r["y1"])))
        sheet.paste(255, (x + r["xoff"], 6 + li * LH + r["yoff"]), cell)
        x += r["adv"]
sheet = sheet.crop((0, 0, 620, sheet.height)).resize((620 * S, sheet.height * S), Image.NEAREST)
sheet.save(out); print("saved", sheet.size)
