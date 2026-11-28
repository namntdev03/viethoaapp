import struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
h = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.tg4h", "rb").read()
def pr(x): return "".join(chr(c) if 32 <= c < 127 else "." for c in x)
for k in range(0, len(h), 16):
    print(f"  {k:04x}  {h[k:k+16].hex(' '):<48}  {pr(h[k:k+16])}")
words = struct.unpack_from(f"<{len(h)//4}I", h, 0)
print([hex(w) for w in words])
