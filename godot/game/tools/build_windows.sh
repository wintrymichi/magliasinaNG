#!/bin/bash
# The Windows program: tools/build_windows.sh <folder>. Stops when a picture, model or sound has no line in godot/CREDITS.md.
set -e
to=$(realpath -m "$1")
cd "$(dirname "$0")/.."
python3 ../../shared/assets/check.py --repo
mkdir -p "$to"
timeout 280 godot --headless --path . --export-release Windows "$to/TicinoDrive.exe" > "$to/../export.log" 2>&1
! grep -E "SCRIPT ERROR|Parse Error" "$to/../export.log"
ls -la "$to/TicinoDrive.exe"
