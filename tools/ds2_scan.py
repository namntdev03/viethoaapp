import os, sys, bisect, collections
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa

WORDS = ["Isaac", "Necromorph", "Ishimura", "Tiedemann", "Ellie", "Nicole", "Stross", "Sprawl", "Unitology", "Hammond"]
NEEDLES = {}
for w in WORDS:
    NEEDLES[(w, "ascii")] = w.encode("ascii")
    NEEDLES[(w, "utf16le")] = w.encode("utf-16-le")
    NEEDLES[(w, "utf16be")] = w.encode("utf-16-be")
CH = 64 * 1024 * 1024
for name in sorted(f for f in os.listdir(G) if f.upper().startswith("DS2DAT")):
    p = os.path.join(G, name)
    ents = toc(p)
    by = sorted((o, s, i) for i, (o, s, h) in enumerate(ents))
    offs = [b[0] for b in by]
    hits = collections.defaultdict(list)
    size = os.path.getsize(p)
    with open(p, "rb") as f:
        base = 0
        while base < size:
            f.seek(base); blob = f.read(CH + 64)
            for (w, enc), nd in NEEDLES.items():
                k = blob.find(nd)
                while k != -1 and k < CH:
                    hits[(w, enc)].append(base + k)
                    k = blob.find(nd, k + 1)
            base += CH
    print(f"\n{name}:")
    if not hits: print("  no hits"); continue
    for (w, enc), lst in sorted(hits.items(), key=lambda kv: -len(kv[1]))[:6]:
        ent_ids = collections.Counter()
        for pos in lst:
            j = bisect.bisect_right(offs, pos) - 1
            ent_ids[by[j][2]] += 1
        print(f"  {w:12s} {enc:8s} hits={len(lst):5d} entries={dict(ent_ids.most_common(4))}")
