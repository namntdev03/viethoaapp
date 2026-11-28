import struct, sys
from collections import Counter
for path in sys.argv[1:]:
    blob = open(path, "rb").read(); pos = 12; c = Counter(); ex = []
    while pos + 8 <= len(blob) and blob[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", blob, pos + 4)[0]; t = blob[pos + 8:pos + 12].decode("latin1")
        c[(t, "len%4=" + str(ln % 4), "pos%4=" + str(pos % 4))] += 1
        if t == "kapR":
            n = struct.unpack_from("<I", blob, pos + 12)[0]
            c[("kapR inner", "ln-16-n=" + str(ln - 16 - n))] += 1
        if t == "TADS" and ln % 4 == 0 and len(ex) < 3 and ln < 200 and ln > 12:
            ex.append((pos, ln, blob[pos + 12:pos + ln][-6:].hex()))
        pos += ln
    print(path); [print("  ", k, v) for k, v in sorted(c.items(), key=str)]
    print("  FILL at", hex(pos), blob[pos:pos + 4], "| samples (pos,len,last bytes):", ex)
