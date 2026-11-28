import struct
d = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.ffn", "rb").read()
def pr(x): return "".join(chr(c) if 32 <= c < 127 else "." for c in x)
def dump(off, n):
    for k in range(off, min(len(d), off + n), 16):
        c = d[k:k + 16]; print(f"  {k:05x}  {c.hex(' '):<48}  {pr(c)}")
print("len", len(d)); dump(0x40, 0x60)
nz = [i for i in range(0x60, len(d)) if d[i]]
print("first non-zero byte after 0x60 at", hex(nz[0])); dump(nz[0] & ~0xF, 0xA0)
print("\naround 0x2434"); dump(0x2420, 0x60)
print("\nend"); dump(len(d) - 0x60, 0x60)
