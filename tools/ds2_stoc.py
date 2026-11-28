import os, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, printable, G  # noqa
p = os.path.join(G, "DS2DAT0.DAT")
with open(p, "rb") as f:
    f.seek(0x7000); blob = f.read(655360)
open(r"D:\viethoagame\work\ds2_entry618.bin", "wb").write(blob)

def dump(b, base, n, start=0):
    for k in range(start, min(len(b), start + n), 16):
        c = b[k:k + 16]
        print(f"  {base + k:06x}  {c.hex(' '):<48}  {printable(c)}")
print("== start of entry 618"); dump(blob, 0x7000, 0x120)
needle = b"shared\\subtitles\\audio_log_01_01.tox.win"
k = blob.find(needle)
print("\n== around the subtitle name (offset within entry =", hex(k), ")"); dump(blob, 0x7000, 0xA0, start=max(0, k - 0x60) & ~0xF)
# how many names, how are they delimited?
import re
names = [m.group() for m in re.finditer(rb"[ -~]{6,200}\x00", blob)]
print("\nnull-terminated strings:", len(names)); print([n[:60] for n in names[:6]])
