"""Add the missing Vietnamese letters to Grounded's Gill Sans faces (TrueType 'glyf' flavour).

Every new glyph is composed from outlines that already exist in the same face (letters, grave / acute / circumflex /
tilde / breve / period) so the weight and style match. Hook-above, horn and the stroke of Đ / đ are drawn here with a
stroke width derived from the face's own stem width.
"""
import math
import unicodedata

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

VI_LOWER = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
VI_CHARS = VI_LOWER + VI_LOWER.upper().replace("Ỳ", "Ỳ")
VI_CHARS = "".join(sorted(set(VI_LOWER + "".join(c.upper() for c in VI_LOWER))))

GRAVE, ACUTE, HOOK, TILDE, DOT = "̀", "́", "̉", "̃", "̣"
CIRC, BREVE, HORN = "̂", "̆", "̛"


class Face:
    def __init__(self, path):
        self.font = TTFont(path)
        self.gs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.new = {}                                    # glyph name -> (TTGlyph, advance)

    # ---- outline helpers
    def rec(self, ch):
        p = RecordingPen()
        self.gs[self.cmap[ord(ch)]].draw(p)
        return p

    @staticmethod
    def bounds(rec):
        b = BoundsPen(None)
        rec.replay(b)
        return b.bounds

    @staticmethod
    def moved(rec, sx=1.0, sy=1.0, dx=0.0, dy=0.0):
        out = RecordingPen()
        rec.replay(TransformPen(out, (sx, 0, 0, sy, dx, dy)))
        return out

    @staticmethod
    def merge(*recs):
        out = RecordingPen()
        for r in recs:
            for op, args in r.value:
                out.value.append((op, args))
        return out

    # ---- measurements of this face
    def measure(self):
        c = self.cmap
        bb = lambda ch: self.bounds(self.rec(ch))
        self.stem = bb("I")[2] - bb("I")[0]
        self.xtop = bb("x")[3]
        self.cap = bb("H")[3]
        self.acute_b = bb("´")
        self.circ_up = self.bounds(self.rec("Â"))[3] - self.bounds(self.rec("â"))[3]    # accent lift for capitals
        self.mark_h = self.acute_b[3] - self.acute_b[1]
        self.mark_w = self.acute_b[2] - self.acute_b[0]

    # ---- custom shapes
    def stroke_poly(self, pts, t):
        """Thick polyline -> closed polygon (list of points)."""
        left, right = [], []
        n = len(pts)
        for i, (x, y) in enumerate(pts):
            x0, y0 = pts[max(0, i - 1)]
            x1, y1 = pts[min(n - 1, i + 1)]
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            left.append((x + nx * t / 2, y + ny * t / 2))
            right.append((x - nx * t / 2, y - ny * t / 2))
        return left + right[::-1]

    def outer_sign(self):
        """+1 if outer contours of this face run counter-clockwise, -1 if clockwise (measured on 'I')."""
        if not hasattr(self, "_osign"):
            pts = []
            for op, args in self.rec("I").value:
                pts += [p for p in args if p is not None]
            self._osign = 1 if self.area(pts) > 0 else -1
        return self._osign

    @staticmethod
    def area(pts):
        return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2

    def poly_rec(self, poly):
        if (self.area(poly) > 0) != (self.outer_sign() > 0):
            poly = poly[::-1]                            # same winding as the face's own outlines
        r = RecordingPen()
        r.moveTo(poly[0])
        for p in poly[1:]:
            r.lineTo(p)
        r.closePath()
        return r

    def hook_mark(self):
        """Hook above (̉): ~250 degree arc, centred on x = 0, bottom at y = 0."""
        t = self.stem * 0.44
        w = self.mark_w * 0.86
        R = (w - t) / 2
        pts = []
        for i in range(25):
            a = math.radians(150 - i * (235 / 24))
            pts.append((R * math.cos(a), R * math.sin(a)))
        poly = self.stroke_poly(pts, t)
        rec = self.poly_rec(poly)
        b = self.bounds(rec)
        return self.moved(rec, dx=-(b[0] + b[2]) / 2, dy=-b[1])

    def horn(self, x_right, y_top, size):
        """Horn on the upper right of o / u. x_right,y_top = body corner; size ~ x-height."""
        t = self.stem * 0.46
        pts = []
        for i in range(14):
            s = i / 13
            x = x_right - size * 0.16 + size * (0.26 * s)
            y = y_top - size * 0.22 + size * (0.30 * math.sin(s * math.pi * 0.62))
            pts.append((x, y))
        return self.poly_rec(self.stroke_poly(pts, t))

    # ---- composing
    def base_rec(self, ch, tones_above):
        if ch.lower() == "i" and tones_above:
            return self.rec("ı" if ch == "i" else "I")
        return self.rec(ch)

    def region_center(self, rec):
        """Horizontal centre of the upper part of an outline (follows slant / round tops)."""
        b = self.bounds(rec)
        lo = b[3] - (b[3] - b[1]) * 0.30
        xs = []
        cur = None
        for op, args in rec.value:
            for p in args:
                if p is not None and p[1] >= lo:
                    xs.append(p[0])
        if not xs:
            return (b[0] + b[2]) / 2
        return (min(xs) + max(xs)) / 2

    def compose(self, ch):
        d = unicodedata.normalize("NFD", ch)
        base = d[0]
        marks = d[1:]
        upper = base.isupper()
        lift = self.circ_up if upper else 0.0
        tones = [m for m in marks if m in (GRAVE, ACUTE, HOOK, TILDE)]
        shape = [m for m in marks if m in (CIRC, BREVE, HORN)]
        dot = DOT in marks
        mark_chars = {GRAVE: "`", ACUTE: "´", TILDE: "˜", CIRC: "ˆ", BREVE: "˘"}

        if ch == "đ" or ch == "Đ":
            return self.d_stroke(ch)

        # base with shape modifier
        if HORN in shape:
            rec = self.base_rec(base, bool(tones))
            b = self.bounds(rec)
            body = rec
            h = self.horn(b[2] - self.stem * 0.05, b[3], self.xtop if not upper else self.cap)
            rec = self.merge(rec, h)
            top_rec = body
        elif CIRC in shape and ord(unicodedata.normalize("NFC", base + CIRC)) in self.cmap:
            rec = self.rec(unicodedata.normalize("NFC", base + CIRC))
            top_rec = rec
        else:
            rec = self.base_rec(base, bool(tones))
            top_rec = rec
        cx = self.region_center(top_rec)
        sh_box = None
        if shape and shape[0] in (CIRC, BREVE) and not (CIRC in shape and ord(unicodedata.normalize("NFC", base + CIRC)) in self.cmap):
            m = self.rec(mark_chars[shape[0]])
            mb = self.bounds(m)
            rec = self.merge(rec, self.moved(m, dx=cx - (mb[0] + mb[2]) / 2, dy=lift))
        if shape and shape[0] in (CIRC, BREVE):
            mb = self.bounds(self.rec(mark_chars[shape[0]]))
            sh_box = (cx - (mb[2] - mb[0]) / 2, mb[1] + lift, cx + (mb[2] - mb[0]) / 2, mb[3] + lift)
            if CIRC in shape and ord(unicodedata.normalize("NFC", base + CIRC)) in self.cmap:
                full = self.bounds(rec)
                sh_box = (cx - (mb[2] - mb[0]) / 2, full[3] - (mb[3] - mb[1]), cx + (mb[2] - mb[0]) / 2, full[3])

        # tone mark
        for t in tones:
            if sh_box is None:
                if t == HOOK:
                    m = self.hook_mark()
                    mb = self.bounds(m)
                    gap = self.acute_b[1] - self.xtop
                    top = self.bounds(top_rec)[3]
                    y = (top if not upper else top) + max(gap, self.mark_h * 0.35) + (0 if upper else 0)
                    rec = self.merge(rec, self.moved(m, dx=cx, dy=y))
                else:
                    m = self.rec(mark_chars[t])
                    mb = self.bounds(m)
                    rec = self.merge(rec, self.moved(m, dx=cx - (mb[0] + mb[2]) / 2, dy=lift))
            else:
                sx0, sy0, sx1, sy1 = sh_box
                sw, sh = sx1 - sx0, sy1 - sy0
                s = 0.82
                if t in (ACUTE, GRAVE):
                    m = self.rec(mark_chars[t])
                    mb = self.bounds(m)
                    mw, mh = (mb[2] - mb[0]) * s, (mb[3] - mb[1]) * s
                    sign = 1 if t == ACUTE else -1
                    tx = cx + sign * sw * 0.36
                    ty = sy1 - mh * 0.42
                    rec = self.merge(rec, self.moved(m, sx=s, sy=s, dx=tx - s * (mb[0] + mb[2]) / 2, dy=ty - s * mb[1]))
                elif t == TILDE:
                    m = self.rec("˜")
                    mb = self.bounds(m)
                    mh = (mb[3] - mb[1]) * s
                    rec = self.merge(rec, self.moved(m, sx=s, sy=s, dx=cx - s * (mb[0] + mb[2]) / 2, dy=sy1 + self.mark_h * 0.06 - s * mb[1]))
                else:  # hook
                    m = self.hook_mark()
                    rec = self.merge(rec, self.moved(m, sx=s, sy=s, dx=cx + sw * 0.05, dy=sy1 + self.mark_h * 0.10))
        if dot:
            full = self.bounds(rec)
            m = self.rec(".")
            mb = self.bounds(m)
            s = 0.80
            ymin = min(full[1], -9)
            rec = self.merge(rec, self.moved(m, sx=s, sy=s, dx=cx - s * (mb[0] + mb[2]) / 2, dy=ymin - 45 - s * mb[3]))
        return rec

    def d_stroke(self, ch):
        rec = self.rec("D" if ch == "Đ" else "d")
        b = self.bounds(rec)
        t = self.stem * 0.60
        if ch == "Đ":
            x0 = max(2, b[0] - self.stem * 0.55)
            x1 = b[0] + self.stem * 1.35
            ymid = self.cap * 0.50
        else:
            x1 = b[2] + self.stem * 0.30
            x0 = x1 - self.stem * 2.1
            ymid = (b[3]) * 0.72
        bar = self.poly_rec([(x0, ymid - t / 2), (x1, ymid - t / 2), (x1, ymid + t / 2), (x0, ymid + t / 2)])
        return self.merge(rec, bar)

    # ---- output
    def add(self, ch):
        rec = self.compose(ch)
        pen = TTGlyphPen(self.gs)
        rec.replay(pen)
        glyph = pen.glyph()
        name = "uni%04X" % ord(ch)
        src = {"Đ": "D", "đ": "d"}.get(ch) or unicodedata.normalize("NFD", ch)[0]
        adv = self.font["hmtx"][self.cmap[ord(src)]][0]
        b = self.bounds(rec)
        adv = max(adv, int(b[2] + self.stem * 0.12)) if b else adv
        self.new[ch] = (name, glyph, adv, b)

    def build(self, chars=VI_CHARS):
        self.measure()
        for ch in chars:
            if ord(ch) not in self.cmap:
                self.add(ch)
        font = self.font
        order = font.getGlyphOrder()
        glyf, hmtx = font["glyf"], font["hmtx"]
        for ch, (name, glyph, adv, b) in self.new.items():
            order.append(name)
            glyf.glyphs[name] = glyph
            hmtx.metrics[name] = (adv, int(b[0]) if b else 0)
        font.setGlyphOrder(order)
        glyf.glyphOrder = order
        for t in font["cmap"].tables:
            if t.isUnicode():
                for ch, (name, *_r) in self.new.items():
                    t.cmap[ord(ch)] = name
        if "post" in font and font["post"].formatType == 2.0:
            font["post"].extraNames = []
            font["post"].mapping = {}
        return len(self.new)


def extend(src, dst):
    f = Face(src)
    n = f.build()
    f.font.save(dst)
    return n


def extend_bytes(data):
    """Same as extend() for in-memory fonts. Returns (new font bytes, glyphs added)."""
    import io
    f = Face(io.BytesIO(data))
    n = f.build()
    out = io.BytesIO()
    f.font.save(out)
    return out.getvalue(), n


if __name__ == "__main__":
    import sys
    print(extend(sys.argv[1], sys.argv[2]), "glyphs added")
