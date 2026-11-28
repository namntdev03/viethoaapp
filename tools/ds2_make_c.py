"""Test C: same strings, container stored completely RAW (no RefPack at all)."""
import struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
raw = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
prefix, files = ds2lib.read_container(raw)
container = ds2lib.build_container(prefix, files, force_raw=True)
p2, f2 = ds2lib.read_container(container)
assert f2[0]["data"] == files[0]["data"]
open(r"D:\viethoagame\work\ds2_c_container.bin", "wb").write(container)
pos, out = 12, []
while pos + 8 <= len(container) and container[pos:pos + 4] == b"COHS":
    ln = struct.unpack_from("<I", container, pos + 4)[0]
    if ln < 8: break
    out.append((hex(pos), hex(ln), container[pos + 8:pos + 12].decode("latin1"))); pos += ln
print("container C:", len(container), "bytes; chunks:", out, "end", hex(pos))
