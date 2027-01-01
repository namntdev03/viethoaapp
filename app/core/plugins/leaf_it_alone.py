"""Leaf it Alone (Unity 6 / IL2CPP / I2 Localization) - wraps the tested engine module."""
import os
import sys

from . import PatchError, Plugin as Base, cached_sha256
from .. import registry

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import engine  # noqa: E402

engine.sha256 = cached_sha256               # skip re-hashing unchanged 38 MB files


class Plugin(Base):
    id = "leaf_it_alone"
    label = "Leaf it Alone (Unity I2)"
    safety = "Sao lưu gốc tự động"

    def __init__(self, profile):
        super().__init__(profile)
        engine.TRANSLATION_CSV = registry.translation_path(profile)
        self._cache = None

    def valid_dir(self, d):
        return engine.is_game_dir(d)

    def locate(self):
        return super().locate() or engine.find_game()

    def _signature(self, game_dir):
        files = engine.game_files(game_dir)
        sig = []
        for p in list(files.values()) + [engine.TRANSLATION_CSV]:
            try:
                st = os.stat(p)
                sig.append((p, st.st_mtime_ns, st.st_size))
            except OSError:
                sig.append((p, 0, 0))
        return tuple(sig)

    def status(self, game_dir):
        try:
            sig = self._signature(game_dir)
            if self._cache and self._cache[0] == sig:
                return dict(self._cache[1])
            st = engine.status(game_dir)
            out = {"state": st["state"], "detail": st["detail"], "note": st.get("note", ""),
                   "build": st.get("build", "")}
            self._cache = (sig, out)
            return dict(out)
        except engine.PatchError as e:
            raise PatchError(str(e))

    def install(self, game_dir, log):
        table = engine.TRANSLATION_CSV
        try:
            with self.data.folder(log) as folder:        # the translation table the engine reads while patching
                engine.TRANSLATION_CSV = os.path.join(folder, os.path.basename(table))
                engine.apply_patch(game_dir, log=log)
        except engine.PatchError as e:
            raise PatchError(str(e))
        finally:
            engine.TRANSLATION_CSV = table
            self._cache = None

    def restore(self, game_dir, log):
        try:
            engine.restore(game_dir, log=log)
        except engine.PatchError as e:
            raise PatchError(str(e))
        finally:
            self._cache = None

    def running(self):
        return engine.is_game_running()
