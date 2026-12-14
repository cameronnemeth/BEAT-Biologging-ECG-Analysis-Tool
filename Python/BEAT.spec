# =============================================================================
# BEAT.spec: the recipe PyInstaller uses to package BEAT as a Windows app
# =============================================================================
# You do not run this file yourself: build_windows.bat runs it. It tells
# PyInstaller:
#   - start from beat/main.py (the same file you press Run on in Positron)
#   - call the program BEAT.exe, with the BEAT icon
#   - no black console window behind the app
#   - copy beat/resources (the icon) into the app
#   - make ONE FOLDER (dist/BEAT) holding BEAT.exe and everything it needs,
#     rather than a single .exe (a single file unpacks itself at every start,
#     which would make BEAT slow to open)
# (A .spec file is written in Python; PyInstaller fills in Analysis, PYZ,
# EXE and COLLECT itself.)
# =============================================================================

a = Analysis(
    ["beat/main.py"],
    pathex=["."],
    datas=[("beat/resources", "beat/resources")],       # the icon files
    hiddenimports=["beat.main_window"],                 # imported inside main.py
    excludes=["tkinter", "matplotlib", "IPython", "pytest"],   # not used: smaller app
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="BEAT",
    icon="beat/resources/beat_icon.ico",
    console=False,                # no console window
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="BEAT", upx=False)
