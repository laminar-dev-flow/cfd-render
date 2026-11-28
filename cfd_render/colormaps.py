# SPDX-License-Identifier: GPL-3.0-or-later
"""Colormap tables and range helpers.

Pure Python (no bpy) so it can be tested without Blender. Every table is a
list of sRGB hex colors, evenly spaced from the minimum to the maximum value.
Only perceptually uniform, colorblind-friendly maps: never jet/rainbow.
"""

COLORMAPS = {
    # Sequential (matplotlib), 10 samples.
    "viridis": ["440154", "482878", "3e4989", "31688e", "26828e",
                "1f9e89", "35b779", "6ece58", "b5de2b", "fde725"],
    # Sequential, designed for color vision deficiency (Nuñez et al. 2018).
    "cividis": ["00204d", "00336f", "39486b", "575c6d", "707173",
                "8a8779", "a69d75", "c4b56c", "e4cf5b", "ffea46"],
    # Diverging blue-white-red (Moreland 2009), for signed fields.
    "coolwarm": ["3b4cc0", "6282ea", "8db0fe", "b8d0f9", "dddddd",
                 "f5c4ad", "f49a7b", "de604d", "b40426"],
}

# Diverging maps have a meaningful middle (white = 0).
DIVERGING = {"coolwarm"}

# (identifier, label, tooltip) for the Blender drop-down menu.
ENUM_ITEMS = [
    ("viridis", "Viridis", "Sequential, perceptually uniform"),
    ("cividis", "Cividis", "Sequential, readable with color vision deficiency"),
    ("coolwarm", "Coolwarm", "Diverging blue-white-red, for signed fields (pressure...)"),
]


def auto_range(data_min, data_max, cmap):
    """Color range for a field.

    Plain data min/max, except for a diverging map on a field that changes
    sign: then the range is symmetric (-m..+m) so that 0 falls on the white
    middle color.
    """
    if cmap in DIVERGING and data_min < 0 < data_max:
        m = max(-data_min, data_max)
        return -m, m
    return data_min, data_max
