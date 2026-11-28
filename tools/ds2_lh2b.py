import struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import refpack
b = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
# container: 3slo hdr(12) | COHS len ... | COHS len 'kapR'(len) <refpack>
k = b.find(b"\x10\xfb")
print("refpack header at", hex(k), "bytes:", b[k:k + 6].hex(" "))
raw = refpack.decompress(b[k:])
print("decoded", len(raw), "bytes; magic", raw[:8])
open(r"D:\viethoagame\work\ds2_lh2_en.bin", "wb").write(raw)
# round trip with the literal encoder
rt = refpack.decompress(refpack.compress_literal(raw))
print("literal-encoder round trip ok:", rt == raw, "| encoded size", len(refpack.compress_literal(raw)))
