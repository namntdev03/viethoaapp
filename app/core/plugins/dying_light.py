"""Dying Light (PC / Steam 239140, Chrome Engine 6): Vietnamese text + fonts in place of the English language.

The game reads its texts and fonts from DW/DataEn.pak (plain zip) and the DLC text files next to it, so unlike the
other games the originals have to be replaced. What the app puts into the game folder:

* DW/DataEn.pak                                  - the English texts, subtitles and fonts, Vietnamese
* DW/DataEn/Data/menu_common_PC.rpack            - new file: the font textures with the Vietnamese letters
* DW_DLC1 / DW_DLC16 .../DataEn/Data/Maps/*.bin  - the DLC texts (The Following, Bozak Horde), if the DLC is there

Every file the app replaces keeps the original next to it as "<name>.vhg_orig"; restoring puts it back. A file that
is neither the original nor ours (someone else's mod) is never overwritten. The game notices the changed
DataEn.pak and says "modified data" when playing co-op; the app tells the player before installing.
"""
import hashlib
import os

from . import PatchError, Plugin as Base, cached_sha256, process_running
from .. import registry

EXE = "DyingLightGame.exe"
BASE_PAK = os.path.join("DW", "Data0.pak")
BACKUP = ".vhg_orig"

# (name in data/, path in the game folder, SHA-256 of the English original; None = a file that is new)
TARGETS = (
    ("DataEn.pak", "DW/DataEn.pak",
     "055fc1322a7275b9ff3dfa0246b34c313137cc13f0ad67e562502a65e17a55ba"),
    ("menu_common_PC.rpack", "DW/DataEn/Data/menu_common_PC.rpack", None),
    ("DLC1_common_texts_all_DLC1.bin", "DW_DLC1/DataEn/Data/Maps/common_texts_all_DLC1.bin",
     "87014cbfa6104d7725bc768c60d6d9529dbe704be9d3de45542afe4fc60877da"),
    ("DLC16_common_texts_all_DLC16.bin", "DW_DLC16/DataEn/Data/Maps/common_texts_all_DLC16.bin",
     "9a805d5586da93f955ec0b23cc5ee41ed08ca17cecbb0f461f731e3f3ee1e539"),
    ("DLC16_stadium_texts_all.bin", "DW_DLC16/DataEn/Data/Maps/stadium_texts_all.bin",
     "db03f965df5d34b010a72b526b2458b0880cb1510f25dcea0cba8ce5c5daa977"),
)
MADE_DIRS = ("DW/DataEn/Data", "DW/DataEn")              # folders the app creates for the new file, removed when empty


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


class Plugin(Base):
    id = "dying_light"
    label = "Dying Light (thay DataEn.pak)"
    safety = "Sao lưu gốc tự động"
    install_options = ("modified",)                       # the player agreed to the "modified data" warning

    def valid_dir(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, EXE)) and os.path.isfile(os.path.join(d, BASE_PAK))

    def running(self):
        return process_running(EXE)

    def path(self, game_dir, rel):
        return os.path.join(game_dir, *rel.split("/"))

    def targets(self, game_dir):
        """Targets that apply on this machine: every one, except DLC files of a DLC that is not installed."""
        out = []
        for name, rel, orig in TARGETS:
            if orig and rel.startswith("DW_DLC") and not os.path.isfile(self.path(game_dir, rel)):
                continue
            out.append((name, self.path(game_dir, rel), orig))
        return out

    # --------------------------------------------------------------- status
    def _state(self, game_dir):
        """-> (ours, original, other): how many target files are ours / the English original or absent / unknown."""
        ours = orig = other = 0
        for name, dst, original in self.targets(game_dir):
            want = self.data.info("data/" + name)
            if os.path.isfile(dst):
                s = (os.path.getsize(dst), cached_sha256(dst))
                if want and s == tuple(want):
                    ours += 1
                elif original and (s[1] == original or os.path.isfile(dst + BACKUP)):
                    orig += 1                              # the English original, or an older version of ours
                else:
                    other += 1
            elif original is None:
                orig += 1
            else:
                other += 1
        return ours, orig, other

    def warnings(self, build):
        made_for = self.profile.get("game_build", "")
        if build and made_for and build != made_for:
            return (f"Game đã cập nhật (bản {build}) khác bản mà Việt hóa này được làm cho (bản {made_for}). "
                    "Chữ mới có thể chưa dịch; nếu game lỗi, hãy gỡ Việt hóa và chờ bản mới.")
        return ""

    def status(self, game_dir):
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))
        ours, orig, other = self._state(game_dir)
        common = {"warn": self.warnings(build), "warn_action": None, "build": build, "ask": self._ask()}
        total = len(self.targets(game_dir))
        if ours == total:
            return {"state": "patched", "detail": "Đã Việt hóa", "note": "", **common, "ask": None}
        note = ""
        if ours and ours < total:
            note = "Việt hóa đang cài dở hoặc có tệp cũ. Bấm cài để cập nhật."
        elif other:
            note = ("Có tệp dữ liệu của game đã bị thay bởi mod khác hoặc bản game khác bản gốc; "
                    "app sẽ không ghi đè lên chúng.")
        return {"state": "clean", "detail": "Chưa Việt hóa", "note": note, **common}

    def _ask(self):
        body = ("Dying Light kiểm tra tệp dữ liệu của chính nó. Việt hóa phải thay tệp DataEn.pak, nên game sẽ báo "
                "“dữ liệu đã bị chỉnh sửa” và chơi chung (co-op) bị hạn chế khi dùng bản Việt hóa. "
                "Chơi một mình, file lưu, tiến trình và thành tựu không bị ảnh hưởng. "
                "Gỡ Việt hóa sẽ trả lại đúng tệp gốc.")
        return {"title": "Cài Việt hóa Dying Light?", "body": body, "ok": "Tôi hiểu, cài Việt hóa",
                "alt": "Không cài", "option": "modified"}

    # -------------------------------------------------------------- install
    def install(self, game_dir, log, modified=False):
        """modified: the player agreed to the "modified data" warning."""
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        if not modified:
            raise PatchError("Chưa cài: bạn cần đồng ý với cảnh báo “dữ liệu đã bị chỉnh sửa” của game.")
        todo = []
        for name, dst, original in self.targets(game_dir):
            want = self.data.info("data/" + name)
            if not want:
                raise PatchError(f"Thiếu dữ liệu Việt hóa: {name}")
            if os.path.isfile(dst):
                s = (os.path.getsize(dst), cached_sha256(dst))
                if s == tuple(want):
                    continue
                if original is None or s[1] == original or os.path.isfile(dst + BACKUP):
                    todo.append((name, dst, original))
                    continue
                raise PatchError(f"Tệp {os.path.basename(dst)} của game khác bản gốc (đã bị mod khác hoặc bản game "
                                 "khác thay). App không ghi đè lên nó. Hãy kiểm tra lại tệp game trong Steam "
                                 "(Verify integrity) rồi cài lại.")
            else:
                todo.append((name, dst, original))
        if not todo:
            log("Đã Việt hóa rồi, không cần cài lại.")
            return
        done = []
        try:
            with self.data.folder(log) as folder:
                for name, dst, original in todo:
                    self._put(os.path.join(folder, "data", name), dst, original, log, done)
        except Exception as e:
            log("Có lỗi, đang trả các tệp về như cũ…")
            self._undo(done)
            raise e if isinstance(e, PatchError) else PatchError(str(e))
        log("Xong! Trong Steam, để ngôn ngữ của game là English, rồi mở game để thấy bản Việt hóa.")

    def _put(self, source, dst, original, log, done):
        name = os.path.basename(dst)
        if not os.path.isfile(source):
            raise PatchError(f"Thiếu dữ liệu Việt hóa: {name}")
        made_dir = []
        folder = os.path.dirname(dst)
        while not os.path.isdir(folder):
            made_dir.append(folder)
            folder = os.path.dirname(folder)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        backup = dst + BACKUP
        log(f"Chép {name} ({os.path.getsize(source) // 1024} KB)…")
        if original and os.path.isfile(dst) and not os.path.isfile(backup):
            with open(dst, "rb") as a, open(backup + ".tmp", "wb") as b:
                while True:
                    chunk = a.read(1 << 22)
                    if not chunk:
                        break
                    b.write(chunk)
            os.replace(backup + ".tmp", backup)
        tmp = dst + ".tmp"
        done.append((dst, original, bool(original), made_dir))
        with open(source, "rb") as a, open(tmp, "wb") as b:
            while True:
                chunk = a.read(1 << 22)
                if not chunk:
                    break
                b.write(chunk)
        if os.path.getsize(tmp) != os.path.getsize(source):
            raise PatchError(f"Chép {name} không đủ dung lượng.")
        os.replace(tmp, dst)

    def _undo(self, done):
        """Put back what an install that failed had already done."""
        for dst, original, had_backup, made_dir in reversed(done):
            try:
                if os.path.isfile(dst + ".tmp"):
                    os.remove(dst + ".tmp")
                backup = dst + BACKUP
                if original and os.path.isfile(backup):
                    os.replace(backup, dst)
                elif not original and os.path.isfile(dst):
                    os.remove(dst)
                for d in made_dir:
                    if os.path.isdir(d) and not os.listdir(d):
                        os.rmdir(d)
            except OSError:
                pass

    # -------------------------------------------------------------- restore
    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        removed = 0
        for name, dst, original in self.targets(game_dir):
            want = self.data.info("data/" + name)
            backup = dst + BACKUP
            for p in (dst + ".tmp", backup + ".tmp"):
                if os.path.isfile(p):
                    os.remove(p)
            if not os.path.isfile(dst):
                continue
            ours = bool(want) and (os.path.getsize(dst), cached_sha256(dst)) == tuple(want)
            if original is None:
                if ours:
                    log(f"Xóa {os.path.basename(dst)}…")
                    os.remove(dst)
                    removed += 1
                continue
            if ours and os.path.isfile(backup):
                log(f"Trả lại {os.path.basename(dst)} gốc…")
                os.replace(backup, dst)
                removed += 1
            elif ours:
                raise PatchError(f"Không tìm thấy bản sao lưu của {os.path.basename(dst)}. "
                                 "Hãy kiểm tra lại tệp game trong Steam (Verify integrity) để lấy lại tệp gốc.")
            elif os.path.isfile(backup) and _sha(dst) == original:
                os.remove(backup)                          # the game was repaired some other way
        for rel in MADE_DIRS:
            d = self.path(game_dir, rel)
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
        log("Đã gỡ Việt hóa, game trở về như trước khi cài." if removed else "Không có gì để gỡ.")
