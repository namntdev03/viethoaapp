"""Test D: B2 pipeline + ONE changed string ('single player' -> ASCII test text)."""
import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, lh2
raw = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
prefix, files = ds2lib.read_container(raw)
doc = lh2.parse(files[0]["data"])
idx = doc["ids"].index(0x3f9a2a69)
assert doc["texts"][idx] == "single player"
files[0]["data"] = lh2.patch(files[0]["data"], doc, {idx: "solo play test"})
container = ds2lib.build_container(prefix, files)
p2, f2 = ds2lib.read_container(container)
d2 = lh2.parse(f2[0]["data"])
assert d2["texts"][idx] == "solo play test"
assert all(a == b for i, (a, b) in enumerate(zip(doc["texts"], d2["texts"])) if i != idx)
open(r"D:\viethoagame\work\ds2_d_container.bin", "wb").write(container)
print("container D:", len(container), "bytes")
