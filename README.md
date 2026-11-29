# CFD Render

A Blender add-on that turns CFD results into clean studio renders: import a
`.vtu` file, color it by a field, apply a studio preset, render.

![pitzDaily velocity magnitude, viridis](docs/images/pitzdaily_umag_viridis.png)

## Installation

1. Download `cfd_render-0.1.0.zip` (or build it, see [docs/testing.md](docs/testing.md)).
2. In Blender: *Edit > Preferences > Get Extensions*, drop-down arrow (top right)
   > *Install from Disk...*, pick the zip.

## Usage

1. *File > Import > CFD Result (.vtu)*. The outer surface of the mesh is imported.
   Scalar fields and 3-component vectors (shown as magnitude) are read, on points
   and on cells. Other fields (tensors, etc.) are skipped.
2. In the 3D viewport sidebar (`N`), *CFD Render* tab: pick a field, a colormap
   and a range, then click **Color by Field**.
3. Click **Studio** (camera, lights, background, color-bar legend), then `F12` to render.

## Compatibility

- Blender 4.2 LTS and later.
- Input: VTK XML unstructured grid files (`.vtu`), ASCII, binary or appended,
  optionally zlib-compressed. Legacy `.vtk`, `.vtp` and multi-piece files are not supported.
- One file per import, so one time step. Time series (`.pvd`) are not supported.
- Vectors are colored by magnitude only, not by component.
- No external dependency (no VTK install needed).

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).
