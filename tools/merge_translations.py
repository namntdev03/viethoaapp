import csv, re, sys

WORK = r"D:\viethoagame\work"
rows = list(csv.DictReader(open(WORK + r"\strings_en.csv", encoding="utf-8-sig")))

vi = {}
for ln, line in enumerate(open(WORK + r"\vi_translations.txt", encoding="utf-8"), 1):
    line = line.rstrip("\r\n")
    if not line:
        continue
    term, sep, text = line.partition("|")
    if not sep:
        print(f"line {ln}: no separator"); sys.exit(1)
    if term in vi:
        print(f"line {ln}: duplicate {term}")
    vi[term] = text

en_terms = [r["term"] for r in rows]
missing = [t for t in en_terms if t not in vi]
extra = [t for t in vi if t not in set(en_terms)]
print("english terms:", len(en_terms), "| translated:", len(vi))
print("missing:", missing)
print("extra:", extra)

TOKEN = re.compile(r"<[^>]+>|\{\d+\}|\\n|\$\d[\d,.]*|\d[\d.,]*")
problems = 0
for r in rows:
    t = r["term"]
    if t not in vi:
        continue
    en_tokens = sorted(TOKEN.findall(r["english"]))
    vi_tokens = sorted(TOKEN.findall(vi[t]))
    # numbers may legitimately change format (10,000 -> 10.000); compare only tags/placeholders/escapes
    f = lambda toks: sorted(x for x in toks if x.startswith(("<", "{", "\\")))
    if f(en_tokens) != f(vi_tokens):
        problems += 1
        print("TAG MISMATCH", t, f(en_tokens), f(vi_tokens))
    if not vi[t].strip():
        problems += 1
        print("EMPTY", t)
print("problems:", problems)

with open(WORK + r"\strings_vi.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["term", "english", "vietnamese"])
    for r in rows:
        w.writerow([r["term"], r["english"], vi.get(r["term"], "")])
print("wrote strings_vi.csv")

# length ratio report: Vietnamese much longer than English may overflow UI
worst = sorted(((len(vi[r["term"]]) / max(1, len(r["english"])), r["term"], r["english"], vi[r["term"]])
                for r in rows if r["term"] in vi and len(r["english"]) <= 20), reverse=True)[:12]
print("short labels that grew most (overflow risk):")
for ratio, t, e, v in worst:
    print(f"  x{ratio:.1f} {t}: {e!r} -> {v!r}")
