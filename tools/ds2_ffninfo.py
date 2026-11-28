import sys, struct
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
prefix, files = ds2lib.read_container(open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read())
by = {f["path"]: f["data"] for f in files}
for stem in ("ishimura_sans_bold", "eurostileltstdbold32", "russellsquare32", "drmercer32"):
    d = by[rf"shared\fonts\{stem}.inf"]
    n = struct.unpack_from("<H", d, 10)[0]; po = struct.unpack_from("<I", d, 0x40)[0]
    print("==", stem, "len", len(d), hex(len(d)), "| hdr:", d[:0x44].hex(" ", 4))
    top = struct.unpack_from("<256I", d, 0x44)
    print("   n", n, "rec end", hex(0x454 + 24 * n), "pages_off", hex(po), "| tail len", len(d) - po, "| top nonzero:", [(i, hex(v)) for i, v in enumerate(top) if v][:14])
    tail = d[po:]; nz = [(i * 4, struct.unpack_from("<I", tail, i * 4)[0]) for i in range(len(tail) // 4) if struct.unpack_from("<I", tail, i * 4)[0]]
    print("   nonzero tail words:", len(nz), nz[:10])
