"""Batch helper for translating Grounded's strings.

  show [N]            print the next N untranslated strings (default 200) as  idx<TAB>text   (\\n and \\r escaped)
  show-range A B      print strings with index A..B-1 (translated or not)
  ingest FILE         read  idx<TAB>vietnamese  lines, validate, merge into uniq_vi.json
  stats               progress
  qa                  re-check every merged translation
"""
import json
import os
import re
import sys

WORK = r"D:\viethoagame\work\grounded"
EN = WORK + r"\uniq_en.json"
VI = WORK + r"\uniq_vi.json"

TOKEN_RE = re.compile(r"<(?:/|[A-Za-z])[^>\n]*>|\{[^}]*\}|%[a-zA-Z0-9.]+")   # a bare "<5 secs" is text, not a tag
SKIP_RE = re.compile(r"^[\W\d_]*$")           # nothing translatable (numbers / punctuation only)


def load():
    en = json.load(open(EN, encoding="utf-8"))
    vi = json.load(open(VI, encoding="utf-8")) if os.path.exists(VI) else {}
    return en, vi


def esc(t):
    return t.replace("\r", "\\r").replace("\n", "\\n")


def unesc(t):
    return t.replace("\\r", "\r").replace("\\n", "\n")


def needs_tr(t):
    return not SKIP_RE.match(t) and t not in ("__INVALID__",)


def check(en, vi):
    """Return a list of problems for a translation pair."""
    p = []
    a = sorted(TOKEN_RE.findall(en))
    b = sorted(TOKEN_RE.findall(vi))
    if a != b:
        p.append("tokens %s != %s" % (a, b))
    if en.count("\n") != vi.count("\n"):
        p.append("newlines %d != %d" % (en.count("\n"), vi.count("\n")))
    if en.count("\r") != vi.count("\r"):
        p.append("CR %d != %d" % (en.count("\r"), vi.count("\r")))
    if not vi.strip():
        p.append("empty")
    if len(vi) > max(40, len(en) * 2.6):
        p.append("very long (%d vs %d)" % (len(vi), len(en)))
    return p


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    en, vi = load()
    if cmd == "stats":
        todo = [e for e in en if needs_tr(e["en"])]
        done = sum(1 for e in todo if str(e["i"]) in vi)
        print("strings", len(en), "need translation", len(todo), "done", done, "left", len(todo) - done)
    elif cmd == "show":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
        last = None
        k = 0
        for e in en:
            if str(e["i"]) in vi or not needs_tr(e["en"]):
                continue
            tbl = e["ctx"].split("#")[0]
            if tbl != last:
                print("## " + tbl)
                last = tbl
            print("%d\t%s" % (e["i"], esc(e["en"])))
            k += 1
            if k >= n:
                break
    elif cmd == "show-range":
        a, b = int(sys.argv[2]), int(sys.argv[3])
        last = None
        for e in en[a:b]:
            tbl = e["ctx"].split("#")[0]
            if tbl != last:
                print("## " + tbl)
                last = tbl
            print("%d\t%s\t%s" % (e["i"], esc(e["en"]), esc(vi.get(str(e["i"]), ""))))
    elif cmd == "ingest":
        added = bad = 0
        by = {e["i"]: e["en"] for e in en}
        for ln in open(sys.argv[2], encoding="utf-8"):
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
