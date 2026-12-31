"""Poppy Playtime: the texts that are painted into textures (tutorial banners, menu headings, the two question
boxes, their YES / CANCEL buttons and the chapter card). The old lettering is removed by rebuilding the background
behind it and the Vietnamese is drawn with the game's own faces (the extended ToyBox and VCR OSD fonts).

The pixel data keeps its size and format, so the .uasset headers are not touched.
"""
import io
import struct

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

CONTENT = "Poppy_Playtime/Content/"
BANNERS = "Assets/Widgets/UISystems/UiIndicators/"
ICONS = "Assets/Widgets/UISystems/IndicatorIcons/"
UI = "Assets/Texture/UI/"

# asset -> (first column that may hold lettering, Vietnamese)
BANNER_TEXT = {
    BANNERS + "DivertPower": (75, "NẮM ĐỂ CHUYỂN NGUỒN ĐIỆN"),
    BANNERS + "EInteract": (75, "ĐỂ TƯƠNG TÁC"),
    BANNERS + "EOpenDoors": (75, "ĐỂ MỞ CỬA"),
    BANNERS + "EPause": (75, "ĐỂ TẠM DỪNG"),
    BANNERS + "EPickupItem": (75, "ĐỂ NHẶT VẬT PHẨM"),
    BANNERS + "FireLeftHand": (75, "ĐỂ BẮN TAY TRÁI"),
    BANNERS + "FireRightHand": (75, "ĐỂ BẮN TAY PHẢI"),
    BANNERS + "GrabCircuit": (58, "NẮM ĐỂ NỐI KÍN MẠCH ĐIỆN"),
    BANNERS + "LeftClickHoldToPullItem": (75, "GIỮ CHUỘT ĐỂ KÉO ĐỒ VẬT"),
    BANNERS + "TabViewItems": (75, "ĐỂ XEM VẬT PHẨM"),
    BANNERS + "TouchWireWithPower": (38, "CHẠM DÂY CÁP ĐỂ CẤP ĐIỆN"),
    ICONS + "EInteract": (100, "ĐỂ TƯƠNG TÁC"),
    ICONS + "LeftTOFire": (90, "ĐỂ BẮN TAY TRÁI"),
    ICONS + "RightHandFire": (90, "ĐỂ BẮN TAY PHẢI"),
}

# asset -> English, Vietnamese (for the string list)
OTHER_TEXT = {
    UI + "yes": ("YES", "CÓ"),
    UI + "cancel": ("CANCEL", "HỦY"),
    UI + "pause_menu_background": ("PAUSED", "TẠM DỪNG"),
    UI + "settings_bg_full": ("AUDIO SETTINGS / DISPLAY SETTINGS", "CÀI ĐẶT ÂM THANH / CÀI ĐẶT HIỂN THỊ"),
    UI + "final_view": ("DO YOU WANT TO LOAD THE LAST AUTOSAVE ?",
                        "BẠN CÓ MUỐN TẢI BẢN LƯU TỰ ĐỘNG GẦN NHẤT ?"),
    UI + "final_view_settings": ("DO YOU WANT TO RESTART THE GAME TO APPLY CHANGES?",
                                 "BẠN CÓ MUỐN KHỞI ĐỘNG LẠI GAME ĐỂ ÁP DỤNG THAY ĐỔI?"),
    "image0": ("CHAPTER 1 'A TIGHT SQUEEZE' As an ex-employee of Playtime Co., you finally return to the factory "
               "many years after everybody within disappeared.",
               "CHƯƠNG 1 'A TIGHT SQUEEZE' Là một cựu nhân viên của Playtime Co., cuối cùng bạn cũng trở lại nhà máy "
               "sau nhiều năm kể từ khi tất cả mọi người bên trong biến mất."),
}

ENGLISH_BANNERS = {
    "DivertPower": "GRAB TO DIVERT POWER", "EInteract": "TO INTERACT", "EOpenDoors": "TO OPEN DOORS",
    "EPause": "TO PAUSE", "EPickupItem": "TO PICK UP ITEMS", "FireLeftHand": "TO FIRE LEFT HAND",
    "FireRightHand": "TO FIRE RIGHT HAND", "GrabCircuit": "GRAB TO COMPLETE CIRCUIT",
    "LeftClickHoldToPullItem": "HOLD DOWN TO PULL OBJECTS", "TabViewItems": "TO VIEW ITEMS",
    "TouchWireWithPower": "TOUCH WITH WIRE TO POWER", "LeftTOFire": "TO FIRE LEFT HAND",
    "RightHandFire": "TO FIRE RIGHT HAND",
}


# ---------------------------------------------------------------- texture container
class Texture:
    """one cooked UTexture2D with a single mip stored inside the .uexp"""

    def __init__(self, uexp):
        self.uexp = bytes(uexp)
        i = self.uexp.find(b"PF_")
        self.w, self.h, _, length = struct.unpack_from("<4i", self.uexp, i - 16)
        self.fmt = self.uexp[i:i + length - 1].decode("latin-1")
        o = i + length
        first, mips, cooked, flags, count, size = struct.unpack_from("<6i", self.uexp, o)
        assert mips == 1 and flags & 0x40 and count == size, "unexpected texture layout"
        self.at, self.size = o + 32, size
        data = self.uexp[self.at:self.at + size]
        if self.fmt == "PF_B8G8R8A8":
            assert size == self.w * self.h * 4
            self.image = Image.frombytes("RGBA", (self.w, self.h), data, "raw", "BGRA")
        else:
            n = {"PF_DXT1": 1, "PF_DXT5": 3}[self.fmt]
            self.image = Image.frombytes("RGBA", (self.w, self.h), data, "bcn", n)

    def build(self, image):
        assert image.size == (self.w, self.h)
        if self.fmt == "PF_B8G8R8A8":
            data = image.tobytes("raw", "BGRA")
        else:
            data = encode_blocks(self.image, image, self.uexp[self.at:self.at + self.size], self.fmt == "PF_DXT5")
        assert len(data) == self.size
        return self.uexp[:self.at] + data + self.uexp[self.at + self.size:]


def _565(c):
    return (c[0] * 31 + 127) // 255 << 11 | (c[1] * 63 + 127) // 255 << 5 | (c[2] * 31 + 127) // 255


def _rgb(v):
    return ((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)


def _colour_block(px):
    lo = [min(p[i] for p in px) for i in range(3)]
    hi = [max(p[i] for p in px) for i in range(3)]
    axis = [hi[i] - lo[i] for i in range(3)]
    proj = [sum(p[i] * axis[i] for i in range(3)) for p in px]
    c0, c1 = _565(px[proj.index(max(proj))]), _565(px[proj.index(min(proj))])
    if c0 < c1:
        c0, c1 = c1, c0
    if c0 == c1:
        return struct.pack("<HHI", c0, c1, 0)
    a, b = _rgb(c0), _rgb(c1)
    pal = [a, b, tuple((2 * a[i] + b[i]) // 3 for i in range(3)), tuple((a[i] + 2 * b[i]) // 3 for i in range(3))]
    bits = 0
    for k, p in enumerate(px):
        best = min(range(4), key=lambda j: sum((p[i] - pal[j][i]) ** 2 for i in range(3)))
        bits |= best << 2 * k
    return struct.pack("<HHI", c0, c1, bits)


def _alpha_block(alpha):
    a0, a1 = max(alpha), min(alpha)
    if a0 == a1:
        return bytes([a0, a1, 0, 0, 0, 0, 0, 0])
    pal = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
    bits = 0
    for k, a in enumerate(alpha):
        bits |= min(range(8), key=lambda j: abs(pal[j] - a)) << 3 * k
    return bytes([a0, a1]) + bits.to_bytes(6, "little")


def encode_blocks(old, new, data, alpha):
    """re-encode only the 4x4 blocks that changed, so untouched parts stay byte identical"""
    w, h = new.size
    step = 16 if alpha else 8
    out = bytearray(data)
    bw = (w + 3) // 4
    box = ImageChops.difference(old, new).getbbox(alpha_only=False)
    if not box:
        return bytes(out)
    a, b = old.load(), new.load()
    for by in range(box[1] // 4, (box[3] + 3) // 4):
        for bx in range(box[0] // 4, (box[2] + 3) // 4):
            cells = [(min(bx * 4 + x, w - 1), min(by * 4 + y, h - 1)) for y in range(4) for x in range(4)]
            px = [b[c] for c in cells]
            if px == [a[c] for c in cells]:
                continue
            block = _colour_block(px)
            if alpha:
                block = _alpha_block([p[3] for p in px]) + block
            at = (by * bw + bx) * step
            out[at:at + step] = block
    return bytes(out)


# ---------------------------------------------------------------- drawing helpers
def band_mask(image, test):
    """L mask of the pixels for which test(r, g, b, a) holds"""
    w, h = image.size
    return Image.frombytes("L", (w, h), bytes(255 if test(*p) else 0 for p in image.getdata()))


def pixels_bbox(image, box, test):
    bb = band_mask(image.crop(box), test).getbbox()
    assert bb, "lettering not found"
    return (bb[0] + box[0], bb[1] + box[1], bb[2] + box[0], bb[3] + box[1])


def is_yellow(r, g, b, a):
    return r > 200 and g > 190 and b < 60 and a > 200


def is_white(r, g, b, a):
    return min(r, g, b) > 238 and a > 200


def patch_from_below(image, box, shift, feather=24):
    """cover box with the tile found `shift` pixels lower, brightness matched and with soft edges"""
    x0, y0, x1, y1 = box
    src = image.crop((x0, y0 + shift, x1, y1 + shift))

    def ring(img, top):
        strips = [img.crop((x0, top - 12, x1, top)), img.crop((x0 - 12, top, x0, top + y1 - y0))]
        total = [0, 0, 0]
        n = 0
        for s in strips:
            for p in s.getdata():
                total = [total[i] + p[i] for i in range(3)]
                n += 1
        return [t / n for t in total]
    here, there = ring(image, y0), ring(image, y0 + shift)
    bands = list(src.split())
    for i in range(3):
        gain = here[i] / there[i] if there[i] > 1 else 1.0
        gain = min(1.4, max(0.7, gain))
        bands[i] = bands[i].point(lambda v, g=gain: min(255, round(v * g)))
    src = Image.merge("RGBA", bands)
    mask = Image.new("L", src.size, 0)
    ImageDraw.Draw(mask).rectangle((feather, feather, src.width - feather - 1, src.height - feather - 1), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(feather / 2.2))
    image.paste(src, (x0, y0), mask)


def word_art(font_bytes, text, size, fill, stroke=0, shadow=0, angles=(-5, 4, -3, 5, -4, 3), gap=0.0):
    """letters set one by one with a little tilt, like the game's own headings -> RGBA layer, tightly cropped"""
    font = ImageFont.truetype(io.BytesIO(font_bytes), size)
    pad = stroke + shadow + size // 2
    parts, x = [], 0
    for i, ch in enumerate(text):
        adv = font.getlength(ch)
        if ch == " ":
            x += adv * 1.15
            continue
        layer = Image.new("RGBA", (int(adv) + pad * 2, size * 2 + pad * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        at = (pad, pad + int(size * 1.4))
        if shadow:
            d.text((at[0] + shadow, at[1] + shadow), ch, font=font, fill=(0, 0, 0, 255), anchor="ls",
                   stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
        d.text(at, ch, font=font, fill=fill, anchor="ls", stroke_width=stroke, stroke_fill=(8, 6, 6, 255))
        layer = layer.rotate(angles[i % len(angles)], Image.BICUBIC, center=(pad + adv / 2, at[1] - size * 0.35))
        parts.append((layer, int(x) - pad))
        x += adv + gap * size + stroke
    width = int(x) + pad * 2
    out = Image.new("RGBA", (width, size * 2 + pad * 2), (0, 0, 0, 0))
    for layer, left in parts:
        full = Image.new("RGBA", out.size, (0, 0, 0, 0))
        full.paste(layer, (left + pad, 0))
        out = Image.alpha_composite(out, full)
    return out.crop(out.getbbox())


def place(image, art, box, max_width=None, glow=None, glow_radius=0, glow_alpha=0.6):
    """scale art to the height of box (narrowing it if needed) and centre it there, with an optional glow"""
    x0, y0, x1, y1 = box
    height = y1 - y0
    width = round(art.width * height / art.height)
    width = min(width, max_width or x1 - x0)
    art = art.resize((width, height), Image.LANCZOS)
    left, top = (x0 + x1 - width) // 2, y0
    if glow:
        m = glow_radius * 3
        halo = Image.new("L", (width + 2 * m, height + 2 * m), 0)
        halo.paste(art.split()[3], (m, m))
        halo = halo.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(glow_radius))
        halo = halo.point(lambda v: min(255, round(v * glow_alpha * 1.8)))
        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        layer.paste(Image.new("RGBA", halo.size, glow + (255,)), (left - m, top - m), halo)
        image.alpha_composite(layer)
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    layer.paste(art, (left, top), art)
    image.alpha_composite(layer)


# ---------------------------------------------------------------- the individual textures
def banner(image, x_from, text, vcr):
    """two kinds: on a translucent plate (lettering = the opaque pixels) and on a solid dark one (= the bright)"""
    image = image.copy()
    w, h = image.size
    px = image.load()
    clear = sorted(image.split()[3].getdata())[w * h // 2] < 128
    if clear:
        core = image.split()[3].point(lambda a: 255 if a > 95 else 0)
        strong = band_mask(image, lambda r, g, b, a: g > 170 and a > 220)
    else:
        core = band_mask(image, lambda r, g, b, a: r > 130 and g > 110 and b < 90 and g > b + 50)
        strong = band_mask(image, lambda r, g, b, a: r > 190 and g > 170 and b < 70)
    frame = max(6, h // 10)                                  # the banner's border is not lettering
    core.paste(0, (0, 0, x_from, h))
    core.paste(0, (0, 0, w, frame))
    core.paste(0, (0, h - frame, w, h))
    core.paste(0, (w - frame, 0, w, h))
    box = ImageChops.multiply(strong, core).getbbox()
    solid = [p[:3] for p, m in zip(image.getdata(), strong.getdata()) if m]
    colour = tuple(sorted(c[i] for c in solid)[len(solid) // 2] for i in range(3))
    mask = core.filter(ImageFilter.MaxFilter(7)).load()
    for y in range(h):                                       # fill the old letters from both sides of each run
        x = x_from
        while x < w:
            if not mask[x, y]:
                x += 1
                continue
            end = x
            while end < w and mask[end, y]:
                end += 1
            left = px[max(x - 1, 0), y]
            right = px[end, y] if end < w else left
            for k in range(x, end):
                t = (k - x + 1) / (end - x + 1)
                px[k, y] = tuple(round(left[i] * (1 - t) + right[i] * t) for i in range(4))
            x = end
    probe = ImageFont.truetype(io.BytesIO(vcr), 100)
    cap = probe.getbbox("H", anchor="ls")
    size = round(100 * (box[3] - box[1]) / (cap[3] - cap[1]))
    font = ImageFont.truetype(io.BytesIO(vcr), size)
    base = box[3] - round(font.getbbox("H", anchor="ls")[3])  # the pixel face stands a little above the baseline
    text_w = int(font.getlength(text)) + 4
    layer = Image.new("L", (text_w, h), 0)
    ImageDraw.Draw(layer).text((0, base), text, font=font, fill=255, anchor="ls")
    room = w - box[0] - 16
    if text_w > room:
        layer = layer.resize((room, h), Image.LANCZOS)
    full = Image.new("L", (w, h), 0)
    full.paste(layer, (box[0], 0))
    if clear:                                                # the thin dark shadow of the plate lettering
        shade = Image.new("L", (w, h), 0)
        shade.paste(full, (1, 2))
        dark = Image.new("RGBA", (w, h), (40, 30, 0, 255))
        dark.putalpha(shade.point(lambda v: v * 210 // 255))
        image.alpha_composite(dark)
    ink = Image.new("RGBA", (w, h), colour + (255,))
    ink.putalpha(full)
    image.alpha_composite(ink)
    return image


def button(image, text, toybox):
    """YES / CANCEL: a word on a transparent background"""
    alpha = image.split()[3]
    box = alpha.point(lambda v: 255 if v > 225 else 0).getbbox()
    solid = [p for p in image.crop(box).getdata() if p[3] > 250 and max(p[:3]) > 150]
    fill = tuple(sorted(c[i] for c in solid)[len(solid) // 2] for i in range(3))
    size = box[3] - box[1]
    art = word_art(toybox, text, size, fill + (255,), stroke=round(size * 0.07), shadow=round(size * 0.04))
    out = Image.new("RGBA", image.size, (0, 0, 0, 0))
    place(out, art, box, glow=fill, glow_radius=round(size * 0.09), glow_alpha=0.4)
    return out


def pause(image, toybox):
    image = image.copy()
    box = pixels_bbox(image, (0, 0, image.width, image.height // 4), lambda r, g, b, a: r > 180 and g > 160 and b < 90)
    m = 110
    area = (max(20, box[0] - m), max(0, box[1] - m), min(image.width - 20, box[2] + m), box[3] + m)
    patch_from_below(image, area, area[3] - area[1] + 60, feather=50)
    size = box[3] - box[1]
    art = word_art(toybox, "TẠM DỪNG", size, (247, 236, 0, 255), angles=(-7, 5, -4, 0, 6, -5, 4, -6))
    place(image, art, box, max_width=round((box[2] - box[0]) * 1.12), glow=(190, 185, 70), glow_radius=34,
          glow_alpha=0.35)
    return image


def settings(image, toybox):
    image = image.copy()
    audio = pixels_bbox(image, (200, 0, image.width - 200, 520), is_yellow)
    display = pixels_bbox(image, (200, 1300, image.width - 200, 1760), is_white)
    patch_from_below(image, (audio[0] - 70, 132, audio[2] + 70, 446), 366, feather=18)
    patch_from_below(image, (display[0] - 90, display[1] - 70, display[2] + 90, display[3] + 70), 2319, feather=18)
    size = audio[3] - audio[1]
    art = word_art(toybox, "CÀI ĐẶT ÂM THANH", size, (255, 255, 0, 255), angles=(-4, 3, -2, 4, -3, 2))
    place(image, art, (audio[0] - 40, audio[1] - 20, audio[2] + 40, audio[3] + 25), glow=(160, 150, 0),
          glow_radius=18, glow_alpha=0.45)
    size = display[3] - display[1]
    art = word_art(toybox, "CÀI ĐẶT HIỂN THỊ", size, (255, 255, 255, 255), stroke=round(size * 0.13),
                   angles=(-4, 3, -2, 4, -3, 2))
    place(image, art, (display[0] - 45, display[1] - 45, display[2] + 45, display[3] + 45))
    return image


def dialog(image, lines, toybox):
    """the question boxes: lines = [[(text, colour), ...], ...]"""
    image = image.copy()
    text = band_mask(image.crop((150, 350, image.width - 150, 1500)),
                     lambda r, g, b, a: a > 200 and r > 238 and g > 238 and (b > 238 or b < 30))
    bb = text.getbbox()
    box = (bb[0] + 150, bb[1] + 350, bb[2] + 150, bb[3] + 350)
    profile = [v > 0 for v in text.crop(bb).resize((1, bb[3] - bb[1]), Image.BOX).getdata()]
    cap = profile.index(False)                               # height of the first line's capitals
    pitch = (box[3] - box[1]) - cap
    area = (box[0] - 70, box[1] - 80, box[2] + 70, box[3] + 90)
    patch_from_below(image, area, 290 * ((area[3] - area[1]) // 290 + 1), feather=16)
    size = round(cap * 1.43)
    font = ImageFont.truetype(io.BytesIO(toybox), size)
    widest = max(font.getlength("".join(t for t, _ in line)) for line in lines)
    scale = min(1.0, (box[2] - box[0] + 60) / widest)
    if scale < 1:
        font = ImageFont.truetype(io.BytesIO(toybox), round(size * scale))
    cx = (box[0] + box[2]) / 2
    d = ImageDraw.Draw(image)
    for n, line in enumerate(lines):
        x = cx - font.getlength("".join(t for t, _ in line)) / 2
        base = box[1] + cap + n * pitch
        for part, colour in line:
            for dy in (10, 18, 26):                          # the lettering's thick drop shadow
                d.text((x, base + dy), part, font=font, fill=(0, 0, 0, 255), anchor="ls", stroke_width=4,
                       stroke_fill=(0, 0, 0, 255))
            d.text((x, base), part, font=font, fill=colour, anchor="ls", stroke_width=2, stroke_fill=colour)
            x += font.getlength(part)
    return image


def chapter_card(image, vcr):
    out = Image.new("RGBA", image.size, (255, 255, 255, 0))
    mask = Image.new("L", image.size, 0)
    d = ImageDraw.Draw(mask)

    def face(cap):
        probe = ImageFont.truetype(io.BytesIO(vcr), 100)
        h = probe.getbbox("H", anchor="ls")
        return ImageFont.truetype(io.BytesIO(vcr), round(100 * cap / (h[3] - h[1])))

    def line(text, font, y, tracking=0.0, width=660):
        x = 36
        extra = tracking * font.size
        total = font.getlength(text) + extra * (len(text) - 1)
        assert total <= width + 40, "chapter card line too long: " + text
        for ch in text:
            d.text((x, y), ch, font=font, fill=255, anchor="ls")
            x += font.getlength(ch) + extra

    line("CHƯƠNG 1", face(68), 161, 0.17)
    line("‘A TIGHT SQUEEZE’", face(40), 256, 0.03)
    small = face(23)
    words = ("Là một cựu nhân viên của Playtime Co., cuối cùng bạn cũng trở lại nhà máy sau nhiều năm kể từ khi tất "
             "cả mọi người bên trong biến mất.").split()
    y, current = 424, ""
    for word in words:
        trial = (current + " " + word).strip()
        if small.getlength(trial) > 660 and current:
            line(current, small, y)
            y, current = y + 58, word
        else:
            current = trial
    line(current, small, y)
    white = Image.new("RGBA", image.size, (255, 255, 255, 255))
    out.paste(white, (0, 0), mask)
    return out


def build(read_uexp, read_uasset, toybox, vcr, preview=None):
    """read_uexp / read_uasset: asset -> bytes. -> [(path in the pak, bytes)]"""
    white, yellow = (255, 255, 255, 255), (255, 255, 0, 255)
    jobs = {}
    for asset, (x_from, text) in BANNER_TEXT.items():
        jobs[asset] = lambda im, x_from=x_from, text=text: banner(im, x_from, text, vcr)
    jobs[UI + "yes"] = lambda im: button(im, "CÓ", toybox)
    jobs[UI + "cancel"] = lambda im: button(im, "HỦY", toybox)
    jobs[UI + "pause_menu_background"] = lambda im: pause(im, toybox)
    jobs[UI + "settings_bg_full"] = lambda im: settings(im, toybox)
    jobs[UI + "final_view"] = lambda im: dialog(im, [
        [("BẠN CÓ MUỐN TẢI BẢN", white)],
        [("LƯU TỰ ĐỘNG", yellow), (" GẦN NHẤT ?", white)]], toybox)
    jobs[UI + "final_view_settings"] = lambda im: dialog(im, [
        [("BẠN CÓ MUỐN KHỞI ĐỘNG LẠI", white)],
        [("GAME ĐỂ ", white), ("ÁP DỤNG", yellow), (" THAY ĐỔI?", white)]], toybox)
    jobs["image0"] = lambda im: chapter_card(im, vcr)

    files = []
    for asset, draw in jobs.items():
        texture = Texture(read_uexp(asset))
        new = draw(texture.image)
        data = texture.build(new)
        if preview:
            preview(asset, Texture(data).image)
        files.append((CONTENT + asset + ".uasset", read_uasset(asset)))
        files.append((CONTENT + asset + ".uexp", data))
    return files


def string_rows():
    rows = []
    for asset, (_, text) in BANNER_TEXT.items():
        rows.append(("texture#" + asset, ENGLISH_BANNERS[asset.rsplit("/", 1)[1]], text))
    for asset, (en, vi) in OTHER_TEXT.items():
        rows.append(("texture#" + asset, en, vi))
    return rows
