"""Planet Crafter: dump the localisation TextAsset and list the unique English strings.

The table is '*'-separated, one row per key: KEY*Note*english*french*...*italian  (CRLF line ends).
Output: work/planet/loc.orig.txt (raw asset text) and work/planet/uniq_en.json  [{i, en, ctx, keys}]
"""
import json
import os

import UnityPy

GAME = r"D:\Steam\steamapps\common\The Planet Crafter\Planet Crafter_Data"
WORK = r"D:\viethoagame\work\planet"
ASSET = "LocalizationSpaceCrafter"


def read_asset(path=None):
    env = UnityPy.load(path or GAME + r"\resources.assets")
    for o in env.objects:
        if o.type.name == "TextAsset":
            d = o.read()
            if d.m_Name == ASSET:
                raw = d.m_Script
                return env, o, (raw.encode("utf-8", "surrogateescape") if isinstance(raw, str) else bytes(raw))
    raise SystemExit("asset not found")


def parse(text):
    rows = [l.rstrip("\r").split("*") for l in text.split("\n")]
    if rows and rows[-1] == [""]:
        rows.pop()
    return rows


def main():
    os.makedirs(WORK, exist_ok=True)
    _, _, raw = read_asset()
    open(WORK + r"\loc.orig.txt", "wb").write(raw)
    rows = parse(raw.decode("utf-8"))
    seen, out = {}, []
    for r in rows[2:]:
        en = r[2]
        if not en.strip():
            continue
        if en not in seen:
            seen[en] = len(out)
            out.append({"i": len(out), "en": en, "ctx": r[0], "keys": [r[0]]})
        else:
            out[seen[en]]["keys"].append(r[0])
    json.dump(out, open(WORK + r"\uniq_en.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("rows", len(rows) - 2, "unique english", len(out))


if __name__ == "__main__":
    main()
