import re, collections, os
G = r"D:\Steam\steamapps\common\Dead Space 2"
names = set()
for dat in ("DS2DAT0.DAT", "DS2DAT1.DAT"):
    with open(os.path.join(G, dat), "rb") as f:
        blob = f.read(24 * 1024 * 1024)
    for m in re.finditer(rb"[A-Za-z0-9_\\./\-]{5,140}\.[A-Za-z0-9]{2,6}(?:\.win)?", blob):
        names.add(m.group().decode())
ext = collections.Counter(re.search(r"\.([A-Za-z0-9]+(?:\.win)?)$", n).group(1).lower() for n in names)
print("distinct file-like names:", len(names))
print("top extensions:", ext.most_common(25))
for pat in (r"font", r"\.gfx|\.swf|scaleform", r"locali|string|text|\.tox", r"menu|frontend|hud"):
    hits = sorted(n for n in names if re.search(pat, n, re.I))
    print(f"\n[{pat}] {len(hits)} hits")
    for h in hits[:14]:
        print("   ", h)
