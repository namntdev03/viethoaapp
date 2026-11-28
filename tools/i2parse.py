"""Parser/serializer for the I2 Localization LanguageSource MonoBehaviour
(Leaf it Alone, resources.assets path_id 482). Layout was reverse-engineered
from the raw bytes (IL2CPP builds strip the MonoBehaviour typetree)."""
import struct

TERMS_COUNT_OFF = 0x38


class Reader:
    def __init__(self, b, off=0):
        self.b, self.o = b, off

    def i32(self):
        v = struct.unpack_from("<i", self.b, self.o)[0]
        self.o += 4
        return v

    def string(self):
        n = self.i32()
        if not 0 <= n < 1_000_000:
            raise ValueError(f"bad string length {n} at {self.o - 4:#x}")
        s = self.b[self.o:self.o + n].decode("utf-8")
        self.o += n
        self.o = (self.o + 3) & ~3
        return s

    def bytes_arr(self):
        n = self.i32()
        v = self.b[self.o:self.o + n]
        self.o += n
        self.o = (self.o + 3) & ~3
        return bytes(v)


def parse(raw):
    r = Reader(raw, TERMS_COUNT_OFF)
    count = r.i32()
    terms = []
    for _ in range(count):
        term = r.string()
        ttype = r.i32()
        nl = r.i32()
        langs = [r.string() for _ in range(nl)]
        flags = r.bytes_arr()
        ntouch = r.i32()
        touch = [r.string() for _ in range(ntouch)]
        terms.append({"term": term, "type": ttype, "langs": langs,
                      "flags": flags, "touch": touch})
    return {"head": raw[:TERMS_COUNT_OFF], "terms": terms,
            "tail": raw[r.o:], "end": r.o}


def w_string(s):
    d = s.encode("utf-8")
    return struct.pack("<i", len(d)) + d + b"\0" * (-len(d) % 4)


def serialize(doc):
    out = bytearray(doc["head"])
    out += struct.pack("<i", len(doc["terms"]))
    for t in doc["terms"]:
        out += w_string(t["term"])
        out += struct.pack("<i", t["type"])
        out += struct.pack("<i", len(t["langs"]))
        for s in t["langs"]:
            out += w_string(s)
        out += struct.pack("<i", len(t["flags"])) + t["flags"] + b"\0" * (-len(t["flags"]) % 4)
        out += struct.pack("<i", len(t["touch"]))
        for s in t["touch"]:
            out += w_string(s)
    out += doc["tail"]
    return bytes(out)
