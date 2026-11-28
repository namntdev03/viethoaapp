import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import slo3
fa = slo3.files(open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read())
rp = sorted((len(f["data"]), f["path"]) for f in fa if any(k == "rpak" for k, _ in f["segs"]))
raw = sorted((len(f["data"]), f["path"]) for f in fa if all(k == "raw" for k, _ in f["segs"]))
print("compressed files (size):", [s for s, _ in rp])
print("largest raw files:", raw[-6:])
