"""Plugin registry.

A plugin knows how to detect a game folder, report its Vietnamization state and
install / restore the translation. To support a new kind of game, add a module
here with a `Plugin` subclass and register it in PLUGINS.
"""
import hashlib
import os
import subprocess

from .. import registry


class PatchError(Exception):
    pass


_sha_cache = {}


def cached_sha256(path):
    """sha256 cached on (path, mtime, size) so unchanged big files are never re-hashed."""
    st = os.stat(path)
    key = (os.path.normcase(path), st.st_mtime_ns, st.st_size)
    hit = _sha_cache.get(key)
    if hit:
        return hit
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    _sha_cache[key] = h.hexdigest()
    return _sha_cache[key]


def process_running(exe_name):
    if not exe_name:
        return False
    try:
        # CSV: the default table cuts image names at 25 characters, so long "...-Win64-Shipping.exe" never matched
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {exe_name}", "/NH", "/FO", "CSV"],
                             capture_output=True, text=True, creationflags=0x08000000).stdout
        return exe_name.lower() in out.lower()
    except Exception:
        return False


class Plugin:
    """Base class. `profile` is the dict loaded from profile.json."""
    id = ""
    label = ""
    safety = ""          # one short promise about the original files, shown on the game page

    def __init__(self, profile):
        self.profile = profile
        self._data = None

    # -- translation files (shipped with the app, or downloaded when the game is installed)
    @property
    def data(self):
        if self._data is None:
            from .. import gamedata
            self._data = gamedata.for_profile(self.profile)
        return self._data

    # -- discovery
    def exe_name(self):
        return self.profile.get("exe", "")

    def valid_dir(self, d):
        exe = self.exe_name()
        return bool(d) and os.path.isdir(d) and (not exe or os.path.isfile(os.path.join(d, exe)))

    def locate(self):
        d = registry.get_game_dir(self.profile["id"])
        if d and self.valid_dir(d):
            return os.path.normpath(d)
        inst = self.profile.get("install_dir")
        if inst:
            for c in registry.steam_install_dirs(inst):
                if self.valid_dir(c):
                    return os.path.normpath(c)
        return None

    def running(self):
        return process_running(self.exe_name())

    # -- operations (override)
    def status(self, game_dir):
        raise NotImplementedError

    def install(self, game_dir, log):
        raise NotImplementedError

    def restore(self, game_dir, log):
        raise NotImplementedError

    def invalidate(self):
        """Forget cached status (called after install/restore)."""
        self._status_cache = None


def get_plugin(profile):
    from . import (ant_mill, dead_space_2, dying_light, grounded, leaf_it_alone, planet_crafter, poppy_playtime, re_requiem,
                   restory, text_table, under_the_waves)
    table = {leaf_it_alone.Plugin.id: leaf_it_alone.Plugin, text_table.Plugin.id: text_table.Plugin,
             dead_space_2.Plugin.id: dead_space_2.Plugin, grounded.Plugin.id: grounded.Plugin,
             planet_crafter.Plugin.id: planet_crafter.Plugin, under_the_waves.Plugin.id: under_the_waves.Plugin,
             re_requiem.Plugin.id: re_requiem.Plugin, dying_light.Plugin.id: dying_light.Plugin,
             ant_mill.Plugin.id: ant_mill.Plugin, restory.Plugin.id: restory.Plugin,
             poppy_playtime.Plugin.id: poppy_playtime.Plugin}
    cls = table.get(profile["plugin"])
    if cls is None:
        raise PatchError(f"Không có plugin '{profile['plugin']}'.")
    return cls(profile)
