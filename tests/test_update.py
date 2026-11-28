"""Tests for the self-updater (app/core/update.py). Run:  .venv\\Scripts\\python.exe -m unittest discover -s tests"""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
from core import update  # noqa: E402

REPO = "someone/viethoagame"
BASE = "https://github.com/someone/viethoagame/releases/download/v1.2.0/"


def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def release_json(version="1.2.0", data=b"zip", digest=True, **extra):
    name = f"VietHoaGame-{version}.zip"
    asset = {"name": name, "browser_download_url": BASE + name, "size": len(data)}
    if digest:
        asset["digest"] = "sha256:" + hashlib.sha256(data).hexdigest()
    out = {"tag_name": "v" + version, "body": "Ghi chú", "draft": False, "prerelease": False, "assets": [asset]}
    out.update(extra)
    return out


def fake_net(table):
    """A stand-in for the network: url -> bytes."""
    def fetch(url):
        if url not in table:
            raise OSError("404 " + url)
        return io.BytesIO(table[url])
    return fetch


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class Versions(unittest.TestCase):
    def test_newer_is_compared_by_number_not_by_text(self):
        self.assertTrue(update.is_newer("v1.10.0", "1.9.0"))
        self.assertTrue(update.is_newer("1.0.1", "1.0.0"))

    def test_same_or_older_is_not_newer(self):
        self.assertFalse(update.is_newer("v1.0.0", "1.0.0"))
        self.assertFalse(update.is_newer("0.9.9", "1.0.0"))

    def test_a_tag_that_is_not_a_version_is_never_newer(self):
        for tag in ("latest", "v2", "v2.0.0-beta", "", None):
            self.assertFalse(update.is_newer(tag, "1.0.0"), tag)


class BuildInfo(unittest.TestCase):
    def test_packaged_app_reads_the_version_and_repository_stamped_at_build_time(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "VERSION"), "1.0.0\n")
            write(os.path.join(d, "build.json"), json.dumps({"version": "1.4.2", "repo": REPO}))
            self.assertEqual(update.build_info(d), {"version": "1.4.2", "repo": REPO})

    def test_running_from_source_has_a_version_but_never_updates(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "VERSION"), "1.0.0\n")
            self.assertEqual(update.build_info(d), {"version": "1.0.0", "repo": ""})


class Releases(unittest.TestCase):
    def test_reads_version_download_and_checksum(self):
        r = update.read_release(release_json(data=b"abc"), REPO)
        self.assertEqual(r["version"], "1.2.0")
        self.assertEqual(r["url"], BASE + "VietHoaGame-1.2.0.zip")
        self.assertEqual(r["sha256"], hashlib.sha256(b"abc").hexdigest())
        self.assertEqual(r["notes"], "Ghi chú")

    def test_checksum_can_come_from_a_sha256_file(self):
        j = release_json(digest=False)
        name = "VietHoaGame-1.2.0.zip.sha256"
        j["assets"].append({"name": name, "browser_download_url": BASE + name, "size": 80})
        r = update.read_release(j, REPO)
        self.assertIsNone(r["sha256"])
        self.assertEqual(r["sha256_url"], BASE + name)

    def test_release_without_any_checksum_is_ignored(self):
        self.assertIsNone(update.read_release(release_json(digest=False), REPO))

    def test_drafts_prereleases_and_foreign_downloads_are_ignored(self):
        self.assertIsNone(update.read_release(release_json(draft=True), REPO))
        self.assertIsNone(update.read_release(release_json(prerelease=True), REPO))
        for url in ("http://github.com/someone/viethoagame/releases/download/v1.2.0/VietHoaGame-1.2.0.zip",
                    "https://evil.example/VietHoaGame-1.2.0.zip",
                    "https://github.com/other/repo/releases/download/v1.2.0/VietHoaGame-1.2.0.zip"):
            j = release_json()
            j["assets"][0]["browser_download_url"] = url
            self.assertIsNone(update.read_release(j, REPO), url)

    def test_check_reports_a_newer_release(self):
        net = fake_net({"https://api.github.com/repos/someone/viethoagame/releases/latest":
                        json.dumps(release_json()).encode()})
        out = update.check("1.0.0", REPO, net)
        self.assertTrue(out["available"])
        self.assertEqual(out["latest"], "1.2.0")
        self.assertFalse(update.check("1.2.0", REPO, net)["available"])

    def test_check_explains_a_network_failure_instead_of_raising(self):
        out = update.check("1.0.0", REPO, fake_net({}))
        self.assertFalse(out["available"])
        self.assertTrue(out["error"])

    def test_check_does_nothing_without_a_repository(self):
        out = update.check("1.0.0", "", fake_net({}))
        self.assertFalse(out["enabled"])
        self.assertFalse(out["available"])


class Staging(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = os.path.join(self.tmp.name, "update")

    def stage(self, data, release=None):
        release = release or update.read_release(release_json(data=data), REPO)
        return update.stage(release, self.work, fake_net({release["url"]: data}), lambda m: None)

    def test_downloads_verifies_and_unpacks(self):
        folder = self.stage(make_zip({"VietHoaGame.exe": "new", "_internal/web/app.js": "js"}))
        self.assertEqual(read(os.path.join(folder, "VietHoaGame.exe")), "new")
        self.assertEqual(read(os.path.join(folder, "_internal", "web", "app.js")), "js")

    def test_wrong_checksum_is_refused_and_nothing_is_unpacked(self):
        good = make_zip({"VietHoaGame.exe": "new"})
        release = update.read_release(release_json(data=good), REPO)
        with self.assertRaises(update.UpdateError):
            update.stage(release, self.work, fake_net({release["url"]: good + b"x"}), lambda m: None)
        self.assertFalse(os.path.exists(os.path.join(self.work, "1.2.0", "app")))

    def test_zip_that_writes_outside_its_folder_is_refused(self):
        data = make_zip({"VietHoaGame.exe": "new", "../../evil.txt": "x"})
        with self.assertRaises(update.UpdateError):
            self.stage(data)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "evil.txt")))

    def test_zip_without_the_program_is_refused(self):
        with self.assertRaises(update.UpdateError):
            self.stage(make_zip({"readme.txt": "x"}))


class Applying(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.new = os.path.join(self.tmp.name, "staged")
        self.target = os.path.join(self.tmp.name, "VietHoaGame")
        write(os.path.join(self.new, "VietHoaGame.exe"), "new")
        write(os.path.join(self.new, "_internal", "added.txt"), "added")
        write(os.path.join(self.target, "VietHoaGame.exe"), "old")
        write(os.path.join(self.target, "_internal", "gone.txt"), "gone")
        self.started = []

    def apply(self, **kw):
        kw.setdefault("launch", self.started.append)
        update.apply(self.new, self.target, 0, **kw)

    def test_replaces_the_app_folder_and_starts_the_new_version(self):
        self.apply()
        self.assertEqual(read(os.path.join(self.target, "VietHoaGame.exe")), "new")
        self.assertTrue(os.path.exists(os.path.join(self.target, "_internal", "added.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.target, "_internal", "gone.txt")))
        self.assertFalse(os.path.exists(self.target + ".old"))
        self.assertEqual(self.started, [os.path.join(self.target, "VietHoaGame.exe")])

    def test_failed_copy_puts_the_old_version_back_and_starts_it(self):
        def broken(src, dst):
            write(os.path.join(dst, "VietHoaGame.exe"), "half")
            raise OSError("disk full")
        with self.assertRaises(update.UpdateError):
            self.apply(copy=broken)
        self.assertEqual(read(os.path.join(self.target, "VietHoaGame.exe")), "old")
        self.assertTrue(os.path.exists(os.path.join(self.target, "_internal", "gone.txt")))
        self.assertEqual(self.started, [os.path.join(self.target, "VietHoaGame.exe")])

    def test_never_touches_a_folder_that_is_not_the_app(self):
        other = os.path.join(self.tmp.name, "documents")
        write(os.path.join(other, "keep.txt"), "keep")
        with self.assertRaises(update.UpdateError):
            update.apply(self.new, other, 0, launch=self.started.append)
        self.assertEqual(read(os.path.join(other, "keep.txt")), "keep")

    def test_a_folder_still_in_use_is_left_alone(self):
        with open(os.path.join(self.target, "VietHoaGame.exe"), "rb"):         # Windows will not rename the folder
            with self.assertRaises(update.UpdateError):
                self.apply(retries=2, pause=0.05)
        self.assertEqual(read(os.path.join(self.target, "VietHoaGame.exe")), "old")

    def test_waits_for_the_old_program_to_exit(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.2)"])
        start = time.time()
        update.wait_for_exit(child.pid, 20)
        self.assertGreater(time.time() - start, 0.8)
        self.assertEqual(child.wait(5), 0)


if __name__ == "__main__":
    unittest.main()
