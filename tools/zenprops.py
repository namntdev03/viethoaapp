"""Parse / rebuild the tagged-property export data of a cooked UE4.27 zen package (names are 8-byte FNames).
Only the property types used by Grounded's text tables are supported: Str, Int, Name, Struct, Map, Set.
Every container keeps its original tag so the data can be written back byte-for-byte; sizes are recomputed
on write, so string values may change length."""
import struct


class Prop:
    __slots__ = ("name", "ptype", "extra", "guid", "value", "arr")

    def __init__(self, name, ptype, extra, guid, value, arr=0):
        self.name, self.ptype, self.extra, self.guid, self.value, self.arr = name, ptype, extra, guid, value, arr


def read_names(d, off, size):
    o, names = off, []
    while o < off + size:
        l = (d[o] << 8) | d[o + 1]
        o += 2
        if l & 0x8000:
            l &= 0x7fff
            names.append(d[o:o + 2 * l].decode("utf-16le"))
            o += 2 * l
        else:
            names.append(d[o:o + l].decode("latin-1"))
            o += l
    return names


class Parser:
    def __init__(self, d, names):
        self.d, self.names = d, names
        self.none = names.index("None")

    def fname(self, o):
        i, n = struct.unpack_from("<II", self.d, o)
        return (i, n)

    def props(self, o, end):
        """Tagged property stream until the 'None' name. Returns (list, new_offset)."""
        out = []
        d = self.d
        while True:
            name = self.fname(o)
            if name[0] == self.none:
                return out, o + 8
            ptype = self.fname(o + 8)
            size, arr = struct.unpack_from("<ii", d, o + 16)
            o += 24
            tn = self.names[ptype[0]]
            extra = None
            if tn == "StructProperty":
                extra = (self.fname(o), d[o + 8:o + 24])
                o += 24
            elif tn in ("MapProperty",):
                extra = (self.fname(o), self.fname(o + 8))
                o += 16
            elif tn in ("SetProperty", "ArrayProperty"):
                extra = (self.fname(o),)
                o += 8
            elif tn in ("ByteProperty", "EnumProperty"):
                extra = (self.fname(o),)
                o += 8
            elif tn == "BoolProperty":
                extra = (d[o],)
                o += 1
            has_guid = d[o]
            o += 1
            guid = None
            if has_guid:
                guid = d[o:o + 16]
                o += 16
            value = self.value(tn, extra, o, size)
            out.append(Prop(name, ptype, extra, guid, value, arr))
            o += size

    def scalar(self, tn, o, size=None):
        d = self.d
        if tn == "StrProperty":
            n, = struct.unpack_from("<i", d, o)
            if n == 0:
                return ("s", "", 4)
            if n > 0:
                return ("s", d[o + 4:o + 4 + n - 1].decode("latin-1"), 4 + n)
            n = -n
            return ("s", d[o + 4:o + 4 + 2 * (n - 1)].decode("utf-16le"), 4 + 2 * n)
        if tn == "IntProperty":
            return ("i", struct.unpack_from("<i", d, o)[0], 4)
        if tn == "NameProperty":
            return ("n", self.fname(o), 8)
        if tn == "UInt32Property":
            return ("u", struct.unpack_from("<I", d, o)[0], 4)
        raise ValueError("unsupported scalar " + tn)

    def value(self, tn, extra, o, size):
        end = o + size
        if tn in ("StrProperty", "IntProperty", "NameProperty", "UInt32Property"):
            v = self.scalar(tn, o)
            assert v[2] == size, (tn, v[2], size)
            return v
        if tn == "StructProperty":
            p, e = self.props(o, end)
            assert e == end, ("struct end", e, end)
            return ("struct", p)
        if tn in ("MapProperty", "SetProperty"):
            removed, count = struct.unpack_from("<ii", self.d, o)
            o += 8
            items = []
            kt = self.names[extra[0][0]]
            vt = self.names[extra[1][0]] if tn == "MapProperty" else None
            for _ in range(count):
                k, o = self.elem(kt, o)
                if tn == "MapProperty":
                    v, o = self.elem(vt, o)
                    items.append((k, v))
                else:
                    items.append(k)
            assert o == end, ("container end", o, end)
            return (tn, removed, items)
        return ("raw", bytes(self.d[o:end]))              # any other type is kept verbatim

    def elem(self, tn, o):
        if tn == "StructProperty":
            p, e = self.props(o, None)
            return ("struct", p), e
        v = self.scalar(tn, o)
        return v, o + v[2]


class Writer:
    def __init__(self, names):
        self.names = names

    def fname(self, n):
        return struct.pack("<II", *n)

    def s(self, text):
        if text == "":
            return struct.pack("<i", 0)
        try:
            b = text.encode("ascii")
            return struct.pack("<i", len(b) + 1) + b + b"\0"
        except UnicodeEncodeError:
            b = text.encode("utf-16le")
            return struct.pack("<i", -(len(b) // 2 + 1)) + b + b"\0\0"

    def scalar(self, v):
        k = v[0]
        if k == "s":
            return self.s(v[1])
        if k == "i":
            return struct.pack("<i", v[1])
        if k == "n":
            return self.fname(v[1])
        if k == "u":
            return struct.pack("<I", v[1])
        raise ValueError(k)

    def props(self, plist, none_name):
        out = bytearray()
        for p in plist:
            body = self.value(p)
            tn = self.names[p.ptype[0]]
            out += self.fname(p.name) + self.fname(p.ptype) + struct.pack("<ii", len(body), p.arr)
            if tn == "StructProperty":
                out += self.fname(p.extra[0]) + p.extra[1]
            elif tn == "MapProperty":
                out += self.fname(p.extra[0]) + self.fname(p.extra[1])
            elif tn in ("SetProperty", "ArrayProperty", "ByteProperty", "EnumProperty"):
                out += self.fname(p.extra[0])
            elif tn == "BoolProperty":
                out += bytes([p.extra[0]])
            out += b"\x01" + p.guid if p.guid else b"\x00"
            out += body
        out += self.fname((none_name, 0))
        return bytes(out)

    def elem(self, v, none_name):
        if v[0] == "struct":
            return self.props(v[1], none_name)
        return self.scalar(v)

    def value(self, p):
        v = p.value
        none = self.names.index("None")
        if v[0] == "raw":
            return v[1]
        if v[0] == "struct":
            return self.props(v[1], none)
        if v[0] in ("MapProperty", "SetProperty"):
            out = bytearray(struct.pack("<ii", v[1], len(v[2])))
            for it in v[2]:
                if v[0] == "MapProperty":
                    out += self.elem(it[0], none) + self.elem(it[1], none)
                else:
                    out += self.elem(it, none)
            return bytes(out)
        return self.scalar(v)
