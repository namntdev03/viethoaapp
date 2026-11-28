"""Check the letter đ in a built DS2 font container.

A correct đ is one connected shape: the game's d with a bar that runs through the ascender and sticks out on both
sides of it. usage: ds2_check_dstroke.py <fonts container>      exit code 1 when a font fails
"""
import struct
import sys

sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
import ds2font as F
from PIL import Image

FONTS = ["ishimura_sans_bold", "eurostileltstdbold32", "russellsquare32"]


def components(pts):
    left, n = set(pts), 0
    while left:
        n += 1
        stack = [left.pop()]
        while stack:
            x, y = stack.pop()
            for p in ((x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                if p in left:
                    left.remove(p)
                    stack.append(p)
    return n


def main(path):
    _prefix, files = ds2lib.read_container(open(path, "rb").read())
    by = {f["path"]: f["data"] for f in files}
    failed = False
    for stem in FONTS:
        base = "shared\\fonts\\" + stem
        w, h = struct.unpack_from("<HH", by[base + ".tg4h"], 0x20)
        atlas = Image.frombytes("RGBA", (w, h), by[base + ".tg4d"][:w * h], "bcn", 3).getchannel("A")
        rec = {cp: F.Ffn.fields(r) for cp, r in F.Ffn(by[base + ".inf"]).by_cp().items()}

        def ink(ch):
            r = rec[ord(ch)]
            cell = atlas.crop((round(r["x0"]), round(r["y0"]), round(r["x1"]), round(r["y1"])))
            return {(x + r["xoff"], y + r["yoff"]) for y in range(cell.height) for x in range(cell.width)
                    if cell.getpixel((x, y)) > 128}

        d, dd = ink("d"), ink("\u0111")
        top, x_top = rec[ord("d")]["yoff"], rec[ord("a")]["yoff"]
        rows = range(top + 1, x_top - 1)
        cols = {x for x, _ in d}
        stem_cols = sorted(x for x in cols if sum((x, y) in d for y in rows) > len(rows) * 0.6)
        problems = []
        if components(dd) != 1:
            problems.append("%d separate pieces" % components(dd))
        bar = [y for y in rows
               if all((x, y) in dd for x in range(stem_cols[0] - 2, stem_cols[-1] + 2))]
        if not bar:
            problems.append("no bar crossing the ascender")
        if len(d - dd) > len(d) * 0.03:
            problems.append("the d itself changed")
        r = rec[0x111]
        if r["adv"] != round(r["x1"] - r["x0"]):        # field "adv" is the glyph's width; "c" is its advance
            problems.append("width field %d but the picture is %d wide" % (r["adv"], round(r["x1"] - r["x0"])))
        print("%-22s %s" % (stem, "FAIL: " + ", ".join(problems) if problems else "ok (bar rows %s)" % bar))
        failed |= bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
