# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['c:/Users/josel/OneDrive/Documentos/Github/jlbbarco/mossview/core-app/gui.py'],
    pathex=['c:/Users/josel/OneDrive/Documentos/Github/jlbbarco/mossview/core-app', 'c:/Users/josel/OneDrive/Documentos/Github/jlbbarco/mossview/core-app'],
    binaries=[],
    datas=[('c:/Users/josel/OneDrive/Documentos/Github/jlbbarco/mossview/core-app/assets', 'assets'), ('c:/Users/josel/OneDrive/Documentos/Github/jlbbarco/mossview/core-app/locales', 'locales'), ('C:/Users/josel/AppData/Local/Temp/mossview-build-info.json', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='MossView-Portable-Windows',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['c:/Users/josel/OneDrive/Documentos/Github/jlbbarco/mossview/core-app/assets/icon/mossview-logo.ico'],
)
