# SPDX-License-Identifier: GPL-3.0-or-later
# Build real OpenFOAM results for testing and the docs, from public tutorials:
#   pitzDaily (simpleFoam), elbow (icoFoam), damBreak (interFoam, t = 0.3 s).
#
# Runs everything inside the official ESI/OpenCFD Docker image (no OpenFOAM
# install needed on Windows). Each case is computed in the container's own
# temporary folder (outside the repository, deleted when the container stops);
# only the final internal.vtu is copied to samples/<case>/ (ignored by git).
# The OpenFOAM steps themselves are in scripts/make_samples.sh.
#
# Requirements: Docker Desktop running.
# Usage (from the repository root, in PowerShell):
#   .\scripts\make_samples.ps1                 # all cases
#   .\scripts\make_samples.ps1 elbow damBreak  # only these
# Safe to run again: it recomputes the cases and overwrites the output files.

# Note: no $ErrorActionPreference = "Stop" here. In Windows PowerShell 5.1 it
# turns any message docker prints on stderr (even "pulling image...") into a
# fatal error. We check docker's exit code ($LASTEXITCODE) instead.

$Cases = if ($args.Count) { $args } else { @("pitzDaily", "elbow", "damBreak") }

$Image   = "opencfd/openfoam-default:2512"   # ESI OpenFOAM v2512, ~480 MB
$Scripts = $PSScriptRoot
$Out     = Join-Path (Split-Path -Parent $Scripts) "samples"
New-Item -ItemType Directory -Force $Out | Out-Null

# Download the image if needed (first run only).
docker pull --quiet $Image
if ($LASTEXITCODE -ne 0) { throw "docker pull failed: is Docker Desktop running?" }

foreach ($Case in $Cases) {
    # Mount scripts/ read-only as /scripts and samples/ as /out, then run the
    # bash part. Passing a file (not an inline string) avoids PowerShell 5.1
    # mangling the quotes of the bash code.
    docker run --rm -v "${Scripts}:/scripts:ro" -v "${Out}:/out" `
        --entrypoint bash $Image /scripts/make_samples.sh $Case
    if ($LASTEXITCODE -ne 0) { throw "OpenFOAM run failed for $Case (exit code $LASTEXITCODE)" }
    Write-Host "Done: $Out\$Case\internal.vtu"
}
Write-Host "Check with: python tests/vtu_info.py samples/<case>/internal.vtu"
