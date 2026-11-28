import struct
d = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.ffn", "rb").read()
n = 340
rec_cp = [struct.unpack_from("<I", d, 0x454 + 24 * i)[0] & 0xffff for i in range(n)]
pages_off = struct.unpack_from("<I", d, 0x40)[0]
print("pages_off", hex(pages_off), "file", hex(len(d)), "tail bytes", len(d) - pages_off)
nz = [(o, struct.unpack_from("<I", d, o)[0]) for o in range(pages_off, len(d), 4) if struct.unpack_from("<I", d, o)[0]]
print("non-zero words after 0x2434:", len(nz), "first:", [(hex(o), hex(v)) for o, v in nz[:12]])
# the tail may be a different structure; also look at the first-level values again: maybe they index words from 0x44
top = struct.unpack_from("<256I", d, 0x44)
for base_name, base in (("0x40", 0x40), ("0x44", 0x44), ("0x440", 0x440), ("0x444", 0x444), ("pages_off", pages_off), ("pages_off-4", pages_off - 4)):
    hits = 0; tested = 0
    for hi in (0, 1, 4):
        if not top[hi]: continue
        p = base + top[hi]
        if p + 1024 > len(d): continue
        words = struct.unpack_from("<256I", d, p)
        tested += 1; hits += sum(1 for w in words if w)
    print(f"  base {base_name}: non-zero entries in pages 0,1,4 = {hits} (tested {tested})")
# find a plausible per-codepoint table: search for the word that equals the offset/index of the 'A' record
ia = rec_cp.index(0x41)
cands = {"index": ia, "index+1": ia + 1, "offset": 0x454 + 24 * ia, "offset-0x44": 0x454 + 24 * ia - 0x44, "offset-0x440": 0x454 + 24 * ia - 0x440}
for name, val in cands.items():
    pos = [hex(o) for o in range(0x44, len(d) - 3, 4) if struct.unpack_from("<I", d, o)[0] == val]
    print(f"  value for 'A' as {name} ({val:#x}) found at:", pos[:6])
