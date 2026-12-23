"""ReStory: Vietnamese is added next to the game's languages, and restore returns the exact originals."""
import csv
import io
import json
import os
import re
import struct
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_gamedata import ROOT, Case, read, write  # noqa: E402

from core.plugins import PatchError, restory  # noqa: E402
import restory_build  # noqa: E402

GAME_DATA = os.path.join(ROOT, "app", "games", "restory")
VI = {"ui": {"ID": "Vietnamese", "PLAY": "Chơi"}, "dialogue": {"Hi!": "Chào!"}}
TEXT = restory.BUNDLES + "/restory.data_assets_all_abc.bundle"
FONTS = restory.BUNDLES + "/restory.fonts_assets_all_def.bundle"
JSON = b'{\n  "English": {\n    "ID": "English",\n    "PLAY": "Play",\n    "NEW": "New"\n  }\n}'
ORIGINAL = {
    restory.ASSETS: b"assets",
    TEXT: b"text bundle",
    FONTS: b"font bundle",
    restory.CATALOG: b"head" + struct.pack("<II", 111, 333) + b"tail",
}
CRC = {b"text bundle": 111, b"new text": 222, b"font bundle": 333, b"new fonts": 444}


def fonts(languages):
    return (b"head\x06" + struct.pack("<q", len(languages))
            + b"".join(restory._font_entry(k, v) for k, v in languages) + b"\x07\x05")


class Restory(Case):
    def setUp(self):
        super().setUp()
        self.game = os.path.join(self.root, "game")
        for rel, data in ORIGINAL.items():
            write(os.path.join(self.game, rel), data)
        write(os.path.join(self.game, "Restory.exe"), b"exe")
        for name, fake in (("patch_text_bundle", lambda data, vi: (b"new text", [10, 30], ((2, 1), (1, 0)))),
                           ("patch_assets", lambda data, vi, langs: b"new assets" + restory.SECTION),
                           ("patch_font_bundle", lambda data, pixel: b"new fonts"),
                           ("_bundle_crc", CRC.__getitem__)):
            patcher = mock.patch.object(restory, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def plugin(self):
        profile, net, _meta, _url = self.published(game_id="restory", plugin="restory", files={
            restory.VI: json.dumps(VI).encode(), restory.PIXEL: b"font"})
        p = restory.Plugin(dict(profile, exe="Restory.exe"))
        p.state_dir = os.path.join(self.root, "state")
        p._data = self.data(profile, net)
        p.running = lambda: False
        return p

    def file(self, rel):
        return read(os.path.join(self.game, rel))

    def test_install_changes_the_four_files_and_restore_returns_them(self):
        p = self.plugin()
        self.assertTrue(p.valid_dir(self.game))
        self.assertEqual(p.status(self.game)["state"], "clean")
        p.install(self.game, self.logs.append)
        self.assertEqual(p.status(self.game)["state"], "patched")
        self.assertEqual(self.file(TEXT), b"new text")
        self.assertEqual(self.file(FONTS), b"new fonts")
        self.assertEqual(self.file(restory.CATALOG), b"head" + struct.pack("<II", 222, 444) + b"tail")
        p.restore(self.game, self.logs.append)
        for rel, data in ORIGINAL.items():
            self.assertEqual(self.file(rel), data, rel)
        self.assertEqual(p.status(self.game)["state"], "clean")

    def test_an_update_that_renames_a_bundle_is_left_alone(self):
        p = self.plugin()
        p.install(self.game, self.logs.append)
        os.remove(os.path.join(self.game, TEXT))
        newer = restory.BUNDLES + "/restory.data_assets_all_fff.bundle"
        write(os.path.join(self.game, newer), b"updated")
        self.assertIn("một phần", p.status(self.game)["note"])
        p.restore(self.game, self.logs.append)
        self.assertEqual(self.file(newer), b"updated")
        self.assertFalse(os.path.exists(os.path.join(self.game, TEXT)))
        self.assertEqual(self.file(FONTS), ORIGINAL[FONTS])

    def test_nothing_is_written_when_the_game_does_not_match(self):
        write(os.path.join(self.game, restory.CATALOG), b"another catalog")
        with self.assertRaises(PatchError):
            self.plugin().install(self.game, self.logs.append)
        for rel in (restory.ASSETS, TEXT, FONTS):
            self.assertEqual(self.file(rel), ORIGINAL[rel])

    def test_a_patch_without_backups_is_reported_not_touched(self):
        p = self.plugin()
        p.install(self.game, self.logs.append)
        os.remove(os.path.join(p.state_dir, "manifest.json"))
        self.assertEqual(p.status(self.game)["state"], "foreign")
        with self.assertRaises(PatchError):
            p.restore(self.game, self.logs.append)


class RestoryFormat(unittest.TestCase):
    def test_the_vietnamese_section_leaves_the_rest_untouched(self):
        out, done, missing = restory.add_section(JSON, VI["ui"])
        self.assertTrue(out.startswith(JSON[:-2]))
        self.assertIn(restory.SECTION, out)
        self.assertEqual((done, missing), (2, 1))
        langs = json.loads(out)
        self.assertEqual(langs["Vietnamese"], {"ID": "Vietnamese", "PLAY": "Chơi", "NEW": "New"},
                         "a line without a translation shows the English one")
        self.assertEqual(langs["English"], json.loads(JSON)["English"])
        for bad in (out, b"{}", b"not json"):
            with self.assertRaises(PatchError):
                restory.add_section(bad, VI["ui"])

    def test_the_language_joins_the_list(self):
        raw = b"name" + struct.pack("<3i", 2, 10, 30) + b"tail"
        self.assertEqual(restory.add_language(raw, [10, 30]), b"name" + struct.pack("<4i", 3, 10, 30, 39) + b"tail")
        for langs in ([10, 39], [10]):
            with self.assertRaises(PatchError):
                restory.add_language(raw, langs)

    def test_vietnamese_uses_the_font_of_english(self):
        self.assertEqual(restory.add_font_entry(fonts([(10, 0), (22, 1)])), fonts([(10, 0), (22, 1), (39, 0)]))
        for bad in (fonts([(10, 0), (39, 0)]), fonts([(22, 1)]), b"", fonts([(10, 0), (22, 1)])[:-20]):
            with self.assertRaises(PatchError):
                restory.add_font_entry(bad)

    def test_dialogue_gets_a_vietnamese_field(self):
        def entry(*fields):
            return {"fields": [{"title": t, "value": v, "type": 4, "typeString": "L"} for t, v in fields]}
        tree = {"conversations": [{"dialogueEntries": [entry(("en", "Hi!")), entry(("en", "Bye!")), entry(("x", ""))]}]}
        self.assertEqual(restory.add_dialogue(tree, VI["dialogue"]), (1, 1))
        entries = tree["conversations"][0]["dialogueEntries"]
        self.assertEqual(entries[0], entry(("en", "Hi!"), ("vi", "Chào!")))
        self.assertEqual(entries[1], entry(("en", "Bye!"), ("vi", "Bye!")))
        self.assertEqual(entries[2], entry(("x", "")))


class RestoryTranslation(unittest.TestCase):
    def rows(self):
        with open(os.path.join(GAME_DATA, "strings_vi.csv"), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def test_every_line_is_translated_and_keeps_tags_and_variables(self):
        rows = self.rows()
        self.assertEqual(len(rows), 3265)
        self.assertEqual(len({r["term"] for r in rows}), len(rows))
        token = re.compile(r"<[^>]*>|\{[^}]*\}|\n|¥\d+")
        for r in rows:
            en, vi = r["english"], r["vietnamese"]
            self.assertEqual(bool(en), bool(vi), r["term"])
            self.assertEqual(sorted(token.findall(en)), sorted(token.findall(vi)), r["term"])
            self.assertFalse(re.search("[а-яА-Я]", vi), r["term"])

    def test_shipped_data_matches_the_table(self):
        with open(os.path.join(GAME_DATA, "data", restory.VI), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data, restory_build.build(os.path.join(GAME_DATA, "strings_vi.csv")))
        self.assertEqual((data["ui"]["ID"], data["ui"]["UI_LANGUAGE_SELECTOR"]), ("Vietnamese", "Tiếng Việt"))

    def test_the_pixel_font_has_every_letter_and_its_own_name(self):
        from fontTools.ttLib import TTFont
        font = TTFont(io.BytesIO(read(os.path.join(GAME_DATA, "data", restory.PIXEL))))
        have = font.getBestCmap()
        letters = "ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ"
        self.assertEqual([c for c in letters + letters.upper() if ord(c) not in have], [])
        self.assertNotIn("Press Start", font["name"].getDebugName(1))      # the OFL reserves the original's name


if __name__ == "__main__":
    unittest.main()
