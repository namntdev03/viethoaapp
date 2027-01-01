"""Resident Evil Requiem (PC / Steam 3764200, RE Engine): Vietnamese text.

The game checks its own archives and refuses changed ones, so the translation only shows through REFramework
(praydog, MIT licence), which loads every archive in <game>/pak_mods. The game's data package carries the official
REFramework dinput8.dll (data/reframework); when the game folder has none, the app asks the player first and copies
it next to re9.exe only if they agree. The app adds one archive:

* VietHoaGame.pak - the English text slot replaced with Vietnamese, and the game's Latin fonts with the Vietnamese
                    letters added

No game file is changed. REFramework opens its own menu every time the game starts unless its "Remember Menu State"
option is on; the app turns that option on with the menu closed (Insert still opens it) and puts the old values
back when the translation is removed, unless the player changed them since.

Restoring deletes the archive (and pak_mods if the app created it and it is empty), and dinput8.dll if the app put
it there and it has not been replaced since. Files REFramework writes itself (its logs, the reframework folder) stay.
"""
import json
import os

from . import PatchError, Plugin as Base, cached_sha256, process_running
from .. import paths, registry

NAME = "VietHoaGame.pak"
MODS = "pak_mods"
EXE = "re9.exe"
BASE_PAK = "re_chunk_000.pak"
LOADER = "dinput8.dll"                                   # REFramework
CONFIG = "re2_fw_config.txt"                             # REFramework's settings (it keeps this name in every game)
MENU = {"REFrameworkConfig_RememberMenuState": "true", "REFrameworkConfig_MenuOpen": "false"}
RECORD = os.path.join(paths.STATE_ROOT, "re_requiem.json")
LOADER_DATA = "data/reframework/" + LOADER               # official build, same bytes as REFramework.zip's


def read_config(path):
    """[(key or None, raw line)] keeping every line as it is."""
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        lines = f.read().splitlines()
    return [((ln.split("=", 1)[0] if "=" in ln else None), ln) for ln in lines]


def write_config(path, rows):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write("".join(ln + "\n" for _k, ln in rows))
    os.replace(tmp, path)


def set_values(rows, values):
    """Returns the rows with values set (added at the end when missing), and what each key was before (None when
    absent)."""
    before, out, seen = {}, [], set()
    for k, ln in rows:
        if k in values:
            before[k] = ln.split("=", 1)[1]
            out.append((k, f"{k}={values[k]}"))
            seen.add(k)
        else:
            out.append((k, ln))
    for k, v in values.items():
        if k not in seen:
            before[k] = None
            out.append((k, f"{k}={v}"))
    return out, before


class Plugin(Base):
    id = "re_requiem"
    label = "Resident Evil Requiem (REFramework pak_mods)"
    safety = "Không sửa tệp gốc"
    install_options = ("loader",)                        # what the app's install request may ask for

    def valid_dir(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, EXE)) and os.path.isfile(os.path.join(d, BASE_PAK))

    def running(self):
        return process_running(EXE)

    # --------------------------------------------------------------- status
    def _installed(self, game_dir):
        """(present, up_to_date)"""
        dst = os.path.join(game_dir, MODS, NAME)
        if not os.path.isfile(dst):
            return False, False
        ours = self.data.info("data/" + NAME)
        same = bool(ours) and ours[0] == os.path.getsize(dst) and ours[1] == cached_sha256(dst)
        return True, same

    def has_loader(self, game_dir):
        return os.path.isfile(os.path.join(game_dir, LOADER))

    def warnings(self, game_dir, build):
        out = []
        if not self.has_loader(game_dir):
            out.append("Chưa có REFramework trong thư mục game nên game chưa hiện tiếng Việt. "
                       "Bấm \"Cài REFramework\" để app cài kèm.")
        made_for = self.profile.get("game_build", "")
        if build and made_for and build != made_for:
            out.append(f"Game đã cập nhật (bản {build}) khác bản mà Việt hóa này được làm cho (bản {made_for}). "
                       "Chữ mới có thể chưa dịch; nếu game lỗi, hãy gỡ Việt hóa và chờ bản mới.")
        return " ".join(out)

    def status(self, game_dir):
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))
        present, same = self._installed(game_dir)
        warn = self.warnings(game_dir, build)
        ask = action = None
        if not self.has_loader(game_dir):
            about = ("Resident Evil Requiem chỉ hiện tiếng Việt khi có REFramework (công cụ mod mã nguồn mở của "
                     "praydog). App sẽ tải nó cùng bản Việt hóa và chép tệp dinput8.dll vào cạnh re9.exe. "
                     "Gỡ Việt hóa sẽ gỡ luôn tệp này.")
            ask = {"title": "Cài kèm REFramework?", "body": about, "ok": "Cài cả REFramework",
                   "alt": "Chỉ cài Việt hóa", "option": "loader"}
            action = {"label": "Cài REFramework", "title": "Cài REFramework?", "body": about,
                      "ok": "Cài REFramework", "option": "loader"}
        common = {"warn": warn, "warn_action": action, "ask": ask, "build": build}
        if same:
            return {"state": "patched", "detail": "Đã Việt hóa", "note": "", **common}
        note = "Có bản Việt hóa cũ trong thư mục pak_mods." if present else ""
        return {"state": "clean", "detail": "Chưa Việt hóa", "note": note, **common}

    # -------------------------------------------------------------- install
    def install(self, game_dir, log, loader=False):
        """loader: the player agreed to have REFramework copied in when the game folder has none."""
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        need_pak = not self._installed(game_dir)[1]
        need_loader = loader and not self.has_loader(game_dir)
        if need_pak or need_loader:
            with self.data.folder(log) as folder:
                if need_pak:
                    mods = os.path.join(game_dir, MODS)
                    if not os.path.isdir(mods):
                        os.makedirs(mods)
                        self._remember(game_dir, {"made_mods": True})
                    self._copy(os.path.join(folder, "data", NAME), os.path.join(mods, NAME), log)
                if need_loader:
                    dst = os.path.join(game_dir, LOADER)
                    self._copy(os.path.join(folder, *LOADER_DATA.split("/")), dst, log)
                    self._remember(game_dir, {"made_loader": cached_sha256(dst)})
                    log("Đã cài REFramework.")
        if not need_pak:
            log("Tệp Việt hóa đã có và đúng bản.")
        self._hide_menu(game_dir, log)
        if self.has_loader(game_dir):
            log("Xong! Mở game, để ngôn ngữ chữ là English để thấy bản Việt hóa.")
        else:
            log("Đã chép bản Việt hóa, nhưng game chỉ hiện tiếng Việt khi có REFramework. "
                "Bấm \"Cài REFramework\" trên trang game khi bạn muốn cài.")

    def _copy(self, source, dst, log):
        """Copy to dst through a temporary file, so the game never sees half a file."""
        name = os.path.basename(dst)
        if not os.path.isfile(source):
            raise PatchError(f"Thiếu dữ liệu Việt hóa: {name}")
        tmp = dst + ".tmp"
        log(f"Chép {name} ({os.path.getsize(source) // 1024} KB)…")
        try:
            with open(source, "rb") as a, open(tmp, "wb") as b:
                while True:
                    chunk = a.read(1 << 22)
                    if not chunk:
                        break
                    b.write(chunk)
            if os.path.getsize(tmp) != os.path.getsize(source):
                raise PatchError(f"Chép {name} không đủ dung lượng.")
            os.replace(tmp, dst)
        except Exception as e:
            if os.path.isfile(tmp):
                os.remove(tmp)
            raise e if isinstance(e, PatchError) else PatchError(str(e))

    # ------------------------------------------------ REFramework's start-up menu
    def _record(self):
        try:
            with open(RECORD, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _remember(self, game_dir, values):
        rec = self._record()
        rec.setdefault(os.path.normcase(os.path.normpath(game_dir)), {}).update(values)
        os.makedirs(os.path.dirname(RECORD), exist_ok=True)
        with open(RECORD, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)

    def _forget(self, game_dir):
        rec = self._record()
        mine = rec.pop(os.path.normcase(os.path.normpath(game_dir)), {})
        if mine:
            with open(RECORD, "w", encoding="utf-8") as f:
                json.dump(rec, f, ensure_ascii=False, indent=1)
        return mine

    def _hide_menu(self, game_dir, log):
        """Turn on "Remember Menu State" with the menu closed, unless the player already chose that option. Done even
        before REFramework is copied in: it reads the settings file it finds on its first start."""
        path = os.path.join(game_dir, CONFIG)
        rows = read_config(path)
        current = dict(rows or [])
        if current.get("REFrameworkConfig_RememberMenuState", "").split("=", 1)[-1] == "true":
            return                                       # the player's own choice, open or closed
        new, before = set_values(rows or [], MENU)
        write_config(path, new)
        self._remember(game_dir, {"menu": before, "made_config": rows is None})
        log("Tắt menu REFramework tự bật khi mở game (phím Insert vẫn mở được).")

    def _restore_menu(self, game_dir, mine, log):
        before = mine.get("menu")
        path = os.path.join(game_dir, CONFIG)
        rows = read_config(path)
        if not before or rows is None:
            return
        current = {k: ln.split("=", 1)[1] for k, ln in rows if k in MENU}
        if current != MENU:
            return                                       # changed since: the player's settings now, leave them
        out = []
        for k, ln in rows:
            if k in MENU:
                if before.get(k) is not None:
                    out.append((k, f"{k}={before[k]}"))
            else:
                out.append((k, ln))
        if mine.get("made_config") and not out:
            os.remove(path)
        else:
            write_config(path, out)
        log("Trả lại cài đặt menu REFramework như trước khi cài.")

    # -------------------------------------------------------------- restore
    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        removed = 0
        mods = os.path.join(game_dir, MODS)
        dst = os.path.join(mods, NAME)
        for p in (dst, dst + ".tmp"):
            if os.path.isfile(p):
                log(f"Xóa {os.path.basename(p)}…")
                os.remove(p)
                removed += 1
        mine = self._forget(game_dir)
        dll = os.path.join(game_dir, LOADER)
        if mine.get("made_loader") and os.path.isfile(dll) and cached_sha256(dll) == mine["made_loader"]:
            log("Xóa REFramework (dinput8.dll) mà app đã cài…")
            os.remove(dll)
            removed += 1
        self._restore_menu(game_dir, mine, log)
        if mine.get("made_mods") and os.path.isdir(mods) and not os.listdir(mods):
            os.rmdir(mods)
        log("Đã gỡ Việt hóa, game trở về như trước khi cài." if removed else "Không có gì để gỡ.")
