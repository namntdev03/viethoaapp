import os, struct, sys
exe = r"D:\Steam\steamapps\common\Dead Space 2\deadspace2.exe"
d = open(exe, "rb").read()
pe = struct.unpack_from("<I", d, 0x3c)[0]
machine = struct.unpack_from("<H", d, pe + 4)[0]
nsec = struct.unpack_from("<H", d, pe + 6)[0]
opt = pe + 24
magic = struct.unpack_from("<H", d, opt)[0]
print("machine", hex(machine), "(0x14c = 32-bit x86)", "| PE magic", hex(magic))
dd = opt + (96 if magic == 0x10b else 112)
imp_rva, imp_size = struct.unpack_from("<II", d, dd + 8)
secs = []
sp = opt + struct.unpack_from("<H", d, pe + 20)[0]
for i in range(nsec):
    name, vs, va, rs, ro = struct.unpack_from("<8sIIII", d, sp + 40 * i)
    secs.append((va, vs, ro, rs))
def off(rva):
    for va, vs, ro, rs in secs:
        if va <= rva < va + max(vs, rs): return rva - va + ro
dlls = []
p = off(imp_rva)
while True:
    oft, ts, fc, nr, ft = struct.unpack_from("<IIIII", d, p)
    if not nr: break
    n = d[off(nr):].split(b"\0")[0].decode("latin1"); dlls.append(n); p += 20
print("imports:", dlls)
sysw = r"C:\Windows\SysWOW64"; sys32 = r"C:\Windows\System32"
gamedir = os.path.dirname(exe)
for n in dlls:
    where = [w for w, base in (("game", gamedir), ("SysWOW64", sysw)) if os.path.exists(os.path.join(base, n))]
    print(f"  {n:22s} -> {where or 'NOT FOUND (x86)'}")
