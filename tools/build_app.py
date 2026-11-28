"""Package VietHoaGame as a Windows app:  dist/VietHoaGame/VietHoaGame.exe  (needs PyInstaller, see requirements.txt).

    python tools/build_app.py                        a local build; it does not update itself
    python tools/build_app.py --repo owner/name      a build that looks for new releases of that GitHub repository
    python tools/build_app.py --repo ... --package   also write the release files dist/VietHoaGame-<version>.zip(.sha256)
    python tools/build_app.py --repo ... --split     leave the game data out of the app: one package per game in
                                                     dist/packages/, downloaded when the game is installed (releases)

The version comes from app/VERSION. Without --split the translation data is copied into the app, so build again after
changing app/ or a translation. Per-user state (settings, backups, undo journals) stays in %LOCALAPPDATA%.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")
DIST = os.path.join(ROOT, "dist")
WORK = os.path.join(ROOT, "work", "build")
NAME = "VietHoaGame"
sys.path.insert(0, APP)
from core import gamedata  # noqa: E402


def stage_games(source, out, packages):
    """Split the games: `out` gets what the app ships (profile + package description), `packages` the downloads."""
    shutil.rmtree(out, ignore_errors=True)
    shutil.rmtree(packages, ignore_errors=True)
    for name in sorted(os.listdir(source)):
        profile_file = os.path.join(source, name, "profile.json")
        if not os.path.isfile(profile_file):
            continue
        with open(profile_file, encoding="utf-8") as f:
            profile = dict(json.load(f), _dir=os.path.join(source, name))
        meta = gamedata.pack(profile, packages)
        os.makedirs(os.path.join(out, name))
        shutil.copyfile(profile_file, os.path.join(out, name, "profile.json"))
        with open(os.path.join(out, name, gamedata.META), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=1)
        raw = sum(x["size"] for x in meta["files"].values())
        print("package %-28s %6.1f MB of files -> %5.1f MB" % (meta["asset"], raw / 1048576, meta["size"] / 1048576))


def check_packages(out, packages, version):
    """Every package must unpack to exactly what its description in the app promises."""
    with tempfile.TemporaryDirectory() as cache:
        for name in sorted(os.listdir(out)):
            with open(os.path.join(out, name, "profile.json"), encoding="utf-8") as f:
                profile = dict(json.load(f), _dir=os.path.join(out, name))
            data = gamedata.GameData(profile, "local/check", version, cache,
                                     lambda url: open(os.path.join(packages, url.rsplit("/", 1)[1]), "rb"))
            with data.folder(lambda message: None):
                pass
    print("packages verified")


def package(version):
    """Zip the built folder the way the updater expects it (files at the top level) and write its checksum."""
    folder = os.path.join(DIST, NAME)
    out = os.path.join(DIST, f"{NAME}-{version}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for d, _, files in os.walk(folder):
            for f in files:
                path = os.path.join(d, f)
                z.write(path, os.path.relpath(path, folder).replace(os.sep, "/"))
    with open(out, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(out + ".sha256", "w", encoding="ascii", newline="\n") as f:
        f.write(f"{digest}  {os.path.basename(out)}\n")
    print("release files", out, "%.0f MB" % (os.path.getsize(out) / 1048576), "| sha256", digest)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default="", help="GitHub repository (owner/name) the app updates from")
    ap.add_argument("--package", action="store_true", help="write the release zip and its checksum")
    ap.add_argument("--split", action="store_true", help="ship the game data as separate downloads (needs --repo)")
    opt = ap.parse_args()
    if opt.repo and not re.fullmatch(r"[\w.-]+/[\w.-]+", opt.repo):
        ap.error("--repo must look like owner/name")
    if opt.split and not opt.repo:
        ap.error("--split needs --repo: the app has to know where to download the game data")
    import PyInstaller.__main__
    with open(os.path.join(APP, "VERSION"), encoding="utf-8") as f:
        version = f.read().strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        ap.error(f"app/VERSION must look like 1.2.3, found {version!r}")
    os.makedirs(WORK, exist_ok=True)
    stamp = os.path.join(WORK, "build.json")
    with open(stamp, "w", encoding="utf-8") as f:
        json.dump({"version": version, "repo": opt.repo}, f)

    games = os.path.join(APP, "games")
    if opt.split:
        games, packages = os.path.join(WORK, "games"), os.path.join(DIST, "packages")
        stage_games(os.path.join(APP, "games"), games, packages)
        check_packages(games, packages, version)

    args = [
        os.path.join(APP, "server.py"),
        "--name", NAME, "--windowed", "--noconfirm", "--clean",
        "--icon", os.path.join(APP, "web", "favicon.ico"),
        "--distpath", DIST, "--workpath", WORK, "--specpath", WORK,
        "--paths", APP, "--paths", os.path.join(APP, "core", "plugins", "_ds2"),
        "--add-data", os.path.join(APP, "web") + os.pathsep + "web",
        "--add-data", games + os.pathsep + "games",
        "--add-data", os.path.join(APP, "VERSION") + os.pathsep + ".",
        "--add-data", stamp + os.pathsep + ".",
        # Leaf it Alone's engine reads Unity files: UnityPy and its helpers carry data files and native libraries
        "--collect-all", "UnityPy", "--collect-all", "fmod_toolkit", "--collect-data", "archspec",
    ]
    for module in ("ds2lib", "refpack", "engine", "i2parse"):         # imported after sys.path changes
        args += ["--hidden-import", module]
    PyInstaller.__main__.run(args)
    exe = os.path.join(DIST, NAME, NAME + ".exe")
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, files in os.walk(os.path.join(DIST, NAME)) for f in files)
    print("built", exe, "| version", version, "| updates from", opt.repo or "(nowhere)", "| folder %.0f MB" % (size / 1048576))
    if opt.package:
        package(version)


if __name__ == "__main__":
    main()
