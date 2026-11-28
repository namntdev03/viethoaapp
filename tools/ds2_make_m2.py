"""Build the milestone-2 container: English lh2 with ONE changed menu string ('single player' -> ASCII test text)."""
import sys, hashlib
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, lh2
raw = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
prefix, files = ds2lib.read_container(raw)
f = files[0]
doc = lh2.parse(f["data"])
assert lh2.patch(f["data"], doc, {}) [:4] == b"LCH2"
# identity patch must keep every byte except the total-size field (unchanged value here)
assert lh2.patch(f["data"], doc, {}) == f["data"], "identity patch changed bytes"
idx = doc["ids"].index(0x3f9a2a69)
assert doc["texts"][idx] == "single player"
new_data = lh2.patch(f["data"], doc, {idx: "solo play test"})
d2 = lh2.parse(new_data)
assert d2["texts"][idx] == "solo play test" and all(a == b for i, (a, b) in enumerate(zip(doc["texts"], d2["texts"])) if i != idx)
files[0]["data"] = new_data
container = ds2lib.build_container(prefix, files)
p2, f2 = ds2lib.read_container(container)
assert f2[0]["data"] == new_data
open(r"D:\viethoagame\work\ds2_m2_container.bin", "wb").write(container)
print("ok: container", len(container), "bytes; lh2", len(new_data), "bytes; changed entry", idx)
print("md5", hashlib.md5(container).hexdigest())
