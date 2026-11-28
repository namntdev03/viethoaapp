import UnityPy, struct

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data"
env = UnityPy.load(GAME + r"\resources.assets")
obj = next(o for o in env.objects if o.path_id == 482)
raw = obj.get_raw_data()
print("size", len(raw))
open(r"D:\viethoagame\tools\i2_482.bin", "wb").write(raw)

def hexdump(b, off, n):
    for i in range(off, min(off + n, len(b)), 16):
        chunk = b[i:i+16]
        print(f"{i:06x}  {chunk.hex(' '):<48}  " + "".join(chr(c) if 32 <= c < 127 else "." for c in chunk))

hexdump(raw, 0, 640)
