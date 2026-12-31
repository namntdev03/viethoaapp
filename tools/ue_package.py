"""UE4.27 cooked packages (NAME.uasset header + NAME.uexp export data): list and replace the string values held
in tagged properties (StrProperty and culture-invariant TextProperty, also inside structs and arrays). Localised texts
(those with a namespace and key) are normally left alone, as they are translated through .locres; a game that ships no
.locres shows their source string, so with localised=True that string is offered for replacement too.

Only the strings and the size fields that cover them change; every other byte is copied."""
import struct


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


class Package:
    EXPORT_SIZE = 104                                   # FObjectExport, 4.27 cooked

    def __init__(self, ua, ue, localised=False):
        self.ua, self.ue, self.localised = bytes(ua), bytes(ue), localised
        magic, legacy = struct.unpack_from("<Ii", ua, 0)
        assert magic == 0x9E2A83C1
        o = 8 + (4 if legacy != -4 else 0) + 8
        ncv, = struct.unpack_from("<i", ua, o)
        o += 4 + ncv * 20
        self.header_size, = struct.unpack_from("<i", ua, o)
        _, o = read_str(ua, o + 4)
        _, ncount, noff = struct.unpack_from("<Iii", ua, o)
        o += 12
        _, _, count, self.export_off = struct.unpack_from("<iiii", ua, o)
        self.names, p = [], noff
        for _ in range(ncount):
            s, p = read_str(ua, p)
            p += 4
            self.names.append(s)
        self.exports = []
        for i in range(count):
            at = self.export_off + i * self.EXPORT_SIZE
            name_i, _ = struct.unpack_from("<ii", ua, at + 16)
            size, offset = struct.unpack_from("<qq", ua, at + 28)
            start = offset - self.header_size
            assert 0 <= start and start + size <= len(ue), "export table layout not understood"
            self.exports.append(dict(name=self.names[name_i], at=at, size=size, offset=offset, start=start))

    # ---- tagged properties -------------------------------------------------------------------------------
    def _name(self, b, o):
        i, n = struct.unpack_from("<ii", b, o)
        if not (0 <= i < len(self.names) and 0 <= n < 100000):
            raise ValueError("not a name")
        return self.names[i]

    def _props(self, o, end, path, fn):
        """rewrite one property stream starting at o. -> (bytes, offset after the 'None' terminator)"""
        ue, out = self.ue, bytearray()
        while True:
            name = self._name(ue, o)
            if name == "None":
                return bytes(out + ue[o:o + 8]), o + 8
            start = o
            ptype = self._name(ue, o + 8)
            if not ptype.endswith("Property"):
                raise ValueError("not a property tag")
            size, _ = struct.unpack_from("<ii", ue, o + 16)
            o += 24
            inner = None
            if ptype == "StructProperty":
                inner = self._name(ue, o)
                o += 24
            elif ptype == "MapProperty":
                inner = (self._name(ue, o), self._name(ue, o + 8))
                o += 16
            elif ptype in ("SetProperty", "ArrayProperty", "ByteProperty", "EnumProperty"):
                inner = self._name(ue, o)
                o += 8
            elif ptype == "BoolProperty":
                o += 1
            o += 1 + (16 if ue[o] else 0)
            if size < 0 or o + size > end:
                raise ValueError("property runs past its container")
            try:
                value = self._value(ptype, inner, o, size, path + (name,), fn)
            except ValueError:                          # a text built from a format or a number: keep as it is
                value = ue[o:o + size]
            tag = bytearray(ue[start:o])
            struct.pack_into("<i", tag, 16, len(value))
            out += tag + value
            o += size

    def _value(self, ptype, inner, o, size, path, fn):
        ue = self.ue
        raw = ue[o:o + size]
        if ptype == "StrProperty":
            text, end = read_str(ue, o)
            assert end == o + size, "string size mismatch"
            new = fn(path, text)
            return raw if new is None or new == text else write_str(new)
        if ptype == "TextProperty":
            out, end = self._text(o, path, fn)
            assert end == o + size, "text size mismatch"
            return out
        if ptype == "ArrayProperty" and inner == "TextProperty":
            count, = struct.unpack_from("<i", ue, o)
            out, p = bytearray(raw[:4]), o + 4
            try:
                for i in range(count):
                    blob, p = self._text(p, path + (i,), fn)
                    out += blob
                if p != o + size:
                    raise ValueError("array end")
            except (ValueError, struct.error, IndexError):
                return raw
            return bytes(out)
        if ptype == "MapProperty" and inner == ("NameProperty", "TextProperty"):
            # the display names of a user defined enum: keys to remove, count, then name -> text
            removed, count = struct.unpack_from("<ii", ue, o)
            if removed:
                return raw
            out, p = bytearray(raw[:8]), o + 8
            try:
                for i in range(count):
                    out += ue[p:p + 8]
                    blob, p = self._text(p + 8, path + (i,), fn)
                    out += blob
                if p != o + size:
                    raise ValueError("map end")
            except (ValueError, struct.error, IndexError):
                return raw
            return bytes(out)
        if ptype == "StructProperty":
            return self._struct(o, size, path, fn)
        if ptype == "ArrayProperty" and inner == "StrProperty":
            count, = struct.unpack_from("<i", ue, o)
            out, p = bytearray(raw[:4]), o + 4
            for i in range(count):
                text, q = read_str(ue, p)
                new = fn(path + (i,), text)
                out += ue[p:q] if new is None or new == text else write_str(new)
                p = q
            assert p == o + size
            return bytes(out)
        if ptype == "ArrayProperty" and inner == "StructProperty":
            count, = struct.unpack_from("<i", ue, o)
            # inner tag: name, type, int32 total size, int32 index, struct name, struct guid, guid flag
            head = bytearray(ue[o + 4:o + 4 + 49])
            p, body = o + 4 + 49, bytearray()
            try:
                for i in range(count):
                    blob, p = self._props(p, o + size, path + (i,), fn)
                    body += blob
                if p != o + size:
                    raise ValueError("array end")
            except (ValueError, struct.error, IndexError):
                return raw                              # natively serialized structs (vectors, colors...)
            struct.pack_into("<i", head, 16, len(body))
            return raw[:4] + bytes(head) + bytes(body)
        return raw

    def _text(self, o, path, fn):
        """one serialized FText starting at o -> (bytes, offset after it)"""
        ue = self.ue
        history = ue[o + 4]
        if history == 0xFF:                             # culture invariant: int32 has string, string
            if not struct.unpack_from("<i", ue, o + 5)[0]:
                return ue[o:o + 9], o + 9
            at = o + 9
        elif history == 0:                              # localised: namespace, key, source string
            _, at = read_str(ue, o + 5)
            _, at = read_str(ue, at)
        else:
            raise ValueError("unsupported text history %d" % history)
        text, end = read_str(ue, at)
        new = fn(path, text) if history == 0xFF or self.localised else None
        if new is None or new == text:
            return ue[o:end], end
        return ue[o:at] + write_str(new), end

    def _struct(self, o, size, path, fn):
        try:
            blob, end = self._props(o, o + size, path, fn)
            if end == o + size:
                return blob
        except (ValueError, struct.error, IndexError):
            pass
        return self.ue[o:o + size]

    # ---- whole package -------------------------------------------------------------------------------------
    def rewrite(self, fn, raw=None):
        """fn(export name, property path, text) -> new text or None; raw(export name, export bytes) -> export bytes
        rewrites what is not a property (blueprint code). -> (new uasset, new uexp)"""
        ua, ue = bytearray(self.ua), bytearray()
        done, shift = 0, 0
        for e in sorted(self.exports, key=lambda e: e["start"]):
            new_offset, size = e["offset"] + shift, e["size"]
            end = e["start"] + size
            old = data = self.ue[e["start"]:end]
            try:                                        # properties come first; native data may follow them
                blob, after = self._props(e["start"], end, (), lambda p, t, n=e["name"]: fn(n, p, t))
                data = blob + self.ue[after:end]
            except (ValueError, struct.error, IndexError):
                pass
            if raw:
                data = raw(e["name"], data)
            if data != old:
                ue += self.ue[done:e["start"]] + data
                done = end
                size += len(data) - len(old)
                shift += len(data) - len(old)
            struct.pack_into("<qq", ua, e["at"] + 28, size, new_offset)
        ue += self.ue[done:]
        if shift:                                       # the summary's BulkDataStartOffset follows the data
            old = self.header_size + len(self.ue) - 4
            at = self.ua.find(struct.pack("<q", old), 0, self.export_off)
            assert at >= 0, "bulk data offset not found"
            struct.pack_into("<q", ua, at, old + shift)
        return bytes(ua), bytes(ue)

    def strings(self):
        """[(export name, property path, text)]"""
        out = []
        self.rewrite(lambda e, p, t: out.append((e, p, t)))
        return out
