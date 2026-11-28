"""Minimal read-only UE4 .pak reader: version 11 (path-hash + full directory index, encoded entries) and the
old version 3 layout. Enough to list files and read stored / zlib-compressed entries."""
import struct
import zlib

MAGIC = 0x5A6F12E1


def _fstr(b, o):
    n, = struct.unpack_from("<i", b, o)
    o += 4
    if n >= 0:
        return b[o:o + n - 1].decode("latin-1"), o + n
    return b[o:o + 2 * (-n - 1)].decode("utf-16le"), o + 2 * -n


class Pak:
    def __init__(self, path):
        self.path = path
        self.f = open(path, "rb")
        self.f.seek(0, 2)
        size = self.f.tell()
        self.f.seek(max(0, size - 221))
        tail = self.f.read()
        m = tail.find(struct.pack("<I", MAGIC))
        self.version, idx_off, idx_size = struct.unpack_from("<IQQ", tail, m + 4)
        self.f.seek(idx_off)
        ib = self.f.read(idx_size)
        self.entries = {}                    # path -> dict(offset,size,usize,method,blocks,bsize)
        if self.version >= 10:
            self._index_v10(ib)
        else:
            self._index_old(ib)

    def _index_old(self, ib):
        mount, o = _fstr(ib, 0)
        n, = struct.unpack_from("<i", ib, o)
        o += 4
        for _ in range(n):
            name, o = _fstr(ib, o)
            off, size, usize, method = struct.unpack_from("<QQQI", ib, o)
            o += 28 + 20
            blocks = []
            if method:
                nb, = struct.unpack_from("<i", ib, o)
                o += 4
                blocks = [struct.unpack_from("<QQ", ib, o + i * 16) for i in range(nb)]
                o += nb * 16
            flags, bsize = struct.unpack_from("<BI", ib, o)
            o += 5
            if self.version >= 3 and False:
                pass
            self.entries[(mount + name).lstrip("./")] = dict(offset=off, size=size, usize=usize, method=method,
                                                             blocks=blocks, bsize=bsize, rel=False)

    def _index_v10(self, ib):
        mount, o = _fstr(ib, 0)
        count, seed = struct.unpack_from("<iQ", ib, o)
        o += 12
        has_ph, = struct.unpack_from("<i", ib, o)
        o += 4
        if has_ph:
            o += 8 + 8 + 20
        has_full, = struct.unpack_from("<i", ib, o)
        o += 4
        fdi_off = fdi_size = 0
        if has_full:
            fdi_off, fdi_size = struct.unpack_from("<QQ", ib, o)
            o += 16 + 20
        elen, = struct.unpack_from("<i", ib, o)
        o += 4
        enc = ib[o:o + elen]
        self.f.seek(fdi_off)
        fd = self.f.read(fdi_size)
        o = 0
        nd, = struct.unpack_from("<i", fd, o)
        o += 4
        for _ in range(nd):
            dname, o = _fstr(fd, o)
            nf, = struct.unpack_from("<i", fd, o)
            o += 4
            for _ in range(nf):
                fname, o = _fstr(fd, o)
                eoff, = struct.unpack_from("<i", fd, o)
                o += 4
                path = (mount + dname + fname).replace("../../../", "")
                self.entries[path.lstrip("/")] = self._decode(enc, eoff)

    @staticmethod
    def _decode(enc, o):
        v, = struct.unpack_from("<I", enc, o)
        o += 4
        method = (v >> 23) & 0x3f
        encrypted = (v >> 22) & 1
        nblocks = (v >> 6) & 0xffff
        bsize = v & 0x3f
        if bsize == 0x3f:
            bsize, = struct.unpack_from("<I", enc, o)
            o += 4
        else:
            bsize <<= 11
        if v & (1 << 31):
            off, = struct.unpack_from("<I", enc, o); o += 4
        else:
            off, = struct.unpack_from("<Q", enc, o); o += 8
        if v & (1 << 30):
            usize, = struct.unpack_from("<I", enc, o); o += 4
        else:
            usize, = struct.unpack_from("<Q", enc, o); o += 8
        size = usize
        if method:
            if v & (1 << 29):
                size, = struct.unpack_from("<I", enc, o); o += 4
            else:
                size, = struct.unpack_from("<Q", enc, o); o += 8
        blocks = []
        if method and (nblocks > 1 or encrypted):
            sizes = struct.unpack_from("<%dI" % nblocks, enc, o)
            blocks = list(sizes)
        elif method:
            blocks = [size]
        hdr = 48 + (4 + nblocks * 16 if method else 0) + 5
        return dict(offset=off, size=size, usize=usize, method=method, blocks=blocks, bsize=bsize, rel=True,
                    hdr=hdr, encrypted=encrypted)

    def read(self, path):
        e = self.entries[path]
        if self.version >= 10:
            start = e["offset"] + e["hdr"]
        else:
            start = e["offset"] + 48 + (4 + len(e["blocks"]) * 16 if e["method"] else 0) + 5
        self.f.seek(start)
        if not e["method"]:
            return self.f.read(e["usize"])
        out = bytearray()
        if self.version >= 10:
            for bs in e["blocks"]:
                out += zlib.decompress(self.f.read(bs))
        else:
            base = e["offset"]
            for s, t in e["blocks"]:
                self.f.seek(base + s)
                out += zlib.decompress(self.f.read(t - s))
        return bytes(out)
