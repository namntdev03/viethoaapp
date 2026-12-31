"""Read Poppy Playtime Chapter 1's pak (version 11, AES encrypted index). Extraction only: the game is never
written to. The key comes from tools/poppy_key.py."""
import collections
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aes_win  # noqa: E402
import ue_pak  # noqa: E402

GAME = r"D:\steam\steamapps\common\Poppy Playtime\WindowsNoEditor\Poppy_Playtime"
PAKS = GAME + r"\Content\Paks"
WORK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "poppy")


def key():
    return bytes.fromhex(open(os.path.join(WORK, "aes_key.txt")).read().strip())


class Pak(ue_pak.Pak):
    def __init__(self, path, aes_key=None):
        self.path = path
        self.key = aes_key or key()
        self.f = open(path, "rb")
        self.f.seek(-221, 2)
        tail = self.f.read()
        m = tail.find(struct.pack("<I", ue_pak.MAGIC))
        self.version, idx_off, idx_size = struct.unpack_from("<IQQ", tail, m + 4)
        self.encrypted_index = tail[m - 1]
        self.methods = [tail[m + 44 + i * 32:m + 76 + i * 32].rstrip(b"\0").decode() for i in range(5)]
        self.entries = {}
        self._index_v11(self._blob(idx_off, idx_size))

    def _blob(self, off, size):
        self.f.seek(off)
        if not self.encrypted_index:
            return self.f.read(size)
        return aes_win.decrypt(self.key, self.f.read((size + 15) & ~15))[:size]

    def _index_v11(self, ib):
        mount, o = ue_pak._fstr(ib, 0)
        _, _ = struct.unpack_from("<iQ", ib, o)
        o += 12
        has_ph, = struct.unpack_from("<i", ib, o)
        o += 4
        if has_ph:
            o += 36
        has_full, = struct.unpack_from("<i", ib, o)
        o += 4
        assert has_full, "pak has no full directory index"
        fdi_off, fdi_size = struct.unpack_from("<QQ", ib, o)
        o += 36
        elen, = struct.unpack_from("<i", ib, o)
        o += 4
        enc = ib[o:o + elen]
        fd = self._blob(fdi_off, fdi_size)
        o = 0
        nd, = struct.unpack_from("<i", fd, o)
        o += 4
        for _ in range(nd):
            dname, o = ue_pak._fstr(fd, o)
            nf, = struct.unpack_from("<i", fd, o)
            o += 4
            for _ in range(nf):
                fname, o = ue_pak._fstr(fd, o)
                eoff, = struct.unpack_from("<i", fd, o)
                o += 4
                if eoff >= 0:
                    path = (mount + dname + fname).replace("../../../", "").lstrip("/")
                    self.entries[path] = self._decode(enc, eoff)

    def method(self, path):
        m = self.entries[path]["method"]
        return self.methods[m - 1] if m else ""

    def read(self, path):
        e = self.entries[path]
        start = e["offset"] + e["hdr"]
        self.f.seek(start)
        blocks = e["blocks"] if e["method"] else [e["usize"]]
        out = bytearray()
        for i, bs in enumerate(blocks):
            stored = (bs + 15) & ~15 if e["encrypted"] else bs
            raw = self.f.read(stored)
            if e["encrypted"]:
                raw = aes_win.decrypt(self.key, raw)[:bs]
            if not e["method"]:
                out += raw
            elif self.method(path) == "Zlib":
                out += zlib.decompress(raw)
            else:
                left = e["usize"] - len(out)
                out += oodle(raw, min(e["bsize"] or e["usize"], left))
        return bytes(out)


def oodle(raw, size):
    import ooz                       # pip install pyooz; build-time only, the app never needs it
    return ooz.decompress(raw, size)


if __name__ == "__main__":
    for name in ("pakchunk0-WindowsNoEditor.pak", "pakchunk0optional-WindowsNoEditor.pak"):
        p = Pak(os.path.join(PAKS, name))
        print(name, len(p.entries), "files")
        print(collections.Counter((p.method(k), e["encrypted"]) for k, e in p.entries.items()))
        with open(os.path.join(WORK, name + ".files.txt"), "w", encoding="utf-8") as out:
            for k in sorted(p.entries):
                e = p.entries[k]
                out.write("%s\t%d\t%s\t%d\n" % (k, e["usize"], p.method(k), e["encrypted"]))
