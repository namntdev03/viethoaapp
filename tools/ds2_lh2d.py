import struct, sys, collections
raw = open(r"D:\viethoagame\work\ds2_lh2_en.bin", "rb").read()
N = struct.unpack_from("<I", raw, 0x10)[0]
ids = list(struct.unpack_from(f"<{N}I", raw, 0x20))
offs = list(struct.unpack_from(f"<{N}I", raw, 0x20 + 4 * N))
pool_start = 0x20 + 8 * N
pool = raw[pool_start:]
print("N", N, "pool_start", hex(pool_start), "pool_len", len(pool), "ids ascending:", all(a < b for a, b in zip(ids, ids[1:])))
print("first ids", [hex(x) for x in ids[:4]], "last ids", [hex(x) for x in ids[-3:]])
print("first offs", offs[:8], "last offs", offs[-4:], "min", min(offs), "max", max(offs))
print("header words:", [hex(x) for x in struct.unpack_from("<8I", raw, 0)])
# find X such that offs - X are string starts
starts = {0} | {i + 1 for i, c in enumerate(pool) if c == 0 and i + 1 < len(pool)}
best = None
for X in (min(offs), min(offs) - 1, 0x57fbe - 0, 0):
    ok = sum(1 for o in offs if (o - X) in starts)
    print(f"  X={X:#x}: {ok}/{N} offsets land on a string start")
    if best is None or ok > best[1]: best = (X, ok)
X = best[0]
def s(o):
    p = o - X
    e = pool.index(b"\x00", p)
    return pool[p:e].decode("utf-8")
for i in (0, 1, 2, 3, 100, 1000, 5000, N - 1):
    print(f"  id={ids[i]:#010x} off={offs[i]} -> {s(offs[i])[:90]!r}")
print("distinct offsets:", len(set(offs)), "| strings in pool:", pool.count(b"\x00"))
