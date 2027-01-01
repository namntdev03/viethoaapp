"""Build the Vietnamese patches of Poppy Playtime Chapters 4 and 5 (Unreal Engine 5) from the installed game.

As in Chapter 3, everything that changes is a loose file in the game's plain pak, so one patch pak per chapter is
enough: the English language tables (same keys) and the two tape-recorder faces with the Vietnamese letters added
(subtitles and menus otherwise use fonts that already have them). Chapter 5 stores a font behind its length.
Developer text that the player never sees is left in English (see poppy45_vi).

Chapter 5's engine skips a patch pak that has no .utoc/.ucas of the same name (Chapters 3 and 4 do not care), so it
also gets a pair that holds nothing.

    python tools/poppy45_build.py       ->  app/games/poppy-playtime/data/chapter4.pak, chapter5.{pak,utoc,ucas}
"""
import csv
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iostore_write  # noqa: E402
import poppy45_vi  # noqa: E402
import poppy_font  # noqa: E402
import poppy_pak  # noqa: E402
import ue_locres  # noqa: E402
from poppy3_build import TOKEN  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "games", "poppy-playtime")
DATA = os.path.join(APP, "data")
STEAM = r"D:\steam\steamapps\common\Poppy Playtime"
# developer namespaces: their lines stay out of the translation table
SKIP = ("UObjectToolTips", "DT_CreditsData")


def chapter(number, folder, project, targets, fonts, wrapped):
    content = "%s/Content/" % project
    return {
        "number": number,
        "pak": os.path.join(STEAM, folder, project, "Content", "Paks", project + "-Windows.pak"),
        "locres": [(t, content + "Localization/%s/en/%s.locres" % (t, t)) for t in targets],
        "fonts": [("%s/%s/%s" % (project, fonts, rel), kind) for rel, kind in
                  (("VCROSDMonoRUS/vcrosdmonorus_vhsicons.ufont", True),
                   ("VideoTypeAdjusted/VideotypeAdjusted.ufont", "video"))],
        "wrapped": wrapped,
    }


CHAPTERS = {
    4: chapter(4, "Playtime_Chapter4", "ch4_pro", ("Game",),
               "Plugins/PoppyPlugin/Content/UI/Foundation/Fonts", False),
    5: chapter(5, "Chapter5", "ch5_pro", ("Game", "Dialogue"),
               "Plugins/PoppySDK/MobUI/Content/UI_ch4/Foundation/Fonts", True),
}


def empty_container():
    """{extension: bytes} of an IoStore container (TOC version 8) with no chunks in it"""
    toc = bytearray(144)
    toc[:16] = b"-==--==--==--==-"
    toc[16] = 8
    # header size, chunks, blocks, bytes per block entry, compression names, their length, block size, index size
    struct.pack_into("<8I", toc, 20, len(toc), 0, 0, 12, 0, 32, 0x10000, 0)
    struct.pack_into("<IQ", toc, 52, 1, 0x5648475F50503501)     # one partition; an id no game container uses
    struct.pack_into("<Q", toc, 88, 2 ** 64 - 1)                # partition size: unlimited
    return {"utoc": bytes(toc), "ucas": b""}


def originals(spec):
    """the files to change, as the game ships them"""
    pak = poppy_pak.Pak(spec["pak"], b"\0" * 32)          # the index is not encrypted, any key will do
    try:
        wanted = [path for _t, path in spec["locres"]] + [path for path, _k in spec["fonts"]]
        missing = [p for p in wanted if p not in pak.entries]
        assert not missing, "not in the game: %s" % missing
        return {path: pak.read(path) for path in wanted}
    finally:
        pak.f.close()


def translate(data, prefix):
    """-> (new locres, [(term, english, vietnamese)])"""
    loc = ue_locres.Locres(data)
    english = list(loc.strings)
    for i, s in enumerate(english):
        new = poppy45_vi.TEXT.get(s, s)
        assert sorted(TOKEN.findall(new)) == sorted(TOKEN.findall(s)), "tags differ: %r -> %r" % (s, new)
        loc.strings[i] = new
    rows = []
    for namespace, key, i in loc.entries:
        s = english[i]
        if namespace not in SKIP and (s in poppy45_vi.TEXT or s in poppy45_vi.KEEP) and s.strip():
            rows.append(("%s%s/%s" % (prefix, namespace, key), s, loc.strings[i]))
    return loc.dump(), rows


def font(data, kind, wrapped):
    if not wrapped:
        data, added = poppy_font.extend(data, kind)
    else:
        face, tail = poppy_font.unwrap(data)
        face, added = poppy_font.extend(face, kind)
        data = poppy_font.wrap(face, tail)
    assert added > 80, "font lacks too little to be the expected one"
    return data


def build(number):
    """-> ([(path, data)] of the patch, pak bytes, translation rows)"""
    spec = CHAPTERS[number]
    game = originals(spec)
    files, rows = [], []
    for target, path in spec["locres"]:
        data, lines = translate(game[path], "ch%d/%s/" % (number, target))
        files.append((path, data))
        rows += lines
    for path, kind in spec["fonts"]:
        files.append((path, font(game[path], kind, spec["wrapped"])))
    return files, iostore_write.build_pak(files, compress=True), rows


def write_all():
    """write both patches -> their translation rows"""
    os.makedirs(DATA, exist_ok=True)
    out = []
    for n in CHAPTERS:
        _files, pak, rows = build(n)
        parts = {"pak": pak, **(empty_container() if n == 5 else {})}
        for ext, data in parts.items():
            with open(os.path.join(DATA, "chapter%d.%s" % (n, ext)), "wb") as f:
                f.write(data)
        print("chapter%d.pak:" % n, len(pak), "bytes;", len(rows), "lines")
        out += rows
    return out


if __name__ == "__main__":
    # run alone: only these two chapters' rows of the table are replaced, the others stay as they are
    added = write_all()
    table = os.path.join(APP, "strings_vi.csv")
    with open(table, encoding="utf-8-sig", newline="") as f:
        head, *rows = csv.reader(f)
    with open(table, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows([r for r in rows if not r[0].startswith(("ch4/", "ch5/"))] + added)
