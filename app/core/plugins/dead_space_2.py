"""Dead Space 2 (PC / Steam 47780): Vietnamese text + fonts.

DS2DAT0.DAT is never rewritten in place. The two prepared containers (fonts #618, localisation #1796) are appended to
the end of the archive and the two table-of-contents entries are repointed. A journal makes the change exactly
reversible (the archive is truncated back to its original length and the TOC restored).
"""
import hashlib
import json
import os
import sys

from . import PatchError, Plugin as Base
from .. import paths, registry

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "_ds2"))
import ds2lib  # noqa: E402

ORIG_SIZE = 2145060192
ORIG_MD5 = "55809FF163BFE9334BEC26BECBC85857"
ENTRIES = (618, 1796)                       # fonts container, localisation container
FILES = {618: "fonts_container.bin", 1796: "lh2_container.bin"}


class Plugin(Base):
    id = "dead_space_2"
    label = "Dead Space 2 (kho BIGH)"
    safety = "Gỡ về đúng bản gốc"

    def __init__(self, profile):
        super().__init__(profile)
        self.state_dir = os.path.join(paths.STATE_ROOT, "state", profile["id"])
        self._md5 = None

    # ---------------------------------------------------------------- paths
    def dat(self, game_dir):
        return os.path.join(game_dir, "DS2DAT0.DAT")

    def valid_dir(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, "deadspace2.exe")) and os.path.isfile(self.dat(d))

    def _manifest_path(self):
        return os.path.join(self.state_dir, "manifest.json")

    def _manifest(self):
        try:
            return json.load(open(self._manifest_path(), encoding="utf-8"))
        except Exception:
            return None

    def _journal(self, idx):
        return os.path.join(self.state_dir, f"journal_{idx}.json")

    # --------------------------------------------------------------- status
    def _md5_of(self, path, log=None):
        st = os.stat(path)
        key = (st.st_size, st.st_mtime_ns)
        if self._md5 and self._md5[0] == key:
            return self._md5[1]
        if log:
            log("Đang kiểm tra tệp gốc (khoảng 10–20 giây)…")
        h = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 22), b""):
                h.update(chunk)
        self._md5 = (key, h.hexdigest().upper())
        return self._md5[1]

    def status(self, game_dir):
        dat = self.dat(game_dir)
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))
        size = os.path.getsize(dat)
        man = self._manifest()
        if man and size == man.get("size"):
            try:
                big = ds2lib.Big(dat)
                if all(big.entry(i)[0] == man["entries"][str(i)] for i in ENTRIES):
                    return {"state": "patched", "detail": "Đã Việt hóa", "note": "", "build": build}
            except Exception:
                pass
        if size == ORIG_SIZE:
            return {"state": "clean", "detail": "Chưa Việt hóa", "note": "", "build": build}
        return {"state": "clean", "detail": "Chưa Việt hóa",
                "note": "Tệp DS2DAT0.DAT khác bản gốc đã biết (có thể game vừa cập nhật hoặc đã bị can thiệp).",
                "build": build}

    # -------------------------------------------------------------- install
    def install(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        dat = self.dat(game_dir)
        st = self.status(game_dir)
        if st["state"] == "patched":
            log("Đã Việt hóa rồi, không cần cài lại.")
            return
        if os.path.getsize(dat) != ORIG_SIZE or self._md5_of(dat, log) != ORIG_MD5:
            raise PatchError("DS2DAT0.DAT không phải bản gốc mà bản Việt hóa này được làm cho. "
                             "Hãy xác minh tệp game trên Steam rồi cài lại.")
        with self.data.folder(log) as folder:            # get the translation before touching the game
            containers = {}
            for idx in ENTRIES:
                source = os.path.join(folder, "data", FILES[idx])
                if not os.path.isfile(source):
                    raise PatchError(f"Thiếu dữ liệu Việt hóa: {FILES[idx]}")
                with open(source, "rb") as f:
                    containers[idx] = f.read()
        os.makedirs(self.state_dir, exist_ok=True)
        for idx in ENTRIES:
            if os.path.exists(self._journal(idx)):
                os.remove(self._journal(idx))
        try:
            entries = {}
            labels = {618: "font chữ (có dấu tiếng Việt)", 1796: "văn bản tiếng Việt"}
            for idx in ENTRIES:
                data = containers[idx]
                log(f"Ghi {labels[idx]} ({len(data) // 1024} KB)…")
                off, _ = ds2lib.patch_entry(dat, idx, data, self._journal(idx))
                entries[str(idx)] = off
                if ds2lib.Big(dat).read(idx)[:len(data)] != data:
                    raise PatchError("Dữ liệu ghi vào không khớp, đang hoàn tác.")
            json.dump({"size": os.path.getsize(dat), "entries": entries}, open(self._manifest_path(), "w", encoding="utf-8"))
        except Exception as e:
            log("Có lỗi, đang hoàn tác để tệp game trở về nguyên vẹn…")
            self._undo(dat)
            raise PatchError(str(e)) if not isinstance(e, PatchError) else e
        log("Xong! Mở game để chơi bằng tiếng Việt.")

    # -------------------------------------------------------------- restore
    def _undo(self, dat):
        for idx in reversed(ENTRIES):
            j = self._journal(idx)
            if os.path.exists(j):
                ds2lib.restore_from_journal(j)
                os.remove(j)
        if os.path.exists(self._manifest_path()):
            os.remove(self._manifest_path())

    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        dat = self.dat(game_dir)
        st = self.status(game_dir)
        if st["state"] != "patched":
            if os.path.getsize(dat) == ORIG_SIZE:
                log("Game đang ở bản gốc, không cần khôi phục.")
                return
            raise PatchError("Tệp game đã đổi sau khi Việt hóa (có thể game vừa cập nhật), "
                             "nên không thể khôi phục an toàn. Hãy xác minh tệp game trên Steam.")
        log("Gỡ dữ liệu Việt hóa khỏi kho game…")
        self._undo(dat)
        if os.path.getsize(dat) != ORIG_SIZE or self._md5_of(dat, log) != ORIG_MD5:
            raise PatchError("Đã gỡ nhưng tệp chưa khớp bản gốc. Hãy xác minh tệp game trên Steam.")
        log("Đã khôi phục đúng bản gốc.")

