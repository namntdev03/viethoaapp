"""Poppy Playtime: only AAA_VietHoaGame_P files are added, restore removes them, and the shipped data is complete."""
import csv
import io
import os
import re
import struct
import sys
import unittest
import zlib
from unittest import mock

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_gamedata import ROOT, Case, read, write  # noqa: E402

from core import plugins  # noqa: E402
from core.plugins import PatchError, poppy_playtime as poppy  # noqa: E402
import poppy2_code  # noqa: E402
import poppy_font  # noqa: E402
import ue_locres  # noqa: E402
import ue_package  # noqa: E402
import ue_pak  # noqa: E402

GAME_DATA = os.path.join(ROOT, "app", "games", "poppy-playtime")
DATA = {name: name.encode() * 50 for name in
        ("chapter1.pak", "chapter2.pak", "chapter3.pak", "chapter4.pak", "chapter5.pak", "chapter5.utoc", "chapter5.ucas", "launcher.pak", "launcher.utoc", "launcher.ucas")}
ORIGINAL = {os.path.join(poppy.PAKS, poppy.BASE_PAK): b"chapter",
            os.path.join(poppy.LAUNCHER_PAKS, poppy.LAUNCHER_BASE): b"launcher"}


class Poppy(Case):
    def setUp(self):
        super().setUp()
        self.game = os.path.join(self.root, "game")
        for rel, data in ORIGINAL.items():
            write(os.path.join(self.game, rel), data)

    def plugin(self):
        profile, net, _meta, _url = self.published(game_id="poppy", plugin="poppy_playtime", files=DATA)
        p = poppy.Plugin(profile)
        p._data = self.data(profile, net)
        p.running = lambda: False
        return p

    def tree(self):
        return {os.path.relpath(os.path.join(d, f), self.game): read(os.path.join(d, f))
                for d, _, files in os.walk(self.game) for f in files}

    def test_install_only_adds_files_and_restore_removes_them(self):
        p = self.plugin()
        self.assertTrue(p.valid_dir(self.game))
        self.assertEqual(p.status(self.game)["state"], "clean")
        p.install(self.game, self.logs.append)
        self.assertEqual(p.status(self.game)["state"], "patched")
        added = {k: v for k, v in self.tree().items() if k not in ORIGINAL}
        self.assertEqual(added, {
            os.path.join(poppy.PAKS, "AAA_VietHoaGame_P.pak"): DATA["chapter1.pak"],
            os.path.join(poppy.LAUNCHER_PAKS, "AAA_VietHoaGame_P.pak"): DATA["launcher.pak"],
            os.path.join(poppy.LAUNCHER_PAKS, "AAA_VietHoaGame_P.utoc"): DATA["launcher.utoc"],
            os.path.join(poppy.LAUNCHER_PAKS, "AAA_VietHoaGame_P.ucas"): DATA["launcher.ucas"]})
        p.restore(self.game, self.logs.append)
        self.assertEqual(self.tree(), ORIGINAL)
        self.assertEqual(p.status(self.game)["state"], "clean")

    def test_without_the_launcher_only_the_chapter_is_patched(self):
        os.remove(os.path.join(self.game, poppy.LAUNCHER_PAKS, poppy.LAUNCHER_BASE))
        p = self.plugin()
        p.install(self.game, self.logs.append)
        self.assertEqual(p.status(self.game)["state"], "patched")
        self.assertEqual(os.listdir(os.path.join(self.game, poppy.LAUNCHER_PAKS)), [])

    def test_chapter_two_is_patched_when_it_is_installed_later(self):
        p = self.plugin()
        p.install(self.game, self.logs.append)
        base = os.path.join(self.game, poppy.CHAPTER2_PAKS, poppy.CHAPTER2_BASE)
        write(base, b"two")                             # Steam downloads the second chapter afterwards
        self.assertEqual(p.status(self.game)["state"], "clean")
        p.install(self.game, self.logs.append)
        self.assertEqual(p.status(self.game)["state"], "patched")
        added = os.path.join(self.game, poppy.CHAPTER2_PAKS, "AAA_VietHoaGame_P.pak")
        self.assertEqual(read(added), DATA["chapter2.pak"])
        p.restore(self.game, self.logs.append)
        self.assertEqual(self.tree(), {**ORIGINAL, os.path.relpath(base, self.game): b"two"})

    def test_chapter_three_is_patched_where_it_is_installed_and_removed_again(self):
        p = self.plugin()
        base = os.path.join(self.game, poppy.CHAPTER3_PAKS, poppy.CHAPTER3_BASE)
        write(base, b"three")
        p.install(self.game, self.logs.append)
        self.assertEqual(p.status(self.game)["state"], "patched")
        added = os.path.join(self.game, poppy.CHAPTER3_PAKS, "AAA_VietHoaGame_P.pak")
        self.assertEqual(read(added), DATA["chapter3.pak"])
        p.restore(self.game, self.logs.append)
        self.assertEqual(self.tree(), {**ORIGINAL, os.path.relpath(base, self.game): b"three"})

    def test_chapters_four_and_five_are_patched_where_installed_and_removed_again(self):
        p = self.plugin()
        bases = {os.path.join(self.game, poppy.CHAPTER4_PAKS, poppy.CHAPTER4_BASE): b"four",
                 os.path.join(self.game, poppy.CHAPTER5_PAKS, poppy.CHAPTER5_BASE): b"five"}
        for base, data in bases.items():
            write(base, data)
        p.install(self.game, self.logs.append)
        self.assertEqual(p.status(self.game)["state"], "patched")
        for folder, name in ((poppy.CHAPTER4_PAKS, "chapter4.pak"), (poppy.CHAPTER5_PAKS, "chapter5.pak"),
                             (poppy.CHAPTER5_PAKS, "chapter5.utoc"), (poppy.CHAPTER5_PAKS, "chapter5.ucas")):
            added = os.path.join(self.game, folder, "AAA_VietHoaGame_P" + os.path.splitext(name)[1])
            self.assertEqual(read(added), DATA[name])
        p.restore(self.game, self.logs.append)
        self.assertEqual(self.tree(), {**ORIGINAL, **{os.path.relpath(b, self.game): d for b, d in bases.items()}})

    def test_an_old_or_half_installed_patch_is_reported_and_replaced(self):
        p = self.plugin()
        write(os.path.join(self.game, poppy.PAKS, "AAA_VietHoaGame_P.pak"), b"old")
        self.assertIn("dở dang", p.status(self.game)["note"])
        p.install(self.game, self.logs.append)
        self.assertEqual(p.status(self.game)["state"], "patched")

    def test_a_failed_copy_leaves_nothing_behind(self):
        p = self.plugin()
        real, calls = os.replace, []

        def replace(a, b):
            if str(b).endswith(".utoc"):
                raise OSError("disk full")
            calls.append(b)
            real(a, b)
        with mock.patch.object(poppy.os, "replace", replace), self.assertRaises(PatchError):
            p.install(self.game, self.logs.append)
        self.assertTrue(calls)
        self.assertEqual(self.tree(), ORIGINAL)

    def test_nothing_happens_while_the_game_runs(self):
        p = self.plugin()
        p.running = lambda: True
        for act in (p.install, p.restore):
            with self.assertRaises(PatchError):
                act(self.game, self.logs.append)
        self.assertEqual(self.tree(), ORIGINAL)

    def test_a_long_executable_name_is_recognised(self):
        def tasklist(cmd, **kw):                # the default table format cuts names at 25 characters, CSV does not
            name = cmd[2].split(" eq ")[1]
            return mock.Mock(stdout='"%s","1"' % name if "CSV" in cmd else name[:25] + " 1")
        with mock.patch.object(plugins.subprocess, "run", tasklist):
            self.assertTrue(plugins.process_running("Poppy_Playtime-Win64-Shipping.exe"))


class PoppyData(unittest.TestCase):
    def rows(self, chapter=1):
        with open(os.path.join(GAME_DATA, "strings_vi.csv"), encoding="utf-8-sig", newline="") as f:
            return [r for r in csv.DictReader(f)
                    if (int(r["term"][2]) if r["term"].startswith(("ch2/", "ch3/", "ch4/", "ch5/")) else 1) == chapter]

    def chapter(self, name="chapter1.pak"):
        pak = ue_pak.Pak(os.path.join(GAME_DATA, "data", name))
        self.addCleanup(pak.f.close)
        files = {}
        for path, e in pak.entries.items():          # version 3: block offsets count from the start of the file
            if not e["method"]:
                files[path] = pak.read(path)
                continue
            out = bytearray()
            for start, end in e["blocks"]:
                pak.f.seek(start)
                out += zlib.decompress(pak.f.read(end - start))
            self.assertEqual(len(out), e["usize"], path)
            files[path] = bytes(out)
        return files

    def test_every_line_is_translated_and_keeps_tags_and_variables(self):
        rows = self.rows() + self.rows(2) + self.rows(3)
        self.assertEqual((len(self.rows()), len(self.rows(2)), len(self.rows(3))), (236, 463, 1309))
        self.assertEqual(len({r["term"] for r in rows}), len(rows))
        # <html>, {variables}, [actor], printf codes and the "~1,1,0,1,1,word~" colour markers of animated text
        token = re.compile(r"<[^>]*>|\{[^}]*\}|\[\w+\]|~(?:\d,)*|\r\n|\n|%\w|\t")
        for r in rows:
            en, vi = r["english"], r["vietnamese"]
            self.assertTrue(vi.strip(), r["term"])
            self.assertEqual(sorted(token.findall(en)), sorted(token.findall(vi)), r["term"])

    def test_chapters_four_and_five_keep_tags_and_variables(self):
        rows = self.rows(4) + self.rows(5)
        self.assertEqual((len(self.rows(4)), len(self.rows(5))), (2090, 1759))
        self.assertEqual(len({r["term"] for r in rows}), len(rows))
        # as above, but a [sound cue] is translated too: only the brackets themselves have to stay
        token = re.compile(r"<[^>]*>|\{[^}]*\}|\r\n|\n|%\w|\t|\[|\]")
        for r in rows:
            en, vi = r["english"], r["vietnamese"]
            self.assertTrue(vi.strip(), r["term"])
            self.assertEqual(sorted(token.findall(en)), sorted(token.findall(vi)), r["term"])

    def test_the_shipped_paks_hold_chapters_four_and_five(self):
        for number, project, fonts, targets in (
                (4, "ch4_pro", "Plugins/PoppyPlugin/Content/UI/Foundation/Fonts", ("Game",)),
                (5, "ch5_pro", "Plugins/PoppySDK/MobUI/Content/UI_ch4/Foundation/Fonts", ("Game", "Dialogue"))):
            files = self.chapter("chapter%d.pak" % number)
            faces = [f"{project}/{fonts}/VCROSDMonoRUS/vcrosdmonorus_vhsicons.ufont",
                     f"{project}/{fonts}/VideoTypeAdjusted/VideotypeAdjusted.ufont"]
            tables = {t: f"{project}/Content/Localization/{t}/en/{t}.locres" for t in targets}
            self.assertEqual(sorted(files), sorted(faces + list(tables.values())))
            shown = {}
            for target, path in tables.items():
                for namespace, key, text in ue_locres.Locres(files[path]).items():
                    shown[f"ch{number}/{target}/{namespace}/{key}"] = text
            for r in self.rows(number):
                self.assertEqual(shown[r["term"]], r["vietnamese"], r["term"])
            for path in faces:
                data = files[path]
                if number == 5:                         # Chapter 5 stores a font behind its length
                    data, tail = poppy_font.unwrap(data)
                    self.assertTrue(tail, path)
                font = TTFont(io.BytesIO(data))
                glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
                self.assertEqual([c for c in poppy_font.LETTERS if ord(c) not in cmap], [], path)
                bounds = {}
                for c in "go":
                    pen = BoundsPen(glyphs)
                    glyphs[cmap[ord(c)]].draw(pen)
                    bounds[c] = pen.bounds[1]
                self.assertLess(bounds["g"], bounds["o"], path)         # a g with a tail, not a 9

    def test_chapter_five_ships_the_empty_container_its_pak_needs(self):
        toc = read(os.path.join(GAME_DATA, "data", "chapter5.utoc"))
        self.assertEqual((toc[:16], toc[16], len(toc)), (b"-==--==--==--==-", 8, 144))
        self.assertEqual(struct.unpack_from("<III", toc, 20), (144, 0, 0))      # header size, no chunks, no blocks
        self.assertEqual(read(os.path.join(GAME_DATA, "data", "chapter5.ucas")), b"")

    def test_the_shipped_pak_holds_the_translation(self):
        files = self.chapter()
        locres = ue_locres.Locres(files["Poppy_Playtime/Content/Localization/Game/en/Game.locres"])
        shown = {"locres#" + key: text for _, key, text in locres.items()}
        inside = set()
        for path in files:
            if path.endswith(".uasset") and path[:-7] + ".uexp" in files and ("LoreBP" in path or "PlayMenu" in path):
                package = ue_package.Package(files[path], files[path[:-7] + ".uexp"])
                inside.update(text for _, _, text in package.strings())
        for r in self.rows():
            kind = r["term"].split("#")[0]
            if kind == "locres":
                self.assertEqual(shown[r["term"]], r["vietnamese"], r["term"])
            elif kind in ("TV_LoreBP", "PlayMenu"):
                self.assertIn(r["vietnamese"], inside, r["term"])
            elif kind == "texture":
                asset = "Poppy_Playtime/Content/" + r["term"].split("#")[1]
                self.assertIn(asset + ".uexp", files, r["term"])
                self.assertIn(asset + ".uasset", files, r["term"])

    def test_the_shipped_pak_holds_chapter_two(self):
        files = self.chapter("chapter2.pak")
        inside, code = {}, {}
        for path in files:
            stem, ext = os.path.splitext(path)
            if ext not in (".uasset", ".umap") or "EngineFonts" in path or "Texture" in path:
                continue
            name = stem.rsplit("/", 1)[-1]
            package = ue_package.Package(files[path], files[stem + ".uexp"], localised=True)
            inside.setdefault(name, set()).update(text for _, _, text in package.strings())
            for e in package.exports:
                data = package.ue[e["start"]:e["start"] + e["size"]]
                at = poppy2_code.find_script(data) if e["name"].startswith("ExecuteUbergraph") \
                    or e["name"] == "DownPlayer" else None
                if at is not None:                      # the rewritten code still reads back to its own size
                    memory, storage = struct.unpack_from("<ii", data, at)
                    reader, _ = poppy2_code.walk(data[at + 8:at + 8 + storage])
                    self.assertEqual(reader.m, memory, path)
                    code.setdefault(name, set()).update(text for _, _, text in reader.strings)
        for r in self.rows(2):
            name, where = r["term"][len("ch2/"):].split("#", 1)
            if name == "texture":
                self.assertTrue(any(p.endswith("/" + where + ".uexp") for p in files), r["term"])
            elif "#" in where:
                self.assertIn(r["vietnamese"], code[name], r["term"])
            else:
                self.assertIn(r["vietnamese"], inside[name], r["term"])

    def test_chapter_two_no_longer_throws_away_the_subtitle_row(self):
        files = self.chapter("chapter2.pak")
        path = next(p for p in files if p.endswith("/SettingsMenu.uasset"))
        package = ue_package.Package(files[path], files[path[:-7] + ".uexp"], localised=True)
        export = next(e for e in package.exports if e["name"].startswith("ExecuteUbergraph"))
        data = package.ue[export["start"]:export["start"] + export["size"]]
        at = poppy2_code.find_script(data)
        memory, storage = struct.unpack_from("<ii", data, at)
        code = data[at + 8:at + 8 + storage]
        reader, statements = poppy2_code.walk(code)
        self.assertEqual(reader.m, memory)

        def calls(widget):
            want = [struct.pack("<ii", package.names.index(n), 0) for n in (widget, "RemoveFromParent")]
            return sum(all(w in code[start:stop] for w in want) for start, stop, _, _ in statements)

        self.assertEqual(calls("SubtitlesBox"), 0)              # the game removes it: no way to switch subtitles on
        for widget in ("EssentialSoundBox", "AmbientSoundBox", "DialogueSoundBox", "BackButton"):
            self.assertEqual(calls(widget), 1, widget)          # the rest of the screen is as the game had it

    def test_chapter_two_never_switches_subtitles_off_behind_the_players_back(self):
        files = self.chapter("chapter2.pak")
        path = next(p for p in files if p.endswith("/SettingsMenu.uasset"))
        package = ue_package.Package(files[path], files[path[:-7] + ".uexp"], localised=True)
        export = next(e for e in package.exports if e["name"].startswith("ExecuteUbergraph"))
        data = package.ue[export["start"]:export["start"] + export["size"]]
        # EX_VirtualFunction "Set Language" with a literal first argument: the reset button and the language list
        # (the checkbox passes its own state)
        call = b"\x45" + struct.pack("<ii", package.names.index("Set Language"), 0)
        self.assertEqual(data.count(call + b"\x28"), 0)         # EX_False: the game switches subtitles off
        self.assertEqual(data.count(call + b"\x27"), 2)         # EX_True

    def test_the_sign_font_of_chapter_two_has_every_vietnamese_letter(self):
        files = self.chapter("chapter2.pak")
        ue = files["Engine/Content/EngineFonts/RobotoDistanceField.uexp"]
        count, = struct.unpack_from("<i", ue, 33)
        for c in "ẠẢẤẦẨẪẬĐỂỆỜỢỰỸạảấđểệờợựỹ":
            self.assertLess(ord(c), count)
            _, _, width, height = struct.unpack_from("<iiii", ue, 86 + ord(c) * 21)
            self.assertTrue(width and height, c)

    def outline_fonts(self):
        """{file name: font bytes} of both chapters, without the pixel faces"""
        fonts = {}
        for name in ("chapter1.pak", "chapter2.pak"):
            for path, data in self.chapter(name).items():
                if path.endswith(".ufont") and "Engine/" not in path and "VCR" not in path:
                    fonts[path.rsplit("/", 1)[-1]] = data
        return fonts

    def test_i_with_a_tone_mark_has_lost_its_dot(self):
        for name, data in self.outline_fonts().items():
            glyphs = TTFont(io.BytesIO(data)).getGlyphSet()
            cmap = TTFont(io.BytesIO(data)).getBestCmap()
            for c in "ìíỉĩÌÍỈĨ":
                pen = DecomposingRecordingPen(glyphs)
                glyphs[cmap[ord(c)]].draw(pen)
                loops, points = [], []
                for op, args in pen.value:
                    points += [a for a in args if a]
                    if op in ("closePath", "endPath"):
                        xs, ys = zip(*points)
                        loops.append((min(xs), min(ys), max(xs), max(ys)))
                        points = []
                stem = max(loops, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
                self.assertEqual(len([b for b in loops if b[1] > stem[3]]), 1, "%s %s" % (name, c))

    def test_the_bar_of_d_crosses_the_stem_without_cutting_it(self):
        def ink(font, c):
            picture = Image.new("L", (500, 500), 0)
            ImageDraw.Draw(picture).text((100, 100), c, font=font, fill=255)
            return {(x, y) for y in range(500) for x in range(500) if picture.getpixel((x, y)) > 127}

        def stem(pixels):
            """(left, right) columns of the longest upright stroke"""
            runs = {}
            for x in {x for x, _ in pixels}:
                ys, best, run = sorted(y for u, y in pixels if u == x), 0, 0
                for i, y in enumerate(ys):
                    run = run + 1 if i and y == ys[i - 1] + 1 else 1
                    best = max(best, run)
                runs[x] = best
            longest = max(runs, key=runs.get)
            left = right = longest
            while runs.get(left - 1, 0) >= runs[longest] * 0.8:
                left -= 1
            while runs.get(right + 1, 0) >= runs[longest] * 0.8:
                right += 1
            return left, right

        for name, data in self.outline_fonts().items():
            font = ImageFont.truetype(io.BytesIO(data), 200, layout_engine=ImageFont.Layout.BASIC)
            for c in "đĐ":
                barred = ink(font, c)
                base = min((ink(font, b) for b in "dD"), key=lambda p: len(p - barred))
                self.assertLess(len(base - barred), 60, "%s %s has a hole" % (name, c))   # a few edge pixels
                left, right = stem(base)
                added = {x for x, _ in barred - base}
                middle = (min(x for x, _ in base) + max(x for x, _ in base)) / 2
                outside = added and (min(added) < left if (left + right) / 2 < middle else max(added) > right)
                self.assertTrue(outside, "%s %s misplaced" % (name, c))

    def test_the_pixel_g_has_a_tail_so_it_does_not_read_as_a_nine(self):
        faces = {}
        for name in ("chapter1.pak", "chapter2.pak"):
            for path, data in self.chapter(name).items():
                if path.endswith(".ufont") and "VCR" in path:
                    faces[name] = data
        ucas = read(os.path.join(GAME_DATA, "data", "launcher.ucas"))
        faces["launcher"] = ucas[re.search(rb"\x00\x01\x00\x00\x00[\x08-\x20]", ucas).start():]
        self.assertEqual(sorted(faces), ["chapter1.pak", "chapter2.pak", "launcher"])
        for name, data in faces.items():
            font = TTFont(io.BytesIO(data))
            glyphs, cmap = font.getGlyphSet(), font.getBestCmap()

            def bottom(c):
                pen = BoundsPen(glyphs)
                glyphs[cmap[ord(c)]].draw(pen)
                return pen.bounds[1]

            self.assertLess(bottom("g"), bottom("o"), name)

    def test_the_shipped_pak_holds_chapter_three(self):
        files = self.chapter("chapter3.pak")
        content = "Playtime_Chapter3/Content/"
        self.assertEqual(sorted(files), sorted(content + rel for rel in (
            "Localization/Game/en/Game.locres", "UI/Fonts/Pixellari_Regular.ufont",
            "UI/Fonts/VCR_OSD_MONO_1_001.ufont", "Blueprints/Interface/Fonts/VCR_OSD_MONO_1_001.ufont")))
        locres = ue_locres.Locres(files[content + "Localization/Game/en/Game.locres"])
        shown = {"ch3/" + key: text for _, key, text in locres.items()}
        rows = self.rows(3)
        self.assertEqual(shown, {r["term"]: r["vietnamese"] for r in rows})
        self.assertIn("CHƯƠNG 3", shown.values())
        for path, data in files.items():
            if path.endswith(".ufont"):
                cmap = TTFont(io.BytesIO(data)).getBestCmap()
                self.assertEqual([c for c in poppy_font.LETTERS if ord(c) not in cmap], [], path)

    def test_the_launcher_files_hold_its_words(self):
        pak = read(os.path.join(GAME_DATA, "data", "launcher.pak"))
        words = [r["vietnamese"] for r in self.rows() if r["term"].startswith("launcher#")]
        self.assertTrue(words)
        for text in words:
            self.assertIn(text.encode("utf-16le"), pak, text)
        for name in ("launcher.utoc", "launcher.ucas"):
            self.assertTrue(os.path.getsize(os.path.join(GAME_DATA, "data", name)), name)


if __name__ == "__main__":
    unittest.main()
