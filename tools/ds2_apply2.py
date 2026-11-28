"""Apply a prepared container as the replacement of a DS2DAT0 entry (journalled, reversible). usage: <entry index> <container file> <journal file>"""
import os, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
DAT = r"D:\Steam\steamapps\common\Dead Space 2\DS2DAT0.DAT"
idx, src, journal = int(sys.argv[1]), sys.argv[2], sys.argv[3]
data = open(src, "rb").read()
before = os.path.getsize(DAT)
off, size = ds2lib.patch_entry(DAT, idx, data, journal)
big = ds2lib.Big(DAT)
back = big.read(idx)
print(f"entry {idx}: new at {off:#x} size {size:#x}; archive {before} -> {os.path.getsize(DAT)} | content ok: {back[:len(data)] == data} | header size ok: {int.from_bytes(open(DAT, 'rb').read(8)[4:8], 'little') == os.path.getsize(DAT)}")
