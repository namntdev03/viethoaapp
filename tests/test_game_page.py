"""The game page shows step cards, the Steam build, the free space and what happens to the original files:
every built-in game must give it those, and none of it may claim more than the plugin does."""
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))

import server  # noqa: E402
from core import plugins, registry  # noqa: E402


def built_in():
    return [p for p in registry.list_profiles() if p["_builtin"]]


class Steps(unittest.TestCase):
    def test_every_game_has_titled_steps_with_icons_the_page_can_draw(self):
        with open(os.path.join(ROOT, "app", "web", "app.js"), encoding="utf-8") as f:
            icons = set(re.findall(r"^  (\w+): '<", f.read(), re.M))
        for p in built_in():
            steps = p.get("how_to", [])
            self.assertTrue(steps, p["id"])
            for s in steps:
                self.assertTrue(s.get("title") and s.get("text"), p["id"])
                self.assertIn(s.get("icon"), icons, p["id"])
                if "more" in s:
                    self.assertTrue(s["more"]["label"] and s["more"]["items"], p["id"])

    def test_profiles_stay_readable_json(self):
        for p in built_in():
            with open(os.path.join(p["_dir"], "profile.json"), encoding="utf-8") as f:
                json.load(f)


class Safety(unittest.TestCase):
    def test_every_plugin_says_what_happens_to_the_original_files(self):
        for p in built_in():
            self.assertIn(plugins.get_plugin(p).safety,
                          ("Không sửa tệp gốc", "Sao lưu gốc tự động", "Gỡ về đúng bản gốc"), p["id"])


class Status(unittest.TestCase):
    def test_the_page_gets_the_steam_build_and_the_free_space(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = os.path.join(tmp, "steamapps", "common", "Game")
            os.makedirs(game)
            with open(os.path.join(tmp, "steamapps", "appmanifest_1721470.acf"), "w", encoding="utf-8") as f:
                f.write('"AppState"\n{\n\t"buildid"\t\t"21905565"\n}\n')
            pl = mock.Mock(**{"locate.return_value": game, "running.return_value": False,
                              "status.return_value": {"state": "clean", "detail": "", "note": "", "build": ""}})
            with mock.patch.object(server, "plugin_for", return_value=pl), \
                    mock.patch.object(server, "table_for"):
                out = server.API.route("GET", "/api/games/poppy-playtime/status", {}, {})
        self.assertEqual(out["build"], "21905565")
        self.assertIsInstance(out["free_gb"], int)

    def test_a_folder_that_cannot_be_measured_gives_no_number(self):
        self.assertIsNone(server.free_gb(os.path.join(tempfile.gettempdir(), "no-such-folder", "x")))


if __name__ == "__main__":
    unittest.main()
