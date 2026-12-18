# -*- coding: utf-8 -*-
"""
MossView - Leitor, Analisador, Simulador e Visualizador de Espectros Mössbauer (.MOS e .JOB)
"""

import json
import sys
from pathlib import Path

__version__ = "2.0.3"

_app_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
_build_info = _app_dir / "build_info.json"
if _build_info.is_file():
    _version_data = json.loads(_build_info.read_text(encoding="utf-8"))
    if not isinstance(_version_data.get("version"), str):
        raise ValueError("Invalid build_info.json version")
    __version__ = _version_data["version"]
