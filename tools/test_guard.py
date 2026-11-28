"""1) Verify the REAL install against the backed-up originals (read-only).
2) End-to-end apply + restore on a minimal COPY built from the backed-up originals,
   with USERPROFILE/LOCALAPPDATA redirected so real settings and state stay untouched."""
import os, shutil, sys, hashlib, json
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
REAL_STATE = os.path.join(os.environ["LOCALAPPDATA"], "VietHoaLeafItAlone", "backup")
sys.path.insert(0, r"D:\viethoagame\app")
import engine

REAL = r"D:\Steam\steamapps\common\Leaf it Alone"
rf = engine.game_files(REAL)
print("== REAL install vs original backup (read-only)")
engine.guard_only_changed(os.path.join(REAL_STATE, "res.orig"), rf["res"], 1, "resources.assets", print)
engine.guard_only_changed(os.path.join(REAL_STATE, "loc.orig"), rf["loc"], 1, "bundle ngôn ngữ", print)
engine.guard_only_changed(os.path.join(REAL_STATE, "atlas.orig"), rf["atlas"], 1, "bundle cờ", print)
engine.guard_catalog(os.path.join(REAL_STATE, "catalog.orig"), rf["catalog"], print)
real_hash_before = {k: engine.sha256(v) for k, v in rf.items()}

# ---- isolated end-to-end test
os.environ["LOCALAPPDATA"] = SCR + r"\state2"
os.environ["USERPROFILE"] = SCR + r"\fakeuser"
import importlib; importlib.reload(engine)
FAKE = SCR + r"\fake_game\Leaf it Alone"
shutil.rmtree(SCR + r"\fake_game", ignore_errors=True)
shutil.rmtree(SCR + r"\state2", ignore_errors=True)
ff = engine.game_files(REAL)           # same relative layout
rel = {k: os.path.relpath(v, REAL) for k, v in ff.items()}
orig = {}
for k, r in rel.items():
    dst = os.path.join(FAKE, r)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy(os.path.join(REAL_STATE, {"res": "res.orig", "loc": "loc.orig", "atlas": "atlas.orig", "catalog": "catalog.orig"}[k]), dst)
    orig[k] = engine.sha256(dst)

sp = engine._game_settings_path()
os.makedirs(os.path.dirname(sp), exist_ok=True)
open(sp, "w").write('{\n    "general": {\n        "language": "cs",\n        "autoSave": true\n    }\n}\n')
fake_files = engine.game_files(FAKE)
print("\n== apply (fake copy)"); engine.apply_patch(FAKE, log=print)
print("== status:", engine.status(FAKE)["state"])
print("== restore"); engine.restore(FAKE, log=print)
print("== fake files identical to originals:", all(engine.sha256(fake_files[k]) == orig[k] for k in fake_files))
print("== fake settings after restore:", json.load(open(sp))["general"])
print("== REAL files unchanged by this test:", all(engine.sha256(rf[k]) == v for k, v in real_hash_before.items()))
