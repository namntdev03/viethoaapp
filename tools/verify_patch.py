import glob, hashlib, sys
import UnityPy
sys.path.insert(0, r"D:\viethoagame\app")
import i2parse

SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\9b838907fca44328\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
ORIG = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data"
NEW = r"D:\viethoagame\sandbox\Leaf it Alone\Leaf it Alone_Data"

def load(p):
    return UnityPy.load(open(p, "rb").read())

a, b = load(ORIG + r"\resources.assets"), load(NEW + r"\resources.assets")
oa = {o.path_id: (o.type.name, hashlib.md5(o.get_raw_data()).hexdigest()) for o in a.objects}
ob = {o.path_id: (o.type.name, hashlib.md5(o.get_raw_data()).hexdigest()) for o in b.objects}
diff = [k for k in oa if oa[k] != ob.get(k)]
print("resources.assets objects:", len(oa), "->", len(ob), "| changed:", diff, "| only-in-new:", [k for k in ob if k not in oa])
print("header version orig/new:", a.file.version if hasattr(a.file, "version") else "?", b.file.version if hasattr(b.file, "version") else "?")
doc = i2parse.parse(next(o for o in b.objects if o.path_id == 482).get_raw_data())
cz = 5
for t in doc["terms"][:4] + doc["terms"][300:302]:
    print("  ", t["term"], "| EN:", t["langs"][0][:30], "| slot5:", t["langs"][cz][:40], "| PL:", t["langs"][1][:20])

for pat in ("coreassets_assets_localization_*.bundle", "coreassets_assets_localizationatlas_*.bundle"):
    pa = glob.glob(ORIG + r"\StreamingAssets\aa\StandaloneWindows64\\" + pat)[0]
    pb = glob.glob(NEW + r"\StreamingAssets\aa\StandaloneWindows64\\" + pat)[0]
    ea, eb = load(pa), load(pb)
    ha = {o.path_id: hashlib.md5(o.get_raw_data()).hexdigest() for o in ea.objects}
    hb = {o.path_id: hashlib.md5(o.get_raw_data()).hexdigest() for o in eb.objects}
    print(pat, "objects", len(ha), "->", len(hb), "changed:", [k for k in ha if ha[k] != hb.get(k)])
    import os
    print("   size", os.path.getsize(pa), "->", os.path.getsize(pb))
    if "atlas" in pat:
        for o in eb.objects:
            if o.type.name == "Texture2D":
                o.read().image.save(SCR + r"\atlas_patched.png")
    else:
        for o in eb.objects:
            if o.type.name == "MonoBehaviour":
                raw = o.get_raw_data()
                if b"Czech" in raw:
                    print("   slot asset:", raw[0x1c:0x80])
