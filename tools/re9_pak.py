"""Read-only reader for RE Engine KPKA archives (Resident Evil Requiem, version 4.2).

Layout, as implemented by the open-source ree-pak-rs project (not copied from it):
    header 16 B | entry table (48 B each, obfuscated when feature 0x08) | optional
    u32 (0x10) | optional 9 B (0x04) | 128 B key (0x08) | chunk table (0x20) | data
Nothing here writes to a game file.

    python tools/re9_pak.py survey "<game folder>"
    python tools/re9_pak.py text "<game folder>" work/re9/msg
"""
import collections
import os
import struct
import subprocess
import sys
import zlib

MODULUS = int.from_bytes(bytes.fromhex(
    "7D0BF8C17C23FD3BD47516D23321D81071F97CD13493BA7726FCAB2CEEDAD91C89E7297BDD8AAE5039B6016D21895DA5"
    "A13EA2C08C93133665EBE8DF06176796062BAC23ED8CB78B90ADEA71C440449D1C7BBAC4B62DD6D24B62D626FC742007"
    "ECE3599AE6AFB9A8358BE0E8D3CD4565B091C4951BF3231EC671CF3E352D6BE300"), "little")
EXPONENT = 0x10001

F_EXTRA9, F_ENCRYPTED, F_EXTRA_U32, F_CHUNKS = 0x04, 0x08, 0x10, 0x20
CHUNK_INDEX = 1 << 24

Entry = collections.namedtuple("Entry", "lower upper offset csize usize attr checksum")


def unscramble_table(table, wrapped_key):
    key = pow(int.from_bytes(wrapped_key, "little"), EXPONENT, MODULUS).to_bytes(129, "little")
    period = 256 * 29                       # lcm(256, 32, 29): the key stream repeats
    stream = bytes((i + key[i % 32] * key[i % 29]) & 0xFF for i in range(period))
    stream = (stream * (len(table) // period + 1))[:len(table)]
    return (int.from_bytes(table, "little") ^ int.from_bytes(stream, "little")).to_bytes(len(table), "little")


class Pak:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            head = f.read(16)
            magic, major, minor, features, count, self.fingerprint = struct.unpack("<4sBBHII", head)
            if magic != b"KPKA" or major != 4:
                raise ValueError("not a KPKA v4 archive: %s" % path)
            if features & ~(F_EXTRA9 | F_ENCRYPTED | F_EXTRA_U32 | F_CHUNKS):
                raise ValueError("unknown archive features 0x%04x" % features)
            self.version, self.features, self.count = (major, minor), features, count
            table = f.read(count * 48)
            if features & F_EXTRA_U32:
                f.read(4)
            if features & F_EXTRA9:
                f.read(9)
            if features & F_ENCRYPTED:
                table = unscramble_table(table, f.read(128))
            self.block_size, self.chunks = 0, []
            if features & F_CHUNKS:
                self.block_size, n = struct.unpack("<II", f.read(8))
                high, prev = 0, 0
                for low, meta in struct.iter_unpack("<II", f.read(8 * n)):
                    if low < prev:          # offsets are stored as 32 bits and wrap
                        high += 1 << 32
                    prev = low
                    self.chunks.append((high | low, meta >> 10))
            self.data_start = f.tell()
        self.entries = [Entry(*e) for e in struct.iter_unpack("<IIQQQQQ", table)]


_NODE_ZSTD = r"""
const zlib = require('zlib'); let buf = Buffer.alloc(0), need = -1;
process.stdin.on('data', d => { buf = Buffer.concat([buf, d]);
  for (;;) {
    if (need < 0) { if (buf.length < 4) return; need = buf.readUInt32LE(0); buf = buf.subarray(4); }
    if (buf.length < need) return;
    let out; try { out = zlib.zstdDecompressSync(buf.subarray(0, need)); } catch (e) { out = null; }
    buf = buf.subarray(need); need = -1;
    const n = Buffer.alloc(4); n.writeUInt32LE(out ? out.length : 0xFFFFFFFF);
    process.stdout.write(n); if (out) process.stdout.write(out);
  } });
"""


class Zstd:
    """Decompressor for research on this PC: Python 3.12 has no zstd, Node 22.15+ does."""

    def __init__(self):
        self.proc = subprocess.Popen(["node", "-e", _NODE_ZSTD], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def __call__(self, data):
        self.proc.stdin.write(struct.pack("<I", len(data)) + data)
        self.proc.stdin.flush()
        n = struct.unpack("<I", self.proc.stdout.read(4))[0]
        if n == 0xFFFFFFFF:
            raise ValueError("bad zstd frame")
        return self.proc.stdout.read(n)


def read_entry(pak, f, entry, zstd):
    """The entry's bytes as the game sees them. f is pak.path opened for reading."""
    if (entry.attr >> 16) & 0xFF:
        raise ValueError("per-file encryption is not handled")
    if entry.attr & CHUNK_INDEX:
        want = entry.usize or entry.csize
        out, i = bytearray(), entry.offset
        while len(out) < want:
            start, length = pak.chunks[i]
            f.seek(start)
            raw = f.read(length)
            out += raw if length == pak.block_size else zstd(raw)
            i += 1
        return bytes(out[:want])
    f.seek(entry.offset)
    raw = f.read(entry.csize)
    kind = entry.attr & 0xF
    if kind == 2:
        return zstd(raw)
    if kind == 1:
        return zlib.decompress(raw, -15)
    return raw


def merged(game_dir):
    """{(lower, upper): (pak, entry)} as the game resolves it: later archives win."""
    table = {}
    for path in paks(game_dir):
        pak = Pak(path)
        for e in pak.entries:
            table[(e.lower, e.upper)] = (pak, e)
    return table


def extract_text(game_dir, out_dir, limit=16 << 20):
    """Save every message file (magic GMSG at offset 4) under out_dir."""
    os.makedirs(out_dir, exist_ok=True)
    zstd, handles, found, failed, big = Zstd(), {}, 0, collections.Counter(), 0
    items = sorted(merged(game_dir).items(), key=lambda kv: (kv[1][0].path, kv[1][1].offset))
    for n, ((lower, upper), (pak, e)) in enumerate(items):
        if n % 20000 == 0:
            print("  %d/%d, message files so far %d" % (n, len(items), found), flush=True)
        if max(e.usize, e.csize) > limit:
            big += 1
            continue
        f = handles.get(pak.path) or handles.setdefault(pak.path, open(pak.path, "rb"))
        if not e.attr & (CHUNK_INDEX | 0xF):          # stored as is: peek before reading it all
            f.seek(e.offset)
            if f.read(8)[4:8] != b"GMSG":
                continue
        try:
            data = read_entry(pak, f, e, zstd)
        except (ValueError, IndexError, zlib.error) as err:
            failed[str(err)] += 1
            continue
        if data[4:8] == b"GMSG":
            found += 1
            with open(os.path.join(out_dir, "%08x%08x.msg" % (upper, lower)), "wb") as out:
                out.write(data)
    print("files %d | message files %d | skipped as large %d | unreadable %s" % (len(items), found, big, dict(failed)))


def paks(game_dir):
    """Base archives and their patches, lowest priority first."""
    names = [n for n in os.listdir(game_dir) if n.startswith("re_chunk_000") and n.endswith(".pak")]
    return [os.path.join(game_dir, n) for n in sorted(names, key=lambda n: (".sub_" in n, len(n), n))]


def survey(game_dir):
    for path in paks(game_dir):
        p = Pak(path)
        size = os.path.getsize(path)
        comp = collections.Counter(e.attr & 0xF for e in p.entries)
        enc = collections.Counter((e.attr >> 16) & 0xFF for e in p.entries)
        chunked = sum(1 for e in p.entries if e.attr & CHUNK_INDEX)
        other = collections.Counter(e.attr & ~(0xF | 0xFF0000 | CHUNK_INDEX) for e in p.entries)
        bad = sum(1 for e in p.entries
                  if (e.attr & CHUNK_INDEX and e.offset >= len(p.chunks))
                  or (not e.attr & CHUNK_INDEX and (e.offset < p.data_start or e.offset + e.csize > size)))
        print("%s  v%d.%d features 0x%04x entries %d" % (os.path.basename(path), *p.version, p.features, p.count))
        print("   compression %s  encryption %s  chunked %d (chunks %d, block %d)  other bits %s  out of range %d"
              % (dict(comp), dict(enc), chunked, len(p.chunks), p.block_size, dict(other.most_common(4)), bad))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "survey":
        survey(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "text":
        extract_text(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
