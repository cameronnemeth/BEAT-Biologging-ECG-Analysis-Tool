# =============================================================================
# tests/check_imports.py: checks the import of every reference deployment
# =============================================================================
# (stage a, step 4)
# HOW TO RUN: open this file in Positron and press Run (top right).
#
# For each deployment in the reference folder that has a _Settings.csv, it
# imports the data and prints:
#   - the import summary (file type, columns used, sampling rate, checks)
#   - the first 3 and last 3 rows that were read
# Check: the first and last rows should be exactly the first and last rows
# of numbers in the raw file (open it in Notepad to compare), and the
# number of samples, rate and duration should look right.
#
# Runs twice per deployment: the 2nd run must load the quick-load copy and
# give exactly the same data. Only READS the deployments' files (plus
# saving the quick-load copy beside each raw file).
# =============================================================================

PROJECT_DIR = r"C:\Users\Cam\Desktop\BEAT_Python_Reference"

import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from beat.core.sheets import read_settings_sheet
from beat.core.importing import import_data

pd.set_option("display.precision", 6)           # show 6 decimals in printed tables

for deployment in sorted(os.listdir(PROJECT_DIR)):
    sheet = os.path.join(PROJECT_DIR, deployment, "Data", "Processed",
                         f"{deployment}_Settings.csv")
    if not os.path.isfile(sheet):
        continue                                # not a deployment folder
    print("=" * 78)
    print(deployment)
    print("=" * 78)
    settings = read_settings_sheet(sheet)
    try:                                        # "try/except" = MATLAB's try/catch
        t0 = time.perf_counter()
        first = import_data(PROJECT_DIR, deployment, settings)
        t1 = time.perf_counter()
        second = import_data(PROJECT_DIR, deployment, settings)
        t2 = time.perf_counter()
    except Exception as err:
        print("ERROR:", err)
        continue
    print(first.info)
    for w in first.warnings:
        print("WARNING:", w)
    print("First rows:\n", first.data.head(3).to_string(index=False))
    print("Last rows:\n", first.data.tail(3).to_string(index=False))
    same = first.data.equals(second.data) and first.fs == second.fs
    print(f"\nImport: {t1 - t0:.1f} s ({'quick-load copy' if first.from_cache else 'raw file'}); "
          f"2nd run: {t2 - t1:.1f} s ({'quick-load copy' if second.from_cache else 'raw file'}); "
          f"identical: {'YES' if same else 'NO  <-- tell Claude'}\n")
