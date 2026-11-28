"""Per-game data packages (app/core/gamedata.py): packing at build time, downloading when a game is installed."""
import hashlib
import io
import json
import lzma
import os
import sys
import tarfile
import tempfile
import unittest
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from core import gamedata  # noqa: E402
from core.plugins import PatchError  # noqa: E402

REPO = "someone/viethoagame"
CSV = "term,english,vietnamese\r\na,One,Một\r\nb,Two,\r\n"


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def read(path):
    with open(path, "rb") as f:
        return f.read()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def make_game(root, game_id="demo", plugin="under_the_waves", files=None):
    """A game folder as it is in the source tree."""
    d = os.path.join(root, game_id)
    profile = {"id": game_id, "name": "Demo", "plugin": plugin, "translation": "strings_vi.csv"}
    write(os.path.join(d, "profile.json"), json.dumps(profile))
    write(os.path.join(d, "strings_vi.csv"), CSV)
    for name, data in ({"AAA.pak": b"patch" * 1000} if files is None else files).items():
        write(os.path.join(d, "data", name), data)
    return dict(profile, _dir=d)


class Net:
    """Stand-in for the network that records what was asked."""
    def __init__(self, table=None):
        self.table, self.asked = dict(table or {}), []

    def __call__(self, url):
        self.asked.append(url)
        if url not in self.table:
            raise OSError("no connection")
        return io.BytesIO(self.table[url])


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.logs = []

    def published(self, **kw):
        """Pack a source game the way the build does -> (profile as shipped in the app, network serving the package)."""
        source = make_game(os.path.join(self.root, "src"), **kw)
        meta = gamedata.pack(source, os.path.join(self.root, "packages"))
        shipped = os.path.join(self.root, "app", source["id"])
        write(os.path.join(shipped, "profile.json"), read(os.path.join(source["_dir"], "profile.json")))
        write(os.path.join(shipped, "package.json"), json.dumps(meta))
        url = f"https://github.com/{REPO}/releases/download/v1.2.0/{meta['asset']}"
        net = Net({url: read(os.path.join(self.root, "packages", meta["asset"]))})
        return dict(source, _dir=shipped), net, meta, url

    def data(self, profile, net):
        return gamedata.GameData(profile, REPO, "1.2.0", os.path.join(self.root, "cache"), net)

    def cached(self, game_id="demo"):
        d = os.path.join(self.root, "cache", game_id)
        return sorted(os.listdir(d)) if os.path.isdir(d) else []


class Packing(Case):
    def test_package_holds_the_data_files_and_describes_them(self):
        profile = make_game(self.root, files={"AAA.pak": b"x" * 5000})
        meta = gamedata.pack(profile, os.path.join(self.root, "out"))
        self.assertEqual(meta["asset"], "game-demo.tar.xz")
        raw = read(os.path.join(self.root, "out", meta["asset"]))
        self.assertEqual((meta["sha256"], meta["size"]), (sha(raw), len(raw)))
        self.assertEqual(meta["files"], {"data/AAA.pak": {"sha256": sha(b"x" * 5000), "size": 5000}})
        self.assertEqual(meta["stats"], {"total": 2, "done": 1})
        with tarfile.open(os.path.join(self.root, "out", meta["asset"]), "r:xz") as t:
            self.assertEqual(t.getnames(), ["data/AAA.pak"])

    def test_games_that_install_from_the_translation_table_get_it_in_the_package(self):
        profile = make_game(self.root, plugin="leaf_it_alone", files={})
        meta = gamedata.pack(profile, os.path.join(self.root, "out"))
        self.assertEqual(list(meta["files"]), ["strings_vi.csv"])

    def test_the_package_is_much_smaller_than_the_files(self):
        profile = make_game(self.root, files={"AAA.pak": b"the same words again " * 50000})
        meta = gamedata.pack(profile, os.path.join(self.root, "out"))
        self.assertLess(meta["size"], 20000)


class LocalData(Case):
    def test_files_shipped_inside_the_app_are_used_without_any_download(self):
        profile = make_game(self.root, files={"AAA.pak": b"local"})
        net = Net()
        data = self.data(profile, net)
        self.assertEqual(data.info("data/AAA.pak"), (5, sha(b"local")))
        with data.folder(self.logs.append) as folder:
            self.assertEqual(read(os.path.join(folder, "data", "AAA.pak")), b"local")
        self.assertTrue(os.path.isfile(os.path.join(profile["_dir"], "data", "AAA.pak")))
        self.assertEqual(net.asked, [])
        self.assertIsNone(data.stats())

    def test_a_missing_file_has_no_description(self):
        self.assertIsNone(self.data(make_game(self.root), Net()).info("data/none.pak"))


class DownloadedData(Case):
    def test_sizes_hashes_and_progress_numbers_are_known_without_downloading(self):
        profile, net, _meta, _url = self.published(files={"AAA.pak": b"remote"})
        data = self.data(profile, net)
        self.assertEqual(data.info("data/AAA.pak"), (6, sha(b"remote")))
        self.assertEqual(data.stats(), {"total": 2, "done": 1})
        self.assertEqual(net.asked, [])

    def test_downloads_from_this_versions_release_unpacks_and_cleans_up(self):
        profile, net, _meta, url = self.published(files={"AAA.pak": b"remote", "sub/BBB.bin": b"two"})
        with self.data(profile, net).folder(self.logs.append) as folder:
            self.assertEqual(read(os.path.join(folder, "data", "AAA.pak")), b"remote")
            self.assertEqual(read(os.path.join(folder, "data", "sub", "BBB.bin")), b"two")
        self.assertEqual(net.asked, [url])
        self.assertFalse(os.path.exists(folder), "unpacked files must not stay on disk")
        self.assertEqual(len(self.cached()), 1, "the small package is kept for next time")
        self.assertTrue(any("tải" in m.lower() for m in self.logs))

    def test_second_install_needs_no_network(self):
        profile, net, _meta, _url = self.published()
        with self.data(profile, net).folder(self.logs.append):
            pass
        offline = Net()
        with self.data(profile, offline).folder(self.logs.append) as folder:
            self.assertTrue(os.path.isfile(os.path.join(folder, "data", "AAA.pak")))
        self.assertEqual(offline.asked, [])

    def test_a_damaged_cached_package_is_downloaded_again(self):
        profile, net, _meta, url = self.published()
        with self.data(profile, net).folder(self.logs.append):
            pass
        write(os.path.join(self.root, "cache", "demo", self.cached()[0]), b"damaged")
        with self.data(profile, net).folder(self.logs.append):
            pass
        self.assertEqual(net.asked, [url, url])

    def test_packages_of_older_versions_are_removed(self):
        write(os.path.join(self.root, "cache", "demo", "0123456789abcdef.tar.xz"), b"old")
        profile, net, meta, _url = self.published()
        with self.data(profile, net).folder(self.logs.append):
            pass
        self.assertEqual(self.cached(), [meta["sha256"][:16] + ".tar.xz"])

    def test_no_network_gives_a_clear_message(self):
        profile, _net, _meta, _url = self.published()
        with self.assertRaisesRegex(PatchError, "mạng"):
            with self.data(profile, Net()).folder(self.logs.append):
                pass
        self.assertEqual(self.cached(), [])

    def test_a_package_that_is_not_in_the_release_is_not_blamed_on_the_network(self):
        profile, _net, _meta, url = self.published()

        def missing(address):
            raise urllib.error.HTTPError(address, 404, "Not Found", {}, None)
        with self.assertRaisesRegex(PatchError, "bản phát hành 1.2.0"):
            with self.data(profile, missing).folder(self.logs.append):
                pass

    def test_a_download_that_does_not_match_is_refused_and_not_kept(self):
        profile, net, _meta, url = self.published()
        net.table[url] += b"tampered"
        with self.assertRaises(PatchError):
            with self.data(profile, net).folder(self.logs.append):
                self.fail("must not hand out unverified files")
        self.assertEqual(self.cached(), [])

    def test_a_package_that_writes_outside_its_folder_is_refused(self):
        profile, net, meta, url = self.published()
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:xz") as t:
            info = tarfile.TarInfo("../../evil.txt")
            info.size = 1
            t.addfile(info, io.BytesIO(b"x"))
        meta.update(sha256=sha(buf.getvalue()), size=len(buf.getvalue()))
        write(os.path.join(profile["_dir"], "package.json"), json.dumps(meta))
        net.table[url] = buf.getvalue()
        with self.assertRaises(PatchError):
            with self.data(profile, net).folder(self.logs.append):
                pass
        self.assertFalse(os.path.exists(os.path.join(self.root, "evil.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "cache", "evil.txt")))

    def test_a_build_that_does_not_know_its_repository_says_so(self):
        profile, net, _meta, _url = self.published()
        data = gamedata.GameData(profile, "", "1.2.0", os.path.join(self.root, "cache"), net)
        with self.assertRaises(PatchError):
            with data.folder(self.logs.append):
                pass
        self.assertEqual(net.asked, [])


class StagingForABuild(Case):
    def test_the_app_gets_descriptions_only_and_the_packages_are_written_apart(self):
        import build_app
        src = os.path.join(self.root, "games")
        make_game(src, "demo", files={"AAA.pak": b"abc"})
        make_game(src, "leaf", plugin="leaf_it_alone", files={})
        out, packages = os.path.join(self.root, "staged"), os.path.join(self.root, "packages")
        build_app.stage_games(src, out, packages)
        for game in ("demo", "leaf"):
            self.assertEqual(sorted(os.listdir(os.path.join(out, game))), ["package.json", "profile.json"])
        self.assertEqual(sorted(os.listdir(packages)), ["game-demo.tar.xz", "game-leaf.tar.xz"])
        self.assertTrue(os.path.isfile(os.path.join(src, "demo", "data", "AAA.pak")), "sources are left alone")


if __name__ == "__main__":
    unittest.main()
