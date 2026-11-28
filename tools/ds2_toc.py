import os, struct, sys, collections
G = r"D:\Steam\steamapps\common\Dead Space 2"
for name in ("DS2DAT0.DAT", "DS2DAT1.DAT", "DS2DAT6.DAT"):
    p = os.path.join(G, name)
    size = os.path.getsize(p)
    with open(p, "rb") as f:
        head = f.read(16)
        total_le = struct.unpack("<I", head[4:8])[0]
        count = struct.unpack(">I", head[8:12])[0]
        hdr = struct.unpack(">I", head[12:16])[0]
        print(f"\n== {name}: file={size} header.size(LE)={total_le} match={total_le == size} count(BE)={count} hdr(BE)={hdr} hdr/count={hdr / count:.3f}")
        f.seek(16)
        raw = f.read(hdr)
    ents = [struct.unpack(">III", raw[i * 12:(i + 1) * 12]) for i in range(count)]
    for i, e in enumerate(ents[:8]):
        print(f"  [{i}] A={e[0]:08x} B={e[1]:08x} C={e[2]:08x}   B={e[1]:>10} C={e[2]:>10}")
    for k, label in enumerate("ABC"):
        vals = [e[k] for e in ents]
        mono = sum(1 for a, b in zip(vals, vals[1:]) if b >= a)
        inb = sum(1 for v in vals if v <= size)
        al16 = sum(1 for v in vals if v % 16 == 0)
        print(f"  field {label}: monotonic-ascending pairs {mono}/{len(vals)-1}, <=filesize {inb}/{len(vals)}, multiple-of-16 {al16}, unique {len(set(vals))}, max {max(vals):#x}")
    tail = raw[count * 12:]
    print("  bytes after entries inside header:", tail.hex(" ") if tail else "(none)")
