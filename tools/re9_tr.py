"""Translation workflow for Resident Evil Requiem (same commands as utw_tr.py).

  extract          read work/re9/msg/*.msg -> work/re9/uniq_en.json (unique English per speaker)
  show [N]         next N untranslated strings as  idx<TAB>text, grouped by file and scene
  show-range A B   strings A..B-1 with their current translation
  ingest FILE      read  idx<TAB>vietnamese  lines (\\n for line breaks), validate, merge
  stats | qa
"""
import collections
import glob
import json
import os
import re
import sys

import re9_msg

WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work", "re9")
EN = os.path.join(WORK, "uniq_en.json")
VI = os.path.join(WORK, "uniq_vi.json")

TAG = re.compile(r"<[^<>]*>|\{[^{}]*\}")
LETTERS = re.compile(r"[A-Za-z]{2,}")
SPEAKER = re.compile(r"_((?:ch|ex)\d{4})$")
# files whose text is not shown to players, or is staff credits (names stay as they are)
SKIP_FILES = ("Gui_Credits", "Test_", "Dev_Item_")
# left in English, matched anywhere in "<file16>#<entry name>":
#  - developer chapter-jump menu ("[Do not use - will crash game]"): players never see it
#  - the ending song's lyrics (Movie_c990s000): song lyrics stay as sung
NOT_SHOWN = ("e3e98f1a6db32c62#", "#Movie_c990s000_")


def not_shown(e):
    return all(any(p in c for p in NOT_SHOWN) for c in e["ctx"])
# order of work: what players see first
ORDER = [
    ("system", r"^(Dev1_Term|DialogBox|Menu_|Option_|Com_|Pause_|SaveLoad|SaveArea|KeyBindings|PC_|Dev_Com|Inventory_|Map_|CharaName)"),
    ("guide", r"^(Tutorial|TipsCommon|TipsGameover|TispSummary|Ob_|ActivityTask|Telop|CSTelop|ScenarioJump|exc_)"),
    ("item", r"^(Item_|bo\d|Tr\d|PowerUp)"),
    ("file", r"^File_"),
]


def speakers():
    names = {}
    for p in glob.glob(os.path.join(WORK, "msg", "*.msg")):
        m = re9_msg.Msg(open(p, "rb").read())
        en = m.langs.index(re9_msg.ENGLISH)
        for e in m.entries:
            if e.name.startswith("CharaName_") and e.text[en]:
                names[e.name[10:]] = e.text[en]
    return names


def category(first):
    for name, pattern in ORDER:
        if re.match(pattern, first):
            return name
    return "dialogue"


def extract():
    names = speakers()
    rows = []
    for p in sorted(glob.glob(os.path.join(WORK, "msg", "*.msg"))):
        m = re9_msg.Msg(open(p, "rb").read())
        if not m.entries:
            continue
        first = next((e.name for e in m.entries if e.name), "")
        if first.startswith(SKIP_FILES):
            continue
        en = m.langs.index(re9_msg.ENGLISH)
        cat = category(first)
        for n, e in enumerate(m.entries):
            text = e.text[en]
            if not text.strip() or not LETTERS.search(TAG.sub("", text)) or "#Rejected#" in text:
                continue
            sp = SPEAKER.search(e.name)
            spk = names.get(sp.group(1), sp.group(1)) if sp else "ui"
            rows.append((ORDER_RANK[cat], os.path.basename(p)[:16], n, e.name, spk, text, cat))
    rows.sort()
    uniq, seen = [], {}
    for _rank, f, n, name, spk, text, cat in rows:
        key = (text, spk)
        if key in seen:
            uniq[seen[key]]["ctx"].append("%s#%s" % (f, name))
            continue
        seen[key] = len(uniq)
        uniq.append({"i": len(uniq), "en": text, "spk": spk, "cat": cat, "ctx": ["%s#%s" % (f, name)]})
    json.dump(uniq, open(EN, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("unique strings", len(uniq), dict(collections.Counter(u["cat"] for u in uniq)),
          "words", sum(len(u["en"].split()) for u in uniq))


ORDER_RANK = {name: i for i, (name, _p) in enumerate(ORDER + [("dialogue", "")])}


def load():
    en = json.load(open(EN, encoding="utf-8"))
    vi = json.load(open(VI, encoding="utf-8")) if os.path.exists(VI) else {}
    return en, vi


def esc(t):
    return t.replace("\r\n", "\\n").replace("\n", "\\n")


def unesc(t):
    return t.replace("\\n", "\r\n")


def scene(ctx):
    f, name = ctx.split("#", 1)
    return re.sub(r"_\d{4}(_(ch|ex)\d{4}|_dummy)?$", "", name) if "_c" in name or "Ss_" in name else f


def tags(t):
    """Markup that must survive translation. The wording inside <PLURAL n "one" "many">
    is text to translate, so only its number is compared."""
    return sorted(TAG.findall(re.sub(r'<PLURAL (\{\d+\})[^<>]*>', r"<PLURAL \1>", t)))


def check(en, vi):
    p = []
    if tags(en) != tags(vi):
        p.append("tags differ")
    if en.count("\n") != vi.count("\n"):
        p.append("newlines %d != %d" % (en.count("\n"), vi.count("\n")))
    if en.count("[") != vi.count("[") or en.count("]") != vi.count("]"):
        p.append("brackets differ")
    if not vi.strip():
        p.append("empty")
    if len(vi) > max(40, len(en) * 2.4):
        p.append("very long (%d vs %d)" % (len(vi), len(en)))
    return p


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    if cmd == "extract":
        return extract()
    en, vi = load()
    if cmd == "stats":
        en = [e for e in en if not not_shown(e)]
        by = collections.Counter(e["cat"] for e in en)
        done = collections.Counter(e["cat"] for e in en if str(e["i"]) in vi)
        for c in by:
            print("%-9s %5d / %5d" % (c, done[c], by[c]))
        print("total     %5d / %5d" % (sum(done.values()), len(en)))
    elif cmd == "show":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
        last, k = None, 0
        for e in en:
            if str(e["i"]) in vi or not_shown(e):
                continue
            s = e["cat"] + " " + scene(e["ctx"][0])
            if s != last:
                print("## " + s)
                last = s
            spk = "" if e["spk"] == "ui" else e["spk"] + ": "
            print("%d\t%s%s" % (e["i"], spk, esc(e["en"])))
            k += 1
            if k >= n:
                break
    elif cmd == "show-range":
        a, b = int(sys.argv[2]), int(sys.argv[3])
        for e in en[a:b]:
            print("%d\t%s\t%s\t%s" % (e["i"], e["spk"], esc(e["en"]), esc(vi.get(str(e["i"]), ""))))
    elif cmd == "ingest":
        added = bad = 0
        by = {e["i"]: e["en"] for e in en}
        for ln in open(sys.argv[2], encoding="utf-8-sig"):
            ln = ln.rstrip("\r\n")
            if not ln.strip() or ln.startswith("#"):
                continue
            idx, _, txt = ln.partition("\t")
            if not idx.isdigit() or int(idx) not in by:
                print("BAD LINE:", ln[:80])
                bad += 1
                continue
            t = unesc(txt)
            probs = check(by[int(idx)], t)
            if probs:
                print("PROBLEM", idx, probs, "|", esc(by[int(idx)])[:70], "=>", esc(t)[:70])
                bad += 1
                continue
            vi[idx] = t
            added += 1
        json.dump(vi, open(VI, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print("added", added, "problems", bad, "total now", len(vi))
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
        # the app's table (term, english, vietnamese): what players see, grouped by kind
        import csv
        groups = {"system": "Hệ thống", "guide": "Hướng dẫn", "item": "Vật phẩm", "file": "Tài liệu",
                  "dialogue": "Hội thoại"}
        with open(sys.argv[2], "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(("term", "english", "vietnamese"))
            for e in en:
                if not not_shown(e):
                    w.writerow(("%s/%s" % (groups[e["cat"]], e["ctx"][0]), e["en"], vi.get(str(e["i"]), "")))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
