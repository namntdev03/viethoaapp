"""Dead Space 2 (PC) archive helpers: RefPack compressor, '3slo' container reader/writer, BIGH patching."""
import json
import os
import struct

import refpack

BLOCK = 0x20000


# ------------------------------------------------------------------ RefPack encoder
def _lit_cost(n):
    """Bytes needed to emit n pending literals followed by a stop code (n may be any size)."""
    q = n - (n % 4)
    return n + (-(-q // 112) if q else 0) + 1


def _emit_literals(out, data, a, n, keep_last):
    """Emit n literal bytes as run commands, leaving `keep_last` (0..3) bytes for the next command."""
    q = n - keep_last
    assert q % 4 == 0
    pos = a
    while q > 0:
        run = min(112, q)
        out.append(0xE0 + ((run - 4) >> 2))
        out += data[pos:pos + run]
        pos += run
        q -= run
    return pos


DEPTH = 24            # match-chain depth; build_container() varies it to move block boundaries (see Packer.fillers)


def _find_match(data, i, end, head, prev, window=131072, depth=None):
    depth = depth or DEPTH
    best_len, best_ref = 0, 0
    if i + 3 > end:
        return 0, 0
    key = data[i:i + 3]
    j = head.get(key, -1)
    chain = 0
    maxlen = min(1028, end - i)
    while j >= 0 and chain < depth:
        ref = i - j
        if ref > window:
            break
        l = 3
        while l < maxlen and data[j + l] == data[i + l]:
            l += 1
        if l > best_len:
            best_len, best_ref = l, ref
            if l == maxlen:
                break
        j = prev.get(j, -1)
        chain += 1
    return best_len, best_ref


def _match_cmd(lit, length, ref):
    r = ref - 1
    if length <= 10 and ref <= 1024:
        return bytes([((r >> 3) & 0x60) | ((length - 3) << 2) | lit, r & 0xFF])
    if length <= 67 and ref <= 16384:
        return bytes([0x80 | (length - 4), (lit << 6) | (r >> 8), r & 0xFF])
    return bytes([0xC0 | ((r >> 16) & 1) << 4 | (((length - 5) >> 8) & 3) << 2 | lit, (r >> 8) & 0xFF, r & 0xFF,
                  (length - 5) & 0xFF])


def compress_stream(data, start, max_stream, exact=False):
    """Compress data[start:] into a RefPack stream of at most `max_stream` bytes (incl. its 5-byte header).
    Returns (stream, consumed). With exact=True and the input not exhausted, the stream is padded
    (by splitting literal runs) to exactly max_stream bytes."""
    n = len(data)
    head, prev = {}, {}
    body = bytearray()
    i = start
    lit_start = start
    budget = max_stream - 5                      # bytes available after the 5-byte header

    def add_hash(p):
        if p + 3 <= n:
            k = data[p:p + 3]
            prev[p] = head.get(k, -1)
            head[k] = p

    while i < n:
        pend = i - lit_start
        # hand over to the exact-fit literal tail when we are close to the limit
        if len(body) + _lit_cost(pend + 1) + 8 > budget and exact:
            break
        length, ref = _find_match(data, i, n, head, prev)
        if length >= 5 or (length == 4 and ref <= 16384) or (length == 3 and ref <= 1024):
            k = pend % 4
            q = pend - k
            runs = -(-q // 112) if q else 0
            cmd = _match_cmd(k, length, ref)
            if len(body) + runs + len(cmd) + k + 1 > budget:
                if len(body) + _lit_cost(pend + 1) > budget:
                    break
                add_hash(i); i += 1
                continue
            _emit_literals(body, data, lit_start, pend, k)
            body += cmd + data[lit_start + q:lit_start + pend]
            for p in range(i, i + length):
                add_hash(p)
            i += length
            lit_start = i
        else:
            if len(body) + _lit_cost(pend + 1) > budget:
                break
            add_hash(i); i += 1
    pend = i - lit_start
    if exact and i < n:
        # exact fill: emit the pending literals + as many further literals as needed to hit `budget`
        target = budget - len(body)
        c = None
        for cand in range(min(pend + (n - i), target), -1, -1):
            if cand < pend:
                break
            q = cand - cand % 4
            lo = cand + (-(-q // 112) if q else 0) + 1
            hi = cand + q // 4 + 1
            if lo <= target <= hi:
                c = cand
                break
        if c is not None:
            q = c - c % 4
            runs_needed = target - c - 1
            # split q bytes into exactly runs_needed runs of 4..112 (multiples of 4)
            sizes = []
            left = q
            for r in range(runs_needed, 0, -1):
                take = min(112, left - 4 * (r - 1))
                sizes.append(take); left -= take
            pos = lit_start
            for s in sizes:
                body.append(0xE0 + ((s - 4) >> 2)); body += data[pos:pos + s]; pos += s
            tail = c % 4
            body.append(0xFC + tail); body += data[pos:pos + tail]
            consumed = lit_start + c - start
            stream = bytearray([0x10, 0xFB]) + consumed.to_bytes(3, "big") + body
            assert len(stream) == max_stream, (len(stream), max_stream)
            return bytes(stream), consumed
    # normal finish
    k = pend % 4
    q = pend - k
    if q:
        _emit_literals(body, data, lit_start, pend, k)
    body.append(0xFC + k)
    body += data[lit_start + q:lit_start + pend]
    consumed = i - start
    stream = bytearray([0x10, 0xFB]) + consumed.to_bytes(3, "big") + body
    assert len(stream) <= max_stream, (len(stream), max_stream)
    return bytes(stream), consumed


# --------------------------------------------------------------- 3slo container
def read_container(blob):
    """-> (prefix12, [ {hdr: bytes (full header chunk), name, path, type, size, data} ])"""
    pos = 12
    files, cur = [], None
    while pos + 8 <= len(blob) and blob[pos:pos + 4] == b"COHS":
        ln = struct.unpack_from("<I", blob, pos + 4)[0]
        if ln < 8 or pos + ln > len(blob):
            break
        pl = blob[pos + 8:pos + ln]
        t = pl[:4]
        if t == b"RDHS":
            size = struct.unpack_from("<I", pl, 32)[0]
            strs = pl[36:].split(b"\0")
            cur = {"hdr": bytes(blob[pos:pos + ln]), "size": size, "name": strs[0].decode("latin1"),
                   "path": strs[1].decode("latin1") if len(strs) > 1 else "",
                   "type": strs[2].decode("latin1") if len(strs) > 2 else "", "parts": []}
            files.append(cur)
        elif t == b"kapR":
            n = struct.unpack_from("<I", pl, 4)[0]
            cur["parts"].append(refpack.decompress(pl[8:8 + n]))
        elif t == b"TADS":
            cur["parts"].append(bytes(pl[4:]))
        else:
            raise ValueError(f"unknown chunk tag {t!r} at {pos:#x}")
        pos += ln
    for f in files:
        f["data"] = b"".join(f.pop("parts"))
        if len(f["data"]) != f["size"]:
            f["data"] = f["data"][:f["size"]]
    return bytes(blob[:12]), files


class Packer:
    def __init__(self, prefix12, force_raw=False):
        self.out = bytearray(prefix12)
        self.force_raw = force_raw
        self.fillers = 0          # number of padding chunks that had to be invented (the game's own containers have none)
        self.split_raw = []       # small raw files cut in two by a block boundary (the game's own containers have none)

    def _room(self):
        r = BLOCK - (len(self.out) % BLOCK)
        return r

    def _pad_filler(self, r):
        # zero filler chunk of exactly r bytes (r >= 12)
        self.fillers += 1
        self.out +=b"COHS" + struct.pack("<I", r) + b"TADS" + b"\0" * (r - 12)

    def add_file(self, hdr, data, next_hdr_len=0, raw=False):
        """Append a file: its header chunk (size field already patched) and data chunks."""
        hdr = bytearray(hdr)
        struct.pack_into("<I", hdr, 8 + 32, len(data))
        r = self._room()
        if r < len(hdr) + 13:
            # not enough space for header + a minimal data chunk: fill the block with an empty filler
            if r >= 12:
                self._pad_filler(r)
            else:
                raise RuntimeError("block tail too small for any chunk")
        self.out += hdr
        pos = 0
        n = len(data)
        small = n < 600 or self.force_raw or raw   # the game's own packer keeps files under ~600 bytes raw
        up4 = lambda k: (k + 3) & ~3              # every chunk (position and length) is 4-byte aligned in the original
        while pos < n:
            r = self._room()
            left = n - pos
            if small or r < 60:
                # raw chunk: at most r-12 bytes of data, must not leave an unusable remainder (1..11)
                take = min(left, r - 12)
                rem = r - 12 - take
                if 0 < rem < 12 + (next_hdr_len if take == left else 0) + 13 and take == left:
                    pass
                self.out += b"COHS" + struct.pack("<I", 12 + up4(take)) + b"TADS" + data[pos:pos + take] + b"\0" * (up4(take) - take)
                if small and pos == 0 and take < n:
                    self.split_raw.append(bytes(hdr))
                pos += take
                continue
            stream_cap = r - 16
            stream, used = compress_stream(data, pos, stream_cap, exact=False)
            if pos + used >= n:
                # finished within this block; if the leftover is awkward, pad the stream to fill the block exactly
                leftover = r - 16 - up4(len(stream))
                if 0 < leftover < len(hdr) + 13 + 12:
                    try:
                        stream, used = compress_stream(data, pos, stream_cap, exact=True)
                    except AssertionError:
                        pass
                self.out += b"COHS" + struct.pack("<I", 16 + up4(len(stream))) + b"kapR" + struct.pack("<I", len(stream)) + stream + b"\0" * (up4(len(stream)) - len(stream))
                pos += used
                continue
            # block is full: make the chunk fill it exactly
            stream, used = compress_stream(data, pos, stream_cap, exact=True)
            self.out += b"COHS" + struct.pack("<I", 16 + up4(len(stream))) + b"kapR" + struct.pack("<I", len(stream)) + stream + b"\0" * (up4(len(stream)) - len(stream))
            pos += used

    def finish(self):
        """End the container the way the game's own packer does: a 'FILL' marker ('LLIF' + u32 LE = number of
        bytes from the marker to the end of the 128 KB-aligned entry) followed by zero padding.
        Without it the game never finds the end of the container and hangs."""
        pad = (-len(self.out)) % BLOCK
        if 0 < pad < 8:
            pad += BLOCK
        if pad == 0:
            return bytes(self.out)
        return bytes(self.out) + b"LLIF" + struct.pack("<I", pad) + b"\0" * (pad - 8)


def build_container(prefix12, files, force_raw=False, compress_only=None):
    """compress_only: if given, a set of file paths allowed to be compressed (all others stored raw).
    Invented filler chunks make the game corrupt memory (it treats them as extra file data), so we retry with other
    compression settings -- which moves the 128 KB block boundaries -- until none is needed. Among those layouts one
    that cuts no small raw file in two is preferred; failing that, the one with the fewest such cuts."""
    global DEPTH
    saved = DEPTH
    best = None
    try:
        for depth in (24, 16, 32, 20, 28, 12, 36, 8, 40, 48, 64, 6, 10, 14, 18, 22, 26, 30, 34, 44, 56, 72, 96):
            DEPTH = depth
            p = Packer(prefix12, force_raw)
            try:
                for i, f in enumerate(files):
                    nxt = len(files[i + 1]["hdr"]) if i + 1 < len(files) else 0
                    p.add_file(f["hdr"], f["data"], nxt, raw=(compress_only is not None and f["path"] not in compress_only))
            except AssertionError:                  # an unlucky tail overflowed its block: try other settings
                continue
            if p.fillers == 0:
                if not p.split_raw:
                    return p.finish()
                fonts = sum(1 for h in p.split_raw if b"fonts" in h)
                if best is None or (fonts, len(p.split_raw)) < best[0]:
                    best = ((fonts, len(p.split_raw)), p.finish())
        if best:
            print("container layout: %d small file(s) cut by a block boundary, %d of them font files" % (best[0][1], best[0][0]))
            return best[1]
        raise RuntimeError("could not lay the container out without filler chunks")
    finally:
        DEPTH = saved


# --------------------------------------------------------------------- BIGH
class Big:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            head = f.read(16)
            self.count = struct.unpack(">I", head[8:12])[0]
            self.hdr = struct.unpack(">I", head[12:16])[0]
            self.raw = f.read(self.hdr)
        self.size = os.path.getsize(path)

    def entry(self, i):
        return struct.unpack(">III", self.raw[i * 12:(i + 1) * 12])

    def read(self, i):
        off, size, h = self.entry(i)
        with open(self.path, "rb") as f:
            f.seek(off)
            return f.read(size)


def patch_entry(path, index, new_data, journal_path, align=0x800):
    """Append new_data at end of the archive and repoint TOC entry `index`. Writes a journal first."""
    big = Big(path)
    off, size, h = big.entry(index)
    toc_pos = 16 + 12 * index
    with open(path, "rb") as f:
        f.seek(0)
        head16 = f.read(16)
        f.seek(toc_pos)
        toc12 = f.read(12)
    orig_len = os.path.getsize(path)
    new_off = (orig_len + align - 1) // align * align
    pad_len = (len(new_data) + 0x1FFFF) // 0x20000 * 0x20000
    new_len = new_off + pad_len
    if new_len > 0x7FFFFFFF:
        raise RuntimeError(f"archive would exceed 2 GiB: {new_len:#x}")
    journal = {"path": path, "orig_len": orig_len, "head16": head16.hex(), "toc_pos": toc_pos, "toc12": toc12.hex(),
               "index": index, "new_off": new_off, "new_size": pad_len}
    jl = []
    if os.path.exists(journal_path):
        jl = json.load(open(journal_path, encoding="utf-8"))
    if not any(j["path"] == path and j["orig_len"] == orig_len for j in jl):
        jl.append(journal)
    json.dump(jl, open(journal_path, "w", encoding="utf-8"), indent=1)
    with open(path, "r+b") as f:
        f.seek(orig_len)
        f.write(b"\0" * (new_off - orig_len))
        f.write(new_data + b"\0" * (pad_len - len(new_data)))
        f.flush(); os.fsync(f.fileno())
        f.seek(toc_pos)
        f.write(struct.pack(">III", new_off, pad_len, h))
        f.seek(4)
        f.write(struct.pack("<I", new_len))
        f.flush(); os.fsync(f.fileno())
    return new_off, pad_len


def restore_from_journal(journal_path):
    jl = json.load(open(journal_path, encoding="utf-8"))
    # undo in reverse order; the first entry of each path holds the original length/header
    done = set()
    for j in jl:
        p = j["path"]
        if p in done:
            continue
        done.add(p)
        with open(p, "r+b") as f:
            for jj in jl:
                if jj["path"] == p:
                    f.seek(jj["toc_pos"]); f.write(bytes.fromhex(jj["toc12"]))
            f.seek(0); f.write(bytes.fromhex(j["head16"]))
            f.truncate(j["orig_len"])
