"""Writer for small uncompressed UE4.27 IoStore patch containers (.utoc/.ucas, TOC version 3) plus a v3 .pak writer.
The layout was verified byte-for-byte against a container produced by UnrealPak (see tools/grounded_verify_writer.py)."""
import hashlib
import struct
import zlib

BLOCK = 65536
MAGIC = b"-==--==--==--==-"


def _fstr(s):
    b = s.encode("ascii") + b"\0"
    return struct.pack("<i", len(b)) + b


def dir_index(paths, mount="../../../"):
    """paths: list of (path, user_data). Returns the serialized FIoDirectoryIndexResource."""
    NONE = 0xFFFFFFFF
    strings, sidx = [], {}

    def sid(s):
        if s not in sidx:
            sidx[s] = len(strings)
            strings.append(s)
        return sidx[s]

    dirs = [[NONE, NONE, NONE, NONE]]          # name, first child, next sibling, first file
    files = []                                 # name, next, user
    children = {}                              # (dir index, name) -> dir index

    def get_dir(parent, name):
        key = (parent, name)
        if key in children:
            return children[key]
        dirs.append([sid(name), NONE, NONE, NONE])
        di = len(dirs) - 1
        children[key] = di
        # append as last child of parent
        if dirs[parent][1] == NONE:
            dirs[parent][1] = di
        else:
            c = dirs[parent][1]
            while dirs[c][2] != NONE:
                c = dirs[c][2]
            dirs[c][2] = di
        return di

    for path, user in paths:
        parts = path.split("/")
        d = 0
        for p in parts[:-1]:
            d = get_dir(d, p)
        files.append([sid(parts[-1]), NONE, user])
        fi = len(files) - 1
        if dirs[d][3] == NONE:
            dirs[d][3] = fi
        else:
            c = dirs[d][3]
            while files[c][1] != NONE:
                c = files[c][1]
            files[c][1] = fi
    out = bytearray(_fstr(mount))
    out += struct.pack("<I", len(dirs))
    for d in dirs:
        out += struct.pack("<4I", *d)
    out += struct.pack("<I", len(files))
    for f in files:
        out += struct.pack("<3I", *f)
    out += struct.pack("<I", len(strings))
    for s in strings:
        out += _fstr(s)
    return bytes(out)


def chunk_hash(data):
    """FIoChunkHash as written by UnrealPak: SHA1 of the data zero-padded to 4096, padded with zeros to 32 bytes."""
    padded = data + b"\0" * (-len(data) % 4096)
    return hashlib.sha1(padded).digest() + b"\0" * 12


def build_container(chunks, paths, container_id, header_template):
    """chunks: list of (chunk_id: 12 bytes, data). paths: list of (path, chunk number).
    header_template: the 144-byte TOC header of a known-good container (reserved fields are copied from it).
    Returns (utoc_bytes, ucas_bytes)."""
    ucas = bytearray()
    offlen, blocks = [], []
    vpos = 0
    for cid, data in chunks:
        offlen.append((vpos, len(data)))
        nblk = (len(data) + BLOCK - 1) // BLOCK
        for i in range(nblk):
            part = data[i * BLOCK:(i + 1) * BLOCK]
            ucas += b"\0" * (-len(ucas) % 16)
            blocks.append((len(ucas), len(part), len(part), 0))
            ucas += part
        vpos += nblk * BLOCK
    ucas += b"\0" * (-len(ucas) % 16)
    di = dir_index(paths)
    hdr = bytearray(header_template)
    struct.pack_into("<I", hdr, 24, len(chunks))
    struct.pack_into("<I", hdr, 28, len(blocks))
    struct.pack_into("<I", hdr, 48, len(di))
    struct.pack_into("<Q", hdr, 56, container_id)
    utoc = bytearray(hdr)
    for cid, _ in chunks:
        utoc += cid
    for off, ln in offlen:
        utoc += off.to_bytes(5, "big") + ln.to_bytes(5, "big")
    for off, cs, us, m in blocks:
        utoc += off.to_bytes(5, "little") + cs.to_bytes(3, "little") + us.to_bytes(3, "little") + bytes([m])
    utoc += di
    for cid, data in chunks:
        utoc += chunk_hash(data) + b"\x01"
    return bytes(utoc), bytes(ucas)


# ---------------------------------------------------------------- .pak (version 3)
PAK_MAGIC = 0x5A6F12E1


def build_pak(files, mount="../../../", compress=False):
    """files: list of (relative path, bytes). Returns the .pak bytes. With compress, entries that shrink are stored
    as zlib blocks (version 3 layout: absolute block offsets)."""
    body = bytearray()
    index = bytearray(_fstr(mount) + struct.pack("<i", len(files)))
    for path, data in files:
        off = len(body)
        parts = []
        if compress and len(data) > BLOCK:
            parts = [zlib.compress(data[i:i + BLOCK], 9) for i in range(0, len(data), BLOCK)]
            if sum(map(len, parts)) > len(data) * 9 // 10:
                parts = []
        stored = b"".join(parts) if parts else data
        sha = hashlib.sha1(stored).digest()
        head = 8 * 3 + 4 + 20 + (4 + 16 * len(parts) if parts else 0) + 5
        blocks, at = bytearray(), off + head
        for part in parts:
            blocks += struct.pack("<qq", at, at + len(part))
            at += len(part)

        def rec(o):
            r = struct.pack("<QQQi", o, len(stored), len(data), 1 if parts else 0) + sha
            if parts:
                r += struct.pack("<i", len(parts)) + bytes(blocks)
            return r + struct.pack("<BI", 0, BLOCK if parts else 0)

        assert len(rec(0)) == head
        body += rec(0) + stored
        index += _fstr(path) + rec(off)
    idx_off = len(body)
    foot = struct.pack("<IIQQ", PAK_MAGIC, 3, idx_off, len(index)) + hashlib.sha1(bytes(index)).digest()
    return bytes(body) + bytes(index) + foot
