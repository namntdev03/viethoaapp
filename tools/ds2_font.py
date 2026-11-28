import re, struct, sys
b = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
def pr(x): return "".join(chr(c) if 32 <= c < 127 else "." for c in x)
def dump(off, n):
    for k in range(off, off + n, 16):
        c = b[k:k + 16]; print(f"  {k:06x}  {c.hex(' '):<48}  {pr(c)}")
for name in (b"ishimura_sans_bold.inf", b"eurostileltstdbold32.inf"):
    k = b.find(b"shared\\fonts\\" + name)
    print("\n==", name.decode(), "path at", hex(k))
    dump(max(0, k - 0xA0) & ~0xF, 0x140)
print("\nblock structure of the whole entry: COHS/TADS/kapR tags")
print([(hex(m.start()), m.group().decode()) for m in re.finditer(rb"kapR|TADS", b)][:20])
print("raw TADS data blocks present:", len(re.findall(rb"TADS", b)))
