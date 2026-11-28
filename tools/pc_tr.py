"""Batch helper for translating The Planet Crafter's strings (same workflow as grounded_tr.py).

  show [N]         next N untranslated strings as  idx<TAB>text  (grouped by key prefix; \\n escaped)
  show-range A B   strings A..B-1 with their current translation
  ingest FILE      read  idx<TAB>vietnamese  lines, validate, merge into uniq_vi.json
  stats | qa
"""
import json
import os
import re
import sys

WORK = r"D:\viethoagame\work\planet"
EN = WORK + r"\uniq_en.json"
VI = WORK + r"\uniq_vi.json"

TOKEN_RE = re.compile(r"</?(?:br|b|i|color[^>]*|size[^>]*)/?>|\{[^}]*\}|\\n")
SKIP_RE = re.compile(r"^[\W\d_]*$")


def load():
    en = json.load(open(EN, encoding="utf-8"))
    vi = json.load(open(VI, encoding="utf-8")) if os.path.exists(VI) else {}
    return en, vi


def esc(t):
    return t.replace("\r", "\\r").replace("\n", "\\n")


def unesc(t):
    return t.replace("\\r", "\r").replace("\\n", "\n") if "\\n" in t and False else t


def needs_tr(t):
    return not SKIP_RE.match(t)


def group(ctx):
    p = ctx.split("_")
    return "_".join(p[:2]) if p[0] in ("GROUP", "UI", "Message") and len(p) > 1 else p[0]


def check(en, vi):
    p = []
    a, b = sorted(TOKEN_RE.findall(en)), sorted(TOKEN_RE.findall(vi))
    if a != b:
        p.append("tokens %s != %s" % (a, b))
    if "*" in vi or "\n" in vi or "\r" in vi:
        p.append("forbidden char (* or newline)")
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
        last, k = None, 0
        for e in en:
            if str(e["i"]) in vi or not needs_tr(e["en"]):
                continue
            g = group(e["ctx"])
            if g != last:
                print("## " + g)
                last = g
            print("%d\t%s" % (e["i"], esc(e["en"])))
            k += 1
            if k >= n:
                break
    elif cmd == "show-range":
        a, b = int(sys.argv[2]), int(sys.argv[3])
        for e in en[a:b]:
            print("%d\t%s\t%s\t%s" % (e["i"], e["ctx"], esc(e["en"]), esc(vi.get(str(e["i"]), ""))))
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
            probs = check(by[int(idx)], txt)
            if probs:
                print("PROBLEM", idx, probs, "|", esc(by[int(idx)])[:70], "=>", txt[:70]); bad += 1
                continue
            vi[idx] = txt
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
                print(i, probs, "|", esc(by[int(i)])[:60], "=>", t[:60])
        print("problems", n, "of", len(vi))


if __name__ == "__main__":
    main()
