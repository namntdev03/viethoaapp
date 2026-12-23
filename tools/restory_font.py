"""ReStory: draw the Vietnamese letters missing from the game's 8x8 pixel font (Press Start 2P).

    python tools/restory_font.py <PressStart2P-Regular.ttf from the game> app/games/restory/data/pixel_vi.ttf

The letters are composed on the font's own pixel grid (1 pixel = 125 units) from its existing letters and accents. No
existing glyph changes. The font is under the SIL Open Font License, which reserves its name, so the result is renamed.
"""
import sys
import unicodedata

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

PX = 125
NAME = "VietHoaGame Pixel"
LOWER = "ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ"
LETTERS = LOWER + LOWER.upper()
MARKS = {                                               # tone marks, rows from the top; the last row is the lowest one
    "\u0301": ("....#...", "...#...."),
    "\u0300": ("..#.....", "...#...."),
    "\u0303": ("..##.#..", ".#.##..."),
    "\u0309": ("..##....", "....#...", "...#...."),
}
DOT = "\u0323"
HORN = "\u031b"


def pixels(font, ch):
    """The letter as a set of (column, row) pixels; row 0 is the line under the letters."""
    glyphs = font.getGlyphSet()
    pen = DecomposingRecordingPen(glyphs)
    glyphs[font.getBestCmap()[ord(ch)]].draw(pen)
    loops, loop = [], []
    for op, args in pen.value:
        if op == "moveTo":
            loop = [args[0]]
        elif op == "lineTo":
            loop.append(args[0])
        elif op == "closePath":
            loops.append(loop)
        else:
            raise ValueError(f"{ch}: not a pixel glyph")

    def inside(x, y):
        wind = 0
        for pts in loops:
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                if (y0 <= y) != (y1 <= y) and x0 + (y - y0) * (x1 - x0) / (y1 - y0) > x:
                    wind += 1 if y1 > y0 else -1
        return wind != 0
    return {(x, y) for x in range(8) for y in range(-3, 12) if inside((x + .5) * PX, (y + .5) * PX)}


def compose(font, ch):
    parts = unicodedata.normalize("NFD", ch)
    base, marks = parts[0], parts[1:]
    tone = next((m for m in marks if m in MARKS), None)
    shape = next((m for m in marks if m in "\u0302\u0306"), None)       # circumflex, breve: the font has these letters
    if shape:
        px = pixels(font, unicodedata.normalize("NFC", base + shape))
    elif tone and base == "i":
        px = pixels(font, "ı") if ord("ı") in font.getBestCmap() else \
            {p for p in pixels(font, "í") if p[1] < 6}
    elif tone and base.isupper():                       # the font's own accented capitals are 5 pixels tall: Á, É...
        px = {p for p in pixels(font, unicodedata.normalize("NFC", base + "\u0301")) if p[1] < 6}
    else:
        px = pixels(font, base)
    if HORN in marks:
        top = max(y for _x, y in px)
        px |= {(6, top), (7, top), (7, top + 1)} if base in "uU" else {(6, top), (7, top + 1)}
    if tone:
        rows = MARKS[tone]
        low = 9 if shape else 6
        px |= {(x, low + len(rows) - 1 - i) for i, row in enumerate(rows) for x, c in enumerate(row) if c == "#"}
    if DOT in marks:
        low = min(y for _x, y in px) - 2
        px |= {(3, low), (4, low)}
    return px


def outline(px):
    """Trace the pixels into closed loops, filled on the right (TrueType direction)."""
    edges = {}
    for x, y in px:
        for a, b, near in (((x, y), (x, y + 1), (x - 1, y)), ((x, y + 1), (x + 1, y + 1), (x, y + 1)),
                           ((x + 1, y + 1), (x + 1, y), (x + 1, y)), ((x + 1, y), (x, y), (x, y - 1))):
            if near not in px:
                edges.setdefault(a, []).append(b)
    loops = []
    while edges:
        start = min(edges)
        loop, at, came = [], start, None
        while True:
            outs = edges[at]
            if len(outs) > 1 and came:                  # two pixels touching at a corner: turn right, keep them apart
                right = (came[1], -came[0])
                nxt = next((b for b in outs if (b[0] - at[0], b[1] - at[1]) == right), outs[0])
            else:
                nxt = outs[0]
            outs.remove(nxt)
            if not outs:
                del edges[at]
            step = (nxt[0] - at[0], nxt[1] - at[1])
            if step != came:
                loop.append(at)
            at, came = nxt, step
            if at == start:
                break
        loops.append(loop)
    return loops


def build(src, dst):
    font = TTFont(src)
    have = font.getBestCmap()
    todo = [ch for ch in LETTERS if ord(ch) not in have]
    drawn = {ch: compose(font, ch) for ch in todo}
    order = list(font.getGlyphOrder())
    for ch, px in drawn.items():
        pen = TTGlyphPen(None)
        for loop in outline(px):
            pen.moveTo((loop[0][0] * PX, loop[0][1] * PX))
            for x, y in loop[1:]:
                pen.lineTo((x * PX, y * PX))
            pen.closePath()
        name = "uni%04X" % ord(ch)
        glyph = pen.glyph()
        order.append(name)
        font.setGlyphOrder(order)
        font["glyf"][name] = glyph
        glyph.recalcBounds(font["glyf"])
        font["hmtx"][name] = (1000, glyph.xMin)
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap[ord(ch)] = name
    if "post" in font:
        font["post"].formatType = 3.0
    for rec in font["name"].names:
        text = {1: NAME, 3: NAME + " 1.0", 4: NAME, 6: NAME.replace(" ", "") + "-Regular", 16: NAME}.get(rec.nameID)
        if text:
            rec.string = text
    font.save(dst)
    return drawn


def show(drawn, chars):
    for k in range(0, len(chars), 10):
        row = chars[k:k + 10]
        print("   ".join(row))
        for y in range(11, -3, -1):
            print(" ".join("".join("#" if (x, y) in drawn[c] else "." for x in range(8)) for c in row))


if __name__ == "__main__":
    result = build(sys.argv[1], sys.argv[2])
    print(len(result), "letters added")
    if "--show" in sys.argv:
        show(result, "".join(result))
