"""ReStory: Chill Electronics Repairs (Steam 3812600, Unity 6 / Mono): Vietnamese as a language of its own.

The game's code already knows Vietnamese (SystemLanguage 39, code "vi"); only its data has none. So no other language is
replaced: Vietnamese is added next to the ones the game ships. Four files change, all text, fonts and language list:
  - resources.assets: the interface text (a JSON with one section per language) and the list of languages in the menu
  - restory.data bundle: the same two, the dialogue lines, and which font each language uses
  - restory.fonts bundle: the pixel font gets the Vietnamese letters it lacks, and the Latin fonts may grow a second
    atlas page (Vietnamese has more letters than one page holds)
  - catalog.bin: the Addressables CRC of the two rebuilt bundles

The patched files are built from the player's own game files; the app only ships the Vietnamese text and the pixel font.
The originals are backed up first and put back on restore.
"""
import glob
import hashlib
import json
import os
import shutil
import struct

from . import PatchError, Plugin as Base, cached_sha256
from .. import paths, registry

DATA = "Restory_Data"
AA = f"{DATA}/StreamingAssets/aa"
ASSETS = f"{DATA}/resources.assets"
CATALOG = f"{AA}/catalog.bin"
BUNDLES = f"{AA}/StandaloneWindows64"
TEXT_BUNDLE, FONT_BUNDLE = "restory.data_assets_all_", "restory.fonts_assets_all_"      # + hash, changes with updates

VI = "vi.json"
PIXEL = "pixel_vi.ttf"
LANGUAGE = 39                                           # UnityEngine.SystemLanguage.Vietnamese
SECTION = b'\n  "Vietnamese": {'

TEXT_NAME = "Localization"
CONFIG_NAME = "GameConfig - Main"
DIALOGUE_NAME = "Restory Story"
PIXEL_NAME = "PressStart2P-Regular"
LATIN_FONTS = {"ShantellSans-Light SDF", "ShantellSans-SemiBold SDF", "Nunito-Regular SDF", "Nunito-Bold SDF",
               "PressStart2P-Regular SDF"}

UPDATED = "(game có thể đã cập nhật)"


def _align(n, a=4):
    return (n + a - 1) // a * a


# ------------------------------------------------------------ interface text (JSON) and language list
def add_section(raw, vi):
    """The interface JSON (bytes) with a Vietnamese section at its end; the rest stays byte for byte.

    -> (json, translated lines, lines left in English because they are new in the game)
    """
    try:
        langs = json.loads(raw.decode("utf-8"))
        english = langs["English"]
    except (ValueError, KeyError, TypeError):
        raise PatchError(f"Bảng chữ của game có cấu trúc lạ {UPDATED}.")
    if "Vietnamese" in langs:
        raise PatchError("Tệp game đã có sẵn tiếng Việt. Hãy “Xác minh tính toàn vẹn tệp” trên Steam rồi thử lại.")
    done = sum(1 for k in english if k in vi)
    if done < len(english) // 2 or not raw.endswith(b"\n}"):
        raise PatchError(f"Bảng chữ của game khác hẳn bản dịch {UPDATED}, dừng lại.")
    section = json.dumps({k: vi.get(k, v) for k, v in english.items()}, ensure_ascii=False, indent=4)
    section = section[1:-2].encode("utf-8")
    return raw[:-2] + b"," + SECTION + section + b"\n  }\n}", done, len(english) - done


def add_language(raw, supported):
    """The raw GameConfig object with Vietnamese at the end of its language list."""
    old = struct.pack(f"<i{len(supported)}i", len(supported), *supported)
    if LANGUAGE in supported or raw.count(old) != 1:
        raise PatchError(f"Không tìm thấy danh sách ngôn ngữ của game {UPDATED}.")
    return raw.replace(old, struct.pack(f"<i{len(supported) + 1}i", len(supported) + 1, *supported, LANGUAGE))


# ------------------------------------------------------------ resources.assets
def _named(raw, name):
    """Whether a raw TextAsset / MonoBehaviour object has this name -> offset just after it, else None."""
    b = struct.pack("<i", len(name)) + name.encode()
    for at in (0, 28):                                  # TextAsset; MonoBehaviour (object, enabled flag, script first)
        if raw[at:at + len(b)] == b:
            return at + _align(len(b))
    return None


def patch_assets(data, vi, supported):
    """Append the two changed objects and point their table entries at them; nothing else moves."""
    import UnityPy
    if len(data) < 48 or struct.unpack_from(">I", data, 8)[0] < 22:
        raise PatchError("Định dạng resources.assets không được hỗ trợ.")
    fsz, doff = struct.unpack_from(">qq", data, 24)
    found = {}
    for obj in UnityPy.load(data).objects:
        want = {"TextAsset": TEXT_NAME, "MonoBehaviour": CONFIG_NAME}.get(obj.type.name)
        if want:
            raw = data[obj.byte_start:obj.byte_start + obj.byte_size]
            body = _named(raw, want)
            if body is not None:
                found.setdefault(want, []).append((obj, raw, body))
    if sorted(found) != sorted((TEXT_NAME, CONFIG_NAME)) or any(len(v) != 1 for v in found.values()):
        raise PatchError(f"Không tìm thấy bảng chữ trong resources.assets {UPDATED}.")

    out = bytearray(data[:fsz])

    def replace(obj, new):
        entry = struct.pack("<qqI", obj.path_id, obj.byte_start - doff, obj.byte_size)
        if data[:doff].count(entry) != 1:
            raise PatchError(f"Không đọc được bảng đối tượng của resources.assets {UPDATED}.")
        out.extend(b"\0" * (doff + _align(len(out) - doff, 16) - len(out)))
        struct.pack_into("<qI", out, data.index(entry) + 8, len(out) - doff, len(new))
        out.extend(new)

    obj, raw, body = found[TEXT_NAME][0]
    size, = struct.unpack_from("<i", raw, body)
    if _align(body + 4 + size) != len(raw):
        raise PatchError(f"Bảng chữ của game có cấu trúc lạ {UPDATED}.")
    text, _done, _missing = add_section(raw[body + 4:body + 4 + size], vi)
    replace(obj, raw[:body] + struct.pack("<i", len(text)) + text + b"\0" * (_align(len(text)) - len(text)))
    obj, raw, _body = found[CONFIG_NAME][0]
    replace(obj, add_language(raw, supported))
    struct.pack_into(">q", out, 24, len(out))
    return bytes(out)


# ------------------------------------------------------------ fonts per language (Odin-serialised dictionary)
_ENTRY = (b"\x04\x2e\x1d\x01\x02\0\0\0\x24\0\x6b\0", b"\x0b\x01\x02\0\0\0\x24\0\x76\0", b"\x05")      # "$k", "$v"


def _font_entry(language, index):
    return _ENTRY[0] + struct.pack("<q", language) + _ENTRY[1] + struct.pack("<i", index) + _ENTRY[2]


def add_font_entry(raw):
    """A LocalisedFonts dictionary with Vietnamese using the same font as English."""
    bad = PatchError(f"Bảng phông của game có cấu trúc lạ {UPDATED}.")
    first = raw.find(_ENTRY[0])
    size = len(_font_entry(0, 0))
    if first < 9:
        raise bad
    count, = struct.unpack_from("<q", raw, first - 8)
    end = first + count * size
    fonts = {}
    if raw[first - 9:first - 8] != b"\x06" or not 0 < count < 100 or end > len(raw):
        raise bad
    for at in range(first, end, size):
        language, = struct.unpack_from("<q", raw, at + len(_ENTRY[0]))
        fonts[language], = struct.unpack_from("<i", raw, at + size - 5)
        if raw[at:at + size] != _font_entry(language, fonts[language]):
            raise bad
    if 10 not in fonts or LANGUAGE in fonts or raw.find(_ENTRY[0], end) != -1:
        raise bad
    return (raw[:first - 8] + struct.pack("<q", count + 1) + raw[first:end]
            + _font_entry(LANGUAGE, fonts[10]) + raw[end:])


# ------------------------------------------------------------ bundles
def add_dialogue(tree, vi):
    """Add a "vi" line to every dialogue entry that has an English one -> (translated, left in English)."""
    done = missing = 0
    for conv in tree["conversations"]:
        for entry in conv["dialogueEntries"]:
            fields = {f["title"]: f for f in entry["fields"]}
            en = fields.get("en")
            if not en or not en["value"]:
                continue
            if "vi" in fields:
                raise PatchError("Tệp game đã có sẵn tiếng Việt. Hãy “Xác minh tính toàn vẹn tệp” trên Steam.")
            text = vi.get(en["value"])
            done += text is not None
            missing += text is None
            entry["fields"].append(dict(en, title="vi", value=en["value"] if text is None else text))
    return done, missing


def patch_text_bundle(data, vi):
    """-> (bundle, languages the game supports, (interface, dialogue) counts of (translated, left in English))"""
    import UnityPy
    env = UnityPy.load(data)
    seen, supported, ui, talk = [], None, None, None
    for obj in env.objects:
        kind = obj.type.name
        name = obj.peek_name() if kind in ("TextAsset", "MonoBehaviour") else None
        if kind == "TextAsset" and name == TEXT_NAME:
            tree = obj.read_typetree()
            raw = tree["m_Script"].encode("utf-8", "surrogateescape")
            text, *ui = add_section(raw, vi["ui"])
            tree["m_Script"] = text.decode("utf-8", "surrogateescape")
        elif kind == "MonoBehaviour" and name == CONFIG_NAME:
            tree = obj.read_typetree()
            supported = list(tree["supportedLocalizations"])
            if LANGUAGE in supported:
                raise PatchError(f"Danh sách ngôn ngữ của game đã khác {UPDATED}.")
            tree["supportedLocalizations"] = supported + [LANGUAGE]
        elif kind == "MonoBehaviour" and name == DIALOGUE_NAME:
            tree = obj.read_typetree()
            talk = add_dialogue(tree, vi["dialogue"])
            if talk[0] < talk[1]:
                raise PatchError(f"Lời thoại của game khác hẳn bản dịch {UPDATED}, dừng lại.")
        elif kind == "MonoBehaviour" and name and name.startswith("LocalisedFonts - "):
            tree = obj.read_typetree()
            store = tree["serializationData"]
            new = add_font_entry(bytes(store["SerializedBytes"]))
            store["SerializedBytes"] = type(store["SerializedBytes"])(new)
            name = "fonts"
        else:
            continue
        seen.append(name)
        obj.save_typetree(tree)
    if sorted(set(seen)) != sorted({TEXT_NAME, CONFIG_NAME, DIALOGUE_NAME, "fonts"}) or \
            len(seen) - seen.count("fonts") != 3:
        raise PatchError(f"Không tìm thấy đủ dữ liệu chữ trong game {UPDATED}.")
    return env.file.save(packer="lz4"), supported, (tuple(ui), talk)


def patch_font_bundle(data, pixel_font):
    import UnityPy
    env = UnityPy.load(data)
    seen = set()
    for obj in env.objects:
        if obj.type.name not in ("Font", "MonoBehaviour"):
            continue
        name = obj.peek_name()
        if obj.type.name == "Font" and name == PIXEL_NAME:
            tree = obj.read_typetree()
            tree["m_FontData"] = type(tree["m_FontData"])(pixel_font)
        elif obj.type.name == "MonoBehaviour" and name in LATIN_FONTS:
            tree = obj.read_typetree()
            tree["m_IsMultiAtlasTexturesEnabled"] = 1
        else:
            continue
        seen.add(name)
        obj.save_typetree(tree)
    if seen != LATIN_FONTS | {PIXEL_NAME}:
        raise PatchError(f"Không tìm thấy đủ phông của game {UPDATED}.")
    return env.file.save(packer="lz4")


def patch_catalog(data, changes):
    for old_crc, new_crc in changes:
        needle = struct.pack("<I", old_crc)
        if data.count(needle) != 1:
            raise PatchError(f"Không xác định được mã kiểm tra bundle trong catalog.bin {UPDATED}.")
        data = data.replace(needle, struct.pack("<I", new_crc))
    return data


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
    id = "restory"
    label = "ReStory (Unity)"
    safety = "Sao lưu gốc tự động"

    def __init__(self, profile):
        super().__init__(profile)
        self.state_dir = os.path.join(paths.STATE_ROOT, "state", profile["id"])

    def path(self, game_dir, rel):
        return os.path.join(game_dir, *rel.split("/"))

    def files(self, game_dir):
        """The four files that change, as {role: path in the game folder}, or None if one is missing."""
        out = {"assets": ASSETS, "catalog": CATALOG}
        for role, prefix in (("text", TEXT_BUNDLE), ("fonts", FONT_BUNDLE)):
            hits = glob.glob(os.path.join(glob.escape(self.path(game_dir, BUNDLES)), prefix + "*.bundle"))
            if len(hits) != 1:
                return None
            out[role] = f"{BUNDLES}/{os.path.basename(hits[0])}"
        return out if all(os.path.isfile(self.path(game_dir, r)) for r in out.values()) else None

    def valid_dir(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, self.exe_name())) and self.files(d) is not None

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

    def _ours(self, game_dir, man):
        """The files that still hold our patch."""
        return [r for r, h in man["files"].items()
                if os.path.isfile(self.path(game_dir, r)) and cached_sha256(self.path(game_dir, r)) == h["new"]]

    # --------------------------------------------------------------- status
    def status(self, game_dir):
        build = registry.steam_build_id(game_dir, self.profile.get("steam_appid"))

        def result(state, note=""):
            text = {"patched": "Đã Việt hóa", "clean": "Chưa Việt hóa", "foreign": "Cần xác minh tệp"}[state]
            return {"state": state, "detail": text, "note": note, "build": build}

        man = self._manifest()
        if not man:
            if SECTION in _read(self.path(game_dir, ASSETS)):
                return result("foreign")                # patched, but the originals were never saved here
            return result("clean")
        ours = self._ours(game_dir, man)
        if len(ours) == len(man["files"]):
            latest = [self.data.info("data/" + n) for n in (VI, PIXEL)]
            if all(latest) and [x[1] for x in latest] != man.get("data"):
                return result("clean", "Có bản dịch mới, hãy bấm cài lại.")
            return result("patched")
        if ours:
            return result("clean", "Bản Việt hóa chỉ còn một phần (game vừa cập nhật hoặc xác minh tệp). Hãy cài lại.")
        if all(os.path.isfile(self.path(game_dir, r)) and cached_sha256(self.path(game_dir, r)) == h["orig"]
               for r, h in man["files"].items()):
            return result("clean")
        return result("clean", "Game đã thay đổi sau lần cài Việt hóa trước (có thể vừa cập nhật).")

    # -------------------------------------------------------------- install
    def _translation(self, log):
        with self.data.folder(log) as folder:
            blobs = []
            for name in (VI, PIXEL):
                p = os.path.join(folder, "data", name)
                if not os.path.isfile(p):
                    raise PatchError(f"Thiếu dữ liệu Việt hóa: {name}")
                blobs.append(_read(p))
        return json.loads(blobs[0].decode("utf-8")), blobs[1], [hashlib.sha256(b).hexdigest() for b in blobs]

    def _revert(self, game_dir, log):
        """Put the saved original back on every file that still holds our patch. Others are left as they are."""
        man = self._manifest()
        if not man:
            return
        todo = self._ours(game_dir, man)
        for rel in todo:                                # check every backup before touching anything
            b = self._backup(rel)
            if not os.path.isfile(b) or cached_sha256(b) != man["files"][rel]["orig"]:
                raise PatchError("Bản sao lưu bị thiếu hoặc hỏng. Hãy dùng “Xác minh tính toàn vẹn tệp” trên Steam.")
        for rel in todo:
            name = rel.rsplit("/", 1)[1]
            log(f"  Trả lại {name}")
            try:
                _write(self.path(game_dir, rel), _read(self._backup(rel)))
            except OSError as ex:                       # the backups stay, so running this again finishes the job
                raise PatchError(f"Không ghi được {name} (tệp đang bị chương trình khác giữ?). "
                                 f"Hãy đóng game rồi bấm lại. Chi tiết: {ex}")

    def install(self, game_dir, log):
        if self.running():
            raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
        if self.status(game_dir)["state"] == "patched":
            log("Đã Việt hóa rồi, không cần cài lại.")
            return
        vi, pixel, data_sha = self._translation(log)    # get the translation before touching the game
        self._revert(game_dir, log)                     # an older patch of ours: start again from the originals
        files = self.files(game_dir)
        if files is None:
            raise PatchError(f"Không tìm thấy đủ tệp của game {UPDATED}.")
        old = {role: _read(self.path(game_dir, rel)) for role, rel in files.items()}

        log("Thêm chữ và lời thoại tiếng Việt…")         # everything is built in memory before anything is written
        new = {}
        new["text"], supported, counts = patch_text_bundle(old["text"], vi)
        new["assets"] = patch_assets(old["assets"], vi["ui"], supported)
        missing = sum(c[1] for c in counts)
        log(f"  {counts[0][0]} dòng giao diện, {counts[1][0]} câu thoại"
            + (f", {missing} dòng mới của game giữ tiếng Anh" if missing else ""))
        log("Thêm chữ có dấu vào phông của game…")
        new["fonts"] = patch_font_bundle(old["fonts"], pixel)
        new["catalog"] = patch_catalog(old["catalog"], [(_bundle_crc(old[r]), _bundle_crc(new[r]))
                                                        for r in ("text", "fonts")])

        log("Sao lưu tệp gốc…")
        shutil.rmtree(os.path.join(self.state_dir, "backup"), ignore_errors=True)
        os.makedirs(os.path.join(self.state_dir, "backup"))
        hashes = {}
        for role, rel in files.items():
            _write(self._backup(rel), old[role])
            hashes[rel] = {"orig": hashlib.sha256(old[role]).hexdigest(),
                           "new": hashlib.sha256(new[role]).hexdigest()}
        _write(self._manifest_path(), json.dumps({"files": hashes, "data": data_sha}, indent=1).encode("utf-8"))

        log("Ghi vào game…")
        try:
            for role, rel in files.items():
                _write(self.path(game_dir, rel), new[role])
        except OSError as ex:
            log("Có lỗi, đang hoàn tác…")
            self._revert(game_dir, log)
            raise PatchError(f"Không ghi được tệp game: {ex}")
        log("Xong! Mở game, vào Settings → Language và chọn “Tiếng Việt”.")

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
