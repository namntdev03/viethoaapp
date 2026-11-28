import sys
sys.path.insert(0, r"D:\viethoagame\tools")
from PIL import Image, ImageDraw
import ds2font
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
ffn = ds2font.Ffn(open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.ffn", "rb").read())
atlas = ds2font.atlas_alpha(open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.tg4d", "rb").read())
mk = ds2font.Maker(ffn, atlas, r"C:\Windows\Fonts\segoeuib.ttf")
print("scale lower/cap:", round(mk.sx_low, 1), round(mk.sx_cap, 1))
glyphs = {}
for T in ds2font.TARGETS:
    glyphs[T] = mk.make(T)
tops = [g["yoff"] for g in glyphs.values()]; bots = [g["yoff"] + g["img"].height for g in glyphs.values()]
print("glyphs:", len(glyphs), "| yoff range", min(tops), "..", max(tops), "| bottom range", min(bots), "..", max(bots), "| widths", min(g['img'].width for g in glyphs.values()), "..", max(g['img'].width for g in glyphs.values()))
over = [T for T, g in glyphs.items() if g["yoff"] < 0]
print("glyphs whose marks rise above the line top (yoff<0):", len(over), "".join(over))
pos, bottom = ds2font.pack([(T, g["img"]) for T, g in glyphs.items()])
print("packed bottom edge:", bottom, "(atlas 512)")
# contact sheet: the game's own accented letters next to ours, same scale
sheet = Image.new("L", (1800, 330), 30); dr = ImageDraw.Draw(sheet)
x = 4
for T in ds2font.TARGETS[:68]:
    g = glyphs[T]
    cell = Image.new("L", (g["img"].width, 70), 0)
    cell.paste(g["img"], (0, g["yoff"] + 21))
    sheet.paste(cell, (x, 4)); x += g["img"].width + 6
    if x > 1760: break
sheet = sheet.resize((sheet.width, sheet.height))
sheet.save(SCR + r"\ds2_vn_preview.png")
print("saved preview")
