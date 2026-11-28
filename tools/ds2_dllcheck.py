import os, struct
names = ['DSOUND.dll', 'WS2_32.dll', 'WINMM.dll', 'KERNEL32.dll', 'USER32.dll', 'GDI32.dll', 'ADVAPI32.dll', 'SHELL32.dll', 'ole32.dll',
         'OLEAUT32.dll', 'VERSION.dll', 'IMM32.dll', 'DINPUT8.dll', 'd3d9.dll', 'd3dx9_43.dll', 'IPHLPAPI.DLL', 'XINPUT1_3.dll']
def machine(p):
    try:
        d = open(p, "rb").read(4096)
        pe = struct.unpack_from("<I", d, 0x3c)[0]
        return struct.unpack_from("<H", d, pe + 4)[0]
    except Exception as e:
        return f"ERR {e}"
bad = []
for n in names:
    p = os.path.join(r"C:\Windows\SysWOW64", n)
    m = machine(p)
    flag = "" if m == 0x14c else "   <-- NOT 32-bit"
    if flag: bad.append(n)
    print(f"{n:16s} machine={m if isinstance(m, str) else hex(m)}{flag}")
g = r"D:\Steam\steamapps\common\Dead Space 2"
for n in ("activation.x86.dll", "activation.x64.dll"):
    print(f"game\\{n:20s} machine={hex(machine(os.path.join(g, n)))}")
print("32-bit mismatch:", bad or "none")
for n in ("d3dx9_43.dll", "XINPUT1_3.dll"):
    p = os.path.join(r"C:\Windows\SysWOW64", n)
    print(n, "size", os.path.getsize(p))
