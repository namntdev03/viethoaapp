import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import slo3
blob = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
fs = slo3.files(blob)
print("files parsed:", len(fs))
for f in fs:
    if "fonts" in f["path"] or f["name"].startswith(("ishimura", "eurostile", "drmercer", "russell", "buttons")):
        ok = len(f["data"]) == f["size"]
        print(f"  {f['path'] or f['name']:55s} type={f['type']:5s} size={f['size']:>8} segs={[(k, len(v)) for k, v in f['segs']]} ok={ok}")
import os
for f in fs:
    if f["path"].lower().startswith("shared\\fonts\\ishimura") or f["name"] == "ishimura_sans_bold.ffn":
        fn = r"D:\viethoagame\work\ds2_" + f["path"].replace("\\", "_").replace("shared_fonts_", "")
        open(fn, "wb").write(f["data"]); print("saved", fn, len(f["data"]))
