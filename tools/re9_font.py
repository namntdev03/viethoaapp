"""RE Engine fonts (magic FBFO): an OpenType font XORed with a key derived from its length.

The scrambling is its own inverse.

    python tools/re9_font.py "<game folder>"     which game fonts can show Vietnamese
"""
import io
import os
import sys
import unicodedata

import re9_pak

VIETNAMESE = "".join(sorted(set(
    "ĂÂĐÊÔƠƯăâđêôơư" + "".join(unicodedata.normalize("NFC", base + mark)
                              for base in "AĂÂEÊIOÔƠUƯYaăâeêioôơuưy"
                              for mark in ("", "̀", "́", "̃", "̉", "̣")))
    - set("AEIOUYaeiouy")))


def crypt(body):
    delta, size = 0xAE6E39B58A355F45, len(body) & 0x3F
    key = ((delta >> size) | ((((2 << size) - 1) & delta) << (64 - size))) & 0xFFFFFFFFFFFFFFFF
    stream = (key.to_bytes(8, "little") * (len(body) // 8 + 1))[:len(body)]
    return (int.from_bytes(body, "little") ^ int.from_bytes(stream, "little")).to_bytes(len(body), "little")


def fonts(game_dir):
    """Yield (name hash, descrambled font) for every font in the game."""
    zstd = re9_pak.Zstd()
    for (lower, upper), (pak, e) in re9_pak.merged(game_dir).items():
        if (e.usize or e.csize) > 64 << 20:
            continue
        with open(pak.path, "rb") as f:
            if not e.attr & (re9_pak.CHUNK_INDEX | 0xF):
                f.seek(e.offset)
                if f.read(4) != b"FBFO":
                    continue
            data = re9_pak.read_entry(pak, f, e, zstd)
        if data[:4] == b"FBFO":
            yield "%08x%08x" % (upper, lower), crypt(data[4:])


def main(game_dir, out_dir):
    from fontTools.ttLib import TTFont

    os.makedirs(out_dir, exist_ok=True)
    index = os.path.join(os.path.dirname(out_dir), "index.tsv")
    if os.path.isfile(index):                       # already scanned: look only at the font entries
        with open(index) as f:
            wanted = {line.split("\t")[0] for line in f if line.rstrip("\n").split("\t")[2].startswith(b"FBFO".hex())}
    else:
        wanted = None
    zstd, table = re9_pak.Zstd(), re9_pak.merged(game_dir)
    if wanted is None:
        found = fonts(game_dir)
    else:
        def read(key):
            pak, e = table[(int(key[8:], 16), int(key[:8], 16))]
            with open(pak.path, "rb") as f:
                return re9_pak.read_entry(pak, f, e, zstd)
        found = ((key, crypt(read(key)[4:])) for key in sorted(wanted))
    for key, data in found:
        with open(os.path.join(out_dir, key + ".font"), "wb") as f:
            f.write(data)
        try:
            font = TTFont(io.BytesIO(data), fontNumber=0)
            cmap = font.getBestCmap()
            name = font["name"].getDebugName(4)
        except Exception as err:
            print("%s  %8d  not a readable font: %r (starts %s)" % (key, len(data), err, data[:4].hex()))
            continue
        missing = [c for c in VIETNAMESE if ord(c) not in cmap]
        print("%s  %8d  %-44s glyphs %6d  latin %s  Vietnamese missing %3d/%d"
              % (key, len(data), name, len(cmap), "yes" if ord("A") in cmap else "no ", len(missing), len(VIETNAMESE)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1], os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work", "re9", "fonts"))
