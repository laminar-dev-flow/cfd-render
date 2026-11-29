# SPDX-License-Identifier: GPL-3.0-or-later
"""Smoke test inside Blender (no UI):
    blender -b --factory-startup --python tests/blender_smoke.py -- <file.vtu> [out.png]

Registers the add-on from the source folder, imports the file, colors it by
its first field with each colormap and shading, applies the Studio preset
and optionally renders a small preview image.
"""

import os
import sys

import bpy

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import cfd_render  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
vtu_path = args[0]
png_path = args[1] if len(args) > 1 else None

# Every icon="..." in the add-on source must exist in this Blender: a renamed
# icon raises inside draw() and silently cuts the rest of the panel.
import glob  # noqa: E402
import re  # noqa: E402

known_icons = set(bpy.types.UILayout.bl_rna.functions["label"].parameters["icon"].enum_items.keys())
used_icons = {name for path in glob.glob(os.path.join(ROOT, "cfd_render", "*.py"))
              for name in re.findall(r"""icon\s*=\s*["'](\w+)["']""", open(path, encoding="utf-8").read())}
assert used_icons, "no icon found in the source"
assert used_icons <= known_icons, f"icons missing in Blender {bpy.app.version_string}: {sorted(used_icons - known_icons)}"
print("ICONS OK", sorted(used_icons))

cfd_render.register()
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()  # start from an empty scene

assert bpy.ops.cfd_render.import_vtu(filepath=vtu_path) == {"FINISHED"}
obj = bpy.context.active_object
fields = list(obj.data["cfd_render_fields"])
print("OBJECT", obj.name, "faces", len(obj.data.polygons), "verts", len(obj.data.vertices))
print("FIELDS", fields)

print("SHADING", obj.cfd_shading, "RANGE", obj.cfd_min, obj.cfd_max)

obj.cfd_field = fields[0]
assert bpy.ops.cfd_render.color_by_field() == {"FINISHED"}
mat = obj.data.materials[0]
print("MATERIAL", mat.name, mat["cfd_field"], mat["cfd_min"], mat["cfd_max"])

# Each colormap, with Auto Range, in both shading modes.
for cmap in ("viridis", "cividis", "coolwarm"):
    obj.cfd_colormap = cmap
    assert bpy.ops.cfd_render.auto_range() == {"FINISHED"}
    for shading in ("FLAT", "LIT"):
        obj.cfd_shading = shading
        assert bpy.ops.cfd_render.color_by_field() == {"FINISHED"}
    print("COLORMAP", cmap, obj.cfd_min, obj.cfd_max)

# Studio twice: the second run must replace, not stack.
assert bpy.ops.cfd_render.studio_preset() == {"FINISHED"}
assert bpy.ops.cfd_render.studio_preset() == {"FINISHED"}
studio = bpy.data.collections["CFD Studio"]
# camera + backdrop + 3 lights
assert len(studio.objects) == 5, [o.name for o in studio.objects]
scene = bpy.context.scene
print("STUDIO", scene.render.engine, scene.camera.data.type, scene.camera.data.ortho_scale)

# Legend: present after Studio, ends = color range, not stacked, removable.
from cfd_render import legend  # noqa: E402


def legend_texts():
    coll = bpy.data.collections.get("CFD Legend")
    return None if coll is None else sorted(o.data.body for o in coll.objects if o.type == "FONT")


n_objects = 2 + len(legend.ticks(obj.cfd_min, obj.cfd_max, obj.cfd_legend_ticks))  # bar + title
assert len(bpy.data.collections["CFD Legend"].objects) == n_objects
texts = legend_texts()
for end in (obj.cfd_min, obj.cfd_max):
    assert legend.label(end, obj.cfd_legend_digits) in texts, (end, texts)
assert obj.cfd_legend_title in texts
assert bpy.ops.cfd_render.studio_preset() == {"FINISHED"}
assert len(bpy.data.collections["CFD Legend"].objects) == n_objects
obj.cfd_legend_show = False
assert legend_texts() is None
obj.cfd_legend_show = True
assert len(bpy.data.collections["CFD Legend"].objects) == n_objects
print("LEGEND", texts)


def screen_box(objects):
    """(xmin, ymin, xmax, ymax) of objects in the image, 0..1 from bottom-left."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    bpy.context.view_layer.update()
    pts = [world_to_camera_view(scene, scene.camera, o.matrix_world @ Vector(c))
           for o in objects for c in o.bound_box]
    return (min(p.x for p in pts), min(p.y for p in pts),
            max(p.x for p in pts), max(p.y for p in pts))


def check_layout(with_legend):
    """Content inside the frame with >= 5 % margins; legend under the object."""
    objects = [obj] + (list(bpy.data.collections["CFD Legend"].objects) if with_legend else [])
    box = screen_box(objects)
    assert min(box[0], box[1], 1 - box[2], 1 - box[3]) >= 0.05 - 1e-3, box
    if with_legend:
        gap = screen_box([obj])[1] - screen_box(bpy.data.collections["CFD Legend"].objects)[3]
        assert 0.0 < gap < 0.08, gap  # close under the object, no overlap
    return box


# Unchecking reframes on the object alone, checking reframes for the legend.
obj.cfd_legend_show = False
print("FRAME without legend", check_layout(False))
obj.cfd_legend_show = True
print("FRAME with legend", check_layout(True))

# Changing colormap and range updates mesh and legend together.
obj.cfd_colormap = "cividis"
obj.cfd_min, obj.cfd_max = 0.25 * obj.cfd_max, 0.75 * obj.cfd_max
mat = obj.active_material
assert (mat["cfd_colormap"], mat["cfd_min"], mat["cfd_max"]) == ("cividis", obj.cfd_min, obj.cfd_max)
texts = legend_texts()
for end in (mat["cfd_min"], mat["cfd_max"]):
    assert legend.label(end, obj.cfd_legend_digits) in texts, (end, texts)


def ramp_colors(material):
    ramp = next(n for n in material.node_tree.nodes if n.type == "VALTORGB")
    return [tuple(e.color) for e in ramp.color_ramp.elements]


assert ramp_colors(mat) == ramp_colors(bpy.data.materials["CFD Legend Bar"])
print("SYNC OK", texts)


def shader_type(material):
    return next(n.type for n in material.node_tree.nodes if n.type in ("EMISSION", "BSDF_PRINCIPLED"))


# Flat/Lit rebuilds the material without clicking Color by Field.
obj.cfd_shading = "FLAT"
assert shader_type(obj.active_material) == "EMISSION"
obj.cfd_shading = "LIT"
assert shader_type(obj.active_material) == "BSDF_PRINCIPLED"
print("SHADING SYNC OK")


def legend_fonts():
    return {o.data.font for o in bpy.data.collections["CFD Legend"].objects if o.type == "FONT"}


# Legend texts use Blender's DejaVu Sans Mono; Studio again adds no font datablock.
n_fonts = len(bpy.data.fonts)
assert bpy.ops.cfd_render.studio_preset() == {"FINISHED"}
assert len(bpy.data.fonts) == n_fonts, [f.name for f in bpy.data.fonts]
fonts = legend_fonts()
assert [os.path.basename(f.filepath) for f in fonts] == [legend.FONT_FILE], fonts
# Missing font file: falls back to the built-in Bfont.
legend.FONT_FILE, real_font = "missing.woff2", legend.FONT_FILE
legend.refresh(obj, bpy.context)
assert [f.filepath for f in legend_fonts()] == ["<builtin>"], legend_fonts()
legend.FONT_FILE = real_font
legend.refresh(obj, bpy.context)
print("FONT OK", [f.name for f in fonts])

if png_path:
    scene.render.resolution_percentage = 33  # small preview
    scene.render.filepath = png_path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", png_path)

# Malformed VTU (truncated XML, made on the fly): the import fails with a clean
# error report, no Python traceback, and adds nothing to the scene.
import tempfile  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    bad_path = os.path.join(tmp, "broken.vtu")
    with open(bad_path, "w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid"><UnstructuredGrid><Piece Numb')
    n_objects = len(bpy.data.objects)
    try:
        result = bpy.ops.cfd_render.import_vtu(filepath=bad_path)
        message = ""
    except RuntimeError as err:  # bpy.ops turns an ERROR report into RuntimeError
        result, message = {"CANCELLED"}, str(err)
    assert result == {"CANCELLED"}, result
    assert "Traceback" not in message, message
    assert len(bpy.data.objects) == n_objects
    print("MALFORMED OK", message.strip())

cfd_render.unregister()
print("SMOKE OK")
