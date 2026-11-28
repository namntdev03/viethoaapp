import glob
import UnityPy
from PIL import ImageChops

ORIG = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data\StreamingAssets\aa\StandaloneWindows64"
NEW = r"D:\viethoagame\sandbox\Leaf it Alone\Leaf it Alone_Data\StreamingAssets\aa\StandaloneWindows64"
def img(d):
    p = glob.glob(d + r"\coreassets_assets_localizationatlas_*.bundle")[0]
    e = UnityPy.load(open(p, "rb").read())
    return next(o for o in e.objects if o.type.name == "Texture2D").read().image.convert("RGBA")
a, b = img(ORIG), img(NEW)
from PIL import Image
blank = Image.new("RGBA", (221, 151), (0, 0, 0, 0))
a.paste(blank, (256, 718)); b.paste(blank, (256, 718))
d = ImageChops.difference(a, b).convert("RGBA")
tot = 0; over8 = 0; mx = 0
for ch in d.split():
    h = ch.histogram()
    tot += sum(h[1:]); over8 += sum(h[9:]); mx = max(mx, max(i for i, c in enumerate(h) if c))
print("channel-values differing >0:", tot, "| >8:", over8, "| max diff:", mx, "of", 1024 * 1024 * 4)
