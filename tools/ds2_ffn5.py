import struct, collections
VN = "ĂăÂâĐđÊêÔôƠơƯưÀÁẢÃẠàáảãạẰẮẲẴẶằắẳẵặẦẤẨẪẬầấẩẫậÈÉẺẼẸèéẻẽẹỀẾỂỄỆềếểễệÌÍỈĨỊìíỉĩịÒÓỎÕỌòóỏõọỒỐỔỖỘồốổỗộỜỚỞỠỢờớởỡợÙÚỦŨỤùúủũụỪỨỬỮỰừứửữựỲÝỶỸỴỳýỷỹỵ"
VNSET = sorted(set(VN))
for name in ("ishimura_sans_bold", "eurostileltstdbold32", "drmercer32"):
    d = open(rf"D:\viethoagame\work\ds2_{name}.ffn", "rb").read()
    n = struct.unpack_from("<H", d, 10)[0]
    end = struct.unpack_from("<I", d, 0x40)[0]
    # find first record: the table of glyph records ends at `end`; stride 24
    start = end - 24 * n
    cps, advs = [], []
    for i in range(n):
        w = struct.unpack_from("<I", d, start + 24 * i)[0]
        cps.append(w & 0xFFFF); advs.append(w >> 16)
    have = set(cps)
    print(f"\n{name}: {n} glyphs, table {start:#x}..{end:#x}, cp range {min(cps):#x}..{max(cps):#x}")
    rng = []; s = sorted(have); a = s[0]
    for x, y in zip(s, s[1:] + [None]):
        if y is None or y != x + 1: rng.append((a, x)); a = y
    print("  ranges:", [(hex(a), hex(b)) for a, b in rng])
    latin = [c for c in VNSET if ord(c) < 0x100]
    ext = [c for c in VNSET if ord(c) >= 0x100]
    print(f"  Vietnamese letters inside Latin-1: have {sum(ord(c) in have for c in latin)}/{len(latin)}")
    print(f"  Vietnamese letters beyond Latin-1: have {sum(ord(c) in have for c in ext)}/{len(ext)}  (missing {sum(ord(c) not in have for c in ext)})")
    print("  ASCII printable present:", sum(c in have for c in range(0x20, 0x7f)), "/ 95")
