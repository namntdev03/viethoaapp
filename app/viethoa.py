"""Việt hóa Leaf it Alone - giao diện cài đặt."""
import ctypes
import os
import queue
import sys
import threading
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine  # noqa: E402

try:                                    # sharp text on high-DPI screens
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

ACCENT = "#E9994E"
ACCENT_DARK = "#C97B30"
BG = "#F6F1E7"
CARD = "#FFFFFF"
INK = "#2F3B2A"
MUTED = "#6B7565"
GOOD = "#3E8E41"
WARN = "#C77700"
BAD = "#C0392B"

STATE_TEXT = {
    "patched": ("Đã Việt hóa", GOOD),
    "clean": ("Chưa Việt hóa", MUTED),
    "foreign": ("Cần xác minh tệp game", WARN),
    "nogame": ("Chưa tìm thấy game", BAD),
    "running": ("Game đang chạy", WARN),
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Việt hóa Leaf it Alone")
        self.configure(bg=BG)
        self.geometry("640x640")
        self.minsize(600, 600)
        self.q = queue.Queue()
        self.busy = False
        self.game_dir = None
        self.st = "nogame"
        self._style()
        self._build()
        self.after(100, self._pump)
        self.after(3000, self._poll_running)
        self.game_dir = engine.find_game()
        self.refresh()

    # ------------------------------------------------------------------ UI
    def _style(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure(".", background=BG, foreground=INK, font=("Segoe UI", 10))
        s.configure("Card.TFrame", background=CARD)
        s.configure("TLabel", background=BG)
        s.configure("Card.TLabel", background=CARD)
        s.configure("Muted.TLabel", background=CARD, foreground=MUTED)
        s.configure("Primary.TButton", background=ACCENT, foreground="white",
                    font=("Segoe UI Semibold", 12), padding=(16, 10), borderwidth=0)
        s.map("Primary.TButton", background=[("active", ACCENT_DARK), ("disabled", "#E4D3BF")],
              foreground=[("disabled", "#FFF8EE")])
        s.configure("Secondary.TButton", background="#EADFCB", foreground=INK,
                    font=("Segoe UI", 10), padding=(12, 8), borderwidth=0)
        s.map("Secondary.TButton", background=[("active", "#DDCDB2"), ("disabled", "#F0E8DA")],
              foreground=[("disabled", "#AEB3A8")])
        s.configure("Link.TButton", background=CARD, foreground=ACCENT_DARK, borderwidth=0,
                    padding=(6, 2), font=("Segoe UI", 9, "underline"))
        s.map("Link.TButton", background=[("active", CARD)])
        s.configure("Accent.Horizontal.TProgressbar", troughcolor="#EADFCB", background=ACCENT,
                    bordercolor=BG, lightcolor=ACCENT, darkcolor=ACCENT)

    def _build(self):
        pad = 20
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=pad, pady=(18, 6))
        tk.Label(head, text="🍂", bg=BG, font=("Segoe UI Emoji", 26)).pack(side="left")
        t = tk.Frame(head, bg=BG)
        t.pack(side="left", padx=10)
        tk.Label(t, text="Việt hóa Leaf it Alone", bg=BG, fg=INK,
                 font=("Segoe UI Semibold", 18)).pack(anchor="w")
        tk.Label(t, text="Bản dịch tiếng Việt cho game dọn lá thư giãn", bg=BG, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w")

        # status card
        card = ttk.Frame(self, style="Card.TFrame", padding=16)
        card.pack(fill="x", padx=pad, pady=8)
        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x")
        self.dot = tk.Canvas(row, width=16, height=16, bg=CARD, highlightthickness=0)
        self.dot.pack(side="left")
        self.dot_id = self.dot.create_oval(2, 2, 14, 14, fill=MUTED, outline="")
        self.status_lbl = ttk.Label(row, text="Đang kiểm tra…", style="Card.TLabel",
                                    font=("Segoe UI Semibold", 13))
        self.status_lbl.pack(side="left", padx=8)
        self.detail_lbl = ttk.Label(card, text="", style="Muted.TLabel", wraplength=540, justify="left")
        self.detail_lbl.pack(anchor="w", pady=(4, 0))

        prow = ttk.Frame(card, style="Card.TFrame")
        prow.pack(fill="x", pady=(10, 0))
        ttk.Label(prow, text="Thư mục game:", style="Muted.TLabel").pack(side="left")
        self.path_lbl = ttk.Label(prow, text="—", style="Card.TLabel", wraplength=380)
        self.path_lbl.pack(side="left", padx=6)
        ttk.Button(prow, text="Chọn…", style="Link.TButton", command=self.choose_dir).pack(side="right")

        # buttons
        bf = tk.Frame(self, bg=BG)
        bf.pack(fill="x", padx=pad, pady=(6, 2))
        self.main_btn = ttk.Button(bf, text="Cài Việt hóa", style="Primary.TButton", command=self.on_install)
        self.main_btn.pack(fill="x")
        sub = tk.Frame(self, bg=BG)
        sub.pack(fill="x", padx=pad, pady=6)
        self.restore_btn = ttk.Button(sub, text="Gỡ Việt hóa", style="Secondary.TButton", command=self.on_restore)
        self.restore_btn.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.play_btn = ttk.Button(sub, text="Mở game", style="Secondary.TButton", command=self.on_play)
        self.play_btn.pack(side="left", expand=True, fill="x", padx=4)
        self.edit_btn = ttk.Button(sub, text="Sửa bản dịch", style="Secondary.TButton", command=self.on_edit)
        self.edit_btn.pack(side="left", expand=True, fill="x", padx=(4, 0))

        # how-to
        how = ttk.Frame(self, style="Card.TFrame", padding=(16, 12))
        how.pack(fill="x", padx=pad, pady=6)
        ttk.Label(how, style="Card.TLabel", justify="left", wraplength=560, text=(
            "Cách dùng: bấm “Cài Việt hóa”, mở game, vào Settings › General › Language, "
            "chọn “Tiếng Việt” rồi bấm Apply.\n"
            "Lưu ý: bản Việt hóa dùng chỗ của tiếng Séc (Czech) trong game. Nếu Steam cập nhật game, "
            "hãy bấm cài lại.\n"
            "An toàn: chỉ thay chữ và lá cờ ngôn ngữ; không đụng tới file lưu game, tiến trình, "
            "thành tựu hay lối chơi."), foreground=MUTED).pack(anchor="w")

        # log
        lf = tk.Frame(self, bg=BG)
        lf.pack(fill="both", expand=True, padx=pad, pady=(6, 4))
        self.progress = ttk.Progressbar(lf, mode="indeterminate", style="Accent.Horizontal.TProgressbar")
        self.progress.pack(fill="x", pady=(0, 6))
        self.log = tk.Text(lf, height=8, bg="#FBF8F1", fg=INK, relief="flat", state="disabled",
                           font=("Consolas", 9), wrap="word", padx=8, pady=6, highlightthickness=1,
                           highlightbackground="#E4D9C4")
        self.log.pack(fill="both", expand=True)
        tk.Label(self, text="Bản dịch: %d chuỗi  ·  công cụ phi thương mại, không liên kết với nhà phát hành"
                 % self._count_strings(), bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(pady=(0, 8))

    @staticmethod
    def _count_strings():
        try:
            return len(engine.load_translations())
        except Exception:
            return 0

    # --------------------------------------------------------------- helpers
    def write(self, msg):
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def set_status(self, key, detail=""):
        text, color = STATE_TEXT[key]
        self.st = key
        self.status_lbl.configure(text=text, foreground=color)
        self.dot.itemconfigure(self.dot_id, fill=color)
        self.detail_lbl.configure(text=detail)
        self._update_buttons()

    def _update_buttons(self):
        ok = self.game_dir is not None and not self.busy and self.st not in ("running", "nogame")
        self.main_btn.state(["!disabled"] if ok and self.st != "foreign" else ["disabled"])
        self.main_btn.configure(text="Cập nhật bản dịch" if self.st == "patched" else "Cài Việt hóa")
        self.restore_btn.state(["!disabled"] if ok and self.st == "patched" else ["disabled"])
        self.play_btn.state(["!disabled"] if not self.busy else ["disabled"])
        self.edit_btn.state(["!disabled"] if not self.busy else ["disabled"])

    def set_busy(self, busy):
        self.busy = busy
        if busy:
            self.progress.configure(mode="indeterminate")
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.configure(mode="determinate", value=0)
        self._update_buttons()

    # ------------------------------------------------------------ background
    def run_task(self, fn, on_done=None):
        if self.busy:
            return
        self.set_busy(True)

        def work():
            try:
                res = fn()
                self.q.put(("done", on_done, res, None))
            except engine.PatchError as e:
                self.q.put(("done", on_done, None, e))
            except Exception as e:      # noqa: BLE001
                self.q.put(("log", traceback.format_exc()))
                self.q.put(("done", on_done, None, e))
        threading.Thread(target=work, daemon=True).start()

    def _pump(self):
        try:
            while True:
                item = self.q.get_nowait()
                if item[0] == "log":
                    self.write(item[1])
                elif item[0] == "done":
                    _, cb, res, err = item
                    self.set_busy(False)
                    if err is not None:
                        self.write("Lỗi: %s" % err)
                        messagebox.showerror("Không thực hiện được", str(err))
                    if cb:
                        cb(res, err)
        except queue.Empty:
            pass
        self.after(100, self._pump)

    def _poll_running(self):
        if not self.busy and self.game_dir:
            running = engine.is_game_running()
            if running and self.st != "running":
                self._prev_state = self.st
                self.set_status("running", "Hãy thoát game trước khi cài hoặc gỡ Việt hóa.")
            elif not running and self.st == "running":
                self.refresh()
        self.after(3000, self._poll_running)

    # --------------------------------------------------------------- actions
    def refresh(self):
        self.path_lbl.configure(text=self.game_dir or "—")
        if not self.game_dir:
            self.set_status("nogame", "Hãy bấm “Chọn…” và trỏ tới thư mục chứa “Leaf it Alone.exe”.")
            return
        self.set_status("clean", "Đang kiểm tra…")

        def work():
            return engine.status(self.game_dir)

        def done(res, err):
            if err or res is None:
                self.set_status("clean", "Không đọc được tệp game.")
                return
            detail = {
                "patched": "Mở game › Settings › Language › Tiếng Việt › Apply.",
                "clean": "Bấm “Cài Việt hóa” để bắt đầu. Tệp gốc sẽ được sao lưu tự động.",
                "foreign": "Tệp game đang chứa chỉnh sửa lạ. Hãy dùng Steam › Thuộc tính › Tệp cục bộ › "
                           "Xác minh tính toàn vẹn của tệp game, rồi quay lại đây.",
            }[res["state"]]
            if res.get("note"):
                detail = res["note"] + " " + detail
            if res.get("build"):
                detail += "  (Steam build %s)" % res["build"]
            self.set_status(res["state"], detail)
            if engine.is_game_running():
                self.set_status("running", "Hãy thoát game trước khi cài hoặc gỡ Việt hóa.")
        self.run_task(work, done)

    def choose_dir(self):
        d = filedialog.askdirectory(title="Chọn thư mục cài đặt Leaf it Alone")
        if not d:
            return
        d = os.path.normpath(d)
        if not engine.is_game_dir(d):
            messagebox.showwarning("Sai thư mục",
                                   "Không thấy “Leaf it Alone.exe” trong thư mục này.")
            return
        self.game_dir = d
        cfg = engine.load_config()
        cfg["game_dir"] = d
        engine.save_config(cfg)
        self.refresh()

    def on_install(self):
        def work():
            engine.apply_patch(self.game_dir, log=lambda m: self.q.put(("log", m)))

        def done(_, err):
            if not err:
                messagebox.showinfo("Xong", "Đã Việt hóa!\n\nMở game › Settings › Language › "
                                            "“Tiếng Việt” › Apply.")
            self.refresh()
        self.write("— Bắt đầu cài Việt hóa —")
        self.run_task(work, done)

    def on_restore(self):
        if not messagebox.askyesno("Gỡ Việt hóa", "Khôi phục các tệp gốc của game?\n"
                                   "Tiếng Séc sẽ dùng được trở lại."):
            return

        def work():
            engine.restore(self.game_dir, log=lambda m: self.q.put(("log", m)))

        def done(_, err):
            self.refresh()
        self.write("— Gỡ Việt hóa —")
        self.run_task(work, done)

    def on_play(self):
        try:
            os.startfile("steam://rungameid/%s" % engine.STEAM_APPID)
        except OSError:
            if self.game_dir:
                os.startfile(os.path.join(self.game_dir, engine.GAME_EXE))

    def on_edit(self):
        try:
            os.startfile(engine.TRANSLATION_CSV)
            self.write("Đã mở file bản dịch. Sửa cột “vietnamese”, lưu lại rồi bấm “Cập nhật bản dịch”.")
        except OSError as e:
            messagebox.showerror("Không mở được", str(e))


if __name__ == "__main__":
    App().mainloop()
