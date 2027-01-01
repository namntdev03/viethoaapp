"""Ant Mill Inc (Steam 3399660, Unity 6 / IL2CPP): Vietnamese text.

The game has no Vietnamese slot, so the translation takes the place of Portuguese (Brazil), whose number format is the
Vietnamese one. Four files change, all text only:
  - the pt-BR string table (Unity Localization bundle): menus, HUD, upgrades, sandbox...
  - the pt-BR dialogue lines (Yarn Spinner asset in sharedassets1.assets)
  - catalog.bin: the Addressables CRC of the rebuilt table bundle
  - global-metadata.dat: the language's label in the menu, "Português (Brasil)" -> "Tiếng Việt" (same byte length)

The patched files are built from the player's own game files; the app only ships the Vietnamese text (data/vi.json).
The originals are backed up first and put back on restore.
"""
import hashlib
import json
import os
import shutil
import struct

from . import PatchError, Plugin as Base, cached_sha256
from .. import paths, registry

DATA = "Ant Mill Inc_Data"
AA = f"{DATA}/StreamingAssets/aa"
_TABLE = AA + "/StandaloneWindows64/localization-string-tables-%s_assets_all.bundle"
BUNDLE = _TABLE % "portuguese(brazil)(pt-br)"
BUNDLE_EN = _TABLE % "english(en)"
SHARED = AA + "/StandaloneWindows64/localization-assets-shared_assets_all.bundle"
CATALOG = AA + "/catalog.bin"
ASSETS = f"{DATA}/sharedassets1.assets"
METADATA = f"{DATA}/il2cpp_data/Metadata/global-metadata.dat"
PATCHED = (BUNDLE, ASSETS, CATALOG, METADATA)           # the files that change

VI = "vi.json"
SLOT = "pt-BR"
OLD_LABEL = "Português (Brasil)".encode("utf-8")
NEW_LABEL = "Tiếng Việt".encode("utf-8").ljust(len(OLD_LABEL))
LINE_EXTRA = b"\0" * 24


# ------------------------------------------------------------ serialized file (the Yarn dialogue asset)
def _align(n, a=4):
    return (n + a - 1) // a * a


def _string(raw, p):
    """A length-prefixed UTF-8 string at p -> (text, position after it)."""
    n, = struct.unpack_from("<i", raw, p)
    if n < 0 or p + 4 + n > len(raw):
        raise PatchError("Dữ liệu lời thoại có cấu trúc lạ (game có thể đã cập nhật).")
    return raw[p + 4:p + 4 + n].decode("utf-8"), _align(p + 4 + n)


def _pack_string(s):
    b = s.encode("utf-8")
    return struct.pack("<i", len(b)) + b + b"\0" * (_align(len(b)) - len(b))


def parse_lines(raw):
    """A Yarn `Localization` object -> (head, locale, {line id: text}, tail).

    Layout after the name: the line ids (count + strings), then one entry per line (count + [text, 24 more bytes: the
    line's empty asset reference and metadata]), then a few closing zero bytes. Anything else stops here: writing back a
    misread object makes the game refuse the whole file.
    """
    bad = PatchError("Dữ liệu lời thoại có cấu trúc lạ (game có thể đã cập nhật).")
    head = raw[:28]                                     # game object, enabled flag, script reference
    name, p = _string(raw, 28)

    def count(p):
        n, = struct.unpack_from("<i", raw, p)
        if not 0 <= n <= 100000:
            raise bad
        return n, p + 4

    n, p = count(p)
    keys = []
    for _ in range(n):
        s, p = _string(raw, p)
        keys.append(s)
    m, p = count(p)
    if m != n:
        raise bad
    values = []
    for _ in range(m):
        s, p = _string(raw, p)
        if raw[p:p + len(LINE_EXTRA)] != LINE_EXTRA:
            raise bad
        values.append(s)
        p += len(LINE_EXTRA)
    tail = raw[p:]
    if len(tail) > 16 or tail.strip(b"\0"):
        raise bad
    return head, name, dict(zip(keys, values)), tail


def build_lines(head, name, lines, tail):
    out = head + _pack_string(name)
    out += struct.pack("<i", len(lines)) + b"".join(_pack_string(k) for k in lines)
    out += struct.pack("<i", len(lines)) + b"".join(_pack_string(v) + LINE_EXTRA for v in lines.values())
    return out + tail


def find_lines(data, locale):
    """Object-table entry of the dialogue of one locale -> (entry position, data start, size)."""
    if len(data) < 48 or struct.unpack_from(">I", data, 8)[0] < 22:
        raise PatchError("Định dạng sharedassets1.assets không được hỗ trợ.")
    fsz, doff = struct.unpack_from(">qq", data, 24)
    want = _pack_string(locale)
    hits = []
    for pos in range(48, doff - 23, 4):
        pid, start, size, tid = struct.unpack_from("<qqIi", data, pos)
        if size < 64 or start < 0 or start + size > fsz - doff or not 0 < pid < 1 << 40 or tid < 0:
            continue
        a = doff + start
        if data[a + 28:a + 28 + len(want)] != want:
            continue
        p = a + 28 + len(want)                          # then: number of lines, first line id
        if data[p + 8:p + 13] == b"line:":
            hits.append((pos, start, size))
    if len(hits) != 1:
        raise PatchError(f"Không tìm thấy lời thoại '{locale}' trong sharedassets1.assets (game có thể đã cập nhật).")
    return hits[0]


def read_lines(data, locale):
    _pos, start, size = find_lines(data, locale)
    doff, = struct.unpack_from(">q", data, 32)
    return parse_lines(data[doff + start:doff + start + size])


def patch_assets(data, vi_lines):
    """Append the new dialogue object and point its table entry at it."""
    pos, start, size = find_lines(data, SLOT)
    fsz, doff = struct.unpack_from(">qq", data, 24)
    head, name, old, tail = parse_lines(data[doff + start:doff + start + size])
    english = read_lines(data, "en")[2]
    lines = {k: vi_lines.get(k) or english.get(k, v) for k, v in old.items()}
    obj = build_lines(head, name, lines, tail)
    rel = _align(fsz - doff, 16)
    out = bytearray(data[:fsz]) + b"\0" * (doff + rel - fsz) + obj
    struct.pack_into("<qI", out, pos + 8, rel, len(obj))
    struct.pack_into(">q", out, 24, len(out))
    return bytes(out)


# ------------------------------------------------------------ string table bundle
def _objects(data):
    import UnityPy
    env = UnityPy.load(data)
    return env, [(o, o.read_typetree()) for o in env.objects if o.type.name == "MonoBehaviour"]


def _table(data):
    env, objs = _objects(data)
    for o, tree in objs:
        if "m_TableData" in tree:
            return env, o, tree
    raise PatchError("Không tìm thấy bảng chữ trong bundle ngôn ngữ (game có thể đã cập nhật).")


def patch_bundle(data, english, shared, vi_table):
    """Put the Vietnamese text in the pt-BR table. Entries we have no translation for fall back to English."""
    _, objs = _objects(shared)
    keys = {e["m_Id"]: e["m_Key"] for _, tree in objs for e in tree.get("m_Entries", [])}
    en = {e["m_Id"]: e["m_Localized"] for e in _table(english)[2]["m_TableData"]}
    env, obj, tree = _table(data)
    rows = {e["m_Id"]: e for e in tree["m_TableData"]}
    done = 0
    for ident, text in en.items():
        row = rows.get(ident)
        if row is None:
            row = {"m_Id": ident, "m_Localized": "", "m_Metadata": {"m_Items": []}}
            tree["m_TableData"].append(row)
        vi = vi_table.get(keys.get(ident))
        row["m_Localized"] = text if vi is None else vi
        done += vi is not None
    if done < len(en) // 2:
        raise PatchError("Bảng chữ của game khác hẳn bản dịch (game có thể đã cập nhật), dừng lại.")
    obj.save_typetree(tree)
    return env.file.save(packer="lz4"), done, len(en) - done


def patch_catalog(data, old_crc, new_crc):
    needle = struct.pack("<I", old_crc)
    if data.count(needle) != 1:
        raise PatchError("Không xác định được mã kiểm tra bundle trong catalog.bin (game có thể đã cập nhật).")
    return data.replace(needle, struct.pack("<I", new_crc))


def patch_metadata(data):
    if data.count(OLD_LABEL) != 1:
        raise PatchError("Không tìm thấy tên ngôn ngữ cần đổi trong global-metadata.dat (game có thể đã cập nhật).")
    return data.replace(OLD_LABEL, NEW_LABEL)


def _bundle_crc(data):
    from engine import bundle_crc                       # same Addressables CRC as Leaf it Alone
    return bundle_crc(data)


# ------------------------------------------------------------ plugin
def _read(path):
    with open(path, "rb") as f:
        return f.read()


def _write(path, data):
    tmp = path + ".viethoa.tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class Plugin(Base):
    id = "ant_mill"
    label = "Ant Mill Inc (Unity)"
    safety = "Sao lưu gốc tự động"

    def __init__(self, profile):
        super().__init__(profile)
        self.state_dir = os.path.join(paths.STATE_ROOT, "state", profile["id"])

    def path(self, game_dir, rel):
        return os.path.join(game_dir, *rel.split("/"))

    def valid_dir(self, d):
        return bool(d) and all(os.path.isfile(self.path(d, r)) for r in PATCHED + (BUNDLE_EN, SHARED)) \
            and os.path.isfile(os.path.join(d, self.exe_name()))

    def _manifest_path(self):
        return os.path.join(self.state_dir, "manifest.json")

    def _manifest(self):
        try:
            with open(self._manifest_path(), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _backup(self, rel):
        return os.path.join(self.state_dir, "backup", rel.rsplit("/", 1)[1])

    # --------------------------------------------------------------- status
    def status(self, game_dir):
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))

        def result(state, note=""):
            text = {"patched": "Đã Việt hóa", "clean": "Chưa Việt hóa", "foreign": "Cần xác minh tệp"}[state]
            return {"state": state, "detail": text, "note": note, "build": build}

        man = self._manifest()
        if not man:
            if NEW_LABEL in _read(self.path(game_dir, METADATA)):
                return result("foreign")                # patched, but the originals were never saved here
            return result("clean")
        cur = {r: cached_sha256(self.path(game_dir, r)) for r in PATCHED}
        ours = [r for r in PATCHED if cur[r] == man["files"][r]["new"]]
        if len(ours) == len(PATCHED):
            latest = self.data.info("data/" + VI)
            if latest and latest[1] != man.get("data"):
                return result("clean", "Có bản dịch mới, hãy bấm cài lại.")
            return result("patched")
        if all(cur[r] == man["files"][r]["orig"] for r in PATCHED):
            return result("clean")
        if ours:
            return result("clean", "Bản Việt hóa chỉ còn một phần (game vừa cập nhật hoặc xác minh tệp). Hãy cài lại.")
        return result("clean", "Game đã thay đổi sau lần cài Việt hóa trước (có thể vừa cập nhật).")

    # -------------------------------------------------------------- install
    def _translation(self, log):
        with self.data.folder(log) as folder:
            p = os.path.join(folder, "data", VI)
            if not os.path.isfile(p):
                raise PatchError(f"Thiếu dữ liệu Việt hóa: {VI}")
            raw = _read(p)
        return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()

    def _revert(self, game_dir, log):
        """Put the saved original back on every file that still holds our patch. Others are left as they are."""
        man = self._manifest()
        if not man:
            return
        todo = [r for r in PATCHED if cached_sha256(self.path(game_dir, r)) == man["files"][r]["new"]]
        for rel in todo:                                # check every backup before touching anything
            b = self._backup(rel)
            if not os.path.isfile(b) or cached_sha256(b) != man["files"][rel]["orig"]:
                raise PatchError("Bản sao lưu bị thiếu hoặc hỏng. Hãy dùng “Xác minh tính toàn vẹn tệp” trên Steam.")
        for rel in todo:
            log(f"  Trả lại {rel.rsplit('/', 1)[1]}")
            try:
                _write(self.path(game_dir, rel), _read(self._backup(rel)))
            except OSError as ex:                       # the backups stay, so running this again finishes the job
                raise PatchError(f"Không ghi được {rel.rsplit('/', 1)[1]} (tệp đang bị chương trình khác giữ?). "
                                 f"Hãy đóng game rồi bấm lại. Chi tiết: {ex}")

    def install(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        if self.status(game_dir)["state"] == "patched":
            log("Đã Việt hóa rồi, không cần cài lại.")
            return
        vi, data_sha = self._translation(log)           # get the translation before touching the game
        self._revert(game_dir, log)                     # an older patch of ours: start again from the originals
        old = {r: _read(self.path(game_dir, r)) for r in PATCHED}
        if OLD_LABEL not in old[METADATA]:
            raise PatchError("Tệp game đang chứa chỉnh sửa lạ. Hãy “Xác minh tính toàn vẹn tệp” trên Steam rồi thử lại.")

        log("Dựng bảng chữ tiếng Việt…")                 # everything is built in memory before anything is written
        bundle, done, missing = patch_bundle(old[BUNDLE], _read(self.path(game_dir, BUNDLE_EN)),
                                             _read(self.path(game_dir, SHARED)), vi["table"])
        log(f"  {done} dòng chữ" + (f", {missing} dòng mới của game giữ tiếng Anh" if missing else ""))
        log("Dựng lời thoại tiếng Việt…")
        new = {BUNDLE: bundle,
               ASSETS: patch_assets(old[ASSETS], vi["yarn"]),
               CATALOG: patch_catalog(old[CATALOG], _bundle_crc(old[BUNDLE]), _bundle_crc(bundle)),
               METADATA: patch_metadata(old[METADATA])}

        log("Sao lưu tệp gốc…")
        os.makedirs(os.path.join(self.state_dir, "backup"), exist_ok=True)
        files = {}
        for rel in PATCHED:
            _write(self._backup(rel), old[rel])
            files[rel] = {"orig": hashlib.sha256(old[rel]).hexdigest(), "new": hashlib.sha256(new[rel]).hexdigest()}
        _write(self._manifest_path(), json.dumps({"files": files, "data": data_sha}, indent=1).encode("utf-8"))

        log("Ghi vào game…")
        try:
            for rel in PATCHED:
                _write(self.path(game_dir, rel), new[rel])
        except OSError as ex:
            log("Có lỗi, đang hoàn tác…")
            self._revert(game_dir, log)
            raise PatchError(f"Không ghi được tệp game: {ex}")
        log("Xong! Mở game, vào Settings → Game → Language và chọn “Tiếng Việt”.")

    # -------------------------------------------------------------- restore
    def restore(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        if not self._manifest():
            if self.status(game_dir)["state"] == "foreign":
                raise PatchError("Không có bản sao lưu nên không thể khôi phục. Hãy xác minh tệp game trên Steam.")
            log("Game đang ở bản gốc, không cần khôi phục.")
            return
        self._revert(game_dir, log)
        shutil.rmtree(os.path.join(self.state_dir, "backup"), ignore_errors=True)
        os.remove(self._manifest_path())
        log("Đã khôi phục đúng bản gốc.")
