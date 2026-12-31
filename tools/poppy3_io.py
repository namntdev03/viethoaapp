"""Poppy Playtime Chapter 3 (UE 5.1): read its containers. Read only, nothing is written into the game.

IoStore TOC version 5 adds two perfect-hash tables in front of the block list, and the data is Oodle compressed
(pyooz, build-time only). The paks beside them are plain (not encrypted) and hold the loose files.

    python tools/poppy3_io.py            list every file into work/poppy3/files.txt
"""
import collections
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iostore  # noqa: E402
import poppy_pak  # noqa: E402

GAME = r"D:\steam\steamapps\common\Poppy Playtime\PoppyPlaytime_Chapter3\Playtime_Chapter3"
PAKS = GAME + r"\Content\Paks"
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "poppy3")


class Container(iostore.IoStore):
    def __init__(self, utoc_path):
        self.path = utoc_path
        self.ucas_path = os.path.splitext(utoc_path)[0] + ".ucas"
        with open(utoc_path, "rb") as f:
            b = f.read()
        if b[:16] != b"-==--==--==--==-":
            raise ValueError("not a .utoc file")
        self.version = b[16]
        (hdr, n, nblocks, _, nmeth, meth_len, self.block_size, dir_size,
         self.partitions) = struct.unpack_from("<9I", b, 20)
        self.container_id, = struct.unpack_from("<Q", b, 56)
        self.flags = b[80]
        seeds, = struct.unpack_from("<I", b, 84)
        unhashed, = struct.unpack_from("<I", b, 96)
        if self.flags & 2:
            raise ValueError("encrypted container")
        o = hdr
        self.chunk_ids = [b[o + i * 12:o + i * 12 + 12] for i in range(n)]
        o += n * 12
        self.offlen = [(int.from_bytes(b[o + i * 10:o + i * 10 + 5], "big"),
                        int.from_bytes(b[o + i * 10 + 5:o + i * 10 + 10], "big")) for i in range(n)]
        o += n * 10
        o += 4 * seeds + 4 * unhashed
        self.blocks = []
        for i in range(nblocks):
            w = b[o + i * 12:o + i * 12 + 12]
            self.blocks.append((int.from_bytes(w[0:5], "little"), int.from_bytes(w[5:8], "little"),
                                int.from_bytes(w[8:11], "little"), w[11]))
        o += nblocks * 12
        self.methods = [b[o + i * meth_len:o + (i + 1) * meth_len].split(b"\0")[0].decode() for i in range(nmeth)]
        o += nmeth * meth_len
        if self.flags & 4:
            sig, = struct.unpack_from("<I", b, o)
            o += 4 + sig * 2 + nblocks * 20
        self.index = {}
        if self.flags & 8 and dir_size:
            self._parse_dir(b[o:o + dir_size])
        self._f = None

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
            elif self.methods[m - 1].lower() == "oodle":
                out += poppy_pak.oodle(raw, usize)
            else:
                raise ValueError("unsupported compression " + self.methods[m - 1])
        start = off - first * self.block_size
        return bytes(out[start:start + length])


def containers():
    for name in sorted(os.listdir(PAKS)):
        if name.endswith(".utoc") and name != "global.utoc" and not name.startswith("AAA_"):
            yield Container(os.path.join(PAKS, name))


def paks():
    for name in sorted(os.listdir(PAKS)):
        if name.endswith(".pak") and not name.startswith("AAA_"):
            yield name, poppy_pak.Pak(os.path.join(PAKS, name), b"\0" * 32)        # nothing is encrypted


if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True)
    with open(os.path.join(WORK, "files.txt"), "w", encoding="utf-8") as out:
        for c in containers():
            name = os.path.basename(c.path)
            for path, number in sorted(c.index.items()):
                out.write("%s\t%s\t%s\t%d\n" % (name, c.mount, path, c.offlen[number][1]))
            print(name, len(c.index), "files", c.methods)
        for name, p in paks():
            for path, e in sorted(p.entries.items()):
                out.write("%s\t\t%s\t%d\n" % (name, path, e["usize"]))
            print(name, len(p.entries), "files",
                  collections.Counter(os.path.splitext(k)[1] for k in p.entries).most_common(6))
