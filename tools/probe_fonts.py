import sys, glob, collections
import UnityPy

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data"
b = glob.glob(GAME + r"\StreamingAssets\aa\StandaloneWindows64\visuals_assets_fonts_*.bundle")[0]
env = UnityPy.load(b)
print(collections.Counter(o.type.name for o in env.objects).most_common())
for o in env.objects:
    if o.type.name == "MonoBehaviour":
        try:
            t = o.read_typetree()
            keys = list(t.keys())
            print("MB", o.path_id, o.byte_size, t.get("m_Name"), keys[:12])
        except Exception as e:
            print("MB", o.path_id, o.byte_size, "ERR", str(e)[:80])
    elif o.type.name == "Font":
        f = o.read()
        print("Font", o.path_id, f.m_Name, len(f.m_FontData or b""))
