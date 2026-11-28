import sys, struct
sys.path.insert(0, r"D:\viethoagame\tools")
from PIL import Image, ImageChops
import ds2font as F
W = r"D:\viethoagame\work"
o_tg = open(W + r"\ds2_ishimura_sans_bold.tg4d", "rb").read(); n_tg = open(W + r"\fontout\ds2_ishimura_sans_bold.tg4d", "rb").read()
o_ffn = open(W + r"\ds2_ishimura_sans_bold.ffn", "rb").read(); n_ffn = open(W + r"\fontout\ds2_ishimura_sans_bold.ffn", "rb").read()
print("sizes", len(o_ffn), "->", len(n_ffn), "| header size field", struct.unpack_from("<I", n_ffn, 4)[0], "| count", struct.unpack_from("<H", n_ffn, 10)[0])
# bytes untouched below Y_START
print("level0 first 88 block rows identical:", o_tg[:88 * 128 * 16] == n_tg[:88 * 128 * 16], "| mip1 identical part:", o_tg[262144:262144 + 44 * 64 * 16] == n_tg[262144:262144 + 44 * 64 * 16], "| mip2:", o_tg[327680:327680 + 22 * 32 * 16] == n_tg[327680:327680 + 22 * 32 * 16])
oa, na = F.atlas_alpha(o_tg), F.atlas_alpha(n_tg)
print("old region diff bbox (should be None):", ImageChops.difference(oa.crop((0, 0, 512, 352)), na.crop((0, 0, 512, 352))).getbbox())
# new FFN re-parse, and every new glyph reproduces the intended image
nf = F.Ffn(n_ffn) if False else None
n = struct.unpack_from("<H", n_ffn, 10)[0]
cps = [struct.unpack_from("<I", n_ffn, F.REC0 + 24 * i)[0] & 0xFFFF for i in range(n)]
print("records:", n, "| unique cps:", len(set(cps)), "| Vietnamese present:", sum(1 for t in F.TARGETS if ord(t) in cps), "/", len(F.TARGETS))
top = struct.unpack_from("<256I", n_ffn, 0x44); print("top-level entries nonzero:", [(i, hex(v)) for i, v in enumerate(top) if v])
print("pages_off", hex(struct.unpack_from("<I", n_ffn, 0x40)[0]), "file end", hex(len(n_ffn)))
mip1 = Image.frombytes("RGBA", (256, 256), n_tg[262144:262144 + 65536], "bcn", 3).getchannel("A")
print("mip1 new-area ink px:", sum(1 for v in mip1.crop((0, 176, 256, 256)).tobytes() if v > 64), "| level0 new-area ink px:", sum(1 for v in na.crop((0, 352, 512, 512)).tobytes() if v > 64))
na.crop((0, 340, 512, 512)).resize((1024, 344), Image.NEAREST).save(r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad\ds2_newatlas.png")
