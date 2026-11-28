# SPDX-License-Identifier: GPL-3.0-or-later
"""Turn a .vtu file into a Blender mesh object with one attribute per field."""

import os

import bpy
import numpy as np

from . import vtu_reader

# Custom property (on the mesh) listing the scalar attributes we created.
# The panel reads it to fill the field drop-down.
FIELDS_PROP = "cfd_render_fields"


def import_vtu(path, context):
    data = vtu_reader.read_vtu(path)
    surface = vtu_reader.extract_surface(data)

    name = os.path.splitext(os.path.basename(path))[0]
    mesh = bpy.data.meshes.new(name)
    # from_pydata is the simplest way to build a mesh from vertex/face lists.
    mesh.from_pydata(surface.vertices.tolist(), [], surface.faces)
    mesh.update()

    scalar_fields = []
    # Point data lives on vertices (smooth colors), cell data on faces
    # (one flat color per cell). If a name exists in both, keep the point
    # version under the plain name and suffix the cell one.
    for values, domain, suffix in ((surface.point_data, "POINT", ""),
                                   (surface.cell_data, "FACE", "_cell")):
        for field_name, arr in values.items():
            attr_name = field_name
            if attr_name in mesh.attributes:
                attr_name += suffix or "_point"
            scalar_fields += _add_field(mesh, attr_name, arr, domain)

    mesh[FIELDS_PROP] = scalar_fields

    obj = bpy.data.objects.new(name, mesh)
    context.collection.objects.link(obj)
    for other in context.selected_objects:
        other.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    return obj


def is_quasi_2d(obj):
    """True if the thinnest side of the object is < 1 % of its longest side
    (e.g. a 2D OpenFOAM case, one cell thick)."""
    dims = sorted(obj.dimensions)
    return dims[0] < 0.01 * dims[2]


def _add_field(mesh, name, arr, domain):
    """Store one field as mesh attribute(s). Returns names usable for coloring.

    - scalar (1 value)  -> FLOAT attribute
    - vector (3 values) -> FLOAT_VECTOR attribute + "<name>_magnitude" FLOAT
    - other sizes (tensors...) are skipped for now
    """
    arr = np.asarray(arr, dtype=np.float32)
    if arr.ndim == 1:
        _set_attr(mesh, name, "FLOAT", domain, "value", arr)
        return [name]
    if arr.shape[1] == 3:
        _set_attr(mesh, name, "FLOAT_VECTOR", domain, "vector", arr)
        mag_name = f"{name}_magnitude"
        _set_attr(mesh, mag_name, "FLOAT", domain, "value", np.linalg.norm(arr, axis=1))
        return [mag_name]
    print(f"[cfd_render] skipping field '{name}' with {arr.shape[1]} components")
    return []


def _set_attr(mesh, name, type_, domain, key, arr):
    attr = mesh.attributes.new(name=name, type=type_, domain=domain)
    # foreach_set copies a whole flat array at once: much faster than a loop.
    attr.data.foreach_set(key, np.ascontiguousarray(arr, dtype=np.float32).ravel())
