"""Under The Waves: build the Vietnamese patch pak.

  DT_Loc_<Category>_en      UI DataTables               English slot -> Vietnamese
  ST_Loc_<Category>         default string tables       same English text -> same Vietnamese
  Subtitles_*               dialogue DataTables         'en' entry of each row -> Vietnamese
  DroidSansFallback.ttf     engine fallback font        gets the Vietnamese letters (basictitlefont_Font has no face
                                                        of its own, so titles and some HUD prompts use the fallback)

Output: work/utw/build/AAA_VietHoaGame_P.pak (copied to the app's data folder) and the app's strings_vi.csv.
The game's own files are only read.
"""
import csv
import io
import json
import os
import shutil
import struct

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem

import iostore_write
import ue_pak
import utw_asset as A
import utw_extract as X
import utw_tr as T
import zenprops as z

OUT = X.WORK + r"\build"
NAME = "AAA_VietHoaGame_P.pak"
APP = r"D:\viethoagame\app\games\under_the_waves"
DEFAULT = "UnderTheWaves/Content/Localization/default/"
FALLBACK = "Engine/Content/Slate/Fonts/DroidSansFallback.ttf"
ROBOTO = "Engine/Content/Slate/Fonts/Roboto-Regular.ttf"
# Latin letters are all taken from Roboto so that accented and plain letters in one word look alike
REPLACE = ((0x20, 0x7E), (0xA0, 0x24F), (0x1E00, 0x1EFF))
ADD = ((0x2C6, 0x2DD), (0x300, 0x36F), (0x2000, 0x206F), (0x20AB, 0x20AC))
VIET = "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
VIET += VIET.lower()


def load_translations():
    en = json.load(open(T.EN, encoding="utf-8"))
    vi = json.load(open(T.VI, encoding="utf-8"))
    return {(e["spk"], e["en"]): vi[str(e["i"])] for e in en if str(e["i"]) in vi}


def patch_string_table(ua, ue, translate):
    """UStringTable export: 'None', int32 guid flag, FString namespace, int32 count, (key, source) pairs, metadata."""
    head = A.read_header(ua)
    assert head["export_count"] == 1
    _ns, o = A.fstring(ue, 12)
    count, = struct.unpack_from("<i", ue, o)
    o += 4
    out = bytearray(ue[:o])
    w = z.Writer(head["names"])
    rows = []
    for _ in range(count):
        start = o
        key, o = A.fstring(ue, o)
        out += ue[start:o]
        start = o
        value, o = A.fstring(ue, o)
        new = translate(key, value)
        out += ue[start:o] if new is None else w.s(new)
        rows.append((key, value if new is None else new))
    out += ue[o:]
    head_bytes = bytearray(ua)
    pos = head["export_off"] + 4 * 4 + 8 + 4
    size, = struct.unpack_from("<q", head_bytes, pos)
    assert size == len(ue) - 4, (size, len(ue))
    struct.pack_into("<q", head_bytes, pos, len(out) - 4)
    return bytes(head_bytes), bytes(out), rows


def build_font(droid, roboto):
    base, donor = TTFont(io.BytesIO(droid)), TTFont(io.BytesIO(roboto))
    scale_upem(donor, base["head"].unitsPerEm)
    have, src = base.getBestCmap(), donor.getBestCmap()
    glyphs = donor.getGlyphSet()
    glyf, hmtx = base["glyf"], base["hmtx"]
    base.getGlyphOrder()
    new = {}
    for cp in sorted(src):
        replace = any(a <= cp <= b for a, b in REPLACE)
        if not replace and not (cp not in have and any(a <= cp <= b for a, b in ADD)):
            continue
        rec = DecomposingRecordingPen(glyphs)
        glyphs[src[cp]].draw(rec)
        pen = TTGlyphPen(None)
        rec.replay(pen)
        g = pen.glyph()
        name = "vh%04X" % cp
        glyf[name] = g
        g.recalcBounds(glyf)
        hmtx[name] = (donor["hmtx"][src[cp]][0], getattr(g, "xMin", 0))
        if "vmtx" in base:
            base["vmtx"][name] = (base["head"].unitsPerEm, 0)
        new[cp] = name
    for table in base["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(new)
    for tag in ("hdmx", "LTSH", "VDMX"):
        if tag in base:
            del base[tag]
    base["post"].formatType = 3.0
    out = io.BytesIO()
    base.save(out)
    data = out.getvalue()
    check = TTFont(io.BytesIO(data)).getBestCmap()
    assert all(ord(c) in check for c in VIET), "font still lacks Vietnamese letters"
    assert set(have) <= set(check), "font lost characters"
    return data, len(new)


def main():
    tr = load_translations()
    g = X.Game()
    files, csv_rows, missing = [], [], []
    stats = {"ui": 0, "sub": 0, "st": 0}

    for kind, tables in (("ui", g.ui_tables()), ("sub", g.sub_tables())):
        for base in tables:
            name = base.rsplit("/", 1)[1]
            t = g.table(base)
            changed = 0
            for row, en, set_value in list(X.rows_of(t, kind)):
                key = X.key_of(kind, row, en)
                if key in tr:
                    set_value(tr[key])
                    changed += 1
                    # the per-day subtitle tables repeat MAIN; list each line once
                    if kind == "ui" or name.endswith("_MAIN"):
                        csv_rows.append((name + "#" + row, en, tr[key]))
                elif en.strip() and T.needs_tr(en):
                    missing.append((name, row, en))
            if changed:
                ua, ue = t.build()
                files += [(base + ".uasset", ua), (base + ".uexp", ue)]
                stats[kind] += changed

    for path in sorted(k for k in g.pak.entries if k.startswith(DEFAULT + "ST_Loc_") and k.endswith(".uasset")):
        base = path[:-7]
        ua, ue, rows = patch_string_table(g.pak.read(path), g.pak.read(base + ".uexp"),
                                          lambda _k, v: tr.get(("ui", v)))
        files += [(base + ".uasset", ua), (base + ".uexp", ue)]
        stats["st"] += len(rows)

    font, glyph_count = build_font(g.pak.read(FALLBACK), g.pak.read(ROBOTO))
    files.append((FALLBACK, font))

    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, NAME)
    with open(out, "wb") as f:
        f.write(iostore_write.build_pak(files))

    # read everything back from the finished pak
    pak = ue_pak.Pak(out)
    for path, data in files:
        assert pak.read(path) == data, path
        if path.endswith(".uasset") and "/ST_Loc_" not in path:
            base = path[:-7]
            t = A.Table(pak.read(path), pak.read(base + ".uexp"))
            assert t.build() == (pak.read(path), pak.read(base + ".uexp")), "round trip " + base
            original = g.table(base)
            assert len(t.rows) == len(original.rows), "row count " + base

    os.makedirs(os.path.join(APP, "data"), exist_ok=True)
    shutil.copyfile(out, os.path.join(APP, "data", NAME))
    with open(os.path.join(APP, "strings_vi.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["term", "english", "vietnamese"])
        w.writerows(csv_rows)

    kept = sorted({m[2] for m in missing})
    print("files", len(files), "| rows: ui", stats["ui"], "subtitle", stats["sub"], "string-table", stats["st"],
          "| font glyphs", glyph_count)
    print("pak", os.path.getsize(out), "bytes | csv rows", len(csv_rows))
    print("left in English", len(missing), "rows,", len(kept), "different lines:")
    for line in kept[:20]:
        print("  ", line[:110].replace("\n", " "))


if __name__ == "__main__":
    main()
