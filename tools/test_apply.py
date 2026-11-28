import os, sys, time
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\9b838907fca44328\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
os.environ["LOCALAPPDATA"] = SCR + r"\state"
sys.path.insert(0, r"D:\viethoagame\app")
import engine

GAME = r"D:\viethoagame\sandbox\Leaf it Alone"
cmd = sys.argv[1]
t = time.time()
if cmd == "status":
    print(engine.status(GAME))
elif cmd == "apply":
    engine.apply_patch(GAME, log=print)
elif cmd == "restore":
    engine.restore(GAME, log=print)
print(f"[{time.time()-t:.1f}s]")
