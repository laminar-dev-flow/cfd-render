# SPDX-License-Identifier: GPL-3.0-or-later
"""Tiny .vtu writer used only to create test files in every encoding.

Run directly to (re)create samples/tiny/box_hex.vtu:
    python tests/vtu_writer.py
"""

import base64
import os
import zlib

import numpy as np


def box_grid(nx=3, ny=2, nz=1):
    """A block of nx*ny*nz hexahedra of size 1, with a few fields."""
    xs, ys, zs = np.meshgrid(np.arange(nx + 1), np.arange(ny + 1), np.arange(nz + 1),
                             indexing="ij")
    points = np.stack([xs.ravel(), ys.ravel(), zs.ravel()], axis=1).astype(np.float32)

    def pid(i, j, k):
        return (i * (ny + 1) + j) * (nz + 1) + k

    cells = []
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                cells.append([pid(i, j, k), pid(i + 1, j, k), pid(i + 1, j + 1, k), pid(i, j + 1, k),
                              pid(i, j, k + 1), pid(i + 1, j, k + 1), pid(i + 1, j + 1, k + 1),
                              pid(i, j + 1, k + 1)])
    conn = np.array(cells, dtype=np.int32).ravel()
    n = len(cells)
    return {
        "points": points,
        "connectivity": conn,
        "offsets": np.arange(1, n + 1, dtype=np.int32) * 8,
        "types": np.full(n, 12, dtype=np.uint8),
        "point_data": {"p": points[:, 0].copy(), "U": points.copy()},
        "cell_data": {"nut": np.arange(n, dtype=np.float64)},
    }


_VTK_TYPES = {"float32": "Float32", "float64": "Float64", "int32": "Int32", "uint8": "UInt8"}


def write_vtu(path, g, mode="ascii", header="UInt32"):
    """mode: ascii | b64_joint | b64_separate | b64_zlib | raw | raw_zlib | appended_b64"""
    hdt = np.dtype("<u4" if header == "UInt32" else "<u8")
    compressed = mode.endswith("zlib")
    appended = bytearray()

    def block(arr):
        """Header + data bytes (header and data returned separately)."""
        data = np.ascontiguousarray(arr).astype(arr.dtype.newbyteorder("<")).tobytes()
        if not compressed:
            return np.array([len(data)], hdt).tobytes(), data
        c = zlib.compress(data)
        return np.array([1, len(data), len(data), len(c)], hdt).tobytes(), c

    def data_array(name, arr, ncomp=1):
        attrs = f'type="{_VTK_TYPES[str(arr.dtype)]}" Name="{name}" NumberOfComponents="{ncomp}"'
        if mode == "ascii":
            body = " ".join(str(v) for v in np.ravel(arr))
            return f'<DataArray {attrs} format="ascii">{body}</DataArray>\n'
        head, data = block(arr)
        if mode == "b64_joint":
            body = base64.b64encode(head + data).decode()
        elif mode in ("b64_separate", "b64_zlib"):
            body = base64.b64encode(head).decode() + base64.b64encode(data).decode()
        else:  # appended
            offset = len(appended)
            if mode == "appended_b64":
                appended.extend((base64.b64encode(head) + base64.b64encode(data)))
            else:
                appended.extend(head + data)
            return f'<DataArray {attrs} format="appended" offset="{offset}"/>\n'
        return f'<DataArray {attrs} format="binary">{body}</DataArray>\n'

    n_pts, n_cells = len(g["points"]), len(g["types"])
    xml = []
    comp = ' compressor="vtkZLibDataCompressor"' if compressed else ""
    xml.append(f'<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="1.0" '
               f'byte_order="LittleEndian" header_type="{header}"{comp}>\n<UnstructuredGrid>\n'
               f'<Piece NumberOfPoints="{n_pts}" NumberOfCells="{n_cells}">\n')
    xml.append("<PointData>\n")
    for name, arr in g["point_data"].items():
        xml.append(data_array(name, arr, 1 if arr.ndim == 1 else arr.shape[1]))
    xml.append("</PointData>\n<CellData>\n")
    for name, arr in g["cell_data"].items():
        xml.append(data_array(name, arr))
    xml.append("</CellData>\n<Points>\n")
    xml.append(data_array("Points", g["points"], 3))
    xml.append("</Points>\n<Cells>\n")
    for name in ("connectivity", "offsets", "types"):
        xml.append(data_array(name, g[name]))
    xml.append("</Cells>\n</Piece>\n</UnstructuredGrid>\n")

    out = "".join(xml).encode()
    if mode in ("raw", "raw_zlib", "appended_b64"):
        enc = "base64" if mode == "appended_b64" else "raw"
        out += f'<AppendedData encoding="{enc}">\n_'.encode() + bytes(appended) + b"\n</AppendedData>\n"
    out += b"</VTKFile>\n"
    with open(path, "wb") as f:
        f.write(out)


if __name__ == "__main__":
    root = os.path.join(os.path.dirname(__file__), "..", "samples", "tiny")
    os.makedirs(root, exist_ok=True)
    target = os.path.join(root, "box_hex.vtu")
    write_vtu(target, box_grid(), mode="b64_joint", header="UInt64")
    print("wrote", os.path.abspath(target))
