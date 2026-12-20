"""Ant Mill Inc: the pt-BR dialogue and table are replaced, the label renamed, and restore returns the exact originals."""
import csv
import json
import os
import re
import struct
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_gamedata import ROOT, Case, read, write  # noqa: E402

from core.plugins import PatchError, ant_mill  # noqa: E402
import antmill_build  # noqa: E402

GAME_DATA = os.path.join(ROOT, "app", "games", "ant-mill")
VI = {"table": {"menu.play": "CHƠI"}, "yarn": {"line:hi": "Worm: Cho ăn..."}}


def text(s):
    b = s.encode("utf-8")
    return struct.pack("<i", len(b)) + b + b"\0" * (-len(b) % 4)


def lines_object(locale, lines):
    """Byte for byte what the game stores: ids, then each line followed by 24 bytes of its own, then 8 closing bytes."""
    n = struct.pack("<i", len(lines))
    return (b"\x07" * 28 + text(locale) + n + b"".join(text(k) for k in lines)
            + n + b"".join(text(v) + bytes(24) for v in lines.values()) + bytes(8))


def assets(objects):
    """A minimal Unity serialized file (version 22) holding the given objects."""
    doff = 48 + 24 * len(objects) + 16
    table, body = b"", b""
    for i, obj in enumerate(objects):
        body += b"\0" * (-len(body) % 16)
        table += struct.pack("<qqIi", i + 1, len(body), len(obj), 0)
        body += obj
    head = bytearray(48)
    struct.pack_into(">I", head, 8, 22)
    struct.pack_into(">qq", head, 24, doff + len(body), doff)
    return bytes(head) + table + b"\0" * 16 + body


ASSETS = assets([lines_object("en", {"line:hi": "Worm: Feed...", "line:new": "Worm: More."}),
                 lines_object("pt-BR", {"line:hi": "Worm: Coma...", "line:new": "Worm: Mais."})])
ORIGINAL = {
    ant_mill.BUNDLE: b"bundle-ptbr" * 10,
    ant_mill.ASSETS: ASSETS,
    ant_mill.CATALOG: b"head" + struct.pack("<I", 111) + b"tail",
    ant_mill.METADATA: b"..." + ant_mill.OLD_LABEL + b"...",
}


class AntMill(Case):
    def setUp(self):
        super().setUp()
        self.game = os.path.join(self.root, "game")
        for rel, data in ORIGINAL.items():
            write(os.path.join(self.game, rel), data)
        write(os.path.join(self.game, ant_mill.BUNDLE_EN), b"en")
        write(os.path.join(self.game, ant_mill.SHARED), b"keys")
        write(os.path.join(self.game, "Ant Mill Inc.exe"), b"exe")
        for name, fake in (("patch_bundle", lambda data, en, shared, table: (b"new bundle", 1, 0)),
                           ("_bundle_crc", lambda data: 222 if data == b"new bundle" else 111)):
            patcher = mock.patch.object(ant_mill, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def plugin(self, vi=VI):
        profile, net, _meta, _url = self.published(game_id="ant", plugin="ant_mill",
                                                   files={ant_mill.VI: json.dumps(vi).encode()})
        p = ant_mill.Plugin(dict(profile, exe="Ant Mill Inc.exe"))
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
        self.assertEqual(self.file(ant_mill.BUNDLE), b"new bundle")
        self.assertEqual(self.file(ant_mill.CATALOG), b"head" + struct.pack("<I", 222) + b"tail")
        self.assertEqual(self.file(ant_mill.METADATA), b"..." + ant_mill.NEW_LABEL + b"...")
        patched = self.file(ant_mill.ASSETS)
        self.assertEqual(ant_mill.read_lines(patched, "pt-BR")[2],
                         {"line:hi": "Worm: Cho ăn...", "line:new": "Worm: More."},
                         "a line without a translation shows the English one")
        self.assertEqual(ant_mill.read_lines(patched, "en")[2], ant_mill.read_lines(ASSETS, "en")[2])
        p.restore(self.game, self.logs.append)
        for rel, data in ORIGINAL.items():
            self.assertEqual(self.file(rel), data, rel)
        self.assertEqual(p.status(self.game)["state"], "clean")

    def test_a_game_update_is_not_overwritten_by_an_old_backup(self):
        p = self.plugin()
        p.install(self.game, self.logs.append)
        updated = assets([lines_object("en", {"line:hi": "Worm: Feed me."}),
                          lines_object("pt-BR", {"line:hi": "Worm: Coma."})])
        write(os.path.join(self.game, ant_mill.ASSETS), updated)
        status = p.status(self.game)
        self.assertEqual(status["state"], "clean")
        self.assertIn("một phần", status["note"])
        p.restore(self.game, self.logs.append)
        self.assertEqual(self.file(ant_mill.ASSETS), updated)
        self.assertEqual(self.file(ant_mill.METADATA), ORIGINAL[ant_mill.METADATA])

    def test_dialogue_is_written_back_in_the_games_own_layout(self):
        obj = lines_object("pt-BR", {"line:a": "Worm: Um.", "line:b": "Worm: Dois."})
        head, name, lines, tail = ant_mill.parse_lines(obj)
        self.assertEqual(lines, {"line:a": "Worm: Um.", "line:b": "Worm: Dois."})
        self.assertEqual(ant_mill.build_lines(head, name, lines, tail), obj)
        self.assertEqual(ant_mill.build_lines(head, name, {"line:a": "Worm: Một.", "line:b": "Worm: Hai."}, tail),
                         lines_object("pt-BR", {"line:a": "Worm: Một.", "line:b": "Worm: Hai."}))
        with self.assertRaises(PatchError):                 # per-line data we do not know: refuse, never guess
            ant_mill.parse_lines(obj[:-9] + b"\x01" + obj[-8:])

    def test_nothing_is_written_when_the_game_does_not_match(self):
        write(os.path.join(self.game, ant_mill.CATALOG), b"another catalog")
        p = self.plugin()
        with self.assertRaises(PatchError):
            p.install(self.game, self.logs.append)
        self.assertEqual(self.file(ant_mill.BUNDLE), ORIGINAL[ant_mill.BUNDLE])
        self.assertEqual(self.file(ant_mill.ASSETS), ORIGINAL[ant_mill.ASSETS])
        self.assertEqual(self.file(ant_mill.METADATA), ORIGINAL[ant_mill.METADATA])

    def test_a_patch_without_backups_is_reported_not_touched(self):
        p = self.plugin()
        p.install(self.game, self.logs.append)
        os.remove(os.path.join(p.state_dir, "manifest.json"))
        self.assertEqual(p.status(self.game)["state"], "foreign")
        with self.assertRaises(PatchError):
            p.restore(self.game, self.logs.append)


class AntMillTranslation(unittest.TestCase):
    def rows(self):
        with open(os.path.join(GAME_DATA, "strings_vi.csv"), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def test_every_line_is_translated_and_keeps_tags_and_variables(self):
        rows = self.rows()
        self.assertEqual(len(rows), 1861)
        self.assertEqual(len({r["term"] for r in rows}), len(rows))
        token = re.compile(r"<[^>]*>|\{[^}]*\}|\[[^\]]*\]|\n|\|")
        for r in rows:
            en, vi = r["english"], r["vietnamese"]
            self.assertEqual(bool(en), bool(vi), r["term"])
            if r["term"] != "track.rival":              # "Rival " is a prefix, rendered as a tag in Vietnamese
                self.assertEqual(sorted(token.findall(en)), sorted(token.findall(vi)), r["term"])
            speaker = re.match(r"^\w+: ", en) if r["term"].startswith("line:") else None
            if speaker:
                self.assertTrue(vi.startswith(speaker.group(0)), r["term"])

    def test_shipped_data_matches_the_table(self):
        with open(os.path.join(GAME_DATA, "data", ant_mill.VI), encoding="utf-8") as f:
            self.assertEqual(json.load(f), antmill_build.build(os.path.join(GAME_DATA, "strings_vi.csv")))

    def test_the_new_label_fits_the_old_one(self):
        self.assertEqual(len(ant_mill.NEW_LABEL), len(ant_mill.OLD_LABEL))


if __name__ == "__main__":
    unittest.main()
