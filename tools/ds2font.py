"""Dead Space 2 bitmap-font tools: .inf ('TNOF') records + 512x512 DXT5 atlas; adds Vietnamese glyphs.
Record (24 bytes, LE): cp|adv<<16 , h|c<<16 , xoff|yoff<<16 (i16) , x0|y0<<16 , x1|y1<<16 (all 1/16 px) , 0
The cp->record page tables are built at run time (the stored page area is zero), so new glyphs only need records."""
import struct
import unicodedata

from PIL import Image, ImageChops, ImageDraw, ImageFont

VN = "ĂăÂâĐđÊêÔôƠơƯưÀÁẢÃẠàáảãạẰẮẲẴẶằắẳẵặẦẤẨẪẬầấẩẫậÈÉẺẼẸèéẻẽẹỀẾỂỄỆềếểễệÌÍỈĨỊìíỉĩịÒÓỎÕỌòóỏõọỒỐỔỖỘồốổỗộỜỚỞỠỢờớởỡợÙÚỦŨỤùúủũụỪỨỬỮỰừứửữựỲÝỶỸỴỳýỷỹỵ"
TARGETS = [c for c in dict.fromkeys(VN) if ord(c) >= 0x100]
OX, OY = 24, 21           # canvas offsets: pen origin x, line-top y (game line coordinates: baseline at y=39)
BASE_Y = OY + 39
ATLAS = 512
REC0 = 0x454


# --------------------------------------------------------------------------- FFN
class Ffn:
    def __init__(self, data):
        self.head = bytearray(data[:REC0])
        self.n = struct.unpack_from("<H", data, 10)[0]
        self.pages_off = struct.unpack_from("<I", data, 0x40)[0]
        assert REC0 + 24 * self.n == self.pages_off, "unexpected layout"
        self.recs = [dict(zip(("w0", "w1", "w2", "w3", "w4", "w5"), struct.unpack_from("<6I", data, REC0 + 24 * i))) for i in range(self.n)]
        self.top = list(struct.unpack_from("<256I", data, 0x44))
        area = max(self.top) + 0x400                      # run-time filled page tables (zero on disk) ...
        assert area <= len(data) - self.pages_off
        self.tail = bytearray(data[self.pages_off:self.pages_off + area])
        self.extra = bytes(data[self.pages_off + area:])  # ... followed by opaque data (kerning etc.) that must stay last
        assert not any(self.tail), "page area is not empty"

    @staticmethod
    def fields(r):
        s16 = lambda v: struct.unpack("<h", struct.pack("<H", v & 0xFFFF))[0]
        return dict(cp=r["w0"] & 0xFFFF, adv=r["w0"] >> 16, h=r["w1"] & 0xFFFF, c=r["w1"] >> 16, xoff=s16(r["w2"]), yoff=s16(r["w2"] >> 16),
                    x0=(r["w3"] & 0xFFFF) / 16, y0=(r["w3"] >> 16) / 16, x1=(r["w4"] & 0xFFFF) / 16, y1=(r["w4"] >> 16) / 16)

    @staticmethod
    def make(cp, adv, h, c, xoff, yoff, x0, y0, x1, y1):
        return dict(w0=(cp & 0xFFFF) | (adv << 16), w1=(h & 0xFFFF) | (c << 16), w2=(xoff & 0xFFFF) | ((yoff & 0xFFFF) << 16),
                    w3=int(x0 * 16) | (int(y0 * 16) << 16), w4=int(x1 * 16) | (int(y1 * 16) << 16), w5=0)

    def by_cp(self):
        return {r["w0"] & 0xFFFF: r for r in self.recs}

    def serialize(self):
        new_pages = [hi for hi in {(r["w0"] & 0xFFFF) >> 8 for r in self.recs} if not self.top[hi]]
        top = list(self.top)
        tail = bytearray(self.tail)
        last = max(top)
        for hi in sorted(new_pages):                       # a new (run-time filled) page of 256 x u32 per new high byte
            last += 0x400
            top[hi] = last
            tail += b"\0" * 0x400
        n = len(self.recs)
        pages_off = REC0 + 24 * n
        head = bytearray(self.head)
        struct.pack_into("<H", head, 10, n)
        struct.pack_into("<I", head, 0x40, pages_off)
        struct.pack_into("<256I", head, 0x44, *top) if False else None
        body = b"".join(struct.pack("<6I", r["w0"], r["w1"], r["w2"], r["w3"], r["w4"], r["w5"]) for r in self.recs)
        out = bytearray(head) + body + tail + self.extra
        struct.pack_into("<256I", out, 0x44, *top)
        struct.pack_into("<I", out, 4, len(out))
        return bytes(out)


# --------------------------------------------------------------------------- atlas
def atlas_alpha(tg4d):
    return Image.frombytes("RGBA", (ATLAS, ATLAS), tg4d[:ATLAS * ATLAS], "bcn", 3).getchannel("A")


def crop_cell(atlas, f):
    return atlas.crop((round(f["x0"]), round(f["y0"]), round(f["x1"]), round(f["y1"])))


# --------------------------------------------------------------------------- glyph generation
chr_of = lambda c: c


class Maker:
    def __init__(self, ffn, atlas, ttf_path):
        self.ffn, self.atlas = ffn, atlas
        self.rec = {cp: Ffn.fields(r) for cp, r in ffn.by_cp().items()}
        self.ttf_path = ttf_path
        # scale factors so TTF x-height / cap-height match the game font
        big = ImageFont.truetype(ttf_path, 200)
        hx = big.getbbox("x", anchor="ls"); hh = big.getbbox("H", anchor="ls")
        self.sx_low = self.rec[ord("x")]["h"] / (hx[3] - hx[1]) * 200
        self.sx_cap = self.rec[ord("H")]["h"] / (hh[3] - hh[1]) * 200
        self.fonts = {}
        # vertical metrics of this game font (glyph yoff counts down from the line top)
        self.xt = self.rec[ord("a")]["yoff"]                     # top of lower-case bodies
        self.ct = self.rec[ord("H")]["yoff"]                     # top of capitals
        self.baseline = self.rec[ord("H")]["yoff"] + self.rec[ord("H")]["h"]
        self.has_accents = all(ord(c) in self.rec for c in "àáâã")

    def font(self, size):
        size = round(size * 4) / 4
        if size not in self.fonts:
            self.fonts[size] = ImageFont.truetype(self.ttf_path, size)
        return self.fonts[size]

    def game_canvas(self, ch):
        f = self.rec[ord(ch)]
        cv = Image.new("L", (80, 110), 0)
        cv.paste(crop_cell(self.atlas, f), (OX + f["xoff"], OY + f["yoff"]))
        return cv.point(lambda v: v if v >= 12 else 0)      # DXT5 leaves alpha 1..4 noise over the whole cell: drop it

    def marks(self, ch):
        n = unicodedata.normalize("NFD", ch)
        return n[0], set(n[1:])

    def pick_base(self, T):
        b, m = self.marks(T)
        best, score = None, -1
        for cp in self.rec:
            if cp < 0x21:
                continue
            c = chr(cp)
            bb, mm = self.marks(c)
            if bb == b and mm <= m and len(mm) > score:
                best, score = c, len(mm)
        return best

    def ttf(self, ch, size, shift):
        img = Image.new("L", (80, 110), 0)
        ImageDraw.Draw(img).text((OX + shift, OY + self.baseline), ch, font=self.font(size), fill=255, anchor="ls")
        return img

    # ---- circumflex/breve + tone: rebuilt from the game's own accent shapes, at their real size ----
    TONES = {"\u0300": ("\u00e0", "\u00c0"), "\u0301": ("\u00e1", "\u00c1"), "\u0303": ("\u00e3", "\u00c3")}   # tones the game has as accents (lower, cap)

    def piece(self, ch, cap=False):
        """Accent pixels of a game glyph (everything above the body), as a tight image."""
        cv = self.game_canvas(ch)
        region = cv.crop((0, 0, 80, OY + (self.ct if cap else self.xt)))
        bb = region.getbbox()
        return region.crop(bb)

    def ttf_piece(self, T, B, size):
        """Mark-only pixels of T relative to B (from the TTF), as a tight image."""
        d = ImageChops.subtract(self.ttf(T, size, 0), self.ttf(B, size, 0))
        return d.crop(d.getbbox())

    def make_stacked(self, T, b, m, cap, size):
        """Vietnamese layout: acute/grave sit beside the circumflex/breve (upper right / upper left); hook and
        tilde sit above it. Marks keep the game's own size so they stay legible at in-game scale."""
        circ = "\u0302" in m
        tone = next(t for t in m if t in "\u0300\u0301\u0303\u0309")
        ci = 1 if cap else 0
        game = self.game_canvas(b)
        bb = game.getbbox()
        cx = (bb[0] + bb[2]) / 2
        body_top = OY + (self.ct if cap else self.xt)
        if circ and self.has_accents:
            S = self.piece(("\u00e2", "\u00c2")[ci], cap)
        else:
            S = self.ttf_piece((("\u00e2", "\u00c2") if circ else ("\u0103", "\u0102"))[ci], b, size)
        if tone in self.TONES and self.has_accents:
            X = self.piece(self.TONES[tone][ci], cap)
        else:
            X = self.ttf_piece({"\u0300": ("\u00e0", "\u00c0"), "\u0301": ("\u00e1", "\u00c1"), "\u0303": ("\u00e3", "\u00c3"), "\u0309": ("\u1ea3", "\u1ea2")}[tone][ci], b, size)
        sc = lambda im, k: im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        if tone == "\u0309":                                          # hook: small, sits on top
            X = sc(X, max(0.4, min(1.0, 0.6 * S.height / X.height)))
        gap = 1
        s_top = body_top - gap - S.height                              # may rise above the line top (the game draws that fine)
        sx = round(cx - S.width / 2)
        canvas = game.copy()
        canvas.paste(255, (sx, s_top), S)
        if tone in ("\u0301", "\u0300"):                               # beside the circumflex, top aligned a bit higher
            xl = sx + S.width - 2 if tone == "\u0301" else sx - X.width + 2
            xt = s_top - 2
        else:                                                          # hook / tilde: above it
            xl = round(cx - X.width / 2)
            xt = s_top - X.height - 1
        canvas.paste(255, (xl, xt), X)
        return canvas, b

    def stroked_d(self):
        """đ = the game's own d plus a bar through its ascender, sized and placed from that stem. A TTF's bar cannot be
        borrowed: the game fonts have shorter ascenders in other places, so it ends up as loose pieces above the stem."""
        canvas = self.game_canvas("d")
        top, x_top = OY + self.rec[ord("d")]["yoff"], OY + self.xt
        rows = range(top + 1, x_top - 1)
        px = canvas.load()
        stem = [x for x in range(canvas.width) if sum(px[x, y] > 128 for y in rows) > len(rows) * 0.6]
        assert stem and rows, "no ascender found on d"
        left, right = stem[0], stem[-1]
        t = right - left + 1                                      # stroke weight of this font
        y0 = top + max(1, round((x_top - top - t) * 0.45))        # a little above the middle of the ascender
        ImageDraw.Draw(canvas).rectangle([left - round(t * 1.5), y0, right + max(2, round(t * 0.8)), y0 + t - 1], fill=255)
        return canvas

    def make(self, T):
        """-> dict(img (tight L image), xoff, yoff, adv, c, base)"""
        if T == "đ":
            canvas = self.stroked_d()
            box = canvas.getbbox()
            gf = self.rec[ord("d")]
            # "adv" is really the glyph's width field (the game's own glyphs always match their picture); "c" is the advance
            return dict(img=canvas.crop(box), xoff=box[0] - OX, yoff=box[1] - OY, adv=box[2] - box[0], c=gf["c"], base="d")
        cap = T.isupper()
        b0, m0 = self.marks(T)
        if (("̂" in m0 or "̆" in m0) and any(t in m0 for t in "̀́̃̉")):
            size = self.sx_cap if cap else self.sx_low
            canvas, B = self.make_stacked(T, b0, m0, cap, size)
            box = canvas.getbbox()
            gf = self.rec[ord(B)]
            return dict(img=canvas.crop(box), xoff=box[0] - OX, yoff=box[1] - OY, adv=gf["adv"], c=gf["c"], base=B)
        size = self.sx_cap if cap else self.sx_low
        b, m = self.marks(T)
        B = {"\u0110": "\u00d0"}.get(T)
        if B is None or ord(B) not in self.rec:
            B = "D" if T == "\u0110" else self.pick_base(T)      # fonts without Eth: plain D + the TTF's crossbar
        eth = (T == "\u0110" and B == "\u00d0")
        Bm = self.marks(B)[1]
        b = {"\u0110": "D"}.get(b, b)                                 # stroked D: the plain letter underneath
        above_i = b in "iI" and (m - {"\u0323"}) and B == b          # i/I with hook/tilde: needs a dotless base
        game = self.game_canvas(B)
        plain = self.game_canvas(b)                                  # the unmarked letter: used to align with the TTF
        ref_char = b
        if above_i and b == "i":
            game.paste(0, (0, 0, 80, OY + self.xt))                  # erase the tittle (rows above the x-height line)
            plain.paste(0, (0, 0, 80, OY + self.xt))
            ref_char = "\u0131"
        pb = plain.getbbox()
        tb = self.ttf(ref_char, size, 0).getbbox()
        shift = round((pb[0] + pb[2]) / 2 - (tb[0] + tb[2]) / 2)
        missing = m - Bm
        if eth:
            canvas = game                                            # same shape as Eth: reuse its pixels
        else:
            if Bm and len(missing) == 1:                             # B already carries the other marks: add only the missing one
                only = unicodedata.normalize("NFC", b + next(iter(missing)))
                delta = ImageChops.subtract(self.ttf(only, size, shift), self.ttf(ref_char, size, shift))
            else:
                delta = ImageChops.subtract(self.ttf(T, size, shift), self.ttf(ref_char, size, shift))
            canvas = ImageChops.lighter(game, delta)
        box = canvas.getbbox()
        gf = self.rec[ord(B)]
        return dict(img=canvas.crop(box), xoff=box[0] - OX, yoff=box[1] - OY, adv=gf["adv"], c=gf["c"], base=B)


def pack(items, x_start=1, y_start=348, gap=2, width=ATLAS):
    """Shelf-pack cells into the free bottom area. items: list of (key, img). -> {key:(x,y)}, bottom"""
    order = sorted(items, key=lambda kv: -kv[1].height)
    pos, x, y, row_h = {}, x_start, y_start, 0
    for key, img in order:
        if x + img.width + gap > width:
            x, y, row_h = x_start, y + row_h + gap, 0
        pos[key] = (x, y)
        x += img.width + gap
        row_h = max(row_h, img.height)
    return pos, y + row_h
