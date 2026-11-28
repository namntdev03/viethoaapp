import re, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
raw = open(r"D:\viethoagame\work\ds2_lh2_en.bin", "rb").read()
def pr(b): return "".join(chr(x) if 32 <= x < 127 else "." for x in b)
def dump(off, n):
    for k in range(off, off + n, 16):
        c = raw[k:k + 16]; print(f"  {k:06x}  {c.hex(' '):<48}  {pr(c)}")
print("header"); dump(0, 0x70)
first = raw.find(b"DETONATOR GUN")
print("\nfirst known string at", hex(first)); dump(first - 0x60, 0xA0)
# strings = NUL separated UTF-8 runs in the pool
pool_start = None
for m in re.finditer(rb"[\x20-\x7e\xc2-\xf4][\x20-\x7e\x80-\xbf\n]{5,}\x00", raw):
    pool_start = m.start(); break
print("\nfirst text-like run at", hex(pool_start))
