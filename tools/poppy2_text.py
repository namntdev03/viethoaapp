"""Poppy Playtime Chapter 2: which strings of the game are words the player sees.

Chapter 2 ships no .locres. Its texts sit in the cooked packages:
  * tagged properties: subtitle structs (one column per language; only SubtitleEnglish is replaced), widget texts,
    item names and descriptions, the display names of the settings enums
  * blueprint code: localised literals (namespace + key, translated by a Game.locres we add) and a few plain
    strings (patched in the bytecode, see poppy2_code.py)
Strings that the code uses as identifiers (item names for keys and doors, puzzle answers, save slots) are never
touched.
"""
import os
import re

import ue_package

CONTENT = "Playtime_Prototype4/Content/"

# last meaningful property of the path -> shown to the player
DISPLAY = ("Text", "DisplayName", "Description", "DefaultOptions", "SelectedOption", "DLSS Mode Names",
           "Overall Quality Names", "Graphics Names", "ObjectiveUpdate", "WrongAnswerText", "SuccessfulRoundText",
           "WinText", "StopText", "2ndTutorialText", "PickupText", "ActionText", "ToolTipEnglish", "ToolTipText",
           "Title Screen Prompt Text", "Prompt Text", "HeadingText", "SubheadingText", "Option Left", "Option Right",
           "HintText", "Label", "Title", "SubTitle", "Objective Text", "DisplayNameMap", "MonsterName",
           "SubtitleEnglish", "CurrentTextField", "Name Text", "Item Description")
# enums whose display names are the labels of the settings screen
SETTING_ENUMS = ("Audio_Types", "ChosenLanguage", "EffectsPlay_Types", "Graphic_Types", "Language_Types",
                 "PostProcessFeature_Types", "Set_DisplayTypes", "Set_DLSS_Types")
# developer widgets, debug notes and test levels the player never reaches
HIDDEN = re.compile(r"(ShaderDebugs|MaterialTesting|LayoutTests|/Content/SimpleText$|Animated_Text$|"
                    r"Animated_TextSubtitle$|Plegs_|/Rig/)")
NOT_WORDS = re.compile(r"^(Level: |Target Visibility|https?:|\./|\.\./|/Game/)|^[\W\d_]*$")


def base(prop):
    """'SubtitleEnglish_12_0BB97BDD402DC25E4C7B' -> 'SubtitleEnglish' (user struct fields carry a guid)"""
    return re.sub(r"_\d+_[0-9A-F]{32}$", "", prop)


def leaf(path):
    """the property that decides what a value is: the last name, skipping array indices and struct wrappers"""
    names = [base(p) for p in path if not isinstance(p, int)]
    if not names:
        return ""
    if names[-1] in ("Title", "SubTitle") or names[0] == "DisplayNameMap":
        return names[0] if names[0] == "DisplayNameMap" else names[-1]
    return names[-1]


def wanted(asset, export, path, text):
    name = asset.rsplit("/", 1)[-1]
    if HIDDEN.search(asset) or NOT_WORDS.search(text) or not re.search("[A-Za-z]{2}", text):
        return False
    prop = leaf(path)
    if prop == "DisplayNameMap":
        return name in SETTING_ENUMS
    if prop == "DisplayName" and "BlendParameters" in path:
        return False
    return prop in DISPLAY


def long_path(path):
    path = os.path.abspath(path)
    return path if os.name != "nt" or path.startswith("\\\\?\\") else "\\\\?\\" + path


def read(path):
    with open(long_path(path), "rb") as f:
        return f.read()


def packages(source):
    """[(asset without extension, '.uasset'|'.umap', uasset bytes, uexp bytes)] under source/CONTENT"""
    root = os.path.join(source, CONTENT)
    for folder, _, files in os.walk(root):
        for f in sorted(files):
            stem, ext = os.path.splitext(f)
            if ext not in (".uasset", ".umap"):
                continue
            uexp = os.path.join(folder, stem + ".uexp")
            if os.path.isfile(long_path(uexp)):
                asset = os.path.relpath(os.path.join(folder, stem), root).replace("\\", "/")
                yield asset, ext, read(os.path.join(folder, f)), read(uexp)


def collect(source):
    """[(asset, ext, export, path, text)] of every string a player can see"""
    out = []
    for asset, ext, ua, ue in packages(source):
        package = ue_package.Package(ua, ue, localised=True)
        out += [(asset, ext, e, p, t) for e, p, t in package.strings() if wanted(asset, e, p, t)]
    return out
