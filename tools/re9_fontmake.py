"""Add the missing Vietnamese letters to one of the game's own fonts.

Each new letter is built from the font's own outlines: the base letter plus its acute,
grave, tilde, full stop (dot below) and comma (horn). Only the hook above, which Latin
fonts do not carry, is borrowed from the donor font (another font of the same game).
Existing glyphs, widths and line metrics are left untouched.
"""
import io
import unicodedata

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from re9_font import VIETNAMESE

GRAVE, ACUTE, CIRC, TILDE, BREVE, HOOK, HORN, DOT = map(chr, (0x300, 0x301, 0x302, 0x303, 0x306, 0x309, 0x31B, 0x323))
DOTLESS = chr(0x131)


class Shape:
    """An outline that can be moved around: recorded pen operations plus their box."""

    def __init__(self, ops):
        self.ops = ops
        pen = BoundsPen(None)
        self.draw(pen, Transform())
        self.x0, self.y0, self.x1, self.y1 = pen.bounds
        self.w, self.h, self.cx = self.x1 - self.x0, self.y1 - self.y0, (self.x0 + self.x1) / 2

    def draw(self, pen, transform):
        out = TransformPen(pen, transform)
        for op, args in self.ops:
            getattr(out, op)(*args)

    def moved(self, scale, cx, y0):
        """Transform putting this shape, scaled, centred on cx with its bottom at y0."""
        return Transform(scale, 0, 0, scale, cx - self.cx * scale, y0 - self.y0 * scale)


class Font:
    def __init__(self, data):
        self.tt = TTFont(io.BytesIO(data))
        self.cmap = self.tt.getBestCmap()
        self.glyphs = self.tt.getGlyphSet()
        self.upm = self.tt["head"].unitsPerEm
        self.cff = "CFF " in self.tt

    def shape(self, char):
        if char == DOTLESS and ord(char) not in self.cmap:      # an i without its dot
            return self._part("i", lambda contour, top: contour.y0 < top)
        pen = DecomposingRecordingPen(self.glyphs)
        self.glyphs[self.cmap[ord(char)]].draw(pen)
        return Shape(pen.value)

    def _part(self, char, wanted):
        """The contours of a glyph for which wanted(contour, x-height) holds."""
        whole, top = self.shape(char), self.shape("x").y1
        kept, contour = [], []
        for op, args in whole.ops:
            contour.append((op, args))
            if op in ("closePath", "endPath"):
                if wanted(Shape(contour), top):
                    kept += contour
                contour = []
        if not kept:
            raise ValueError("cannot take the wanted contours out of %r" % char)
        return Shape(kept)

    def accent(self, mark):
        """The accent as the font draws it on a lower-case a: the contours above the letter."""
        top = self.shape("a").y1 - 0.01 * self.upm
        return self._part(unicodedata.normalize("NFC", "a" + mark), lambda contour, _: contour.y0 >= top)

    def advance(self, char):
        if char == DOTLESS and ord(char) not in self.cmap:
            char = "i"
        return self.tt["hmtx"].metrics[self.cmap[ord(char)]][0]


def _split(char):
    """(letter to start from, marks to add). Circumflex and breve stay part of the letter."""
    parts = unicodedata.normalize("NFD", char)
    base, marks = parts[0], parts[1:]
    for mark in (CIRC, BREVE):
        if mark in marks:
            base = unicodedata.normalize("NFC", base + mark)
            marks = marks.replace(mark, "")
    return base, marks


def _compose(font, hook, char, flip):
    base, marks = _split(char)
    if base == "i" and set(marks) - {DOT}:
        base = DOTLESS                           # the tone replaces the dot
    if HORN in marks:                            # use the font's own horned letter if it has one
        horned = unicodedata.normalize("NFC", base + HORN)
        if ord(horned) in font.cmap:
            base, marks = horned, marks.replace(HORN, "")
    letter = font.shape(base)
    em = font.upm
    parts = [(letter, Transform())]
    width = font.advance(base)
    top, bottom = letter.y1, letter.y0
    e, acute = font.shape("e"), font.accent(ACUTE)
    gap = min(max(acute.y0 - e.y1, 0.035 * em), 0.08 * em)

    if HORN in marks:
        comma = font.shape(",")
        scale = 0.8 if base.isupper() else 0.72
        body = letter.x1 - letter.x0
        # an o curves away at its top right, a u has a straight stem there
        left = letter.x1 - body * (0.17 if base in "oO" else 0.07)
        parts.append((comma, comma.moved(scale, left + comma.w * scale / 2, top - comma.h * scale * 0.62)))
        width = max(width, int(left + comma.w * scale + 0.01 * em))

    for mark in marks.replace(HORN, "").replace(DOT, ""):
        shape = hook if mark == HOOK else font.accent(mark)
        scale = (acute.h * 1.15 / hook.h) if mark == HOOK else 1.0
        cx, y0 = letter.cx, top + gap
        under = base.lower()
        if under in "âêô" and mark != TILDE:     # Vietnamese style: beside the circumflex
            plain = font.shape(unicodedata.normalize("NFD", base)[0])
            hat = top - plain.y1                 # height the circumflex adds above the letter
            scale *= 0.8
            # a grave leans towards the circumflex, so it sits further out and higher
            side, rise = (0.36, 0.12) if mark == GRAVE else (0.27, 0.35)
            cx, y0 = letter.cx + letter.w * side, top - hat * rise
        elif under in "âêôă":
            scale *= 0.82
            y0 = top + gap * 0.3
        parts.append((shape, shape.moved(scale, cx, y0)))

    if DOT in marks:
        dot = font.shape(".")
        scale = 0.92
        if base == "y":                          # beside the descender, not under it
            cx, y0 = letter.x0 + letter.w * 0.80, -dot.h * scale - gap
        else:
            cx, y0 = letter.cx, min(bottom, 0) - gap - dot.h * scale
        parts.append((dot, dot.moved(scale, cx, y0)))

    if font.cff:
        pen = T2CharStringPen(width, None)
        for shape, transform in parts:
            shape.draw(pen, transform)
        glyph = pen
    else:
        glyph = TTGlyphPen(None)
        for shape, transform in parts:
            # the borrowed hook comes from a PostScript font: opposite winding, cubic curves
            out = Cu2QuPen(glyph, 1.0, reverse_direction=flip) if shape is hook else glyph
            shape.draw(out, transform)
    pen = BoundsPen(None)
    for shape, transform in parts:
        shape.draw(pen, transform)
    return glyph, width, int(round(pen.bounds[0]))


def _store(font, name, glyph, width, lsb):
    tt = font.tt
    order = tt.getGlyphOrder()
    if font.cff:
        top = tt["CFF "].cff.topDictIndex[0]
        strings = top.CharStrings
        private = top.Private
        glyph._width = width - private.nominalWidthX if width != private.defaultWidthX else None
        charstring = glyph.getCharString(private=private, globalSubrs=top.GlobalSubrs)
        strings.charStringsIndex.append(charstring)
        strings.charStrings[name] = len(strings.charStringsIndex) - 1
        if top.charset is not order:
            top.charset.append(name)
    else:
        tt["glyf"].glyphs[name] = glyph.glyph()
        if tt["glyf"].glyphOrder is not order:
            tt["glyf"].glyphOrder.append(name)
    order.append(name)
    tt["hmtx"].metrics[name] = (width, lsb)
    if "vmtx" in tt:
        tt["vmtx"].metrics[name] = (font.upm, 0)


def add_vietnamese(data, donor_data):
    """Return the font with every Vietnamese letter, or the input if nothing is missing."""
    font = Font(data)
    missing = [c for c in VIETNAMESE if ord(c) not in font.cmap]
    if not missing:
        return data
    donor = Font(donor_data)
    hook = donor.shape(HOOK)
    if font.upm != donor.upm:
        grown = Transform().scale(font.upm / donor.upm)
        hook = Shape([(op, tuple(grown.transformPoint(p) for p in args)) for op, args in hook.ops])
    font.tt.ensureDecompiled()
    made = {}
    for char in missing:
        glyph, width, lsb = _compose(font, hook, char, flip=not font.cff)
        name = "uni%04X.vi" % ord(char)
        _store(font, name, glyph, width, lsb)
        made[ord(char)] = name
    for table in font.tt["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(made)
    out = io.BytesIO()
    font.tt.save(out)
    return out.getvalue()
