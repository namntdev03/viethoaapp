import sys
sys.path.insert(0, r"D:\viethoagame\tools")
import importlib.util, io, contextlib
spec = importlib.util.spec_from_file_location("h", r"D:\viethoagame\tools\ds2_hash.py")
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)

targets = {  # values seen next to names inside the name table (both byte orders)
    0x9cf57f36, 0x367ff59c, 0xf3d257db, 0xdb57d2f3,
    0x398e2227, 0x27228e39, 0x5ebb8e96, 0x968ebb5e, 0xc370bf44, 0x44bf70c3,
}
cands = ["buttons", "shared\\fonts\\buttons.tg4h", "buttons.tg4h", "audio_log_01_01.tox",
         "shared\\subtitles\\audio_log_01_01.tox.win", "audio_log_01_01.tox.win", "audio_log_01_01", "tg4h", "tox", "assets_shared_fonts"]
found = False
for s in cands:
    for vn, v in h.variants(s).items():
        b = v.encode("latin1")
        for fn, f in h.FUNCS.items():
            x = f(b)
            if x in targets:
                print("MATCH", repr(s), vn, fn, f"{x:08x}"); found = True
print("done; match found:", found)

