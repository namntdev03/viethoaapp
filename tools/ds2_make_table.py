"""Build app/games/dead-space-2/strings_vi.csv (term=id, english, vietnamese) from the translation batches."""
import csv, glob, json, sys
W = r"D:\viethoagame\work"
idx = json.load(open(W + r"\ds2_tr\index.json", encoding="utf-8"))
todo, skip = idx["todo"], idx["skip"]
vi = dict(skip)
for fp in sorted(glob.glob(W + r"\ds2_tr\out_*.txt")):
    for ln in open(fp, encoding="utf-8").read().split("\n"):
        if ln.strip():
            n, _, t = ln.partition("|"); vi[todo[int(n) - 1]] = t
rows = list(csv.reader(open(W + r"\ds2_en_strings.csv", encoding="utf-8-sig")))[1:]
with open(r"D:\viethoagame\app\games\dead-space-2\strings_vi.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(("term", "english", "vietnamese"))
    for i, e, _ in rows:
        if e.strip():                       # whitespace-only strings carry no text: leave them out of the statistics
            w.writerow((i, e, vi.get(e, e)))
print(len(rows), "rows")
