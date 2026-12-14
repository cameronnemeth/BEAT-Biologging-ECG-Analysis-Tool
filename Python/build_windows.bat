@echo off
REM ===========================================================================
REM build_windows.bat: makes the Windows app (double-click this file)
REM ===========================================================================
REM 1. Builds dist\BEAT\BEAT.exe with PyInstaller (recipe: BEAT.spec)
REM 2. Zips that folder to dist\BEAT-<version>-Windows.zip, ready to share
REM Takes a few minutes. Needs PyInstaller in .venv (once):
REM     .venv\Scripts\python -m pip install pyinstaller
REM ===========================================================================

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Could not find .venv. Open this folder in Positron and set it up first ^(see README.md^).
    pause
    exit /b 1
)

REM The version number, read from beat\__init__.py
for /f "delims=" %%v in ('.venv\Scripts\python -c "import beat; print(beat.__version__)"') do set VERSION=%%v
echo Building BEAT %VERSION% ...

.venv\Scripts\python -m PyInstaller BEAT.spec --noconfirm --clean
if errorlevel 1 (
    echo.
    echo The build failed: see the messages above.
    pause
    exit /b 1
)

echo Zipping ...
powershell -NoProfile -Command "Compress-Archive -Path 'dist\BEAT' -DestinationPath 'dist\BEAT-%VERSION%-Windows.zip' -Force"

echo.
echo Done:
echo   The app:     dist\BEAT\BEAT.exe   (double-click to test)
echo   To share:    dist\BEAT-%VERSION%-Windows.zip
pause
