"""Reader for the '3slo' container used by Dead Space 2 (read-only).
Layout: 12-byte header, then chunks  tag(4)  len(4)  payload(len).
'COHS' chunks wrap either a file header ('RDHS') or a data segment ('kapR' = RefPack, 'TADS' = raw)."""
import struct
import refpack


def files(blob):
    pos = 12
    cur = None
    out = []
    while pos + 8 <= len(blob):
        tag = blob[pos:pos + 4]
        ln = struct.unpack_from("<I", blob, pos + 4)[0]
        if tag != b"COHS" or ln < 8 or pos + ln > len(blob):
            break
        pl = blob[pos + 8:pos + ln]               # 'len' counts its own 8-byte chunk header
        t = pl[:4]
        if t == b"RDHS":
            size = struct.unpack_from("<I", pl, 12 + 4 + 12 + 4)[0]
            strs = pl[12 + 4 + 12 + 4 + 4:].split(b"\0")
            cur = {"size": size, "name": strs[0].decode("latin1"), "path": strs[1].decode("latin1") if len(strs) > 1 else "",
                   "type": strs[2].decode("latin1") if len(strs) > 2 else "", "segs": [], "hdr_pos": pos}
            out.append(cur)
        elif t in (b"kapR", b"TADS") and cur is not None:
            if t == b"kapR":
                n = struct.unpack_from("<I", pl, 4)[0]
                cur["segs"].append(("rpak", refpack.decompress(pl[8:8 + n])))
            else:
                cur["segs"].append(("raw", pl[4:]))
        pos += ln
    for f in out:
        f["data"] = b"".join(s for _, s in f["segs"])[:f["size"]]
    return out
