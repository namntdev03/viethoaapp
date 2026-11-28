import struct, sys
VN = set("ĂăÂâĐđÊêÔôƠơƯưÀÁẢÃẠàáảãạẰẮẲẴẶằắẳẵặẦẤẨẪẬầấẩẫậÈÉẺẼẸèéẻẽẹỀẾỂỄỆềếểễệÌÍỈĨỊìíỉĩịÒÓỎÕỌòóỏõọỒỐỔỖỘồốổỗộỜỚỞỠỢờớởỡợÙÚỦŨỤùúủũụỪỨỬỮỰừứửữựỲÝỶỸỴỳýỷỹỵ")
VNCP = {ord(c) for c in VN}
for name in ("ishimura_sans_bold", "eurostileltstdbold32", "drmercer32"):
    d = open(rf"D:\viethoagame\work\ds2_{name}.ffn", "rb").read()
    n_glyph = struct.unpack_from("<H", d, 10)[0]
    found = None
    for S in range(4, 48, 2):
        for o in range(0x40, len(d) - 3 * S):
            if (struct.unpack_from("<H", d, o)[0] == 0x41 and struct.unpack_from("<H", d, o + S)[0] == 0x42
                    and struct.unpack_from("<H", d, o + 2 * S)[0] == 0x43):
                found = (S, o); break
        if found: break
    print(f"\n{name}: header glyph-count field {n_glyph}; 'A,B,C' stride/offset: {found}")
    if not found: continue
    S, o = found
    # walk backwards to table start, forwards to end while codepoints look sane (non-decreasing, < 0x10000)
    start = o
    while start - S >= 0x40 and struct.unpack_from("<H", d, start - S)[0] < struct.unpack_from("<H", d, start)[0]:
        start -= S
    cps, p = [], start
    while p + S <= len(d):
        cp = struct.unpack_from("<H", d, p)[0]
        if cps and cp < cps[-1]: break
        cps.append(cp); p += S
    print(f"   table start {start:#x}, stride {S}, entries parsed {len(cps)} (expected {n_glyph}); cp range {min(cps):#x}..{max(cps):#x}")
    have = VNCP & set(cps)
    print(f"   Vietnamese letters present: {len(have)} / {len(VNCP)}; missing e.g.:", "".join(chr(c) for c in sorted(VNCP - set(cps)))[:60])
    ranges, a = [], cps[0]
    for x, y in zip(cps, cps[1:] + [None]):
        if y is None or y != x + 1:
            ranges.append((a, x)); a = y
    print("   codepoint ranges:", [(hex(a), hex(b)) for a, b in ranges][:14])
