import mmap, glob, os, sys
sys.path.insert(0, r"D:\viethoagame\tools")
needles = [b"eurostileltstdbold32.inf", b"ishimura_sans_bold.inf", b"russellsquare32.inf"]
for p in sorted(glob.glob(r"D:\Steam\steamapps\common\Dead Space 2\*.DAT")):
    with open(p, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        for nd in needles:
            hits, pos = [], 0
            while True:
                i = m.find(nd, pos)
                if i < 0: break
                hits.append(i); pos = i + 1
            print(os.path.basename(p), os.path.getsize(p), nd.decode(), [hex(h) for h in hits[:8]], len(hits))
