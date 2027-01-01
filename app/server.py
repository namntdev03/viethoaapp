"""Viet Hoa Manager - local web UI server.

Run:  pythonw server.py   (VietHoa.bat does this)
Binds to 127.0.0.1 only, requires a per-run token on every API call and checks
the Host header, so web pages in your browser cannot drive it.
"""
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import paths, plugins, registry, store, tasks, update  # noqa: E402
from core.plugins import PatchError  # noqa: E402

TOKEN = secrets.token_hex(24)
PORT = 0
LAST_PING = [time.time()]
SEEN_PING = [False]
_tables = {}
_tables_lock = threading.Lock()
_plugin_cache = {}


# --------------------------------------------------------------- self update
# Everything the updater touches, in one place (the tests swap these for local stand-ins)
UPDATER = {"info": update.build_info(paths.APP_DIR), "fetch": update.http_fetch, "launch": update.launch,
           "quit": lambda: os._exit(0), "target": os.path.dirname(sys.executable),
           "work": os.path.join(paths.STATE_ROOT, "update"), "cache": None}
APP_TASK = "app"
CHECK_EVERY = 3600                       # seconds; GitHub limits how often an address may ask


def update_check(force=False):
    cached = UPDATER["cache"]
    if force or not cached or time.time() - cached[0] > CHECK_EVERY:
        info = UPDATER["info"]
        cached = UPDATER["cache"] = (time.time(), update.check(info["version"], info["repo"], UPDATER["fetch"]))
    return cached[1]


def start_update():
    if tasks.any_running():
        raise PatchError("Đang cài hoặc gỡ Việt hóa. Hãy đợi xong rồi cập nhật.")
    if not UPDATER["info"]["repo"]:
        raise PatchError("Bản này không tự cập nhật (đang chạy từ mã nguồn hoặc build trên máy).")
    found = update_check(force=True)
    if not found["available"]:
        raise PatchError(found["error"] or "Bạn đang dùng bản mới nhất.")
    release, ready = found["release"], []

    def run(log):
        try:
            folder = update.stage(release, UPDATER["work"], UPDATER["fetch"], log)
        except update.UpdateError as e:
            raise PatchError(str(e))
        UPDATER["launch"](os.path.join(folder, update.EXE), "--apply-update", UPDATER["target"], str(os.getpid()))
        log("Đang khởi động lại…")
        ready.append(True)

    def finished():
        if ready:                                    # the new copy is waiting for this program to leave
            threading.Timer(1.0, UPDATER["quit"]).start()

    return {"task": tasks.start(APP_TASK, "update", run, on_finish=finished).id}


def apply_update(target, pid):
    """Run by the freshly downloaded copy: replace the installed app with itself."""
    try:
        update.apply(os.path.dirname(sys.executable), target, pid)
        return 0
    except Exception as e:      # noqa: BLE001
        os.makedirs(paths.STATE_ROOT, exist_ok=True)
        with open(os.path.join(paths.STATE_ROOT, "update.log"), "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {e}\n")
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(e), "VietHoaGame", 0x10)
        return 1


def clean_downloads():
    if not tasks.any_running():
        shutil.rmtree(UPDATER["work"], ignore_errors=True)


# ------------------------------------------------------------------ helpers
def table_for(profile):
    with _tables_lock:
        t = _tables.get(profile["id"])
        if t is None:
            t = _tables[profile["id"]] = store.Table(registry.translation_path(profile))
        else:
            t.reload_if_changed()
        return t


def plugin_for(profile):
    key = profile["id"]
    p = _plugin_cache.get(key)
    if p is None or p.profile is not profile and p.profile != profile:
        p = _plugin_cache[key] = plugins.get_plugin(profile)
    return p


def profile_or_404(gid):
    p = registry.get_profile(gid)
    if not p:
        raise KeyError("Không tìm thấy game.")
    return p


def public_profile(p):
    pl = plugin_for(p)
    t = table_for(p)
    d = pl.locate()
    return {
        "id": p["id"], "name": p["name"], "plugin": p["plugin"], "plugin_label": pl.label,
        "accent": p.get("accent", "#22C55E"), "summary": p.get("summary", ""),
        "how_to": p.get("how_to", []), "notes": p.get("notes", []),
        "parts": p.get("parts", []), "safety": pl.safety,
        "builtin": p["_builtin"], "game_dir": d, "steam_appid": p.get("steam_appid", ""),
        # a released app has no translation table: the numbers come with the package description
        "stats": pl.data.stats() or t.stats(), "options": p.get("options", {}),
        "has_art": bool(registry.steam_art(p.get("steam_appid"), "hero")
                        or registry.steam_art(p.get("steam_appid"), "capsule")),
    }


def free_gb(folder):
    """Whole gigabytes left on the drive holding `folder` (whole, so the page is not redrawn at every poll)."""
    try:
        return int(shutil.disk_usage(folder).free // 2 ** 30)
    except OSError:
        return None


def pick_path(kind, start=None):
    """Native folder/file dialog (tkinter) - returns a path or ''."""
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        if kind == "folder":
            r = filedialog.askdirectory(initialdir=start or None, parent=root,
                                        title="Chọn thư mục game")
        else:
            r = filedialog.askopenfilename(initialdir=start or None, parent=root,
                                           title="Chọn tệp ngôn ngữ trong game")
    finally:
        root.destroy()
    return os.path.normpath(r) if r else ""


# --------------------------------------------------------------------- API
class Api:
    def route(self, method, path, query, body):
        parts = [p for p in path.split("/") if p][1:]      # drop 'api'
        if method == "GET" and parts == ["ping"]:
            LAST_PING[0] = time.time()
            SEEN_PING[0] = True
            return {"ok": True, "busy": tasks.any_running()}
        if method == "POST" and parts == ["quit"]:
            threading.Timer(0.3, lambda: os._exit(0)).start()
            return {"ok": True}
        if method == "POST" and parts == ["settings"]:
            if body.get("theme") in ("dark", "light", "system"):
                registry.set_setting("theme", body["theme"])      # used to paint the window frame on the next launch
            width = body.get("side_width")
            if type(width) is int and 260 <= width <= 480:       # the sidebar as the player dragged it
                registry.set_setting("side_width", width)
            return {"ok": True}
        if method == "POST" and parts == ["pick"]:
            return {"path": pick_path(body.get("kind", "folder"), body.get("start"))}
        if method == "GET" and parts == ["update"]:
            return {k: v for k, v in update_check(force=bool(query.get("force"))).items() if k != "release"}
        if method == "POST" and parts == ["update"]:
            return start_update()
        if method == "GET" and parts == ["games"]:
            return [public_profile(p) for p in registry.list_profiles()]
        if method == "POST" and parts == ["games"]:
            return self.create_game(body)
        if method == "POST" and parts == ["probe"]:
            return self.probe(body)
        if parts[:1] == ["tasks"] and method == "GET":
            t = tasks.get(int(parts[1]))
            if not t:
                raise KeyError("Không có tác vụ.")
            return t.snapshot(int(query.get("since", ["0"])[0]))
        if parts[:1] == ["games"] and len(parts) >= 2:
            return self.game(method, parts[1], parts[2:], query, body)
        raise KeyError("Không có API này.")

    # ------------------------------------------------------------ per game
    def game(self, method, gid, rest, query, body):
        p = profile_or_404(gid)
        pl = plugin_for(p)
        tbl = table_for(p)
        if method == "GET" and not rest:
            return public_profile(p)
        if method == "DELETE" and not rest:
            if p["_builtin"]:
                raise PatchError("Không thể xóa game có sẵn.")
            registry.delete_user_profile(gid)
            _plugin_cache.pop(gid, None)
            _tables.pop(gid, None)
            return {"ok": True}
        if method == "GET" and rest == ["status"]:
            d = pl.locate()
            out = {"found": bool(d), "game_dir": d, "running": False, "state": "nogame",
                   "detail": "Chưa tìm thấy game", "note": "", "build": ""}
            if d:
                out.update(pl.status(d))
                out["build"] = out.get("build") or registry.steam_build_id(d, p.get("steam_appid"))
                out["free_gb"] = free_gb(d)
                out["patched"] = out["state"] == "patched"      # stays known while the game is running
                out["running"] = pl.running()
                if out["running"]:
                    out["state"] = "running"
                    out["detail"] = "Hãy thoát game trước khi cài hoặc gỡ Việt hóa."
            return out
        if method == "POST" and rest == ["dir"]:
            d = os.path.normpath(body.get("path", ""))
            if not pl.valid_dir(d):
                raise PatchError("Thư mục này không phải thư mục cài đặt của game.")
            registry.set_game_dir(gid, d)
            return {"ok": True, "game_dir": d}
        if method == "POST" and rest in (["install"], ["restore"]):
            if tasks.running(APP_TASK):
                raise PatchError("App đang cập nhật. Hãy đợi app khởi động lại.")
            d = pl.locate()
            if not d:
                raise PatchError("Chưa chọn thư mục game.")
            kind = rest[0]
            opts = {k: True for k in getattr(pl, "install_options", ()) if body.get(k) is True}   # what the player agreed to
            fn = (lambda log: pl.install(d, log, **opts)) if kind == "install" else (lambda log: pl.restore(d, log))
            t = tasks.start(gid, kind, fn, on_finish=pl.invalidate)
            return {"task": t.id}
        if method == "GET" and rest == ["strings"]:
            cols = tbl.as_columns()
            cols["stats"] = tbl.stats()
            return cols
        if method == "GET" and rest == ["summary"]:
            return {"stats": pl.data.stats() or tbl.stats(), "groups": tbl.groups()}
        if method == "PUT" and rest == ["strings"]:
            n = tbl.update(body.get("changes", {}))
            return {"saved": n, "stats": tbl.stats()}
        if method == "POST" and rest == ["import"]:
            n = tbl.merge_csv(body.get("csv", ""))
            return {"imported": n, "stats": tbl.stats()}
        if method == "POST" and rest == ["open"]:
            what = body.get("what")
            d = pl.locate()
            if what == "game":
                appid = p.get("steam_appid")
                if appid:
                    os.startfile(f"steam://rungameid/{appid}")
                elif d and p.get("exe"):
                    subprocess.Popen([os.path.join(d, p["exe"])], cwd=d)
                else:
                    raise PatchError("Không biết cách mở game này.")
            elif what == "folder" and d:
                os.startfile(d)
            elif what == "translation":
                os.startfile(registry.translation_path(p))
            else:
                raise PatchError("Không mở được.")
            return {"ok": True}
        raise KeyError("Không có API này.")

    # -------------------------------------------------------------- wizard
    def probe(self, body):
        d = body.get("game_dir", "")
        target = body.get("target", "")
        fmt = body.get("format") or ("json" if target.lower().endswith(".json") else "properties")
        if not os.path.isdir(d):
            raise PatchError("Thư mục game không tồn tại.")
        full = os.path.normpath(os.path.join(d, target)) if not os.path.isabs(target) else os.path.normpath(target)
        if not os.path.isfile(full):
            raise PatchError("Không thấy tệp ngôn ngữ.")
        rel = os.path.relpath(full, d)
        if rel.startswith(".."):
            raise PatchError("Tệp ngôn ngữ phải nằm trong thư mục game.")
        from core.plugins import text_table
        try:
            pairs = text_table.extract(full, fmt)
        except Exception as e:      # noqa: BLE001
            raise PatchError(f"Không đọc được tệp ({fmt}): {e}")
        return {"relative": rel.replace("\\", "/"), "format": fmt, "count": len(pairs),
                "sample": [{"key": k, "text": v[:80]} for k, v in pairs[:6]]}

    def create_game(self, body):
        name = (body.get("name") or "").strip()
        if not name:
            raise PatchError("Hãy nhập tên game.")
        info = self.probe(body)
        if info["count"] == 0:
            raise PatchError("Tệp này không có chuỗi chữ nào để dịch.")
        pid = registry.new_profile_id(name)
        exe = (body.get("exe") or "").strip()
        profile = {
            "id": pid, "name": name, "plugin": "text_table",
            "steam_appid": (body.get("steam_appid") or "").strip(),
            "install_dir": os.path.basename(os.path.normpath(body["game_dir"])),
            "exe": exe, "translation": "strings_vi.csv", "accent": body.get("accent") or "#38BDF8",
            "summary": f"Tệp ngôn ngữ: {info['relative']}",
            "options": {"target": info["relative"], "format": info["format"]},
            "how_to": ["Dịch ở tab “Bản dịch”.", "Thoát game rồi bấm “Cài Việt hóa”.",
                       "Mở game; nếu game có chọn ngôn ngữ, chọn ngôn ngữ của tệp này."],
            "notes": ["Chỉ thay nội dung chữ trong tệp ngôn ngữ; khóa và cấu trúc giữ nguyên.",
                      "Tệp gốc được sao lưu tự động và có thể khôi phục."],
        }
        d = registry.save_user_profile(profile)
        from core.plugins import text_table
        full = os.path.join(body["game_dir"], info["relative"])
        store.create(os.path.join(d, "strings_vi.csv"), text_table.extract(full, info["format"]))
        registry.set_game_dir(pid, os.path.normpath(body["game_dir"]))
        return {"id": pid}


API = Api()


# ----------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "VietHoa/2"

    def log_message(self, *a):
        pass

    def _send(self, code, data, ctype="application/json; charset=utf-8", extra=None):
        if not isinstance(data, (bytes, bytearray)):
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if not extra or "Cache-Control" not in extra:
            self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _host_ok(self):
        return self.headers.get("Host", "") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def _handle(self, method):
        if not self._host_ok():
            return self._send(403, {"error": "Forbidden"})
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/api/"):
            if self.headers.get("X-Token") != TOKEN:
                return self._send(401, {"error": "Thiếu token"})
            body = {}
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                try:
                    body = json.loads(self.rfile.read(n).decode("utf-8"))
                except ValueError:
                    return self._send(400, {"error": "JSON không hợp lệ"})
            try:
                if method == "GET" and re.fullmatch(r"/api/games/[^/]+/export", u.path):
                    p = profile_or_404(u.path.split("/")[3])
                    data = open(registry.translation_path(p), "rb").read()
                    return self._send(200, data, "text/csv; charset=utf-8", {
                        "Content-Disposition": f'attachment; filename="{p["id"]}-vi.csv"'})
                if method == "GET" and re.fullmatch(r"/api/games/[^/]+/art", u.path):
                    p = profile_or_404(u.path.split("/")[3])
                    kind = urllib.parse.parse_qs(u.query).get("kind", ["hero"])[0]
                    f = registry.steam_art(p.get("steam_appid"), kind)
                    if not f:
                        return self._send(404, {"error": "Không có ảnh"})
                    return self._send(200, open(f, "rb").read(),
                                      mimetypes.guess_type(f)[0] or "image/jpeg",
                                      {"Cache-Control": "private, max-age=3600"})
                res = API.route(method, u.path, urllib.parse.parse_qs(u.query), body)
                return self._send(200, res)
            except KeyError as e:
                return self._send(404, {"error": str(e).strip("'\"")})
            except PatchError as e:
                return self._send(400, {"error": str(e)})
            except Exception as e:      # noqa: BLE001
                return self._send(500, {"error": f"Lỗi máy chủ: {e}"})
        if method != "GET":
            return self._send(405, {"error": "Method not allowed"})
        rel = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
        full = os.path.normpath(os.path.join(paths.WEB_DIR, rel))
        if not full.startswith(paths.WEB_DIR + os.sep) or not os.path.isfile(full):
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self._send(200, open(full, "rb").read(), ctype)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")


# ---------------------------------------------------------------- startup
def find_browser():
    cands = [
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
    ]
    return next((c for c in cands if os.path.isfile(c)), None)


def wants_dark_frame():
    """Dark when the user picked the dark theme, or 'follow system' while Windows apps use dark mode."""
    theme = registry.get_setting("theme", "system")
    if theme in ("dark", "light"):
        return theme == "dark"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def open_window(url, size=(1280, 820)):
    exe = find_browser()
    if exe:
        os.makedirs(paths.WINDOW_PROFILE, exist_ok=True)
        args = [exe, f"--app={url}", f"--user-data-dir={paths.WINDOW_PROFILE}",
                f"--window-size={size[0]},{size[1]}", "--no-first-run", "--disable-features=Translate"]
        if wants_dark_frame():
            args.append("--force-dark-mode")       # dark title bar (min / max / close) to match the dark app
        subprocess.Popen(args)
    else:
        import webbrowser
        webbrowser.open(url)


def shell_ok():
    """Own frameless window (title bar drawn by the app) when pywebview + WebView2 are available."""
    if os.environ.get("VIETHOA_EDGE"):
        return False
    try:
        from core import shell
        return shell.available()
    except Exception:
        return False


def saved_look():
    """What the page needs before it can draw: each launch has a new port, so the page's own storage starts empty."""
    return f"&th={registry.get_setting('theme', 'system')}&sw={registry.get_setting('side_width', 300)}"


def show_window(url):
    """Show the app window. Returns when the window is closed (own window) or right away (Edge fallback)."""
    if shell_ok():
        from core import shell
        try:
            shell.run(url + saved_look())
            return
        except Exception as e:                                 # noqa: BLE001
            print("Cửa sổ riêng lỗi, dùng Edge:", e, flush=True)
    open_window(url)


def existing_server():
    try:
        info = json.load(open(paths.SERVER_INFO, encoding="utf-8"))
        req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/ping",
                                     headers={"X-Token": info["token"]})
        with urllib.request.urlopen(req, timeout=1.5) as r:
            if json.load(r).get("ok"):
                return info
    except Exception:
        pass
    return None


def watchdog():
    start = time.time()
    while True:
        time.sleep(3)
        idle = time.time() - LAST_PING[0]
        if tasks.any_running():
            continue
        if (SEEN_PING[0] and idle > 25) or (not SEEN_PING[0] and time.time() - start > 120):
            os._exit(0)


def selftest(out_path):
    """For the packaged app (tools/build_app.py): load every part it needs and write the result to out_path."""
    import importlib
    report = {"ok": True, "build": UPDATER["info"], "libraries": {}, "games": {}, "web": {}}

    def check(section, name, fn):
        try:
            report[section][name] = fn() or "ok"
        except Exception as e:      # noqa: BLE001
            report["ok"] = False
            report[section][name] = f"FAIL {type(e).__name__}: {e}"

    for name in ("tkinter", "webview", "clr", "PIL.Image", "lz4.block", "etcpak", "texture2ddecoder",
                 "UnityPy", "UnityPy.helpers.Tpk", "UnityPy.export.Texture2DConverter", "engine", "i2parse"):
        check("libraries", name, lambda: importlib.import_module(name) and None)

    def game(p):
        info = public_profile(p)
        package = plugin_for(p).data.meta
        data = os.path.join(p["_dir"], "data")
        files = sorted(os.listdir(data)) if os.path.isdir(data) else []
        out = {"stats": info["stats"], "found": bool(info["game_dir"])}
        if package:
            out["package"] = {"asset": package["asset"], "size": package["size"], "files": sorted(package["files"])}
        else:
            out["data_files"] = files
        return out

    for p in registry.list_profiles():
        check("games", p["id"], lambda: game(p))
    for name in ("index.html", "app.js", "app.css", "logo.svg", "favicon.ico"):
        check("web", name, lambda: os.path.getsize(os.path.join(paths.WEB_DIR, name)))
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    return report["ok"]


def main(open_ui=True):
    global PORT
    if sys.stdout is None or sys.stderr is None:           # pythonw: keep errors in a log file
        os.makedirs(paths.STATE_ROOT, exist_ok=True)
        log = open(os.path.join(paths.STATE_ROOT, "server.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
    info = existing_server()
    if info and open_ui:
        show_window(f"http://127.0.0.1:{info['port']}/?t={info['token']}")
        return
    srv = ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("VIETHOA_PORT", "0"))), Handler)
    PORT = srv.server_address[1]
    os.makedirs(paths.STATE_ROOT, exist_ok=True)
    json.dump({"port": PORT, "token": TOKEN, "pid": os.getpid()},
              open(paths.SERVER_INFO, "w", encoding="utf-8"))
    threading.Thread(target=watchdog, daemon=True).start()
    if getattr(sys, "frozen", False):                          # leftovers of an earlier update
        later = threading.Timer(30, clean_downloads)
        later.daemon = True
        later.start()
    print(f"http://127.0.0.1:{PORT}/?t={TOKEN}", flush=True)
    if open_ui and shell_ok():
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        show_window(f"http://127.0.0.1:{PORT}/?t={TOKEN}")        # blocks until the window is closed
        while tasks.any_running():                                # never stop in the middle of an install / restore
            time.sleep(0.5)
        os._exit(0)
    if open_ui:
        open_window(f"http://127.0.0.1:{PORT}/?t={TOKEN}")
    srv.serve_forever()


if __name__ == "__main__":
    if "--apply-update" in sys.argv:
        at = sys.argv.index("--apply-update")
        sys.exit(apply_update(sys.argv[at + 1], int(sys.argv[at + 2])))
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest(sys.argv[sys.argv.index("--selftest") + 1]) else 1)
    main(open_ui="--no-window" not in sys.argv)
