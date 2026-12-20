"""Chuyen anh DXT5 (dang 19) cua rpack Dying Light <-> PIL."""
import struct, io
from PIL import Image

def dds_header(w, h, fourcc=b'DXT5', linear=None):
    flags = 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000
    pf = struct.pack('<II4sIIIII', 32, 0x4, fourcc, 0, 0, 0, 0, 0)
    hdr = struct.pack('<IIIIIII44s', 124, flags, h, w, linear or w * h, 0, 1, b'\0' * 44) + pf + struct.pack('<IIIII', 0x1000, 0, 0, 0, 0)
    return b'DDS ' + hdr

def decode_dxt5(px, w, h):
    return Image.open(io.BytesIO(dds_header(w, h) + px)).convert('RGBA')
