import sys, re
sys.path.insert(0, r"D:\viethoagame\tools")
import i2parse

raw = open(r"D:\viethoagame\tools\i2_482.bin", "rb").read()
doc = i2parse.parse(raw)
print("terms:", len(doc["terms"]), "parse end:", hex(doc["end"]), "total:", hex(len(raw)), "tail bytes:", len(doc["tail"]))
print("lang counts:", sorted({len(t["langs"]) for t in doc["terms"]}))
print("types:", sorted({t["type"] for t in doc["terms"]}))
print("touch non-empty:", sum(1 for t in doc["terms"] if t["touch"]))
print("roundtrip identical:", i2parse.serialize(doc) == raw)
print("tail strings:")
for m in re.finditer(rb"[\x20-\x7e]{3,}", doc["tail"]):
    print("  ", hex(m.start()), m.group().decode())
print("tail head hex:", doc["tail"][:200].hex(" "))
# a few samples + stats
tot_chars = sum(len(t["langs"][0]) for t in doc["terms"])
print("English chars total:", tot_chars)
for t in doc["terms"][:3]:
    print(t["term"], t["langs"][:2])
