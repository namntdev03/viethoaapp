"""The game installers working from downloaded packages (the app no longer carries the data files)."""
import hashlib
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_gamedata import Case, read, write  # noqa: E402

from core import paths, plugins  # noqa: E402
from core.plugins import PatchError, dead_space_2, grounded, leaf_it_alone, under_the_waves  # noqa: E402


class Installers(Case):
    def plugin(self, module, **kw):
        profile, net, _meta, _url = self.published(**kw)
        p = module.Plugin(profile)
        p._data = self.data(profile, net)
        p.running = lambda: False
        return p, net

    def test_under_the_waves_installs_from_the_package_and_knows_it_is_up_to_date_offline(self):
        p, net = self.plugin(under_the_waves, files={under_the_waves.NAME: b"vi" * 100})
        game = os.path.join(self.root, "game")
        dst = os.path.join(game, under_the_waves.PAKS, under_the_waves.NAME)
        os.makedirs(os.path.dirname(dst))
        self.assertEqual(p.status(game)["state"], "clean")
        self.assertEqual(net.asked, [], "looking at a game must not download anything")
        p.install(game, self.logs.append)
        self.assertEqual(read(dst), b"vi" * 100)
        net.table.clear()
        self.assertEqual(p.status(game)["state"], "patched")
        p.install(game, self.logs.append)                       # already up to date: needs no network
        p.restore(game, self.logs.append)
        self.assertFalse(os.path.exists(dst))

    def test_under_the_waves_without_network_changes_nothing(self):
        p, net = self.plugin(under_the_waves, files={under_the_waves.NAME: b"vi"})
        net.table.clear()
        game = os.path.join(self.root, "game")
        os.makedirs(os.path.join(game, under_the_waves.PAKS))
        with self.assertRaises(PatchError):
            p.install(game, self.logs.append)
        self.assertEqual(os.listdir(os.path.join(game, under_the_waves.PAKS)), [])

    def test_grounded_installs_all_its_files(self):
        files = {name: name.encode() for name in grounded.FILES}
        p, _net = self.plugin(grounded, game_id="grounded-demo", plugin="grounded", files=files)
        game = os.path.join(self.root, "game")
        os.makedirs(os.path.join(game, grounded.PAKS))
        p.install(game, self.logs.append)
        for name in grounded.FILES:
            self.assertEqual(read(os.path.join(game, grounded.PAKS, name)), name.encode())
        self.assertEqual(p.status(game)["state"], "patched")

    def test_dead_space_2_downloads_only_for_the_original_game_and_writes_the_packaged_containers(self):
        files = {name: name.encode() for name in dead_space_2.FILES.values()}
        p, net = self.plugin(dead_space_2, game_id="ds2-demo", plugin="dead_space_2", files=files)
        p.state_dir = os.path.join(self.root, "state")
        game = os.path.join(self.root, "game")
        write(os.path.join(game, "DS2DAT0.DAT"), b"not the original")
        with self.assertRaises(PatchError):
            p.install(game, self.logs.append)
        self.assertEqual(net.asked, [])
        original = b"original archive"
        write(os.path.join(game, "DS2DAT0.DAT"), original)
        written = {}

        class Archive:
            def __init__(self, _path):
                pass

            def read(self, idx):
                return written[idx]

        saved = (dead_space_2.ORIG_SIZE, dead_space_2.ORIG_MD5, dead_space_2.ds2lib.patch_entry,
                 dead_space_2.ds2lib.Big)
        self.addCleanup(lambda: [setattr(dead_space_2, "ORIG_SIZE", saved[0]),
                                 setattr(dead_space_2, "ORIG_MD5", saved[1]),
                                 setattr(dead_space_2.ds2lib, "patch_entry", saved[2]),
                                 setattr(dead_space_2.ds2lib, "Big", saved[3])])
        dead_space_2.ORIG_SIZE = len(original)
        dead_space_2.ORIG_MD5 = hashlib.md5(original).hexdigest().upper()
        dead_space_2.ds2lib.patch_entry = lambda dat, idx, data, journal: (written.__setitem__(idx, data), (idx, 0))[1]
        dead_space_2.ds2lib.Big = Archive
        p.status = lambda _d: {"state": "clean"}
        p.install(game, self.logs.append)
        self.assertEqual(written, {i: n.encode() for i, n in dead_space_2.FILES.items()})

    def test_leaf_it_alone_reads_the_downloaded_translation_table_only_while_installing(self):
        p, _net = self.plugin(leaf_it_alone, game_id="leaf-demo", plugin="leaf_it_alone", files={})
        engine = leaf_it_alone.engine
        before = engine.TRANSLATION_CSV
        seen = {}
        saved = engine.apply_patch
        self.addCleanup(setattr, engine, "apply_patch", saved)
        engine.apply_patch = lambda game, log: seen.update(rows=len(engine.load_translations()),
                                                           path=engine.TRANSLATION_CSV)
        p.install(os.path.join(self.root, "game"), self.logs.append)
        self.assertEqual(seen["rows"], 1)
        self.assertNotEqual(seen["path"], before)
        self.assertEqual(engine.TRANSLATION_CSV, before)


if __name__ == "__main__":
    unittest.main()
