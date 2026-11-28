import os, sys
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\9b838907fca44328\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
os.environ["LOCALAPPDATA"] = SCR + r"\state"
sys.path.insert(0, r"D:\viethoagame\app")
import viethoa
from PIL import ImageGrab

out = sys.argv[1] if len(sys.argv) > 1 else r"D:\viethoagame\work\gui.png"
action = sys.argv[2] if len(sys.argv) > 2 else ""
viethoa.messagebox.showinfo = lambda *a, **k: None
viethoa.messagebox.showerror = lambda *a, **k: print("ERRORBOX:", a)
app = viethoa.App()
app.attributes("-topmost", True)
app.geometry("+200+60")

def snap():
    app.update_idletasks()
    x, y, w, h = app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(out)
    print("state:", app.st, "| status:", app.status_lbl.cget("text"), "| main btn:", app.main_btn.cget("text"),
          "| detail:", app.detail_lbl.cget("text")[:90])
    print("log:", app.log.get("1.0", "end").strip()[-400:])
    app.destroy()

if action == "install":
    app.after(2500, app.on_install_noprompt if hasattr(app, "on_install_noprompt") else app.on_install)
    app.after(14000, snap)
elif action == "restore":
    viethoa.messagebox.askyesno = lambda *a, **k: True
    app.after(2500, app.on_restore)
    app.after(10000, snap)
else:
    app.after(4500, snap)
app.mainloop()
