import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
from PIL import Image
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
prefix, files = ds2lib.read_container(open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read())
by = {f["path"]: f["data"] for f in files}
for stem, (w, h) in {"drmercer32": (512, 512), "eurostileltstdbold32": (1024, 512), "russellsquare32": (512, 512), "ishimura_sans_bold": (512, 512)}.items():
    tg = by[rf"shared\fonts\{stem}.tg4d"]
    a = Image.frombytes("RGBA", (w, h), tg[:w * h], "bcn", 3).getchannel("A")
    a.save(SCR + rf"\atlas_{stem}.png"); print(stem, a.size, a.point(lambda v: 255 if v > 24 else 0).getbbox())
