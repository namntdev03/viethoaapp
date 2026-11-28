import sys, struct
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, ds2font as F
prefix, files = ds2lib.read_container(open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read())
by = {f["path"]: f["data"] for f in files}
for stem in ("buttons", "drmercer32", "eurostileltstdbold32", "ishimura_sans_bold", "russellsquare32"):
    inf = by.get(rf"shared\fonts\{stem}.inf"); tg = by.get(rf"shared\fonts\{stem}.tg4d"); h = by.get(rf"shared\fonts\{stem}.tg4h")
    print("==", stem, "inf", len(inf) if inf else None, "tg4d", len(tg) if tg else None, "tg4h", h[:40].hex() if h else None)
    if not inf or inf[:4] != b"TNOF": print("   (not FFN)", inf[:8] if inf else None); continue
    try:
        ffn = F.Ffn(inf)
    except AssertionError as e:
        print("   layout assert:", e); continue
    rec = {cp: F.Ffn.fields(r) for cp, r in ffn.by_cp().items()}
    n = len(rec); vn_missing = [c for c in F.TARGETS if ord(c) not in rec]
    print("   glyphs", n, "| VN (>=U+0100) missing", len(vn_missing), "| has latin1 grave/acute:", all(ord(c) in rec for c in "àáâãèéêìíòóôõùúýÀÁ"))
    for ch in "xHaáAÁ":
        if ord(ch) in rec: r = rec[ord(ch)]; print("   ", ch, {k: r[k] for k in ("adv", "h", "c", "xoff", "yoff")}, "bottom", r["yoff"] + r["h"])
    if len(tg) == 344064:
        atlas = F.atlas_alpha(tg)
        bb = atlas.point(lambda v: 255 if v > 24 else 0).getbbox(); print("   atlas ink bbox", bb, "-> free from y =", bb[3] if bb else 0)
