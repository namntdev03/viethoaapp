import re, struct, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import refpack
b = open(r"D:\viethoagame\work\ds2_entry1796.bin", "rb").read()
print("tags:", [(hex(m.start()), m.group().decode()) for m in re.finditer(rb"kapR|COHS|RDHS|TADS|DNE.|TOB.", b)])
print("refpack headers (10 fb / 11 fb / 90 fb / 91 fb):", [hex(m.start()) for m in re.finditer(rb"[\x10\x11\x90\x91]\xfb", b)][:20])
# walk chunks from 0x0c: tag(4) len(4) payload
pos = 0x0c
chunks = []
while pos + 8 <= len(b):
    tag = b[pos:pos + 4]; ln = struct.unpack_from("<I", b, pos + 4)[0]
    if not re.fullmatch(rb"[A-Za-z]{4}", tag): break
    chunks.append((pos, tag.decode(), ln))
    pos += 8 + (ln - 8 if tag == b"COHS" and False else 0)
    break
print("first chunk:", chunks)
# decompress every refpack stream found after a 'kapR' tag
parts = []
for m in re.finditer(rb"kapR", b):
    p = m.end()
    ln = struct.unpack_from("<I", b, p)[0]
    stream = b[p + 4:p + 4 + ln]
    print(f"Rpak at {m.start():#x}: payload len {ln:#x}, stream head {stream[:6].hex(' ')}")
    try:
        d = refpack.decompress(stream); parts.append(d); print("   decoded", len(d))
    except Exception as e:
        print("   decode failed:", e)
print("total decoded:", sum(map(len, parts)))
