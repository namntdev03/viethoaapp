import os, struct, sys, bisect
sys.path.insert(0, r"D:\viethoagame\tools")
from ds2_entries import toc, printable, G  # noqa

def locate(dat, needle):
    p = os.path.join(G, dat)
    ents = toc(p)
    by_off = sorted((o, s, h, i) for i, (o, s, h) in enumerate(ents))
    offs = [e[0] for e in by_off]
    with open(p, "rb") as f:
        pos, chunk, base = 0, 16 * 1024 * 1024, 0
        found = None
        while True:
            f.seek(base)
            blob = f.read(chunk + 256)
            if not blob:
                break
            k = blob.find(needle)
            if k >= 0:
                found = base + k
                break
            base += chunk
            if base > 700 * 1024 * 1024:
                break
    if found is None:
        print(dat, "needle not found in first 700MB"); return
    j = bisect.bisect_right(offs, found) - 1
    o, s, h, i = by_off[j]
    print(f"{dat}: '{needle.decode()}' at file offset {found:#x} -> TOC entry #{i} off={o:#x} size={s} hash={h:08x} inside={o <= found < o + s}")
    with open(p, "rb") as f:
        f.seek(o); d = f.read(0x60)
    print("  entry header:", d[:0x20].hex(" "))
    return p, o, s, found

for dat in ("DS2DAT0.DAT", "DS2DAT1.DAT"):
    locate(dat, b"shared\\subtitles\\audio_log_01_01.tox.win")
    locate(dat, b"ntsc_en_fr")
