# =============================================================================
# check_install.py: checks that Python and every library BEAT needs work
# =============================================================================
# HOW TO RUN: open this file in Positron and press the Run button (the
# triangle at the top right of the editor), the same as Run in MATLAB.
#
# WHAT IT DOES:
#   1) Prints the version of Python and of each library in the Console.
#   2) Runs a tiny loop through numba (the library that speeds up the
#      detector's rhythm chain) to check it can compile code.
#   3) Opens a small test window with a pyqtgraph plot of a made-up ECG-like
#      signal. Drag to move along it, scroll to zoom. Close the window to
#      finish.
#
# This file is only a check. It is not part of the BEAT app, and it never
# reads or writes any of your data.
# =============================================================================

# --- 1) Python and library versions ------------------------------------------
# "import x" loads a library so this file can use it (like adding a toolbox
# to the path). "import x as y" gives it a shorter nickname.
import sys
import numpy as np
import scipy
import pandas as pd
import numba
import PySide6
import pyqtgraph as pg

print("Python   ", sys.version.split()[0])
print("numpy    ", np.__version__)
print("scipy    ", scipy.__version__)
print("pandas   ", pd.__version__)
print("numba    ", numba.__version__)
print("PySide6  ", PySide6.__version__)
print("pyqtgraph", pg.__version__)
print("Python is running from:", sys.executable)   # should end in .venv\Scripts\python.exe


# --- 2) numba check ----------------------------------------------------------
# "def" starts a function (like "function" in MATLAB). The indented lines
# below it are its body: in Python the indentation itself marks where the
# function ends, there is no "end".
# "@numba.njit" above the function tells numba to compile it into fast code.
@numba.njit
def add_up(values):
    total = 0.0
    for v in values:          # a plain loop: slow in Python, fast with numba
        total += v
    return total

print("numba check:", add_up(np.arange(1_000_000, dtype=np.float64)),
      "(should be 499999500000.0)")


# --- 3) Test window ------------------------------------------------------------
# One minute of a made-up ECG-like signal at 250 Hz: one sharp spike per
# second on top of a little noise. np.arange(0, 60, 1/250) is the same as
# 0:1/250:60 in MATLAB (but stops just before 60).
fs = 250
t = np.arange(0, 60, 1 / fs)
signal = 0.05 * np.random.randn(t.size)        # noise
signal[(t % 1.0) < 1 / fs] += 1.0              # one spike every second

app = pg.mkQApp("BEAT install check")          # starts Qt (needed once per app)
pg.setConfigOptions(background="w", foreground="k", antialias=True)  # white, like MATLAB

win = pg.plot(t, signal, pen=pg.mkPen("k", width=1),
              title="BEAT install check: drag to move, scroll to zoom, then close this window")
win.setLabel("bottom", "Time", units="s")
win.setLabel("left", "Signal")
win.resize(1000, 400)

print("A test window has opened (it may be behind Positron). Close it to finish.")
pg.exec()                                      # shows the window until it is closed
print("All done: everything BEAT needs is installed and working.")
