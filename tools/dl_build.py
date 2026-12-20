"""Dung ban Viet hoa Dying Light 1.

  font  -> work/dl/build/DataEn/Data/menu_common_PC.rpack + Data/panel/*.fm
  text  -> work/dl/build/<goc>/DataEn/Data/... (*.bin, *.scr) tu work/dl/uniq_vi.json
  all

Ban va thay tieng Anh: moi tep dat trong thu muc nap rieng cua tieng Anh (DW/DataEn/Data,
DW_DLCx/DataEn/Data), game doc tep roi trong thu muc nay truoc goi DataEn.pak.
"""
import os
import struct
import sys
import zipfile
import zlib

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dl_dds  # noqa: E402
import dl_font  # noqa: E402
from dl_rpack import RPack  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WORK = os.path.join(ROOT, "work", "dl")
BUILD = os.path.join(WORK, "build")
GAME = r"D:\Steam\steamapps\common\Dying Light"


def game_path(*p):
    return os.path.join(GAME, *p)


# ---------------- font ----------------

def build_font(game=GAME, out=BUILD, log=print):
    rp = RPack(os.path.join(game, "DW", "Data", "menu_common_PC.rpack"))
    data0 = zipfile.ZipFile(os.path.join(game, "DW", "Data0.pak"))
    fms = {n: dl_font.FM(data0.read("data/panel/%s.fm" % n).decode("latin1")) for n in dl_font.FONTS}
    need = dl_font.vietnamese_chars()
    new_parts = {}
    stats = {}
    for size in (30, 44):
        tex = "boxed_semibold_%d" % size
        ti = rp.names.index(tex)
        hdr, px = rp.file_parts(ti)
        w, h = struct.unpack_from("<HH", hdr, 0)
        atlas = dl_dds.decode_dxt5(px, w, h)
        names = [n for n, s in dl_font.FONTS.items() if s == size]
        # twice as wide: the old atlas stays on the left byte for byte, new glyphs go right
        W2 = w * 2
        bw, bh = W2 // 4, h // 4
        occ = bytearray(bw * bh)
        for by in range(bh):
            occ[by * bw:by * bw + w // 4 + 1] = b"\1" * (w // 4 + 1)
        packer = dl_font.Packer(occ, bw, bh)
        right = Image.new("RGBA", (W2, h), (255, 255, 255, 0))
        for n in names:
            fm = fms[n]
            font = dl_font.Font(n, fm, atlas)
            extra = {}
            glyphs = []
            for ch in need:
                if font.has(ch):
                    continue
                g = font.compose(ch)
                if isinstance(g, str):
                    extra[ord(ch)] = fm.chars[ord(g[6:])][:5]
                    continue
                glyphs.append((ch, g))
            glyphs.sort(key=lambda t: (-t[1].height, -t[1].width))
            for ch, g in glyphs:
                x, y = packer.alloc(g.width, g.height)
                tile = Image.new("RGBA", g.size, (255, 255, 255, 0))
                tile.putalpha(g)
                right.paste(tile, (x, y))
                extra[ord(ch)] = (g.width, x, y, x + g.width, y + g.height)
            fms[n] = (fm, extra, W2)
            stats[n] = len(extra)
        new_parts[ti] = (widen_header(hdr, W2), widen_dxt5(px, w, h, right))
        log("%s: %d phong, %d chu moi" % (tex, len(names), sum(stats[n] for n in names)))
        right.crop((w, 0, W2, h)).save(os.path.join(WORK, "%s_vi_right.png" % tex))
    os.makedirs(os.path.join(out, "DW", "DataEn", "Data", "panel"), exist_ok=True)
    for n, (fm, extra, W2) in fms.items():
        txt = fm.render(extra)
        txt = txt.replace("MapWidth(2048)", "MapWidth(%d)" % W2)
        assert "MapWidth(%d)" % W2 in txt
        with open(os.path.join(out, "DW", "DataEn", "Data", "panel", n + ".fm"), "wb") as f:
            f.write(txt.encode("latin1"))
    blob = rebuild_rpack(rp, new_parts)
    with open(os.path.join(out, "DW", "DataEn", "Data", "menu_common_PC.rpack"), "wb") as f:
        f.write(blob)
    return stats


def widen_header(hdr, W2):
    h = bytearray(hdr)
    struct.pack_into("<H", h, 0, W2)
    return bytes(h)


def widen_dxt5(px, w, h, right):
    """DXT5 data of width 2w: left blocks are the old bytes, right blocks encoded from right."""
    import etcpak
    W2 = right.width
    enc = etcpak.compress_bc3(right.tobytes(), W2, h)
    rowb_old = (w // 4) * 16
    rowb_new = (W2 // 4) * 16
    out = bytearray()
    for by in range(h // 4):
        out += px[by * rowb_old:(by + 1) * rowb_old]
        out += enc[by * rowb_new + rowb_old:(by + 1) * rowb_new]
    return bytes(out)


def splice_dxt5(px, old, new):
    """re-encode only the 4x4 blocks whose pixels changed; keep every other byte."""
    import etcpak
    w, h = old.size
    enc = etcpak.compress_bc3(new.tobytes(), w, h)
    assert len(enc) == len(px)
    oa, na = old.tobytes(), new.tobytes()
    out = bytearray(px)
    bw = w // 4
    row = w * 4
    for by in range(h // 4):
        for y in range(by * 4, by * 4 + 4):
            if oa[y * row:(y + 1) * row] != na[y * row:(y + 1) * row]:
                break
        else:
            continue
        for bx in range(bw):
            for y in range(by * 4, by * 4 + 4):
                s = y * row + bx * 16
                if oa[s:s + 16] != na[s:s + 16]:
                    k = (by * bw + bx) * 16
                    out[k:k + 16] = enc[k:k + 16]
                    break
    return bytes(out)


def rebuild_rpack(rp, replace):
    """replace -> {file index: (header bytes, pixel bytes)}: parts may change size;
    later parts of the same section move, sections are laid out again one after another."""
    raw = open(rp.path, "rb").read()
    newpart = {}
    for ti, blobs in replace.items():
        n, _u1, _ft, _u2, _fi, first = rp.files[ti]
        assert n == len(blobs)
        for k, b in enumerate(blobs):
            newpart[first + k] = b
    parts = [list(p) for p in rp.parts]
    secs = []
    for si, s in enumerate(rp.sections):
        t, a, b, c, off, unp, pk, u = s
        d = rp.section_data(si)
        if d is None:
            d = raw[off:off + unp]
        mine = sorted((p[3], pi) for pi, p in enumerate(parts) if p[0] == si)
        if not any(pi in newpart for _o, pi in mine):
            secs.append((s, raw[off:off + (pk or unp)], unp))
            continue
        body = bytearray()
        prev_end = 0
        for o, pi in mine:
            # keep any gap/padding between parts as it was
            if o > prev_end:
                body += d[prev_end:o]
            old_size = parts[pi][4]
            data = newpart.get(pi, d[o:o + old_size])
            parts[pi][3] = len(body)
            parts[pi][4] = len(data)
            body += data
            prev_end = o + old_size
        body += d[prev_end:]
        unp2 = len(body)
        stored = zlib.compress(bytes(body), 9) if pk else bytes(body)
        secs.append((s, stored, unp2))
    head = bytearray(raw[:rp.sections[0][4]])
    pos = len(head)
    out = bytearray()
    for i, (s, stored, unp2) in enumerate(secs):
        t, a, b, c, off, unp, pk, u = s
        struct.pack_into("<BBBBIIII", head, 36 + 20 * i, t, a, b, c, pos, unp2, len(stored) if pk else 0, u)
        out += stored
        pos += len(stored)
    base = 36 + 20 * len(rp.sections)
    for pi, p in enumerate(parts):
        struct.pack_into("<BBHIII", head, base + 16 * pi, *p)
    return bytes(head + out)


# ---------------- text ----------------

def en2vi():
    import json
    en = json.load(open(os.path.join(WORK, "uniq_en.json"), encoding="utf-8"))
    vi = json.load(open(os.path.join(WORK, "uniq_vi.json"), encoding="utf-8"))
    return {e["en"]: vi[str(e["i"])] for e in en if str(e["i"]) in vi}


def translate_bin(data, m):
    from dl_text import read_bin, write_bin
    ver, ents = read_bin(data)
    out, n = [], 0
    for k, t in ents:
        if t in m:
            t = m[t]
            n += 1
        out.append((k, t))
    return write_bin(out, ver), n


def translate_scr(data, m):
    import dl_tr
    txt = dl_tr.scr_text(data)
    cnt = [0]

    def sub(mt):
        v = m.get(mt.group(2))
        if v is None:
            return mt.group(0)
        cnt[0] += 1
        return mt.group(0)[:mt.start(2) - mt.start(0)] + v + mt.group(0)[mt.end(2) - mt.start(0):]

    new = dl_tr.STR_RE.sub(sub, txt)
    return (b"\xff\xfe" + new.encode("utf-16le")) if data[:2] == b"\xff\xfe" else new.encode("utf-8"), cnt[0]


def build_text(game=GAME, out=BUILD, backup=None, log=print):
    """DataEn.pak with the Vietnamese texts + the font files, plus the loose DLC text files."""
    import dl_tr
    m = en2vi()
    src = backup or os.path.join(game, "DW", "DataEn.pak")
    zin = zipfile.ZipFile(src)
    fm_dir = os.path.join(out, "DW", "DataEn", "Data", "panel")
    os.makedirs(os.path.join(out, "DW"), exist_ok=True)
    path = os.path.join(out, "DW", "DataEn.pak")
    total = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zo:
        for i in zin.infolist():
            d = zin.read(i)
            n = 0
            if i.filename.endswith(".bin") and not os.path.basename(i.filename).startswith(dl_tr.SKIP_BIN):
                d, n = translate_bin(d, m)
            elif i.filename in dl_tr.SCR_FILES:
                d, n = translate_scr(d, m)
            total += n
            zo.writestr(zipfile.ZipInfo(i.filename, i.date_time), d, zipfile.ZIP_DEFLATED)
        for n in sorted(os.listdir(fm_dir)):
            zo.writestr(zipfile.ZipInfo("data/panel/" + n, (2024, 5, 27, 18, 14, 0)),
                        open(os.path.join(fm_dir, n), "rb").read(), zipfile.ZIP_DEFLATED)
    log("DataEn.pak: %d cau da thay" % total)
    for folder, rel in dl_tr.DLC_BINS:
        p = os.path.join(game, folder, rel)
        if not os.path.exists(p):
            continue
        d, n = translate_bin(open(p, "rb").read(), m)
        o = os.path.join(out, folder, rel)
        os.makedirs(os.path.dirname(o), exist_ok=True)
        open(o, "wb").write(d)
        log("%s: %d cau" % (rel, n))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("font", "all"):
        print(build_font())
    if cmd in ("text", "all"):
        build_text(backup=os.path.join(WORK, "backup", "DataEn.pak"))
