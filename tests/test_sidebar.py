"""The sidebar width the player dragged to is remembered for the next launch (the port, and so the page's storage, changes)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))

import server  # noqa: E402


class SidebarWidth(unittest.TestCase):
    def post(self, **body):
        with mock.patch.object(server.registry, "set_setting") as saved:
            server.API.route("POST", "/api/settings", {}, body)
        return [c.args for c in saved.call_args_list]

    def test_a_width_in_range_is_saved(self):
        self.assertEqual(self.post(side_width=360), [("side_width", 360)])

    def test_anything_else_is_ignored(self):
        for value in (None, "360", 12, 5000, 300.5, True):
            self.assertEqual(self.post(side_width=value), [], value)

    def test_the_theme_is_still_saved_on_its_own(self):
        self.assertEqual(self.post(theme="dark"), [("theme", "dark")])

    def test_the_window_opens_with_the_saved_width(self):
        settings = {"theme": "light", "side_width": 360}
        with mock.patch.object(server.registry, "get_setting", lambda k, d=None: settings.get(k, d)):
            self.assertEqual(server.saved_look(), "&th=light&sw=360")


if __name__ == "__main__":
    unittest.main()
