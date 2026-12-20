"""Them chu Viet vao phong bitmap Boxed cua Dying Light 1.

Phong cua game: tep .fm (van ban, Char(ma, rong, x0, y0, x1, y1, 0)) + anh DXT5 2048x4096
(boxed_semibold_30 / boxed_semibold_44) trong menu_common_PC.rpack. Moi o chu cao bang
FontHeight, chua ca khoang tren/duoi nen duong chan chu giong nhau moi chu.

Chu Viet thieu duoc ghep tu net cua chinh phong: dau sac/huyen/nga/mu tu a-sac..., dau trang
tu G-trang, cham duoi tu cham chu i, dau hoi tu dau ?, rau o/u tu dau phay xoay nguoc,
gach d tu D-gach (U+00D0). Chu moi duoc dat vao cho trong cua anh (theo khoi 4x4, cach 1 khoi).
"""
import re
import unicodedata

from PIL import Image

# phong -> anh (theo basicfonts.scr)
FONTS = {
    "boxed_regular_10": 30, "boxed_regular italic_17": 30, "boxed_regular italic_10": 30,
    "boxed_medium italic_10": 30, "boxed_medium italic_13": 30, "boxed_medium_13": 30,
    "boxed_light_15": 30, "boxed_light_22": 30, "boxed_bold_21": 30, "boxed_medium_22": 44,
    "boxed_semibold_15": 30, "boxed_semibold italic_15": 44, "boxed_semibold italic_29": 44,
    "boxed_regular_15": 30, "boxed_semibold_30": 30, "boxed_semibold_44": 44,
    "boxed_regular_28": 30, "boxed_regular_42": 44,
}

VOWELS = "aăâeêioôơuưyAĂÂEÊIOÔƠUƯY"
TONES = {"": "", "̀": "grave", "́": "acute", "̉": "hook", "̃": "tilde", "̣": "dot"}


def vietnamese_chars():
    out = set("đĐ")
    for v in VOWELS:
        for t in TONES:
            out.add(unicodedata.normalize("NFC", v + t))
    return sorted(out)


CHAR_RE = re.compile(r"Char\(\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(-?\d+)\)")


class FM:
    def __init__(self, text):
        self.text = text
        self.chars = {}
        for m in CHAR_RE.finditer(text):
            self.chars[int(m[1])] = tuple(int(x) for x in m.groups()[1:])
        self.height = int(re.search(r"FontHeight\((\d+)\)", text)[1])

    def render(self, extra):
        """extra: {code: (adv, x0, y0, x1, y1)}; Char lines are rewritten in code order."""
        lines = self.text.split("\r\n")
        allc = dict(self.chars)
        for c, v in extra.items():
            allc[c] = tuple(v) + (0,)
        out, done = [], False
        for ln in lines:
            if CHAR_RE.match(ln.strip()):
                if not done:
                    for c in sorted(allc):
                        out.append("Char(%4d, %s)" % (c, ", ".join(str(x) for x in allc[c])))
                    done = True
                continue
            out.append(ln)
        return "\r\n".join(out)


# ---------- anh alpha (L) ----------

def bbox_rows(im, y0=0, y1=None):
    """bbox of alpha>0 within rows y0..y1 (relative to im)."""
    y1 = im.height if y1 is None else y1
    if y1 <= y0:
        return None
    b = im.crop((0, y0, im.width, y1)).getbbox()
    return None if b is None else (b[0], b[1] + y0, b[2], b[3] + y0)


def subtract(a, b):
    """pixels of a where b is empty (same size)."""
    out = Image.new("L", a.size, 0)
    pa, pb = a.load(), b.load()
    po = out.load()
    for y in range(a.height):
        for x in range(a.width):
            if pa[x, y] and pb[x, y] < 40:
                po[x, y] = pa[x, y]
    return out


def body_center(im, y0, y1):
    """x center of ink in rows y0..y1."""
    tot = sx = 0
    p = im.load()
    for y in range(max(0, y0), min(im.height, y1)):
        for x in range(im.width):
            v = p[x, y]
            tot += v
            sx += v * x
    return sx / tot if tot else im.width / 2


class Mark:
    """a mark bitmap and where it sat relative to its base in the source glyph."""

    def __init__(self, img, dx, gap):
        self.img = img      # cropped to ink
        self.dx = dx        # mark center - base top-band center
        self.gap = gap      # base top - mark bottom


class Font:
    def __init__(self, name, fm, atlas):
        self.name, self.fm, self.atlas = name, fm, atlas
        self.H = fm.height
        self.cache = {}
        x = self.glyph("x")
        bx = x.getbbox()
        self.base = bx[3]
        self.xh = bx[1]
        self.cap = self.glyph("H").getbbox()[1]
        l = self.glyph("l")
        lb = l.getbbox()
        h = lb[3] - lb[1]
        top = body_center(l, lb[1], lb[1] + max(2, h // 5))
        bot = body_center(l, lb[3] - max(2, h // 5), lb[3])
        self.slant = (top - bot) / h if h else 0
        self.marks = {}
        self._extract()

    def has(self, ch):
        return ord(ch) in self.fm.chars

    def glyph(self, ch):
        if ch not in self.cache:
            adv, x0, y0, x1, y1, _ = self.fm.chars[ord(ch)]
            self.cache[ch] = self.atlas.crop((x0, y0, x1, y1)).split()[3]
        return self.cache[ch].copy()

    def top_of(self, ch):
        return self.glyph(ch).getbbox()[1]

    def _band_center(self, im, top):
        return body_center(im, top, top + max(2, (self.base - self.xh) // 3))

    def _mark_from(self, src, base, top_limit=None):
        s, b = self.glyph(src), self.glyph(base)
        if s.size != b.size:
            w = max(s.width, b.width)
            s2 = Image.new("L", (w, s.height)); s2.paste(s, (0, 0)); s = s2
            b2 = Image.new("L", (w, b.height)); b2.paste(b, (0, 0)); b = b2
        btop = b.getbbox()[1]
        lim = btop if top_limit is None else top_limit
        d = subtract(s, b)
        bb = bbox_rows(d, 0, lim)
        if bb is None:
            raise ValueError("no mark %s-%s in %s" % (src, base, self.name))
        img = d.crop(bb)
        cx = (bb[0] + bb[2]) / 2
        return Mark(img, cx - self._band_center(b, btop), btop - bb[3])

    def _extract(self):
        m = self.marks
        for key, lo, up in (("acute", "á", "Á"), ("grave", "à", "À"), ("tilde", "ã", "Ã"), ("circ", "â", "Â")):
            m[key] = self._mark_from(lo, "a")
            m[key.upper()] = self._mark_from(up, "A")
        m["breve"] = self._mark_from("ğ", "g")
        m["BREVE"] = self._mark_from("Ğ", "G")
        # dot below: dot of i (i minus dotless i)
        dot = self._mark_from("i", "ı")
        m["dot"] = Mark(dot.img, 0, max(1, round((self.base - self.xh) * 0.12)))
        m["DOT"] = m["dot"]
        # hook above: '?' without its dot, scaled to the acute's height
        q = self.glyph("?")
        qb = q.getbbox()
        rows = [y for y in range(qb[1], qb[3]) if q.crop((0, y, q.width, y + 1)).getbbox() is None]
        cut = rows[-1] if rows else qb[1] + (qb[3] - qb[1]) * 2 // 3
        hook = q.crop((qb[0], qb[1], qb[2], cut))
        hook = hook.crop(hook.getbbox())
        for key, ref in (("hook", "acute"), ("HOOK", "ACUTE")):
            r = m[ref]
            th = max(3, round(r.img.height * 1.25))
            tw = max(2, round(hook.width * th / hook.height * 0.9))
            m[key] = Mark(hook.resize((tw, th), Image.LANCZOS), r.dx, r.gap)
        # horn: comma turned 180 degrees
        c = self.glyph(",")
        c = c.crop(c.getbbox()).rotate(180)
        for key, h in (("horn", (self.base - self.xh) * 0.50), ("HORN", (self.base - self.cap) * 0.36)):
            th = max(3, round(h))
            tw = max(2, round(c.width * th / c.height * 1.35))
            m[key] = Mark(c.resize((tw, th), Image.LANCZOS), 0, 0)
        # bar for d-stroke: the crossbar of H
        Hh = self.glyph("H")
        hb = Hh.getbbox()
        p = Hh.load()
        rows = [y for y in range(hb[1], hb[3])
                if sum(1 for x in range(hb[0], hb[2]) if p[x, y] > 60) > (hb[2] - hb[0]) * 0.7]
        y0, y1 = (min(rows), max(rows) + 1) if rows else (hb[1] + (hb[3] - hb[1]) // 2, hb[1] + (hb[3] - hb[1]) // 2 + 2)
        # include anti-aliased rows around it
        while y0 > hb[1] and 0 < max(p[(hb[0] + hb[2]) // 2, y0 - 1], 0) < 200:
            y0 -= 1
        while y1 < hb[3] and 0 < p[(hb[0] + hb[2]) // 2, y1] < 200:
            y1 += 1
        mid = (hb[0] + hb[2]) // 2
        self.bar = Hh.crop((mid - 1, y0, mid + 1, y1))

    # ---------- composing ----------

    def compose(self, ch):
        """returns L image of cell (height H) for ch, or None if impossible."""
        if ch == "Đ":
            return "alias:Ð"
        if ch == "đ":
            return self._dstroke()
        dec = unicodedata.normalize("NFD", ch)
        base, marks = dec[0], dec[1:]
        upper = base.isupper()
        mod = None
        tone = None
        for mk in marks:
            if mk == "̂":
                mod = "circ"
            elif mk == "̆":
                mod = "breve"
            elif mk == "̛":
                mod = "horn"
            else:
                tone = TONES[mk]
        # start from the biggest precomposed piece the font has
        start = base
        pre = unicodedata.normalize("NFC", base + {"circ": "̂", "breve": "̆", "horn": "̛", None: ""}[mod])
        if mod and self.has(pre):
            start, mod_done = pre, True
        else:
            mod_done = mod is None
        if base == "i" and tone and tone != "dot":
            start = "ı"
        img = self.glyph(start)
        cell = Canvas(img, self.H)
        top = self.cap if upper else self.xh
        if base == "i" and start == "ı":
            top = self.xh
        center = self._band_center(img, img.getbbox()[1])
        K = (lambda k: k.upper()) if upper else (lambda k: k)
        stack_top = None
        if not mod_done:
            if mod == "horn":
                self._horn(cell, base, upper)
                mod = None
            else:
                mk = self.marks[K(mod)]
                stack_top = cell.place_above(mk, center, top, self.slant)
        elif mod in ("circ", "breve"):
            # precomposed: find its mark top (ink above letter top)
            b = bbox_rows(img, 0, top - 1)
            stack_top = (b[1], b[0], b[2]) if b else None
        if tone == "dot":
            mk = self.marks["dot"]
            bb = img.getbbox()
            c2 = body_center(img, self.base - max(2, (self.base - self.xh) // 3), self.base)
            if base in "yY":
                c2 = bb[0] + (bb[2] - bb[0]) * (0.62 if base == "y" else 0.5)
            if base in "oOuU" and mod == "horn":
                c2 = body_center(img, self.base - max(2, (self.base - self.xh) // 3), self.base)
            cell.place_below(mk, c2, self.base, self.slant)
        elif tone:
            mk = self.marks[K(tone)]
            if stack_top is None:
                cell.place_above(mk, center, top, self.slant)
            elif mod == "breve" or tone == "tilde":
                cell.place_above(mk, center, stack_top[0], self.slant, gap=max(1, mk.gap // 2), dx=0)
            else:
                # circumflex + acute/grave/hook: beside the top of the circumflex
                cw = stack_top[2] - stack_top[1]
                cc = (stack_top[1] + stack_top[2]) / 2
                y_bottom = stack_top[0] + max(1, round((top - stack_top[0]) * 0.30))
                if tone == "grave":
                    x_left = cc - cw * 0.22 - mk.img.width
                else:
                    x_left = cc + cw * 0.22
                cell.place_at(mk.img, x_left, y_bottom - mk.img.height, avoid=True)
        return cell.finish(top)

    def _horn(self, cell, base, upper):
        mk = self.marks["HORN" if upper else "horn"]
        img = cell.img
        top = self.cap if upper else self.xh
        bb = img.getbbox()
        right = bb[2]
        # attach at the upper right of the letter body
        if base in "oO":
            y_bottom = top + round((self.base - top) * 0.22)
            x_left = right - max(1, round(mk.img.width * 0.45))
        else:
            y_bottom = top + round((self.base - top) * 0.10)
            x_left = right - max(1, round(mk.img.width * 0.40))
        cell.place_at(mk.img, x_left, y_bottom - mk.img.height, clamp=False)

    def _dstroke(self):
        d = self.glyph("d")
        cell = Canvas(d, self.H)
        bb = d.getbbox()
        asc_top = bb[1]
        # stem: columns with ink across the ascender rows
        p = d.load()
        ys = range(asc_top + 1, self.xh - 1)
        cols = [x for x in range(d.width) if all(p[x, y] > 100 for y in ys)] if len(ys) else []
        stem_c = (min(cols) + max(cols)) / 2 if cols else bb[2] - 2
        stem_w = (max(cols) - min(cols) + 1) if cols else 2
        L = max(3, round(stem_w + (bb[2] - bb[0]) * 0.45))
        bar = self.bar.resize((L, self.bar.height), Image.BILINEAR)
        yc = asc_top + (self.xh - asc_top) * 0.5
        cell.place_at(bar, round(stem_c - L * 0.68), round(yc - bar.height / 2))
        return cell.finish()


class Canvas:
    """glyph cell; grows sideways when a mark sticks out. Marks may go above the cell
    (into a spare band of height EX); finish() shrinks such a mark stack to fit."""

    def __init__(self, img, H):
        self.EX = H
        self.H = H
        self.img = Image.new("L", (img.width, H + self.EX))
        self.img.paste(img, (0, self.EX))
        self.left = 0
        self.base_w = img.width

    def place_at(self, mark, x, y, clamp=True, avoid=False):
        """clamp: keep the mark inside the letter's width (a wider cell adds a gap after
        the letter). avoid: move the mark up until it does not touch the ink already there."""
        from PIL import ImageChops
        x = round(x)
        y = round(y) + self.EX
        if clamp and mark.width <= self.base_w:
            x = min(max(x, self.left), self.left + self.base_w - mark.width)
        if avoid:
            while y > 0 and self._touches(mark, x, y):
                y -= 1
        if x < 0:
            self._grow_left(-x)
            x = 0
        need = x + mark.width
        if need > self.img.width:
            n = Image.new("L", (need, self.img.height)); n.paste(self.img, (0, 0)); self.img = n
        y = max(0, y)
        if y + mark.height > self.img.height:
            mark = mark.crop((0, 0, mark.width, self.img.height - y))
        layer = Image.new("L", self.img.size)
        layer.paste(mark, (x, y))
        self.img = ImageChops.lighter(self.img, layer)
        return (y - self.EX, x, x + mark.width)

    def _touches(self, mark, x, y):
        from PIL import ImageChops
        if x < 0 or x + mark.width > self.img.width:
            return False
        region = self.img.crop((x, max(0, y - 1), x + mark.width, y + mark.height + 1))
        m = Image.new("L", region.size)
        m.paste(mark, (0, 1 if y >= 1 else 0))
        both = ImageChops.multiply(region.point(lambda v: 255 if v > 40 else 0), m.point(lambda v: 255 if v > 40 else 0))
        return both.getbbox() is not None

    def _grow_left(self, n):
        im = Image.new("L", (self.img.width + n, self.img.height)); im.paste(self.img, (n, 0)); self.img = im
        self.left += n

    def place_above(self, mk, center, top, slant, gap=None, dx=None):
        gap = mk.gap if gap is None else gap
        dx = mk.dx if dx is None else dx
        y_bottom = top - gap
        cx = center + self.left + dx
        return self.place_at(mk.img, cx - mk.img.width / 2, y_bottom - mk.img.height)

    def place_below(self, mk, center, base, slant):
        y = base + mk.gap
        cx = center + self.left - slant * (mk.gap + mk.img.height / 2)
        return self.place_at(mk.img, cx - mk.img.width / 2, y)

    def finish(self, top=None):
        img, EX = self.img, self.EX
        over = img.crop((0, 0, img.width, EX)).getbbox()
        if over and top is not None:
            # marks above the cell: shrink the whole stack (rows above the letter) to fit
            lim = EX + top - 1
            stack = img.crop((0, 0, img.width, lim))
            sb = stack.getbbox()
            st = stack.crop(sb)
            avail = (lim - 1) - EX  # rows 1 .. lim-1 inside the cell
            gap_rows = 0
            # keep the gap between stack and letter
            while gap_rows < 6 and img.crop((0, lim - 1 - gap_rows, img.width, lim - gap_rows)).getbbox() is None:
                gap_rows += 1
            avail = max(3, (lim - gap_rows) - (EX + 1))
            f = avail / st.height
            nw, nh = max(1, round(st.width * f)), max(1, round(st.height * f))
            st2 = st.resize((nw, nh), Image.LANCZOS)
            img = img.copy()
            img.paste(0, (0, 0, img.width, lim))
            cx = (sb[0] + sb[2]) / 2
            img.paste(st2, (round(cx - nw / 2), lim - gap_rows - nh))
        return img.crop((0, EX, img.width, EX + self.H))


# ---------- dat chu vao anh ----------

class Packer:
    """first-fit in 4x4 blocks; occupied blocks given; keeps 1 free block between glyphs."""

    def __init__(self, occ, bw, bh):
        self.occ = occ  # bytearray bw*bh, 1 = used
        self.bw, self.bh = bw, bh
        self.start = 0

    def free(self, r, c, w, h):
        occ, bw = self.occ, self.bw
        for y in range(r, r + h):
            row = y * bw
            if any(occ[row + c:row + c + w]):
                return False
        return True

    def alloc(self, wpx, hpx):
        w = (wpx + 3) // 4 + 1
        h = (hpx + 3) // 4 + 1
        bw, bh = self.bw, self.bh
        for r in range(1, bh - h):
            row = r * bw
            c = 1
            while c < bw - w:
                if self.occ[row + c]:
                    c += 1
                    continue
                if self.free(r, c, w, h):
                    for y in range(r - 1, r + h):
                        self.occ[y * bw + c - 1:y * bw + c + w] = b"\1" * (w + 1)
                    return c * 4, r * 4
                c += 1
        raise RuntimeError("atlas full")


def occupancy(atlas, fms):
    """blocks used by any glyph rect (of any font on this atlas) or any visible pixel, grown by 1."""
    W, H = atlas.size
    bw, bh = W // 4, H // 4
    occ = bytearray(bw * bh)
    a = atlas.split()[3].tobytes()
    for by in range(bh):
        for y in range(by * 4, by * 4 + 4):
            row = a[y * W:(y + 1) * W]
            for bx in range(bw):
                if not occ[by * bw + bx] and any(row[bx * 4:bx * 4 + 4]):
                    occ[by * bw + bx] = 1
    for fm in fms:
        for v in list(fm.chars.values()):
            _adv, x0, y0, x1, y1 = v[:5]
            for by in range(y0 // 4, (y1 + 3) // 4):
                for bx in range(x0 // 4, (x1 + 3) // 4):
                    occ[by * bw + bx] = 1
    grown = bytearray(occ)
    for by in range(bh):
        for bx in range(bw):
            if occ[by * bw + bx]:
                for yy in (by - 1, by, by + 1):
                    if 0 <= yy < bh:
                        for xx in (bx - 1, bx, bx + 1):
                            if 0 <= xx < bw:
                                grown[yy * bw + xx] = 1
    return grown, bw, bh
