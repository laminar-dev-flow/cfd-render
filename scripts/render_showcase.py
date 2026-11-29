# SPDX-License-Identifier: GPL-3.0-or-later
"""Render one Studio image for the docs / extension page (no UI):

    blender -b --factory-startup --python scripts/render_showcase.py -- \
        FILE.vtu OUT.png FIELD COLORMAP MIN|auto MAX|auto "TITLE" "UNITS" [PERCENT]

Same export settings as docs/images: Eevee (Studio preset), 1920x1080, PNG RGB,
compression 100, no dithering, then scripts/strip_png_metadata.py: only
IHDR, PLTE, tRNS, IDAT and IEND chunks left in the file.
"""

import os
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import cfd_render  # noqa: E402

vtu, png, field, cmap, vmin, vmax, title, units = sys.argv[sys.argv.index("--") + 1:][:8]
percent = int((sys.argv[sys.argv.index("--") + 9:] or ["100"])[0])

cfd_render.register()
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
assert bpy.ops.cfd_render.import_vtu(filepath=vtu) == {"FINISHED"}
obj = bpy.context.active_object

obj.cfd_field = field          # also resets title and range
obj.cfd_colormap = cmap
obj.cfd_shading = "FLAT"       # exact data colors, like the pitzDaily images
if vmin == "auto":
    assert bpy.ops.cfd_render.auto_range() == {"FINISHED"}
else:
    obj.cfd_min, obj.cfd_max = float(vmin), float(vmax)
assert bpy.ops.cfd_render.color_by_field() == {"FINISHED"}
assert bpy.ops.cfd_render.studio_preset() == {"FINISHED"}
obj.cfd_legend_title = title
obj.cfd_legend_units = units
print("RANGE", field, cmap, obj.cfd_min, obj.cfd_max, obj.cfd_shading)

scene = bpy.context.scene
r = scene.render
r.resolution_percentage = percent
r.dither_intensity = 0
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.image_settings.compression = 100
# No text chunks (File, Date, Camera, Scene, RenderTime...) in the PNG.
for prop in r.bl_rna.properties:
    if prop.identifier.startswith("use_stamp"):
        setattr(r, prop.identifier, False)
r.filepath = os.path.abspath(png)
bpy.ops.render.render(write_still=True)
print("RENDERED", r.filepath)

# Blender still writes color/EXIF chunks: keep only IHDR, PLTE, tRNS, IDAT, IEND.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strip_png_metadata  # noqa: E402

print("STRIPPED", strip_png_metadata.strip(r.filepath))
