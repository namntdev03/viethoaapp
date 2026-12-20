"""Quy trinh dich Dying Light 1 (cung lenh voi re9_tr.py).

  extract          doc chu tieng Anh cua game -> work/dl/uniq_en.json (moi cau mot lan)
  show [N]         N cau chua dich:  idx<TAB>[khoa] cau   (xuong dong that = ¶)
  show-range A B
  ingest FILE      doc  idx<TAB>tieng viet , kiem tra, gop vao work/dl/uniq_vi.json
  stats | qa | csv
"""
import collections
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dl_text import read_bin  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WORK = os.path.join(ROOT, "work", "dl")
EN = os.path.join(WORK, "uniq_en.json")
VI = os.path.join(WORK, "uniq_vi.json")
GAME = r"D:\Steam\steamapps\common\Dying Light"

NL = "\u00b6"  # real CRLF in batch files
SKIP_BIN = ("testmap_", "common_texts_xbo", "common_texts_ps4")
# loose DLC text files: (folder, path inside folder)
DLC_BINS = [
    ("DW_DLC1", "DataEn/Data/Maps/common_texts_all_DLC1.bin"),
    ("DW_DLC16", "DataEn/Data/Maps/common_texts_all_DLC16.bin"),
    ("DW_DLC16", "DataEn/Data/Maps/stadium_texts_all.bin"),
]
SCR_FILES = {  # file -> index of the text argument of String(...)
    "data/gamecinematics.scr": 1,
    "data/texts_lobby_gog.scr": 1,
    "data/texts_lobby_epic.scr": 1,
}
STR_RE = re.compile(r'String\(\s*"((?:[^"\\]|\\.)*)"\s*,\s*"((?:[^"\\]|\\.)*)"')

LETTERS = re.compile(r"[A-Za-z]{2,}")

ORDER = [
    ("system", r"^(Menu|M[A-Z]|X_|Dashboard|Keybinding|Nat_|_ACTION|DIK_|Hud|HUD|LE_|PC_|Options|Gamma|Lobby|Mpl|MPL|UI|Ui|Dlg|Save|Load|Achievement|ACH_|Trophy|WhatsNew|DLC|Dlc)"),
    ("guide", r"^(Tut|TutN|Hint|Loading|Tip|Help)"),
    ("item", r"^(Melee|Firearm|Throwable|Craftplan|Craft|Outfit|Collectable|Skill|Item|Wpn|Base_|Blueprint|Bounty|Challenge|zzz|ZZZZ|CarApp|Car|Docket|Consumable|Ammo|Mod_|Upgrade)"),
]


def category(key):
    for name, pattern in ORDER:
        if re.match(pattern, key):
            return name
    return "story"


ORDER_RANK = {n: i for i, n in enumerate(["system", "guide", "item", "story"])}


def scr_text(data):
    return data.decode("utf-16") if data[:2] == b"\xff\xfe" else data.decode("utf-8")


def sources(game=GAME):
    """yield (source id, key, text) for every English text shown in the PC game."""
    z = zipfile.ZipFile(os.path.join(game, "DW", "DataEn.pak"))
    for i in z.infolist():
        n = i.filename
        if n.endswith(".bin"):
            if os.path.basename(n).startswith(SKIP_BIN):
                continue
            for k, t in read_bin(z.read(i))[1]:
                yield "DW/" + n, k, t
        elif n in SCR_FILES:
            for m in STR_RE.finditer(scr_text(z.read(i))):
                yield "DW/" + n, m.group(1), m.group(2)
    for folder, rel in DLC_BINS:
        p = os.path.join(game, folder, rel)
        if os.path.exists(p):
            for k, t in read_bin(open(p, "rb").read())[1]:
                yield folder + "/" + rel, k, t


def wanted(text):
    t = re.sub(r"&[^&]*&|%[A-Z_]+\([^()]*\)|%COLOR\([^()]*\)", "", text)
    return bool(text.strip()) and bool(LETTERS.search(t))


def extract():
    rows = []
    for n, (src, k, t) in enumerate(sources()):
        if not wanted(t):
            continue
        rows.append((ORDER_RANK[category(k)], n, k, t, category(k)))
    rows.sort()
    uniq, seen = [], {}
    for _r, _n, k, t, cat in rows:
        if t in seen:
            uniq[seen[t]]["ctx"].append(k)
            continue
        seen[t] = len(uniq)
        uniq.append({"i": len(uniq), "en": t, "cat": cat, "ctx": [k]})
    json.dump(uniq, open(EN, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("unique", len(uniq), dict(collections.Counter(u["cat"] for u in uniq)),
          "words", sum(len(u["en"].split()) for u in uniq))


def load():
    en = json.load(open(EN, encoding="utf-8"))
    vi = json.load(open(VI, encoding="utf-8")) if os.path.exists(VI) else {}
    return en, vi


def esc(t):
    return t.replace("\r\n", NL).replace("\n", NL)


def unesc(t):
    return t.replace(NL, "\r\n")


def _calls(t):
    """%NAME(...) calls with balanced parentheses, as written."""
    out = []
    for m in re.finditer(r"%[A-Z_0-9]+\(", t):
        depth, j = 0, m.start()
        while j < len(t):
            if t[j] == "(":
                depth += 1
            elif t[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        call = t[m.start():j + 1]
        name = call[1:call.index("(")]
        if name in ("IF_KEYBOARD", "IF_NOT_DEFINED", "IF_DEFINED"):
            out.append(name)  # its branches hold words to translate
        else:
            out.append(call)
    return out


def tags(t):
    toks = re.findall(r"&[^&\s]{1,80}&|%\d*\$?[sdifu]|(?<!\d)% [cudf]|<[^<>]*>|\\[nt]|\{\d+\}|\$\d", t)
    toks += _calls(t)
    toks += re.findall(r"\[[A-Z0-9_+\-&]+\]", t)
    toks.append("|" * t.count("|"))
    return sorted(toks)


def check(en, vi):
    p = []
    if tags(en) != tags(vi):
        a, b = collections.Counter(tags(en)), collections.Counter(tags(vi))
        p.append("tags differ: -%s +%s" % (list((a - b).elements()), list((b - a).elements())))
    if en.count("\n") != vi.count("\n"):
        p.append("newlines %d != %d" % (en.count("\n"), vi.count("\n")))
    if not vi.strip():
        p.append("empty")
    if len(vi) > max(40, len(en) * 2.5):
        p.append("very long (%d vs %d)" % (len(vi), len(en)))
    if '"' in vi and '"' not in en:
        p.append("double quote")
    return p


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    if cmd == "extract":
        return extract()
    en, vi = load()
    if cmd == "stats":
        by = collections.Counter(e["cat"] for e in en)
        done = collections.Counter(e["cat"] for e in en if str(e["i"]) in vi)
        for c in by:
            print("%-7s %5d / %5d" % (c, done[c], by[c]))
        print("total   %5d / %5d" % (sum(done.values()), len(en)))
        left = sum(len(e["en"]) for e in en if str(e["i"]) not in vi)
        print("chars left", left)
    elif cmd == "show":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
        start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
        k = 0
        for e in en[start:]:
            if str(e["i"]) in vi:
                continue
            print("%d\t[%s] %s" % (e["i"], e["ctx"][0], esc(e["en"])))
            k += 1
            if k >= n:
                break
    elif cmd == "show-range":
        a, b = int(sys.argv[2]), int(sys.argv[3])
        for e in en[a:b]:
            print("%d\t[%s] %s\t%s" % (e["i"], e["ctx"][0], esc(e["en"]), esc(vi.get(str(e["i"]), ""))))
    elif cmd == "ingest":
        added = bad = 0
        by = {e["i"]: e["en"] for e in en}
        for ln in open(sys.argv[2], encoding="utf-8-sig"):
            ln = ln.rstrip("\r\n")
            if not ln.strip() or ln.startswith("#"):
                continue
            idx, _, txt = ln.partition("\t")
            force = idx.startswith("!")  # "!idx" = da xem tay, bo qua kiem tra
            idx = idx.lstrip("!")
            if not idx.isdigit() or int(idx) not in by:
                print("BAD LINE:", ln[:80])
                bad += 1
                continue
            t = unesc(txt)
            probs = [] if force else check(by[int(idx)], t)
            if probs:
                print("PROBLEM", idx, probs, "|", esc(by[int(idx)])[:90], "=>", esc(t)[:90])
                bad += 1
                continue
            vi[idx] = t
            added += 1
        json.dump(vi, open(VI, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print("added", added, "problems", bad, "total now", len(vi), "/", len(en))
    elif cmd == "qa":
        by = {e["i"]: e["en"] for e in en}
        n = 0
        for i, t in vi.items():
            probs = check(by[int(i)], t)
            if probs:
                n += 1
                print(i, probs, "|", esc(by[int(i)])[:60], "=>", esc(t)[:60])
        print("problems", n, "of", len(vi))
    elif cmd == "csv":
        import csv
        out = sys.argv[2]
        with open(out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["term", "english", "vietnamese"])
            for e in en:
                t = vi.get(str(e["i"]))
                if t is not None:
                    w.writerow([e["ctx"][0], e["en"], t])
        print("wrote", out)


if __name__ == "__main__":
    main()
