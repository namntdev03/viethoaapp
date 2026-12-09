"""RE Engine message files (version 23, magic GMSG): read them and swap one language's text.

    header | entry offsets | language ids | entries (id + one string offset per language)
    | string pool (UTF-16, XOR-chained, from `data` to the end of the file)

replace() never moves anything: it appends the new strings to the pool and repoints the
chosen language's offsets, so every other language and every identifier stays byte-exact.
"""
import collections
import struct

KEY = bytes.fromhex("CFCEFBF8EC0A336693A91D9350395F09")
LANGUAGES = ("Japanese English French Italian German Spanish Russian Polish Dutch Portuguese PortugueseBr "
             "Korean TraditionalChinese SimplifiedChinese Finnish Swedish Danish Norwegian Czech Hungarian "
             "Slovak Arabic Turkish Bulgarian Greek Romanian Thai Ukrainian Vietnamese Indonesian Fiction "
             "Hindi LatinAmericanSpanish").split()
ENGLISH = 1

Entry = collections.namedtuple("Entry", "pos guid crc hash name text")


def _xor(a, b):
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(len(a), "little")


def _keystream(n):
    return (KEY * (n // 16 + 1))[:n]


def decrypt(pool):
    return _xor(_xor(pool, (b"\0" + pool)[:len(pool)]), _keystream(len(pool)))


def encrypt(plain):
    out, prev = bytearray(len(plain)), 0
    for i, c in enumerate(plain):
        prev = out[i] = c ^ prev ^ KEY[i & 15]
    return bytes(out)


class Msg:
    def __init__(self, data):
        version, magic, head, n, attrs, langs = struct.unpack_from("<I4sQIII", data, 0)
        if magic != b"GMSG" or version != 23 or head != 0x10:
            raise ValueError("unexpected message file (version %d)" % version)
        self.raw = data
        self.data_offset, unknown, lang_offset, attr_offset, attr_names = struct.unpack_from("<5Q", data, 0x20)
        self.attrs = attrs
        self.pool = decrypt(data[self.data_offset:])
        self.langs = list(struct.unpack_from("<%di" % langs, data, lang_offset))
        self.entries = []
        for pos in struct.unpack_from("<%dQ" % n, data, 0x48):
            guid, crc, hsh, name, _attr = struct.unpack_from("<16sIIQQ", data, pos)
            text = struct.unpack_from("<%dQ" % langs, data, pos + 40)
            self.entries.append(Entry(pos, guid, crc, hsh, self.string(name), [self.string(o) for o in text]))

    def string(self, offset):
        start = offset - self.data_offset
        if not 0 <= start < len(self.pool):
            raise ValueError("string offset outside the pool")
        end = start
        while self.pool[end:end + 2] not in (b"\0\0", b""):
            end += 2
        return self.pool[start:end].decode("utf-16-le")

    def replace(self, texts, language=ENGLISH):
        """texts: {entry number: new string}. Returns the new file."""
        slot = self.langs.index(language)
        head, pool, where = bytearray(self.raw[:self.data_offset]), bytearray(self.pool), {}
        if len(pool) % 2:
            pool += b"\0"
        for i, new in sorted(texts.items()):
            if new == self.entries[i].text[slot]:
                continue
            if new not in where:
                where[new] = self.data_offset + len(pool)
                pool += new.encode("utf-16-le") + b"\0\0"
            struct.pack_into("<Q", head, self.entries[i].pos + 40 + 8 * slot, where[new])
        return bytes(head) + encrypt(bytes(pool))
