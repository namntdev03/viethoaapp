"""Test B: same strings, but the container is re-packed by our own writer (ds2lib)."""
import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
raw = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
prefix, files = ds2lib.read_container(raw)
container = ds2lib.build_container(prefix, files)
p2, f2 = ds2lib.read_container(container)
assert f2[0]["data"] == files[0]["data"]
open(r"D:\viethoagame\work\ds2_b_container.bin", "wb").write(container)
print("container B:", len(container), "bytes (original", len(raw), ")", "| same size:", len(container) == len(raw))
# how does it differ from the original container?
diff = sum(1 for a, b in zip(container, raw) if a != b)
print("differing bytes vs original container:", diff)
import struct
def chunks(b):
    pos, out = 12, []
    while pos + 8 <= len(b) and b[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", b, pos + 4)[0]
        if ln < 8: break
        out.append((pos, ln, bytes(b[pos + 8:pos + 12]))); pos += ln
    return out
print("original chunks:", [(hex(p), hex(l), t.decode('latin1')) for p, l, t in chunks(raw)])
print("rebuilt  chunks:", [(hex(p), hex(l), t.decode('latin1')) for p, l, t in chunks(container)])
