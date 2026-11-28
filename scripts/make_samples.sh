#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Runs INSIDE the OpenFOAM container (started by scripts/make_samples.ps1).
# Computes the public pitzDaily tutorial and copies internal.vtu to /out.

# 1. Load the OpenFOAM environment (solvers, $FOAM_TUTORIALS...).
#    Its bashrc returns harmless non-zero codes internally, so stop-on-error
#    ("set -e") is only switched on after it.
source /usr/lib/openfoam/openfoam*/etc/bashrc
set -e

# 2. Copy the tutorial to a work folder outside the repository.
TUTO="$FOAM_TUTORIALS/incompressible/simpleFoam/pitzDaily"
WORK=/tmp/pitzDaily
rm -rf "$WORK"
cp -r "$TUTO" "$WORK"
cd "$WORK"

# 3. Mesh -> steady solve -> convert the last time step to VTK.
echo "blockMesh..."
blockMesh > log.blockMesh 2>&1
echo "simpleFoam (about a minute)..."
simpleFoam > log.simpleFoam 2>&1
echo "foamToVTK..."
foamToVTK -latestTime > log.foamToVTK 2>&1
grep -E "^(SIMPLE solution converged|End)" log.simpleFoam || true

# 4. Copy the volume result (VTK/pitzDaily_<time>/internal.vtu) out.
VTU=$(find VTK -name internal.vtu | sort | tail -n 1)
echo "Result: $VTU ($(du -h "$VTU" | cut -f1))"
cp "$VTU" /out/internal.vtu
