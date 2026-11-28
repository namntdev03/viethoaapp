import glob, json
import UnityPy

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data\StreamingAssets\aa\StandaloneWindows64"
atlas_b = glob.glob(GAME + r"\coreassets_assets_localizationatlas_*.bundle")[0]
loc_b = glob.glob(GAME + r"\coreassets_assets_localization_*.bundle")[0]

env_l = UnityPy.load(loc_b)
for o in env_l.objects:
    if o.type.name == "Sprite":
        s = o.read()
        if s.m_Name in ("czech", "chinese_simplified"):
            print(s.m_Name, "key guid", s.m_RenderDataKey[0], "second", s.m_RenderDataKey[1],
                  "bounds", s.m_Rect, "rd.rect", s.m_RD.textureRect)
env_a = UnityPy.load(atlas_b)
for o in env_a.objects:
    if o.type.name == "SpriteAtlas":
        t = o.read_typetree()
        print({k: (type(v).__name__) for k, v in t.items()})
        print("packed names:", t.get("m_PackedSpriteNamesToIndex"))
        rdm = t.get("m_RenderDataMap")
        print("rdm type:", type(rdm).__name__, len(rdm) if rdm else None)
        for item in (rdm or [])[:20]:
            print(json.dumps(item, default=str)[:700])
