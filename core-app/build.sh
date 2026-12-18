#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_NAME="${MOSSVIEW_OUTPUT_NAME:-MossView-Portable-Linux}"
BUILD_INFO="$(mktemp)"
trap 'rm -f "$BUILD_INFO"' EXIT

MOSSVIEW_BUILD_INFO="$BUILD_INFO" python -c 'import json, os; from pathlib import Path; Path(os.environ["MOSSVIEW_BUILD_INFO"]).write_text(json.dumps({"version": os.getenv("MOSSVIEW_VERSION", "2.0.3"), "beta": os.getenv("MOSSVIEW_CHANNEL") == "beta"}), encoding="utf-8")'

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
  --add-data "$BUILD_INFO:." \
  "$SCRIPT_DIR/gui.py"
