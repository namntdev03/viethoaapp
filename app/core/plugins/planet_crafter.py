"""The Planet Crafter (PC / Steam 1284190, Unity): Vietnamese text.

All text lives in one TextAsset ("LocalizationSpaceCrafter") inside resources.assets: '*'-separated rows, one column per
language. The prepared table borrows the last column (Italian) for Vietnamese, labelled "Tiếng Việt" in the language list.

resources.assets (173 MB) is never rewritten. The new TextAsset is appended to the end of the file and the asset's entry in
the object table (data offset + size) and the file-size field in the header are repointed. A journal makes the change
exactly reversible (the file is truncated back and the three fields are restored).
"""
import hashlib
import json
import os
import struct

from . import PatchError, Plugin as Base
from .. import paths, registry

DATA = "Planet Crafter_Data"
ASSET = "resources.assets"
NAME = b"LocalizationSpaceCrafter"
TABLE = "loc.vi.txt"


# ------------------------------------------------------------ serialized file
def _header(f):
    f.seek(0)
    h = f.read(40)
    if len(h) < 40 or struct.unpack_from(">I", h, 8)[0] < 22:
        raise PatchError("Định dạng resources.assets không được hỗ trợ.")
    msz, = struct.unpack_from(">I", h, 20)
    fsz, doff = struct.unpack_from(">qq", h, 24)
    return msz, fsz, doff


def _align(n, a):
    return (n + a - 1) // a * a


def _find_entry(f):
    """Locate the object-table entry of the localisation TextAsset -> dict (entry position and current values)."""
    msz, fsz, doff = _header(f)
    f.seek(0)
    meta = f.read(doff)
    for pos in range(64, doff - 24, 4):
        pid, start, size, tid = struct.unpack_from("<qqIi", meta, pos)
        if size < 1000 or start < 0 or start + size > fsz - doff or pid <= 0 or pid > 1 << 40:
            continue
        f.seek(doff + start)
        head = f.read(4 + len(NAME))
        if len(head) == 4 + len(NAME) and struct.unpack_from("<I", head, 0)[0] == len(NAME) and head[4:] == NAME:
            return {"pos": pos, "start": start, "size": size, "fsz": fsz, "doff": doff, "pid": pid}
    raise PatchError("Không tìm thấy bảng ngôn ngữ trong resources.assets (game có thể đã cập nhật).")


def _read_object(f, e):
    f.seek(e["doff"] + e["start"])
    raw = f.read(e["size"])
    n1 = struct.unpack_from("<I", raw, 0)[0]
    p = _align(4 + n1, 4)
    n2 = struct.unpack_from("<I", raw, p)[0]
    s0 = p + 4
    return raw, s0, n2


def _script(f, e):
    raw, s0, n2 = _read_object(f, e)
    return raw[s0:s0 + n2]


def _new_object(f, e, text):
    raw, s0, n2 = _read_object(f, e)
    tail = raw[_align(s0 + n2, 4):]
    return raw[:s0 - 4] + struct.pack("<I", len(text)) + text + b"\0" * (_align(len(text), 4) - len(text)) + tail


class Plugin(Base):
    id = "planet_crafter"
    label = "The Planet Crafter (Unity)"
    safety = "Gỡ về đúng bản gốc"

    def __init__(self, profile):
        super().__init__(profile)
        self.state_dir = os.path.join(paths.STATE_ROOT, "state", profile["id"])

    def asset(self, game_dir):
        return os.path.join(game_dir, DATA, ASSET)

    def valid_dir(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, "Planet Crafter.exe")) and os.path.isfile(self.asset(d))

    def _journal_path(self):
        return os.path.join(self.state_dir, "journal.json")

    def _journal(self):
        try:
            return json.load(open(self._journal_path(), encoding="utf-8"))
        except Exception:
            return None

    def _table(self, log):
        with self.data.folder(log) as folder:
            p = os.path.join(folder, "data", TABLE)
            if not os.path.isfile(p):
                raise PatchError(f"Thiếu dữ liệu Việt hóa: {TABLE}")
            with open(p, "rb") as f:
                return f.read()

    # --------------------------------------------------------------- status
    def status(self, game_dir):
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))
        try:
            with open(self.asset(game_dir), "rb") as f:
                e = _find_entry(f)
                cur = hashlib.sha256(_script(f, e)).hexdigest()
        except PatchError as ex:
            return {"state": "clean", "detail": "Chưa Việt hóa", "note": str(ex), "build": build}
        ours = self.data.info("data/" + TABLE)
        if ours and cur == ours[1]:
            return {"state": "patched", "detail": "Đã Việt hóa", "note": "", "build": build}
        note = ""
        if self._journal():
            note = "Game đã thay đổi sau lần cài Việt hóa trước (có thể vừa cập nhật)."
        return {"state": "clean", "detail": "Chưa Việt hóa", "note": note, "build": build}

    # -------------------------------------------------------------- install
    def install(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        path = self.asset(game_dir)
        st = self.status(game_dir)
        if st["state"] == "patched":
            log("Đã Việt hóa rồi, không cần cài lại.")
            return
        text = self._table(log)                      # get the translation before touching the game
        os.makedirs(self.state_dir, exist_ok=True)
        jp = self._journal_path()
        old_j = self._journal()
        if old_j and old_j.get("new_fsz"):
            # our own earlier patch (an older translation) is still the last thing in the file: go back to the original first
            with open(path, "r+b") as f:
                if os.fstat(f.fileno()).st_size == old_j["new_fsz"]:
                    log("Gỡ bản dịch cũ trước khi cập nhật…")
                    self._undo(f, old_j)
        with open(path, "r+b") as f:
            e = _find_entry(f)
            old = _script(f, e)
            # remember the exact original state before touching anything
            j = {"fsz": e["fsz"], "start": e["start"], "size": e["size"], "pos": e["pos"],
                 "sha": hashlib.sha256(old).hexdigest()}
            json.dump(j, open(jp, "w", encoding="utf-8"))
            log(f"Ghi bảng chữ tiếng Việt ({len(text) // 1024} KB)…")
            obj = _new_object(f, e, text)
            rel = _align(e["fsz"] - e["doff"], 16)
            try:
                f.seek(e["doff"] + rel)
                f.write(obj)
                new_fsz = e["doff"] + rel + len(obj)
                j["new_fsz"] = new_fsz
                json.dump(j, open(jp, "w", encoding="utf-8"))
                f.seek(e["pos"] + 8)
                f.write(struct.pack("<qI", rel, len(obj)))
                f.seek(24)
                f.write(struct.pack(">q", new_fsz))
                f.flush()
                os.fsync(f.fileno())
            except Exception as ex:
                log("Có lỗi, đang hoàn tác để tệp game trở về nguyên vẹn…")
                self._undo(f, j)
                raise PatchError(str(ex))
        chk = self.status(game_dir)
        if chk["state"] != "patched":
            with open(path, "r+b") as f:
                self._undo(f, self._journal())
            raise PatchError("Dữ liệu ghi vào không khớp, đã hoàn tác.")
        log("Xong! Mở game, vào Tùy chọn → Ngôn ngữ và chọn “Tiếng Việt”.")

    # -------------------------------------------------------------- restore
    def _undo(self, f, j):
        f.seek(j["pos"] + 8)
        f.write(struct.pack("<qI", j["start"], j["size"]))
        f.seek(24)
        f.write(struct.pack(">q", j["fsz"]))
        f.truncate(j["fsz"])
        f.flush()
        os.fsync(f.fileno())

    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        j = self._journal()
        st = self.status(game_dir)
        if st["state"] != "patched":
            log("Game đang ở bản gốc, không cần khôi phục.")
            return
        if not j:
            raise PatchError("Không có nhật ký cài đặt nên không thể khôi phục an toàn. "
                             "Hãy xác minh tệp game trên Steam.")
        log("Gỡ bảng chữ tiếng Việt khỏi resources.assets…")
        with open(self.asset(game_dir), "r+b") as f:
            self._undo(f, j)
        with open(self.asset(game_dir), "rb") as f:
            e = _find_entry(f)
            ok = e["fsz"] == j["fsz"] and hashlib.sha256(_script(f, e)).hexdigest() == j["sha"]
        if not ok:
            raise PatchError("Đã gỡ nhưng tệp chưa khớp bản gốc. Hãy xác minh tệp game trên Steam.")
        os.remove(self._journal_path())
        log("Đã khôi phục đúng bản gốc.")
