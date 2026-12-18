# -*- mode: python ; coding: utf-8 -*-
"""
Spec unificado do PyInstaller (--onedir) para o MossView.
Gera dist/mossview/mossview.exe (GUI, sem console) e
dist/mossview/mossview-terminal.exe (CLI, com console),
compartilhando a mesma pasta _internal.
"""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files

ROOT = Path(SPECPATH)
ICON_PATH = str(ROOT / "core-app" / "assets" / "icon" / "mossview-logo.ico")

ctk_datas = collect_data_files("customtkinter")
dnd_datas, dnd_binaries, dnd_hiddenimports = collect_all("tkinterdnd2")

shared_datas = [
    (str(ROOT / "core-app" / "assets"), "assets"),
    (str(ROOT / "core-app" / "locales"), "locales"),
    (str(ROOT / "version.txt"), "."),
    *ctk_datas,
    *dnd_datas,
]
shared_hiddenimports = [
    "PIL._tkinter_finder",
    *dnd_hiddenimports,
]

gui_a = Analysis(
    [str(ROOT / "core-app" / "gui.py")],
    pathex=[str(ROOT / "core-app")],
    binaries=dnd_binaries,
    datas=shared_datas,
    hiddenimports=shared_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
gui_pyz = PYZ(gui_a.pure)
gui_exe = EXE(
    gui_pyz,
    gui_a.scripts,
    [],
    exclude_binaries=True,
    name="mossview",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=ICON_PATH,
)

cli_a = Analysis(
    [str(ROOT / "core-app" / "cli.py")],
    pathex=[str(ROOT / "core-app")],
    binaries=[],
    datas=[
        (str(ROOT / "core-app" / "assets"), "assets"),
        (str(ROOT / "core-app" / "locales"), "locales"),
        (str(ROOT / "version.txt"), "."),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["customtkinter", "tkinterdnd2"],
    noarchive=False,
)
cli_pyz = PYZ(cli_a.pure)
cli_exe = EXE(
    cli_pyz,
    cli_a.scripts,
    [],
    exclude_binaries=True,
    name="mossview-terminal",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    icon=ICON_PATH,
)

coll = COLLECT(
    gui_exe,
    gui_a.binaries,
    gui_a.datas,
    cli_exe,
    cli_a.binaries,
    cli_a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="mossview",
)
