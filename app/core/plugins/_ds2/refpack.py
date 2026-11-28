"""EA RefPack (QFS) decoder, plus a literal-only encoder (always valid, no size savings)."""


def decompress(data):
    flags = data[0]
    if data[1] != 0xFB:
        raise ValueError("not RefPack")
    pos = 2
    big = bool(flags & 0x01)
    if flags & 0x01 and False:
        pass
    n = 4 if big else 3
    if flags & 0x80:                                   # compressed size present first
        pos += n
    ulen = int.from_bytes(data[pos:pos + n], "big")
    pos += n
    out = bytearray()
    while pos < len(data):
        c0 = data[pos]
        if c0 < 0x80:                                  # 2-byte command
            c1 = data[pos + 1]
            lit, ref = c0 & 3, ((c0 & 0x60) << 3) + c1 + 1
            cnt = ((c0 & 0x1C) >> 2) + 3
            pos += 2
        elif c0 < 0xC0:                                # 3-byte command
            c1, c2 = data[pos + 1], data[pos + 2]
            lit, ref = c1 >> 6, ((c1 & 0x3F) << 8) + c2 + 1
            cnt = (c0 & 0x3F) + 4
            pos += 3
        elif c0 < 0xE0:                                # 4-byte command
            c1, c2, c3 = data[pos + 1], data[pos + 2], data[pos + 3]
            lit = c0 & 3
            ref = ((c0 & 0x10) << 12) + (c1 << 8) + c2 + 1
            cnt = ((c0 & 0x0C) << 6) + c3 + 5
            pos += 4
        elif c0 < 0xFC:                                # literal run
            lit, cnt, ref = ((c0 & 0x1F) << 2) + 4, 0, 0
            pos += 1
        else:                                          # stop code with 0-3 trailing literals
            lit, cnt, ref = c0 & 3, 0, 0
            pos += 1
            out += data[pos:pos + lit]
            pos += lit
            break
        out += data[pos:pos + lit]
        pos += lit
        if cnt:
            start = len(out) - ref
            if start < 0:
                raise ValueError("bad back-reference")
            for _ in range(cnt):                       # byte-wise: ranges may overlap
                out.append(out[start]); start += 1
    if len(out) != ulen:
        raise ValueError(f"size mismatch: header {ulen}, decoded {len(out)}")
    return bytes(out)


def compress_literal(raw):
    """Valid RefPack stream made only of literal runs (no compression)."""
    n = len(raw)
    out = bytearray([0x10, 0xFB]) + n.to_bytes(3, "big") if n < (1 << 24) else bytearray([0x90 & 0x11 | 0x01, 0xFB]) + n.to_bytes(4, "big")
    pos = 0
    while n - pos >= 4:
        run = min(112, (n - pos) & ~3)                 # literal command copies 4..112 bytes, multiples of 4
        out.append(0xE0 + ((run - 4) >> 2))
        out += raw[pos:pos + run]
        pos += run
    rest = n - pos
    out.append(0xFC + rest)                            # stop code + 0..3 literals
    out += raw[pos:]
    return bytes(out)
