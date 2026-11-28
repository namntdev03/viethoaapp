import glob, os
import UnityPy

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data\StreamingAssets\aa\StandaloneWindows64"
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\9b838907fca44328\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
os.makedirs(SCR, exist_ok=True)

atlas_b = glob.glob(GAME + r"\coreassets_assets_localizationatlas_*.bundle")[0]
loc_b = glob.glob(GAME + r"\coreassets_assets_localization_*.bundle")[0]
env_a = UnityPy.load(atlas_b)
for o in env_a.objects:
    if o.type.name == "Texture2D":
        t = o.read()
        print("tex", t.m_Name, t.m_Width, t.m_Height, "fmt", t.m_TextureFormat)
        t.image.save(SCR + r"\atlas.png")
env_l = UnityPy.load(loc_b)
for o in env_l.objects:
    if o.type.name == "Sprite":
        s = o.read()
        rd = s.m_RD
        print(s.m_Name, "rect", rd.textureRect, "off", rd.textureRectOffset, "ppu", s.m_PixelsToUnits, "rectRaw", s.m_Rect)
print("sizes MB: atlas", os.path.getsize(atlas_b), "loc", os.path.getsize(loc_b))
