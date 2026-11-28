"""Pure-Python BLAKE3 (reference implementation, default 32-byte hash). Used for IoStore chunk hashes."""
import struct

IV = [0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19]
PERM = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]
CHUNK_START, CHUNK_END, PARENT, ROOT = 1, 2, 4, 8
M = 0xFFFFFFFF


def _g(s, a, b, c, d, mx, my):
    s[a] = (s[a] + s[b] + mx) & M
    x = s[d] ^ s[a]; s[d] = ((x >> 16) | (x << 16)) & M
    s[c] = (s[c] + s[d]) & M
    x = s[b] ^ s[c]; s[b] = ((x >> 12) | (x << 20)) & M
    s[a] = (s[a] + s[b] + my) & M
    x = s[d] ^ s[a]; s[d] = ((x >> 8) | (x << 24)) & M
    s[c] = (s[c] + s[d]) & M
    x = s[b] ^ s[c]; s[b] = ((x >> 7) | (x << 25)) & M


def _compress(cv, block, counter, blen, flags):
    s = list(cv) + IV[:4] + [counter & M, (counter >> 32) & M, blen, flags]
    m = list(block)
    for r in range(7):
        _g(s, 0, 4, 8, 12, m[0], m[1]); _g(s, 1, 5, 9, 13, m[2], m[3])
        _g(s, 2, 6, 10, 14, m[4], m[5]); _g(s, 3, 7, 11, 15, m[6], m[7])
        _g(s, 0, 5, 10, 15, m[8], m[9]); _g(s, 1, 6, 11, 12, m[10], m[11])
        _g(s, 2, 7, 8, 13, m[12], m[13]); _g(s, 3, 4, 9, 14, m[14], m[15])
        if r < 6:
            m = [m[i] for i in PERM]
    return [s[i] ^ s[i + 8] for i in range(8)] + [s[i + 8] ^ cv[i] for i in range(8)]


def _words(b):
    b = b + b"\0" * (64 - len(b))
    return struct.unpack("<16I", b)


def _chunk_output(chunk, counter, key=IV, base_flags=0):
    """Returns (input_cv, last_block_words, counter, block_len, flags) for the chunk's final block."""
    cv = list(key)
    nblocks = max(1, (len(chunk) + 63) // 64)
    for i in range(nblocks - 1):
        flags = base_flags | (CHUNK_START if i == 0 else 0)
        cv = _compress(cv, _words(chunk[i * 64:(i + 1) * 64]), counter, 64, flags)[:8]
    last = chunk[(nblocks - 1) * 64:]
    flags = base_flags | CHUNK_END | (CHUNK_START if nblocks == 1 else 0)
    return cv, _words(last), counter, len(last), flags


def _chunk_cv(chunk, counter):
    cv, w, c, bl, fl = _chunk_output(chunk, counter)
    return _compress(cv, w, c, bl, fl)[:8]


def blake3(data, length=32):
    n = len(data)
    if n <= 1024:
        cv, w, c, bl, fl = _chunk_output(data, 0)
        out = _compress(cv, w, 0, bl, fl | ROOT)
        return struct.pack("<16I", *out)[:length]
    stack = []
    nchunks = (n + 1023) // 1024
    for i in range(nchunks - 1):
        cv = _chunk_cv(data[i * 1024:(i + 1) * 1024], i)
        total = i + 1
        while total & 1 == 0:
            left = stack.pop()
            cv = _compress(IV, left + cv, 0, 64, PARENT)[:8]
            total >>= 1
        stack.append(cv)
    # last chunk: its output becomes the right-most node; merge up the stack with ROOT on the final parent
    cv, w, c, bl, fl = _chunk_output(data[(nchunks - 1) * 1024:], nchunks - 1)
    node = ("chunk", cv, w, c, bl, fl)
    out_cv = _compress(cv, w, c, bl, fl)[:8]
    while stack:
        left = stack.pop()
        block = left + out_cv
        if not stack:
            out = _compress(IV, block, 0, 64, PARENT | ROOT)
            return struct.pack("<16I", *out)[:length]
        out_cv = _compress(IV, block, 0, 64, PARENT)[:8]
    raise AssertionError


if __name__ == "__main__":
    # test vectors from the BLAKE3 reference (input = bytes(i % 251))
    def vec(n):
        return bytes(i % 251 for i in range(n))
    assert blake3(b"").hex() == "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262"
    assert blake3(vec(1)).hex() == "2d3adedff11b61f14c886e35afa036736dcd87a74d27b5c1510225d0f592e213"
    assert blake3(vec(1025)).hex() == "d00278ae47eb27b34faecf67b4fe263f82d5412916c1ffd97c8cb7fb814b8444"
    assert blake3(vec(2048)).hex() == "e776b6028c7cd22a4d0ba182a8bf62205d2ef576467e838ed6f2529b85fba24a"
    print("ok")
