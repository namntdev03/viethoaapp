"""Batch helper for translating Under The Waves (same workflow as grounded_tr.py / pc_tr.py).

  show [N]         next N untranslated strings as  idx<TAB>text  grouped by scene; subtitle lines show the speaker
  show-range A B   strings A..B-1 with their current translation
  ingest FILE      read  idx<TAB>vietnamese  lines (\\n for line breaks), validate, merge into uniq_vi.json
  stats | qa
"""
import json
import os
import re
import sys

WORK = r"D:\viethoagame\work\utw"
EN = WORK + r"\uniq_en.json"
VI = WORK + r"\uniq_vi.json"
SKIP_RE = re.compile(r"^[\W\d_]*$")
# sung lyrics and recited verse that stay in the original English (they match the English voice track)
KEEP = {3924, 3926, 4054, 4744}


def load():
    en = json.load(open(EN, encoding="utf-8"))
    vi = json.load(open(VI, encoding="utf-8")) if os.path.exists(VI) else {}
    return en, vi


def esc(t):
    return t.replace("\r", "\\r").replace("\n", "\\n")


def unesc(t):
    return t.replace("\\r", "\r").replace("\\n", "\n")


def needs_tr(t):
    return not SKIP_RE.match(t)


def scene(ctx):
    tbl, row = ctx.split("#", 1)
    if tbl.startswith("DT_"):
        return tbl[7:-3] + " " + "_".join(row.split("_")[:2])
    return re.sub(r"(_\d+)?_[A-Za-z]+(_(Bis|\d+|AI))?$", "", row)


def check(en, vi):
    p = []
    if en.count("\n") != vi.count("\n"):
        p.append("newlines %d != %d" % (en.count("\n"), vi.count("\n")))
    if en.count("[") != vi.count("[") or en.count("]") != vi.count("]"):
        p.append("brackets differ")
    if en.count("|") != vi.count("|"):
        p.append("subtitle break '|' %d != %d" % (en.count("|"), vi.count("|")))
    if not vi.strip():
        p.append("empty")
    if len(vi) > max(40, len(en) * 2.4):
        p.append("very long (%d vs %d)" % (len(vi), len(en)))
    return p


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    en, vi = load()
    todo = [e for e in en if needs_tr(e["en"]) and e["i"] not in KEEP]
    if cmd == "stats":
        done = sum(1 for e in todo if str(e["i"]) in vi)
        print("strings", len(en), "need translation", len(todo), "done", done, "left", len(todo) - done)
    elif cmd == "show":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 400
        last, k = None, 0
        for e in todo:
            if str(e["i"]) in vi:
                continue
            s = scene(e["ctx"])
            if s != last:
                print("## " + s)
                last = s
            spk = "" if e["spk"] == "ui" else e["spk"][:3] + ": "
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
            ln = ln.rstrip("\n").rstrip("\r")
            if not ln.strip() or ln.startswith("#"):
                continue
            idx, _, txt = ln.partition("\t")
            if not idx.isdigit() or int(idx) not in by:
                print("BAD LINE:", ln[:80]); bad += 1; continue
            t = unesc(txt)
            probs = check(by[int(idx)], t)
            if probs:
                print("PROBLEM", idx, probs, "|", esc(by[int(idx)])[:70], "=>", esc(t)[:70]); bad += 1
                continue
            vi[idx] = t
            added += 1
        json.dump(vi, open(VI, "w", encoding="utf-8"), ensure_ascii=False)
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


if __name__ == "__main__":
    main()
