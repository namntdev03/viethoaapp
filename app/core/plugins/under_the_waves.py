"""Under The Waves (PC / Steam 1975440, Unreal Engine 4.27): Vietnamese text.

Nothing in the game is modified. One extra "_P" patch pak is copied into UnderTheWaves/Content/Paks:

* AAA_VietHoaGame_P.pak - English UI tables and subtitles replaced with Vietnamese, plus a fallback font that has
                          the Vietnamese letters

Restoring just deletes that file.
"""
import os

from . import PatchError, Plugin as Base, cached_sha256, process_running
from .. import registry

NAME = "AAA_VietHoaGame_P.pak"
PAKS = os.path.join("UnderTheWaves", "Content", "Paks")
BASE_PAK = "pakchunk0-WindowsNoEditor.pak"
EXES = ("UnderTheWaves.exe", "UnderTheWaves-Win64-Shipping.exe")


class Plugin(Base):
    id = "under_the_waves"
    label = "Under The Waves (Unreal pak)"
    safety = "Không sửa tệp gốc"

    def paks(self, game_dir):
        return os.path.join(game_dir, PAKS)

    def valid_dir(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, EXES[0])) and \
            os.path.isfile(os.path.join(self.paks(d), BASE_PAK))

    def running(self):
        return any(process_running(e) for e in EXES)

    # --------------------------------------------------------------- status
    def _installed(self, game_dir):
        """(present, up_to_date)"""
        dst = os.path.join(self.paks(game_dir), NAME)
        if not os.path.isfile(dst):
            return False, False
        ours = self.data.info("data/" + NAME)
        same = bool(ours) and ours[0] == os.path.getsize(dst) and ours[1] == cached_sha256(dst)
        return True, same

    def status(self, game_dir):
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))
        present, same = self._installed(game_dir)
        if same:
            return {"state": "patched", "detail": "Đã Việt hóa", "note": "", "build": build}
        note = "Có bản Việt hóa cũ trong thư mục Paks. Bấm cài để cập nhật." if present else ""
        return {"state": "clean", "detail": "Chưa Việt hóa", "note": note, "build": build}

    # -------------------------------------------------------------- install
    def install(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        if self._installed(game_dir)[1]:
            log("Đã Việt hóa rồi, không cần cài lại.")
            return
        with self.data.folder(log) as folder:
            self._copy(os.path.join(folder, "data", NAME), os.path.join(self.paks(game_dir), NAME), log)
        log("Xong! Mở game, để ngôn ngữ chữ là English để thấy bản Việt hóa.")

    def _copy(self, source, dst, log):
        if not os.path.isfile(source):
            raise PatchError(f"Thiếu dữ liệu Việt hóa: {NAME}")
        tmp = dst + ".tmp"
        log(f"Chép {NAME} ({os.path.getsize(source) // 1024} KB)…")
        try:
            with open(source, "rb") as a, open(tmp, "wb") as b:
                while True:
                    chunk = a.read(1 << 22)
                    if not chunk:
                        break
                    b.write(chunk)
            if os.path.getsize(tmp) != os.path.getsize(source):
                raise PatchError(f"Chép {NAME} không đủ dung lượng.")
            os.replace(tmp, dst)
        except Exception as e:
            if os.path.isfile(tmp):
                os.remove(tmp)
            raise e if isinstance(e, PatchError) else PatchError(str(e))

    # -------------------------------------------------------------- restore
    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        removed = 0
        dst = os.path.join(self.paks(game_dir), NAME)
        for p in (dst, dst + ".tmp"):
            if os.path.isfile(p):
                log(f"Xóa {os.path.basename(p)}…")
                os.remove(p)
                removed += 1
        log("Đã gỡ Việt hóa, game trở về như trước khi cài." if removed else "Không có gì để gỡ.")
