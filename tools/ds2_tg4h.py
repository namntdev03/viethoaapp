import sys, struct
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
prefix, files = ds2lib.read_container(open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read())
by = {f["path"]: f["data"] for f in files}
for s in ("buttons", "drmercer32", "eurostileltstdbold32", "ishimura_sans_bold", "russellsquare32"):
    h = by[rf"shared\fonts\{s}.tg4h"]; tg = by[rf"shared\fonts\{s}.tg4d"]
    print(f"{s:24s} len {len(h)} tg4d {len(tg):7d} | u32@0x1c={struct.unpack_from('<I', h, 0x1c)[0]:7d} w={struct.unpack_from('<H', h, 0x20)[0]} h={struct.unpack_from('<H', h, 0x22)[0]} | tail {h[0x24:0x28].hex()} | name {h[0x28:].split(b'\0')[0]!r}")
    print("    full:", h.hex(" ", 4))
