# -*- coding: utf-8 -*-
"""Poppy Playtime Chapter 2: the texts painted into textures (chapter card, PAUSED, the settings headings, YES /
CANCEL and four tutorial banners), redrawn with the game's own faces. Drawing helpers come from poppy_textures."""
import io

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

import poppy_textures as P

CONTENT = "Playtime_Prototype4/Content/"
BANNERS = "Assets/Widgets/UISystems/UiIndicators/"
ICONS = "Assets/Widgets/UISystems/IndicatorIcons/"
UI = "Assets/Texture/UI/"
CARD = "Assets/Texture/Chapter_2_title_screen_text"
PAUSED = UI + "Chapter2/PausedBackground"
MENU = UI + "Chapter2/Menu_Background"             # the same artwork without the word
SETTINGS = UI + "Chapter2/SettingsBackground"

# asset -> (first column that may hold lettering, English, Vietnamese)
BANNER_TEXT = {
    BANNERS + "EOpenDoors": (75, "TO OPEN DOORS", "ĐỂ MỞ CỬA"),
    BANNERS + "GrabCircuit": (58, "GRAB TO COMPLETE CIRCUIT", "NẮM ĐỂ NỐI KÍN MẠCH ĐIỆN"),
    BANNERS + "tab_to_view_inventory": (210, "TO VIEW INVENTORY", "ĐỂ XEM TÚI ĐỒ"),
    ICONS + "LeftTOFire": (90, "TO FIRE LEFT HAND", "ĐỂ BẮN TAY TRÁI"),
}
CARD_BODY = ("Giờ Poppy đã được giải thoát, tình thế thay đổi nhanh chóng trong lúc bạn tìm mọi cách thoát khỏi "
             "nhà máy.")
OTHER_TEXT = {
    UI + "yes": ("YES", "CÓ"),
    UI + "cancel": ("CANCEL", "HỦY"),
    PAUSED: ("PAUSED", "TẠM DỪNG"),
    SETTINGS: ("AUDIO SETTINGS / DISPLAY SETTINGS", "CÀI ĐẶT ÂM THANH / CÀI ĐẶT HIỂN THỊ"),
    CARD: ("CHAPTER 2 'FLY IN A WEB' With Poppy now free, the situation begins to change rapidly while you search "
           "for any way to escape the factory.", "CHƯƠNG 2 'FLY IN A WEB' " + CARD_BODY),
}
CREAM = (232, 230, 214, 255)


def heading(image, text, box, toybox):
    """cream letters with a black outline and shadow, set a little crooked, fitted into box"""
    size = box[3] - box[1]
    art = P.word_art(toybox, text, size, CREAM, stroke=round(size * 0.12), shadow=round(size * 0.09),
                     angles=(-6, 4, -3, 5, -4, 3))
    height = min(size, round(art.height * (box[2] - box[0]) / art.width * 1.25))
    top = (box[1] + box[3] - height) // 2
    P.place(image, art, (box[0], top, box[2], top + height))


def paused(image, menu, toybox):
    image = image.copy()
    mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(mask).rectangle((14, 10, image.width - 15, 168), fill=255)
    image.paste(menu.crop((0, 0) + image.size), (0, 0), mask.filter(ImageFilter.GaussianBlur(3)))
    heading(image, "TẠM DỪNG", (38, 36, image.width - 38, 156), toybox)
    return image


def cover(image, box, strip_rows):
    """paint box with the clean strip of the same background found at strip_rows, mirrored to fill the height"""
    x0, y0, x1, y1 = box
    strip = image.crop((x0, strip_rows[0], x1, strip_rows[1]))
    patch = Image.new("RGBA", (x1 - x0, y1 - y0))
    y, n = 0, 0
    while y < patch.height:
        patch.paste(ImageOps.flip(strip) if n % 2 else strip, (0, y))
        y, n = y + strip.height, n + 1
    mask = Image.new("L", patch.size, 0)
    ImageDraw.Draw(mask).rectangle((6, 4, patch.width - 7, patch.height - 5), fill=255)
    image.paste(patch, (x0, y0), mask.filter(ImageFilter.GaussianBlur(2.5)))


def settings(image, toybox):
    image = image.copy()
    cover(image, (18, 16, image.width - 18, 100), (99, 113))
    cover(image, (18, 356, image.width - 18, 434), (433, 447))
    heading(image, "CÀI ĐẶT ÂM THANH", (30, 26, image.width - 30, 92), toybox)
    heading(image, "CÀI ĐẶT HIỂN THỊ", (30, 366, image.width - 30, 426), toybox)
    return image


def card(image, vcr):
    """the white text over the title screen: chapter, its name and three lines about the story"""
    mask = Image.new("L", image.size, 0)
    d = ImageDraw.Draw(mask)

    def face(cap):
        probe = ImageFont.truetype(io.BytesIO(vcr), 100)
        h = probe.getbbox("H", anchor="ls")
        return ImageFont.truetype(io.BytesIO(vcr), round(100 * cap / (h[3] - h[1])))

    def line(text, font, y, tracking=0.0):
        x, extra = 36, tracking * font.size
        assert x + font.getlength(text) + extra * (len(text) - 1) <= image.width - 8, "card line too long: " + text
        for ch in text:
            d.text((x, y), ch, font=font, fill=255, anchor="ls")
            x += font.getlength(ch) + extra

    line("CHƯƠNG 2", face(68), 161, 0.17)
    line("‘FLY IN A WEB’", face(44), 256, 0.03)
    small = face(23)
    y, current = 424, ""
    for word in CARD_BODY.split():
        trial = (current + " " + word).strip()
        if small.getlength(trial) > image.width - 110 and current:
            line(current, small, y)
            y, current = y + 58, word
        else:
            current = trial
    line(current, small, y)
    out = Image.new("RGBA", image.size, (255, 255, 255, 0))
    out.paste(Image.new("RGBA", image.size, (255, 255, 255, 255)), (0, 0), mask)
    return out


def build(read, toybox, vcr, preview=None):
    """read: asset + extension -> bytes of the game's file. -> [(path in the pak, bytes)]"""
    def texture(asset):
        return P.Texture(read(asset + ".uexp"))

    jobs = {}
    for asset, (x_from, _, text) in BANNER_TEXT.items():
        jobs[asset] = lambda im, x_from=x_from, text=text: P.banner(im, x_from, text, vcr)
    jobs[UI + "yes"] = lambda im: P.button(im, "CÓ", toybox)
    jobs[UI + "cancel"] = lambda im: P.button(im, "HỦY", toybox)
    jobs[PAUSED] = lambda im: paused(im, texture(MENU).image, toybox)
    jobs[SETTINGS] = lambda im: settings(im, toybox)
    jobs[CARD] = lambda im: card(im, vcr)

    files = []
    for asset, draw in jobs.items():
        source = texture(asset)
        data = source.build(draw(source.image))
        if preview:
            preview(asset, P.Texture(data).image)
        files.append((CONTENT + asset + ".uasset", read(asset + ".uasset")))
        files.append((CONTENT + asset + ".uexp", data))
    return files


def string_rows():
    rows = [("ch2/texture#" + a.rsplit("/", 1)[-1], en, vi) for a, (_, en, vi) in BANNER_TEXT.items()]
    rows += [("ch2/texture#" + a.rsplit("/", 1)[-1], en, vi) for a, (en, vi) in OTHER_TEXT.items()]
    return rows
