import os, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa
def trailer(blob):
    pos = 12
    while pos + 8 <= len(blob) and blob[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", blob, pos + 4)[0]
        if ln < 8: break
        pos += ln
    nz = [i for i in range(pos, len(blob)) if blob[i]]
    return pos, (blob[pos:max(nz) + 1] if nz else b"")
raw = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
pos, tr = trailer(raw)
print(f"lh2 en: last chunk ends at {pos:#x}; trailer bytes: {tr.hex(' ')}  ascii={tr!r}")
print("prefix (first 12 bytes):", raw[:12].hex(" "))
# the same for a number of other containers
for dat, idxs in (("DS2DAT0.DAT", (618, 499, 1328)), ("DS2DAT6.DAT", (0, 2, 3, 4, 5))):
    p = os.path.join(G, dat); ents = toc(p)
    with open(p, "rb") as f:
        for i in idxs:
            o, s, h = ents[i]; f.seek(o); b = f.read(min(s, 4 * 1024 * 1024) if s > 4 * 1024 * 1024 else s)
            if b[:4] != b"3slo": continue
            if s > len(b): continue
            pos, tr = trailer(b)
            print(f"{dat} #{i}: size {s:#x} chunks end {pos:#x} trailer({len(tr)}): {tr.hex(' ')}")
