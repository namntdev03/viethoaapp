"""Build a Vietnamese patch archive from the player's own game files.

The game verifies its own archives ("file looks corrupted" when one is replaced, even by
Capcom's own bytes) and ignores added ones, so the result only works with REFramework, which
the player installs themselves: it loads <game>/pak_mods/*.pak. No game file is changed.
The English text slot is what gets replaced, and the game's own Latin fonts gain the
Vietnamese letters.

    python tools/re9_patch.py test "<game folder>"      small trial patch in work/re9/build
    python tools/re9_patch.py full "<game folder>"      every translation in work/re9/uniq_vi.json
"""
import io
import json
import os
import re
import struct
import sys

from fontTools.ttLib import TTFont

import re9_font
import re9_fontmake
import re9_msg
import re9_pak

# the fonts the game draws Latin-script text with, by the name stored inside each font
LATIN_FONTS = ("CAPRodinLatin-M", "CAPUDKakugoC70Latin-M", "HelveticaLTPro-BoldCond", "HelveticaNeueLTW1G-Cn",
               "HelveticaNeueLTW1G-Roman", "UniversNextPro-Cond", "AmericanTypewriterITCPro-Med",
               "TrumpMediaevalLTCYR-Bold", "Kairos Sans W1G Cn", "Kairos Sans W1G", "Courier10 BT WGL4")
DONOR_FONT = "Kairos Sans W1G"                       # supplies the hook-above shape

TEST_TEXT = {
    "Menu_GameStart": "Bắt đầu chơi", "Menu_Exit": "Thoát", "Menu_NewGame": "Chơi mới",
    "Menu_Continue": "Chơi tiếp", "Menu_LoadGame": "Tải game",
    "Menu_NewGame_Guide": "Bắt đầu một lượt chơi mới.", "Menu_Continue_Guide": "Chơi tiếp từ lần lưu gần nhất.",
    "Menu_LoadGame_Guide": "Tải một bản lưu.", "Menu_Options": "Tùy chọn", "Menu_Options_Title": "TÙY CHỌN",
    "Menu_Options_Guide": "Điều chỉnh các thiết lập.", "Menu_MainStory": "Cốt truyện chính",
    "Menu_MainStory_Title": "CỐT TRUYỆN CHÍNH", "Option_InitialSettings_Title": "Thiết lập ban đầu",
    "Option_Title": "TÙY CHỌN", "DialogBox_Menu_Initial_Setting": "Tiếp tục với các thiết lập này?",
    "DialogBox_Menu_GameEnd": "Đóng game?", "Dev1_Term_GDPR_Agree": "Đồng ý",
    "Dev1_Term_GDPR_DisAgree": "Không đồng ý", "Dev1_Term_GDPR_PrivacyPolicy": "Chính sách quyền riêng tư",
    "Dev1_Term_GDPR_DetailConfirm": "Chi tiết", "Dev1_Term_Common_CompilingShaders": "Đang biên dịch shader...",
    "Dev1_Term_Common_On": "Bật", "Dev1_Term_Common_Off": "Tắt",
}


def write_pak(path, files):
    """files: {(lower hash, upper hash): bytes}. A plain archive (no table encryption), the
    kind REFramework's pak loader accepts; one copying Capcom's encrypted layout is refused
    by the game's signature check."""
    offset = 16 + 48 * len(files)
    table, blobs = bytearray(), []
    for (lower, upper), data in sorted(files.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        table += struct.pack("<IIQQQQQ", lower, upper, offset, len(data), len(data), 0, 0)
        blobs.append(data)
        offset += len(data)
    with open(path + ".tmp", "wb") as f:
        f.write(struct.pack("<4sBBHII", b"KPKA", 4, 0, 0, len(files), 0))
        f.write(table)
        for data in blobs:
            f.write(data)
    os.replace(path + ".tmp", path)


class Game:
    """Read-only access to the files the game would load without our patch."""

    def __init__(self, game_dir):
        self.table, self.zstd = re9_pak.merged(game_dir), re9_pak.Zstd()

    def read(self, key):
        pak, entry = self.table[key]
        with open(pak.path, "rb") as f:
            return re9_pak.read_entry(pak, f, entry, self.zstd)


def keys_with_magic(index, offset, magic):
    """Entry keys whose first bytes match, from the scan saved in work/re9/index.tsv."""
    with open(index) as f:
        rows = (line.rstrip("\n").split("\t") for line in f)
        return [(int(k[8:], 16), int(k[:8], 16)) for k, _size, head in rows
                if bytes.fromhex(head)[offset:offset + len(magic)] == magic]


def key_name(key):
    """(lower, upper) -> the 16-hex name used in index.tsv and work/re9/msg/."""
    return "%08x%08x" % (key[1], key[0])


def full_texts(root):
    """Every finished translation, as {(file key name, entry name): Vietnamese}."""
    en = json.load(open(os.path.join(root, "uniq_en.json"), encoding="utf-8"))
    vi = json.load(open(os.path.join(root, "uniq_vi.json"), encoding="utf-8"))
    texts = {}
    for e in en:
        if str(e["i"]) in vi:
            for c in e["ctx"]:
                f, name = c.split("#", 1)
                texts[(f, name)] = vi[str(e["i"])]
    return texts


def build(game_dir, index, texts):
    """texts: {entry name or (file key name, entry name): Vietnamese}.
    Returns {key: new file}, and the texts keys that were used."""
    game, files, found = Game(game_dir), {}, set()
    for key in keys_with_magic(index, 4, b"GMSG"):
        msg, kname = re9_msg.Msg(game.read(key)), key_name(key)
        changes = {}
        for i, e in enumerate(msg.entries):
            for k in ((kname, e.name), e.name):
                if k in texts:
                    changes[i] = texts[k]
                    found.add(k)
                    break
        if changes:
            files[key] = msg.replace(changes)
    fonts = {}
    for key in keys_with_magic(index, 0, b"FBFO"):
        data = re9_font.crypt(game.read(key)[4:])
        fonts[TTFont(io.BytesIO(data))["name"].getDebugName(4)] = (key, data)
    missing = [n for n in LATIN_FONTS if n not in fonts]
    if missing:
        raise SystemExit("fonts not found in this game build: %s" % ", ".join(missing))
    donor = fonts[DONOR_FONT][1]
    for name in LATIN_FONTS:
        key, data = fonts[name]
        files[key] = b"FBFO" + re9_font.crypt(re9_fontmake.add_vietnamese(data, donor))
    return files, found


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("test", "full"):
        sys.exit(__doc__)
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work", "re9")
    texts = TEST_TEXT if sys.argv[1] == "test" else full_texts(root)
    files, found = build(sys.argv[2], os.path.join(root, "index.tsv"), texts)
    out = os.path.join(root, "build", "VietHoaGame_thu.pak" if sys.argv[1] == "test" else "VietHoaGame.pak")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_pak(out, files)
    print("%s: %d files, %d bytes; strings applied %d/%d" % (os.path.normpath(out), len(files),
          os.path.getsize(out), len(found), len(texts)))
    missing = sorted(set(texts) - found)
    if missing:
        print("not found in this game build:", missing[:10], "..." if len(missing) > 10 else "")
