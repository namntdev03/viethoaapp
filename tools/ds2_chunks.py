"""Compare chunk/segment structure of two 3slo containers. usage: a.bin b.bin"""
import struct, sys
from collections import Counter
sys.path.insert(0, r"D:\viethoagame\tools")
import slo3

def seq(blob):
    pos, out = 12, []
    while pos + 8 <= len(blob):
        tag = blob[pos:pos + 4]; ln = struct.unpack_from("<I", blob, pos + 4)[0]
        if tag == b"LLIF": out.append((pos, "FILL", ln)); break
        if tag != b"COHS": out.append((pos, "??" + repr(tag), ln)); break
        out.append((pos, blob[pos + 8:pos + 12].decode("latin1"), ln)); pos += ln
    return out

a, b = (open(p, "rb").read() for p in sys.argv[1:3])
for name, blob in (("A", a), ("B", b)):
    s = seq(blob)
    print(name, "len", len(blob), "chunks", len(s), Counter(c[1] for c in s), "last:", s[-2:])
fa, fb = slo3.files(a), slo3.files(b)
print("files", len(fa), len(fb))
diff = 0
for x, y in zip(fa, fb):
    sa = [(k, len(d)) for k, d in x["segs"]]; sb = [(k, len(d)) for k, d in y["segs"]]
    if sa != sb or x["size"] != y["size"]:
        diff += 1
        if diff <= 8: print("DIFF", x["path"], x["size"], y["size"], "| A", sa[:6], len(sa), "| B", sb[:6], len(sb))
print("files with different segmentation:", diff)
# how are segments of the original organised?
c = Counter();
for x in fa:
    c[tuple(k for k, _ in x["segs"])] += 1
print("A seg kinds per file:", c.most_common(6))
c = Counter()
for x in fb:
    c[tuple(k for k, _ in x["segs"])] += 1
print("B seg kinds per file:", c.most_common(6))
