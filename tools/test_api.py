"""API test on an ISOLATED state dir with a fake JSON-language game. Never touches the real game or state."""
import json, os, subprocess, sys, time, urllib.request, urllib.error, shutil

SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
STATE = SCR + r"\mgr_state"
FAKE = SCR + r"\fake_json_game"
shutil.rmtree(STATE, ignore_errors=True); shutil.rmtree(FAKE, ignore_errors=True)
os.makedirs(FAKE + r"\data\lang")
lang = {"menu": {"play": "Play", "quit": "Quit", "hint": "Press <b>{0}</b> to jump\\nTwice"},
        "items": ["Sword", "Shield"], "version": "1.2.3", "count": 5}
open(FAKE + r"\data\lang\en.json", "w", encoding="utf-8").write(json.dumps(lang, indent=2, ensure_ascii=False) + "\n")
open(FAKE + r"\Fake.exe", "wb").write(b"MZ")

env = dict(os.environ, LOCALAPPDATA=STATE, USERPROFILE=SCR + r"\mgr_user", VIETHOA_PORT="0")
p = subprocess.Popen([sys.executable, "-I", r"D:\viethoagame\app\server.py", "--no-window"], env=env,
                     stdout=subprocess.PIPE, text=True, cwd=SCR)
line = p.stdout.readline().strip()
url, tok = line.split("/?t=")
base = url
print("server:", base)

def call(method, path, body=None, raw=False, token=tok, host=None):
    req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Token": token, "Content-Type": "application/json", **({"Host": host} if host else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
            return r.status, (data if raw else json.loads(data))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")

ok = lambda cond, msg: print(("PASS " if cond else "FAIL ") + msg) or (cond or sys.exit(1))

# --- security
ok(call("GET", "/api/games", token="bad")[0] == 401, "wrong token rejected")
ok(call("GET", "/api/games", host="evil.com")[0] == 403, "foreign Host header rejected")
ok(urllib.request.urlopen(base + "/").status == 200, "index served")
try:
    urllib.request.urlopen(base + "/..%5C..%5Cengine.py"); ok(False, "path traversal blocked")
except urllib.error.HTTPError as e:
    ok(e.code in (403, 404), "path traversal blocked")

# --- builtin game listed
s, games = call("GET", "/api/games")
ok(s == 200 and any(g["id"] == "leaf-it-alone" for g in games), "builtin Leaf profile listed")
leaf = next(g for g in games if g["id"] == "leaf-it-alone")
ok(leaf["stats"]["total"] == 581 and leaf["stats"]["done"] == 581, "Leaf translation stats 581/581")

# --- new: per-group summary + Steam artwork (read-only, from the local Steam cache)
s, sm = call("GET", "/api/games/leaf-it-alone/summary")
ok(s == 200 and sm["stats"]["total"] == 581 and sum(g["total"] for g in sm["groups"]) == 581 and len(sm["groups"]) >= 10,
   f"summary groups add up to 581 ({len(sm['groups'])} groups)")
s, raw = call("GET", "/api/games/leaf-it-alone/art?kind=hero", raw=True)
ok(s == 200 and raw[:2] == b"\xff\xd8", "Steam hero artwork served as JPEG")
s, _ = call("GET", "/api/games/leaf-it-alone/art?kind=nope"); ok(s == 404, "unknown artwork kind -> 404")

# --- wizard: probe + create
s, pr = call("POST", "/api/probe", {"game_dir": FAKE, "target": FAKE + r"\data\lang\en.json"})
ok(s == 200 and pr["count"] == 5 and pr["relative"] == "data/lang/en.json", f"probe finds 5 text strings, skips numeric 'version' ({pr['count']})")
s, r = call("POST", "/api/games", {"name": "Fake Game", "game_dir": FAKE, "target": pr["relative"], "format": "json", "exe": "Fake.exe"})
ok(s == 200, f"create game ({r})"); gid = r["id"]
s, st = call("GET", f"/api/games/{gid}/status")
ok(st["state"] == "clean" and st["found"], f"new game status clean ({st['state']})")
s, d = call("GET", f"/api/games/{gid}/strings")
ok(d["keys"] == ["menu/play", "menu/quit", "menu/hint", "items/0", "items/1"], "strings listed in file order")

# --- install without translations must be refused
s, r = call("POST", f"/api/games/{gid}/install", {})
tid = r["task"]; time.sleep(1.0)
s, t = call("GET", f"/api/tasks/{tid}")
ok(t["state"] == "error" and "Chưa có chuỗi" in t["error"], "install refused when nothing translated")

# --- translate and install
tr = {"menu/play": "Chơi", "menu/quit": "Thoát", "menu/hint": "Nhấn <b>{0}</b> để nhảy\\nHai lần", "items/0": "Thanh kiếm"}
s, r = call("PUT", f"/api/games/{gid}/strings", {"changes": tr})
ok(s == 200 and r["saved"] == 4 and r["stats"]["done"] == 4, "save 4 translations")
s, r = call("POST", f"/api/games/{gid}/install", {}); tid = r["task"]
for _ in range(50):
    time.sleep(0.2); s, t = call("GET", f"/api/tasks/{tid}")
    if t["state"] != "running": break
ok(t["state"] == "done", "install ok: " + " | ".join(t["logs"][-3:]))
new = json.load(open(FAKE + r"\data\lang\en.json", encoding="utf-8"))
ok(new["menu"]["play"] == "Chơi" and new["items"] == ["Thanh kiếm", "Shield"] and new["version"] == "1.2.3" and new["count"] == 5,
   "game file: translated keys changed, everything else identical")
ok(list(new) == list(lang) and list(new["menu"]) == list(lang["menu"]), "key order preserved")
s, st = call("GET", f"/api/games/{gid}/status"); ok(st["state"] == "patched", "status patched")
s, r = call("POST", f"/api/games/{gid}/restore", {}); tid = r["task"]
for _ in range(50):
    time.sleep(0.2); s, t = call("GET", f"/api/tasks/{tid}")
    if t["state"] != "running": break
ok(t["state"] == "done", "restore ok")
ok(json.load(open(FAKE + r"\data\lang\en.json", encoding="utf-8")) == lang, "restored file equals original")
s, st = call("GET", f"/api/games/{gid}/status"); ok(st["state"] == "clean", "status clean after restore")

# --- game updated underneath -> restore must refuse
call("PUT", f"/api/games/{gid}/strings", {"changes": tr})
s, r = call("POST", f"/api/games/{gid}/install", {}); time.sleep(1.5)
open(FAKE + r"\data\lang\en.json", "w", encoding="utf-8").write(json.dumps({"menu": {"play": "NEW"}}))
s, r = call("POST", f"/api/games/{gid}/restore", {}); time.sleep(1.2); s, t = call("GET", f"/api/tasks/{r['task']}")
ok(t["state"] == "error" and "đã đổi" in t["error"], "restore refused when game file changed after patch")
# --- csv export / delete / builtin protection
s, raw = call("GET", f"/api/games/{gid}/export", raw=True); ok(s == 200 and raw.startswith(b"\xef\xbb\xbfterm,english,vietnamese"), "csv export")
s, r = call("DELETE", "/api/games/leaf-it-alone"); ok(s == 400, "builtin game cannot be deleted")
s, r = call("DELETE", f"/api/games/{gid}"); ok(s == 200, "custom game deleted")
call("POST", "/api/quit", {})
print("ALL API TESTS PASSED")
