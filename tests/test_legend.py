# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for the tick math in cfd_render/legend.py (no Blender needed):
    python tests/test_legend.py
"""

import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# Load the file by path: importing the cfd_render package would need bpy.
_spec = importlib.util.spec_from_file_location(
    "legend", os.path.join(HERE, "..", "cfd_render", "legend.py"))
legend = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(legend)


class TestTicks(unittest.TestCase):
    def check(self, vmin, vmax, n):
        """Common rules; returns the intermediate values."""
        values = legend.ticks(vmin, vmax, n)
        self.assertEqual((values[0], values[-1]), (vmin, vmax))  # ends = real range
        self.assertEqual(values, sorted(set(values)))  # increasing, no duplicate
        inner = values[1:-1]
        if len(inner) > 1:
            step = inner[1] - inner[0]
            for v in inner:  # none too close to an end
                self.assertGreaterEqual(min(v - vmin, vmax - v), 0.4 * step - 1e-12)
        return inner

    def test_symmetric_range_shows_zero(self):
        inner = self.check(-14.0523, 14.0523, 3)
        self.assertEqual(inner, [-10.0, 0.0, 10.0])

    def test_symmetric_range_shows_zero_even_without_ticks(self):
        self.assertEqual(self.check(-5.0, 5.0, 0), [0.0])

    def test_same_sign_range(self):
        inner = self.check(0.0, 10.18, 3)
        self.assertEqual(inner, [2.5, 5.0, 7.5])

    def test_zero_intermediate(self):
        self.assertEqual(self.check(0.17, 5712.23, 0), [])

    def test_nine_intermediate(self):
        inner = self.check(0.0, 10.18, 9)
        self.assertEqual(inner, [1.0 * i for i in range(1, 10)])

    def test_small_and_large_values(self):
        self.assertEqual(len(self.check(0.0012, 0.0087, 3)), 3)
        self.assertEqual(len(self.check(2.0e5, 9.3e5, 3)), 3)

    def test_constant_range(self):
        self.assertEqual(legend.ticks(1.0, 1.0, 3), [1.0])


class TestLabel(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(legend.label(14.0523, 3), "14.1")
        self.assertEqual(legend.label(-14.0523, 3), "-14.1")
        self.assertEqual(legend.label(2.5, 3), "2.5")
        self.assertEqual(legend.label(10.0, 3), "10")
        self.assertEqual(legend.label(0.0, 3), "0")
        self.assertEqual(legend.label(5712.23, 3), "5712")
        self.assertEqual(legend.label(0.17046, 2), "0.17")

    def test_scientific(self):
        self.assertEqual(legend.label(12345.0, 3), "1.23e+04")
        self.assertEqual(legend.label(0.002, 3), "2e-03")
        self.assertEqual(legend.label(0.0012, 4), "1.2e-03")
        self.assertEqual(legend.label(-9.3e5, 2), "-9.3e+05")
        self.assertEqual(legend.label(0.01, 3), "0.01")  # 1e-2 is not scientific

    def test_title(self):
        self.assertEqual(legend.title_for("p"), "p")
        self.assertEqual(legend.title_for("U_magnitude"), "|U|")


if __name__ == "__main__":
    unittest.main()
