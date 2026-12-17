@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
if "%MOSSVIEW_OUTPUT_NAME%"=="" set "MOSSVIEW_OUTPUT_NAME=MossView-Portable-Windows"
set "MOSSVIEW_BUILD_INFO=%TEMP%\mossview-build-info.json"

python -c "import json,os,pathlib; pathlib.Path(os.environ['MOSSVIEW_BUILD_INFO']).write_text(json.dumps({'version':os.getenv('MOSSVIEW_VERSION','2.0.3'),'beta':os.getenv('MOSSVIEW_CHANNEL')=='beta'}),encoding='utf-8')"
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
