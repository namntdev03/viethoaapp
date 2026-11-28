"""Self-update of the packaged app from GitHub Releases.

check()  asks GitHub for the latest release of the repository stamped into the build.
stage()  downloads its zip, verifies the SHA-256 and unpacks it beside the per-user state.
apply()  runs from that unpacked new copy (``VietHoaGame.exe --apply-update <folder> <pid>``): it waits for the old
         program to exit, swaps the app folder and starts the new version, putting the old one back if anything fails.

Only the app folder is replaced; settings, backups and undo journals live in %LOCALAPPDATA% and are not touched.
"""
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import zipfile

EXE = "VietHoaGame.exe"
API = "https://api.github.com/repos/{}/releases/latest"


class UpdateError(Exception):
    pass


# ------------------------------------------------------------------ versions
def _version(text):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (text or "").strip())
    return tuple(map(int, m.groups())) if m else None


def is_newer(tag, current):
    new, old = _version(tag), _version(current)
    return bool(new and old and new > old)


def build_info(app_dir):
    """{version, repo}: build.json is written by tools/build_app.py; from source there is only VERSION."""
    try:
        with open(os.path.join(app_dir, "build.json"), encoding="utf-8") as f:
            d = json.load(f)
        return {"version": d["version"], "repo": d.get("repo", "")}
    except (OSError, ValueError, KeyError):
        pass
    try:
        with open(os.path.join(app_dir, "VERSION"), encoding="utf-8") as f:
            return {"version": f.read().strip(), "repo": ""}
    except OSError:
        return {"version": "0.0.0", "repo": ""}


# ------------------------------------------------------------------ releases
def http_fetch(url):
    accept = "application/vnd.github+json" if url.startswith("https://api.github.com/") else "application/octet-stream"
    req = urllib.request.Request(url, headers={"User-Agent": "VietHoaGame-updater", "Accept": accept})
    return urllib.request.urlopen(req, timeout=30)


def read_release(data, repo):
    """The parts of a GitHub release the updater needs, or None if it is not one it may install."""
    if data.get("draft") or data.get("prerelease"):
        return None
    number = _version(data.get("tag_name"))
    if not number:
        return None
    version = "%d.%d.%d" % number
    name = f"VietHoaGame-{version}.zip"
    prefix = f"https://github.com/{repo}/releases/download/".lower()
    assets = {a.get("name"): a for a in data.get("assets", [])
              if str(a.get("browser_download_url", "")).lower().startswith(prefix)}
    zip_asset, sum_asset = assets.get(name), assets.get(name + ".sha256")
    if not zip_asset:
        return None
    m = re.fullmatch(r"sha256:([0-9a-fA-F]{64})", zip_asset.get("digest") or "")
    if not m and not sum_asset:
        return None                                       # never install something that cannot be verified
    return {"version": version, "url": zip_asset["browser_download_url"], "size": zip_asset.get("size", 0),
            "sha256": m.group(1).lower() if m else None,
            "sha256_url": sum_asset["browser_download_url"] if sum_asset else None,
            "notes": data.get("body") or ""}


def check(current, repo, fetch=http_fetch):
    out = {"enabled": bool(repo), "current": current, "available": False, "latest": "", "notes": "", "error": "",
           "release": None}
    if not repo:
        return out
    try:
        with fetch(API.format(repo)) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        out["error"] = "Chưa có bản phát hành nào." if e.code == 404 else f"Không kiểm tra được bản mới (lỗi {e.code})."
        return out
    except (OSError, ValueError) as e:
        out["error"] = f"Không kiểm tra được bản mới: {e}"
        return out
    release = read_release(data, repo)
    if release:
        out["latest"] = release["version"]
        if is_newer(release["version"], current):
            out.update(available=True, notes=release["notes"], release=release)
    return out


# ------------------------------------------------------------------ download
def stage(release, workdir, fetch, log):
    """Download, verify and unpack a release. Returns the folder holding the new app."""
    folder = os.path.join(os.path.abspath(workdir), release["version"])
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder, exist_ok=True)
    package, dest = os.path.join(folder, "package.zip"), os.path.join(folder, "app")
    try:
        expected = release["sha256"]
        if not expected:
            with fetch(release["sha256_url"]) as r:
                words = r.read(4096).decode("ascii", "replace").split()
            expected = words[0].lower() if words else ""
        digest, done, shown = hashlib.sha256(), 0, -1
        log("Đang tải bản mới…")
        with fetch(release["url"]) as r, open(package, "wb") as f:
            for chunk in iter(lambda: r.read(1 << 18), b""):
                f.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if release.get("size"):
                    step = min(100, done * 100 // release["size"]) // 5 * 5
                    if step > shown:
                        shown = step
                        log(f"Đang tải bản mới… {step}%")
        if digest.hexdigest() != expected:
            raise UpdateError("Tệp tải về không khớp mã kiểm tra, đã bỏ.")
        log("Đang giải nén…")
        with zipfile.ZipFile(package) as z:
            for name in z.namelist():
                if not os.path.normpath(os.path.join(dest, name)).startswith(dest + os.sep):
                    raise UpdateError("Gói cập nhật chứa đường dẫn không hợp lệ.")
            if EXE not in z.namelist():
                raise UpdateError(f"Gói cập nhật không có {EXE}.")
            z.extractall(dest)
        os.remove(package)
        return dest
    except UpdateError:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    except (OSError, zipfile.BadZipFile) as e:
        shutil.rmtree(folder, ignore_errors=True)
        raise UpdateError(f"Không tải được bản mới: {e}")


# ------------------------------------------------------------------ install
def launch(exe, *args):
    """Start another copy of the app, detached, as a fresh program (not as a child of this packaged one)."""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen([exe, *args], cwd=os.path.dirname(exe), env=env, close_fds=True,
                     creationflags=0x00000008 | 0x00000200)          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


def wait_for_exit(pid, timeout):
    if not pid:
        return
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    handle = k32.OpenProcess(0x00100000, False, int(pid))            # SYNCHRONIZE
    if not handle:
        return                                                       # already gone
    try:
        k32.WaitForSingleObject(ctypes.c_void_p(handle), int(timeout * 1000))
    finally:
        k32.CloseHandle(ctypes.c_void_p(handle))


def apply(staged, target, wait_pid, launch=launch, copy=shutil.copytree, retries=40, pause=0.5):
    """Replace the app folder `target` with `staged` and start it."""
    staged, target = os.path.normpath(staged), os.path.normpath(target)
    exe, old = os.path.join(target, EXE), target + ".old"
    if not os.path.isfile(exe) or not os.path.isfile(os.path.join(staged, EXE)):
        raise UpdateError("Không phải thư mục của VietHoaGame, đã dừng cập nhật.")
    wait_for_exit(wait_pid, 60)
    if os.path.isdir(old) and os.listdir(old) and not os.path.isfile(os.path.join(old, EXE)):
        raise UpdateError(f"Thư mục {old} đã tồn tại và không phải bản cũ của app.")
    shutil.rmtree(old, ignore_errors=True)
    for attempt in range(retries):
        try:
            os.rename(target, old)
            break
        except OSError:
            time.sleep(pause)
    else:
        launch(exe)
        raise UpdateError("Thư mục app đang được dùng. Hãy đóng mọi cửa sổ VietHoaGame rồi cập nhật lại.")
    try:
        copy(staged, target)
    except Exception as e:                                           # noqa: BLE001 - always put the old app back
        shutil.rmtree(target, ignore_errors=True)
        os.rename(old, target)
        launch(exe)
        raise UpdateError(f"Không cài được bản mới, đã giữ bản cũ: {e}")
    shutil.rmtree(old, ignore_errors=True)
    launch(exe)
