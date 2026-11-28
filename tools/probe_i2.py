import sys, json
import UnityPy

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data"
env = UnityPy.load(GAME + r"\resources.assets")

for obj in env.objects:
    if obj.type.name != "MonoBehaviour":
        continue
    try:
        tree = obj.read_typetree()
    except Exception as e:
        continue
    name = tree.get("m_Name", "")
    if "I2" in name or "Languages" in name or "mSource" in tree:
        print("FOUND", obj.path_id, name, list(tree.keys()))
        src = tree.get("mSource", {})
        print("mSource keys:", list(src.keys()))
        langs = src.get("mLanguages", [])
        print("languages:", [l.get("Name") for l in langs])
        terms = src.get("mTerms", [])
        print("terms:", len(terms))
        if terms:
            print(json.dumps(terms[0], ensure_ascii=False)[:600])
        break
else:
    print("not found; MonoBehaviour count:", sum(1 for o in env.objects if o.type.name == "MonoBehaviour"))
