#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Runs INSIDE the OpenFOAM container (started by scripts/make_samples.ps1).
# Computes one public OpenFOAM tutorial and copies its internal.vtu to
# /out/<case>/internal.vtu.
#
# Usage: make_samples.sh pitzDaily|elbow|damBreak [REFINE]
#   REFINE (default 1): multiply the blockMesh cell counts in x and y (z unchanged);
#   the result then goes to /out/<case>_x<REFINE>/ instead.

# 1. Load the OpenFOAM environment (solvers, $FOAM_TUTORIALS...).
#    Its bashrc returns harmless non-zero codes internally, so stop-on-error
#    ("set -e") is only switched on after it.
source /usr/lib/openfoam/openfoam*/etc/bashrc
set -e

# 2. Which tutorial, and which time step to export.
CASE="$1"
case "$CASE" in
    pitzDaily) TUTO=incompressible/simpleFoam/pitzDaily; TIME=(-latestTime) ;;
    elbow)     TUTO=incompressible/icoFoam/elbow;        TIME=(-latestTime) ;;
    # 0.3 s: the water has hit the obstacle and a jet curls over towards the right wall.
    damBreak)  TUTO=multiphase/interFoam/laminar/damBreak/damBreak; TIME=(-time 0.3) ;;
    *) echo "unknown case '$CASE' (pitzDaily, elbow or damBreak)"; exit 1 ;;
esac

# 3. Copy the tutorial to a work folder outside the repository.
WORK="/tmp/$CASE"
rm -rf "$WORK"
cp -r "$FOAM_TUTORIALS/$TUTO" "$WORK"
cd "$WORK"

REFINE="${2:-1}"
OUT="/out/$CASE"
if [ "$REFINE" != 1 ]; then
    # "hex (...) (nx ny nz)" -> "hex (...) (nx*R ny*R nz)" in every block.
    R="$REFINE" perl -pi -e 's/^(\s*hex\s*\([^)]*\)\s*\()(\d+)\s+(\d+)/$1.($2*$ENV{R})." ".($3*$ENV{R})/e' system/blockMeshDict
    grep -E "^\s*hex" system/blockMeshDict || { echo "$CASE: no blockMesh blocks to refine"; exit 1; }
    OUT="/out/${CASE}_x$REFINE"
fi

# 4. Solve. Tutorials that ship an Allrun (elbow, damBreak) use it as is;
#    pitzDaily has none: mesh + steady solve.
echo "$CASE: solving (a few minutes at most)..."
if [ -x Allrun ]; then
    ./Allrun > log.Allrun 2>&1
else
    blockMesh > log.blockMesh 2>&1
    simpleFoam > log.simpleFoam 2>&1
fi
# Every solver log must end with "End", otherwise the run failed.
SOLVER_LOG=$(ls log.simpleFoam log.icoFoam log.interFoam 2>/dev/null || true)  # only one exists
grep -q "^End" "$SOLVER_LOG" || { echo "solver failed, see $SOLVER_LOG"; tail -20 "$SOLVER_LOG"; exit 1; }

# 5. Convert the chosen time step to VTK and copy the volume result out.
echo "$CASE: foamToVTK ${TIME[*]}..."
foamToVTK "${TIME[@]}" > log.foamToVTK 2>&1
VTU=$(find VTK -name internal.vtu | sort | tail -n 1)
echo "Result: $VTU ($(du -h "$VTU" | cut -f1))"
mkdir -p "$OUT"
cp "$VTU" "$OUT/internal.vtu"
