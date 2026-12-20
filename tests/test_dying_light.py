"""Dying Light: DataEn.pak and the DLC text files replaced with a backup next to each, the new font file removed again
on restore, other people's files never overwritten."""
import hashlib
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_gamedata import Case, read, write  # noqa: E402

from core.plugins import PatchError, dying_light  # noqa: E402

ORIG = {"DataEn.pak": b"english pak", "DLC1_common_texts_all_DLC1.bin": b"english dlc1",
        "DLC16_common_texts_all_DLC16.bin": b"english dlc16", "DLC16_stadium_texts_all.bin": b"english stadium"}
OURS = {"DataEn.pak": b"vietnamese pak" * 20, "menu_common_PC.rpack": b"fonts" * 50,
        "DLC1_common_texts_all_DLC1.bin": b"vi dlc1", "DLC16_common_texts_all_DLC16.bin": b"vi dlc16",
        "DLC16_stadium_texts_all.bin": b"vi stadium"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


class DyingLight(Case):
    def setUp(self):
        super().setUp()
        self.targets = dying_light.TARGETS
        dying_light.TARGETS = tuple((n, rel, sha(ORIG[n]) if n in ORIG else None) for n, rel, _o in self.targets)
        self.addCleanup(setattr, dying_light, "TARGETS", self.targets)
        self.game = os.path.join(self.root, "game")
        write(os.path.join(self.game, dying_light.EXE), b"exe")
        write(os.path.join(self.game, dying_light.BASE_PAK), b"data0")
        for n, rel, _o in dying_light.TARGETS:
            if n in ORIG:
                write(os.path.join(self.game, *rel.split("/")), ORIG[n])

    def plugin(self, files=None):
        profile, net, _m, _u = self.published(game_id="dl", plugin="dying_light", files=OURS if files is None else files)
        p = dying_light.Plugin(profile)
        p._data = self.data(profile, net)
        p.running = lambda: False
        return p

    def at(self, rel):
        return os.path.join(self.game, *rel.split("/"))

    def test_install_replaces_with_backups_and_restore_puts_the_originals_back(self):
        p = self.plugin()
        self.assertTrue(p.valid_dir(self.game))
        s = p.status(self.game)
        self.assertEqual(s["state"], "clean")
        self.assertEqual(s["ask"]["option"], "modified", "the player is warned before the pak is replaced")
        p.install(self.game, self.logs.append, modified=True)
        self.assertEqual(read(self.at("DW/DataEn.pak")), OURS["DataEn.pak"])
        self.assertEqual(read(self.at("DW/DataEn.pak" + dying_light.BACKUP)), ORIG["DataEn.pak"])
        self.assertEqual(read(self.at("DW/DataEn/Data/menu_common_PC.rpack")), OURS["menu_common_PC.rpack"])
        self.assertEqual(read(self.at("DW_DLC16/DataEn/Data/Maps/stadium_texts_all.bin")), OURS["DLC16_stadium_texts_all.bin"])
        self.assertEqual(p.status(self.game)["state"], "patched")
        p.install(self.game, self.logs.append, modified=True)                       # nothing to do the second time
        p.restore(self.game, self.logs.append)
        for n, rel, _o in dying_light.TARGETS:
            if n in ORIG:
                self.assertEqual(read(self.at(rel)), ORIG[n])
                self.assertFalse(os.path.exists(self.at(rel + dying_light.BACKUP)))
        self.assertFalse(os.path.exists(self.at("DW/DataEn")), "the folder the app made goes again")
        self.assertEqual(p.status(self.game)["state"], "clean")

    def test_without_the_players_consent_nothing_is_touched(self):
        p = self.plugin()
        with self.assertRaises(PatchError):
            p.install(self.game, self.logs.append)
        self.assertEqual(read(self.at("DW/DataEn.pak")), ORIG["DataEn.pak"])
        self.assertFalse(os.path.exists(self.at("DW/DataEn")))

    def test_a_file_that_someone_else_changed_is_not_overwritten(self):
        write(self.at("DW/DataEn.pak"), b"another mod")
        p = self.plugin()
        with self.assertRaises(PatchError):
            p.install(self.game, self.logs.append, modified=True)
        self.assertEqual(read(self.at("DW/DataEn.pak")), b"another mod")
        self.assertFalse(os.path.exists(self.at("DW/DataEn")))
        self.assertIn("mod khác", p.status(self.game)["note"])

    def test_a_dlc_that_is_not_installed_is_skipped(self):
        os.remove(self.at("DW_DLC1/DataEn/Data/Maps/common_texts_all_DLC1.bin"))
        p = self.plugin()
        p.install(self.game, self.logs.append, modified=True)
        self.assertFalse(os.path.exists(self.at("DW_DLC1/DataEn/Data/Maps/common_texts_all_DLC1.bin")))
        self.assertEqual(p.status(self.game)["state"], "patched")

    def test_an_install_that_fails_halfway_leaves_the_game_as_it_was(self):
        p = self.plugin()
        real, calls = p._put, []

        def put(*a, **k):
            calls.append(1)
            if len(calls) == 3:
                raise OSError("disk full")
            return real(*a, **k)
        p._put = put
        with self.assertRaises(PatchError):
            p.install(self.game, self.logs.append, modified=True)
        for n, rel, _o in dying_light.TARGETS:
            if n in ORIG:
                self.assertEqual(read(self.at(rel)), ORIG[n])
                self.assertFalse(os.path.exists(self.at(rel + dying_light.BACKUP)))
        self.assertFalse(os.path.exists(self.at("DW/DataEn")))

    def test_an_older_version_of_ours_is_updated_and_still_restores_the_original(self):
        self.plugin().install(self.game, self.logs.append, modified=True)
        write(self.at("DW/DataEn.pak"), b"an older vietnamese pak")
        p = self.plugin()
        self.assertEqual(p.status(self.game)["state"], "clean")
        p.install(self.game, self.logs.append, modified=True)
        self.assertEqual(read(self.at("DW/DataEn.pak")), OURS["DataEn.pak"])
        p.restore(self.game, self.logs.append)
        self.assertEqual(read(self.at("DW/DataEn.pak")), ORIG["DataEn.pak"])

    def test_restore_after_steam_repaired_the_files_just_drops_the_backups(self):
        p = self.plugin()
        p.install(self.game, self.logs.append, modified=True)
        for n, rel, _o in dying_light.TARGETS:
            if n in ORIG:
                write(self.at(rel), ORIG[n])                # "verify integrity" put the originals back
        p.restore(self.game, self.logs.append)
        self.assertFalse(os.path.exists(self.at("DW/DataEn.pak" + dying_light.BACKUP)))
        self.assertEqual(read(self.at("DW/DataEn.pak")), ORIG["DataEn.pak"])

    def test_a_game_build_other_than_the_one_translated_is_warned_about(self):
        p = self.plugin()
        p.profile["game_build"] = "111"
        acf = os.path.join(self.root, "appmanifest_239140.acf")
        write(acf, '"buildid"\t\t"222"')
        p.profile["steam_appid"] = "239140"
        os.makedirs(os.path.join(self.root, "common"), exist_ok=True)
        game = os.path.join(self.root, "common", "Dying Light")
        os.makedirs(game, exist_ok=True)
        self.assertIn("222", p.warnings("222"))
        self.assertEqual(p.warnings("111"), "")


if __name__ == "__main__":
    unittest.main()
