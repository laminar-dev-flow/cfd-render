# Testing CFD Render on Windows

## 1. Get a test file from the OpenFOAM pitzDaily tutorial

The reader expects **XML `.vtu`** files. The `foamToVTK` from the
**openfoam.com (ESI) distribution** (`openfoam2xxx`) writes them by default.
The `foamToVTK` from the openfoam.org distribution writes legacy `.vtk` files,
which are not supported.

### Option A (recommended): Docker, one command

With Docker Desktop running, from the repository root:

```powershell
.\scripts\make_samples.ps1
```

It pulls the official ESI image `opencfd/openfoam-default:2512` (~480 MB, first
run only), runs blockMesh, simpleFoam and foamToVTK on the pitzDaily tutorial in
a temporary folder inside the container, and writes
`samples/pitzDaily/internal.vtu` (ignored by git). Run it again any time: it
recomputes and overwrites the file. The same command also builds
`samples/elbow/` (icoFoam, last time step) and `samples/damBreak/` (interFoam,
t = 0.3 s), used for the images in `docs/images/` (rendered with
`scripts/render_showcase.py`); `.\scripts\make_samples.ps1 elbow` runs one case
only. The damBreak image uses a 2x finer mesh:
`.\scripts\make_samples.ps1 -Refine 2 damBreak` (writes `samples/damBreak_x2/`).
Check the result without opening it:

```powershell
python tests/vtu_info.py samples/pitzDaily/internal.vtu
```

### Option B: WSL2 + Ubuntu

```bash
# In an Ubuntu (WSL2) terminal, once:
curl https://dl.openfoam.com/add-debian-repo.sh | sudo bash
sudo apt-get install openfoam2406-default        # or the latest openfoam2xxx

# Each session:
openfoam2406                                     # opens a shell with OpenFOAM loaded
mkdir -p ~/run && cp -r $FOAM_TUTORIALS/incompressible/simpleFoam/pitzDaily ~/run/
cd ~/run/pitzDaily
blockMesh                                        # build the mesh
simpleFoam                                       # solve (a few minutes at most)
foamToVTK -latestTime                            # convert the last time step to VTK
```

`foamToVTK` creates `VTK/pitzDaily_<time>/internal.vtu` (the volume mesh with
all fields) and `boundary/*.vtp` files (patches, not supported). Copy the
volume file to the project:

```bash
# <repo> = the repository folder as seen from WSL (/mnt/<drive>/...)
mkdir -p <repo>/samples/pitzDaily
cp VTK/pitzDaily_*/internal.vtu <repo>/samples/pitzDaily/
```

pitzDaily is a 2D case (one cell thick), so the imported "skin" shows the
front/back faces with the flow fields. The model is about 0.3 m long: press
numpad `.` in Blender to zoom on it.

## 2. Run the tests

```powershell
python -m unittest discover tests
& "<path-to-blender>\blender.exe" -b --factory-startup --python tests/blender_smoke.py -- samples/tiny/box_hex.vtu out.png
```

The first command tests the reader without Blender. The second imports a file
in a background Blender, colors it and renders `out.png`.

To test a specific Blender version, call its own `blender.exe` (any installed
or portable copy works). The minimum version, 4.2 LTS, as a portable zip from
https://download.blender.org/release/Blender4.2/ extracted to `<path-to-blender-4.2>`:

```powershell
& "<path-to-blender-4.2>\blender.exe" -b --factory-startup --python tests/blender_smoke.py -- samples/tiny/box_hex.vtu
```

Run it with the minimum version and with the current one before a release;
both must end with `SMOKE OK`.

## 3. Install the extension in Blender

### Option A: install the zip (what users will do)

```powershell
cd cfd_render
& "<path-to-blender>\blender.exe" --command extension build --output-dir ..
```

In Blender: *Edit > Preferences > Get Extensions*, click the drop-down arrow
(top right) > *Install from Disk...* and pick `cfd_render-0.1.0.zip`.

### Option B: link the source folder (for development)

Edits in `cfd_render/` are picked up after restarting Blender, without
rebuilding a zip. In PowerShell (no admin rights needed for a junction):

```powershell
New-Item -ItemType Junction -Path "$env:APPDATA\Blender Foundation\Blender\5.3\extensions\user_default\cfd_render" -Target "<repo>\cfd_render"
```

Then enable *CFD Render* in *Edit > Preferences > Add-ons*.

## 4. Use it

1. *File > Import > CFD Result (.vtu)*, pick the file.
2. In the 3D viewport, press `N` and open the **CFD Render** tab.
3. Choose a field (vectors appear as `<name>_magnitude`), a colormap (coolwarm for signed
   fields such as pressure), adjust Min/Max or click **Auto Range**, pick Flat or Lit shading,
   then click **Color by Field**.
4. Click **Studio** for camera, lights, background and 1920x1080 Eevee settings, then F12 to render.
   The **Legend** box (title, units, ticks, digits) draws a color bar under the object;
   it needs the Studio camera. Switch the viewport to *Material Preview* or *Rendered* (`Z` key) to see the colors.
