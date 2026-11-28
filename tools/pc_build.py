"""Planet Crafter: build the Vietnamese localisation.

The game keeps all text in one '*'-separated TextAsset (LocalizationSpaceCrafter) inside resources.assets, one column per
language. Vietnamese is not a built-in language, so the last column (italian) is borrowed: it is filled with the
Vietnamese text and its LANGUAGE-row label becomes "Tiếng Việt". Choose that entry in the in-game language list.

  python pc_build.py [--out DIR]   ->  DIR/loc.vi.txt  and  DIR/resources.assets (patched copy)
"""
import json
import os
import sys

import pc_extract as ex

WORK = ex.WORK
COL = 14                      # 'italian'
LABEL = "Tiếng Việt"


def build_text(vi_by_text):
    raw = open(WORK + r"\loc.orig.txt", "rb").read().decode("utf-8")
    nl = "\r\n"
    rows = ex.parse(raw)
    out_rows = []
    n = miss = 0
    for r in rows:
        r = list(r)
        if r[0] == "LANGUAGE":
            r[COL] = LABEL
        elif len(r) == 15 and r[0] and r[2].strip():
            t = vi_by_text.get(r[2])
            if t is None:
                miss += 1
            else:
                r[COL] = t
                n += 1
        out_rows.append("*".join(r))
    return nl.join(out_rows) + nl, n, miss


def main():
    out = WORK + r"\build"
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    os.makedirs(out, exist_ok=True)
    en = json.load(open(WORK + r"\uniq_en.json", encoding="utf-8"))
    vi = json.load(open(WORK + r"\uniq_vi.json", encoding="utf-8"))
    vi_by_text = {e["en"]: vi[str(e["i"])] for e in en if str(e["i"]) in vi}
    text, n, miss = build_text(vi_by_text)
    open(out + r"\loc.vi.txt", "wb").write(text.encode("utf-8"))
    print("rows translated", n, "missing", miss, "| text bytes", len(text.encode("utf-8")))
    if "--no-asset" in sys.argv:
        return
    env, obj, _ = ex.read_asset()
    d = obj.read()
    d.m_Script = text
    d.save()
    data = env.file.save()
    open(out + r"\resources.assets", "wb").write(data)
    print("resources.assets", len(data))


if __name__ == "__main__":
    main()
