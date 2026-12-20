"""Ant Mill Inc: turn the translation table into the data file the app ships.

    python tools/antmill_build.py      app/games/ant-mill/strings_vi.csv -> app/games/ant-mill/data/vi.json

Rows whose term starts with "line:" are Yarn dialogue lines, the rest are keys of the Unity string table.
"""
import csv
import json
import os

GAME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "games", "ant-mill")


def build(csv_path):
    data = {"table": {}, "yarn": {}}
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            data["yarn" if r["term"].startswith("line:") else "table"][r["term"]] = r["vietnamese"]
    return data


def main():
    data = build(os.path.join(GAME, "strings_vi.csv"))
    out = os.path.join(GAME, "data", "vi.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=0)
    print("wrote", out, len(data["table"]), "table,", len(data["yarn"]), "dialogue lines")


if __name__ == "__main__":
    main()
