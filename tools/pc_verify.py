"""Compare a patched resources.assets with the original: every object must be byte-identical except the localisation TextAsset."""
import sys
import UnityPy

GAME = r"D:\Steam\steamapps\common\The Planet Crafter\Planet Crafter_Data\resources.assets"
new = sys.argv[1]
a = UnityPy.load(GAME)
b = UnityPy.load(new)
oa = {o.path_id: o for o in a.objects}
ob = {o.path_id: o for o in b.objects}
print("objects", len(oa), len(ob), "missing", len(set(oa) - set(ob)), "extra", len(set(ob) - set(oa)))
diff = []
for pid, o in oa.items():
    p = ob.get(pid)
    if p is None:
        continue
    if o.type.name != p.type.name or o.get_raw_data() != p.get_raw_data():
        diff.append((pid, o.type.name))
print("different objects", len(diff), diff[:5])
fa, fb = a.file, b.file
for k in ("version", "unity_version", "target_platform", "_endian", "format"):
    print(k, getattr(fa, k, None), getattr(fb, k, None))
print("externals", len(getattr(fa, "externals", [])), len(getattr(fb, "externals", [])))
