"""Add the Vietnamese glyphs to one DS2 bitmap font (.inf FFN + .tg4d DXT5 atlas with 3 mips + .tg4h texture header).
Only the block rows below the existing glyphs are re-encoded, so every pre-existing byte of the atlas is untouched.
If the atlas has too little room the texture is made taller (512 -> 1024 rows ...); width and mips stay consistent."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import etcpak
from PIL import Image

import ds2font as F

BLK = 16


def atlas_dims(n):
    return {344064: (512, 512), 688128: (1024, 512)}[n]


def level_sizes(w, h):
    return [(w >> l) * (h >> l) for l in range(3)]


def build_font(inf, tg4d, tg4h, ttf):
    """-> (new_inf, new_tg4d, new_tg4h, info)"""
    w, h = atlas_dims(len(tg4d))
    ffn = F.Ffn(inf)
    atlas = Image.frombytes("RGBA", (w, h), tg4d[:w * h], "bcn", 3).getchannel("A")
    ink = atlas.point(lambda v: 255 if v > 24 else 0).getbbox()
    y_start = (ink[3] + 4 + 15) // 16 * 16                 # block aligned on all three mip levels
    assert not atlas.crop((0, min(y_start, h) - 4, w, h)).point(lambda v: 255 if v > 4 else 0).getbbox(), "free area is not empty"
    mk = F.Maker(ffn, atlas, ttf)
    todo = [t for t in F.TARGETS if ord(t) not in ffn.by_cp()]
    glyphs = {t: mk.make(t) for t in todo}
    items = [(t, g["img"]) for t, g in glyphs.items()]
    pos, bottom = F.pack(items, x_start=1, y_start=y_start, width=w)
    new_h = h
    while new_h < bottom:
        new_h *= 2
    assert new_h <= 2048
    new_atlas = Image.new("L", (w, new_h), 0)
    new_atlas.paste(atlas, (0, 0))
    for t, g in glyphs.items():
        x, y = pos[t]
        new_atlas.paste(g["img"], (x, y))
        ffn.recs.append(F.Ffn.make(ord(t), g["adv"], g["img"].height, g["c"], g["xoff"], g["yoff"], x, y, x + g["img"].width, y + g["img"].height))

    def enc(img_l, y0):
        rgba = Image.merge("RGBA", (Image.new("L", img_l.size, 255),) * 3 + (img_l,)).crop((0, y0, img_l.width, img_l.height))
        return etcpak.compress_bc3(rgba.tobytes(), rgba.width, rgba.height)

    new_tg = bytearray()
    off = 0
    for lvl in range(3):
        sw, sh_old, sh_new = w >> lvl, h >> lvl, new_h >> lvl
        old_level = tg4d[off:off + sw * sh_old]
        img = new_atlas if lvl == 0 else new_atlas.resize((sw, sh_new), Image.BOX)
        y0 = min(y_start >> lvl, sh_old)                    # first row that is (re)encoded
        data = enc(img, y0)
        keep = old_level[:(y0 // 4) * (sw // 4) * BLK]
        level = keep + data
        assert len(level) == sw * sh_new, (len(level), sw * sh_new)
        new_tg += level
        off += sw * sh_old
    assert off == len(tg4d)
    # texture header: total size (stored twice) and height
    new_h4 = bytearray(tg4h)
    if new_h != h:
        old_sz, new_sz = struct.pack("<I", len(tg4d)), struct.pack("<I", len(new_tg))
        assert bytes(new_h4).count(old_sz) == 2, bytes(new_h4).count(old_sz)
        new_h4 = bytearray(bytes(new_h4).replace(old_sz, new_sz))
        assert struct.unpack_from("<H", new_h4, 0x22)[0] == h
        struct.pack_into("<H", new_h4, 0x22, new_h)
    info = dict(new=len(glyphs), y_start=y_start, bottom=bottom, atlas=(w, h), new_h=new_h, has_accents=mk.has_accents, baseline=mk.baseline, xt=mk.xt, ct=mk.ct)
    return ffn.serialize(), bytes(new_tg), bytes(new_h4), info


def patch_fonts(files, stems, ttf):
    by = {f["path"]: f for f in files}
    for s in stems:
        p = rf"shared\fonts\{s}"
        inf, tg, hd, info = build_font(by[p + ".inf"]["data"], by[p + ".tg4d"]["data"], by[p + ".tg4h"]["data"], ttf)
        by[p + ".inf"]["data"], by[p + ".tg4d"]["data"], by[p + ".tg4h"]["data"] = inf, tg, hd
        print(s, info)


if __name__ == "__main__":
    import ds2lib
    stems = sys.argv[1].split(",")
    ttf, out = sys.argv[2], sys.argv[3]
    prefix, files = ds2lib.read_container(open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read())
    patch_fonts(files, stems, ttf)
    c = ds2lib.build_container(prefix, files)
    open(out, "wb").write(c)
    print("container", out, len(c), "bytes")
