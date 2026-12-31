"""UE4 .locres (versions 2 Optimized_CRC32 and 3 Optimized_CityHash64_UTF16): read, replace strings, write.

Hashes, keys and ordering are kept byte for byte; only the localized string array changes, so the game matches
every entry exactly as before (it compares the stored source hash with its own English text)."""
import struct

MAGIC = bytes.fromhex("0e147475674a03fc4a15909dc3377f1b")


def read_str(b, o):
    n, = struct.unpack_from("<i", b, o)
    o += 4
    if n == 0:
        return "", o
    if n > 0:
        return b[o:o + n - 1].decode("latin-1"), o + n
    return b[o:o - 2 * n - 2].decode("utf-16le"), o - 2 * n


def write_str(s):
    if not s:
        return struct.pack("<i", 0)
    if s.isascii():
        return struct.pack("<i", len(s) + 1) + s.encode("ascii") + b"\0"
    raw = s.encode("utf-16le") + b"\0\0"
    return struct.pack("<i", -(len(raw) // 2)) + raw


class Locres:
    def __init__(self, data):
        assert data[:16] == MAGIC, "not a locres file"
        self.version = data[16]
        assert self.version in (2, 3), "unsupported locres version %d" % self.version
        arr_off, = struct.unpack_from("<q", data, 17)
        o = 25
        _, ns_count = struct.unpack_from("<II", data, o)
        o += 8
        self.entries = []                         # (namespace, key, string index)
        for _ in range(ns_count):
            o += 4
            ns, o = read_str(data, o)
            nkeys, = struct.unpack_from("<I", data, o)
            o += 4
            for _ in range(nkeys):
                o += 4
                key, o = read_str(data, o)
                _, idx = struct.unpack_from("<Ii", data, o)
                o += 8
                self.entries.append((ns, key, idx))
        assert o == arr_off, "key table does not end where the string array starts"
        self.head = data[:arr_off]
        n, = struct.unpack_from("<i", data, arr_off)
        o = arr_off + 4
        self.strings, self.refs = [], []
        for _ in range(n):
            s, o = read_str(data, o)
            ref, = struct.unpack_from("<i", data, o)
            o += 4
            self.strings.append(s)
            self.refs.append(ref)
        assert o == len(data), "unexpected bytes after the string array"

    def items(self):
        """[(namespace, key, text)]"""
        return [(ns, key, self.strings[i]) for ns, key, i in self.entries]

    def dump(self):
        out = bytearray(self.head)
        out += struct.pack("<i", len(self.strings))
        for s, ref in zip(self.strings, self.refs):
            out += write_str(s) + struct.pack("<i", ref)
        return bytes(out)
