"""Statistics of every RefPack stream in a 3slo container: command classes, max ref, min match length per class, overlaps, literal runs."""
import struct, sys
from collections import Counter

def walk(s):
    st = Counter(); mx = Counter(); mn = {}
    assert s[0] == 0x10 and s[1] == 0xFB, s[:2].hex()
    size = int.from_bytes(s[2:5], "big"); p = 5; out = 0; last = None; seq = []
    def note(k, v):
        mx[k] = max(mx[k], v); mn[k] = min(mn.get(k, 1 << 30), v)
    while p < len(s):
        b0 = s[p]
        if b0 < 0x80:
            b1 = s[p + 1]; lit = b0 & 3; ln = ((b0 & 0x1C) >> 2) + 3; ref = ((b0 & 0x60) << 3) + b1 + 1; p += 2 + lit; cls = "c2"
        elif b0 < 0xC0:
            b1, b2 = s[p + 1], s[p + 2]; lit = b1 >> 6; ln = (b0 & 0x3F) + 4; ref = ((b1 & 0x3F) << 8) + b2 + 1; p += 3 + lit; cls = "c3"
        elif b0 < 0xE0:
            b1, b2, b3 = s[p + 1], s[p + 2], s[p + 3]; lit = b0 & 3; ln = ((b0 & 0x0C) << 6) + b3 + 5; ref = ((b0 & 0x10) << 12) + (b1 << 8) + b2 + 1; p += 4 + lit; cls = "c4"
        elif b0 < 0xFC:
            lit = ((b0 & 0x1F) + 1) * 4; ln = 0; ref = 0; p += 1 + lit; cls = "lit"
        else:
            lit = b0 & 3; ln = 0; ref = 0; p += 1 + lit; cls = "stop"
        st[cls] += 1; out += lit
        if cls in ("c2", "c3", "c4"):
            note(cls + "_len", ln); note(cls + "_ref", ref); out += ln
            if ref < ln: st["overlap"] += 1
            if ref > out - ln: st["BAD_ref_before_start"] += 1
        else:
            note(cls + "_lit", lit)
        seq.append(cls)
    st["decoded"] = out; st["declared"] = size; st["consumed_all"] = int(p == len(s))
    # literal-run directly followed by literal-run (splitting)
    st["lit_lit"] = sum(1 for a, b in zip(seq, seq[1:]) if a == "lit" and b == "lit")
    return st, mx, mn

def streams(blob):
    pos = 12; res = []
    while pos + 8 <= len(blob) and blob[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", blob, pos + 4)[0]
        if blob[pos + 8:pos + 12] == b"kapR":
            n = struct.unpack_from("<I", blob, pos + 12)[0]; res.append((pos, blob[pos + 16:pos + 16 + n]))
        pos += ln
    return res

if __name__ == "__main__":
    for path in sys.argv[1:]:
        print("==", path)
        for pos, s in streams(open(path, "rb").read()):
            st, mx, mn = walk(s)
            g = lambda d, k: d.get(k, "-")
            print(f" @{pos:#x} {len(s):6d}B dec {st['decoded']:7d}{'' if st['decoded']==st['declared'] else ' !=decl'} ok={st['consumed_all']} bad={st['BAD_ref_before_start']} | c2/c3/c4/lit {st['c2']}/{st['c3']}/{st['c4']}/{st['lit']} ovl {st['overlap']} | maxlit {g(mx,'lit_lit')} c4ref {g(mx,'c4_ref')} c3ref {g(mx,'c3_ref')} c4len {g(mn,'c4_len')}..{g(mx,'c4_len')} c3len {g(mn,'c3_len')}..{g(mx,'c3_len')} c2ref {g(mn,'c2_ref')}..{g(mx,'c2_ref')} stoplit {g(mx,'stop_lit')}")
