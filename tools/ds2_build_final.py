"""Assemble the Vietnamese lh2 container (from work/ds2_tr/out_*.txt) and the Vietnamese fonts container.
Untranslated strings stay English. usage: [--fonts]  -> work/final/{lh2_container.bin,fonts_container.bin}"""
import csv, glob, json, os, re, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, lh2
W = r"D:\viethoagame\work"
idx = json.load(open(W + r"\ds2_tr\index.json", encoding="utf-8"))
todo, skip = idx["todo"], idx["skip"]
vi = dict(skip)
for fp in sorted(glob.glob(W + r"\ds2_tr\out_*.txt")):
    for ln in open(fp, encoding="utf-8").read().split("\n"):
        if not ln.strip(): continue
        n, _, t = ln.partition("|")
        vi[todo[int(n) - 1]] = t
rows = list(csv.reader(open(W + r"\ds2_en_strings.csv", encoding="utf-8-sig")))[1:]
by_id = {int(r[0], 16): r[1] for r in rows}
raw = open(W + r"\ds2_entry1796.bin", "rb").read()
prefix, files = ds2lib.read_container(raw)
doc = lh2.parse(files[0]["data"])
texts, changed = [], 0
for i, sid in enumerate(doc["ids"]):
    en = doc["texts"][i]
    assert by_id.get(sid, en) == en, f"csv/lh2 mismatch for {sid:08x}"
    t = vi.get(en, en)
    if t != en: changed += 1
    texts.append(t)
os.makedirs(W + r"\final", exist_ok=True)
files[0]["data"] = lh2.build(doc, texts)
d2 = lh2.parse(files[0]["data"]); assert d2["texts"] == texts and d2["ids"] == doc["ids"]
c = ds2lib.build_container(prefix, files)
open(W + r"\final\lh2_container.bin", "wb").write(c)
print(f"strings changed: {changed}/{len(texts)} | distinct translated: {sum(1 for e in vi if vi[e] != e)}/{len(idx['order'])} | lh2 decoded {len(files[0]['data'])} B -> container {len(c)} B")
if "--fonts" in sys.argv:
    import ds2_buildfont
    prefix, ff = ds2lib.read_container(open(W + r"\ds2_entry618.bin", "rb").read())
    ds2_buildfont.patch_fonts(ff, ["ishimura_sans_bold", "eurostileltstdbold32", "russellsquare32"], r"C:\Windows\Fonts\segoeuib.ttf")
    fc = ds2lib.build_container(prefix, ff)
    open(W + r"\final\fonts_container.bin", "wb").write(fc)
    print("fonts container", len(fc), "B")
    DAT = r"D:\Steam\steamapps\common\Dead Space 2\DS2DAT0.DAT"
    # the size of the shipped archive, for when the game is not installed
    base = os.path.getsize(DAT) if os.path.isfile(DAT) else 2145060192
    end = base + 0x800 + len(fc) + 0x800 + len(c)
    print("archive size after both patches:", end, "limit", 0x7FFFFFFF, "OK" if end < 0x7FFFFFFF else "TOO BIG")
