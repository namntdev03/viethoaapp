"""Generic plugin for games that keep their text in one JSON or .properties-style file.

profile.options = {"target": "relative/path/in/game", "format": "json" | "properties"}
The translated text replaces the values of the target file (key set and structure stay identical).
Originals are backed up and can be restored.
"""
import copy
import hashlib
import json
import os
import re
import shutil
import time

from . import PatchError, Plugin as Base, cached_sha256
from .. import paths, registry


# ------------------------------------------------------------ file formats
def _has_text(s):
    return isinstance(s, str) and re.search(r"[^\W\d_]", s) is not None


def _read_text(path):
    raw = open(path, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    return raw.decode("utf-8-sig"), bom


def _write_text(path, text, bom):
    tmp = path + ".viethoa.tmp"
    with open(tmp, "wb") as f:
        f.write((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))
    os.replace(tmp, path)


def _flatten(node, prefix=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _flatten(v, f"{prefix}{k}/")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _flatten(v, f"{prefix}{i}/")
    elif _has_text(node):
        yield prefix[:-1], node


def _set_path(root, key, value):
    parts = key.split("/")
    node = root
    for p in parts[:-1]:
        node = node[int(p)] if isinstance(node, list) else node[p]
    last = parts[-1]
    if isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value


def _indent_of(text):
    m = re.search(r"\n([ \t]+)\S", text)
    if not m:
        return None
    return m.group(1) if m.group(1).startswith("\t") else len(m.group(1))


_PROP = re.compile(r"^(\s*)([^#!\s=:][^=:]*?)(\s*[=:]\s*)(.*)$")


def extract(path, fmt):
    text, _ = _read_text(path)
    if fmt == "json":
        return list(_flatten(json.loads(text)))
    if fmt == "properties":
        out = []
        for line in text.splitlines():
            m = _PROP.match(line)
            if m and _has_text(m.group(4)):
                out.append((m.group(2).strip(), m.group(4)))
        return out
    raise PatchError(f"Định dạng '{fmt}' chưa được hỗ trợ.")


def render(path, fmt, translations):
    """Return (new_text, bom, replaced_count) using the ORIGINAL file at `path`."""
    text, bom = _read_text(path)
    n = 0
    if fmt == "json":
        data = json.loads(text)
        out = copy.deepcopy(data)
        for key, val in _flatten(data):
            vi = translations.get(key)
            if vi:
                _set_path(out, key, vi)
                n += 1
        new = json.dumps(out, ensure_ascii=False, indent=_indent_of(text))
        if text.endswith("\n"):
            new += "\n"
        return new, bom, n
    if fmt == "properties":
        lines = []
        for line in text.splitlines(keepends=True):
            m = _PROP.match(line.rstrip("\r\n"))
            if m and _has_text(m.group(4)) and translations.get(m.group(2).strip()):
                eol = line[len(line.rstrip("\r\n")):]
                line = m.group(1) + m.group(2) + m.group(3) + translations[m.group(2).strip()] + eol
                n += 1
            lines.append(line)
        return "".join(lines), bom, n
    raise PatchError(f"Định dạng '{fmt}' chưa được hỗ trợ.")


def guard_structure(orig_path, new_path, fmt, translations):
    """Only values of translated keys may differ; keys and everything else must match."""
    a, b = dict(extract(orig_path, fmt)), dict(extract(new_path, fmt))
    if list(a) != list(b):
        raise PatchError("Bộ khóa của tệp bị thay đổi, dừng để không làm hỏng game.")
    bad = [k for k in a if a[k] != b[k] and not translations.get(k)]
    if bad:
        raise PatchError(f"Có {len(bad)} chuỗi bị đổi ngoài bản dịch (ví dụ '{bad[0]}'), dừng lại.")


# ------------------------------------------------------------------ plugin
class Plugin(Base):
    id = "text_table"
    label = "Tệp văn bản (JSON / properties)"
    safety = "Sao lưu gốc tự động"

    def __init__(self, profile):
        super().__init__(profile)
        self.opt = profile.get("options", {})
        self.state_dir = os.path.join(paths.STATE_ROOT, "state", profile["id"])

    def target(self, game_dir):
        rel = self.opt["target"]
        p = os.path.normpath(os.path.join(game_dir, rel))
        if not os.path.normcase(p).startswith(os.path.normcase(os.path.normpath(game_dir)) + os.sep):
            raise PatchError("Đường dẫn tệp ngôn ngữ không hợp lệ.")
        return p

    def valid_dir(self, d):
        return bool(d) and os.path.isdir(d) and os.path.isfile(os.path.join(d, self.opt.get("target", "")))

    # -- manifest
    def _manifest(self):
        try:
            return json.load(open(os.path.join(self.state_dir, "manifest.json"), encoding="utf-8"))
        except Exception:
            return None

    def _orig(self):
        return os.path.join(self.state_dir, "original.bak")

    def status(self, game_dir):
        t = self.target(game_dir)
        cur = cached_sha256(t)
        man = self._manifest()
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))
        if man and man.get("patched") == cur:
            return {"state": "patched", "detail": "Đã Việt hóa", "note": "", "build": build}
        note = "Game đã được cập nhật kể từ lần sao lưu trước." if man and man.get("original") != cur else ""
        return {"state": "clean", "detail": "Chưa Việt hóa", "note": note, "build": build}

    def install(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        from .. import store
        fmt = self.opt.get("format", "json")
        target = self.target(game_dir)
        tr_table = store.Table(registry.translation_path(self.profile))
        translations = {k: v for k, v in zip(tr_table.keys, tr_table.vi) if v.strip()}
        if not translations:
            raise PatchError("Chưa có chuỗi nào được dịch. Hãy dịch ở tab “Bản dịch” trước.")
        os.makedirs(self.state_dir, exist_ok=True)
        man = self._manifest()
        cur = cached_sha256(target)
        if man and man.get("patched") == cur:
            log("Cập nhật lại bản dịch từ bản gốc đã sao lưu…")
            src = self._orig()
        else:
            log("Sao lưu tệp gốc…")
            shutil.copy2(target, self._orig())
            src = self._orig()
            man = {"original": cur}
        log("Ghi bản dịch vào tệp ngôn ngữ…")
        new, bom, n = render(src, fmt, translations)
        tmp_check = os.path.join(self.state_dir, "check.tmp")
        _write_text(tmp_check, new, bom)
        try:
            log("Kiểm tra an toàn: chỉ được đổi nội dung chữ…")
            guard_structure(src, tmp_check, fmt, translations)
            log("  Khóa và cấu trúc giữ nguyên — OK")
            shutil.copyfile(tmp_check, target + ".viethoa.tmp")
            os.replace(target + ".viethoa.tmp", target)
        finally:
            if os.path.exists(tmp_check):
                os.remove(tmp_check)
        man.update({"patched": hashlib.sha256(open(target, "rb").read()).hexdigest(),
                    "time": time.strftime("%Y-%m-%d %H:%M:%S"), "replaced": n})
        json.dump(man, open(os.path.join(self.state_dir, "manifest.json"), "w", encoding="utf-8"), indent=2)
        log(f"Xong! Đã thay {n} chuỗi.")

    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        man = self._manifest()
        target = self.target(game_dir)
        if not man or not os.path.isfile(self._orig()):
            raise PatchError("Không có bản sao lưu. Hãy dùng chức năng xác minh tệp của nền tảng game.")
        cur = hashlib.sha256(open(target, "rb").read()).hexdigest()
        if cur == man["original"]:
            log("Game đang ở bản gốc, không cần khôi phục.")
            return
        if cur != man["patched"]:
            raise PatchError("Tệp game đã đổi sau khi Việt hóa (có thể game vừa cập nhật), "
                             "nên không thể khôi phục an toàn.")
        shutil.copyfile(self._orig(), target + ".viethoa.tmp")
        os.replace(target + ".viethoa.tmp", target)
        log("Đã khôi phục bản gốc.")
