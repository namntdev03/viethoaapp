import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
raw = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
prefix, files = ds2lib.read_container(raw)
print(len(raw), "bytes,", len(files), "files, total decoded", sum(len(f["data"]) for f in files))
for i, f in enumerate(files):
    if "ishimura_sans_bold" in f["name"] or i < 4:
        print(i, f["name"], f["path"], f["type"], len(f["data"]))
