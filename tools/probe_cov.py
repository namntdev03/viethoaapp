import glob, io
import UnityPy
from fontTools.ttLib import TTFont

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data"
b = glob.glob(GAME + r"\StreamingAssets\aa\StandaloneWindows64\visuals_assets_fonts_*.bundle")[0]
env = UnityPy.load(b)
# Every Vietnamese letter that appears in the translation
import csv
txt = "".join(r["vietnamese"] for r in csv.DictReader(open(r"D:\viethoagame\work\strings_vi.csv", encoding="utf-8-sig")))
need = sorted({c for c in txt if ord(c) > 127})
print("non-ASCII chars needed:", len(need), "".join(need))
for o in env.objects:
    if o.type.name != "Font":
        continue
    f = o.read()
    data = bytes(f.m_FontData or b"")
    try:
        tt = TTFont(io.BytesIO(data), lazy=True, fontNumber=0)
        cmap = tt.getBestCmap()
    except Exception as e:
        print(f"{f.m_Name:32s} cannot parse: {e}")
        continue
    miss = [c for c in need if ord(c) not in cmap]
    print(f"{f.m_Name:32s} missing {len(miss):3d}/{len(need)}  {''.join(miss)[:50]}")
