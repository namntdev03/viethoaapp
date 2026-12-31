"""Pixellari (the menu font of Chapter 3): every Vietnamese letter is added and stays readable.

The face itself belongs to the game, so these run only where Chapter 3 is installed (or was unpacked before)."""
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import poppy_font  # noqa: E402

FACE = os.path.join(ROOT, "work", "poppy3", "loose", "Playtime_Chapter3_Content_UI_Fonts_Pixellari_Regular.ufont")


@unittest.skipUnless(os.path.exists(FACE), "needs the face unpacked from Chapter 3")
class PixellariTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(FACE, "rb") as f:
            cls.original = f.read()
        data, cls.added = poppy_font.extend(cls.original, "pixellari")
        cls.face = poppy_font.PixelSmall(data)

    def test_every_vietnamese_letter_has_a_glyph(self):
        self.assertEqual([c for c in poppy_font.LETTERS if not self.face.has(c)], [])

    def test_letters_the_face_already_had_are_left_alone(self):
        before = poppy_font.PixelSmall(self.original)
        for c in "Aghôâ19Đđ":
            self.assertEqual(self.face.pixels(c), before.pixels(c), c)

    def test_no_two_letters_look_the_same(self):
        seen = {}
        for c in poppy_font.LETTERS:
            seen.setdefault(frozenset(self.face.pixels(c)), []).append(c)
        self.assertEqual([v for v in seen.values() if len(v) > 1], [])

    def test_marks_do_not_touch_the_letter_under_them(self):
        body = self.face.pixels("a")
        for c in "áàảạấ":
            marks = self.face.pixels(c) - body if c in "áàảạ" else self.face.pixels(c) - self.face.pixels("â")
            self.assertTrue(marks, c)
            others = self.face.pixels(c) - marks
            touching = [(x, y) for x, y in marks for dy in (-1, 1) if (x, y + dy) in others]
            if c != "ấ":                                   # the stacked tone sits right on the circumflex
                self.assertEqual(touching, [], c)


if __name__ == "__main__":
    unittest.main()
