"""Extract every English string of Grounded's Text_enus asset into a JSON list (read-only on the game)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import iostore
import zenprops as z

PAKS = r"D:\Steam\steamapps\common\Grounded\Maine\Content\Paks"
KEY = "Maine/Content/Exported/BaseGame/Localized/enus/Text/Text_enus.uasset"
DATA_START = 0x38a4          # end of the zen header (graph data) for this package


def load(container=PAKS + r"\pakchunk0-WindowsNoEditor.utoc", key=KEY):
    s = iostore.IoStore(container)
    raw = s.read(key)
    return raw


def parse(raw):
    o = 0x40
    # name map offsets come from the package summary
    import struct
    (nm_off, nm_size) = struct.unpack_from("<ii", raw, 24)
    start = struct.unpack_from("<i", raw, 52)[0] + struct.unpack_from("<i", raw, 56)[0]   # graph data end = export data
    names = z.read_names(raw, nm_off, nm_size)
    p = z.Parser(raw, names)
    props, end = p.props(start, None)
    return names, props, start, end


def rows(names, props):
    out = []
    for k, v in props[0].value[2]:
        tname = names[k[1][0]]
        sp = {names[p.name[0]]: p for p in v[1]}
        for ek, ev in sp["Entries"].value[2]:
            f = {names[p.name[0]]: p.value[1] for p in ev[1]}
            out.append({"t": tname, "id": ek[1], "en": f["DefaultText"], "fe": f["FemaleText"], "gn": f["GenderNeutralText"]})
    return out


if __name__ == "__main__":
    raw = load()
    names, props, start, end = parse(raw)
    r = rows(names, props)
    os.makedirs(r"D:\viethoagame\work\grounded", exist_ok=True)
    with open(r"D:\viethoagame\work\grounded\strings_en.json", "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=0)
    print("rows", len(r), "start", hex(start), "end", end, "len", len(raw))
