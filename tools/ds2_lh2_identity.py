import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, lh2
raw = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
prefix, files = ds2lib.read_container(raw)
f = files[0]
print("container file:", f["path"], "decoded", len(f["data"]))
doc = lh2.parse(f["data"])
print("strings:", len(doc["texts"]), "| total field:", doc["total"], "| actual:", len(f["data"]))
same = lh2.build(doc) == f["data"]
print("identity rebuild equals original bytes:", same)
if not same:
    b = lh2.build(doc); o = f["data"]
    k = next((i for i in range(min(len(b), len(o))) if b[i] != o[i]), None)
    print("lengths", len(b), len(o), "first difference at", k)
    # look for strings not covered by the offsets table
    covered = {doc['offs'][i] for i in range(len(doc['offs']))}
    print("pool bytes after last referenced string:", len(o) - (max(doc['offs']) + len(doc['texts'][doc['offs'].index(max(doc['offs']))].encode()) + 1))
for i, t in enumerate(doc["texts"]):
    if "single player" in t.lower() or t.strip().lower() == "multiplayer":
        print("  menu-like:", hex(doc["ids"][i]), repr(t))
