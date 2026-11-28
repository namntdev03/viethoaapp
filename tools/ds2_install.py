"""Install / remove the Vietnamese localisation of Dead Space 2 (journalled, fully reversible).
  python ds2_install.py install   -> appends work/final/{fonts,lh2}_container.bin to DS2DAT0.DAT and repoints entries #618 / #1796
  python ds2_install.py restore   -> truncates DS2DAT0.DAT back to the original (uses the journals written by install)
  python ds2_install.py status
The original DS2DAT0.DAT has MD5 55809FF163BFE9334BEC26BECBC85857 (2145060192 bytes)."""
import hashlib, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ds2lib
G = r"D:\Steam\steamapps\common\Dead Space 2"
DAT = os.path.join(G, "DS2DAT0.DAT")
W = r"D:\viethoagame\work"
J = {618: W + r"\ds2_install_618.json", 1796: W + r"\ds2_install_1796.json"}
SRC = {618: W + r"\final\fonts_container.bin", 1796: W + r"\final\lh2_container.bin"}
ORIG_MD5, ORIG_SIZE = "55809FF163BFE9334BEC26BECBC85857", 2145060192


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""): h.update(b)
    return h.hexdigest().upper()


def running():
    return "deadspace2.exe" in subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower()


cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
if cmd == "status":
    print("size", os.path.getsize(DAT), "| original size:", os.path.getsize(DAT) == ORIG_SIZE, "| journals:", [os.path.exists(j) for j in J.values()])
elif cmd == "install":
    assert not running(), "close Dead Space 2 first"
    assert os.path.getsize(DAT) == ORIG_SIZE and md5(DAT) == ORIG_MD5, "DS2DAT0.DAT is not the original (restore first)"
    for idx in (618, 1796):
        off, size = ds2lib.patch_entry(DAT, idx, open(SRC[idx], "rb").read(), J[idx])
        print(f"entry {idx}: appended at {off:#x}, {size:#x} bytes")
    print("installed; archive size", os.path.getsize(DAT))
elif cmd == "restore":
    assert not running(), "close Dead Space 2 first"
    for idx in (1796, 618):                       # reverse order of installation
        if os.path.exists(J[idx]):
            ds2lib.restore_from_journal(J[idx]); os.remove(J[idx])
    ok = os.path.getsize(DAT) == ORIG_SIZE and md5(DAT) == ORIG_MD5
    print("restored; matches the original:", ok)
else:
    print(__doc__)
