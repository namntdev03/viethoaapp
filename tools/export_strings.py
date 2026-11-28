import sys, csv, json, os
sys.path.insert(0, os.path.dirname(__file__))
import UnityPy, i2parse

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data"
OUT = r"D:\viethoagame\work"
os.makedirs(OUT, exist_ok=True)

env = UnityPy.load(GAME + r"\resources.assets")
obj = next(o for o in env.objects if o.path_id == 482)
doc = i2parse.parse(obj.get_raw_data())

with open(os.path.join(OUT, "strings_en.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["term", "english", "vietnamese"])
    for t in doc["terms"]:
        w.writerow([t["term"], t["langs"][0], ""])
print("wrote", len(doc["terms"]), "terms")

# font report: every Font + TMP font asset visible in resources.assets
for o in env.objects:
    if o.type.name == "Font":
        try:
            fo = o.read()
            print("Font", o.path_id, fo.m_Name, len(fo.m_FontData or b""), "bytes")
        except Exception as e:
            print("Font", o.path_id, "ERR", e)
