import re, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import refpack
b = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
def pr(x): return "".join(chr(c) if 32 <= c < 127 else "." for c in x)
def dump(d, off, n):
    for k in range(off, min(len(d), off + n), 16):
        c = d[k:k + 16]; print(f"  {k:05x}  {c.hex(' '):<48}  {pr(c)}")
fonts = {}
for name in ("ishimura_sans_bold", "eurostileltstdbold32", "russellsquare32", "drmercer32"):
    m = re.search(re.escape(name.encode()) + rb"\.ffn\x00shared\\fonts\\" + re.escape(name.encode()) + rb"\.inf\x00FFN\x00\x00COHS(....)kapR(....)(\x10\xfb)", b, re.S)
    if not m:
        print(name, ": record not found"); continue
    ln = struct.unpack("<I", m.group(2))[0]
    start = m.start(3)
    d = refpack.decompress(b[start:start + ln])
    fonts[name] = d
    open(rf"D:\viethoagame\work\ds2_{name}.ffn", "wb").write(d)
    print(f"\n== {name}: compressed {ln}, decoded {len(d)}")
    dump(d, 0, 0x80)
