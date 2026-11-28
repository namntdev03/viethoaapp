import os, re, struct, sys
G = r"D:\Steam\steamapps\common\Dead Space 2"
def hexdump(b, n=128):
    for i in range(0, min(len(b), n), 16):
        c = b[i:i+16]
        print(f"  {i:06x}  {c.hex(' '):<48}  " + "".join(chr(x) if 32 <= x < 127 else "." for x in c))

for name in sorted(f for f in os.listdir(G) if f.upper().startswith("DS2DAT")):
    p = os.path.join(G, name)
    with open(p, "rb") as f:
        head = f.read(4096)
    print(name, os.path.getsize(p))
    hexdump(head, 64)

# strings in the first 8 MB of DAT0 (TOC usually sits near the start)
with open(os.path.join(G, "DS2DAT0.DAT"), "rb") as f:
    blob = f.read(8 * 1024 * 1024)
strs = [m.group().decode() for m in re.finditer(rb"[ -~]{6,120}", blob)]
print("\nstrings in first 8MB:", len(strs))
for s in strs[:60]:
    print("  ", s)
print("\nlocale-ish strings:")
seen = set()
for s in strs:
    if re.search(r"(?i)locale|language|english|french|german|subtitle|\.str\b|\.loc|text", s) and s not in seen:
        seen.add(s); print("  ", s)
        if len(seen) > 40: break
