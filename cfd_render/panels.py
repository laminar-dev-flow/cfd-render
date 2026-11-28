# SPDX-License-Identifier: GPL-3.0-or-later
"""UI panel in the 3D viewport sidebar (press N, tab "CFD Render")."""

import bpy

from . import legend


class CFDRENDER_PT_main(bpy.types.Panel):
    bl_label = "CFD Render"
    bl_idname = "CFDRENDER_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"  # "UI" = the N sidebar
    bl_category = "CFD Render"  # name of the sidebar tab

    def draw(self, context):
        layout = self.layout
        layout.operator("cfd_render.import_vtu", icon="IMPORT")

        obj = context.active_object
        if obj is None or obj.type != "MESH":
            layout.label(text="Select an imported CFD mesh")
            return

        box = layout.box()
        box.label(text="Coloring", icon="COLOR")
        box.prop(obj, "cfd_field")
        box.prop(obj, "cfd_colormap")
        row = box.row(align=True)
        row.prop(obj, "cfd_min")
        row.prop(obj, "cfd_max")
        box.operator("cfd_render.auto_range", icon="FILE_REFRESH")
        box.prop(obj, "cfd_shading", expand=True)  # expand: two toggle buttons
        box.operator("cfd_render.color_by_field", icon="MATERIAL")

        box = layout.box()
        box.label(text="Presets", icon="SCENE")
        box.operator("cfd_render.studio_preset", icon="LIGHT_AREA")

        legend.draw(layout, obj, context)


_classes = (CFDRENDER_PT_main,)


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
