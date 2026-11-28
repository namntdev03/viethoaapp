"""Under The Waves: extract every English string.

UI text      Localization/en/DT_Loc_<Category>_en   (row -> Text)
Subtitles    MapsDialogues/Subtitles/Subtitles_*    (row -> Subtitles{lang: text}); the per-day tables repeat MAIN
Output: work/utw/uniq_en.json  [{i, en, ctx}]   (ctx = table#row of the first occurrence)
"""
import json
import os
import re
import sys

import ue_pak
import utw_asset as A

GAME = r"D:\Steam\steamapps\common\Under The Waves\UnderTheWaves\Content\Paks"
WORK = r"D:\viethoagame\work\utw"
LOC = "UnderTheWaves/Content/Localization/en/"
SUB = "UnderTheWaves/Content/MapsDialogues/Subtitles/"
LANG = "en"                          # the language slot Vietnamese replaces


class Game:
    def __init__(self, paks=GAME):
        self.pak = ue_pak.Pak(os.path.join(paks, "pakchunk0-WindowsNoEditor.pak"))

    def has(self, k):
        return k in self.pak.entries

    def table(self, base):
        return A.Table(self.pak.read(base + ".uasset"), self.pak.read(base + ".uexp"))

    def ui_tables(self):
        return sorted(k[:-7] for k in self.pak.entries if k.startswith(LOC + "DT_Loc_") and k.endswith(".uasset"))

    def sub_tables(self):
        names = [k[:-7] for k in self.pak.entries
                 if re.match(re.escape(SUB) + r"Subtitles_[A-Za-z0-9]+\.uasset$", k)]
        return sorted(names, key=lambda n: (not n.endswith("_MAIN"), n))


def rows_of(t, kind):
    """yield (row key, current English, setter)"""
    for key, props in t.rows:
        for p in props:
            n = t.names[p.name[0]]
            if kind == "ui" and n == "Text" and p.value[0] == "s":
                yield t.key(key), p.value[1], (lambda s, p=p: setattr(p, "value", ("s", s, 0)))
            elif kind == "sub" and n == "Subtitles" and p.value[0] == "MapProperty":
                items = p.value[2]
                for j, (k, v) in enumerate(items):
                    if k[1] == LANG:
                        yield t.key(key), v[1], (lambda s, items=items, j=j, k=k: items.__setitem__(j, (k, ("s", s, 0))))


SPEAKER = re.compile(r"_(PLY|TIM|WIF|DAU|AI|HENRY|Henry|[A-Z]{2,6}|[A-Z][a-z]+)(?:_(?:Bis|\d+|AI))?$")


def key_of(kind, row, en):
    """UI text is shared by identical English; subtitles also by speaker (Vietnamese pronouns depend on who talks)."""
    if kind == "ui":
        return ("ui", en)
    m = SPEAKER.search(row)
    return (m.group(1).upper() if m else "?", en)


def main():
    os.makedirs(WORK, exist_ok=True)
    g = Game()
    seen, out, total = {}, [], 0
    for kind, tables in (("ui", g.ui_tables()), ("sub", g.sub_tables())):
        for base in tables:
            name = base.rsplit("/", 1)[1]
            t = g.table(base)
            items = [(row, en) for row, en, _ in rows_of(t, kind)]
            if kind == "sub":
                items.sort()                               # row names sort by scene and line number
            for row, en in items:
                total += 1
                key = key_of(kind, row, en)
                if en.strip() and key not in seen:
                    seen[key] = len(out)
                    out.append({"i": len(out), "en": en, "ctx": name + "#" + row, "spk": key[0]})
    json.dump(out, open(WORK + r"\uniq_en.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    import collections
    print(collections.Counter(e["spk"] for e in out).most_common(30))
    ui = [e for e in out if e["ctx"].startswith("DT_")]
    print("strings", total, "unique", len(out), "| ui", len(ui), "chars", sum(len(e["en"]) for e in ui),
          "| subs", len(out) - len(ui), "chars", sum(len(e["en"]) for e in out if not e["ctx"].startswith("DT_")))
    import collections
    tok = collections.Counter()
    for e in out:
        for m in re.findall(r"<[^>]*>|\{[^}]*\}|%[sd0-9]|\r\n|\n|\\n|\[[^\]]*\]", e["en"]):
            tok[m if not m.startswith("[") else "[..]"] += 1
    print(tok.most_common(40))
    print(collections.Counter(e["ctx"].split("#")[0] for e in out).most_common())


if __name__ == "__main__":
    main()
