import os, sys, zlib, lzma, bz2, math, collections
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa
try:
    import lz4.frame, lz4.block
except Exception:
    lz4 = None
try:
    import brotli
except Exception:
    brotli = None

p = os.path.join(G, "DS2DAT0.DAT")
ents = toc(p)

def entropy(b):
    if not b: return 0
    c = collections.Counter(b); n = len(b)
    return -sum(v / n * math.log2(v / n) for v in c.values())

def printable_ratio(b):
    return sum(1 for x in b[:4000] if 32 <= x < 127 or x in (9, 10, 13)) / max(1, len(b[:4000]))

def try_all(data, start):
    out = []
    d = data[start:]
    for name, fn in (("zlib", lambda x: zlib.decompress(x)), ("zlib-raw", lambda x: zlib.decompressobj(-15).decompress(x)),
                     ("gzip", lambda x: zlib.decompress(x, 31)), ("lzma-xz", lambda x: lzma.decompress(x)),
                     ("lzma-alone", lambda x: lzma.decompress(x, format=lzma.FORMAT_ALONE)),
                     ("bz2", lambda x: bz2.decompress(x))):
        try:
            r = fn(d)
            if len(r) > 16: out.append((name, len(r), printable_ratio(r)))
        except Exception:
            pass
    if lz4:
        try:
            r = lz4.frame.decompress(d)
            if len(r) > 16: out.append(("lz4-frame", len(r), printable_ratio(r)))
        except Exception:
            pass
    if brotli:
        try:
            r = brotli.decompress(d)
            if len(r) > 16: out.append(("brotli", len(r), printable_ratio(r)))
        except Exception:
            pass
    return out

ok = collections.Counter(); samples = []
ent_stats = []
with open(p, "rb") as f:
    for i, (off, size, h) in enumerate(ents[:400]):
        f.seek(off); data = f.read(min(size, 300000))
        if data[:4] == b"3slo": continue
        ent_stats.append((i, size, round(entropy(data[0x40:0x40 + 4096]), 2)))
        for start in (0, 0x20, 0x21, 0x22, 0x24, 0x28, 0x2c, 0x30, 0x40):
            for hit in try_all(data, start):
                ok[(hit[0], start)] += 1
                if len(samples) < 6: samples.append((i, start, hit))
print("decoder hits (decoder,start-offset):", dict(ok) if ok else "none")
print("samples:", samples)
es = [e[2] for e in ent_stats]
print("entropy (bits/byte) of bytes at +0x40: min %.2f median %.2f max %.2f" % (min(es), sorted(es)[len(es)//2], max(es)))
