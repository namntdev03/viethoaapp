"""Add the Vietnamese letters missing from Poppy Playtime's UI fonts.

Carton Six, Something Strange (TrueType) and ToyBox (CFF) get each new letter composed from the face's own base
letter plus marks drawn here at a weight taken from that face. VCR OSD is a pixel font, so its letters are composed
on its own 100-unit grid; Pixellari (Chapter 3) is a second pixel face on a 64-unit grid. Glyphs the face already has are left as they are; only missing (or blank) ones are added.

    extend(font bytes, pixel=False) -> (new font bytes, number of glyphs added)
"""
import io
import math
import struct
import unicodedata

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

LOWER = "ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ"
LETTERS = sorted(set(LOWER + LOWER.upper()))
GRAVE, ACUTE, HOOK, TILDE, DOT = "\u0300", "\u0301", "\u0309", "\u0303", "\u0323"
CIRC, BREVE, HORN = "\u0302", "\u0306", "\u031b"
TONES = (GRAVE, ACUTE, HOOK, TILDE)


class Face:
    def __init__(self, data):
        self.font = TTFont(io.BytesIO(data))
        self.gs = self.font.getGlyphSet()
        self.cmap = dict(self.font.getBestCmap())
        self.cff = "CFF " in self.font

    def rec(self, ch):
        p = DecomposingRecordingPen(self.gs)
        self.gs[self.cmap[ord(ch)]].draw(p)
        return p

    @staticmethod
    def bounds(rec):
        b = BoundsPen(None)
        rec.replay(b)
        return b.bounds

    def has(self, ch):
        return ord(ch) in self.cmap and self.bounds(self.rec(ch)) is not None

    def advance(self, ch):
        return self.font["hmtx"][self.cmap[ord(ch)]][0]

    # ---- output --------------------------------------------------------------------------------------------
    def add(self, glyphs):
        """glyphs: [(char, recording, advance)]"""
        order = self.font.getGlyphOrder()
        hmtx = self.font["hmtx"]
        names = []
        for ch, rec, adv in glyphs:
            name = "vi%04X" % ord(ch)
            b = self.bounds(rec)
            if self.cff:
                top = self.font["CFF "].cff.topDictIndex[0]
                strings, private = top.CharStrings, top.Private
                pen = T2CharStringPen(adv, self.gs, roundTolerance=0.5)
                rec.replay(pen)
                cs = pen.getCharString(private=private, globalSubrs=top.GlobalSubrs)
                strings.charStringsIndex.append(cs)
                strings.charStrings[name] = len(strings.charStringsIndex) - 1
                top.charset.append(name) if top.charset is not order else None
            else:
                pen = TTGlyphPen(None)
                rec.replay(pen)
                self.font["glyf"].glyphs[name] = pen.glyph()
            if name not in order:
                order.append(name)
            hmtx.metrics[name] = (adv, int(b[0]) if b else 0)
            names.append((ch, name))
        self.font.setGlyphOrder(order)
        if not self.cff:
            self.font["glyf"].glyphOrder = order
        for table in self.font["cmap"].tables:
            if table.isUnicode():
                for ch, name in names:
                    table.cmap[ord(ch)] = name
        if "post" in self.font and self.font["post"].formatType == 2.0:
            self.font["post"].extraNames = []
            self.font["post"].mapping = {}
        for tag in ("hdmx", "VDMX", "LTSH", "FFTM"):              # per-glyph caches that would now be short
            if tag in self.font:
                del self.font[tag]
        out = io.BytesIO()
        self.font.save(out)
        return out.getvalue()


# ---- outline faces -----------------------------------------------------------------------------------------
def thick(points, width):
    """polyline -> closed polygon of the given width"""
    left, right = [], []
    for i, (x, y) in enumerate(points):
        x0, y0 = points[max(0, i - 1)]
        x1, y1 = points[min(len(points) - 1, i + 1)]
        length = math.hypot(x1 - x0, y1 - y0) or 1.0
        nx, ny = -(y1 - y0) / length, (x1 - x0) / length
        left.append((x + nx * width / 2, y + ny * width / 2))
        right.append((x - nx * width / 2, y - ny * width / 2))
    return left + right[::-1]


def area(poly):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1])) / 2


class Outline(Face):
    def measure(self):
        b = self.bounds(self.rec("H"))
        self.cap = b[3]
        i = self.bounds(self.rec("I"))
        stem = min(i[2] - i[0], (b[2] - b[0]) * 0.3)
        self.t = min(stem * 0.50, self.cap * 0.105)              # mark stroke
        self.mh = self.cap * 0.17                                # mark height
        self.mw = self.cap * 0.34                                # mark width
        self.gap = self.cap * 0.035
        # outer contours of a TrueType face run clockwise, of a CFF face counter-clockwise
        self.sign = 1 if self.cff else -1
        d, up = self.bounds(self.rec("d")), self.bounds(self.rec("D"))
        self.caps_only = abs((d[2] - d[0]) - (up[2] - up[0])) < (up[2] - up[0]) * 0.06 and abs(d[3] - up[3]) < self.cap * 0.06

    @staticmethod
    def contours(rec):
        out, cur = [], []
        for op, args in rec.value:
            cur.append((op, args))
            if op in ("closePath", "endPath"):
                out.append(cur)
                cur = []
        return out

    @staticmethod
    def points(contour):
        return [p for _op, args in contour for p in args if p is not None]

    def direction(self, rec):
        """wind new shapes like the letter they overlap (some faces are mixed), or the overlap turns into a hole"""
        main = max((self.points(c) for c in self.contours(rec)), key=lambda p: abs(area(p)))
        self.sign = 1 if area(main) > 0 else -1

    def dotless(self, rec):
        """the letter without whatever floats above its stem: a tone mark takes the place of the dot of i"""
        parts = self.contours(rec)
        stem = max((self.points(c) for c in parts), key=lambda p: abs(area(p)))
        top = max(y for _x, y in stem)
        out = RecordingPen()
        for c in parts:
            if min(y for _x, y in self.points(c)) <= top:
                out.value.extend(c)
        return out

    def shape(self, poly):
        if (area(poly) > 0) != (self.sign > 0):
            poly = poly[::-1]
        r = RecordingPen()
        r.moveTo(poly[0])
        for p in poly[1:]:
            r.lineTo(p)
        r.closePath()
        return r

    def stroke(self, points, width=None):
        return self.shape(thick(points, width or self.t))

    def mark(self, m, cx, y, scale=1.0):
        """a mark whose lowest point sits at y, centred on cx -> (recording, top)"""
        w, h, t = self.mw * scale, self.mh * scale, self.t * scale
        y0 = y + t / 2
        if m == ACUTE:
            pts = [(cx - w * 0.20, y0), (cx + w * 0.22, y0 + h - t / 2)]
        elif m == GRAVE:
            pts = [(cx + w * 0.20, y0), (cx - w * 0.22, y0 + h - t / 2)]
        elif m == CIRC:
            pts = [(cx - w / 2, y0), (cx, y0 + h - t * 0.7), (cx + w / 2, y0)]
        elif m == BREVE:
            pts = [(cx - w / 2 * math.cos(math.radians(a)), y0 + (h - t * 0.7) * (1 - math.sin(math.radians(a))))
                   for a in range(0, 181, 15)]
        elif m == TILDE:
            pts = [(cx - w / 2 + w * i / 16, y0 + (h - t) * (0.5 + 0.42 * math.sin(2 * math.pi * i / 16)))
                   for i in range(17)]
        else:                                                    # hook above
            r = w * 0.24
            mid = y0 + h * 0.85 - r
            pts = [(cx + r * math.cos(math.radians(a)), mid + r * math.sin(math.radians(a)))
                   for a in range(160, -71, -23)]
            pts.append((cx, y0))
        rec = self.stroke(pts, t)
        return rec, self.bounds(rec)[3]

    def top_center(self, rec):
        b = self.bounds(rec)
        low = b[3] - (b[3] - b[1]) * 0.25
        xs = [p[0] for _op, args in rec.value for p in args if p is not None and p[1] >= low]
        return (min(xs) + max(xs)) / 2 if xs else (b[0] + b[2]) / 2

    def compose(self, ch):
        if ch in "đĐ":
            return self.d_stroke(ch)
        parts = unicodedata.normalize("NFD", ch)
        base, marks = parts[0], parts[1:]
        shape = next((m for m in marks if m in (CIRC, BREVE)), None)
        tone = next((m for m in marks if m in TONES), None)
        rec = self.rec(base)
        self.direction(rec)
        if base in "iI" and tone:
            rec = self.dotless(rec)
        adv = self.advance(base)
        ready = unicodedata.normalize("NFC", base + (shape or ""))
        have_shape = shape and self.has(ready)
        stacked = shape and tone
        squash = 0.84 if stacked else (0.93 if (shape or tone) and base.isupper() else 1.0)

        def scaled(r):
            out = RecordingPen()
            r.replay(TransformPen(out, (1, 0, 0, squash, 0, 0)))
            return out

        letter = scaled(rec)
        cx = self.top_center(letter)
        top = self.bounds(letter)[3]
        pieces = [letter]
        if HORN in marks:
            xmax = self.bounds(letter)[2]
            x, y, h = xmax - self.t * 0.7, top, self.mh
            pieces.append(self.stroke([(x, y - h * 0.85), (x + self.t * 0.75, y - h * 0.45),
                                       (x + self.t * 1.05, y + h * 0.10), (x + self.t * 0.75, y + h * 0.55)],
                                      self.t * 0.9))
            adv = max(adv, int(x + self.t * 1.7))
        if shape and have_shape and not stacked:
            letter = self.rec(ready)                              # the face's own circumflex
            pieces[0] = letter
            top = self.bounds(letter)[3]
        elif shape:
            m, top = self.mark(shape, cx, top + self.gap, 0.82 if stacked else 1.0)
            pieces.append(m)
        if tone:
            m, top = self.mark(tone, cx, top + self.gap, 0.82 if stacked else 1.0)
            pieces.append(m)
        if DOT in marks:
            bottom = min(self.bounds(pieces[0])[1], 0)
            r = self.t * 0.92                                     # as wide as a stem, or it vanishes at menu sizes
            y = bottom - self.gap * 1.2 - r
            pieces.append(self.shape([(cx + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)))
                                      for a in range(0, 360, 30)]))
        out = RecordingPen()
        for p in pieces:
            out.value.extend(p.value)
        return out, adv

    def d_stroke(self, ch):
        base = "D" if ch == "Đ" or self.caps_only else "d"
        rec = self.rec(base)
        self.direction(rec)
        b = self.bounds(rec)
        t = self.t * 0.95
        stem = self.t * 2.0
        # a lowercase-style face draws D like d and the other way round: go by where the tall stroke is
        high = [x for c in self.contours(rec) for x, y in self.points(c) if y >= b[1] + (b[3] - b[1]) * 0.92]
        if min(high) <= (b[0] + b[2]) / 2:
            x0, x1, y = b[0] - stem * 0.25, b[0] + stem * 1.55, self.cap * 0.50
        else:
            x0, x1, y = b[2] - stem * 1.7, b[2] + stem * 0.3, b[3] * 0.80
        bar = self.shape([(x0, y - t / 2), (x1, y - t / 2), (x1, y + t / 2), (x0, y + t / 2)])
        out = RecordingPen()
        out.value.extend(rec.value + bar.value)
        return out, self.advance(base)


# ---- the pixel face (VCR OSD) ------------------------------------------------------------------------------
CELL = 100
PIXEL_MARKS = {                                                  # rows from the top, the last row is the lowest
    ACUTE: ("......###...", ".....###....", "....##......"),
    GRAVE: ("...###......", "....###.....", "......##...."),
    CIRC: (".....##.....", "...##..##..."),
    BREVE: ("...##..##...", "....####...."),
    TILDE: ("....##..#...", "...#..##...."),
    HOOK: (".....###....", ".......##...", "......##...."),
}


# The face's own lowercase g stops at the baseline and reads exactly like 9 ("Hu99y"): this one has a tail.
PIXEL_G = (                                                      # rows 11 down to -2, the baseline row is 1
    "...#####.##.",
    "..#########.",
    ".###....###.",
    ".##......##.",
    ".##......##.",
    ".##......##.",
    ".###....###.",
    "..#########.",
    "...#####.##.",
    ".........##.",
    ".........##.",
    ".##.....###.",
    "..########..",
    "...######...",
)


class Pixel(Face):
    cell, columns, rows = CELL, range(12), range(-4, 20)

    def pixels(self, ch):
        loops, loop = [], []
        for op, args in self.rec(ch).value:
            if op == "moveTo":
                loop = [args[0]]
            elif op == "lineTo":
                loop.append(args[0])
            elif op == "closePath":
                loops.append(loop)
            else:
                raise ValueError("%s is not a pixel glyph" % ch)

        def inside(x, y):
            wind = 0
            for pts in loops:
                for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                    if (y0 <= y) != (y1 <= y) and x0 + (y - y0) * (x1 - x0) / (y1 - y0) > x:
                        wind += 1 if y1 > y0 else -1
            return wind != 0
        return {(x, y) for x in self.columns for y in self.rows
                if inside((x + .5) * self.cell, (y + .5) * self.cell)}

    def compose(self, ch):
        if ch == "Đ":
            px = self.pixels("D") | {(x, y) for x in range(0, 5) for y in (7, 8)}
            return self.draw(px), self.advance("D")
        if ch == "đ":
            px = self.pixels("d") | {(x, y) for x in range(6, 12) for y in (12,)}
            return self.draw(px), self.advance("d")
        parts = unicodedata.normalize("NFD", ch)
        base, marks = parts[0], parts[1:]
        shape = next((m for m in marks if m in (CIRC, BREVE)), None)
        tone = next((m for m in marks if m in TONES), None)
        upper = base.isupper()
        short = unicodedata.normalize("NFC", base + ACUTE)        # the face draws accented letters shorter
        limit = 12 if upper else 10
        if (shape or tone) and self.has(short):
            px = {p for p in self.pixels(short) if p[1] <= limit}
        else:
            px = self.pixels(base)
        if HORN in marks:
            top = max(y for _x, y in px)
            px |= {(10, top), (10, top + 1), (11, top + 1), (11, top + 2)}
        low = (13 if upper else 12)
        if shape:
            rows = PIXEL_MARKS[shape]
            px |= self.stamp(rows, low)
            low += len(rows) + (0 if upper else 1)
        if tone:
            rows = PIXEL_MARKS[tone]
            if shape:
                rows = rows[:2]                                   # two rows keep the stack inside the line
                low = 16 if upper else 15
            px |= self.stamp(rows, low)
        if DOT in marks:
            bottom = min(y for _x, y in px)
            px |= {(x, y) for x in (5, 6) for y in (bottom - 3, bottom - 2)}
        return self.draw(px), self.advance(base)

    @staticmethod
    def stamp(rows, low):
        return {(x, low + len(rows) - 1 - i) for i, row in enumerate(rows) for x, c in enumerate(row) if c == "#"}

    def draw(self, px):
        """trace the outline of the pixel set: one clean contour per island or hole, wound like the face's own"""
        edges = {}                                                # start point -> end points
        for x, y in px:
            square = ((x, y), (x, y + 1), (x + 1, y + 1), (x + 1, y))    # clockwise = outer contour
            for a, b in zip(square, square[1:] + square[:1]):
                if a in edges.get(b, ()):
                    edges[b].remove(a)                            # shared by two pixels: not part of the outline
                    if not edges[b]:
                        del edges[b]
                else:
                    edges.setdefault(a, []).append(b)
        rec = RecordingPen()
        while edges:
            start = min(edges)
            loop, prev, at = [start], None, start
            while True:
                options = edges[at]
                if len(options) > 1 and prev:                     # pixels touching by a corner: keep turning right
                    dx, dy = at[0] - prev[0], at[1] - prev[1]
                    options.sort(key=lambda q: (q[0] - at[0], q[1] - at[1]) != (dy, -dx))
                nxt = options.pop(0)
                if not options:
                    del edges[at]
                prev, at = at, nxt
                if at == start:
                    break
                loop.append(at)
            corners = [q for k, q in enumerate(loop)
                       if (q[0] - loop[k - 1][0]) * (loop[(k + 1) % len(loop)][1] - q[1])
                       != (q[1] - loop[k - 1][1]) * (loop[(k + 1) % len(loop)][0] - q[0])]
            rec.moveTo((round(corners[0][0] * self.cell), round(corners[0][1] * self.cell)))
            for x, y in corners[1:]:
                rec.lineTo((round(x * self.cell), round(y * self.cell)))
            rec.closePath()
        return rec


# ---- Videotype (the tape face of Chapters 4 and 5) ---------------------------------------------------------
class PixelVideo(Pixel):
    """the grid of VCR OSD with bigger cells, its letters one cell further left and one lower: shift them onto VCR's
    cells, compose as there, and shift back"""
    cell, columns, rows = 1365 / 12, range(-1, 12), range(-5, 20)

    def pixels(self, ch):
        return {(x + 1, y + 1) for x, y in super().pixels(ch)}

    def draw(self, px):
        return super().draw({(x - 1, y - 1) for x, y in px})


# ---- the second pixel face (Pixellari, Chapter 3) -----------------------------------------------------------
SMALL_MARKS = {                                                  # rows from the top, centred on the letter
    ACUTE: (".#", "#."),
    GRAVE: ("#.", ".#"),
    CIRC: (".##.", "#..#"),
    BREVE: ("#..#", ".##."),
    TILDE: (".#.#", "#.#."),
    HOOK: ("##.", ".#."),
}


class PixelSmall(Pixel):
    """11-pixel capitals, 8-pixel x-height, 2-pixel strokes; the face already has grave, acute, tilde and circumflex
    forms of most vowels, so only horns, dots, hooks and stacked marks are drawn here"""
    cell, columns, rows = 64, range(-1, 20), range(-6, 20)

    def compose(self, ch):
        if ch in "đĐ":
            raise ValueError("the face has its own " + ch)
        parts = unicodedata.normalize("NFD", ch)
        base, marks = parts[0], parts[1:]
        shape = next((m for m in marks if m in (CIRC, BREVE)), None)
        tone = next((m for m in marks if m in TONES), None)
        upper = base.isupper()
        ready = unicodedata.normalize("NFC", base + (shape or tone or ""))
        have_ready = (shape or tone) and self.has(ready)
        if have_ready:
            px = self.pixels(ready)                              # the face's own marked letter
        else:
            px = self.pixels(base)
            if base == "i" and tone:
                px = {p for p in px if p[1] <= 7}                # a tone takes the place of the dot
            if upper and (shape or tone):                        # make room the way the face's own capitals do
                px = {p for p in self.pixels(unicodedata.normalize("NFC", base + ACUTE)) if p[1] <= 9} or px
        body = {p for p in px if p[1] <= (9 if upper else 7)}
        xs = [x for x, _y in body]
        middle = (min(xs) + max(xs) + 1) / 2
        adv = self.advance(base)
        if HORN in marks:
            top, right = max(y for _x, y in body), max(x for x, _y in body)
            px |= {(right + 1, top), (right + 1, top + 1), (right + 2, top + 1)}
            adv = max(adv, (right + 4) * self.cell)
        low = 10 if upper else 9
        if shape and not have_ready:
            px |= self.centred(SMALL_MARKS[shape], middle, low)
        if tone and not (have_ready and not shape):
            px |= self.centred(SMALL_MARKS[tone], middle, low + 2 if shape else low)
        if DOT in marks:
            bottom = min(y for _x, y in px)
            x = int(middle) - 1
            px |= {(x + i, bottom - 3 + j) for i in (0, 1) for j in (0, 1)}
        return self.draw(px), adv

    def centred(self, pattern, middle, low):
        x = int(middle - len(pattern[0]) / 2 + 0.5)
        return {(x + i, low + len(pattern) - 1 - r) for r, row in enumerate(pattern)
                for i, c in enumerate(row) if c == "#"}


def unwrap(data):
    """Chapter 5 keeps a face as its length, the font, then a few more bytes -> (font, those bytes)"""
    n, = struct.unpack_from("<I", data)
    return data[4:4 + n], data[4 + n:]


def wrap(font, tail):
    return struct.pack("<I", len(font)) + font + tail


def extend(data, pixel=False):
    """pixel: False for an outline face, True for VCR OSD, "pixellari" for Chapter 3's menu face, "video" for
    the tape face of Chapters 4 and 5"""
    face = {"pixellari": PixelSmall, "video": PixelVideo, True: Pixel, False: Outline}[pixel](data)
    if not pixel:
        face.measure()
    glyphs = []
    for ch in LETTERS:
        if not face.has(ch):
            rec, adv = face.compose(ch)
            glyphs.append((ch, rec, adv))
    if pixel is True and min(y for _x, y in face.pixels("g")) > 0:       # no tail: the g that looks like 9
        glyphs.append(("g", face.draw(face.stamp(PIXEL_G, -2)), face.advance("g")))
    return face.add(glyphs), len(glyphs)
