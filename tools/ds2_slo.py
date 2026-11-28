import os, re, sys, collections
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa
rows = []
for name in sorted(f for f in os.listdir(G) if f.upper().startswith("DS2DAT")):
    p = os.path.join(G, name)
    with open(p, "rb") as f:
        for i, (off, size, h) in enumerate(toc(p)):
            f.seek(off); head = f.read(min(size, 4096))
            if head[:4] != b"3slo":
                continue
            paths = re.findall(rb"[A-Za-z0-9_\\./\-]{4,160}\.[A-Za-z0-9]{2,5}", head)
            rows.append((name, i, off, size, head[4:8].hex(), [x.decode() for x in paths[:2]]))
print("uncompressed '3slo' containers:", len(rows))
for r in rows:
    print(f"  {r[0]} #{r[1]:<4} off={r[2]:#010x} size={r[3]:>8}  {r[5]}")
