"""The two VHS faces of Chapters 4 and 5: every Vietnamese letter is added, stays readable, and the wrapped
form Chapter 5 keeps them in survives a round trip.

The faces belong to the game, so the glyph checks run only where Chapter 4 is installed (or was unpacked before)."""
import os
import struct
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import poppy_font  # noqa: E402

FONTS = os.path.join(ROOT, "work", "poppy4", "loose", "ch4_pro_Plugins_PoppyPlugin_Content_UI_Foundation_Fonts_")
VIDEO = FONTS + "VideoTypeAdjusted_VideotypeAdjusted.ufont"
VCR = FONTS + "VCROSDMonoRUS_vcrosdmonorus_vhsicons.ufont"


class Checks:
    face_path = kind = cls_ = None

    @classmethod
    def setUpClass(cls):
        with open(cls.face_path, "rb") as f:
            cls.original = f.read()
        data, cls.added = poppy_font.extend(cls.original, cls.kind)
        cls.face = cls.cls_(data)

    def test_every_vietnamese_letter_has_a_glyph(self):
        self.assertEqual([c for c in poppy_font.LETTERS if not self.face.has(c)], [])

    def test_no_two_letters_look_the_same(self):
        seen = {}
        for c in poppy_font.LETTERS:
            seen.setdefault(frozenset(self.face.pixels(c)), []).append(c)
        self.assertEqual([v for v in seen.values() if len(v) > 1], [])

    def test_letters_the_face_already_had_are_left_alone(self):
        before = self.cls_(self.original)
        for c in "AHoàéÔ19":
            self.assertEqual(self.face.pixels(c), before.pixels(c), c)

    def test_the_g_has_a_tail(self):
        self.assertLess(min(y for _x, y in self.face.pixels("g")), min(y for _x, y in self.face.pixels("o")))


@unittest.skipUnless(os.path.exists(VIDEO), "needs the face unpacked from Chapter 4")
class VideotypeTests(Checks, unittest.TestCase):
    face_path, kind, cls_ = VIDEO, "video", getattr(poppy_font, "PixelVideo", None)

    def test_new_letters_sit_on_the_same_cells_as_the_old_ones(self):
        cell = self.face.cell
        for ch in "đắộự":
            for op, args in self.face.rec(ch).value:
                for x, y in [p for p in args if p is not None]:
                    self.assertLessEqual(abs(x - round(x / cell) * cell), 1, ch)
                    self.assertLessEqual(abs(y - round(y / cell) * cell), 1, ch)


@unittest.skipUnless(os.path.exists(VCR), "needs the face unpacked from Chapter 4")
class VhsIconTests(Checks, unittest.TestCase):
    face_path, kind, cls_ = VCR, True, poppy_font.Pixel


class WrappedTests(unittest.TestCase):
    def test_a_wrapped_face_keeps_its_wrapper(self):
        font, tail = b"font-bytes", bytes.fromhex("0100000000000000")
        wrapped = struct.pack("<I", len(font)) + font + tail
        self.assertEqual(poppy_font.unwrap(wrapped), (font, tail))
        self.assertEqual(poppy_font.wrap(b"longer font bytes", tail),
                         struct.pack("<I", 17) + b"longer font bytes" + tail)


if __name__ == "__main__":
    unittest.main()
