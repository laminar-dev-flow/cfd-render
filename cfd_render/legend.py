# SPDX-License-Identifier: GPL-3.0-or-later
"""Color-bar legend rendered in the image.

The legend is scene geometry parented to the Studio orthographic camera: a
bar (plane with the object's colormap) and Blender text objects, all pure
emission, so lights (Lit mode) never change their colors.
Self-contained: it lives in this file plus one-line hooks in __init__,
properties, operators and panels.

ticks() and label() are pure Python and tested without Blender.
"""

import math
import os

try:  # Blender parts; the tick math below stays importable without Blender
    import bpy
    from bpy.props import BoolProperty, IntProperty, StringProperty

    from . import studio
    from .colormaps import COLORMAPS
    from .materials import _hex_to_linear_rgba, fill_ramp
except ImportError:
    bpy = None

COLLECTION = "CFD Legend"
# Legend height under the object, as a fraction of the frame height:
# gap 0.04 + title 0.03 + 0.015 + bar 0.025 + 0.012 + tick labels 0.025.
HEIGHT = 0.15
TEXT_COLOR = "e6e6e6"
# Font shipped with Blender (datafiles/fonts, 4.2+): 1/I/l and p/P are distinct,
# unlike Bfont. Nothing is bundled with the add-on.
FONT_FILE = "DejaVuSansMono.woff2"


# ---------------------------------------------------------------- tick math

def ticks(vmin, vmax, n_inner):
    """Values to label: vmin, about n_inner round values, vmax.

    Round values come from a "nice numbers" step (1, 2, 2.5, 5 x 10^k); the
    step whose count is closest to n_inner wins (the larger step on a tie).
    A symmetric range around 0 always shows 0.
    """
    if vmax <= vmin:
        return [vmin]
    inner = []
    if n_inner > 0:
        k = math.floor(math.log10((vmax - vmin) / (n_inner + 1)))
        steps = sorted((m * 10.0 ** e for e in (k - 1, k, k + 1) for m in (1, 2, 2.5, 5)),
                       reverse=True)
        inner = min((_multiples(vmin, vmax, s) for s in steps),
                    key=lambda t: abs(len(t) - n_inner))
    if vmin < 0 < vmax and math.isclose(-vmin, vmax) and 0.0 not in inner:
        inner = sorted(inner + [0.0])
    return [vmin] + inner + [vmax]


def _multiples(vmin, vmax, step):
    """Multiples of step inside the range, none closer than 0.4 step to an end
    (their labels would overlap the end labels)."""
    gap = 0.4 * step
    return [i * step for i in range(math.ceil(vmin / step), math.floor(vmax / step) + 1)
            if vmin + gap <= i * step <= vmax - gap]


def label(v, digits):
    """Text for a value: `digits` significant digits, scientific notation if
    |v| >= 1e4 or 0 < |v| < 1e-2, trailing zeros removed."""
    if v == 0:
        return "0"
    if abs(v) >= 1e4 or abs(v) < 1e-2:
        text = f"{v:.{digits - 1}e}"
    else:
        text = f"{v:.{max(digits - 1 - math.floor(math.log10(abs(v))), 0)}f}"
    mantissa, e, exponent = text.partition("e")
    if "." in mantissa:
        mantissa = mantissa.rstrip("0").rstrip(".")
    return mantissa + e + exponent


def title_for(field):
    """Default title: "p" stays "p", "U_magnitude" becomes "|U|"."""
    return f"|{field[:-len('_magnitude')]}|" if field.endswith("_magnitude") else field


# ------------------------------------------------------------ Blender scene

def studio_camera(scene):
    """The camera made by the Studio preset, or None."""
    coll = bpy.data.collections.get(studio.COLLECTION)
    if coll is None:
        return None
    return next((o for o in coll.objects if o.type == "CAMERA"), None)


def refresh(obj, context):
    """Rebuild the legend for obj; remove it if hidden or impossible."""
    scene = context.scene
    cam = studio_camera(scene)
    coll = studio.fresh_collection(scene, COLLECTION)  # replaced, never stacked
    # Shown only on a colored mesh: the legend must match what the mesh shows.
    show = obj.cfd_legend_show and "cfd_field" in (obj.active_material or {})
    if cam is not None:
        h, bottom = studio.frame(obj, HEIGHT if show else 0.0)  # reframe, camera only
    if not show or cam is None:
        bpy.data.collections.remove(coll)
        return

    # Camera space, top to bottom: object bottom, gap, title, bar, tick labels.
    w = cam.data.ortho_scale
    title_top = bottom - 0.04 * h
    y = title_top - 0.03 * h - 0.015 * h - 0.0125 * h  # bar center
    z = -10 * cam.data.clip_start  # just in front of the camera: nothing hides it
    bar_w, bar_h = 0.4 * w, 0.025 * h
    vmin, vmax = obj.cfd_min, obj.cfd_max
    if vmax <= vmin:  # same guard as the object material
        vmax = vmin + 1.0

    # Bar: Generated X goes 0..1 across the plane = vmin..vmax on the ramp.
    mesh = bpy.data.meshes.new("CFD Legend Bar")
    mesh.from_pydata([(-bar_w / 2, y - bar_h / 2, z), (bar_w / 2, y - bar_h / 2, z),
                      (bar_w / 2, y + bar_h / 2, z), (-bar_w / 2, y + bar_h / 2, z)],
                     [], [(0, 1, 2, 3)])
    mat, emit = _emission_material("CFD Legend Bar")
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    coords = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    fill_ramp(ramp, COLORMAPS[obj.cfd_colormap])
    links.new(coords.outputs["Generated"], split.inputs["Vector"])
    links.new(split.outputs["X"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], emit.inputs["Color"])
    mesh.materials.append(mat)
    _link(coll, cam, bpy.data.objects.new("CFD Legend Bar", mesh))

    font = _font()
    text_mat, emit = _emission_material("CFD Legend Text")
    emit.inputs["Color"].default_value = _hex_to_linear_rgba(TEXT_COLOR)
    title = obj.cfd_legend_title
    if obj.cfd_legend_units:
        title += f" [{obj.cfd_legend_units}]"
    _text(coll, cam, text_mat, "CFD Legend Title", title, 0.03 * h, (0, title_top, z), "TOP", font)
    for v in ticks(vmin, vmax, obj.cfd_legend_ticks):
        x = -bar_w / 2 + (v - vmin) / (vmax - vmin) * bar_w
        _text(coll, cam, text_mat, "CFD Legend Tick", label(v, obj.cfd_legend_digits),
              0.025 * h, (x, y - bar_h / 2 - 0.012 * h, z), "TOP", font)


def _emission_material(name):
    """Get or rebuild a material whose output is a bare Emission node."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    emit = nodes.new("ShaderNodeEmission")
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)
    mat.node_tree.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat, emit


def _font():
    """Blender's DejaVu Sans Mono, or None (= built-in Bfont) if missing or unreadable.
    check_existing reuses the datablock: re-running Studio adds no duplicate."""
    # system_resource() returns "" for a file path: ask for the folder, then join.
    path = os.path.join(bpy.utils.system_resource("DATAFILES", path="fonts"), FONT_FILE)
    try:
        return bpy.data.fonts.load(path, check_existing=True)
    except RuntimeError:  # file not found or a format Blender cannot read
        return None


def _text(coll, cam, mat, name, body, size, location, align_y, font):
    curve = bpy.data.curves.new(name, "FONT")
    if font is not None:  # otherwise the default, built-in Bfont
        curve.font = font
    curve.body = body
    curve.size = size
    curve.align_x, curve.align_y = "CENTER", align_y
    curve.materials.append(mat)
    ob = bpy.data.objects.new(name, curve)
    ob.location = location
    _link(coll, cam, ob)


def _link(coll, cam, ob):
    ob.parent = cam  # coordinates above are in camera space
    ob.visible_shadow = False
    coll.objects.link(ob)


def _on_change(self, context):
    refresh(self, context)


def draw(layout, obj, context):
    box = layout.box()
    box.label(text="Legend", icon="OUTLINER_OB_FONT")  # exists in 4.2 and 5.x
    box.prop(obj, "cfd_legend_show")
    if studio_camera(context.scene) is None:
        box.label(text="Run the Studio preset first", icon="INFO")
    box.prop(obj, "cfd_legend_title")
    box.prop(obj, "cfd_legend_units")
    box.prop(obj, "cfd_legend_ticks")
    box.prop(obj, "cfd_legend_digits")


def register():
    bpy.types.Object.cfd_legend_show = BoolProperty(
        name="Show legend", default=True, update=_on_change)
    bpy.types.Object.cfd_legend_title = StringProperty(
        name="Title", description="Legend title (field name by default)", update=_on_change)
    bpy.types.Object.cfd_legend_units = StringProperty(
        name="Units", description="Shown as 'title [units]' when set", update=_on_change)
    bpy.types.Object.cfd_legend_ticks = IntProperty(
        name="Intermediate ticks", default=3, min=0, max=9, update=_on_change,
        description="Target number of labels between the ends; the actual number "
                    "can differ slightly to keep round values")
    bpy.types.Object.cfd_legend_digits = IntProperty(
        name="Significant digits", default=3, min=2, max=5, update=_on_change)


def unregister():
    for name in ("cfd_legend_digits", "cfd_legend_ticks", "cfd_legend_units",
                 "cfd_legend_title", "cfd_legend_show"):
        delattr(bpy.types.Object, name)
