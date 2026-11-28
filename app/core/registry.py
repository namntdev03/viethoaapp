"""Game profiles, per-game settings, game-folder discovery."""
import json
import os
import re
import threading

from . import paths

_lock = threading.RLock()


# ----------------------------------------------------------------- config
def _read_json(path, default):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def get_setting(key, default=None):
    with _lock:
        return _read_json(paths.CONFIG_PATH, {}).get("settings", {}).get(key, default)


def set_setting(key, value):
    with _lock:
        cfg = _read_json(paths.CONFIG_PATH, {})
        cfg.setdefault("settings", {})[key] = value
        _write_json(paths.CONFIG_PATH, cfg)


def get_game_dir(game_id):
    with _lock:
        return _read_json(paths.CONFIG_PATH, {}).get("games", {}).get(game_id, {}).get("game_dir")


def set_game_dir(game_id, d):
    with _lock:
        cfg = _read_json(paths.CONFIG_PATH, {})
        cfg.setdefault("games", {}).setdefault(game_id, {})["game_dir"] = d
        _write_json(paths.CONFIG_PATH, cfg)


# --------------------------------------------------------------- profiles
def _load_dir(root, builtin):
    out = []
    if not os.path.isdir(root):
        return out
    for name in sorted(os.listdir(root)):
        pf = os.path.join(root, name, "profile.json")
        if os.path.isfile(pf):
            p = _read_json(pf, None)
            if p and p.get("id") and p.get("plugin"):
                p["_dir"] = os.path.join(root, name)
                p["_builtin"] = builtin
                out.append(p)
    return out


def list_profiles():
    seen, out = set(), []
    for p in _load_dir(paths.BUILTIN_GAMES, True) + _load_dir(paths.USER_GAMES, False):
        if p["id"] not in seen:
            seen.add(p["id"])
            out.append(p)
    return out


def get_profile(game_id):
    return next((p for p in list_profiles() if p["id"] == game_id), None)


def translation_path(profile):
    return os.path.join(profile["_dir"], profile.get("translation", "strings_vi.csv"))


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower().encode("ascii", "ignore").decode()).strip("-")
    return s or "game"


def new_profile_id(name):
    base, i = slugify(name), 1
    ids = {p["id"] for p in list_profiles()}
    pid = base
    while pid in ids:
        i += 1
        pid = f"{base}-{i}"
    return pid


def save_user_profile(profile):
    d = os.path.join(paths.USER_GAMES, profile["id"])
    os.makedirs(d, exist_ok=True)
    data = {k: v for k, v in profile.items() if not k.startswith("_")}
    _write_json(os.path.join(d, "profile.json"), data)
    return d


def delete_user_profile(game_id):
    import shutil
    d = os.path.join(paths.USER_GAMES, game_id)
    if os.path.isdir(d):
        shutil.rmtree(d)


# ----------------------------------------------------------- game folders
def steam_libraries():
    libs = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            libs.append(os.path.normpath(winreg.QueryValueEx(k, "SteamPath")[0]))
    except Exception:
        pass
    libs += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    for root in list(libs):
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            try:
                txt = open(vdf, encoding="utf-8", errors="replace").read()
                libs += [os.path.normpath(m.replace("\\\\", "\\"))
                         for m in re.findall(r'"path"\s+"([^"]+)"', txt)]
            except OSError:
                pass
    out, seen = [], set()
    for p in libs:
        if p.lower() not in seen and os.path.isdir(p):
            seen.add(p.lower())
            out.append(p)
    return out


def steam_install_dirs(install_dir):
    return [os.path.join(lib, "steamapps", "common", install_dir) for lib in steam_libraries()]


# Steam changed its cache layout over time: older apps keep flat files (header.jpg, library_600x900.jpg)
ART_FILES = {"hero": ("library_hero.jpg",), "capsule": ("library_capsule.jpg", "library_600x900.jpg"),
             "header": ("library_header.jpg", "header.jpg"), "logo": ("logo.png",)}


def steam_art(appid, kind):
    """Path to Steam's locally cached artwork (no network). kind: hero|capsule|header|logo."""
    names = ART_FILES.get(kind)
    if not appid or not names or not str(appid).isdigit():
        return None
    for lib in steam_libraries():
        root = os.path.join(lib, "appcache", "librarycache", str(appid))
        if os.path.isdir(root):
            for name in names:                       # prefer the first spelling
                for dirpath, _dirs, files in os.walk(root):
                    if name in files:
                        return os.path.join(dirpath, name)
    return None


def steam_build_id(game_dir, appid):
    if not appid:
        return ""
    acf = os.path.join(os.path.dirname(os.path.dirname(game_dir)), f"appmanifest_{appid}.acf")
    try:
        m = re.search(r'"buildid"\s+"(\d+)"', open(acf, encoding="utf-8", errors="replace").read())
        return m.group(1) if m else ""
    except OSError:
        return ""
