"""Leaf plugin through the server API: read-only status on the minimal fake copy, isolated state."""
import json, os, subprocess, sys, time, urllib.request
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
FAKE = SCR + r"\fake_game\Leaf it Alone"
assert os.path.isdir(FAKE + r"\Leaf it Alone_Data"), "fake copy missing"
open(FAKE + r"\Leaf it Alone.exe", "wb").write(b"MZ")
env = dict(os.environ, LOCALAPPDATA=SCR + r"\leaf_state", USERPROFILE=SCR + r"\leaf_user")
p = subprocess.Popen([sys.executable, "-I", r"D:\viethoagame\app\server.py", "--no-window"], env=env, stdout=subprocess.PIPE, text=True, cwd=SCR)
base, tok = p.stdout.readline().strip().split("/?t=")
def call(method, path, body=None):
    req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Token": tok, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)
print("set dir:", call("POST", "/api/games/leaf-it-alone/dir", {"path": FAKE}))
t = time.time(); s1 = call("GET", "/api/games/leaf-it-alone/status"); d1 = time.time() - t
t = time.time(); s2 = call("GET", "/api/games/leaf-it-alone/status"); d2 = time.time() - t
print("status:", s1["state"], "|", s1["detail"], f"| first {d1*1000:.0f} ms, cached {d2*1000:.0f} ms")
assert s1["state"] == "clean" and s1 == s2
print("PASS leaf status via manager (clean originals), cache works")
call("POST", "/api/quit", {})
