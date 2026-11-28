# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for the VTU reader. Pure Python + numpy, no Blender needed:
    python -m unittest discover tests
"""

import importlib.util
import os
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# Load vtu_reader.py by path: importing the cfd_render package would run its
# __init__.py, which needs Blender's bpy module.
_spec = importlib.util.spec_from_file_location(
    "vtu_reader", os.path.join(HERE, "..", "cfd_render", "vtu_reader.py"))
vtu_reader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vtu_reader)

import sys  # noqa: E402
sys.path.insert(0, HERE)
from vtu_writer import box_grid, write_vtu  # noqa: E402

MODES = ["ascii", "b64_joint", "b64_separate", "b64_zlib", "raw", "raw_zlib", "appended_b64"]


class TestReader(unittest.TestCase):
    def setUp(self):
        self.grid = box_grid(3, 2, 1)
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def _roundtrip(self, mode, header):
        path = os.path.join(self.tmp.name, f"{mode}_{header}.vtu")
        write_vtu(path, self.grid, mode=mode, header=header)
        return vtu_reader.read_vtu(path)

    def test_all_encodings(self):
        for mode in MODES:
            for header in ("UInt32", "UInt64"):
                with self.subTest(mode=mode, header=header):
                    d = self._roundtrip(mode, header)
                    np.testing.assert_allclose(d.points, self.grid["points"])
                    np.testing.assert_array_equal(d.connectivity, self.grid["connectivity"])
                    np.testing.assert_array_equal(d.types, self.grid["types"])
                    np.testing.assert_allclose(d.point_data["U"], self.grid["point_data"]["U"])
                    np.testing.assert_allclose(d.cell_data["nut"], self.grid["cell_data"]["nut"])

    def test_surface_of_box(self):
        # 3x2x1 hexes: boundary = 2*(3*2) + 2*(3*1) + 2*(2*1) = 22 quads,
        # and every one of the 4*3*2 = 24 points is on the skin.
        s = vtu_reader.extract_surface(self._roundtrip("ascii", "UInt32"))
        self.assertEqual(len(s.faces), 22)
        self.assertEqual(len(s.vertices), 24)
        self.assertEqual(len(s.cell_data["nut"]), 22)
        self.assertEqual(len(s.point_data["p"]), 24)

    def test_legacy_vtk_rejected(self):
        path = os.path.join(self.tmp.name, "old.vtk")
        with open(path, "w") as f:
            f.write("# vtk DataFile Version 2.0\n")
        with self.assertRaises(vtu_reader.VTUError):
            vtu_reader.read_vtu(path)


if __name__ == "__main__":
    unittest.main()
