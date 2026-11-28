"""Validate translation batches: every line present, special tokens preserved. usage: [batch numbers...] (default: all out_*.txt)"""
import glob, json, os, re, sys, collections
idx = json.load(open(r"D:\viethoagame\work\ds2_tr\index.json", encoding="utf-8"))
todo = idx["todo"]
tok = re.compile(r"\[[^\]]*\]|\{[^}]*\}|%[0-9.]*[sdif]|%\d|\\n|<[^>]+>")
bad = 0; done = 0; bn = collections.Counter()
files = sorted(glob.glob(r"D:\viethoagame\work\ds2_tr\out_*.txt"))
for fp in files:
    lines = open(fp, encoding="utf-8").read().split("\n")
    seen = set()
    for ln in lines:
        if not ln.strip(): continue
        n, _, vi = ln.partition("|")
        try: n = int(n)
        except ValueError: print(os.path.basename(fp), "bad line:", ln[:60]); bad += 1; continue
        if n in seen: print(os.path.basename(fp), "duplicate", n); bad += 1
        seen.add(n)
        en = todo[n - 1]
        if n not in (1635,) and collections.Counter(tok.findall(en)) != collections.Counter(tok.findall(vi)):   # 1635: prose inside [ ] is translated on purpose
            print(f"{os.path.basename(fp)} #{n} TOKENS differ\n   EN: {en[:150]}\n   VI: {vi[:150]}"); bad += 1
        if re.search(r"[\u4e00-\u9fff]", vi) or "�" in vi: print(f"{os.path.basename(fp)} #{n} weird chars: {vi[:80]}"); bad += 1
        done += 1
    # coverage of this batch's range
    b = int(re.search(r"out_(\d+)", fp).group(1)); lo, hi = (b - 1) * 220 + 1, min(b * 220, len(todo))
    miss = [k for k in range(lo, hi + 1) if k not in seen]
    if miss: print(os.path.basename(fp), "MISSING", len(miss), miss[:10]); bad += 1
print(f"translated {done}/{len(todo)} | problems {bad}")
