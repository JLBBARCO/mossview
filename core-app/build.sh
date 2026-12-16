#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_NAME="${MOSSVIEW_OUTPUT_NAME:-MossView-Portable-Linux}"

python -m PyInstaller \
  --noconfirm \
  --clean \
  --onefile \
  --windowed \
  --paths "$SCRIPT_DIR" \
  --name "$OUTPUT_NAME" \
  --paths "$SCRIPT_DIR" \
  --add-data "$SCRIPT_DIR/assets:assets" \
  --add-data "$SCRIPT_DIR/locales:locales" \
  "$SCRIPT_DIR/gui.py"