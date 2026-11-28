"""Minimal reader for Unreal Engine 4.27 IoStore containers (.utoc / .ucas), TOC version 3, zlib / no compression,
not encrypted. Read-only: it never writes into the game folder."""
import os
import struct
import zlib


def _fstring(b, o):
    n, = struct.unpack_from("<i", b, o)
    o += 4
    if n == 0:
        return "", o
    if n > 0:
        return b[o:o + n - 1].decode("latin-1"), o + n
    n = -n
    return b[o:o + 2 * (n - 1)].decode("utf-16le"), o + 2 * n


class IoStore:
    def __init__(self, utoc_path):
        self.path = utoc_path
        self.ucas_path = os.path.splitext(utoc_path)[0] + ".ucas"
        b = open(utoc_path, "rb").read()
        if b[:16] != b"-==--==--==--==-":
            raise ValueError("not a .utoc file")
        self.version = b[16]
        (hdr, n, nblocks, blk_size, nmeth, meth_len, self.block_size, dir_size,
         self.partitions) = struct.unpack_from("<9I", b, 20)
        self.flags = b[80]
        if self.flags & 2:
            raise ValueError("encrypted container")
        o = hdr
        self.chunk_ids = [b[o + i * 12:o + i * 12 + 12] for i in range(n)]
        o += n * 12
        self.offlen = []
        for i in range(n):
            w = b[o + i * 10:o + i * 10 + 10]
            self.offlen.append((int.from_bytes(w[:5], "big"), int.from_bytes(w[5:], "big")))
        o += n * 10
        self.blocks = []
        for i in range(nblocks):
            w = b[o + i * 12:o + i * 12 + 12]
            self.blocks.append((int.from_bytes(w[0:5], "little"), int.from_bytes(w[5:8], "little"),
                                int.from_bytes(w[8:11], "little"), w[11]))
        o += nblocks * 12
        self.methods = [b[o + i * meth_len:o + (i + 1) * meth_len].split(b"\0")[0].decode() for i in range(nmeth)]
        o += nmeth * meth_len
        if self.flags & 4:                                       # signed: skip hashes
            sig, = struct.unpack_from("<I", b, o)
            o += 4 + sig * 2 + nblocks * 20
        self.index = {}                                          # path -> chunk number
        if self.flags & 8 and dir_size:
            self._parse_dir(b[o:o + dir_size])
        self._f = None

    def _parse_dir(self, d):
        mount, o = _fstring(d, 0)
        nd, = struct.unpack_from("<I", d, o); o += 4
        dirs = [struct.unpack_from("<4I", d, o + i * 16) for i in range(nd)]; o += nd * 16
        nf, = struct.unpack_from("<I", d, o); o += 4
        files = [struct.unpack_from("<3I", d, o + i * 12) for i in range(nf)]; o += nf * 12
        ns, = struct.unpack_from("<I", d, o); o += 4
        strs = []
        for _ in range(ns):
            s, o = _fstring(d, o)
            strs.append(s)
        NONE = 0xFFFFFFFF
        self.mount = mount

        def walk(di, prefix):
            while di != NONE:
                name, child, sibling, first_file = dirs[di]
                p = prefix + (strs[name] + "/" if name != NONE else "")
                fi = first_file
                while fi != NONE:
                    fname, nxt, user = files[fi]
                    self.index[p + strs[fname]] = user
                    fi = nxt
                walk(child, p)
                di = sibling
        walk(0, "")

    def read_chunk(self, number):
        off, length = self.offlen[number]
        first = off // self.block_size
        last = (off + length - 1) // self.block_size
        if self._f is None:
            self._f = open(self.ucas_path, "rb")
        out = bytearray()
        for bi in range(first, last + 1):
            boff, csize, usize, m = self.blocks[bi]
            self._f.seek(boff)
            raw = self._f.read(csize)
            if m == 0:
                out += raw
            elif self.methods[m - 1].lower() == "zlib":
                out += zlib.decompress(raw)
            else:
                raise ValueError("unsupported compression " + self.methods[m - 1])
        start = off - first * self.block_size
        return bytes(out[start:start + length])

    def read(self, path):
        return self.read_chunk(self.index[path])

    def close(self):
        if self._f:
            self._f.close()
            self._f = None
