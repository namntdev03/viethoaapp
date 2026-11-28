import struct
d = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.ffn", "rb").read()
hdr = struct.unpack_from("<16I", d, 0)
print("header words:", [hex(x) for x in hdr])
print("name:", d[0x20:0x40].split(b"\0")[0])
# 0x40: u32 = 0x2434; then 4-byte entries
words = struct.unpack_from(f"<{len(d)//4}I", d, 0)
nz = [(i * 4, w) for i, w in enumerate(words) if w and i * 4 >= 0x40]
print("non-zero words:", len(nz))
print("first 40:", [(hex(o), hex(w)) for o, w in nz[:40]])
# distribution of values < 0x2000 (candidate page offsets) vs larger
small = [(o, w) for o, w in nz if w < 0x10000]
print("small values (candidate offsets/indices):", len(small), "of", len(nz))
# where do non-zero words live (histogram by 0x400-byte block)
import collections
blocks = collections.Counter(o // 0x400 for o, _ in nz)
print("non-zero words per 1KB block (first 40 blocks):", sorted(blocks.items())[:40])
