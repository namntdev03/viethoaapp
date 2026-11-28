"""Patch engine for the Leaf it Alone Vietnamese localisation.

How it works
------------
The game lists its languages from 13 ScriptableObjects in an Addressables
bundle (name, native name, flag sprite) and takes the actual text from an I2
Localization asset inside resources.assets.  Adding a 14th language would need
catalog edits, so we *re-use one slot* (default: Czech):

  1. resources.assets  - the slot's column of every I2 term becomes Vietnamese
  2. localization bundle - the slot's native name becomes "Tiếng Việt"
  3. localization atlas  - the slot's flag sprite becomes the Vietnamese flag

Originals are backed up first and can be restored at any time.
"""
import csv
import glob
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)
import i2parse  # noqa: E402

GAME_DIR_NAME = "Leaf it Alone"
GAME_EXE = "Leaf it Alone.exe"
STEAM_APPID = "3981100"
I2_PATH_ID = 482                      # I2Languages MonoBehaviour in resources.assets
DEFAULT_SLOT = "Czech"
NATIVE_NAME = "Tiếng Việt"
STATE_DIR = os.path.join(os.environ.get("LOCALAPPDATA", APP_DIR), "VietHoaLeafItAlone")
BACKUP_DIR = os.path.join(STATE_DIR, "backup")
CONFIG_PATH = os.path.join(STATE_DIR, "config.json")
TRANSLATION_CSV = os.path.join(APP_DIR, "games", "leaf-it-alone", "strings_vi.csv")


class PatchError(Exception):
    pass


# ----------------------------------------------------------------- locating
def _steam_libraries():
    libs = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            libs.append(os.path.normpath(winreg.QueryValueEx(k, "SteamPath")[0]))
    except Exception:
        pass
    for p in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"):
        libs.append(p)
    extra = []
    for root in list(libs):
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            try:
                txt = open(vdf, encoding="utf-8", errors="replace").read()
                extra += [os.path.normpath(m.replace("\\\\", "\\"))
                          for m in re.findall(r'"path"\s+"([^"]+)"', txt)]
            except OSError:
                pass
    out, seen = [], set()
    for p in libs + extra:
        if p.lower() not in seen and os.path.isdir(p):
            seen.add(p.lower())
            out.append(p)
    return out


def find_game():
    """Return the game install folder or None."""
    cfg = load_config()
    cands = [cfg.get("game_dir")] if cfg.get("game_dir") else []
    for lib in _steam_libraries():
        cands.append(os.path.join(lib, "steamapps", "common", GAME_DIR_NAME))
    for c in cands:
        if c and is_game_dir(c):
            return os.path.normpath(c)
    return None


def is_game_dir(path):
    return bool(path) and os.path.isfile(os.path.join(path, GAME_EXE)) and \
        os.path.isdir(os.path.join(path, GAME_DIR_NAME + "_Data"))


def load_config():
    try:
        return json.load(open(CONFIG_PATH, encoding="utf-8-sig"))
    except Exception:
        return {}


def save_config(cfg):
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(cfg, open(CONFIG_PATH, "w", encoding="utf-8"), indent=2)


def steam_build_id(game_dir):
    """Steam build id from the appmanifest, or '' if unavailable."""
    steamapps = os.path.dirname(os.path.dirname(game_dir))
    acf = os.path.join(steamapps, f"appmanifest_{STEAM_APPID}.acf")
    try:
        m = re.search(r'"buildid"\s+"(\d+)"', open(acf, encoding="utf-8", errors="replace").read())
        return m.group(1) if m else ""
    except OSError:
        return ""


def game_files(game_dir):
    data = os.path.join(game_dir, GAME_DIR_NAME + "_Data")
    aa = os.path.join(data, "StreamingAssets", "aa", "StandaloneWindows64")

    def one(pattern):
        hits = glob.glob(os.path.join(aa, pattern))
        if len(hits) != 1:
            raise PatchError(f"Không tìm thấy tệp {pattern} (game có thể đã đổi cấu trúc).")
        return hits[0]

    return {
        "res": os.path.join(data, "resources.assets"),
        "loc": one("coreassets_assets_localization_*.bundle"),
        "atlas": one("coreassets_assets_localizationatlas_*.bundle"),
        "catalog": os.path.join(os.path.dirname(aa), "catalog.bin"),
    }


def is_game_running():
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {GAME_EXE}", "/NH"],
                             capture_output=True, text=True, creationflags=0x08000000).stdout
        return GAME_EXE.lower() in out.lower()
    except Exception:
        return False


# ----------------------------------------------------------------- helpers
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_translations(path=None):
    path = path or TRANSLATION_CSV          # read at call time so callers can repoint it
    tr = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("vietnamese", "").strip():
                tr[r["term"]] = r["vietnamese"]
    return tr


def _manifest_path():
    return os.path.join(BACKUP_DIR, "manifest.json")


def load_manifest():
    try:
        return json.load(open(_manifest_path(), encoding="utf-8-sig"))
    except Exception:
        return None


def _atomic_write(path, data):
    tmp = path + ".viethoa.tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _load(path):
    """Load a Unity file from memory so no file handle stays open on the game files."""
    import UnityPy
    with open(path, "rb") as f:
        return UnityPy.load(f.read())


def _digests(path):
    env = _load(path)
    return {o.path_id: hashlib.md5(bytes(o.get_raw_data())).hexdigest() for o in env.objects}


def guard_only_changed(src, dst, expected_count, what, log):
    """Safety net: the patched file may differ from the original in exactly
    `expected_count` objects (text / flag), never in anything else."""
    a, b = _digests(src), _digests(dst)
    if set(a) != set(b):
        raise PatchError(f"{what}: số lượng đối tượng thay đổi, dừng để không ảnh hưởng game.")
    changed = [k for k in a if a[k] != b[k]]
    if len(changed) != expected_count:
        raise PatchError(f"{what}: có {len(changed)} đối tượng bị đổi (dự kiến {expected_count}), "
                         "dừng để không ảnh hưởng game.")
    log(f"  {what}: chỉ đổi {len(changed)}/{len(a)} đối tượng — OK")


def guard_catalog(src, dst, log):
    a, b = open(src, "rb").read(), open(dst, "rb").read()
    if len(a) != len(b):
        raise PatchError("catalog.bin đổi kích thước, dừng để không ảnh hưởng game.")
    diff = sum(1 for x, y in zip(a, b) if x != y)
    if diff > 8:
        raise PatchError(f"catalog.bin bị đổi {diff} byte (tối đa 8), dừng để không ảnh hưởng game.")
    log(f"  catalog.bin: chỉ đổi {diff} byte (2 mã CRC) — OK")


def _game_settings_path():
    return os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")),
                        "AppData", "LocalLow", "Eternity", GAME_DIR_NAME, "settings.json")


def reset_game_language(slot_code, log):
    """Game stores the picked language as an I2 code. After removing the patch the
    slot is Czech again, so a saved 'cs' would flip the game to real Czech: put it
    back to English (backing the file up first)."""
    p = _game_settings_path()
    try:
        txt = open(p, encoding="utf-8-sig").read()
    except OSError:
        return
    pat = re.compile(r'("language"\s*:\s*")%s(")' % re.escape(slot_code))
    if not pat.search(txt):
        return
    os.makedirs(STATE_DIR, exist_ok=True)
    shutil.copyfile(p, os.path.join(STATE_DIR, "settings.json.bak"))
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(pat.sub(r"\1en\2", txt))
    log("  Đã đặt lại ngôn ngữ game về English (tránh bị hiện tiếng Séc thật).")


def _install(src, dst):
    """Copy src over dst via a temp file next to dst (works across drives)."""
    tmp = dst + ".viethoa.tmp"
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


# ----------------------------------------------------------------- I2 text
def _language_index(doc, slot):
    """Index of `slot` in the I2 language list stored in the tail."""
    tail = doc["tail"]
    r = i2parse.Reader(tail, 12)
    n = r.i32()
    names = []
    for _ in range(n):
        name = r.string()
        r.string()          # code
        r.o += 4            # flags
        names.append(name)
    if slot not in names:
        raise PatchError(f"Ngôn ngữ '{slot}' không có trong dữ liệu game: {names}")
    return names.index(slot), names


def _load_i2(env):
    obj = next((o for o in env.objects if o.path_id == I2_PATH_ID), None)
    if obj is None:
        raise PatchError("Không tìm thấy dữ liệu I2Languages (game đã cập nhật lớn?).")
    raw = bytes(obj.get_raw_data())
    doc = i2parse.parse(raw)
    if i2parse.serialize(doc) != raw:
        raise PatchError("Cấu trúc dữ liệu ngôn ngữ khác dự kiến, dừng để tránh hỏng game.")
    return obj, doc


def is_i2_patched(res_path, slot=DEFAULT_SLOT, translations=None):
    translations = translations or load_translations()
    env = _load(res_path)
    _, doc = _load_i2(env)
    idx, _ = _language_index(doc, slot)
    probe = [t for t in doc["terms"] if t["term"] in translations][:25]
    return bool(probe) and all(t["langs"][idx] == translations[t["term"]] for t in probe)


def patch_i2(res_path, out_path, slot, translations, log):
    env = _load(res_path)
    obj, doc = _load_i2(env)
    idx, names = _language_index(doc, slot)
    snapshot = [(t["term"], t["type"], list(t["langs"]), t["flags"], list(t["touch"]))
                for t in doc["terms"]]
    head, tail = doc["head"], doc["tail"]
    done = missing = 0
    for t in doc["terms"]:
        vi = translations.get(t["term"])
        if vi is None:
            t["langs"][idx] = t["langs"][0]          # fall back to English
            missing += 1
        else:
            t["langs"][idx] = vi
            done += 1
    # Guard: only the chosen language column may differ; term names, order,
    # types, flags and every other language stay byte-identical.
    for (term, ttype, langs, flags, touch), t in zip(snapshot, doc["terms"]):
        same_cols = all(a == b for i, (a, b) in enumerate(zip(langs, t["langs"])) if i != idx)
        if not (term == t["term"] and ttype == t["type"] and flags == t["flags"]
                and touch == t["touch"] and len(langs) == len(t["langs"]) and same_cols):
            raise PatchError(f"Dữ liệu ngôn ngữ bị đổi ngoài ý muốn ở '{term}', dừng lại.")
    if len(snapshot) != len(doc["terms"]) or head != doc["head"] or tail != doc["tail"]:
        raise PatchError("Cấu trúc dữ liệu ngôn ngữ bị đổi ngoài ý muốn, dừng lại.")
    obj.set_raw_data(i2parse.serialize(doc))
    log(f"  Ghi {done} chuỗi tiếng Việt vào ô '{slot}'" +
        (f" ({missing} chuỗi chưa dịch dùng tạm tiếng Anh)" if missing else ""))
    data = env.file.save()
    # sanity: reload and re-read
    _atomic_write(out_path, data)
    env2 = _load(out_path)
    _, doc2 = _load_i2(env2)
    if doc2["terms"][0]["langs"][idx] != doc["terms"][0]["langs"][idx]:
        raise PatchError("Kiểm tra lại sau khi ghi thất bại (resources.assets).")
    return len(data)


# ------------------------------------------------------ language slot asset
def _patch_language_asset(raw, slot, native):
    r = i2parse.Reader(raw, 0x1c)
    name = r.string()
    if name != slot:
        return None
    r.i32()                              # unknown int (0)
    n = r.i32()
    r.o += 8 * n                         # managed reference ids
    key_start = r.o
    key = r.string()
    if key != slot:
        raise PatchError("Cấu trúc asset ngôn ngữ khác dự kiến.")
    old_native_start = r.o
    r.string()
    old_native_end = r.o
    return raw[:old_native_start] + i2parse.w_string(native) + raw[old_native_end:]


def patch_loc_bundle(path, out_path, slot, native, log):
    env = _load(path)
    hit = False
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        new = _patch_language_asset(bytes(o.get_raw_data()), slot, native)
        if new is not None:
            o.set_raw_data(new)
            hit = True
            break
    if not hit:
        raise PatchError(f"Không tìm thấy asset ngôn ngữ '{slot}' trong bundle.")
    data = env.file.save(packer="lz4")
    _atomic_write(out_path, data)
    log(f"  Tên hiển thị của '{slot}' -> '{native}'")


# --------------------------------------------------------------- flag image
def _sample_palette(img, rects):
    """Pull the game's own red / gold / outline colours from the atlas."""
    def px(x, y):
        return img.getpixel((x, y))[:3]
    cn = rects["chinese_simplified"]       # red flag with gold stars
    red = px(cn[0] + 170, cn[1] + 110)
    # brightest yellowish pixel inside the big star area
    gold = (240, 190, 100)
    best = -1
    for y in range(cn[1] + 20, cn[1] + 70):
        for x in range(cn[0] + 20, cn[0] + 70):
            r, g, b = px(x, y)
            score = r + g - 2 * b
            if r > 200 and g > 150 and score > best:
                best, gold = score, (r, g, b)
    edge = px(cn[0] + 1, cn[1] + 60)
    return red, gold, edge


def make_vietnam_flag(w, h, red, gold, edge):
    from PIL import Image, ImageDraw
    import math
    S = 4
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=7 * S, fill=edge + (255,))
    b = 3 * S
    d.rounded_rectangle([b, b, w * S - 1 - b, h * S - 1 - b], radius=4 * S, fill=red + (255,))
    cx, cy = w * S / 2, h * S / 2 + 2 * S
    R, r = 46 * S, 46 * S * 0.382
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rad = R if i % 2 == 0 else r
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    d.polygon(pts, fill=gold + (255,))
    return im.resize((w, h), Image.LANCZOS)


def patch_atlas_bundle(path, out_path, slot, log):
    from PIL import Image
    env = _load(path)
    sa = next((o for o in env.objects if o.type.name == "SpriteAtlas"), None)
    tex_obj = next((o for o in env.objects if o.type.name == "Texture2D"), None)
    if sa is None or tex_obj is None:
        raise PatchError("Không tìm thấy atlas cờ.")
    rects = {}
    for item in sa.read_typetree()["m_RenderDataMap"]:
        d = item[1]
        name = d["*spriteInstanceData"]["spriteName"]
        tr = d["textureRect"]
        rects[name] = (int(tr["x"]), int(tr["y"]), int(tr["width"]), int(tr["height"]))
    key = slot.lower().replace(" ", "_").replace("(", "").replace(")", "")
    if key not in rects:
        raise PatchError(f"Không thấy sprite cờ '{key}' trong atlas.")
    tex = tex_obj.read()
    img = tex.image.convert("RGBA")
    H = img.height

    def top_left(name):                  # Unity rect is bottom-left origin
        x, y, w, h = rects[name]
        return (x, H - y - h, w, h)

    pal = _sample_palette(img, {"chinese_simplified": top_left("chinese_simplified")})
    x, y, w, h = top_left(key)
    flag = make_vietnam_flag(w, h, *pal)
    img.paste(Image.new("RGBA", (w, h), (0, 0, 0, 0)), (x, y))
    img.alpha_composite(flag, (x, y))
    orig_raw = bytes(tex.get_image_data())
    tex.image = img                      # full re-encode (DXT5)
    new_raw = bytes(tex.image_data)
    W = img.width
    if len(orig_raw) == len(new_raw) == W * H:
        # Splice only the 4x4 blocks covering the flag so every other flag
        # keeps its original compressed bytes. Raw rows are stored bottom-up,
        # so the Unity rect (bottom-left origin) maps directly to block rows.
        ux, uy, uw, uh = rects[key]
        b0, b1 = ux // 4, -(-(ux + uw) // 4)
        r0, r1 = uy // 4, -(-(uy + uh) // 4)
        row = (W // 4) * 16
        merged = bytearray(orig_raw)
        for br in range(r0, r1):
            s = br * row + b0 * 16
            e = br * row + b1 * 16
            merged[s:e] = new_raw[s:e]
        tex.image_data = bytes(merged)
    tex.save()
    data = env.file.save(packer="lz4")
    _atomic_write(out_path, data)
    log(f"  Thay cờ '{key}' bằng cờ Việt Nam ({w}x{h})")


# ------------------------------------------------------- bundle CRC / catalog
def _decompress_block(data, flags, usize):
    import lz4.block
    import lzma
    c = flags & 0x3F
    if c == 0:
        return bytes(data)
    if c == 1:                                   # LZMA
        p = data[0]
        flt = [{"id": lzma.FILTER_LZMA1, "lc": p % 9, "lp": (p // 9) % 5, "pb": p // 45,
                "dict_size": struct.unpack("<I", data[1:5])[0]}]
        return lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=flt).decompress(
            data[5:], max_length=usize)
    if c in (2, 3):                              # LZ4 / LZ4HC
        return lz4.block.decompress(bytes(data), uncompressed_size=usize)
    raise PatchError(f"Kiểu nén bundle không hỗ trợ: {c}")


def bundle_crc(raw):
    """Unity's Addressables CRC: crc32 over the decompressed bundle data."""
    import zlib
    o = raw.index(0) + 1
    ver = struct.unpack(">I", raw[o:o + 4])[0]
    o += 4
    o = raw.index(0, o) + 1
    o = raw.index(0, o) + 1
    _size, cbi, ubi, flags = struct.unpack(">QIII", raw[o:o + 20])
    o += 20
    if ver >= 7:
        o = (o + 15) & ~15
    if flags & 0x80:
        bi, data_off = raw[len(raw) - cbi:], o
    else:
        bi, data_off = raw[o:o + cbi], o + cbi
    if ver >= 7 and (flags & 0x200):
        data_off = (data_off + 15) & ~15
    info = _decompress_block(bi, flags, ubi)
    n = struct.unpack(">I", info[16:20])[0]
    crc, q, p = 0, data_off, 20
    for _ in range(n):
        u, c, f = struct.unpack(">IIH", info[p:p + 10])
        p += 10
        crc = zlib.crc32(_decompress_block(raw[q:q + c], f, u), crc)
        q += c
    return crc & 0xFFFFFFFF


def patch_catalog(catalog_in, catalog_out, changes, log):
    """changes: list of (old_crc, new_crc). Each old CRC must appear exactly once."""
    cat = bytearray(open(catalog_in, "rb").read())
    for old, new in changes:
        needle = struct.pack("<I", old)
        hits = [i for i in range(len(cat) - 3) if cat[i:i + 4] == needle]
        if len(hits) != 1:
            raise PatchError(f"Không xác định được CRC {old:#010x} trong catalog "
                             f"({len(hits)} vị trí). Game có thể đã cập nhật.")
        cat[hits[0]:hits[0] + 4] = struct.pack("<I", new)
        log(f"  CRC {old:#010x} -> {new:#010x}")
    _atomic_write(catalog_out, bytes(cat))


# ----------------------------------------------------------------- public API
def status(game_dir, slot=DEFAULT_SLOT):
    """Return dict(state=..., detail=...) describing the install."""
    files = game_files(game_dir)
    man = load_manifest()
    cur = {k: sha256(v) for k, v in files.items()}
    build = steam_build_id(game_dir)
    info = {"build": build, "manifest": bool(man), "files": files}
    if man and man.get("patched") == cur:
        info.update(state="patched", detail="Đã Việt hóa")
    elif man and man.get("original") == cur:
        info.update(state="clean", detail="Chưa Việt hóa (có bản sao lưu)")
    else:
        try:
            patched = is_i2_patched(files["res"], slot)
        except Exception:
            patched = False
        if patched:
            info.update(state="foreign",
                        detail="Phát hiện bản Việt hóa không do công cụ này quản lý")
        else:
            info.update(state="clean", detail="Chưa Việt hóa")
        if man:
            info["note"] = "Game đã được cập nhật kể từ lần sao lưu trước."
    return info


def apply_patch(game_dir, slot=DEFAULT_SLOT, log=print):
    if is_game_running():
        raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
    translations = load_translations()
    files = game_files(game_dir)
    st = status(game_dir, slot)
    if st["state"] == "foreign":
        raise PatchError("Game đang chứa bản vá lạ và không có bản sao lưu hợp lệ.\n"
                         "Hãy chọn Steam > Thuộc tính > Tệp cục bộ > Xác minh tính toàn vẹn "
                         "rồi chạy lại.")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    man = load_manifest()
    cur = {k: sha256(v) for k, v in files.items()}

    if st["state"] == "patched":
        log("Game đã được Việt hóa, cập nhật lại bản dịch mới nhất…")
        source = {k: os.path.join(BACKUP_DIR, k + ".orig") for k in files}      # re-patch from clean
        original_hash = man["original"]
    else:
        log("Sao lưu tệp gốc…")
        for k, p in files.items():
            shutil.copy2(p, os.path.join(BACKUP_DIR, k + ".orig"))
        source = files
        original_hash = cur

    work = {k: os.path.join(BACKUP_DIR, k + ".new") for k in files}
    try:
        log("[1/4] Ghi bản dịch vào dữ liệu chữ…")
        patch_i2(source["res"], work["res"], slot, translations, log)
        log("[2/4] Đổi tên ngôn ngữ trong menu…")
        patch_loc_bundle(source["loc"], work["loc"], slot, NATIVE_NAME, log)
        log("[3/4] Thay cờ…")
        patch_atlas_bundle(source["atlas"], work["atlas"], slot, log)
        log("[4/4] Cập nhật mã kiểm tra (CRC) trong danh mục bundle…")
        changes = []
        for k in ("loc", "atlas"):
            old_crc = bundle_crc(open(source[k], "rb").read())
            new_crc = bundle_crc(open(work[k], "rb").read())
            changes.append((old_crc, new_crc))
        patch_catalog(source["catalog"], work["catalog"], changes, log)
        log("Kiểm tra an toàn: chỉ được đổi chữ, cờ và mã CRC, không đổi gì về lối chơi…")
        guard_only_changed(source["res"], work["res"], 1, "resources.assets", log)
        guard_only_changed(source["loc"], work["loc"], 1, "bundle ngôn ngữ", log)
        guard_only_changed(source["atlas"], work["atlas"], 1, "bundle cờ", log)
        guard_catalog(source["catalog"], work["catalog"], log)
        log("Cài đặt tệp vào thư mục game…")
        installed = []
        try:
            for k in files:
                _install(work[k], files[k])
                installed.append(k)
        except Exception:
            log("Lỗi khi ghi tệp, đang hoàn tác về bản gốc…")
            for k in installed + [k for k in files if k not in installed]:
                try:
                    _install(os.path.join(BACKUP_DIR, k + ".orig"), files[k])
                except Exception as e:      # noqa: BLE001
                    log(f"  Không hoàn tác được {k}: {e}")
            raise
    finally:
        for p in work.values():
            if os.path.exists(p):
                os.remove(p)
    new_hash = {k: sha256(v) for k, v in files.items()}
    json.dump({"original": original_hash, "patched": new_hash, "slot": slot,
               "build": steam_build_id(game_dir), "time": time.strftime("%Y-%m-%d %H:%M:%S"),
               "app_version": 1},
              open(_manifest_path(), "w", encoding="utf-8"), indent=2)
    log("Xong! Vào game: Settings > Language > chọn 'Tiếng Việt' > Apply.")


def restore(game_dir, log=print):
    if is_game_running():
        raise PatchError("Game đang chạy. Hãy thoát game rồi thử lại.")
    man = load_manifest()
    files = game_files(game_dir)
    if not man:
        raise PatchError("Không có bản sao lưu. Hãy dùng Steam > Xác minh tính toàn vẹn tệp.")
    cur = {k: sha256(v) for k, v in files.items()}
    if cur == man["original"]:
        log("Game đang ở bản gốc, không cần khôi phục.")
        reset_game_language("cs" if man.get("slot", DEFAULT_SLOT) == "Czech" else "", log)
        return
    if cur != man["patched"]:
        raise PatchError("Game đã được cập nhật sau khi Việt hóa nên bản sao lưu cũ không còn đúng.\n"
                         "Hãy dùng Steam > Xác minh tính toàn vẹn tệp để lấy lại bản gốc.")
    for k, p in files.items():
        src = os.path.join(BACKUP_DIR, k + ".orig")
        if sha256(src) != man["original"][k]:
            raise PatchError(f"Bản sao lưu '{k}' bị hỏng.")
    for k, p in files.items():
        _install(os.path.join(BACKUP_DIR, k + ".orig"), p)
        log(f"  Khôi phục {os.path.basename(p)}")
    reset_game_language("cs" if man.get("slot", DEFAULT_SLOT) == "Czech" else "", log)
    log("Đã khôi phục bản gốc.")
