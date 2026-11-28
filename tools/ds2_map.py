import os, struct, sys, collections
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa

allh = {}
for n in sorted(f for f in os.listdir(G) if f.upper().startswith("DS2DAT")):
    for i, (o, s, h) in enumerate(toc(os.path.join(G, n))):
        allh.setdefault(h, []).append((n, i, o, s))
print("total TOC hashes:", len(allh), "(dups across files:", sum(1 for v in allh.values() if len(v) > 1), ")")

blob = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
hits = collections.defaultdict(list)
for k in range(0, len(blob) - 4):
    w = blob[k:k + 4]
    be = struct.unpack(">I", w)[0]; le = struct.unpack("<I", w)[0]
    if be in allh: hits["BE"].append((k, be))
    if le in allh: hits["LE"].append((k, le))
print({k: len(v) for k, v in hits.items()})
base = 0x64860 - 0x40
for kind in ("BE", "LE"):
    near = [(k, h) for k, h in hits[kind] if base <= k < base + 0x140]
    print(kind, "hits near subtitle record:", [(hex(k), f"{h:08x}", allh[h][0][:2]) for k, h in near])
# For the first 6 records, show which window hit
for kind in ("BE", "LE"):
    print(kind, "first hits:", [(hex(k), f"{h:08x}", allh[h][0][:2]) for k, h in hits[kind][:6]])
