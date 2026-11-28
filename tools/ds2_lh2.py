import re, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import printable  # noqa
b = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
print("size", len(b), "last nonzero byte at", max(i for i, x in enumerate(b) if x), hex(max(i for i, x in enumerate(b) if x)))
# chunk walk: tag(4) + len(4) starting at 0x0c
tags = [(m.start(), m.group().decode()) for m in re.finditer(rb"(COHS|TADS|RDHS|TOB[0-9A-Z]?|DNE[A-Z]?|[A-Z]{4})(?=[\x00-\xff]{4})", b[:0x400]) if re.fullmatch(rb"[A-Z]{3,4}\d?", m.group())]
print("tag-like tokens in first 0x400:", [(hex(o), t) for o, t in tags][:30])
def dump(off, n):
    for k in range(off, off + n, 16):
        c = b[k:k + 16]; print(f"  {k:06x}  {c.hex(' '):<48}  {printable(c)}")
print("\nregion 0x80..0x200"); dump(0x80, 0x180)
# first string start
first = b.find(b"DETONATOR GUN")
print("\nfirst string 'DETONATOR GUN' at", hex(first)); dump(first - 0x80, 0xC0)
