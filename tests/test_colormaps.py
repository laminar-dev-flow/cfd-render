# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for cfd_render/colormaps.py (no Blender needed):
    python tests/test_colormaps.py
"""

import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# Load the file by path: importing the cfd_render package would need bpy.
_spec = importlib.util.spec_from_file_location(
    "colormaps", os.path.join(HERE, "..", "cfd_render", "colormaps.py"))
colormaps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(colormaps)


def _luminance(hex_color):
    """Rough perceived lightness (Rec. 709 weights on sRGB values)."""
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


class TestTables(unittest.TestCase):
    def test_tables_are_valid_hex(self):
        for name, table in colormaps.COLORMAPS.items():
            self.assertGreaterEqual(len(table), 2, name)
            for h in table:
                self.assertEqual(len(h), 6, (name, h))
                int(h, 16)  # raises if not hex

    def test_enum_matches_tables(self):
        self.assertEqual({i[0] for i in colormaps.ENUM_ITEMS}, set(colormaps.COLORMAPS))

    def test_sequential_lightness_increases(self):
        for name in ("viridis", "cividis"):
            lum = [_luminance(h) for h in colormaps.COLORMAPS[name]]
            self.assertEqual(lum, sorted(lum), name)

    def test_coolwarm_is_lightest_in_the_middle(self):
        lum = [_luminance(h) for h in colormaps.COLORMAPS["coolwarm"]]
        self.assertEqual(max(lum), lum[len(lum) // 2])


class TestAutoRange(unittest.TestCase):
    def test_diverging_signed_field_is_symmetric(self):
        self.assertEqual(colormaps.auto_range(-2.0, 5.0, "coolwarm"), (-5.0, 5.0))
        self.assertEqual(colormaps.auto_range(-7.0, 1.0, "coolwarm"), (-7.0, 7.0))

    def test_diverging_same_sign_field_is_plain(self):
        self.assertEqual(colormaps.auto_range(1.0, 5.0, "coolwarm"), (1.0, 5.0))
        self.assertEqual(colormaps.auto_range(-5.0, -1.0, "coolwarm"), (-5.0, -1.0))
        self.assertEqual(colormaps.auto_range(0.0, 5.0, "coolwarm"), (0.0, 5.0))

    def test_sequential_is_plain(self):
        self.assertEqual(colormaps.auto_range(-2.0, 5.0, "viridis"), (-2.0, 5.0))


if __name__ == "__main__":
    unittest.main()
