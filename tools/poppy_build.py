"""Poppy Playtime: build the Vietnamese patch files. The game's own files are only read.

Chapter 1 (UE 4.27, pak with encrypted index) -> data/chapter1.pak
  Game.locres (en)            menus, settings, prompts, story
  TV_LoreBP, PlayMenu         tape and doll-advert subtitles (culture invariant texts inside the blueprints)
  ObjectiveMenuUI, ...        the Tab objective list, the token counter, the "English" entry of the language list
  *.ufont                     the four UI fonts with the Vietnamese letters added
  Carton_Six_Rus_Screen       the pre-rendered bitmap font of the factory buttons: adds the three letters it lacks

Launcher (UE 5, IoStore) -> data/launcher.pak + .utoc + .ucas
  Game.locres (en, vi)        the chapter select screen
  VCR_OSD_MONO font face      rebuilt with Vietnamese letters, same size as before so the package needs no change

Chapters 3, 4 and 5 are built by poppy3_build.py and poppy45_build.py.

Sources come from work/poppy (extracted with poppy_pak.py and work/poppy/launcher/dump.py).
"""
import csv
import io
import json
import math
import os
import re
import shutil
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fontTools import subset                      # noqa: E402
from fontTools.ttLib import TTFont                # noqa: E402
from PIL import Image, ImageDraw, ImageFont       # noqa: E402

import iostore_write                              # noqa: E402
import poppy2_build
import poppy3_build                               # noqa: E402
import poppy45_build                              # noqa: E402
import poppy_font                                 # noqa: E402
import poppy_textures                             # noqa: E402
import poppy_vi as VI                             # noqa: E402
import ue_locres                                  # noqa: E402
import ue_package                                 # noqa: E402
import ue_pak                                     # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "work", "poppy")
SRC = os.path.join(WORK, "x")
LSRC = os.path.join(WORK, "launcher", "x")
OUT = os.path.join(WORK, "build")
APP = os.path.join(ROOT, "app", "games", "poppy-playtime")
LAUNCHER_PAKS = r"D:\steam\steamapps\common\Poppy Playtime\PlaytimeLauncher\PlaytimeLauncher\Content\Paks"

CONTENT = "Poppy_Playtime/Content/"
LOCRES = CONTENT + "Localization/Game/en/Game.locres"
FONTS = (("Assets/Fonts/Carton_Six_Rus_04_05_21", False), ("Assets/Fonts/ToyBox", False),
         ("Assets/Fonts/VCR_OSD_RUS", True), ("Assets/Widgets/Fonts/SomethingStrange-vjYD", False))
SCREEN_FONT = "Assets/Fonts/Carton_Six_Rus_Screen"
LAUNCHER_FONT = "PlaytimeLauncher/Content/Widgets/Fonts/VCR_OSD_MONO_1_001.uasset"
LAUNCHER_WIDGET = "PlaytimeLauncher/Content/Widgets/UW_LauncherScreen.uasset"


def read(*parts):
    with open(os.path.join(*parts), "rb") as f:
        return f.read()


def find_asset(name):
    for d, _, files in os.walk(os.path.join(SRC, CONTENT)):
        if name + ".uasset" in files:
            return os.path.relpath(os.path.join(d, name), os.path.join(SRC, CONTENT)).replace("\\", "/")
    raise SystemExit("asset not found: " + name)


# ---------------------------------------------------------------- chapter 1 text
def build_locres(rows):
    data = read(SRC, LOCRES)
    r = ue_locres.Locres(data)
    refs = {}
    for ns, key, idx in r.entries:
        refs.setdefault(idx, key)
    used, left = set(), []
    for idx, key in sorted(refs.items()):
        en = r.strings[idx]
        if en in VI.UI:
            r.strings[idx] = VI.UI[en]
            used.add(en)
            rows.append(("locres#" + key, en, VI.UI[en]))
        else:
            left.append(en)
    missing = set(VI.UI) - used
    assert not missing, "translation keys not found in the game: %r" % sorted(missing)

    # entries that need their own wording: give each a new string so that others sharing the old one keep theirs
    english = ue_locres.Locres(data)
    head = bytearray(r.head)
    for key, vi in VI.BY_KEY.items():
        (ns, _, idx), = [e for e in r.entries if e[1] == key]
        mark = ue_locres.write_str(key)
        at = head.find(mark)
        assert at >= 0 and head.find(mark, at + 1) < 0, "key not unique: " + key
        at += len(mark) + 4                                    # skip the source string hash
        assert struct.unpack_from("<i", head, at)[0] == idx
        struct.pack_into("<i", head, at, len(r.strings))
        r.strings.append(vi)
        r.refs.append(1)
        r.refs[idx] -= 1
        rows[:] = [row for row in rows if row[0] != "locres#" + key]
        rows.append(("locres#" + key, english.strings[idx], vi))
    r.head = bytes(head)
    out = r.dump()
    shown = {key: text for _, key, text in ue_locres.Locres(out).items()}
    assert all(shown[k] == v for k, v in VI.BY_KEY.items())
    return out, left


def patch_package(rel, translate):
    ua, ue = read(SRC, CONTENT, rel + ".uasset"), read(SRC, CONTENT, rel + ".uexp")
    p = ue_package.Package(ua, ue)
    before = p.strings()
    nua, nue = p.rewrite(translate)
    after = ue_package.Package(nua, nue).strings()
    assert [(e, path) for e, path, _ in before] == [(e, path) for e, path, _ in after], "layout changed: " + rel
    return [(CONTENT + rel + ".uasset", nua), (CONTENT + rel + ".uexp", nue)]


def build_assets(rows):
    files, done = [], {}

    # tapes and the doll advert
    for asset in ("TV_LoreBP", "PlayMenu"):
        def tape(_export, path, text, asset=asset):
            if len(path) == 3 and path[2].startswith("SubtitleEnglish"):
                lines = VI.TAPES[(asset, path[0])]
                done[(asset, path[0], path[1])] = True
                rows.append(("%s#%s.%d" % (asset, path[0], path[1]), text, lines[path[1]]))
                return lines[path[1]]
            return None
        files += patch_package(find_asset(asset), tape)
    want = sum(len(v) for v in VI.TAPES.values())
    assert len(done) == want, "subtitle lines %d, translated %d" % (len(done), want)

    objectives = set()

    def objective(_export, path, text):
        if len(path) == 3 and path[0] == "TranslateString" and path[2].startswith("English"):
            objectives.add(text)
            rows.append(("ObjectiveMenuUI#%d" % path[1], text, VI.OBJECTIVES[text]))
            return VI.OBJECTIVES[text]
        return None
    files += patch_package(find_asset("ObjectiveMenuUI"), objective)
    assert objectives == set(VI.OBJECTIVES)

    for asset, export, path in (("CurrencyWidget", "TextBlock", ("Text",)),
                                ("SettingsMenu", "LanguageComboBox", ("DefaultOptions", 0))):
        hit = []

        def label(e, p, text, export=export, path=path, hit=hit):
            if e == export and p == path and text in VI.LABELS:
                hit.append(text)
                return VI.LABELS[text]
            return None
        files += patch_package(find_asset(asset), label)
        assert len(hit) == 1, "label not found: " + asset
        rows.append((asset + "#" + export, hit[0], VI.LABELS[hit[0]]))
    return files


# ---------------------------------------------------------------- fonts
def build_fonts():
    files = []
    for rel, pixel in FONTS:
        data, n = poppy_font.extend(read(SRC, CONTENT, rel + ".ufont"), pixel)
        assert n > 80, rel
        files.append((CONTENT + rel + ".ufont", data))
    return files


def signed_distance(mask, w, h, scale):
    """mask: 8-bit image (w*scale by h*scale). -> distance in final pixels per final texel, positive inside."""
    px = mask.load()
    mw, mh = mask.size
    edge = []
    for y in range(mh):
        for x in range(mw):
            inside = px[x, y] >= 128
            if inside and (x == 0 or y == 0 or x == mw - 1 or y == mh - 1 or px[x - 1, y] < 128 or
                           px[x + 1, y] < 128 or px[x, y - 1] < 128 or px[x, y + 1] < 128):
                edge.append((x + 0.5, y + 0.5))
    out = []
    for ty in range(h):
        for tx in range(w):
            cx, cy = (tx + 0.5) * scale, (ty + 0.5) * scale
            d = math.sqrt(min((cx - x) ** 2 + (cy - y) ** 2 for x, y in edge)) / scale
            out.append(d if px[int(cx), int(cy)] >= 128 else -d)
    return out


def draw_cell(ttf, char, sx, sy, width, height, baseline, scale=8):
    """render one glyph into a width x height cell as a distance field, matching the atlas' metrics"""
    units = TTFont(io.BytesIO(ttf))["head"].unitsPerEm
    size = 1000
    font = ImageFont.truetype(io.BytesIO(ttf), size)
    k = size / units                                   # font units -> pixels at this size
    big = Image.new("L", (int(width * scale / sx / 1.0 * k) + size, 3 * size), 0)
    ImageDraw.Draw(big).text((size // 2, 2 * size), char, font=font, fill=255, anchor="ls")
    fx, fy = sx * scale / k, sy * scale / k
    small = big.resize((max(1, round(big.width * fx)), max(1, round(big.height * fy))), Image.LANCZOS)
    cell = Image.new("L", (width * scale, height * scale), 0)
    cell.paste(small, (round(0.7 * scale - size // 2 * fx), round(baseline * scale - 2 * size * fy)))
    dist = signed_distance(cell, width, height, scale)
    return bytes(max(0, min(255, round(128 + 3.3 * d))) for d in dist)


def build_screen_font(extended_ttf):
    ua, ue = read(SRC, CONTENT, SCREEN_FONT + ".uasset"), read(SRC, CONTENT, SCREEN_FONT + ".uexp")
    p = ue_package.Package(ua, ue)
    head = p.exports[0]
    assert head["start"] == 0
    body = ue[:head["size"]]
    count, = struct.unpack_from("<i", body, 33)
    tag_size, = struct.unpack_from("<i", body, 16)
    inner_size, = struct.unpack_from("<i", body, 53)
    assert count == 512 and tag_size == 4 + 49 + count * 21 and inner_size == count * 21, "unexpected font layout"
    array_end = 86 + count * 21
    remap_at = len(body) - (8 + 512 * 4)
    assert struct.unpack_from("<ii", body, remap_at) == (0, 512), "unexpected remap table"

    wanted = sorted({c for t in (VI.UI["Needs Power"], VI.UI["Power On"]) for c in t})
    remap = dict(struct.unpack_from("<HH", body, remap_at + 8 + i * 4) for i in range(512))
    chars = [struct.unpack_from("<iiiiBi", body, 86 + i * 21) for i in range(count)]
    missing = [c for c in wanted if ord(c) not in remap]

    # scale measured from the existing capital H: ink 35.6 px tall, baseline at 44.7, ink 18.8 px wide
    ft = TTFont(io.BytesIO(extended_ttf))
    glyphs, cmap = ft.getGlyphSet(), ft.getBestCmap()
    from fontTools.pens.boundsPen import BoundsPen

    def bounds(c):
        pen = BoundsPen(glyphs)
        glyphs[cmap[ord(c)]].draw(pen)
        return pen.bounds
    hb = bounds("H")
    sy, sx = 35.6 / (hb[3] - hb[1]), 18.8 / (hb[2] - hb[0])

    # the textures are exports 1..12 in page order
    assert len(p.exports) == 13 and all(e["size"] == 65906 for e in p.exports[1:]), "unexpected pages"
    page_no, x, y = 11, 3, 182
    pix_at = p.exports[page_no + 1]["start"] + 346
    ue = bytearray(ue)
    assert struct.unpack_from("<iii", ue, pix_at + 65536) == (256, 256, 1), "unexpected page layout"
    assert max(c[1] + c[3] for c in chars if c[4] == page_no) <= y - 4, "page is not free where expected"

    new_chars, new_pairs = bytearray(), bytearray()
    for n, c in enumerate(missing):
        b = bounds(c)
        width = max(1, round(ft["hmtx"][cmap[ord(c)]][0] * sx))
        top = 44.7 - b[3] * sy                          # where the highest mark would start
        lift = max(0, math.ceil(1.0 - top))
        height = 54 + lift
        assert height <= 70 and x + width < 254 and y + height <= 254, "no room for " + c
        cell = draw_cell(extended_ttf, c, sx, sy, width, height, 44.7 + lift)
        for row in range(height):
            at = pix_at + (y + row) * 256 + x
            ue[at:at + width] = cell[row * width:(row + 1) * width]
        new_chars += struct.pack("<iiiiBi", x, y, width, height, page_no, -lift)
        new_pairs += struct.pack("<HH", ord(c), count + n)
        x += width + 8
    extra = len(missing)

    head_bytes = bytearray(body[:array_end]) + new_chars + body[array_end:remap_at] + \
        struct.pack("<ii", 0, 512 + extra) + body[remap_at + 8:] + new_pairs
    struct.pack_into("<i", head_bytes, 33, count + extra)
    struct.pack_into("<i", head_bytes, 16, tag_size + extra * 21)
    struct.pack_into("<i", head_bytes, 53, inner_size + extra * 21)
    shift = len(head_bytes) - len(body)
    new_ue = bytes(head_bytes) + bytes(ue[len(body):])

    new_ua = bytearray(ua)
    for i, e in enumerate(p.exports):
        struct.pack_into("<qq", new_ua, e["at"] + 28, e["size"] + (shift if i == 0 else 0),
                         e["offset"] + (shift if i else 0))
    old = p.header_size + len(ue) - 4
    at = ua.find(struct.pack("<q", old), 0, p.export_off)
    assert at >= 0, "bulk data offset not found"
    struct.pack_into("<q", new_ua, at, old + shift)
    ue_package.Package(bytes(new_ua), new_ue)           # export table still consistent
    return [(CONTENT + SCREEN_FONT + ".uasset", bytes(new_ua)), (CONTENT + SCREEN_FONT + ".uexp", new_ue)], missing


# ---------------------------------------------------------------- launcher
def write_locres_v1(entries):
    """entries: [(namespace, key, english, translated)] -> .locres, "compact" version 1"""
    def fstr(s):
        return ue_package.write_str(s)
    magic = read(SRC, LOCRES)[:16]
    spaces = {}
    for ns, key, en, vi in entries:
        spaces.setdefault(ns, []).append((key, en, vi))
    strings = []
    table = bytearray(struct.pack("<I", len(spaces)))
    for ns, items in spaces.items():
        table += fstr(ns) + struct.pack("<I", len(items))
        for key, en, vi in items:
            source_hash = zlib.crc32(en.encode("utf-32-le"))       # FCrc::StrCrc32
            table += fstr(key) + struct.pack("<Ii", source_hash, len(strings))
            strings.append(vi)
    start = 16 + 1 + 8
    out = magic + b"\x01" + struct.pack("<q", start + len(table)) + bytes(table)
    return out + struct.pack("<i", len(strings)) + b"".join(fstr(s) for s in strings)


def launcher_texts():
    """(namespace, key, english) of every localised text of the chapter select widget"""
    data, out = read(LSRC, LAUNCHER_WIDGET), []
    mark = b"\x00\x01\x00\x00\x00\x00\x21\x00\x00\x00"       # history Base, empty namespace, 32 character key
    at = data.find(mark)
    while at >= 0:
        o = at + len(mark)
        key = data[o:o + 32].decode("ascii")
        source, _ = ue_package.read_str(data, o + 33)
        out.append(("", key, source))
        at = data.find(mark, o)
    return out


def launcher_font(asset):
    """rebuild the inline TrueType data of the font face without changing the package size"""
    at = re.search(rb"\x00\x01\x00\x00\x00[\x08-\x20]", asset).start()
    size, = struct.unpack_from("<i", asset, at - 4)
    assert 70000 < size <= len(asset) - at and struct.unpack_from("<i", asset, at - 8)[0] == 1, "unexpected font face"
    data, added = poppy_font.extend(asset[at:at + size], True)
    opts = subset.Options()
    opts.hinting = False
    opts.layout_features = []
    opts.name_IDs = [1, 2, 4, 6]
    opts.drop_tables += ["VDMX", "hdmx", "LTSH", "FFTM", "GDEF", "GPOS", "GSUB", "kern", "DSIG"]
    opts.glyph_names = False
    opts.notdef_outline = True
    font = TTFont(io.BytesIO(data))
    sub = subset.Subsetter(opts)
    text = "".join(chr(c) for c in range(0x20, 0x7F)) + "".join(poppy_font.LETTERS) + "–—‘’“”…"
    sub.populate(text=text)
    sub.subset(font)
    out = io.BytesIO()
    font.save(out)
    new = out.getvalue()
    check = TTFont(io.BytesIO(new)).getBestCmap()
    assert all(ord(c) in check for t in VI.LAUNCHER.values() for c in t if c > " "), "font lacks letters"
    assert len(new) <= size, "new font is %d bytes, only %d fit" % (len(new), size)
    return asset[:at] + new + b"\0" * (size - len(new)) + asset[at + size:], added


def launcher_chunk(path):
    """chunk id of a file in the launcher's container"""
    b = read(LAUNCHER_PAKS, "PlaytimeLauncher-Windows.utoc")
    hdr, n, nblocks, _, nmeth, meth_len = struct.unpack_from("<6I", b, 20)
    dir_size, = struct.unpack_from("<I", b, 48)
    seeds, = struct.unpack_from("<I", b, 84)
    nohash, = struct.unpack_from("<I", b, 96)
    d_at = hdr + n * 22 + seeds * 4 + nohash * 4 + nblocks * 12 + nmeth * meth_len
    import iostore
    toc = iostore.IoStore.__new__(iostore.IoStore)
    toc.index = {}
    toc._parse_dir(b[d_at:d_at + dir_size])
    i = toc.index[path]
    return b[hdr + i * 12:hdr + i * 12 + 12], b[:hdr]


def build_utoc5(chunks, paths, container_id, header):
    """uncompressed IoStore patch container, TOC version 5 without the perfect hash (the engine then builds a map)"""
    ucas, offlen, blocks, vpos = bytearray(), [], [], 0
    block = iostore_write.BLOCK
    for _, data in chunks:
        offlen.append((vpos, len(data)))
        n = (len(data) + block - 1) // block
        for i in range(n):
            part = data[i * block:(i + 1) * block]
            ucas += b"\0" * (-len(ucas) % 16)
            blocks.append((len(ucas), len(part)))
            ucas += part
        vpos += n * block
    ucas += b"\0" * (-len(ucas) % 16)
    index = iostore_write.dir_index(paths)
    h = bytearray(header)
    assert h[16] == 5 and len(h) == 144, "unexpected container version"
    for at, value in ((24, len(chunks)), (28, len(blocks)), (36, 0), (48, len(index)), (84, 0), (96, 0)):
        struct.pack_into("<I", h, at, value)
    struct.pack_into("<Q", h, 56, container_id)
    h[80] = 8                                                   # indexed only
    toc = bytearray(h)
    for cid, _ in chunks:
        toc += cid
    for off, ln in offlen:
        toc += off.to_bytes(5, "big") + ln.to_bytes(5, "big")
    for off, size in blocks:
        toc += off.to_bytes(5, "little") + size.to_bytes(3, "little") + size.to_bytes(3, "little") + b"\0"
    toc += index
    for _, data in chunks:
        toc += iostore_write.chunk_hash(data) + b"\x01"
    return bytes(toc), bytes(ucas)


def build_launcher(rows):
    entries = []
    for ns, key, en in launcher_texts():
        entries.append((ns, key, en, VI.LAUNCHER[en]))
        rows.append(("launcher#" + key, en, VI.LAUNCHER[en]))
    assert {e[2] for e in entries} == set(VI.LAUNCHER), "launcher texts changed"
    locres = write_locres_v1(entries)
    loc = "PlaytimeLauncher/Content/Localization/Game/%s/Game.locres"
    pak = iostore_write.build_pak([(loc % "en", locres), (loc % "vi", locres)])
    asset, _ = launcher_font(read(LSRC, LAUNCHER_FONT))
    cid, header = launcher_chunk(LAUNCHER_FONT)
    utoc, ucas = build_utoc5([(cid, asset)], [(LAUNCHER_FONT, 0)], 0x5648475F504F5050, header)
    return {"launcher.pak": pak, "launcher.utoc": utoc, "launcher.ucas": ucas}


def read_back(pak, path):
    """a version 3 pak counts compressed block offsets from the start of the file (relative ones came with 5)"""
    e = pak.entries[path]
    if not e["method"]:
        return pak.read(path)
    out = bytearray()
    for start, end in e["blocks"]:
        pak.f.seek(start)
        out += zlib.decompress(pak.f.read(end - start))
    return bytes(out)


def main():
    rows = []
    locres, left = build_locres(rows)
    fonts = build_fonts()
    screen, added = build_screen_font(dict(fonts)[CONTENT + FONTS[0][0] + ".ufont"])
    named = dict(fonts)
    os.makedirs(os.path.join(OUT, "preview"), exist_ok=True)
    pictures = poppy_textures.build(
        lambda a: read(SRC, CONTENT, a + ".uexp"), lambda a: read(SRC, CONTENT, a + ".uasset"),
        named[CONTENT + "Assets/Fonts/ToyBox.ufont"], named[CONTENT + "Assets/Fonts/VCR_OSD_RUS.ufont"],
        preview=lambda a, im: im.save(os.path.join(OUT, "preview", a.replace("/", "_") + ".png"), compress_level=1))
    rows += poppy_textures.string_rows()
    files = [(LOCRES, locres)] + build_assets(rows) + fonts + screen + pictures
    out = {"chapter1.pak": iostore_write.build_pak(files, compress=True)}
    out.update(build_launcher(rows))
    second, out["chapter2.pak"] = poppy2_build.build(
        rows, preview=lambda a, im: im.save(os.path.join(OUT, "preview", "ch2_" + a.split("/")[-1] + ".png"),
                                            compress_level=1))
    third, out["chapter3.pak"], lines = poppy3_build.build()
    rows.extend(("ch3/" + key, en, vi) for key, en, vi in lines)
    rows += poppy45_build.write_all()                  # chapter4.pak and chapter5.pak

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(APP, "data"), exist_ok=True)
    for name, data in out.items():
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(data)
        shutil.copyfile(os.path.join(OUT, name), os.path.join(APP, "data", name))
    for name, inside in (("chapter1.pak", files), ("chapter2.pak", second), ("chapter3.pak", third)):
        pak = ue_pak.Pak(os.path.join(OUT, name))
        assert set(pak.entries) == {path for path, _ in inside}, name
        for path, data in inside:
            assert read_back(pak, path) == data, path
    with open(os.path.join(APP, "strings_vi.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["term", "english", "vietnamese"])
        w.writerows(rows)

    print("chapter1.pak:", len(files), "files,", len(out["chapter1.pak"]), "bytes; bitmap letters added:", added)
    print("chapter2.pak:", len(second), "files,", len(out["chapter2.pak"]), "bytes")
    print("chapter3.pak:", len(third), "files,", len(out["chapter3.pak"]), "bytes")
    print("csv rows", len(rows))
    print("left as in the game (%d):" % len(left), json.dumps(sorted(left), ensure_ascii=False))


if __name__ == "__main__":
    main()
