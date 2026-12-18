#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_NAME="${MOSSVIEW_OUTPUT_NAME:-MossView-Portable-Linux}"
BUILD_INFO="$(mktemp)"
trap 'rm -f "$BUILD_INFO"' EXIT

MOSSVIEW_BUILD_INFO="$BUILD_INFO" MOSSVIEW_VERSION_FILE="$SCRIPT_DIR/../version.txt" python -c 'import json, os; from pathlib import Path; key = "pre-release=" if os.getenv("MOSSVIEW_CHANNEL") == "beta" else "release="; version = os.getenv("MOSSVIEW_VERSION") or next(line.split("=", 1)[1].strip() for line in Path(os.environ["MOSSVIEW_VERSION_FILE"]).read_text(encoding="utf-8").splitlines() if line.startswith(key)); Path(os.environ["MOSSVIEW_BUILD_INFO"]).write_text(json.dumps({"version": version, "beta": os.getenv("MOSSVIEW_CHANNEL") == "beta"}), encoding="utf-8")'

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
