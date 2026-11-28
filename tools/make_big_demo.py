"""Isolated demo state: a fake game with 20,000 strings, for UI performance testing."""
import csv, json, os, random, shutil, sys
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
STATE = SCR + r"\demo_state"
shutil.rmtree(STATE, ignore_errors=True)
G = STATE + r"\games\big-demo"
os.makedirs(G)
FAKE = SCR + r"\demo_game"
shutil.rmtree(FAKE, ignore_errors=True); os.makedirs(FAKE + r"\lang")
json.dump({"a": "Hello"}, open(FAKE + r"\lang\en.json", "w"))
open(FAKE + r"\Demo.exe", "wb").write(b"MZ")
json.dump({"id": "big-demo", "name": "Demo 20.000 chuỗi", "plugin": "text_table", "exe": "Demo.exe", "install_dir": "Demo",
           "translation": "strings_vi.csv", "accent": "#38BDF8", "summary": "Game thử hiệu năng",
           "options": {"target": "lang/en.json", "format": "json"},
           "how_to": ["Dịch ở tab Bản dịch."], "notes": ["Dữ liệu thử nghiệm."]},
          open(G + r"\profile.json", "w", encoding="utf-8"), ensure_ascii=False)
random.seed(1)
words = "leaf rake garden wind autumn tractor bag upgrade shed porch yard tree squirrel basket quest".split()
with open(G + r"\strings_vi.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["term", "english", "vietnamese"])
    for i in range(20000):
        en = " ".join(random.choices(words, k=random.randint(2, 14))).capitalize() + ("<br>x" if i % 97 == 0 else "")
        vi = "" if i % 3 == 0 else ("Bản dịch " + str(i) + " " + en.lower() if i % 53 else en.replace("<br>", ""))
        w.writerow([f"Group{i % 12}/KEY_{i:05d}", en, vi])
os.makedirs(os.path.dirname(STATE + r"\VietHoaManager\config.json"), exist_ok=True)
print("ok")
