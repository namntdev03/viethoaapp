"""Read a built Grounded patch container back and compare it with the original English asset."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import grounded_extract as g
import iostore
import ue_pak


def check(base, quiet=False):
    s = iostore.IoStore(base + ".utoc")
    key = g.KEY
    new = s.read(key)
    orig = open(r"D:\viethoagame\work\grounded\Text_enus.orig.bin", "rb").read()
    a = g.rows(*g.parse(orig)[:2])
    b = g.rows(*g.parse(new)[:2])
    assert len(a) == len(b), (len(a), len(b))
    changed = 0
    for x, y in zip(a, b):
        assert (x["t"], x["id"]) == (y["t"], y["id"])
        if (x["en"], x["fe"], x["gn"]) != (y["en"], y["fe"], y["gn"]):
            changed += 1
            if not quiet and changed <= 6:
                print("  ", x["t"], x["id"], repr(x["en"][:40]), "->", repr(y["en"][:40]))
    p = ue_pak.Pak(base + ".pak")
    print("container ok: chunks", len(s.chunk_ids), "rows", len(b), "changed", changed, "| pak entries", list(p.entries))
    return changed


if __name__ == "__main__":
    check(sys.argv[1])
