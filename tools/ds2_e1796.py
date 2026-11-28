import os, sys, re
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, printable, G  # noqa
p = os.path.join(G, "DS2DAT0.DAT")
off, size, h = toc(p)[1796]
print(f"entry 1796: off={off:#x} size={size} hash={h:08x}")
with open(p, "rb") as f:
    f.seek(off); blob = f.read(size)
open(r"D:\viethoagame\work\ds2_entry1796.bin", "wb").write(blob)
def dump(b, n, start=0):
    for k in range(start, min(len(b), start + n), 16):
        c = b[k:k + 16]
        print(f"  {k:06x}  {c.hex(' '):<48}  {printable(c)}")
print("header:"); dump(blob, 0x80)
strs = [m.group().decode("latin1") for m in re.finditer(rb"[ -~]{20,}", blob)]
print("\nlong ASCII runs:", len(strs))
for s in strs[:25]:
    print("  ", s[:150])
k = blob.find(b"Ellie")
print("\naround first 'Ellie' at", hex(k)); dump(blob, 0xC0, start=max(0, k - 0x60) & ~0xF)
