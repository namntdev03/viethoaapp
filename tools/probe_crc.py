import glob, zlib, struct
import UnityPy

AA = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data\StreamingAssets\aa"
want = {"coreassets_assets_localization_": 0x48734e7b, "coreassets_assets_localizationatlas_": 0x0f1fc1b7}

cat = open(AA + r"\catalog.bin", "rb").read()
for k, v in want.items():
    print(k, hex(v), "occurrences in catalog.bin at:", [hex(i) for i in range(len(cat) - 3) if cat[i:i+4] == struct.pack("<I", v)])

for k, v in want.items():
    p = glob.glob(AA + r"\StandaloneWindows64\\" + k + "*.bundle")[0]
    raw = open(p, "rb").read()
    print("\n", k, "file size", len(raw), "crc32(file)=", hex(zlib.crc32(raw)))
    env = UnityPy.load(raw)
    bf = env.file
    print("  bundle attrs:", [a for a in dir(bf) if not a.startswith("_")][:40])
    # try concatenated uncompressed node data
    try:
        data = bytes(bf.decompressed_data) if hasattr(bf, "decompressed_data") else None
    except Exception as e:
        data = None
    if data is not None:
        print("  decompressed len", len(data), "crc32=", hex(zlib.crc32(data)))
    for name, f in bf.files.items():
        try:
            b = bytes(f.get_raw_data()) if hasattr(f, "get_raw_data") else None
        except Exception:
            b = None
        if b:
            print("  node", name, len(b), "crc32=", hex(zlib.crc32(b)))
