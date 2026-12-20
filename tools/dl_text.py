"""Doc/ghi tep chu *_texts_*.bin cua Dying Light 1.
Dinh dang: u32 version(1), u32 count, roi count muc: u16 len + khoa ASCII, u16 len + chu UTF-16LE."""
import struct

def read_bin(data):
    ver, n = struct.unpack_from('<II', data, 0)
    p = 8; out = []
    for _ in range(n):
        kl, = struct.unpack_from('<H', data, p); p += 2
        k = data[p:p + kl].decode('latin1'); p += kl
        tl, = struct.unpack_from('<H', data, p); p += 2
        t = data[p:p + tl * 2].decode('utf-16le'); p += tl * 2
        out.append((k, t))
    assert p == len(data), (p, len(data))
    return ver, out

def write_bin(entries, ver=1):
    b = bytearray(struct.pack('<II', ver, len(entries)))
    for k, t in entries:
        kb = k.encode('latin1'); tb = t.encode('utf-16le')
        assert len(tb) // 2 < 65536
        b += struct.pack('<H', len(kb)) + kb + struct.pack('<H', len(tb) // 2) + tb
    return bytes(b)
