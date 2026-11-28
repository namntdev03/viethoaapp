import csv, re, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import refpack
b = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
first = refpack.decompress(b[b.find(b"\x10\xfb"):0x20000][:0x1ff64 + 0x9c - 0x9c])  # stream length given by the Rpak header
tail_len = struct.unpack_from("<I", b, 0x20004)[0]
second = b[0x2000c:0x2000c + (0x58042 - len(first))]
lh2 = first + second
print("assembled LCH2:", len(lh2), "expected", 0x58042, "ok:", len(lh2) == 0x58042)
N = struct.unpack_from("<I", lh2, 0x10)[0]
ids = struct.unpack_from(f"<{N}I", lh2, 0x20)
offs = struct.unpack_from(f"<{N}I", lh2, 0x20 + 4 * N)
bad = 0
rows = []
for i, o in zip(ids, offs):
    e = lh2.index(b"\x00", o)
    try:
        t = lh2[o:e].decode("utf-8")
    except UnicodeDecodeError:
        bad += 1; t = lh2[o:e].decode("utf-8", "replace")
    rows.append((f"{i:08x}", t))
print("strings:", len(rows), "| undecodable:", bad, "| distinct texts:", len({t for _, t in rows}), "| total chars:", sum(len(t) for _, t in rows))
with open(r"D:\viethoagame\work\ds2_en_strings.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["id", "english", "vietnamese"])
    for i, t in rows: w.writerow([i, t, ""])
open(r"D:\viethoagame\work\ds2_lh2_en_full.bin", "wb").write(lh2)
tok = {"\\n literal": sum("\\n" in t for _, t in rows), "<...> tags": sum(bool(re.search(r"<[^>]+>", t)) for _, t in rows),
       "%s/%d": sum(bool(re.search(r"%[sd0-9]", t)) for _, t in rows), "{...}": sum("{" in t for _, t in rows),
       "[...]": sum("[" in t for _, t in rows), "non-ASCII": sum(any(ord(c) > 127 for c in t) for _, t in rows),
       "ALL CAPS": sum(t.isupper() for _, t in rows)}
print("patterns:", tok)
import random
random.seed(3)
for i, t in random.sample(rows, 14): print("  ", i, repr(t[:100]))
nonascii = sorted({c for _, t in rows for c in t if ord(c) > 127})
print("non-ASCII chars used:", "".join(nonascii))
