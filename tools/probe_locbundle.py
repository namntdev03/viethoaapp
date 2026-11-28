import glob, re
import UnityPy

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data\StreamingAssets\aa\StandaloneWindows64"
for pat in ("coreassets_assets_localization_*.bundle", "coreassets_assets_localizationatlas_*.bundle"):
    b = glob.glob(GAME + "\\" + pat)[0]
    print("=====", b.split("\\")[-1])
    env = UnityPy.load(b)
    for o in env.objects:
        line = f"{o.type.name} id={o.path_id} size={o.byte_size}"
        if o.type.name in ("Sprite", "Texture2D", "AssetBundle"):
            try:
                r = o.read()
                line += f" name={getattr(r,'m_Name','')}"
                if o.type.name == "Texture2D":
                    line += f" {r.m_Width}x{r.m_Height}"
            except Exception as e:
                line += f" ERR {e}"
        print(line)
        if o.type.name == "MonoBehaviour":
            raw = o.get_raw_data()
            print("  raw len", len(raw))
            for i in range(0, min(len(raw), 1100), 16):
                c = raw[i:i+16]
                print(f"  {i:04x} {c.hex(' '):<48} " + "".join(chr(x) if 32 <= x < 127 else "." for x in c))
