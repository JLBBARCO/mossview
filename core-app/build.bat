@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
if "%MOSSVIEW_OUTPUT_NAME%"=="" set "MOSSVIEW_OUTPUT_NAME=MossView-Portable-Windows"
set "MOSSVIEW_BUILD_INFO=%TEMP%\mossview-build-info.json"
set "MOSSVIEW_VERSION_FILE=%SCRIPT_DIR%..\version.txt"

python -c "import json,os,pathlib; key='pre-release=' if os.getenv('MOSSVIEW_CHANNEL')=='beta' else 'release='; version=os.getenv('MOSSVIEW_VERSION') or next(line.split('=',1)[1].strip() for line in pathlib.Path(os.environ['MOSSVIEW_VERSION_FILE']).read_text(encoding='utf-8').splitlines() if line.startswith(key)); pathlib.Path(os.environ['MOSSVIEW_BUILD_INFO']).write_text(json.dumps({'version':version,'beta':os.getenv('MOSSVIEW_CHANNEL')=='beta'}),encoding='utf-8')"
if errorlevel 1 exit /b %errorlevel%

python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --onefile ^
  --windowed ^
  --paths "%SCRIPT_DIR%." ^
  --name "%MOSSVIEW_OUTPUT_NAME%" ^
  --paths "%SCRIPT_DIR%." ^
  --icon "%SCRIPT_DIR%assets\icon\mossview-logo.ico" ^
  --add-data "%SCRIPT_DIR%assets;assets" ^
  --add-data "%SCRIPT_DIR%locales;locales" ^
  --add-data "%MOSSVIEW_BUILD_INFO%;." ^
  "%SCRIPT_DIR%gui.py"

set "BUILD_EXIT_CODE=%ERRORLEVEL%"
del "%MOSSVIEW_BUILD_INFO%"
exit /b %BUILD_EXIT_CODE%
