"""The update API of the app server."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))
sys.path.insert(0, HERE)
import server  # noqa: E402
from core import tasks  # noqa: E402
from core.plugins import PatchError  # noqa: E402
from test_update import REPO, BASE, fake_net, make_zip, release_json  # noqa: E402

LATEST = "https://api.github.com/repos/someone/viethoagame/releases/latest"


class UpdateApi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = make_zip({"VietHoaGame.exe": "new"})
        self.launched, self.quit = [], threading.Event()
        self.table = {LATEST: json.dumps(release_json(data=self.data)).encode(),
                      BASE + "VietHoaGame-1.2.0.zip": self.data}
        saved = dict(server.UPDATER)
        self.addCleanup(lambda: (server.UPDATER.clear(), server.UPDATER.update(saved)))
        server.UPDATER.update(info={"version": "1.0.0", "repo": REPO}, fetch=fake_net(self.table),
                              launch=lambda *a: self.launched.append(a), quit=self.quit.set,
                              target=os.path.join(self.tmp.name, "VietHoaGame"),
                              work=os.path.join(self.tmp.name, "update"), cache=None)

    def call(self, method, path, query=None):
        return server.API.route(method, path, query or {}, {})

    def finish(self, task_id):
        for _ in range(200):
            t = tasks.get(task_id)
            if t.state != "running":
                return t
            time.sleep(0.02)
        self.fail("update task did not finish")

    def test_reports_the_newer_version(self):
        out = self.call("GET", "/api/update")
        self.assertEqual((out["current"], out["latest"], out["available"]), ("1.0.0", "1.2.0", True))
        self.assertNotIn("release", out)

    def test_answer_is_remembered_until_asked_to_look_again(self):
        self.call("GET", "/api/update")
        self.table[LATEST] = json.dumps(release_json("1.3.0")).encode()
        self.assertEqual(self.call("GET", "/api/update")["latest"], "1.2.0")
        self.assertEqual(self.call("GET", "/api/update", {"force": ["1"]})["latest"], "1.3.0")

    def test_source_runs_say_updates_are_off(self):
        server.UPDATER.update(info={"version": "1.0.0", "repo": ""})
        self.assertFalse(self.call("GET", "/api/update")["enabled"])
        with self.assertRaises(PatchError):
            self.call("POST", "/api/update")

    def test_installing_starts_the_new_copy_with_the_folder_to_replace_then_quits(self):
        task = self.finish(self.call("POST", "/api/update")["task"])
        self.assertEqual(task.state, "done", task.error)
        exe, flag, target, pid = self.launched[0]
        self.assertTrue(exe.startswith(server.UPDATER["work"]) and exe.endswith("VietHoaGame.exe"))
        self.assertEqual((flag, target, pid), ("--apply-update", server.UPDATER["target"], str(os.getpid())))
        self.assertTrue(self.quit.wait(5))

    def test_a_bad_download_leaves_the_app_running(self):
        self.table[BASE + "VietHoaGame-1.2.0.zip"] = self.data + b"broken"
        task = self.finish(self.call("POST", "/api/update")["task"])
        self.assertEqual(task.state, "error")
        self.assertEqual(self.launched, [])
        self.assertFalse(self.quit.wait(0.5))

    def test_not_while_a_game_is_being_patched(self):
        release = threading.Event()
        tasks.start("some-game", "install", lambda log: release.wait(5))
        try:
            with self.assertRaises(PatchError):
                self.call("POST", "/api/update")
        finally:
            release.set()
            time.sleep(0.1)

    def test_a_game_cannot_be_patched_while_the_app_is_updating(self):
        hold = threading.Event()
        slow = server.UPDATER["fetch"]
        server.UPDATER["fetch"] = lambda url: (hold.wait(5) if url.endswith(".zip") else None, slow(url))[1]
        task_id = self.call("POST", "/api/update")["task"]
        try:
            with self.assertRaises(PatchError):
                self.call("POST", "/api/games/under_the_waves/install")
        finally:
            hold.set()
            self.finish(task_id)


class ReleasedApp(unittest.TestCase):
    """A released app has no translation table or data files, only package.json."""

    def test_progress_numbers_come_from_the_package_description(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "package.json"), "w", encoding="utf-8") as f:
                json.dump({"asset": "game-demo.tar.xz", "sha256": "0" * 64, "size": 1,
                           "files": {}, "stats": {"total": 7, "done": 5}}, f)
            profile = {"id": "released-demo", "name": "Demo", "plugin": "under_the_waves", "_dir": d,
                       "_builtin": True}
            out = server.public_profile(profile)
        self.assertEqual(out["stats"], {"total": 7, "done": 5})
        server._plugin_cache.pop("released-demo", None)
        server._tables.pop("released-demo", None)


if __name__ == "__main__":
    unittest.main()
