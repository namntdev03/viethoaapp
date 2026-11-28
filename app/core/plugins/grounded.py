"""Grounded (PC / Steam 962130, Unreal Engine 4.27): Vietnamese text + fonts.

Nothing in the game is modified. Two extra "_P" patch containers are copied into Maine/Content/Paks:

* AAA_VietHoaGame_P.{pak,utoc,ucas}  - IoStore container replacing the English string table (Text_enus)
* AAA_VietHoaGameFont_P.pak          - fonts that also contain Vietnamese letters

Equal-priority patch containers are searched in name order, so the "AAA_" prefix wins over other community
patch containers from other sources without touching their files. Restoring just deletes our four files.
"""
import os

from . import PatchError, Plugin as Base, cached_sha256, process_running
from .. import registry

FILES = ("AAA_VietHoaGame_P.pak", "AAA_VietHoaGame_P.utoc", "AAA_VietHoaGame_P.ucas", "AAA_VietHoaGameFont_P.pak")
PAKS = os.path.join("Maine", "Content", "Paks")
BASE_PAK = "pakchunk0-WindowsNoEditor.utoc"


class Plugin(Base):
    id = "grounded"
    label = "Grounded (Unreal IoStore)"

    def __init__(self, profile):
        super().__init__(profile)
        self.data_dir = os.path.join(profile["_dir"], "data")

    def paks(self, game_dir):
        return os.path.join(game_dir, PAKS)

    def valid_dir(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, "Grounded.exe")) and \
            os.path.isfile(os.path.join(self.paks(d), BASE_PAK))

    def running(self):
        return process_running("Grounded.exe") or process_running(self.profile.get("process_exe"))

    # --------------------------------------------------------------- status
    def _ours(self, game_dir):
        """(installed_count, up_to_date) for our four files."""
        have, same = 0, True
        for name in FILES:
            dst = os.path.join(self.paks(game_dir), name)
            if not os.path.isfile(dst):
                same = False
                continue
            have += 1
            src = os.path.join(self.data_dir, name)
            if not os.path.isfile(src) or os.path.getsize(src) != os.path.getsize(dst) \
                    or cached_sha256(src) != cached_sha256(dst):
                same = False
        return have, same

    def status(self, game_dir):
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))
        have, same = self._ours(game_dir)
        if have == len(FILES) and same:
            return {"state": "patched", "detail": "Đã Việt hóa", "note": "", "build": build}
        note = ""
        if have:
            note = "Có tệp Việt hóa cũ hoặc dở dang trong thư mục Paks. Bấm cài để cập nhật."
        return {"state": "clean", "detail": "Chưa Việt hóa", "note": note, "build": build}

    # -------------------------------------------------------------- install
    def install(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        for name in FILES:
            if not os.path.isfile(os.path.join(self.data_dir, name)):
                raise PatchError(f"Thiếu dữ liệu Việt hóa: {name}")
        paks = self.paks(game_dir)
        have, same = self._ours(game_dir)
        if have == len(FILES) and same:
            log("Đã Việt hóa rồi, không cần cài lại.")
            return
        done = []
        try:
            for name in FILES:
                src = os.path.join(self.data_dir, name)
                dst = os.path.join(paks, name)
                log(f"Chép {name} ({os.path.getsize(src) // 1024} KB)…")
                tmp = dst + ".tmp"
                with open(src, "rb") as a, open(tmp, "wb") as b:
                    while True:
                        chunk = a.read(1 << 22)
                        if not chunk:
                            break
                        b.write(chunk)
                os.replace(tmp, dst)
                done.append(dst)
                if os.path.getsize(dst) != os.path.getsize(src):
                    raise PatchError(f"Chép {name} không đủ dung lượng.")
        except Exception as e:
            log("Có lỗi, đang gỡ các tệp vừa chép…")
            for dst in done:
                try:
                    os.remove(dst)
                except OSError:
                    pass
            raise PatchError(str(e)) if not isinstance(e, PatchError) else e
        log("Xong! Mở game, để ngôn ngữ English (US) để thấy bản Việt hóa.")

    # -------------------------------------------------------------- restore
    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        removed = 0
        for name in FILES:
            dst = os.path.join(self.paks(game_dir), name)
            for p in (dst, dst + ".tmp"):
                if os.path.isfile(p):
                    log(f"Xóa {name}…")
                    os.remove(p)
                    removed += 1
        log("Đã gỡ Việt hóa, game trở về như trước khi cài." if removed else "Không có gì để gỡ.")
