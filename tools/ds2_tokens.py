import csv, re, collections
rows = list(csv.reader(open(r"D:\viethoagame\work\ds2_en_strings.csv", encoding="utf-8-sig")))[1:]
en = {}
for i, e, v in rows: en.setdefault(e, []).append(i)
print("rows", len(rows), "distinct", len(en))
pat = re.compile(r"\[[^\]]*\]|\{[^}]*\}|%[0-9.]*[sdif]|\\n|<[^>]+>|\$\w+")
c = collections.Counter()
for e in en:
    for m in pat.findall(e): c[m] += 1
for k, v in c.most_common(60): print(repr(k), v)
print("--- other odd characters:", collections.Counter(ch for e in en for ch in e if ord(ch) > 127 or ch in "<>|^~`").most_common(25))
