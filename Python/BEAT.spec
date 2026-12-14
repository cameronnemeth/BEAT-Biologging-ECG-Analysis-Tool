# =============================================================================
# BEAT.spec: the recipe PyInstaller uses to package BEAT as an app
# =============================================================================
# You do not run this file yourself: build_windows.bat (on your PC) or the
# GitHub build (.github/workflows/build.yml, Windows and Mac) runs it.
# It tells PyInstaller:
#   - start from beat/main.py (the same file you press Run on in Positron)
#   - call the program BEAT, with the BEAT logo as its icon
#   - no black console window behind the app
#   - copy beat/resources (the logo) into the app
#   - Windows: make ONE FOLDER (dist/BEAT) holding BEAT.exe and everything it
#     needs (a single .exe would unpack itself at every start: slow)
#   - Mac: also wrap that folder into BEAT.app (dist/BEAT.app), the usual
#     Mac app that goes in the Applications folder
# (A .spec file is written in Python; PyInstaller provides Analysis, PYZ,
# EXE, COLLECT and BUNDLE itself.)
# =============================================================================

import sys

sys.path.insert(0, ".")
from beat import __version__                            # e.g. 6.0.0

MAC = sys.platform == "darwin"
# Windows uses the .ico; on a Mac PyInstaller turns the big PNG into a Mac
# icon itself (needs the Pillow library, installed with the build extras)
ICON = "beat/resources/beat_icon_1024.png" if MAC else "beat/resources/beat_icon.ico"

a = Analysis(
    ["beat/main.py"],
    pathex=["."],
    datas=[("beat/resources", "beat/resources")],       # the logo files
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
    icon=ICON,
    console=False,                # no console window
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="BEAT", upx=False)

if MAC:
    app = BUNDLE(
        coll,
        name="BEAT.app",
        icon=ICON,
        bundle_identifier="io.github.cameronnemeth.beat",
        info_plist={
            "CFBundleName": "BEAT",
            "CFBundleDisplayName": "BEAT",
            "CFBundleShortVersionString": __version__,
            "CFBundleVersion": __version__,
            "NSHighResolutionCapable": True,        # sharp on Retina screens
        },
    )
