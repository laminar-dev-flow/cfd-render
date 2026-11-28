# SPDX-License-Identifier: GPL-3.0-or-later
"""Minimal reader for VTK XML UnstructuredGrid files (.vtu).

Only depends on the Python standard library and numpy (both ship with
Blender), so there is nothing to install. This module does NOT import bpy:
it can be tested with plain Python (see tests/).

Supported:
  - DataArray format="ascii", "binary" (inline base64) and "appended"
    (AppendedData encoding "raw" or "base64")
  - optional zlib compression (compressor="vtkZLibDataCompressor")
  - header_type UInt32 / UInt64, little or big endian
  - cell types: tetra, hexahedron, wedge, pyramid, polyhedron (VTK <= 9.3
    "faces"/"faceoffsets" layout), plus triangle / quad / polygon surfaces

Not supported: legacy ASCII/binary .vtk files, other compressors
(LZ4, LZMA), several <Piece> elements, higher-order cells.
"""

import base64
import math
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass, field

import numpy as np

# VTK type names -> numpy dtypes (byte order added later).
_DTYPES = {
    "Int8": "i1", "UInt8": "u1", "Int16": "i2", "UInt16": "u2",
    "Int32": "i4", "UInt32": "u4", "Int64": "i8", "UInt64": "u8",
    "Float32": "f4", "Float64": "f8",
}

# Faces of each 3D cell type, as local point indices, in VTK's ordering.
# A face that belongs to only one cell is on the outer skin of the mesh.
_CELL_FACES = {
    10: [(0, 1, 3), (1, 2, 3), (2, 0, 3), (0, 2, 1)],  # VTK_TETRA
    12: [(0, 4, 7, 3), (1, 2, 6, 5), (0, 1, 5, 4),       # VTK_HEXAHEDRON
         (3, 7, 6, 2), (0, 3, 2, 1), (4, 5, 6, 7)],
    13: [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1),              # VTK_WEDGE
         (1, 4, 5, 2), (2, 5, 3, 0)],
    14: [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4),              # VTK_PYRAMID
         (2, 3, 4), (3, 0, 4)],
}
_CELL_NPTS = {10: 4, 12: 8, 13: 6, 14: 5}
_SURFACE_TYPES = {5, 7, 9}  # VTK_TRIANGLE, VTK_POLYGON, VTK_QUAD
_POLYHEDRON = 42


class VTUError(Exception):
    """Raised for files this reader cannot handle (message is user-facing)."""


@dataclass
class VTUData:
    """Raw content of a .vtu file."""
    points: np.ndarray               # (n_points, 3) float
    connectivity: np.ndarray         # flat point ids of all cells
    offsets: np.ndarray              # end offset of each cell in connectivity
    types: np.ndarray                # VTK cell type of each cell
    point_data: dict = field(default_factory=dict)  # name -> (n_points,) or (n_points, k)
    cell_data: dict = field(default_factory=dict)   # name -> (n_cells,) or (n_cells, k)
    faces: np.ndarray = None         # polyhedron face stream (optional)
    faceoffsets: np.ndarray = None   # polyhedron offsets (optional)


@dataclass
class Surface:
    """Outer skin of the mesh, ready to become a Blender mesh."""
    vertices: np.ndarray             # (n_verts, 3) float
    faces: list                      # list of lists of vertex indices
    face_cells: np.ndarray           # index of the source cell of each face
    point_data: dict                 # name -> values per vertex
    cell_data: dict                  # name -> values per face


# ---------------------------------------------------------------------------
# Reading the file
# ---------------------------------------------------------------------------

def read_vtu(path):
    """Read a .vtu file and return a VTUData."""
    with open(path, "rb") as f:
        content = f.read()

    if not content.lstrip().startswith(b"<"):
        raise VTUError("Not a VTU file (VTK XML format). Only .vtu files are supported.")

    # Appended raw data is binary and would break the XML parser, so we cut
    # it out before parsing and keep it aside.
    appended = None
    start = content.find(b"<AppendedData")
    if start != -1:
        underscore = content.index(b"_", content.index(b">", start)) + 1
        end = content.rindex(b"</AppendedData>")
        appended = content[underscore:end]
        content = content[:underscore - 1] + content[end:]

    root = ET.fromstring(content)
    if root.get("type") != "UnstructuredGrid":
        raise VTUError(f"Unsupported VTK dataset type: {root.get('type')} "
                       "(only UnstructuredGrid .vtu files are supported).")

    ctx = {
        "byte_order": "<" if root.get("byte_order", "LittleEndian") == "LittleEndian" else ">",
        "header": _DTYPES[root.get("header_type", "UInt32")],
        "compressed": root.get("compressor") is not None,
        "appended": appended,
    }
    if ctx["compressed"] and root.get("compressor") != "vtkZLibDataCompressor":
        raise VTUError(f"Unsupported compressor: {root.get('compressor')}")
    appended_node = root.find("AppendedData")
    if appended_node is not None:
        ctx["appended_encoding"] = appended_node.get("encoding", "raw")

    pieces = root.findall("UnstructuredGrid/Piece")
    if len(pieces) != 1:
        raise VTUError(f"Expected 1 <Piece>, found {len(pieces)}.")
    piece = pieces[0]

    points = _read_array(piece.find("Points/DataArray"), ctx).reshape(-1, 3)
    cells = {a.get("Name"): _read_array(a, ctx) for a in piece.findall("Cells/DataArray")}

    data = VTUData(
        points=points.astype(np.float64),
        connectivity=cells["connectivity"].astype(np.int64),
        offsets=cells["offsets"].astype(np.int64),
        types=cells["types"].astype(np.int64),
        faces=cells.get("faces"),
        faceoffsets=cells.get("faceoffsets"),
    )
    for section, target in (("PointData", data.point_data), ("CellData", data.cell_data)):
        for arr in piece.findall(f"{section}/DataArray"):
            values = _read_array(arr, ctx)
            ncomp = int(arr.get("NumberOfComponents", "1"))
            target[arr.get("Name")] = values if ncomp == 1 else values.reshape(-1, ncomp)
    return data


def _read_array(node, ctx):
    """Decode one <DataArray> into a flat numpy array."""
    dtype = np.dtype(ctx["byte_order"] + _DTYPES[node.get("type")])
    fmt = node.get("format", "ascii")

    if fmt == "ascii":
        return np.array((node.text or "").split(), dtype=dtype)

    if fmt == "binary":  # inline base64
        raw = _decode_base64(node.text.strip(), ctx)
    elif fmt == "appended":
        offset = int(node.get("offset"))
        if ctx.get("appended_encoding") == "base64":
            raw = _decode_base64(ctx["appended"][offset:].decode("ascii").strip(), ctx)
        else:
            raw = _decode_raw(ctx["appended"][offset:], ctx)
    else:
        raise VTUError(f"Unknown DataArray format: {fmt}")
    return np.frombuffer(raw, dtype=dtype)


def _header_dtype(ctx):
    return np.dtype(ctx["byte_order"] + ctx["header"])


def _decode_raw(buf, ctx):
    """Binary block: header (sizes) followed by the data bytes."""
    hd = _header_dtype(ctx)
    h = hd.itemsize
    if not ctx["compressed"]:
        size = int(np.frombuffer(buf[:h], hd)[0])
        return buf[h:h + size]
    nblocks = int(np.frombuffer(buf[:h], hd)[0])
    header = np.frombuffer(buf[:(3 + nblocks) * h], hd)
    data = buf[(3 + nblocks) * h:]
    return _inflate(data, header[3:])


def _decode_base64(text, ctx):
    """Base64 block. Writers either encode header and data together (one
    stream, e.g. OpenFOAM) or separately (VTK/ParaView). We detect which one
    by looking for '=' padding right after the header."""
    hd = _header_dtype(ctx)
    h = hd.itemsize

    def chars(nbytes):  # base64 length of nbytes
        return 4 * math.ceil(nbytes / 3)

    first = int(np.frombuffer(base64.b64decode(text[:chars(h)])[:h], hd)[0])

    if not ctx["compressed"]:
        size = first
        if text[chars(h) - 1] == "=":  # header encoded on its own
            return base64.b64decode(text[chars(h):chars(h) + chars(size)])[:size]
        return base64.b64decode(text[:chars(h + size)])[h:h + size]

    # Compressed: header = [nblocks, block_size, last_block_size, sizes...]
    nblocks = first
    hlen = (3 + nblocks) * h
    header = np.frombuffer(base64.b64decode(text[:chars(hlen)])[:hlen], hd)
    csizes = header[3:]
    start = chars(hlen)
    data = base64.b64decode(text[start:start + chars(int(csizes.sum()))])
    return _inflate(data, csizes)


def _inflate(data, compressed_sizes):
    """Decompress consecutive zlib blocks."""
    out, pos = [], 0
    for size in compressed_sizes:
        size = int(size)
        out.append(zlib.decompress(data[pos:pos + size]))
        pos += size
    return b"".join(out)


# ---------------------------------------------------------------------------
# Extracting the outer surface ("skin")
# ---------------------------------------------------------------------------

def extract_surface(data):
    """Keep only faces that belong to a single cell (the mesh boundary).

    Faces are grouped by number of points so that numpy can compare them in
    bulk: a face is identified by its sorted point ids, and np.unique counts
    how many cells share it.
    """
    starts = np.concatenate(([0], data.offsets[:-1]))
    by_size = {}   # n_points -> (list of face arrays, list of owner arrays)

    def add(faces, owners):
        k = faces.shape[1]
        lists = by_size.setdefault(k, ([], []))
        lists[0].append(faces)
        lists[1].append(owners)

    # Fixed-size 3D cells: vectorized per type.
    for ctype, templates in _CELL_FACES.items():
        idx = np.nonzero(data.types == ctype)[0]
        if idx.size == 0:
            continue
        npts = _CELL_NPTS[ctype]
        cell_pts = data.connectivity[starts[idx, None] + np.arange(npts)]
        for tpl in templates:
            add(cell_pts[:, tpl], idx)

    # Polyhedra: variable faces, parsed in Python (rare in OpenFOAM exports,
    # which decompose polyhedra by default).
    poly = np.nonzero(data.types == _POLYHEDRON)[0]
    if poly.size:
        if data.faces is None:
            raise VTUError("Polyhedral cells without 'faces' array (VTK 9.4+ layout) "
                           "are not supported yet.")
        stream, ends = data.faces.astype(np.int64), data.faceoffsets.astype(np.int64)
        prev_end = 0
        for c in range(len(data.types)):
            if ends[c] < 0:
                continue
            if data.types[c] == _POLYHEDRON:
                pos, nfaces = prev_end + 1, stream[prev_end]
                for _ in range(nfaces):
                    n = stream[pos]
                    add(stream[pos + 1:pos + 1 + n][None, :], np.array([c]))
                    pos += 1 + n
            prev_end = ends[c]

    # Keep faces seen exactly once.
    skin_faces, skin_owners = [], []
    for k, (face_list, owner_list) in by_size.items():
        faces = np.concatenate(face_list)
        owners = np.concatenate(owner_list)
        _, inverse, counts = np.unique(np.sort(faces, axis=1), axis=0,
                                       return_inverse=True, return_counts=True)
        once = counts[inverse.reshape(-1)] == 1
        skin_faces.extend(faces[once].tolist())
        skin_owners.append(owners[once])

    # Cells that are already surface elements are kept as they are.
    for c in np.nonzero(np.isin(data.types, list(_SURFACE_TYPES)))[0]:
        skin_faces.append(data.connectivity[starts[c]:data.offsets[c]].tolist())
        skin_owners.append(np.array([c]))

    if not skin_faces:
        raise VTUError("No surface found (no supported cell types in file).")
    face_cells = np.concatenate(skin_owners)

    # Drop points that are not on the skin and renumber the rest 0..n-1.
    used = np.unique(np.concatenate([np.asarray(f) for f in skin_faces]))
    remap = np.full(len(data.points), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    faces = [remap[f].tolist() for f in skin_faces]

    return Surface(
        vertices=data.points[used],
        faces=faces,
        face_cells=face_cells,
        point_data={name: v[used] for name, v in data.point_data.items()},
        cell_data={name: v[face_cells] for name, v in data.cell_data.items()},
    )
