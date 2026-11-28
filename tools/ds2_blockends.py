import struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import refpack
blob = open(sys.argv[1], "rb").read(); pos = 12; rows = []; curname = None
while pos + 8 <= len(blob) and blob[pos:pos + 4] == b"COHS":
    ln = struct.unpack_from("<I", blob, pos + 4)[0]; pl = blob[pos + 8:pos + ln]; t = pl[:4]
    if t == b"RDHS":
        curname = pl[36:].split(b"\0")[1].decode(); size = struct.unpack_from("<I", pl, 32)[0]; rows.append((pos, ln, "HDR", curname, size))
    else:
        rows.append((pos, ln, t.decode(), curname, struct.unpack_from("<I", pl, 4)[0] if t == b"kapR" else len(pl) - 4))
    pos += ln
print("end of chunks at", hex(pos), "| tag there:", blob[pos:pos + 4])
B = 0x20000
cross = [(hex(p), t, ln, n) for p, ln, t, n, _ in rows if p // B != (p + ln - 1) // B]
gaps = [(hex(rows[k][0] + rows[k][1]), hex((rows[k][0] // B + 1) * B)) for k in range(len(rows) - 1) if rows[k + 1][0] // B != rows[k][0] // B and rows[k][0] + rows[k][1] != (rows[k][0] // B + 1) * B]
print("chunks crossing a block boundary:", cross, "| blocks ending with a gap (leftover):", gaps)
if len(sys.argv) > 2: sys.exit()
for k in range(len(rows)):
    p, ln, t, name, x = rows[k]
    blk_end = (p // B + 1) * B
    first_in_block = k == 0 or rows[k - 1][0] // B != p // B
    if p + ln == blk_end or first_in_block:
        print(("  LAST  " if p + ln == blk_end else "  FIRST ") + f"blk {p // B} {t:4s} len {ln:6d} extra {x:7d} at {p % B:#x} file {name}")
