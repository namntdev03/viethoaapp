"""Test B2: same strings, re-packed by ds2lib (RefPack) WITH the FILL trailer.  Also verifies the trailer rule on the
original containers: marker value == bytes from the end of the last chunk to the end of the entry."""
import os, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
def chunk_end(b):
    pos = 12
    while pos + 8 <= len(b) and b[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", b, pos + 4)[0]
        if ln < 8: break
        pos += ln
    return pos
raw = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
e = chunk_end(raw)
assert raw[e:e + 4] == b"LLIF" and struct.unpack_from("<I", raw, e + 4)[0] == len(raw) - e, "FILL rule does not hold on the original"
print("FILL rule holds on the original: marker at", hex(e), "value", len(raw) - e)
prefix, files = ds2lib.read_container(raw)
container = ds2lib.build_container(prefix, files)
e2 = chunk_end(container)
print("rebuilt: chunks end", hex(e2), "trailer", container[e2:e2 + 8].hex(" "), "| size", len(container))
assert container[e2:e2 + 4] == b"LLIF" and struct.unpack_from("<I", container, e2 + 4)[0] == len(container) - e2
p2, f2 = ds2lib.read_container(container)
assert f2[0]["data"] == files[0]["data"]
open(r"D:\viethoagame\work\ds2_b2_container.bin", "wb").write(container)
print("container B2 saved")
