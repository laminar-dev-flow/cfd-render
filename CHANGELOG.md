# Changelog

## 0.1.0

First release.

- Import of VTK XML unstructured grids (`.vtu`) from *File > Import*: ASCII,
  inline binary and appended data (raw or base64), optional zlib compression,
  UInt32/UInt64 headers, little or big endian.
- Cell types: tetrahedron, hexahedron, wedge, pyramid, polyhedron, plus
  triangle, quad and polygon surfaces.
- Only the outer surface is built, with point and cell fields kept as mesh
  attributes; vectors also get a `<name>_magnitude` field.
- Color by field with perceptually uniform colormaps: viridis, cividis
  (colorblind-friendly) and coolwarm (diverging, for signed fields).
- Auto Range, symmetric around zero for a diverging colormap on a signed field.
- Flat (emission) or Lit shading, chosen automatically for 2D or 3D cases.
- Studio preset: neutral gradient background, soft 3-point lighting,
  orthographic camera framed on the object, Eevee at 1920x1080.
- Color-bar legend in the render (title, units, ticks, digits), kept in sync
  with the colormap and range.
- Clean error messages when a file cannot be imported.
