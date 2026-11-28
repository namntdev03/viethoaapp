import os, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, printable, G  # noqa
p = os.path.join(G, "DS2DAT0.DAT")
ents = toc(p)
def dump(i, n=160):
    off, size, h = ents[i]
    with open(p, "rb") as f:
        f.seek(off); d = f.read(n)
    print(f"\n[{i}] off={off:#x} size={size} hash={h:08x}")
    for k in range(0, len(d), 16):
        c = d[k:k + 16]
        print(f"  {k:04x}  {c.hex(' '):<48}  {printable(c)}")
for i in (9, 1, 7):
    dump(i)
# end of an entry: does the block end with zero padding?
off, size, h = ents[9]
with open(p, "rb") as f:
    f.seek(off + size - 48); print("\ntail of entry 9:", f.read(48).hex(" "))
