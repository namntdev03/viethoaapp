import os, struct
def machine(p):
    try:
        d = open(p, "rb").read(4096); pe = struct.unpack_from("<I", d, 0x3c)[0]
        return struct.unpack_from("<H", d, pe + 4)[0]
    except Exception:
        return None
roots = [r"D:\Steam\steamapps\common", r"C:\Windows\WinSxS", r"C:\Windows\SysWOW64", r"C:\Windows\System32"]
found = []
for r in roots:
    for dp, dn, fn in os.walk(r):
        for f in fn:
            if f.lower() == "d3dx9_43.dll":
                p = os.path.join(dp, f); found.append((p, machine(p), os.path.getsize(p)))
for p, m, s in found:
    print(f"{hex(m) if m else m}  {s:>9}  {p}")
print("x86 copies:", [p for p, m, s in found if m == 0x14c])
