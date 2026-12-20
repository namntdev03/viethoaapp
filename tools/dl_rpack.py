"""Doc kho RP6L (.rpack) cua Dying Light 1."""
import struct, zlib, sys

class RPack:
    def __init__(self, path):
        self.path = path
        f = open(path, 'rb'); self.f = f
        h = f.read(36)
        (sig, self.ver, self.comp, np_, ns, nf, fnsz, nfn, self.block) = struct.unpack('<4sIIIIIIII', h)
        assert sig == b'RP6L', sig
        self.mult = 16 if self.ver == 4 else 1
        self.sections = [struct.unpack('<BBBBIIII', f.read(20)) for _ in range(ns)]
        self.parts = [struct.unpack('<BBHIII', f.read(16)) for _ in range(np_)]
        self.files = [struct.unpack('<BBBBII', f.read(12)) for _ in range(nf)]
        offs = struct.unpack('<%dI' % nf, f.read(4 * nf))
        chunk = f.read(fnsz)
        self.names = [chunk[o:chunk.index(b'\0', o)].decode('latin1') for o in offs]
        self._sec = {}

    def section_data(self, i):
        if i not in self._sec:
            t, a, b, c, off, unp, pk, u = self.sections[i]
            self.f.seek(off * self.mult)
            if pk:
                self._sec[i] = zlib.decompress(self.f.read(pk))
            else:
                self._sec[i] = None  # doc theo tung part
        return self._sec[i]

    def part_bytes(self, pi):
        si, u1, fi, off, size, u2 = self.parts[pi]
        d = self.section_data(si)
        if d is not None:
            return d[off:off + size]
        self.f.seek((self.sections[si][4] + off) * self.mult)
        return self.f.read(size)

    def file_parts(self, i):
        n, u1, ft, u2, fidx, first = self.files[i]
        return [self.part_bytes(first + k) for k in range(n)]

if __name__ == '__main__':
    r = RPack(sys.argv[1])
    print('ver', r.ver, 'comp', hex(r.comp), 'block', r.block)
    for s in r.sections: print('sec', [hex(x) for x in s])
    for i, (n, u1, ft, u2, fidx, first) in enumerate(r.files):
        parts = [r.parts[first + k] for k in range(n)]
        print(i, hex(ft), r.names[i], [(p[0], p[3], p[4]) for p in parts])
