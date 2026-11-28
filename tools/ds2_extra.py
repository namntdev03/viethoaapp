"""Find files whose data chunks add up to more than the declared size (e.g. filler chunks attributed to the previous file)."""
import struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import refpack
for path in sys.argv[1:]:
    blob = open(path, "rb").read(); pos = 12; files = []; cur = None
    while pos + 8 <= len(blob) and blob[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", blob, pos + 4)[0]; pl = blob[pos + 8:pos + ln]; t = pl[:4]
        if t == b"RDHS":
            size = struct.unpack_from("<I", pl, 32)[0]; cur = dict(size=size, name=pl[36:].split(b"\0")[1].decode(), parts=[], pos=pos); files.append(cur)
        elif t == b"kapR":
            n = struct.unpack_from("<I", pl, 4)[0]; cur["parts"].append(("rpak", len(refpack.decompress(pl[8:8 + n])), pos))
        elif t == b"TADS":
            cur["parts"].append(("raw", len(pl) - 4, pos))
        pos += ln
    bad = [(f["name"], f["size"], [(k, n) for k, n, _ in f["parts"]]) for f in files if sum(n for _, n, _ in f["parts"]) > f["size"] + 3]
    nodata = [f["name"] for f in files if not f["parts"]]
    print(path, "| files", len(files), "| files with surplus data:", len(bad), "| files with no data chunk:", len(nodata))
    for b in bad[:6]: print("    ", b)
