import glob, zlib, struct, lz4.block, lzma

AA = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data\StreamingAssets\aa\StandaloneWindows64"
want = {"coreassets_assets_localization_": 0x48734e7b, "coreassets_assets_localizationatlas_": 0x0f1fc1b7}


def cstr(b, o):
    e = b.index(0, o)
    return b[o:e], e + 1


def dec(data, flags, usize):
    c = flags & 0x3F
    if c == 0:
        return data
    if c == 1:
        props = data[:5]
        return lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=[
            {"id": lzma.FILTER_LZMA1, "lc": props[0] % 9, "lp": (props[0] // 9) % 5, "pb": (props[0] // 45),
             "dict_size": struct.unpack("<I", props[1:5])[0]}]).decompress(data[5:], max_length=usize)
    if c in (2, 3):
        return lz4.block.decompress(data, uncompressed_size=usize)
    raise ValueError(c)


def parse(raw):
    sig, o = cstr(raw, 0)
    ver = struct.unpack(">I", raw[o:o+4])[0]; o += 4
    _, o = cstr(raw, o); _, o = cstr(raw, o)
    size, cbi, ubi, flags = struct.unpack(">QIII", raw[o:o+20]); o += 20
    hdr_end = o
    if ver >= 7:
        o = (o + 15) & ~15
    if flags & 0x80:
        bi = raw[len(raw) - cbi:]
        data_off = o
    else:
        bi = raw[o:o+cbi]; data_off = o + cbi
    if ver >= 7 and (flags & 0x200):
        data_off = (data_off + 15) & ~15
    info = dec(bi, flags, ubi)
    n = struct.unpack(">I", info[16:20])[0]
    blocks = []
    p = 20
    for _ in range(n):
        u, c, f = struct.unpack(">IIH", info[p:p+10]); p += 10
        blocks.append((u, c, f))
    out = b""; q = data_off
    for u, c, f in blocks:
        out += dec(raw[q:q+c], f, u); q += c
    return ver, flags, info, out, blocks


for k, v in want.items():
    p = glob.glob(AA + "\\" + k + "*.bundle")[0]
    raw = open(p, "rb").read()
    ver, flags, info, data, blocks = parse(raw)
    print(k, "ver", ver, "flags", hex(flags), "blocks", blocks, "data", len(data))
    print("  want", hex(v))
    print("  crc32(data)        ", hex(zlib.crc32(data)))
    print("  crc32(info+data)   ", hex(zlib.crc32(info + data)))
    print("  crc32(file)        ", hex(zlib.crc32(raw)))
    print("  adler32(data)      ", hex(zlib.adler32(data)))
