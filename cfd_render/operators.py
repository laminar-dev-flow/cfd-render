# SPDX-License-Identifier: GPL-3.0-or-later
"""Operators (the actions behind buttons and menu entries)."""

import os
import traceback

import bpy
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper

from . import importer, legend, materials, properties, studio, vtu_reader


class CFDRENDER_OT_import_vtu(bpy.types.Operator, ImportHelper):
    """Import a CFD result file (.vtu) as a mesh of its outer surface"""

    bl_idname = "cfd_render.import_vtu"
    bl_label = "Import CFD Result"
    bl_options = {"REGISTER", "UNDO"}  # UNDO: Ctrl+Z removes the import

    # ImportHelper gives us the file browser; filter_glob hides other files.
    filename_ext = ".vtu"
    filter_glob: StringProperty(default="*.vtu", options={"HIDDEN"})

    def execute(self, context):
        try:
            obj = importer.import_vtu(self.filepath, context)
        except vtu_reader.VTUError as err:  # known limitation: clean message
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        except Exception as err:  # anything else (MemoryError included): no raw traceback
            traceback.print_exc()  # full details stay in the system console
            self.report({"ERROR"}, f"Could not import {os.path.basename(self.filepath)}: "
                                   f"{type(err).__name__}: {err}")
            return {"CANCELLED"}
        # Defaults: flat colors for 2D cases (seen face-on, shading adds
        # nothing), and a color range matching the first field.
        context.view_layer.update()  # make obj.dimensions valid
        obj.cfd_shading = "FLAT" if importer.is_quasi_2d(obj) else "LIT"
        properties.on_field_change(obj, context)
        n_fields = len(obj.data.get(importer.FIELDS_PROP, []))
        self.report({"INFO"}, f"Imported '{obj.name}': {len(obj.data.polygons)} faces, "
                              f"{n_fields} fields")
        return {"FINISHED"}


def _has_field(context):
    """Buttons greyed out unless the active object has a field to show."""
    obj = context.active_object
    return obj is not None and obj.type == "MESH" and obj.cfd_field not in ("", "NONE")


class CFDRENDER_OT_color_by_field(bpy.types.Operator):
    """Color the active object by the selected field, colormap and range"""

    bl_idname = "cfd_render.color_by_field"
    bl_label = "Color by Field"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _has_field(context)

    def execute(self, context):
        obj = context.active_object
        mat = materials.color_by_field(obj, obj.cfd_field, obj.cfd_colormap,
                                       obj.cfd_min, obj.cfd_max, obj.cfd_shading)
        legend.refresh(obj, context)
        self.report({"INFO"}, f"{obj.cfd_field} ({obj.cfd_colormap}): "
                              f"{mat['cfd_min']:.4g} .. {mat['cfd_max']:.4g}")
        return {"FINISHED"}


class CFDRENDER_OT_auto_range(bpy.types.Operator):
    """Set Min/Max from the field data (symmetric around 0 for a diverging
    colormap on a field that changes sign)"""

    bl_idname = "cfd_render.auto_range"
    bl_label = "Auto Range"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _has_field(context)

    def execute(self, context):
        properties.set_auto_range(context.active_object)
        return {"FINISHED"}


class CFDRENDER_OT_studio_preset(bpy.types.Operator):
    """Neutral gradient background, soft 3-point lighting, orthographic camera
    framed on the active object, Eevee at 1920x1080"""

    bl_idname = "cfd_render.studio_preset"
    bl_label = "Studio"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == "MESH"

    def execute(self, context):
        obj = context.active_object
        studio.apply_studio(context, obj)
        legend.refresh(obj, context)  # also reframes for the legend
        return {"FINISHED"}


def menu_func_import(self, context):
    """Adds the entry in File > Import."""
    self.layout.operator(CFDRENDER_OT_import_vtu.bl_idname, text="CFD Result (.vtu)")


_classes = (CFDRENDER_OT_import_vtu, CFDRENDER_OT_color_by_field,
            CFDRENDER_OT_auto_range, CFDRENDER_OT_studio_preset)


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.TOPBAR_MT_file_import.append(menu_func_import)


def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(menu_func_import)
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
