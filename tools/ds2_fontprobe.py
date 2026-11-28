"""Identify which font draws which UI text: in each font make the glyph for 'e' look like another letter."""
import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, ds2font as F
prefix, files = ds2lib.read_container(open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read())
by = {f["path"]: f for f in files}
swap = {"ishimura_sans_bold": "x", "eurostileltstdbold32": "o", "russellsquare32": "z", "drmercer32": "q"}
for stem, other in swap.items():
    f = by[rf"shared\fonts\{stem}.inf"]; ffn = F.Ffn(f["data"])
    src = next(r for r in ffn.recs if (r["w0"] & 0xFFFF) == ord(other))
    for i, r in enumerate(ffn.recs):
        if (r["w0"] & 0xFFFF) == ord("e"):
            new = dict(src); new["w0"] = (src["w0"] & 0xFFFF0000) | ord("e"); ffn.recs[i] = new
    f["data"] = ffn.serialize()
    print(stem, "e ->", other)
c = ds2lib.build_container(prefix, files)
open(r"D:\viethoagame\work\ds2_probe.bin", "wb").write(c); print(len(c))
