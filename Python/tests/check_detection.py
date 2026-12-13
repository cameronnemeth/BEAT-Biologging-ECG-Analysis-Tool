# =============================================================================
# tests/check_detection.py: does the Python detector find the SAME beats as
# MATLAB BEAT v5.0?
# =============================================================================
# (stage d) Uses the files made by BEAT_ExportForPython.m (already done for
# stage c). Open this file in Positron and press Run. Takes about a minute
# (the first run also compiles the fast parts of the detector).
#
# For each exported deployment, with the deployment's recorded settings:
#   A) Python's detector on MATLAB's own filtered ECG: are the candidate
#      peaks, their measurements, and the beats identical?
#   B) The whole Python pipeline (import -> crop -> filter -> detect):
#      beats compared with MATLAB's one to one (within +-50 ms, as in
#      BEAT_DetectorTest.m): matched / missed / extra.
# PASS = identical beats (0 missed, 0 extra). Only READS files.
# =============================================================================

PROJECT_DIR = r"C:\Users\Cam\Desktop\BEAT_Python_Reference"

import os
import sys
import time

import numpy as np
from scipy.io import loadmat

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from beat.core.detection import detect_shape_rhythm
from beat.core.filtering import crop_to_tag_on, filter_ecg
from beat.core.importing import import_data
from beat.core.sheets import read_settings_sheet

export_dir = os.path.join(PROJECT_DIR, "_MATLAB_exports")
if not os.path.isdir(export_dir):
    sys.exit("No _MATLAB_exports folder yet: run BEAT_ExportForPython.m in MATLAB first.")


def match_beats(ref, test, tol=0.05):
    """One-to-one matching of beat times within +-tol s (closest pairs
    first, as in BEAT_DetectorTest.m). Returns (matched, missed, extra)."""
    ref, test = np.sort(ref), np.sort(test)
    pairs = []
    for i, r in enumerate(ref):
        lo, hi = np.searchsorted(test, [r - tol, r + tol])
        pairs += [(abs(test[j] - r), i, j) for j in range(lo, min(hi + 1, test.size))
                  if abs(test[j] - r) <= tol]
    used_r, used_t = set(), set()
    for _, i, j in sorted(pairs):
        if i not in used_r and j not in used_t:
            used_r.add(i)
            used_t.add(j)
    n = len(used_r)
    return n, ref.size - n, test.size - n


all_ok = True
for file in sorted(os.listdir(export_dir)):
    if not file.endswith("_MATLAB.mat"):
        continue
    m = loadmat(os.path.join(export_dir, file), squeeze_me=True)
    dep = str(m["deployment"])
    print("=" * 78 + f"\n{dep}\n" + "=" * 78)
    s = {k[4:]: float(m[k]) for k in m if k.startswith("set_")}   # recorded detection settings
    fs = float(m["fs"])
    print("  Settings: " + ", ".join(f"{k} {v:g}" for k, v in s.items()))

    # A) On MATLAB's filtered ECG
    t0 = time.perf_counter()
    beats, cand, n_over = detect_shape_rhythm(m["t"], m["ecgFilt"], fs, s)
    secs = time.perf_counter() - t0
    same_cand = len(cand) == m["cand_Time"].size and np.array_equal(
        cand["Index"].to_numpy(), m["cand_Index"].astype(int))
    same_beats = np.array_equal(beats["Index"].to_numpy(), np.atleast_1d(m["beats_Index"]).astype(int))
    ok_a = same_cand and same_beats and n_over == int(m["nOversized"])
    print(f"  A) Detector on MATLAB's filtered ECG ({secs:.1f} s):")
    print(f"     peaks {len(cand)} (MATLAB {m['cand_Time'].size}), beats {len(beats)} "
          f"(MATLAB {np.size(m['beats_Time'])}), oversized removed {n_over} "
          f"(MATLAB {int(m['nOversized'])})  {'PASS: identical' if ok_a else 'CHECK'}")
    if same_cand:
        for col in ("Prominence", "StandOut", "Steepness", "WidthMs"):
            d = np.nanmax(np.abs(cand[col].to_numpy() - m["cand_" + col]))
            print(f"     largest difference in {col}: {d:.1e}")

    # B) Whole Python pipeline
    settings = read_settings_sheet(os.path.join(PROJECT_DIR, dep, "Data", "Processed",
                                                f"{dep}_Settings.csv"))
    data = import_data(PROJECT_DIR, dep, settings).data
    tagged = crop_to_tag_on(data, float(m["tagOnTime"]), float(m["tagOffTime"]))
    filt = filter_ecg(tagged["ECG"].to_numpy(), fs, float(m["highPassHz"]),
                      float(m["lowPassHz"]), int(m["filterOrder"]), bool(m["invertECG"]))
    beats_b, _, _ = detect_shape_rhythm(tagged["Time"].to_numpy(), filt, fs, s)
    n, missed, extra = match_beats(np.atleast_1d(m["beats_Time"]), beats_b["Time"].to_numpy())
    ok_b = missed == 0 and extra == 0
    print(f"  B) Whole Python pipeline: {len(beats_b)} beats; matched {n}, missed {missed}, "
          f"extra {extra}  {'PASS' if ok_b else 'CHECK'}\n")
    all_ok &= ok_a and ok_b

print("ALL PASS: the Python detector finds exactly the same beats as MATLAB BEAT v5.0."
      if all_ok else "Some checks say CHECK: paste this output to Claude.")
