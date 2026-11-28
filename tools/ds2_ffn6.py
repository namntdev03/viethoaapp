import struct
d = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.ffn", "rb").read()
n = struct.unpack_from("<H", d, 10)[0]
pages_off = struct.unpack_from("<I", d, 0x40)[0]
top = struct.unpack_from("<256I", d, 0x44)
print("glyphs", n, "| pages region starts", hex(pages_off), "| file", hex(len(d)))
print("top-level entries (index -> value):", [(hex(i), hex(v)) for i, v in enumerate(top) if v])
rec = lambda i: struct.unpack_from("<6I", d, 0x454 + 24 * i)
print("\nfirst 10 records (6 words):")
for i in range(10):
    w = rec(i)
    print(f"  #{i:3d} cp={w[0] & 0xffff:#06x} adv={w[0] >> 16:3d} | " + " ".join(f"{x:08x}" for x in w[1:]))
# pages: 256 x u32 each, page base = (pages_off - 4) + value
def page(v):
    base = pages_off - 4 + v
    return struct.unpack_from("<256I", d, base)
for hi in (0, 1, 4):
    p = page(top[hi])
    nz = [(lo, p[lo]) for lo in range(256) if p[lo]]
    print(f"\npage U+{hi:02X}xx: {len(nz)} non-zero entries; sample:", [(hex(lo), hex(v)) for lo, v in nz[:8]])
p0 = page(top[0])
print("\nentry for 'A' (0x41):", hex(p0[0x41]), "| 'B':", hex(p0[0x42]), "| space:", hex(p0[0x20]))
# does the value decode to a record index?
vals = sorted({v for hi in range(256) if top[hi] for v in page(top[hi]) if v})
print("distinct nonzero page values:", len(vals), "min", hex(vals[0]), "max", hex(vals[-1]))
cand_index = all(1 <= v <= n for v in vals)
cand_offset = all((v - 0x454) % 24 == 0 for v in vals)
print("values look like 1-based record index:", cand_index, "| like byte offsets into records:", cand_offset)
# verify mapping cp -> record cp
bad = 0
for hi in range(256):
    if not top[hi]: continue
    p = page(top[hi])
    for lo in range(256):
        v = p[lo]
        if not v: continue
        idx = v - 1 if cand_index else (v - 0x454) // 24
        if (rec(idx)[0] & 0xffff) != (hi << 8 | lo): bad += 1
print("page entries whose record codepoint != page codepoint:", bad)
