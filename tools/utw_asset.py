"""Under The Waves (UE 4.27, legacy cooked packages): read / rewrite DataTable assets.

A cooked asset is NAME.uasset (header: name map, export map) + NAME.uexp (export data, 4-byte footer magic).
A DataTable export is: tagged properties (RowStruct) + 'None', int32 object-guid flag, int32 row count, then for each row
an FName key followed by the row struct's tagged properties.
"""
import struct

import zenprops as z


def fstring(b, o):
    n, = struct.unpack_from("<i", b, o)
    o += 4
    if n == 0:
        return "", o
    if n > 0:
        return b[o:o + n - 1].decode("latin-1"), o + n
    n = -n
    return b[o:o + 2 * (n - 1)].decode("utf-16le"), o + 2 * n


def read_header(ua):
    """-> dict(names, total_header_size, export_count, export_offset)"""
    magic, legacy = struct.unpack_from("<Ii", ua, 0)
    assert magic == 0x9E2A83C1, hex(magic)
    o = 8
    if legacy != -4:
        o += 4
    o += 8                                              # FileVersionUE4, FileVersionLicensee
    ncv, = struct.unpack_from("<i", ua, o)
    o += 4 + ncv * 20
    ths, = struct.unpack_from("<i", ua, o)
    o += 4
    _folder, o = fstring(ua, o)
    flags, name_count, name_off = struct.unpack_from("<Iii", ua, o)
    o += 12
    # cooked packages have no localisation id; gatherable text count/offset follow
    gtc, gto, export_count, export_off = struct.unpack_from("<iiii", ua, o)
    names, p = [], name_off
    for _ in range(name_count):
        s, p = fstring(ua, p)
        p += 4
        names.append(s)
    return dict(names=names, ths=ths, export_count=export_count, export_off=export_off, flags=flags)


class Table:
    def __init__(self, ua, ue):
        self.ua, self.ue = ua, ue
        self.head = read_header(ua)
        self.names = self.head["names"]
        p = z.Parser(ue, self.names)
        self.props, o = p.props(0, None)
        self.guid_flag, count = struct.unpack_from("<ii", ue, o)
        o += 8
        self.rows = []
        for _ in range(count):
            key = p.fname(o)
            rp, o = p.props(o + 8, None)
            self.rows.append((key, rp))
        self.tail = ue[o:]

    def key(self, fname):
        i, n = fname
        return self.names[i] + ("_%d" % (n - 1) if n else "")

    def build(self):
        """-> (new_uasset, new_uexp); the single export's serial size in the header is updated."""
        w = z.Writer(self.names)
        none = self.names.index("None")
        out = bytearray(w.props(self.props, none))
        out += struct.pack("<ii", self.guid_flag, len(self.rows))
        for key, rp in self.rows:
            out += w.fname(key) + w.props(rp, none)
        body_len = len(out)
        out += self.tail
        old_body = len(self.ue) - 4                      # footer magic is not part of the export
        ua = bytearray(self.ua)
        assert self.head["export_count"] == 1
        # FObjectExport (4.27): Class, Super, Template, Outer (int32), ObjectName (FName), Flags (u32), SerialSize (i64)
        pos = self.head["export_off"] + 4 * 4 + 8 + 4
        size, = struct.unpack_from("<q", ua, pos)
        assert size == old_body, (size, old_body)
        struct.pack_into("<q", ua, pos, len(out) - 4)
        return bytes(ua), bytes(out)
