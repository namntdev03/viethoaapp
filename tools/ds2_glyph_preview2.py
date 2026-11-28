import sys
sys.path.insert(0, r"D:\viethoagame\tools")
from PIL import Image, ImageDraw, ImageFont
import ds2font
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
ffn = ds2font.Ffn(open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.ffn", "rb").read())
atlas = ds2font.atlas_alpha(open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.tg4d", "rb").read())
mk = ds2font.Maker(ffn, atlas, r"C:\Windows\Fonts\segoeuib.ttf")
lab = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 14)
S = 3
def cell_img(ch):
    if ch in ds2font.TARGETS:
        g = mk.make(ch); w, h, yo, xo = g["img"].width, g["img"].height, g["yoff"], g["xoff"]; im = g["img"]
    else:
        f = mk.rec[ord(ch)]; im = ds2font.crop_cell(atlas, f); yo, xo = f["yoff"], f["xoff"]
    c = Image.new("L", (26, 52), 0); c.paste(im, (max(0, xo + 3), yo)); return c
rows = ["ăĂơƠưƯđĐ", "áàãâÁÀÃÂ", "ảạẳậắặ", "ấầẩẫẤẦẨẪ", "ếềểễệỀỂỄ", "ốồổỗộỐỒỔỖỘ", "ớờởỡợỚỜỞỠỢ", "ứừửữựỨỪỬỮỰ", "ỉĩịỳỷỹỵỲỸ", "ẠẢẸẺẼỈỊỌỎỤỦ"]
W = max(len(r) for r in rows) * 26 + 10
sheet = Image.new("RGB", (W * S, len(rows) * 70 * S), (28, 28, 28)); dr = ImageDraw.Draw(sheet)
for ri, row in enumerate(rows):
    for ci, ch in enumerate(row):
        im = cell_img(ch).convert("RGB").resize((26 * S, 52 * S), Image.NEAREST)
        sheet.paste(im, (ci * 26 * S + 4, ri * 70 * S))
        dr.text((ci * 26 * S + 10, ri * 70 * S + 54 * S), ch, fill=(255, 220, 0), font=lab)
sheet.save(SCR + r"\ds2_vn_preview2.png")
print("saved", sheet.size)
