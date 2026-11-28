import os, re, sys, zlib, collections
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa

index = {}
for n in sorted(f for f in os.listdir(G) if f.upper().startswith("DS2DAT")):
    for i, (o, s, h) in enumerate(toc(os.path.join(G, n))):
        index.setdefault(h, []).append((n, i, o, s))
blob = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
strings = sorted({m.group()[:-1].decode("latin1") for m in re.finditer(rb"[ -~]{3,200}\x00", blob)})
groups = [s for s in strings if re.fullmatch(r"[A-Za-z0-9_\-]+", s)]
print("candidate group-like strings:", len(groups))
hit = {}
for s in groups:
    for v in {s, s.lower()}:
        c = zlib.crc32(v.encode()) & 0xFFFFFFFF
        if c in index:
            hit[s] = (c, index[c])
print("names whose crc32 is a TOC hash:", len(hit))
for s, (c, e) in sorted(hit.items())[:25]:
    print(f"  {s:40s} crc={c:08x} -> {[(x[0], x[1], x[3]) for x in e]}")
pref = collections.Counter(s.split("_")[0] for s in hit)
print("prefixes:", pref.most_common(10))
print("subtitle/text-ish groups:", [s for s in hit if re.search(r"subt|text|tox|loc|lang|string|ui|menu|frontend", s, re.I)][:30])
