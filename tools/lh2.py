"""Dead Space 2 LCH2 localisation file: header(0x20) | N ids (u32 LE, ascending) | N offsets (u32 LE, absolute) | UTF-8 pool."""
import struct


def parse(data):
    assert data[:4] == b"LCH2", "not LCH2"
    total = struct.unpack_from("<I", data, 4)[0]
    n = struct.unpack_from("<I", data, 0x10)[0]
    ids = list(struct.unpack_from(f"<{n}I", data, 0x20))
    offs = list(struct.unpack_from(f"<{n}I", data, 0x20 + 4 * n))
    texts = []
    for o in offs:
        e = data.index(b"\x00", o)
        texts.append(data[o:e].decode("utf-8"))
    return {"header": bytes(data[:0x20]), "ids": ids, "offs": offs, "texts": texts, "total": total,
            "pool_start": 0x20 + 8 * n}


def patch(data, doc, changes):
    """Minimal edit: keep the original file byte-for-byte, append each changed string at the end of the pool and
    repoint only that entry's offset. `changes` maps entry index -> new text."""
    n = len(doc["ids"])
    assert doc["total"] == len(data)
    out = bytearray(data)
    for i, t in changes.items():
        new_off = len(out)
        out += t.encode("utf-8") + b"\x00"
        struct.pack_into("<I", out, 0x20 + 4 * n + 4 * i, new_off)
    struct.pack_into("<I", out, 4, len(out))
    return bytes(out)


def build(doc, texts=None):
    """Rebuild the file. `texts` (list of N strings) overrides doc['texts']. Equal strings share one pool slot,
    in order of their first use by the ORIGINAL offsets (keeps the original layout when nothing changes)."""
    texts = texts if texts is not None else doc["texts"]
    n = len(doc["ids"])
    order = sorted(range(n), key=lambda i: doc["offs"][i])       # original layout order
    slot, pool, new_off = {}, bytearray(), [0] * n
    base = doc["pool_start"]
    for i in order:
        t = texts[i]
        if t not in slot:
            slot[t] = base + len(pool)
            pool += t.encode("utf-8") + b"\x00"
        new_off[i] = slot[t]
    total = base + len(pool)
    head = bytearray(doc["header"])
    struct.pack_into("<I", head, 4, total)
    return bytes(head) + struct.pack(f"<{n}I", *doc["ids"]) + struct.pack(f"<{n}I", *new_off) + bytes(pool)
