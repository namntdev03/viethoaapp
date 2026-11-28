"""usage: N  -> work/ds2_tr/_trNN.txt (translated lines) + 'Credits_*' key lines of in_NN.txt copied verbatim -> out_NN.txt"""
import re, sys
n = int(sys.argv[1]); d = r"D:\viethoagame\work\ds2_tr"
src = [l for l in open(rf"{d}\in_{n:02d}.txt", encoding="utf-8").read().split("\n") if l.strip()]
tr = {}
for l in open(rf"{d}\_tr{n:02d}.txt", encoding="utf-8").read().split("\n"):
    if l.strip(): k, _, v = l.partition("|"); tr[int(k)] = v
out = []
for l in src:
    k, _, e = l.partition("|"); k = int(k)
    if k in tr: out.append(f"{k}|{tr[k]}")
    elif re.fullmatch(r"Credits_\w+", e): out.append(l)
    else: print("MISSING", k, e[:60])
open(rf"{d}\out_{n:02d}.txt", "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print("wrote", len(out), "lines")
