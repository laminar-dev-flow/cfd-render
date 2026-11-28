# SPDX-License-Identifier: GPL-3.0-or-later
"""The "Studio" preset: one call sets up background, lights, camera and render.

Everything the preset creates lives in the "CFD Studio" collection and the
"CFD Studio World" world, so running it again replaces the previous setup
instead of stacking a second one.
"""

import bpy
from mathutils import Matrix, Vector

from .materials import _hex_to_linear_rgba

COLLECTION = "CFD Studio"
WORLD = "CFD Studio World"
ASPECT = 16 / 9
# Background gradient, sRGB hex: neutral greys, lighter at the top.
BG_TOP, BG_BOTTOM = "6a6f76", "2b2e33"

# Camera axes (right, up, towards camera) for each possible viewing axis.
# Index = axis the camera looks along (0=X, 1=Y, 2=Z).
_VIEWS = {
    0: ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
    1: ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
    2: ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
}

# Lights: name, position in camera axes (in object sizes), power factor.
_LIGHTS = (
    ("Key", (-1.2, 1.0, 1.5), 40.0),
    ("Fill", (1.5, -0.3, 1.2), 15.0),
    ("Rim", (0.3, 1.5, -1.5), 25.0),
)


def apply_studio(context, obj):
    scene = context.scene
    coll = fresh_collection(scene, COLLECTION)

    # World-space bounding box of the object.
    context.view_layer.update()
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector([min(c[i] for c in corners) for i in range(3)])
    hi = Vector([max(c[i] for c in corners) for i in range(3)])
    center, extent = (lo + hi) / 2, hi - lo
    size = max(extent) or 1.0

    # Look along the thinnest axis: face-on for a 2D case.
    axis = min(range(3), key=lambda i: extent[i])
    rotation = Matrix(_VIEWS[axis]).transposed()  # columns = camera X, Y, Z

    _add_camera(scene, coll, rotation, size)
    _add_backdrop(coll, rotation)
    frame(obj)
    for name, offset, power in _LIGHTS:
        pos = center + rotation @ Vector(offset) * size
        _add_area_light(coll, name, pos, center, size, power * size * size)
    _set_world(scene)
    _set_render(scene)


def fresh_collection(scene, name):
    """Empty (or create) a collection owned by a preset."""
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    for ob in list(coll.objects):
        data = ob.data
        bpy.data.objects.remove(ob)
        # Remove the camera/light/mesh/text data too, so nothing piles up in the file.
        if data is not None and data.users == 0:
            for store in (bpy.data.cameras, bpy.data.lights, bpy.data.meshes, bpy.data.curves):
                if data.name in store and store[data.name] == data:
                    store.remove(data)
                    break
    return coll


def frame(obj, below=0.0):
    """Fit the Studio camera and backdrop on obj plus a free space under it of
    `below` x frame height (the legend), 5 % margin on every side, centered.

    Orthographic camera = linear projection, so object extents are simple dot
    products with the camera axes. Returns (frame height, object bottom),
    both in camera space.
    """
    coll = bpy.data.collections[COLLECTION]
    cam = next(o for o in coll.objects if o.type == "CAMERA")
    right, up, back = cam.rotation_euler.to_matrix().col
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs, ys, zs = ([c.dot(axis) for c in corners] for axis in (right, up, back))
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    frame_h = max(w / 0.9 / ASPECT, h / (0.9 - below))  # content fits in 90 %
    content_mid = max(ys) - (h + below * frame_h) / 2  # middle of object + legend
    aim = right * (max(xs) + min(xs)) / 2 + up * content_mid + back * (max(zs) + min(zs)) / 2
    size = cam.data.clip_end / 10  # object size, stored by _add_camera

    cam.location = aim + back * 2.0 * size
    cam.data.ortho_scale = frame_h * ASPECT  # = frame width (wider side of 16:9)
    backdrop = coll.objects["CFD Backdrop"]
    backdrop.location = aim - back * 0.5 * size
    backdrop.scale = (cam.data.ortho_scale * 1.05,) * 2 + (1,)
    return frame_h, min(ys) - content_mid


def _add_camera(scene, coll, rotation, size):
    cam_data = bpy.data.cameras.new("CFD Camera")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.01 * size
    cam_data.clip_end = 10.0 * size
    cam = bpy.data.objects.new("CFD Camera", cam_data)
    cam.rotation_euler = rotation.to_euler()
    coll.objects.link(cam)
    scene.camera = cam
    return cam


def _add_area_light(coll, name, pos, target, size, power):
    data = bpy.data.lights.new(f"CFD {name}", type="AREA")
    data.size = size  # large light = soft shadows
    data.energy = power
    light = bpy.data.objects.new(f"CFD {name}", data)
    light.location = pos
    # Point the light (its -Z axis) at the object center.
    light.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(light)


def _add_backdrop(coll, rotation):
    """Plane behind the object, filling the frame, with a vertical grey
    gradient. Emission: lights do not change it. (A world gradient does not
    work here: with an orthographic camera all rays share one direction.)
    Unit-wide 16:9 plane: frame() places and scales it."""
    w, h = 0.5, 0.5 / ASPECT
    mesh = bpy.data.meshes.new("CFD Backdrop")
    mesh.from_pydata([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [], [(0, 1, 2, 3)])
    plane = bpy.data.objects.new("CFD Backdrop", mesh)
    plane.rotation_euler = rotation.to_euler()  # same axes as the camera
    plane.visible_shadow = False  # do not block the rim light
    coll.objects.link(plane)

    mat = bpy.data.materials.get("CFD Backdrop") or bpy.data.materials.new("CFD Backdrop")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    coords = nodes.new("ShaderNodeTexCoord")  # "Generated": 0..1 across the plane
    split = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = _hex_to_linear_rgba(BG_BOTTOM)
    ramp.color_ramp.elements[1].color = _hex_to_linear_rgba(BG_TOP)
    emit = nodes.new("ShaderNodeEmission")
    out = nodes.new("ShaderNodeOutputMaterial")
    for i, n in enumerate((coords, split, ramp, emit, out)):
        n.location = (-1000 + 250 * i, 0)
    links.new(coords.outputs["Generated"], split.inputs["Vector"])
    links.new(split.outputs["Y"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], emit.inputs["Color"])
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mesh.materials.append(mat)


def _set_world(scene):
    """Dim neutral ambient light, so the environment does not tint the mesh."""
    world = bpy.data.worlds.get(WORLD) or bpy.data.worlds.new(WORLD)
    world.use_nodes = True
    nodes = world.node_tree.nodes
    nodes.clear()
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    bg.inputs["Strength"].default_value = 0.05
    out = nodes.new("ShaderNodeOutputWorld")
    out.location = (300, 0)
    world.node_tree.links.new(bg.outputs["Background"], out.inputs["Surface"])
    scene.world = world


def _set_render(scene):
    # Eevee's identifier changed between Blender 4.2 and 5.x: try both.
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    # "Standard" keeps colormap colors exact (AgX/Filmic shift them).
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
