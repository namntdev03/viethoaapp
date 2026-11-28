import struct, sys, time
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, refpack
BLOCK = ds2lib.BLOCK

def check(label, original):
    prefix, files = ds2lib.read_container(original)
    t = time.time()
    rebuilt = ds2lib.build_container(prefix, files)
    dt = time.time() - t
    p2, f2 = ds2lib.read_container(rebuilt)
    same = len(files) == len(f2) and all(a["data"] == b["data"] and a["path"] == b["path"] and a["name"] == b["name"] for a, b in zip(files, f2))
    # block invariants
    pos, bad_cross, ends = 12, 0, set()
    n = 0
    while pos + 8 <= len(rebuilt) and rebuilt[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", rebuilt, pos + 4)[0]
        if pos // BLOCK != (pos + ln - 1) // BLOCK: bad_cross += 1
        ends.add(pos + ln); pos += ln; n += 1
    bounds = list(range(BLOCK, pos, BLOCK))
    exact = sum(1 for b in bounds if b in ends)
    print(f"{label}: files={len(files)} identical data={same} | original {len(original)} -> rebuilt {len(rebuilt)} ({dt:.1f}s) "
          f"| chunks={n} crossing={bad_cross} boundaries exact={exact}/{len(bounds)} | parsed end {pos:#x}")
    return rebuilt

lh2 = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
check("lh2 (en)", lh2)
e618 = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
check("fonts container #618", e618)
