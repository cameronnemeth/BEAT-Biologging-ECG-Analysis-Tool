# =============================================================================
# tests/try_navigation.py: the drag-and-zoom test (stage a, step 2)
# =============================================================================
# THE CHECKPOINT for the whole Python version: is dragging and zooming
# through a long recording as smooth as in MATLAB BEAT v5.0?
#
# HOW TO RUN: open this file in Positron and press Run (top right).
# It imports the deployment named below (the first time reads the raw file
# and saves a quick-load copy next to it; later runs take a few seconds),
# then opens a window with:
#   - a thin depth strip on top (deeper = lower, as in v5.0)
#   - the RAW ECG below (filtering comes in stage c)
# Mouse, as in MATLAB:  drag = move along time,  scroll = zoom in time.
# The y-axes always fit the visible data (5% margin, like v5.0).
#
# WHAT TO TRY: drag around at a 10-30 s view (normal reviewing), then
# scroll all the way out to the whole recording and drag again (the
# hardest case: millions of points on screen).
#
# This is a test, not part of the app. It only READS the deployment's files
# (plus saving the quick-load copy beside the raw file).
# =============================================================================

# --- Which deployment to open (change these two lines to try another) --------
# r"..." means "raw text": backslashes in Windows paths are kept as they are.
PROJECT_DIR = r"C:\Users\Cam\Desktop\BEAT_Python_Reference"
DEPLOYMENT = "gm260922-H6"

START_WINDOW_S = 30        # width of the first view (s); scroll to change it

# -----------------------------------------------------------------------------
import os
import sys
import time

import numpy as np
import pyqtgraph as pg

# Lets this file find the "beat" folder even if it is run from elsewhere
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from beat.core.sheets import read_settings_sheet
from beat.core.importing import import_data

# --- 1) Import -------------------------------------------------------------------
sheet = os.path.join(PROJECT_DIR, DEPLOYMENT, "Data", "Processed", f"{DEPLOYMENT}_Settings.csv")
settings = read_settings_sheet(sheet)
t0 = time.perf_counter()
result = import_data(PROJECT_DIR, DEPLOYMENT, settings)
print(f"\nImport took {time.perf_counter() - t0:.1f} s "
      f"({'quick-load copy' if result.from_cache else 'raw file'})")
print(result.info)
for w in result.warnings:
    print("WARNING:", w)

t = result.data["Time"].to_numpy()
ecg = result.data["ECG"].to_numpy()
depth = result.data["Depth"].to_numpy()
has_depth = not np.all(np.isnan(depth))

# --- 2) The window ------------------------------------------------------------------
app = pg.mkQApp("BEAT navigation test")
# antialias = smooth (anti-aliased) lines, as MATLAB draws them. Set it to
# False to compare: lines then look jagged/stair-stepped, but draw faster.
ANTIALIAS = True
pg.setConfigOptions(background="w", foreground="k", antialias=ANTIALIAS)   # white, like MATLAB

win = pg.GraphicsLayoutWidget()
win.setWindowTitle(f"BEAT navigation test: {DEPLOYMENT}  (drag = move, scroll = zoom)")
win.resize(1400, 700)


def make_panel(row, y, label, invert=False):
    """One panel (plot) with BEAT's navigation: time-only drag and zoom,
    no right-click menu, and fast drawing of long traces (only the visible
    part is drawn, and each pixel column is drawn as its min and max, the
    same idea as v5.0's minMaxDecimate)."""
    p = win.addPlot(row=row, col=0)
    p.plot(t, y, pen=pg.mkPen("k", width=1), connect="finite")
    p.setDownsampling(auto=True, mode="peak")   # min/max per pixel: spikes never vanish
    p.setClipToView(True)                       # draw only the visible time range
    p.setMouseEnabled(x=True, y=False)          # drag/scroll change time only
    p.setMenuEnabled(False)
    p.hideButtons()
    p.setLabel("left", label)
    p.getAxis("bottom").enableAutoSIPrefix(False)   # show 26000 s, not "26 ks"
    p.getViewBox().setLimits(xMin=t[0], xMax=t[-1])
    if invert:
        p.invertY(True)                         # deeper = lower on the plot
    return p


panels = []                                     # (plot, its data) pairs, for the y-fit
if has_depth:
    p_depth = make_panel(0, depth, "Depth (m)", invert=True)
    panels.append((p_depth, depth))
p_ecg = make_panel(1, ecg, "Raw ECG")
p_ecg.setLabel("bottom", "Time (s)")
panels.append((p_ecg, ecg))
if has_depth:
    p_ecg.setXLink(p_depth)                     # both panels move together
    win.ci.layout.setRowStretchFactor(0, 1)     # thin depth strip...
    win.ci.layout.setRowStretchFactor(1, 4)     # ...and a tall ECG panel


def fit_y(view_box=None, x_range=None):
    """Fits each panel's y-axis to the data inside the visible time range,
    with a 5% margin above and below (v5.0: fitToVisible / fitYAxis).
    Uses the full-resolution data, so no peak is ever cut off."""
    x0, x1 = p_ecg.getViewBox().viewRange()[0]
    i0, i1 = np.searchsorted(t, [x0, x1])       # first/last sample in view
    for p, y in panels:
        seg = y[max(i0 - 1, 0):i1 + 1]
        if seg.size == 0 or np.all(np.isnan(seg)):
            continue
        lo, hi = np.nanmin(seg), np.nanmax(seg)
        if hi == lo:                            # flat line: avoid a zero-height axis
            lo, hi = lo - 1, hi + 1
        pad = 0.05 * (hi - lo)
        p.setYRange(lo - pad, hi + pad, padding=0)
    p_ecg.setTitle(f"View: {x1 - x0:,.1f} s  ({x0:,.1f} – {x1:,.1f} s)")


p_ecg.getViewBox().sigXRangeChanged.connect(fit_y)   # refit whenever time view changes

# First view: START_WINDOW_S seconds from tag-on (or from the start)
start = settings.get("tagOnTime") or t[0]
p_ecg.setXRange(start, start + START_WINDOW_S, padding=0)
fit_y()

win.show()
print("The navigation window is open (it may be behind Positron). Close it to finish.")
pg.exec()
