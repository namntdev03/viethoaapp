"""Build the Vietnamese patch of Poppy Playtime Chapter 3 (UE 5.1) from the installed game.

Everything that changes is a loose file in the game's plain paks, so one patch pak is enough:
  Localization/Game/en/Game.locres   every menu, objective and subtitle line, under the same keys
  Pixellari_Regular / VCR_OSD_MONO   the two pixel faces, with the Vietnamese letters added
Subtitles already use Noto Sans, which has them.

    python tools/poppy3_build.py       ->  app/games/poppy-playtime/data/chapter3.pak
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iostore_write  # noqa: E402
import poppy3_io  # noqa: E402
import poppy3_vi  # noqa: E402
import poppy_font  # noqa: E402
import ue_locres  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "games", "poppy-playtime", "data", "chapter3.pak")
CONTENT = "Playtime_Chapter3/Content/"
LOCRES = CONTENT + "Localization/Game/en/Game.locres"
FONTS = (("UI/Fonts/Pixellari_Regular.ufont", "pixellari"),
         ("UI/Fonts/VCR_OSD_MONO_1_001.ufont", True),
         ("Blueprints/Interface/Fonts/VCR_OSD_MONO_1_001.ufont", True))
# what a translation must carry over untouched: format arguments, rich-text tags, line breaks
TOKEN = re.compile(r"\{[^{}]*\}|<[^<>]*>|</>|\r\n|\n")


def originals():
    """the files to change, as the game ships them"""
    wanted = [LOCRES] + [CONTENT + rel for rel, _kind in FONTS]
    out = {}
    for _name, pak in poppy3_io.paks():
        for path in wanted:
            if path not in out and path in pak.entries:
                out[path] = pak.read(path)
    missing = [p for p in wanted if p not in out]
    assert not missing, "not in the game: %s" % missing
    return out


def translate(data):
    """-> (new locres, [(key, english, vietnamese)])"""
    loc = ue_locres.Locres(data)
    english = list(loc.strings)
    missing = sorted({s for s in english if s not in poppy3_vi.TEXT and s not in poppy3_vi.KEEP})
    assert not missing, "%d lines have no translation, e.g. %r" % (len(missing), missing[:5])
    for i, s in enumerate(english):
        new = poppy3_vi.TEXT.get(s, s)
        assert sorted(TOKEN.findall(new)) == sorted(TOKEN.findall(s)), "tags differ: %r -> %r" % (s, new)
        loc.strings[i] = new
    rows = [(key, english[i], loc.strings[i]) for _ns, key, i in loc.entries]
    return loc.dump(), rows


def build():
    game = originals()
    files = []
    locres, rows = translate(game[LOCRES])
    files.append((LOCRES, locres))
    for rel, kind in FONTS:
        data, added = poppy_font.extend(game[CONTENT + rel], kind)
        assert added > 80, rel
        files.append((CONTENT + rel, data))
    return files, iostore_write.build_pak(files, compress=True), rows


if __name__ == "__main__":
    _files, pak, rows = build()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(pak)
    print("chapter3.pak:", len(pak), "bytes;", len(rows), "lines")
