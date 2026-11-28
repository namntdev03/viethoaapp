import sys, collections
sys.path.insert(0, r"D:\viethoagame\tools")
import slo3
blob = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
fs = slo3.files(blob)
tot = sum(len(f["data"]) for f in fs)
by = collections.Counter(); cnt = collections.Counter()
for f in fs:
    by[f["type"]] += len(f["data"]); cnt[f["type"]] += 1
print("files:", len(fs), "decoded total:", tot, f"({tot/1048576:.2f} MB)")
for t, n in by.most_common(): print(f"  {t:8s} files={cnt[t]:4d} bytes={n:>9}")
print("room in DAT0 below 2 GiB: ", 0x7FFFFFFF - 0x7FDB0560)
print("sizes of the .tox.win files (sample):", sorted({len(f['data']) for f in fs if f['type'].startswith('tox')})[:10])
