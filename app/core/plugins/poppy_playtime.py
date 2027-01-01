"""Poppy Playtime, Chapters 1 to 5 and the Playtime launcher (PC / Steam 1721470, Unreal Engine 4.27 and 5):
Vietnamese text.

Nothing in the game is modified. "_P" patch files are added next to the game's own containers:

* WindowsNoEditor/Poppy_Playtime/Content/Paks/AAA_VietHoaGame_P.pak
      menus, objectives, subtitles, the pictures that carry text and fonts with the Vietnamese letters
* WindowsNoEditor/Playtime_Prototype4/Content/Paks/AAA_VietHoaGame_P.pak
      the same for Chapter 2, plus the font of its 3D signs (skipped while the chapter is not downloaded)
* PoppyPlaytime_Chapter3/Playtime_Chapter3/Content/Paks/AAA_VietHoaGame_P.pak
      Chapter 3's language file and pixel fonts (skipped while the chapter is not downloaded)
* Playtime_Chapter4/ch4_pro/Content/Paks/AAA_VietHoaGame_P.pak
      the same for Chapter 4: language files and the two tape-recorder fonts
* Chapter5/ch5_pro/Content/Paks/AAA_VietHoaGame_P.{pak,utoc,ucas}
      the same for Chapter 5, whose engine ignores the pak without the (empty) pair beside it
* PlaytimeLauncher/PlaytimeLauncher/Content/Paks/AAA_VietHoaGame_P.{pak,utoc,ucas}
      the launcher's own words and font (skipped when the launcher is not installed)

Restoring just deletes those files.
"""
import os

from . import PatchError, Plugin as Base, cached_sha256, process_running
from .. import registry

NAME = "AAA_VietHoaGame_P"
PAKS = os.path.join("WindowsNoEditor", "Poppy_Playtime", "Content", "Paks")
BASE_PAK = "pakchunk0-WindowsNoEditor.pak"
CHAPTER2_PAKS = os.path.join("WindowsNoEditor", "Playtime_Prototype4", "Content", "Paks")
CHAPTER2_BASE = "Playtime_Prototype4-WindowsNoEditor.pak"
CHAPTER3_PAKS = os.path.join("PoppyPlaytime_Chapter3", "Playtime_Chapter3", "Content", "Paks")
CHAPTER3_BASE = "pakchunk0-Windows.pak"
CHAPTER4_PAKS = os.path.join("Playtime_Chapter4", "ch4_pro", "Content", "Paks")
CHAPTER4_BASE = "ch4_pro-Windows.pak"
CHAPTER5_PAKS = os.path.join("Chapter5", "ch5_pro", "Content", "Paks")
CHAPTER5_BASE = "ch5_pro-Windows.pak"
LAUNCHER_PAKS = os.path.join("PlaytimeLauncher", "PlaytimeLauncher", "Content", "Paks")
LAUNCHER_BASE = "PlaytimeLauncher-Windows.utoc"
CHAPTER_FILES = (("chapter1.pak", PAKS, NAME + ".pak"),)
CHAPTER2_FILES = (("chapter2.pak", CHAPTER2_PAKS, NAME + ".pak"),)
CHAPTER3_FILES = (("chapter3.pak", CHAPTER3_PAKS, NAME + ".pak"),)
CHAPTER4_FILES = (("chapter4.pak", CHAPTER4_PAKS, NAME + ".pak"),)
# Chapter 5's engine only mounts a patch pak that has a container pair of the same name, empty as it is
CHAPTER5_FILES = tuple(("chapter5." + ext, CHAPTER5_PAKS, f"{NAME}.{ext}") for ext in ("pak", "utoc", "ucas"))
LAUNCHER_FILES = tuple(("launcher." + ext, LAUNCHER_PAKS, f"{NAME}.{ext}") for ext in ("pak", "utoc", "ucas"))
EXES = ("Poppy_Playtime.exe", "Poppy_Playtime-Win64-Shipping.exe",
        "Playtime_Prototype4.exe", "Playtime_Prototype4-Win64-Shipping.exe",
        "Playtime_Chapter3.exe", "Playtime_Chapter3-Win64-Shipping.exe",
        "ch4_pro-Win64-Shipping.exe", "ch5_pro-Win64-Shipping.exe",
        "PlaytimeLauncher.exe", "PlaytimeLauncher-Win64-Shipping.exe")


class Plugin(Base):
    id = "poppy_playtime"
    label = "Poppy Playtime (Unreal pak)"
    safety = "Không sửa tệp gốc"

    def valid_dir(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, PAKS, BASE_PAK))

    def running(self):
        return any(process_running(e) for e in EXES)

    def files(self, game_dir):
        """[(data file, target path)] for what this installation has"""
        wanted = CHAPTER_FILES
        if os.path.isfile(os.path.join(game_dir, CHAPTER2_PAKS, CHAPTER2_BASE)):
            wanted += CHAPTER2_FILES
        if os.path.isfile(os.path.join(game_dir, CHAPTER3_PAKS, CHAPTER3_BASE)):
            wanted += CHAPTER3_FILES
        if os.path.isfile(os.path.join(game_dir, CHAPTER4_PAKS, CHAPTER4_BASE)):
            wanted += CHAPTER4_FILES
        if os.path.isfile(os.path.join(game_dir, CHAPTER5_PAKS, CHAPTER5_BASE)):
            wanted += CHAPTER5_FILES
        if os.path.isfile(os.path.join(game_dir, LAUNCHER_PAKS, LAUNCHER_BASE)):
            wanted += LAUNCHER_FILES
        return [(source, os.path.join(game_dir, folder, name)) for source, folder, name in wanted]

    # --------------------------------------------------------------- status
    def _ours(self, game_dir):
        """(files present, all present and up to date)"""
        have, same = 0, True
        for source, dst in self.files(game_dir):
            if not os.path.isfile(dst):
                same = False
                continue
            have += 1
            ours = self.data.info("data/" + source)
            if not ours or ours[0] != os.path.getsize(dst) or ours[1] != cached_sha256(dst):
                same = False
        return have, same

    def status(self, game_dir):
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))
        have, same = self._ours(game_dir)
        if same:
            return {"state": "patched", "detail": "Đã Việt hóa", "note": "", "build": build}
        note = "Có tệp Việt hóa cũ hoặc dở dang trong thư mục Paks. Bấm cài để cập nhật." if have else ""
        return {"state": "clean", "detail": "Chưa Việt hóa", "note": note, "build": build}

    # -------------------------------------------------------------- install
    def install(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game (và launcher) rồi thử lại.")
        if self._ours(game_dir)[1]:
            log("Đã Việt hóa rồi, không cần cài lại.")
            return
        with self.data.folder(log) as folder:
            self._copy([(os.path.join(folder, "data", s), dst) for s, dst in self.files(game_dir)], log)
        log("Xong! Mở game. Trong Cài đặt, ngôn ngữ English được hiển thị là “Tiếng Việt”.")

    def _copy(self, pairs, log):
        for source, _ in pairs:
            if not os.path.isfile(source):
                raise PatchError(f"Thiếu dữ liệu Việt hóa: {os.path.basename(source)}")
        done, tmp = [], None
        try:
            for source, dst in pairs:
                log(f"Chép {os.path.basename(dst)} ({os.path.getsize(source) // 1024} KB)…")
                tmp = dst + ".tmp"
                with open(source, "rb") as a, open(tmp, "wb") as b:
                    while True:
                        chunk = a.read(1 << 22)
                        if not chunk:
                            break
                        b.write(chunk)
                if os.path.getsize(tmp) != os.path.getsize(source):
                    raise PatchError(f"Chép {os.path.basename(dst)} không đủ dung lượng.")
                os.replace(tmp, dst)
                done.append(dst)
        except Exception as e:
            log("Có lỗi, đang gỡ các tệp vừa chép…")
            for path in done + [tmp]:
                if path and os.path.isfile(path):
                    os.remove(path)
            raise e if isinstance(e, PatchError) else PatchError(str(e))

    # -------------------------------------------------------------- restore
    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game (và launcher) rồi thử lại.")
        removed = 0
        for _, folder, name in (CHAPTER_FILES + CHAPTER2_FILES + CHAPTER3_FILES + CHAPTER4_FILES + CHAPTER5_FILES
                                 + LAUNCHER_FILES):  # and leftovers
            dst = os.path.join(game_dir, folder, name)
            for path in (dst, dst + ".tmp"):
                if os.path.isfile(path):
                    log(f"Xóa {os.path.basename(path)}…")
                    os.remove(path)
                    removed += 1
        log("Đã gỡ Việt hóa, game trở về như trước khi cài." if removed else "Không có gì để gỡ.")
