import os, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa
BLOCK = 0x20000
def chunks_of(blob):
    pos, out = 12, []
    while pos + 8 <= len(blob) and blob[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", blob, pos + 4)[0]
        if ln < 8 or pos + ln > len(blob): break
        out.append((pos, ln, blob[pos + 8:pos + 12], blob[pos + 12:pos + 16])); pos += ln
    return out
def show(label, blob, nb=4):
    ch = chunks_of(blob)
    print("\n", label)
    shown = 0
    for b in range(BLOCK, len(blob), BLOCK):
        idx = next((i for i, (p, l, _, _) in enumerate(ch) if p + l == b), None)
        if idx is None: continue
        seg = ch[max(0, idx - 2): idx + 3]
        print(f"  boundary {b:#x}: " + " | ".join(f"@{p:#x} len={l:#x} {t.decode('latin1')}/{x.hex()[:8] if t == b'TADS' else x.decode('latin1', 'replace') if t==b'kapR' else ''}" for p, l, t, x in seg))
        shown += 1
        if shown >= nb: break
    # chunks that are tiny
    small = [(hex(p), l, t.decode('latin1')) for p, l, t, _ in ch if l < 24]
    print("  tiny chunks (<24 bytes):", small[:8], "count", len(small))
with open(os.path.join(G, "DS2DAT0.DAT"), "rb") as f:
    ents = toc(os.path.join(G, "DS2DAT0.DAT"))
    o, s, h = ents[618]; f.seek(o); show("DAT0 #618", f.read(s), nb=4)
with open(os.path.join(G, "DS2DAT6.DAT"), "rb") as f:
    ents = toc(os.path.join(G, "DS2DAT6.DAT"))
    o, s, h = ents[0]; f.seek(o); show("DAT6 #0", f.read(s), nb=5)
