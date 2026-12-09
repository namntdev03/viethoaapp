"""Resident Evil Requiem: the archive in pak_mods, REFramework installed only on consent, its start-up menu put back
on restore."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_gamedata import Case, read, write  # noqa: E402

from core.plugins import re_requiem  # noqa: E402

DLL = re_requiem.LOADER_DATA[len("data/"):]
PLAYER_CONFIG = ("Camera_FOV=81.000000\nREFrameworkConfig_MenuKey_V2=45\nREFrameworkConfig_MenuOpen=true\n"
                 "REFrameworkConfig_RememberMenuState=false\nScene_TimeScale=1.000000\n")


class ReRequiem(Case):
    def setUp(self):
        super().setUp()
        self.record, re_requiem.RECORD = re_requiem.RECORD, os.path.join(self.root, "state", "re_requiem.json")
        self.game = os.path.join(self.root, "game")
        write(os.path.join(self.game, re_requiem.EXE), b"exe")
        write(os.path.join(self.game, re_requiem.BASE_PAK), b"pak")

    def tearDown(self):
        re_requiem.RECORD = self.record
        super().tearDown()

    def plugin(self):
        profile, net, _meta, _url = self.published(game_id="re", plugin="re_requiem",
                                                   files={re_requiem.NAME: b"vi" * 50, DLL: b"ref" * 40})
        p = re_requiem.Plugin(profile)
        p._data = self.data(profile, net)
        p.running = lambda: False
        return p

    def config(self):
        return os.path.join(self.game, re_requiem.CONFIG)

    def test_install_hides_the_menu_and_restore_puts_everything_back(self):
        write(os.path.join(self.game, re_requiem.LOADER), b"dll")
        write(self.config(), PLAYER_CONFIG.encode())
        p = self.plugin()
        self.assertTrue(p.valid_dir(self.game))
        self.assertEqual(p.status(self.game)["state"], "clean")
        p.install(self.game, self.logs.append)
        self.assertEqual(read(os.path.join(self.game, "pak_mods", re_requiem.NAME)), b"vi" * 50)
        cfg = read(self.config()).decode()
        self.assertIn("REFrameworkConfig_RememberMenuState=true\n", cfg)
        self.assertIn("REFrameworkConfig_MenuOpen=false\n", cfg)
        self.assertIn("Camera_FOV=81.000000\n", cfg)
        s = p.status(self.game)
        self.assertEqual((s["state"], s["warn"], s["warn_action"], s["ask"]), ("patched", "", None, None))
        p.restore(self.game, self.logs.append)
        self.assertEqual(read(self.config()).decode(), PLAYER_CONFIG)
        self.assertEqual(read(os.path.join(self.game, re_requiem.LOADER)), b"dll", "the player's REFramework stays")
        self.assertFalse(os.path.exists(os.path.join(self.game, "pak_mods")), "the app made pak_mods, so it goes")

    def test_a_menu_setting_the_player_chose_is_left_alone(self):
        write(os.path.join(self.game, re_requiem.LOADER), b"dll")
        chosen = PLAYER_CONFIG.replace("RememberMenuState=false", "RememberMenuState=true")
        write(self.config(), chosen.encode())
        os.makedirs(os.path.join(self.game, "pak_mods", "other"))
        p = self.plugin()
        p.install(self.game, self.logs.append)
        self.assertEqual(read(self.config()).decode(), chosen)
        p.restore(self.game, self.logs.append)
        self.assertEqual(read(self.config()).decode(), chosen)
        self.assertTrue(os.path.isdir(os.path.join(self.game, "pak_mods", "other")))

    def test_a_menu_setting_changed_after_install_is_kept(self):
        write(os.path.join(self.game, re_requiem.LOADER), b"dll")
        write(self.config(), PLAYER_CONFIG.encode())
        p = self.plugin()
        p.install(self.game, self.logs.append)
        changed = read(self.config()).decode().replace("MenuOpen=false", "MenuOpen=true")
        write(self.config(), changed.encode())
        p.restore(self.game, self.logs.append)
        self.assertEqual(read(self.config()).decode(), changed)

    def test_without_consent_reframework_is_not_installed(self):
        p = self.plugin()
        s = p.status(self.game)
        self.assertEqual((s["ask"]["option"], s["warn_action"]["option"]), ("loader", "loader"))
        p.install(self.game, self.logs.append)                          # the player chose "only the translation"
        self.assertFalse(os.path.exists(os.path.join(self.game, re_requiem.LOADER)))
        cfg = read(self.config()).decode()                              # ready for REFramework's first start
        self.assertEqual(cfg, "REFrameworkConfig_RememberMenuState=true\nREFrameworkConfig_MenuOpen=false\n")
        s = p.status(self.game)
        self.assertEqual(s["state"], "patched")
        self.assertIn("REFramework", s["warn"])
        p.install(self.game, self.logs.append, loader=True)             # later, from the warning's button
        self.assertEqual(read(os.path.join(self.game, re_requiem.LOADER)), b"ref" * 40)
        s = p.status(self.game)
        self.assertEqual((s["state"], s["warn"], s["warn_action"], s["ask"]), ("patched", "", None, None))

    def test_reframework_installed_with_the_translation_and_removed_with_it(self):
        p = self.plugin()
        p.install(self.game, self.logs.append, loader=True)
        self.assertEqual(read(os.path.join(self.game, re_requiem.LOADER)), b"ref" * 40)
        self.assertEqual(read(os.path.join(self.game, "pak_mods", re_requiem.NAME)), b"vi" * 50)
        self.assertFalse(any(n.endswith(".tmp") for n in os.listdir(self.game)))
        p.restore(self.game, self.logs.append)
        self.assertEqual(sorted(os.listdir(self.game)), sorted([re_requiem.BASE_PAK, re_requiem.EXE]))

    def test_reframework_the_player_replaced_is_kept_on_restore(self):
        p = self.plugin()
        p.install(self.game, self.logs.append, loader=True)
        write(os.path.join(self.game, re_requiem.LOADER), b"newer build")
        p.restore(self.game, self.logs.append)
        self.assertEqual(read(os.path.join(self.game, re_requiem.LOADER)), b"newer build")

    def test_an_existing_reframework_is_never_overwritten(self):
        write(os.path.join(self.game, re_requiem.LOADER), b"dll")
        p = self.plugin()
        p.install(self.game, self.logs.append, loader=True)
        self.assertEqual(read(os.path.join(self.game, re_requiem.LOADER)), b"dll")
        p.restore(self.game, self.logs.append)
        self.assertEqual(read(os.path.join(self.game, re_requiem.LOADER)), b"dll")


if __name__ == "__main__":
    unittest.main()
