"""Native app window: a frameless WebView2 window (pywebview) with a title bar drawn by the page itself,
so the min / max / close buttons follow the app's light / dark theme.

Windows keeps a thick sizing frame (WS_THICKFRAME) so the edges can still be dragged, and the DWM caption / border
colours are set to the page colour so no stray frame line is visible."""
import ctypes
import os
import threading
import time

from . import paths

_user32 = ctypes.windll.user32
_dwm = ctypes.windll.dwmapi
GWL_STYLE = -16
WS_CAPTION, WS_THICKFRAME, WS_MINIMIZEBOX, WS_MAXIMIZEBOX, WS_SYSMENU = 0xC00000, 0x40000, 0x20000, 0x10000, 0x80000
SWP_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020          # NOSIZE | NOMOVE | NOZORDER | NOACTIVATE | FRAMECHANGED


def available():
    try:
        import webview  # noqa: F401
        return True
    except Exception:
        return False


def _log(msg):
    """Tiny debug trace (only when VIETHOA_SHELL_LOG is set)."""
    p = os.environ.get("VIETHOA_SHELL_LOG")
    if p:
        try:
            with open(p, "a", encoding="utf-8") as f:
                f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
        except Exception:
            pass


def _colorref(hex_color):
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return r | (g << 8) | (b << 16)


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def _window_rect(h):
    """(x, y, width, height) of the whole window including its sizing frame."""
    r = _RECT()
    _user32.GetWindowRect(h, ctypes.byref(r))
    return (r.left, r.top, r.right - r.left, r.bottom - r.top)


class WindowApi:
    """Methods callable from the page as pywebview.api.<name>()."""

    def __init__(self):
        self._win = None
        self._maximized = False
        self._normal = None

    def _hwnd(self):
        return self._win.native.Handle.ToInt32()

    # Plain Win32 calls: pywebview's restore() re-applies a size computed without our sizing frame, so the
    # window shrank by 14 px every maximize / restore cycle.
    def minimize(self):
        _log("minimize")
        h = self._hwnd()
        if not _user32.IsZoomed(h):
            self._normal = _window_rect(h)
        _user32.ShowWindow(h, 6)                                 # SW_MINIMIZE

    def toggle_maximize(self):
        h = self._hwnd()
        zoomed = bool(_user32.IsZoomed(h))
        _log("toggle_maximize, zoomed=%s" % zoomed)
        try:
            if zoomed:
                _user32.ShowWindow(h, 9)                         # SW_RESTORE
                n = self._normal
                if n:                                            # WinForms restores the client size: put the frame back
                    _user32.SetWindowPos(h, 0, n[0], n[1], n[2], n[3], 0x0004 | 0x0010)
            else:
                self._normal = _window_rect(h)
                self._set_maximized_bounds(h)
                _user32.ShowWindow(h, 3)                         # SW_MAXIMIZE
        except Exception as e:
            _log("toggle_maximize error: %r" % e)
        self._maximized = bool(_user32.IsZoomed(h))
        return self._maximized

    def _set_maximized_bounds(self, h):
        """Maximise to the monitor's work area (not over the taskbar). The sizing frame hangs 'frame' px outside
        the visible area on every side, like any native maximised window."""
        from System.Drawing import Rectangle
        from System.Windows.Forms import Screen
        r, c = _window_rect(h), _RECT()
        _user32.GetClientRect(h, ctypes.byref(c))
        frame = max(0, (r[2] - c.right) // 2)
        wa = Screen.FromHandle(self._win.native.Handle).WorkingArea
        self._win.native.MaximizedBounds = Rectangle(wa.X - frame, wa.Y - frame, wa.Width + 2 * frame, wa.Height + 2 * frame)

    def is_maximized(self):
        h = self._hwnd()
        self._maximized = bool(_user32.IsZoomed(h))
        if not self._maximized and not _user32.IsIconic(h):
            self._normal = _window_rect(h)                       # remembered for the next maximise / restore
        return self._maximized

    def close(self):
        _log("close")
        self._win.destroy()

    def set_chrome(self, color, dark):
        """Paint the window frame with the page colour. `dark` also switches the system menu / buttons to dark."""
        try:
            h = self._hwnd()
            ref = ctypes.c_int(_colorref(color))
            for attr in (35, 34):                                # DWMWA_CAPTION_COLOR, DWMWA_BORDER_COLOR
                _dwm.DwmSetWindowAttribute(h, attr, ctypes.byref(ref), 4)
            d = ctypes.c_int(1 if dark else 0)
            _dwm.DwmSetWindowAttribute(h, 20, ctypes.byref(d), 4)  # DWMWA_USE_IMMERSIVE_DARK_MODE
        except Exception:
            pass
        return True


def _make_resizable(api):
    """Frameless WinForms windows are not resizable: re-add the sizing frame (without the caption)."""
    time.sleep(0.8)
    try:
        h = api._hwnd()
        s = _user32.GetWindowLongW(h, GWL_STYLE) & 0xFFFFFFFF
        s = (s | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU) & ~WS_CAPTION
        _user32.SetWindowLongW(h, GWL_STYLE, ctypes.c_long(s).value)
        _user32.SetWindowPos(h, 0, 0, 0, 0, 0, SWP_FLAGS)
        time.sleep(0.4)                                          # let the new frame settle before measuring
        api._normal = _window_rect(h)
    except Exception:
        pass


def _watch_restore(api):
    """After the window comes back from the taskbar, WebView2 keeps a zero-size surface (blank page) and WinForms
    drops the sizing frame from the size. Re-apply the size once: that makes the page lay out and paint again."""
    was_min = False
    while True:
        time.sleep(0.2)
        try:
            h = api._hwnd()
            now_min = bool(_user32.IsIconic(h))
            if was_min and not now_min:
                time.sleep(0.25)
                n = api._normal
                x, y, w, hgt = (_window_rect(h) if _user32.IsZoomed(h) or not n else n)
                flags = 0x0004 | 0x0010                          # NOZORDER | NOACTIVATE
                _user32.SetWindowPos(h, 0, x, y, w + 1, hgt, flags)
                _user32.SetWindowPos(h, 0, x, y, w, hgt, flags)
                _log("restored from minimized, size re-applied")
            was_min = now_min
        except Exception:
            return                                               # window is gone


def run(url, size=(1280, 820), min_size=(980, 640), on_closed=None):
    """Open the window and block until it is closed."""
    import webview
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VietHoaGame.Manager")
    except Exception:
        pass
    api = WindowApi()
    api._win = webview.create_window("VietHoaGame", url, width=size[0], height=size[1], min_size=min_size,
                                    frameless=True, easy_drag=False, js_api=api, background_color="#0e1626")
    def on_shown():
        threading.Thread(target=_make_resizable, args=(api,), daemon=True).start()
        threading.Thread(target=_watch_restore, args=(api,), daemon=True).start()
    api._win.events.shown += on_shown
    storage = os.path.join(paths.STATE_ROOT, "shell")
    os.makedirs(storage, exist_ok=True)
    icon = os.path.join(paths.WEB_DIR, "favicon.ico")
    webview.start(private_mode=False, storage_path=storage, icon=icon if os.path.isfile(icon) else None)
    if on_closed:
        on_closed()
