import os, struct, collections, zlib
G = r"D:\Steam\steamapps\common\Dead Space 2"

def toc(path):
    with open(path, "rb") as f:
        head = f.read(16)
        count = struct.unpack(">I", head[8:12])[0]
        hdr = struct.unpack(">I", head[12:16])[0]
        raw = f.read(hdr)
    return [struct.unpack(">III", raw[i * 12:(i + 1) * 12]) for i in range(count)]

def printable(b):
    return "".join(chr(x) if 32 <= x < 127 else "." for x in b)

p = os.path.join(G, "DS2DAT0.DAT")
ents = toc(p)
magics = collections.Counter()
with open(p, "rb") as f:
    for i, (off, size, h) in enumerate(ents):
        f.seek(off)
        d = f.read(16)
        magics[d[:4].hex()] += 1
        if i < 12:
            print(f"[{i}] off={off:#x} size={size:>9} hash={h:08x}  first16={d.hex(' ')}  |{printable(d)}|")
print("\nmost common first-4-bytes of entry data:")
for m, c in magics.most_common(12):
    print(f"  {m}  x{c}")
