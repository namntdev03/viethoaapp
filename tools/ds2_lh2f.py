import struct, sys
b = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
def pr(x): return "".join(chr(c) if 32 <= c < 127 else "." for c in x)
def dump(off, n):
    for k in range(off, off + n, 16):
        c = b[k:k + 16]; print(f"  {k:06x}  {c.hex(' '):<48}  {pr(c)}")
print("around 0x20000"); dump(0x1fff0, 0x60)
print("COHS len at 0x20000:", struct.unpack_from('<I', b, 0x20004)[0], " TADS len at 0x20008:", struct.unpack_from('<I', b, 0x2000c)[0])
last = max(i for i, x in enumerate(b) if x)
print("last nonzero", hex(last), "payload from 0x20010 to there =", last - 0x20010 + 1)
# does the text continue literally (UTF-8 strings) after 0x20010?
import re
runs = [m.group().decode("utf-8", "replace") for m in re.finditer(rb"[ -~\xe2\x80\xa6]{25,}", b[0x20010:])]
print("ASCII runs after 0x20010:", len(runs), runs[:3])
