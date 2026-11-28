# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a material that colors a mesh by one of its attributes."""

import bpy
import numpy as np

from .colormaps import COLORMAPS


def _srgb_to_linear(c):
    """Color ramps in Blender work in linear color space, hex codes are sRGB."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _hex_to_linear_rgba(h):
    return tuple(_srgb_to_linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1.0,)


def fill_ramp(ramp, table):
    """Set a Color Ramp node's stops to a colormap table (evenly spaced)."""
    elements = ramp.color_ramp.elements
    while len(elements) < len(table):  # a new ramp has 2 stops
        elements.new(0.5)
    for i, (el, hex_color) in enumerate(zip(elements, table)):
        el.position = i / (len(table) - 1)
        el.color = _hex_to_linear_rgba(hex_color)


def field_range(mesh, attr_name):
    """Min and max of a FLOAT attribute."""
    attr = mesh.attributes[attr_name]
    values = np.empty(len(attr.data), dtype=np.float32)
    attr.data.foreach_get("value", values)
    return float(values.min()), float(values.max())


def color_by_field(obj, attr_name, cmap="viridis", vmin=None, vmax=None, shading="LIT"):
    """Create (or rebuild) the material 'CFD_<object>' and assign it.

    Node chain: Attribute (field) -> Map Range (vmin..vmax -> 0..1)
                -> Color Ramp (cmap) -> shader -> Output
    shader = Principled BSDF (LIT, soft shading) or Emission (FLAT: the
    rendered color is exactly the colormap color, lights have no effect).
    vmin/vmax default to the data range.
    """
    if vmin is None or vmax is None:
        vmin, vmax = field_range(obj.data, attr_name)
    if vmax <= vmin:  # constant field or bad input: avoid a division by zero
        vmax = vmin + 1.0
    table = COLORMAPS[cmap]

    mat_name = f"CFD_{obj.name}"
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()

    attr = nodes.new("ShaderNodeAttribute")
    attr.attribute_type = "GEOMETRY"  # read a mesh attribute
    attr.attribute_name = attr_name
    attr.location = (-900, 0)

    remap = nodes.new("ShaderNodeMapRange")
    remap.inputs["From Min"].default_value = vmin
    remap.inputs["From Max"].default_value = vmax
    remap.clamp = True  # values outside vmin..vmax get the end colors
    remap.location = (-700, 0)

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-480, 0)
    fill_ramp(ramp, table)

    if shading == "FLAT":
        shader = nodes.new("ShaderNodeEmission")
        shader.inputs["Strength"].default_value = 1.0
        color_in, shader_out = shader.inputs["Color"], shader.outputs["Emission"]
    else:
        shader = nodes.new("ShaderNodeBsdfPrincipled")
        shader.inputs["Roughness"].default_value = 0.5
        color_in, shader_out = shader.inputs["Base Color"], shader.outputs["BSDF"]
    shader.location = (-180, 0)

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (150, 0)

    links.new(attr.outputs["Fac"], remap.inputs["Value"])
    links.new(remap.outputs["Result"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], color_in)
    links.new(shader_out, out.inputs["Surface"])

    # Remember what is shown: the legend reads it.
    mat["cfd_field"] = attr_name
    mat["cfd_colormap"] = cmap
    mat["cfd_min"], mat["cfd_max"] = vmin, vmax

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return mat
