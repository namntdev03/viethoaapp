# -*- coding: utf-8 -*-
"""Build the Poppy Playtime Chapter 2 patch pak from the files extracted into work/poppy/x2.

build(rows) -> pak bytes; rows gets (term, english, vietnamese) for every string changed. Called by poppy_build."""
import io
import math
import os
import struct

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

import iostore_write
import poppy2_code
import poppy2_text as T
import poppy2_textures
import poppy2_vi as VI
import poppy_font
import poppy_pak
import poppy_vi as VI1
import ue_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "work", "poppy", "x2")
# font file -> pixel face (its accents are drawn as blocks)
FONTS = (("Ubuntu-Title", False), ("Assets/Fonts/DK_FROZEN_MEMORY", False), ("Assets/Fonts/ToyBox", False),
         ("Assets/Fonts/VCR_OSD_MONO_1_001", True), ("Assets/Widgets/Fonts/SomethingStrange-vjYD", False))
SIGN_FONT = "Engine/Content/EngineFonts/RobotoDistanceField"
SIGN_SOURCE = "Engine/Content/EngineFonts/Faces/RobotoBold.ufont"
VIETNAMESE = ("àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
              "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ")


def extract(game=r"D:\steam\steamapps\common\Poppy Playtime"):
    """unpack what the build reads from the installed chapter (key: tools/poppy_key.py 2)"""
    pak_path = os.path.join(game, r"WindowsNoEditor\Playtime_Prototype4\Content\Paks",
                            "Playtime_Prototype4-WindowsNoEditor.pak")
    with open(os.path.join(ROOT, "work", "poppy", "aes_key2.txt")) as f:
        pak = poppy_pak.Pak(pak_path, bytes.fromhex(f.read().strip()))
    engine = (SIGN_FONT + ".uasset", SIGN_FONT + ".uexp", SIGN_SOURCE)
    for name in pak.entries:
        game_file = not name.startswith("Engine/") and name.endswith((".uasset", ".uexp", ".umap", ".ufont", ".ini"))
        if not (game_file or name in engine):
            continue
        out = T.long_path(os.path.join(SRC, *name.split("/")))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as f:
            f.write(pak.read(name))


def read(rel):
    return T.read(os.path.join(SRC, *rel.split("/")))


def table():
    return {**VI1.UI, **VI1.LABELS, **VI.TEXT}


def translate(asset, path, text, words, missing):
    """the Vietnamese for one string of a package, or None to leave it"""
    tape = VI1.TAPES.get((asset, path[0])) if T.leaf(path) == "SubtitleEnglish" else None
    if tape:
        return tape[path[1]]
    if text in VI.KEEP:
        return None
    if text not in words:
        missing.add(text)
        return None
    return words[text]


# The settings screen throws its own "Subtitles / Language" row away every time it is built, and subtitles are off
# by default: without this the chapter has no way to show them. (widget, function called on it)
KEPT_WIDGETS = {"SettingsMenu": ("SubtitlesBox", "RemoveFromParent")}


# "Reset to defaults" and picking a language both call Set Language with a literal "subtitles off"; the second one
# even leaves the checkbox ticked. Both pass "on" instead. (function, how many such calls the screen has)
SUBTITLES_STAY_ON = {"SettingsMenu": ("Set Language", 2)}


def build_packages(rows):
    """every package with a changed string -> [(path in the pak, data)]"""
    words, files, missing = table(), [], set()
    tapes, kept = {}, set()
    for asset, ext, ua, ue in T.packages(SRC):
        if T.HIDDEN.search(asset):
            continue
        name = asset.rsplit("/", 1)[-1]
        package = ue_package.Package(ua, ue, localised=True)
        changed = []

        def text_of(export, path, text):
            if not T.wanted(asset, export, path, text):
                return None
            new = translate(name, path, text, words, missing)
            if (name, path[0]) in VI1.TAPES and T.leaf(path) == "SubtitleEnglish":
                tapes.setdefault((name, path[0]), set()).add(path[1])
            if new is None or new == text:
                return None
            changed.append(("ch2/%s#%s.%s" % (name, export, ".".join(str(p) for p in path)), text, new))
            return new

        def code_of(export, data):
            if name in KEPT_WIDGETS and export.startswith("ExecuteUbergraph"):
                refs = [struct.pack("<ii", package.names.index(n), 0) for n in KEPT_WIDGETS[name]]
                data, n = poppy2_code.drop_statements(data, refs)
                assert n == 1, "%s: expected one statement to drop, found %d" % (asset, n)
                assert poppy2_code.find_script(data) is not None, "%s %s: rewritten code cannot be read" % (asset, export)
                kept.add(name)
                function, expected = SUBTITLES_STAY_ON[name]
                call = b"\x45" + struct.pack("<ii", package.names.index(function), 0)     # EX_VirtualFunction
                off, on = call + b"\x28", call + b"\x27"                                  # EX_False -> EX_True
                assert data.count(off) == expected, "%s: %d calls that switch subtitles off" % (asset, data.count(off))
                data = data.replace(off, on)
            plain = VI.CODE.get(name, ())
            if not plain and b"\x29\x01\x1f" not in data:
                return data
            new, done = poppy2_code.patch_export(data, words, plain)
            if done:
                assert poppy2_code.find_script(new) is not None, "%s %s: rewritten code cannot be read" % (asset, export)
                changed.extend(("ch2/%s#%s#%d" % (name, export, i), en, words[en]) for i, en in enumerate(done))
            return new

        nua, nue = package.rewrite(text_of, code_of)
        if changed:
            files += [(T.CONTENT + asset + ext, nua), (T.CONTENT + asset + ".uexp", nue)]
            seen = {}
            for term, en, vi in changed:                # several actors of a level may share a name
                seen[term] = seen.get(term, 0) + 1
                rows.append((term if seen[term] == 1 else "%s~%d" % (term, seen[term]), en, vi))
    assert not missing, "untranslated: %r" % sorted(missing)
    assert kept == set(KEPT_WIDGETS), "widgets to keep not found: %r" % sorted(set(KEPT_WIDGETS) - kept)
    for key, seen in tapes.items():
        assert seen == set(range(len(VI1.TAPES[key]))), "tape lines changed: %r" % (key,)
    done = {en for _, en, _ in rows}
    for asset, strings in VI.CODE.items():
        assert set(strings) <= done, "code strings not found in %s" % asset
    return files


def build_fonts():
    files = []
    for rel, pixel in FONTS:
        data, n = poppy_font.extend(read(T.CONTENT + rel + ".ufont"), pixel)
        assert n > 50, rel
        files.append((T.CONTENT + rel + ".ufont", data))
    return files


def glyph(ttf, font, glyphs, cmap, char, sx, scale=8):
    """-> (width, height, offset from the top of the line, distance field bytes) in the page's pixels: capitals are
    16 px tall with the baseline 20 px below the top, the edge is at 128 and one pixel is worth 6.4"""
    pen = BoundsPen(glyphs)
    glyphs[cmap[ord(char)]].draw(pen)
    x0, y0, x1, y1 = pen.bounds
    k = 1000 / font["head"].unitsPerEm
    width = max(1, round(font["hmtx"][cmap[ord(char)]][0] * sx))
    top, bottom = math.floor(20 - y1 * sx) - 2, math.ceil(20 - y0 * sx) + 2
    height = bottom - top
    face = ImageFont.truetype(io.BytesIO(ttf), 1000)
    big = Image.new("L", (3000, 3000), 0)
    ImageDraw.Draw(big).text((1000, 2000), char, font=face, fill=255, anchor="ls")
    f = sx * scale / k                                  # pixels at size 1000 -> supersampled page pixels
    small = big.resize((round(3000 * f), round(3000 * f)), Image.LANCZOS)
    mask = Image.new("L", (width * scale, height * scale), 0)
    mask.paste(small, (round(-1000 * f), round((20 - top) * scale - 2000 * f)))
    import poppy_build
    dist = poppy_build.signed_distance(mask, width, height, scale)
    return width, height, top, bytes(max(0, min(255, round(128 + 6.4 * (d + 0.3)))) for d in dist)


def build_sign_font():
    """The 3D signs use the engine's RobotoDistanceField, which holds Latin-1 only and is indexed by code point.
    Its character list grows up to the last Vietnamese letter and its page doubles in height for the new glyphs."""
    ua, ue = read(SIGN_FONT + ".uasset"), read(SIGN_FONT + ".uexp")
    package = ue_package.Package(ua, ue)
    font_export, page_export = package.exports
    body = ue[:font_export["size"]]
    count, = struct.unpack_from("<i", body, 33)
    tag, = struct.unpack_from("<i", body, 16)
    inner, = struct.unpack_from("<i", body, 53)
    assert count == 256 and tag == 4 + 49 + count * 21 and inner == count * 21, "unexpected font layout"
    page = ue[font_export["size"]:font_export["size"] + page_export["size"]]
    width, height, data_at = 512, 256, 346
    assert struct.unpack_from("<ii", page, 292) == (width, height) and \
        struct.unpack_from("<ii", page, 330) == (width * height, width * height), "unexpected page layout"

    ttf = read(SIGN_SOURCE)
    font = TTFont(io.BytesIO(ttf))
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    pen = BoundsPen(glyphs)
    glyphs[cmap[ord("H")]].draw(pen)
    sx = 16 / (pen.bounds[3] - pen.bounds[1])

    chars = [body[86 + i * 21:86 + (i + 1) * 21] for i in range(count)]
    last = max(map(ord, VIETNAMESE))
    chars += [bytes(21)] * (last + 1 - count)           # an empty character draws nothing
    pixels = bytearray(page[data_at:data_at + width * height]) + bytearray(width * height)
    x, y, row = 2, height + 2, 0
    for c in VIETNAMESE:
        old = struct.unpack_from("<iiii", chars[ord(c)])
        if ord(c) < count and old[2]:                   # the page already draws it (Latin-1 letters)
            continue
        w, h, top, cell = glyph(ttf, font, glyphs, cmap, c, sx)
        if x + w + 2 > width:
            x, y, row = 2, y + row + 4, 0
        assert y + h + 2 <= 2 * height, "no room for " + c
        for line in range(h):
            pixels[(y + line) * width + x:(y + line) * width + x + w] = cell[line * w:(line + 1) * w]
        chars[ord(c)] = struct.pack("<iiiiBi", x, y, w, h, 0, top)
        x += w + 8
        row = max(row, h)

    extra = len(chars) - count
    head = bytearray(body[:86]) + b"".join(chars) + body[86 + count * 21:]
    struct.pack_into("<i", head, 33, len(chars))
    struct.pack_into("<i", head, 16, tag + extra * 21)
    struct.pack_into("<i", head, 53, inner + extra * 21)
    moved = len(head) - len(body)                       # how far the page export moves

    new = bytearray(page[:data_at]) + pixels + page[data_at + width * height:]
    assert struct.unpack_from("<ii", new, 49) == (width, height), "imported size not where expected"
    struct.pack_into("<i", new, 53, 2 * height)
    struct.pack_into("<i", new, 296, 2 * height)
    struct.pack_into("<ii", new, 330, 2 * width * height, 2 * width * height)
    struct.pack_into("<i", new, data_at + len(pixels) + 4, 2 * height)
    offset, size = page_export["offset"], page_export["size"]
    for value, shift in ((offset + data_at, moved), (offset + size - 8, moved + width * height)):
        at = bytes(new[:data_at]).find(struct.pack("<q", value))
        assert at >= 0, "offset not found in the page"
        struct.pack_into("<q", new, at, value + shift)
    nua, nue = package.rewrite(lambda e, p, t: None,
                               lambda name, d: bytes(head) if name == font_export["name"] else bytes(new))
    return [(SIGN_FONT + ".uasset", nua), (SIGN_FONT + ".uexp", nue)]


def build(rows, preview=None):
    """-> (files of the pak, pak bytes)"""
    fonts = build_fonts()
    named = dict(fonts)
    files = build_packages(rows) + fonts + build_sign_font()
    files += poppy2_textures.build(lambda rel: read(T.CONTENT + rel),
                                   named[T.CONTENT + "Assets/Fonts/ToyBox.ufont"],
                                   named[T.CONTENT + "Assets/Fonts/VCR_OSD_MONO_1_001.ufont"], preview)
    rows += poppy2_textures.string_rows()
    return files, iostore_write.build_pak(files, compress=True)


if __name__ == "__main__":
    extract()
