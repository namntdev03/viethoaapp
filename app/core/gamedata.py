"""The translation data of one game.

From source (and in a local build) the files sit in the game's folder, games/<id>/data. A released app carries only
games/<id>/package.json instead: what the package holds (sizes, SHA-256, progress numbers). The package itself,
game-<id>.tar.xz, is attached to the release of the same version, downloaded when the game is installed, checked,
unpacked into a temporary folder and removed again. The small package is kept so a reinstall works offline.
"""
import contextlib
import hashlib
import json
import lzma
import os
import shutil
import tarfile
import tempfile
import urllib.error

from . import paths, store, update
from .plugins import PatchError, cached_sha256

META = "package.json"
NEEDS_TABLE = ("leaf_it_alone", "text_table")           # installers that read the translation CSV itself


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pack(profile, out_dir):
    """Build time: write game-<id>.tar.xz for one game and return the description the app ships instead."""
    base = profile["_dir"]
    names = []
    for folder, _, files in os.walk(os.path.join(base, "data")):
        names += [os.path.relpath(os.path.join(folder, f), base).replace(os.sep, "/") for f in files]
    table = profile.get("translation", "strings_vi.csv")
    if profile.get("plugin") in NEEDS_TABLE:
        names.append(table)
    names.sort()
    os.makedirs(out_dir, exist_ok=True)
    asset = f"game-{profile['id']}.tar.xz"
    out = os.path.join(out_dir, asset)

    def plain(info):                                    # nothing about the build machine goes into the package
        info.uid = info.gid = info.mtime = 0
        info.uname = info.gname = ""
        return info

    files = {}
    with tarfile.open(out, "w:xz", preset=9) as tar:
        for name in names:
            path = os.path.join(base, *name.split("/"))
            tar.add(path, arcname=name, recursive=False, filter=plain)
            files[name] = {"sha256": _sha(path), "size": os.path.getsize(path)}
    return {"asset": asset, "sha256": _sha(out), "size": os.path.getsize(out), "files": files,
            "stats": store.Table(os.path.join(base, table)).stats()}


class GameData:
    def __init__(self, profile, repo, version, cache_root, fetch=update.http_fetch):
        self.profile, self.repo, self.version, self.fetch = profile, repo, version, fetch
        self.cache = os.path.join(cache_root, profile["id"])
        try:
            with open(os.path.join(profile["_dir"], META), encoding="utf-8") as f:
                self.meta = json.load(f)
        except FileNotFoundError:
            self.meta = None                            # the files are right there in the game's folder

    def info(self, name):
        """(size, sha256) of a data file such as "data/x.pak", or None. Never downloads."""
        if self.meta:
            f = self.meta["files"].get(name)
            return (f["size"], f["sha256"]) if f else None
        path = os.path.join(self.profile["_dir"], *name.split("/"))
        return (os.path.getsize(path), cached_sha256(path)) if os.path.isfile(path) else None

    def stats(self):
        return dict(self.meta["stats"]) if self.meta else None

    @contextlib.contextmanager
    def folder(self, log):
        """A folder that holds the data files (data/..., and the translation CSV where the installer needs it)."""
        if not self.meta:
            yield self.profile["_dir"]
            return
        package = self._download(log)
        tmp = tempfile.mkdtemp(prefix="unpack-", dir=self.cache)
        try:
            log("Đang giải nén bản dịch…")
            self._unpack(package, tmp)
            yield tmp
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _download(self, log):
        expected = self.meta["sha256"]
        final = os.path.join(self.cache, expected[:16] + ".tar.xz")
        if os.path.isfile(final) and _sha(final) == expected:
            return final
        if not self.repo:
            raise PatchError("Bản app này không kèm dữ liệu game và không biết nơi tải. Hãy dùng bản phát hành.")
        url = f"https://github.com/{self.repo}/releases/download/v{self.version}/{self.meta['asset']}"
        part, total = final + ".part", self.meta.get("size", 0)
        try:
            os.makedirs(self.cache, exist_ok=True)
            digest, done, shown = hashlib.sha256(), 0, 0
            log(f"Đang tải bản dịch ({total / 1048576:.1f} MB)…")
            with self.fetch(url) as r, open(part, "wb") as f:
                for chunk in iter(lambda: r.read(1 << 17), b""):
                    f.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    step = min(100, done * 100 // total) // 10 * 10 if total else 0
                    if step > shown:
                        shown = step
                        log(f"Đang tải bản dịch… {step}%")
            if digest.hexdigest() != expected:
                raise PatchError("Gói tải về không khớp mã kiểm tra, đã bỏ. Hãy thử lại.")
            os.replace(part, final)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise PatchError(f"Không tìm thấy gói bản dịch trong bản phát hành {self.version} trên GitHub.")
            raise PatchError(f"GitHub không cho tải bản dịch (lỗi {e.code}). Hãy thử lại sau.")
        except OSError as e:
            raise PatchError(f"Không tải được bản dịch. Hãy kiểm tra mạng rồi thử lại. ({e})")
        finally:
            if os.path.isfile(part):
                os.remove(part)
        for name in os.listdir(self.cache):             # packages of earlier versions
            old = os.path.join(self.cache, name)
            if name.endswith(".tar.xz") and old != final:
                os.remove(old)
        return final

    def _unpack(self, package, dest):
        try:
            with tarfile.open(package, "r:xz") as tar:
                members = tar.getmembers()
                if any(not m.isreg() or m.name not in self.meta["files"] for m in members):
                    raise PatchError("Gói bản dịch chứa tệp không mong đợi, đã bỏ.")
                tar.extractall(dest, members=members, filter="data")
        except (OSError, tarfile.TarError, lzma.LZMAError) as e:
            raise PatchError(f"Không giải nén được bản dịch: {e}")
        for name, f in self.meta["files"].items():
            path = os.path.join(dest, *name.split("/"))
            if not os.path.isfile(path) or _sha(path) != f["sha256"]:
                raise PatchError(f"Gói bản dịch thiếu hoặc sai tệp {name}.")


def for_profile(profile):
    build = update.build_info(paths.APP_DIR)
    return GameData(profile, build["repo"], build["version"], os.path.join(paths.STATE_ROOT, "packages"))
