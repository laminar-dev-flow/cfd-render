# SPDX-License-Identifier: GPL-3.0-or-later
# Build a real OpenFOAM result for testing: the public pitzDaily tutorial.
#
# Runs everything inside the official ESI/OpenCFD Docker image (no OpenFOAM
# install needed on Windows). The case is computed in the container's own
# temporary folder (outside the repository, deleted when the container stops);
# only the final internal.vtu is copied to samples/pitzDaily/ (ignored by git).
# The OpenFOAM steps themselves are in scripts/make_samples.sh.
#
# Requirements: Docker Desktop running.
# Usage (from the repository root, in PowerShell):
#   .\scripts\make_samples.ps1
# Safe to run again: it recomputes the case and overwrites the output file.

# Note: no $ErrorActionPreference = "Stop" here. In Windows PowerShell 5.1 it
# turns any message docker prints on stderr (even "pulling image...") into a
# fatal error. We check docker's exit code ($LASTEXITCODE) instead.

$Image   = "opencfd/openfoam-default:2512"   # ESI OpenFOAM v2512, ~480 MB
$Scripts = $PSScriptRoot
$Out     = Join-Path (Split-Path -Parent $Scripts) "samples\pitzDaily"
New-Item -ItemType Directory -Force $Out | Out-Null

# Download the image if needed (first run only).
docker pull --quiet $Image
if ($LASTEXITCODE -ne 0) { throw "docker pull failed: is Docker Desktop running?" }

# Mount scripts/ read-only as /scripts and samples/pitzDaily as /out, then run
# the bash part. Passing a file (not an inline string) avoids PowerShell 5.1
# mangling the quotes of the bash code.
docker run --rm -v "${Scripts}:/scripts:ro" -v "${Out}:/out" `
    --entrypoint bash $Image /scripts/make_samples.sh
if ($LASTEXITCODE -ne 0) { throw "OpenFOAM run failed (exit code $LASTEXITCODE)" }

Write-Host "Done: $Out\internal.vtu"
Write-Host "Check it with: python tests/vtu_info.py samples/pitzDaily/internal.vtu"
