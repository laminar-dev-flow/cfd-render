# SPDX-License-Identifier: GPL-3.0-or-later
"""Properties stored on Blender objects (saved in the .blend file)."""

import bpy
from bpy.props import EnumProperty, FloatProperty

from . import colormaps, legend
from .importer import FIELDS_PROP
from .materials import color_by_field, field_range

# Blender keeps only a weak reference to dynamic enum items: we must keep the
# list alive ourselves, otherwise the drop-down can show garbage text.
_items_cache = []


def _field_items(self, context):
    """Fill the field drop-down from the fields of this object's mesh."""
    global _items_cache
    names = []
    if self.type == "MESH" and self.data is not None:
        names = list(self.data.get(FIELDS_PROP, []))
    _items_cache = [(n, n, f"Color by {n}") for n in names] or [("NONE", "No field", "")]
    return _items_cache


def set_auto_range(obj):
    """Set cfd_min/cfd_max from the data of the selected field."""
    if obj.cfd_field in ("", "NONE"):
        return
    data_min, data_max = field_range(obj.data, obj.cfd_field)
    obj.cfd_min, obj.cfd_max = colormaps.auto_range(data_min, data_max, obj.cfd_colormap)


def on_field_change(self, context):
    """A new field gets a default legend title and a new range."""
    self.cfd_legend_title = legend.title_for(self.cfd_field)
    set_auto_range(self)


def _on_colormap_change(self, context):
    # Switching to/from a diverging map can change the range.
    set_auto_range(self)
    _on_range_change(self, context)


def _on_range_change(self, context):
    """Mesh and legend always show the same colormap and range. Rebuilding
    the material only rewrites a few nodes, so it is applied right away."""
    if "cfd_field" in (self.active_material or {}):  # mesh already colored
        color_by_field(self, self.cfd_field, self.cfd_colormap,
                       self.cfd_min, self.cfd_max, self.cfd_shading)
    legend.refresh(self, context)


def register():
    bpy.types.Object.cfd_field = EnumProperty(
        name="Field",
        description="Field used to color the mesh",
        items=_field_items,
        update=on_field_change,
    )
    bpy.types.Object.cfd_colormap = EnumProperty(
        name="Colormap",
        description="Color table used to map field values to colors",
        items=colormaps.ENUM_ITEMS,
        default="viridis",
        update=_on_colormap_change,
    )
    bpy.types.Object.cfd_min = FloatProperty(
        name="Min", description="Value shown with the first color", precision=4,
        update=_on_range_change)
    bpy.types.Object.cfd_max = FloatProperty(
        name="Max", description="Value shown with the last color", precision=4,
        update=_on_range_change)
    bpy.types.Object.cfd_shading = EnumProperty(
        name="Shading",
        description="How lights affect the colored mesh",
        items=[
            ("FLAT", "Flat", "Pure emission: rendered colors match the data exactly"),
            ("LIT", "Lit", "Soft shading from the scene lights"),
        ],
        default="LIT",
        update=_on_range_change,  # same as colormap/range: rebuild the material at once
    )


def unregister():
    for name in ("cfd_shading", "cfd_max", "cfd_min", "cfd_colormap", "cfd_field"):
        delattr(bpy.types.Object, name)
