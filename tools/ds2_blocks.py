import os, struct, sys, collections
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa
BLOCK = 0x20000

def walk(blob):
    pos, chunks = 12, []
    while pos + 8 <= len(blob) and blob[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", blob, pos + 4)[0]
        if ln < 8 or pos + ln > len(blob): break
        chunks.append((pos, ln, blob[pos + 8:pos + 12])); pos += ln
    return chunks, pos

def analyse(label, blob):
    chunks, end = walk(blob)
    cross = [(p, l) for p, l, _ in chunks if p // BLOCK != (p + l - 1) // BLOCK]
    starts_on_boundary = [p for p, l, _ in chunks if p % BLOCK == 0]
    # for each boundary inside the content: does a chunk end exactly there?
    ends = {p + l for p, l, _ in chunks}
    bounds = [b for b in range(BLOCK, end, BLOCK)]
    exact = sum(1 for b in bounds if b in ends)
    gaps = 0
    prev_end = 12
    for p, l, _ in chunks:
        if p != prev_end: gaps += 1
        prev_end = p + l
    print(f"{label}: chunks={len(chunks)} end={end:#x}/{len(blob):#x} chunks crossing a block boundary={len(cross)} boundaries hit exactly={exact}/{len(bounds)} gaps={gaps}")
    if cross: print("   first crossing:", [(hex(p), hex(l)) for p, l in cross[:3]])

with open(os.path.join(G, "DS2DAT0.DAT"), "rb") as f:
    ents = toc(os.path.join(G, "DS2DAT0.DAT"))
    for i in (618, 1796, 499):
        o, s, h = ents[i]; f.seek(o); blob = f.read(s)
        analyse(f"DAT0 #{i}", blob)
with open(os.path.join(G, "DS2DAT6.DAT"), "rb") as f:
    ents = toc(os.path.join(G, "DS2DAT6.DAT"))
    n = 0
    for i, (o, s, h) in enumerate(ents[:60]):
        f.seek(o); head = f.read(4)
        if head != b"3slo": continue
        f.seek(o); blob = f.read(min(s, 8 * 1024 * 1024)); analyse(f"DAT6 #{i} (first {len(blob):#x} bytes)", blob); n += 1
        if n >= 5: break
