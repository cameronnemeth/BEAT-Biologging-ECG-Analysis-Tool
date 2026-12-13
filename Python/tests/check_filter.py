# =============================================================================
# tests/check_filter.py: does the Python filter match MATLAB BEAT v5.0?
# =============================================================================
# (stage c) FIRST run BEAT_ExportForPython.m in MATLAB (Desktop\Tests_BEAT),
# which saves v5.0's own results in BEAT_Python_Reference\_MATLAB_exports.
# THEN open this file in Positron and press Run.
#
# For each exported deployment it checks, and prints PASS or CHECK:
#   1) Crop: Python's import + crop to the tag-on period gives exactly the
#      same samples (times and raw ECG values) as MATLAB.
#   2) Filter design: the same filter sections and gain as MATLAB's
#      butter + zp2sos.
#   3) Filtering method: Python's filtering of MATLAB's raw ECG with
#      MATLAB's own filter sections gives MATLAB's filtered ECG.
#   4) Whole filter: Python's filter_ecg (its own design + method) gives
#      MATLAB's filtered ECG.
# Differences are shown relative to the size of the filtered signal
# (its standard deviation): 1e-9 means "0.0000001% of a typical
# deflection", i.e. rounding only. PASS = below 1e-6 everywhere.
# Only READS files.
# =============================================================================

PROJECT_DIR = r"C:\Users\Cam\Desktop\BEAT_Python_Reference"
TOLERANCE = 1e-6

import os
import sys

import numpy as np
from scipy.io import loadmat

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from beat.core.filtering import crop_to_tag_on, design_bandpass, filter_ecg, matlab_filtfilt
from beat.core.importing import import_data
from beat.core.sheets import read_settings_sheet

export_dir = os.path.join(PROJECT_DIR, "_MATLAB_exports")
if not os.path.isdir(export_dir):
    sys.exit("No _MATLAB_exports folder yet: run BEAT_ExportForPython.m in MATLAB first.")


def report(name, diff, scale, edge=1000):
    """Prints the largest difference, overall and away from the ends."""
    rel = np.nanmax(np.abs(diff)) / scale
    mid = np.nanmax(np.abs(diff[edge:-edge])) / scale if diff.size > 3 * edge else rel
    verdict = "PASS" if rel < TOLERANCE else "CHECK"
    print(f"  {name}: largest difference {rel:.1e} (away from the first/last "
          f"{edge} samples: {mid:.1e})  {verdict}")
    return rel < TOLERANCE


all_ok = True
for file in sorted(os.listdir(export_dir)):
    if not file.endswith("_MATLAB.mat"):
        continue
    m = loadmat(os.path.join(export_dir, file), squeeze_me=True)
    dep = str(m["deployment"])
    print("=" * 78 + f"\n{dep}\n" + "=" * 78)
    fs = float(m["fs"])
    hp, lp, order = float(m["highPassHz"]), float(m["lowPassHz"]), int(m["filterOrder"])
    invert = bool(m["invertECG"])
    print(f"  MATLAB: {m['t'].size} samples, filter {hp:g}-{lp:g} Hz, order {order}, "
          f"inverted {invert} (MATLAB {m['matlabVersion']})")

    # 1) Crop
    settings = read_settings_sheet(os.path.join(PROJECT_DIR, dep, "Data", "Processed",
                                                f"{dep}_Settings.csv"))
    tagged = crop_to_tag_on(import_data(PROJECT_DIR, dep, settings).data,
                            float(m["tagOnTime"]), float(m["tagOffTime"]))
    same_n = len(tagged) == m["t"].size
    ok1 = same_n and np.array_equal(tagged["Time"].to_numpy(), m["t"]) and \
        np.array_equal(tagged["ECG"].to_numpy(), m["ecgRaw"], equal_nan=True)
    print(f"  1) Crop: Python {len(tagged)} samples, MATLAB {m['t'].size}; identical times "
          f"and raw ECG: {'PASS' if ok1 else 'CHECK'}")

    # 2) Design
    sos_py, g_py = design_bandpass(fs, hp, lp, order)
    sos_m, g_m = np.atleast_2d(m["sos"]), float(m["g"])
    if sos_py.shape == sos_m.shape:
        d_sos = np.max(np.abs(sos_py - sos_m))
        ok2 = d_sos < 1e-9 and abs(g_py - g_m) / g_m < 1e-9
        print(f"  2) Filter design: largest difference in sections {d_sos:.1e}, gain "
              f"{abs(g_py - g_m) / g_m:.1e}  {'PASS' if ok2 else 'CHECK'}")
    else:
        ok2 = False
        print(f"  2) Filter design: different shapes, Python {sos_py.shape}, MATLAB {sos_m.shape}  CHECK")
    if not ok2:
        print("     Python sections:\n", np.round(sos_py, 6), "\n     MATLAB sections:\n",
              np.round(sos_m, 6))

    # 3) Method (MATLAB's own sections), and 4) whole filter
    scale = np.nanstd(m["ecgFilt"])
    raw = m["ecgRaw"].astype(float)
    if not np.isnan(raw).any():
        y3 = matlab_filtfilt(sos_m, g_m, raw)
        y3 = -y3 if invert else y3
        ok3 = report("3) Filtering method", y3 - m["ecgFilt"], scale)
    else:
        ok3 = True
        print("  3) (skipped: the raw ECG has missing values; check 4 covers them)")
    y4 = filter_ecg(raw, fs, hp, lp, order, invert)
    ok4 = report("4) Whole filter", y4 - m["ecgFilt"], scale)
    all_ok &= ok1 and ok2 and ok3 and ok4
    print()

print("ALL PASS: the Python filter matches MATLAB BEAT v5.0." if all_ok
      else "Some checks say CHECK: paste this output to Claude.")
