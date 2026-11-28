"""Split the distinct English strings into translation batches (id order keeps dialogue lines together)."""
import csv, os, re, json
rows = list(csv.reader(open(r"D:\viethoagame\work\ds2_en_strings.csv", encoding="utf-8-sig")))[1:]
seen, order = {}, []
for i, e, v in rows:
    if e not in seen:
        seen[e] = i; order.append(e)
tok = re.compile(r"\[[^\]]*\]|\{[^}]*\}|%[0-9.]*[sdif]|\\n|<[^>]+>")
todo, skip = [], {}
for e in order:
    if not re.search(r"[A-Za-z]{2,}", tok.sub("", e)):
        skip[e] = e                        # numbers / punctuation / tokens only: nothing to translate
    else:
        todo.append(e)
os.makedirs(r"D:\viethoagame\work\ds2_tr", exist_ok=True)
json.dump({"order": order, "skip": skip, "todo": todo}, open(r"D:\viethoagame\work\ds2_tr\index.json", "w", encoding="utf-8"), ensure_ascii=False)
N = 220
for b in range(0, len(todo), N):
    with open(rf"D:\viethoagame\work\ds2_tr\in_{b // N + 1:02d}.txt", "w", encoding="utf-8", newline="\n") as f:
        for k, e in enumerate(todo[b:b + N]):
            f.write(f"{b + k + 1}|{e}\n")
print("distinct", len(order), "to translate", len(todo), "skipped", len(skip), "batches", -(-len(todo) // N))
