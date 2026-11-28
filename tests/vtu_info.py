# SPDX-License-Identifier: GPL-3.0-or-later
"""Print a short summary of .vtu files: point count, cell count, field names.

Use this instead of opening data files directly (they can be huge).
Runs with plain Python + numpy, no Blender needed:

    python tests/vtu_info.py samples/tiny/box_hex.vtu
"""

import importlib.util
import os
import sys

# Load vtu_reader.py by path, without importing the cfd_render package
# (its __init__ imports bpy, which only exists inside Blender).
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "vtu_reader", os.path.join(HERE, "..", "cfd_render", "vtu_reader.py"))
vtu_reader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vtu_reader)


def describe(fields):
    """'p (scalar), U (3 comp.)' from a dict of numpy arrays."""
    parts = []
    for name, arr in fields.items():
        kind = "scalar" if arr.ndim == 1 else f"{arr.shape[1]} comp."
        parts.append(f"{name} ({kind})")
    return ", ".join(parts) or "-"


def main(paths):
    for path in paths:
        data = vtu_reader.read_vtu(path)
        print(path)
        print(f"  points: {len(data.points)}   cells: {len(data.types)}")
        print(f"  point fields: {describe(data.point_data)}")
        print(f"  cell fields:  {describe(data.cell_data)}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python tests/vtu_info.py FILE.vtu [FILE2.vtu ...]")
    main(sys.argv[1:])
