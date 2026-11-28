"""Apply a prepared container as the replacement of DS2DAT0 entry 1796 (journalled, reversible)."""
import hashlib, os, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib
G = r"D:\Steam\steamapps\common\Dead Space 2"
DAT = os.path.join(G, "DS2DAT0.DAT")
JOURNAL = r"D:\viethoagame\work\ds2_journal.json"
src = sys.argv[1]
data = open(src, "rb").read()
before = os.path.getsize(DAT)
off, size = ds2lib.patch_entry(DAT, 1796, data, JOURNAL)
print(f"patched: new entry at {off:#x} size {size:#x}; archive {before} -> {os.path.getsize(DAT)} bytes")
# verify through the archive's own TOC
big = ds2lib.Big(DAT)
o, s, h = big.entry(1796)
back = big.read(1796)
print("TOC now points to", hex(o), s, "| content matches what we wrote:", back[:len(data)] == data, "| header size field ok:",
      int.from_bytes(open(DAT, 'rb').read(8)[4:8], 'little') == os.path.getsize(DAT))
