"""Poppy Playtime Chapter 1: recover the pak AES key from the game's own executable (read only).

The pak index is AES-256-ECB encrypted. UE4 compiles the key into the shipping exe, either as a run of
`mov dword [reg+off], imm32` or as 32 constant bytes. Every candidate is tried on the first index block,
which must decrypt to the mount point "../../../".   Output: work/poppy/aes_key.txt
"""
import ctypes
import os
import re
import struct
import sys
from ctypes import wintypes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aes_win  # noqa: E402

GAME = r"D:\steam\steamapps\common\Poppy Playtime\WindowsNoEditor\Poppy_Playtime"
EXE = GAME + r"\Binaries\Win64\Poppy_Playtime-Win64-Shipping.exe"
PAK = GAME + r"\Content\Paks\pakchunk0-WindowsNoEditor.pak"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "poppy", "aes_key.txt")


def first_block(pak):
    with open(pak, "rb") as f:
        f.seek(-221, 2)
        tail = f.read()
        m = tail.find(struct.pack("<I", 0x5A6F12E1))
        _, off, _ = struct.unpack_from("<IQQ", tail, m + 4)
        f.seek(off)
        return f.read(16)


def mov_runs(exe):
    """keys written as eight 32-bit immediates"""
    pat = re.compile(rb"\xC7[\x00-\x03\x06\x07\x40-\x47\x84\x80-\x83\x85-\x87]")
    positions = [m.start() for m in pat.finditer(exe)]

    def decode(p):
        modrm = exe[p + 1]
        mod, rm = modrm >> 6, modrm & 7
        n = 2
        if mod != 3 and rm == 4:
            n += 1
        n += 1 if mod == 1 else 4 if (mod == 2 or (mod == 0 and rm == 5)) else 0
        return exe[p + n:p + n + 4], p + n + 4

    for start in positions:
        parts, p = [], start
        while len(parts) < 8:
            imm, nxt = decode(p)
            parts.append(imm)
            q = -1
            for gap in range(0, 9):
                if nxt + gap + 1 < len(exe) and pat.match(exe, nxt + gap):
                    q = nxt + gap
                    break
            if q < 0:
                break
            p = q
        if len(parts) == 8:
            yield b"".join(parts)


def constants(exe):
    """keys stored as plain bytes in a data section (8-byte aligned)"""
    pe_off, = struct.unpack_from("<I", exe, 0x3C)
    nsec, = struct.unpack_from("<H", exe, pe_off + 6)
    opt, = struct.unpack_from("<H", exe, pe_off + 20)
    for i in range(nsec):
        s = pe_off + 24 + opt + i * 40
        name = exe[s:s + 8].rstrip(b"\0")
        size, raw = struct.unpack_from("<II", exe, s + 16)
        if name in (b".rdata", b".data"):
            for o in range(raw, raw + size - 32, 8):
                yield exe[o:o + 32]


def find(exe_path=EXE, pak_path=PAK):
    block = first_block(pak_path)
    exe = open(exe_path, "rb").read()
    seen = set()
    for label, gen in (("mov", mov_runs(exe)), ("const", constants(exe))):
        n = 0
        for key in gen:
            n += 1
            if key in seen or len(set(key)) < 16:
                continue
            seen.add(key)
            if aes_win.decrypt(key, block)[4:13] == b"../../../":
                print(label, "key found after", n, "candidates")
                return key
        print(label, ":", n, "candidates, no key")
    raise SystemExit("key not found")


CHAPTER2 = r"D:\steam\steamapps\common\Poppy Playtime\WindowsNoEditor\Playtime_Prototype4"


if __name__ == "__main__":
    if sys.argv[1:] == ["2"]:
        OUT = os.path.join(os.path.dirname(OUT), "aes_key2.txt")
        key = find(CHAPTER2 + r"\Binaries\Win64\Playtime_Prototype4-Win64-Shipping.exe",
                   CHAPTER2 + r"\Content\Paks\Playtime_Prototype4-WindowsNoEditor.pak")
    else:
        key = find()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w").write(key.hex())
    print("saved to", OUT)
