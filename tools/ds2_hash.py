import os, re, struct, sys, zlib, itertools
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, G  # noqa

allh = set()
for n in sorted(f for f in os.listdir(G) if f.upper().startswith("DS2DAT")):
    for (o, s, h) in toc(os.path.join(G, n)):
        allh.add(h)
blob = open(r"D:\viethoagame\work\ds2_entry618.bin", "rb").read()
strings = sorted({m.group()[:-1].decode("latin1") for m in re.finditer(rb"[ -~]{3,200}\x00", blob)})
paths = [s for s in strings if "\\" in s or "." in s]
print("strings:", len(strings), "path-like:", len(paths))
M = 0xFFFFFFFF

def fnv1(b):
    h = 0x811c9dc5
    for c in b: h = (h * 16777619 & M) ^ c
    return h
def fnv1a(b):
    h = 0x811c9dc5
    for c in b: h = ((h ^ c) * 16777619) & M
    return h
def djb2(b):
    h = 5381
    for c in b: h = (h * 33 + c) & M
    return h
def djb2x(b):
    h = 5381
    for c in b: h = ((h * 33) ^ c) & M
    return h
def sdbm(b):
    h = 0
    for c in b: h = (c + (h << 6) + (h << 16) - h) & M
    return h
def oaat(b):
    h = 0
    for c in b:
        h = (h + c) & M; h = (h + (h << 10)) & M; h ^= h >> 6
    h = (h + (h << 3)) & M; h ^= h >> 11; h = (h + (h << 15)) & M
    return h
def bkdr(b):
    h = 0
    for c in b: h = (h * 131 + c) & M
    return h
def rs(b):
    a, bb, h = 63689, 378551, 0
    for c in b: h = (h * a + c) & M; a = (a * bb) & M
    return h
def js(b):
    h = 1315423911
    for c in b: h ^= ((h << 5) + c + (h >> 2)) & M
    return h & M
def pjw(b):
    h = 0
    for c in b:
        h = ((h << 4) + c) & M
        g = h & 0xF0000000
        if g: h ^= g >> 24
        h &= ~g & M
    return h
def crc(b): return zlib.crc32(b) & M
def crcn(b): return (~zlib.crc32(b)) & M
def adler(b): return zlib.adler32(b) & M
def crc32_mpeg(b):
    h = 0xFFFFFFFF
    for c in b:
        h ^= c << 24
        for _ in range(8):
            h = ((h << 1) ^ 0x04C11DB7) & M if h & 0x80000000 else (h << 1) & M
    return h
def jenk_mix(b):  # Bob Jenkins lookup2 (initval 0)
    def mix(a, b_, c):
        a = (a - b_ - c) & M; a ^= c >> 13
        b_ = (b_ - c - a) & M; b_ ^= (a << 8) & M
        c = (c - a - b_) & M; c ^= b_ >> 13
        a = (a - b_ - c) & M; a ^= c >> 12
        b_ = (b_ - c - a) & M; b_ ^= (a << 16) & M
        c = (c - a - b_) & M; c ^= b_ >> 5
        a = (a - b_ - c) & M; a ^= c >> 3
        b_ = (b_ - c - a) & M; b_ ^= (a << 10) & M
        c = (c - a - b_) & M; c ^= b_ >> 15
        return a, b_, c
    n = len(b); a = b_ = 0x9e3779b9; c = 0; i = 0
    while n - i >= 12:
        a = (a + int.from_bytes(b[i:i+4], "little")) & M
        b_ = (b_ + int.from_bytes(b[i+4:i+8], "little")) & M
        c = (c + int.from_bytes(b[i+8:i+12], "little")) & M
        a, b_, c = mix(a, b_, c); i += 12
    c = (c + n) & M
    r = b[i:] + b"\0" * 12
    a = (a + int.from_bytes(r[0:4], "little")) & M
    b_ = (b_ + int.from_bytes(r[4:8], "little")) & M
    c = (c + (int.from_bytes(r[8:12], "little") << 8)) & M
    a, b_, c = mix(a, b_, c)
    return c

FUNCS = dict(fnv1=fnv1, fnv1a=fnv1a, djb2=djb2, djb2x=djb2x, sdbm=sdbm, oaat=oaat, bkdr=bkdr, rs=rs, js=js, pjw=pjw,
             crc32=crc, crc32inv=crcn, adler=adler, crc_mpeg=crc32_mpeg, jenkins2=jenk_mix)
def variants(s):
    out = {"as-is": s, "lower": s.lower(), "upper": s.upper(), "fwd": s.replace("\\", "/"), "lower-fwd": s.lower().replace("\\", "/")}
    base = s.replace("\\", "/").split("/")[-1]
    out["basename"] = base; out["basename-lower"] = base.lower()
    return out
res = {}
for s in paths:
    for vn, v in variants(s).items():
        b = v.encode("latin1")
        for fn, f in FUNCS.items():
            h = f(b)
            for tag, hh in (("", h), ("bswap", int.from_bytes(h.to_bytes(4, "little"), "big"))):
                if hh in allh:
                    res.setdefault((fn, vn, tag), []).append((s, hh))
print("\nhash-function candidates with matches in the TOC hash set:")
for k, v in sorted(res.items(), key=lambda kv: -len(kv[1]))[:12]:
    print(" ", k, len(v), v[:2])
if not res: print("  none")
