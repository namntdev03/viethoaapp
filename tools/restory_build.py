"""ReStory: turn the translation table into the data file the app ships.

    python tools/restory_build.py      app/games/restory/strings_vi.csv -> app/games/restory/data/vi.json

Rows whose term starts with "line:" are dialogue lines, found in the game by their English text; the rest are keys of the
interface text. The pixel font (data/pixel_vi.ttf) is made by tools/restory_font.py.
"""
import csv
import json
import os

GAME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "games", "restory")


def build(csv_path):
    data = {"ui": {}, "dialogue": {}}
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["term"].startswith("line:"):
                data["dialogue"][r["english"]] = r["vietnamese"]
            else:
                data["ui"][r["term"]] = r["vietnamese"]
    return data


def main():
    data = build(os.path.join(GAME, "strings_vi.csv"))
    out = os.path.join(GAME, "data", "vi.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=0)
    print("wrote", out, len(data["ui"]), "interface,", len(data["dialogue"]), "dialogue lines")


if __name__ == "__main__":
    main()
