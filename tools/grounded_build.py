"""Build the Vietnamese patch for Grounded (text container + optional font pak) without touching the game folder.

  python grounded_build.py [--out DIR]

Inputs  : work/grounded/Text_enus.orig.bin   (original asset, extracted by grounded_extract.py)
          work/grounded/uniq_vi.json         (merged translations: {unique index: Vietnamese text})
          work/grounded/uniq_en.json         (unique English list, order defines the index)
Outputs : <out>/VietHoaGame_P.pak/.utoc/.ucas  (text)   and  <out>/VietHoaGameFont_P.pak (fonts, if present)
"""
import hashlib
import json
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(__file__))
import grounded_extract as g
import iostore
import iostore_write as w
import zenprops as z

WORK = r"D:\viethoagame\work\grounded"
RED_UTOC = r"D:\viethoagame\work\grounded\template\AAA_VietHoaGame_P.utoc"   # our own earlier build, used as the container template
# Equal-priority patch paks are searched in name order, so the names start with "AAA" to sit before other patches
NAME = "AAA_VietHoaGame_P"
FONT_NAME = "AAA_VietHoaGameFont_P"


def unique_list(rows):
    seen, out = {}, []
    for r in rows:
        for f in ("en", "fe", "gn"):
            t = r[f]
            if t and t not in seen:
                seen[t] = len(out)
                out.append(t)
    return out, seen


def apply_translations(raw, vi_by_text):
    """Return a new asset where every string found in vi_by_text is replaced (others keep their English)."""
    names, props, start, end = g.parse(raw)
    n_rep = n_all = 0
    for k, v in props[0].value[2]:
        sp = {names[p.name[0]]: p for p in v[1]}
        for ek, ev in sp["Entries"].value[2]:
            for p in ev[1]:
                if names[p.name[0]] in ("DefaultText", "FemaleText", "GenderNeutralText"):
                    old = p.value[1]
                    if not old:
                        continue
                    n_all += 1
                    new = vi_by_text.get(old)
                    if new is not None and new != "":
                        p.value = ("s", new, 0)
                        n_rep += 1
    # content hash property: any value works for the engine; derive one from the new text
    body = z.Writer(names).props(props, names.index("None")) + raw[end:]
    h = zlib.crc32(body) & 0x7FFFFFFF
    for p in props:
        if names[p.name[0]] == "Hash":
            p.value = ("i", h, 4)
    body = z.Writer(names).props(props, names.index("None")) + raw[end:]
    out = bytearray(raw[:start]) + body
    exp_off = struct.unpack_from("<i", raw, 44)[0]
    struct.pack_into("<Q", out, exp_off + 8, len(body))          # export CookedSerialSize
    return bytes(out), n_rep, n_all


def build_text_container(asset, out_dir, name=NAME):
    red = iostore.IoStore(RED_UTOC)
    red_utoc = open(RED_UTOC, "rb").read()
    header_chunk = red.read_chunk(1)                              # ContainerHeader of the working community patch
    package_chunk_id = red.chunk_ids[0]
    cid = int.from_bytes(hashlib.sha1(name.encode()).digest()[:8], "little") | 1
    header_id = struct.pack("<Q", cid) + red.chunk_ids[1][8:]
    chunks = [(package_chunk_id, asset), (header_id, header_chunk)]
    paths = [(k, 0) for k in red.index]
    utoc, ucas = w.build_container(chunks, paths, cid, red_utoc[:144])
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, name)
    open(base + ".utoc", "wb").write(utoc)
    open(base + ".ucas", "wb").write(ucas)
    open(base + ".pak", "wb").write(w.build_pak([("Game/Game.uproject", b'{"FileVersion":3,"EngineAssociation":"","Category":"","Description":""}')]))
    return base


FONT_DIR = "Maine/Content/UI/Fonts/"
FONT_FACES = ["GillSansInfantStd", "GillSansInfantStd_Extended", "GillSansInfantStd_Extended_2",
              "GillSansInfantStd-Bold_Extended", "GillSansMTPro-Condensed"]   # (the Italic face is CFF and only draws digits)


def build_font_pak(out_dir, name=FONT_NAME):
    """Vietnamese-capable copies of the Gill Sans faces, built from the pristine fonts inside the game's own pak."""
    import grounded_font as gf
    import ue_pak
    src = ue_pak.Pak(g.PAKS + r"\pakchunk0-WindowsNoEditor.pak")
    files, total = [], 0
    for face in FONT_FACES:
        key = FONT_DIR + face + ".ufont"
        data, n = gf.extend_bytes(src.read(key))
        files.append((key, data))
        total += n
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, name + ".pak")
    open(path, "wb").write(w.build_pak(files))
    return path, total


def main():
    out_dir = r"D:\viethoagame\work\grounded\build"
    if "--out" in sys.argv:
        out_dir = sys.argv[sys.argv.index("--out") + 1]
    raw = open(WORK + r"\Text_enus.orig.bin", "rb").read()
    rows = g.rows(*g.parse(raw)[:2])
    uniq, _ = unique_list(rows)
    vi_path = WORK + r"\uniq_vi.json"
    if "--vi" in sys.argv:
        vi_path = sys.argv[sys.argv.index("--vi") + 1]
    vi = json.load(open(vi_path, encoding="utf-8")) if os.path.exists(vi_path) else {}
    vi_by_text = {uniq[int(i)]: t for i, t in vi.items()}
    asset, n_rep, n_all = apply_translations(raw, vi_by_text)
    base = build_text_container(asset, out_dir)
    print("unique", len(uniq), "translated", len(vi), "| strings replaced", n_rep, "of", n_all)
    print("asset", len(raw), "->", len(asset), "| wrote", base + ".*")
    if "--no-font" not in sys.argv:
        path, n = build_font_pak(out_dir)
        print("font pak", path, "| glyphs added", n)


if __name__ == "__main__":
    main()
