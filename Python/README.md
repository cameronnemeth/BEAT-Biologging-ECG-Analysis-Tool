# BEAT (Python version): for developers

This folder holds the Python version of BEAT, the Biologging ECG Analysis
Tool. It is being converted from MATLAB BEAT v5.0 (the `.m` file in this
repository) into a stand-alone app for Windows and Mac.

**Status:** in development. Use MATLAB BEAT v5.0 for real analyses until
this version is released.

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
