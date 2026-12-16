@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
if "%MOSSVIEW_OUTPUT_NAME%"=="" set "MOSSVIEW_OUTPUT_NAME=MossView-Portable-Windows"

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
  "%SCRIPT_DIR%gui.py"

if errorlevel 1 exit /b %errorlevel%