# BEAT (Python version): for developers

This folder holds the Python version of BEAT, the Biologging ECG Analysis
Tool: a stand-alone app for Windows and Mac, converted from MATLAB BEAT v5.0
(in the `MATLAB` folder of this repository).

See CHANGELOG.md for the current version, what is new in each one, and what
matches or differs from MATLAB v5.0.

## Running BEAT from the code (Windows)

1. Install Python 3 from python.org (tick "Add python.exe to PATH").
2. Open this `Python` folder in Positron (File → Open Folder).
3. In Positron's Terminal, create the private package folder and install
   the libraries (only needed once):

   ```
   py -m venv .venv
   .venv\Scripts\python -m pip install -e .
   ```

4. Choose the `.venv` Python in Positron's interpreter menu (top right).
5. Open `check_install.py` and press Run to check everything works.

Mac: use `python3 -m venv .venv` and `.venv/bin/python -m pip install -e .`

## Layout

- `pyproject.toml`: app name, version and the libraries it needs
- `beat/`: the app (`core/` = maths and files, `tabs/` = one file per tab)
- `tests/`: automatic checks against MATLAB BEAT v5.0

## Building the Windows app

Makes `BEAT.exe` (with Python and every library inside), so others can run
BEAT without installing anything.

1. Once: install PyInstaller into `.venv` (in Positron's Terminal):

   ```
   .venv\Scripts\python -m pip install -e .[build]
   ```

2. Double-click `build_windows.bat` (a few minutes). It makes:
   - `dist\BEAT\BEAT.exe`: double-click to test the app
   - `dist\BEAT-<version>-Windows.zip`: the file to share

People unzip it anywhere and double-click `BEAT.exe`. The app is not
signed yet, so the first time Windows says "Windows protected your PC":
click **More info**, then **Run anyway**.

## Making a new version

1. Change the code and test it in Positron as usual.
2. Change the version number in BOTH `beat/__init__.py` and
   `pyproject.toml` (e.g. 6.0.0 -> 6.0.1 for a fix, 6.1.0 for a new feature),
   and add what changed to `CHANGELOG.md`.
3. Commit and push (GitHub Desktop).
4. On github.com: Releases -> Draft a new release -> tag `v<version>` ->
   Publish release (attach nothing). GitHub then builds the Windows and Mac
   zips itself (`.github/workflows/build.yml`, about 5 minutes) and adds them
   to the release.

Users update by replacing their BEAT folder (Windows) or BEAT.app (Mac):
their settings and preferences are kept (they live in their own AppData /
Library folder, not in the app) and their data are untouched.

To change the icon, replace the files in `beat/resources` with the same
names (`beat_icon.png` 256 x 256, `beat_icon_1024.png` 1024 x 1024 and
`beat_icon.ico` for Windows, all with transparent corners) and build again.
