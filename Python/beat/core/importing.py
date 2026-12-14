# =============================================================================
# beat/core/importing.py: reading the raw data file
# =============================================================================
# Replaces the IMPORT and PATHS sections of BEAT.m v5.0, and the local
# functions readFileLayout, splitFields, findColumn and describeColumn.
#
# Reads time, ECG, depth and acceleration from the raw text file. Three
# kinds of file are recognised automatically (as in v5.0):
#   1. LabChart "Export As Text": column names come from the ChannelTitle
#      line, and the first (unnamed) column is time, called 'Time'.
#   2. A file with one row of column names above the numbers
#      (e.g. Time,ECG,Depth). If there are several lines above the numbers,
#      the last one is taken as the column names.
#   3. A file of numbers only (no column names).
# Columns may be separated by tabs, commas or spaces. Which columns to use
# comes from the settings (by name, or by column number counting from 1 =
# first column on the left, exactly as in the v5.0 sheets).
#
# Sampling rate: worked out from the time column (the typical gap between
# consecutive times). With no time column, it is settings sampleRateHz and
# times count from 0 s at the first row.
#
# QUICK-LOAD COPY: the first import reads the text file (slow) and saves a
# fast-loading copy next to it, called
#     <deployment>_imported_python.npz
# (.npz is numpy's own file format.) MATLAB's .mat copy is left untouched.
# The copy is rebuilt when:
#   - the raw file was modified after the copy was saved (you are asked
#     first, as in v5.0),
#   - the raw file name or any column setting has changed.
# To force a fresh import, delete the .npz file.
# =============================================================================

import os                       # file and folder paths
import re                       # "regular expressions": pattern matching in text
import time as clock            # timing (named "clock" so it is not confused with the Time column)
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from beat.core.sheets import setting_to_text


# --- A small container for the results ---------------------------------------
# A "dataclass" is a simple named container, like a MATLAB struct with fixed
# field names. FileLayout holds what readFileLayout worked out about a file.
@dataclass
class FileLayout:
    n_header: int               # number of lines above the first row of numbers
    sep: str                    # '\t', ',' or '' (= one or more spaces)
    sep_name: str               # 'tabs', 'commas' or 'spaces' (for messages)
    n_cols: int                 # number of columns
    names: list                 # column names ([] if the file has none)
    interval: float             # LabChart's Interval line in s (NaN if none)
    file_type: str              # one of the three kinds above


@dataclass
class ImportResult:
    data: pd.DataFrame          # columns Time, ECG, Depth (+ AccX/AccY/AccZ if used)
    fs: float                   # sampling rate (Hz)
    info: str                   # summary text (file type, columns, rate, checks)
    warnings: list = field(default_factory=list)   # messages worth showing the user
    from_cache: bool = False    # True = loaded from the quick-load copy


# =============================================================================
# PATHS: where the raw file is
# =============================================================================
def find_raw_file(project_dir, deployment, raw_file):
    """Full path of the raw data file. As in v5.0 it can be in the
    deployment's Data/Processed or Data/Raw folder; Processed is checked
    first, and if the same file is in both, the one in Processed is used."""
    processed = os.path.join(project_dir, deployment, "Data", "Processed", raw_file)
    raw = os.path.join(project_dir, deployment, "Data", "Raw", raw_file)
    if os.path.isfile(processed):
        return processed
    if os.path.isfile(raw):
        return raw
    raise FileNotFoundError(
        f"Data file not found in Processed or Raw:\n  {processed}\n  {raw}\n"
        "Check the deployment folder name and the raw file name.")


# =============================================================================
# readFileLayout: the file's layout, from its first lines only
# =============================================================================
def _split_fields(line, sep):
    """Splits one line into its fields (v5.0: splitFields). sep '' means
    'separated by one or more spaces'."""
    if sep == "":
        return re.split(r"\s+", line.strip())
    return [s.strip() for s in line.split(sep)]


def read_file_layout(raw_path):
    """Works out the layout of a raw data file (v5.0: readFileLayout):
    header lines, separator, column names, LabChart's interval.
    (The preview rows for the setup window are added with the Setup tab.)"""
    # 1) Every line before the first line that starts with a number is a
    #    header line; that first numeric line is the first row of data.
    starts_with_number = re.compile(r"^\s*[-+]?\.?\d")
    header = []
    first_data = None
    with open(raw_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if starts_with_number.match(line):
                first_data = line
                break
            header.append(line)
            if len(header) > 1000:     # e.g. a binary file
                break
    if first_data is None:
        raise ValueError(
            f"No rows of numbers were found near the top of "
            f"{os.path.basename(raw_path)}. Is it a text export "
            f"(e.g. LabChart \"Export As Text\")?")

    # 2) How the columns are separated (judged from the first data row)
    if "\t" in first_data:
        sep, sep_name = "\t", "tabs"
    elif "," in first_data:
        sep, sep_name = ",", "commas"
    else:
        sep, sep_name = "", "spaces"
    data_fields = _split_fields(first_data, sep)
    # number of columns = position of the last non-empty field
    n_cols = max(i + 1 for i, s in enumerate(data_fields) if s != "")

    # 3) Column names, if the file has them
    names = []
    interval = float("nan")
    if any(h.startswith("ChannelTitle=") for h in header):
        file_type = "LabChart export"
        for h in header:
            if h.startswith("Interval="):
                m = re.search(r"Interval=\s*([-+\d\.eE]+)", h)
                if m:
                    interval = float(m.group(1))
            elif h.startswith("ChannelTitle="):
                titles = [p.strip() for p in h.split("\t")[1:]]
                titles = [t for t in titles if t != ""]
                names = ["Time"] + titles      # LabChart leaves the time column unnamed
        n_cols = len(names)                    # time + one column per channel
    elif len(header) > 0:
        file_type = "row of column names"
        names = [s.replace('"', "") for s in _split_fields(header[-1], sep)]
        if len(names) != n_cols:
            print(f"Warning: the column-name row has {len(names)} names but the data "
                  f"rows have {n_cols} columns, so names may not line up with the "
                  f"right columns.")
    else:
        file_type = "numbers only (no column names)"

    return FileLayout(len(header), sep, sep_name, n_cols, names, interval, file_type)


# =============================================================================
# findColumn / describeColumn
# =============================================================================
def find_column(spec, names, n_cols, setting_name):
    """Turns a column setting (a name, or a column number counting from 1)
    into a column number counting from 1, exactly as in the v5.0 sheets.
    Empty (None or '') returns 0, meaning 'no such column'.

    NOTE on counting: Python counts from 0, but the settings sheets count
    columns from 1 (as MATLAB does). This function keeps the sheet's
    1-based numbers; they are turned into Python's 0-based positions only
    at the moment the file is read (column 1 -> position 0)."""
    if spec is None or spec == "":
        return 0
    if isinstance(spec, (int, float)) and not isinstance(spec, bool):
        idx = int(spec)
        if idx != spec or idx < 1 or idx > n_cols:
            raise ValueError(f"{setting_name} = {spec:g}, but the file has {n_cols} columns.")
        return idx
    spec = str(spec)
    if not names:
        raise ValueError(
            f"{setting_name} = '{spec}', but this file has no column names. Use a "
            "column number instead (counting from the left, 1 = first column).")
    if spec not in names:
        listing = "\n  ".join(f"{i + 1} = {n}" for i, n in enumerate(names))
        raise ValueError(f"{setting_name} = '{spec}' was not found. "
                         f"Columns in this file:\n  {listing}")
    return names.index(spec) + 1              # 0-based position -> 1-based number


def _describe_column(label, idx, names):
    """Text such as 'ECG = column 2 (ECG)' for the import summary."""
    if idx == 0 and label == "Time":
        return "Time = none (built from settings.sampleRateHz)"
    if idx == 0:
        return f"{label} = none (not in this file)"
    if idx <= len(names):
        return f"{label} = column {idx} ({names[idx - 1]})"
    return f"{label} = column {idx}"


def _channel_key(settings):
    """The column settings as one line of text (same as v5.0's channelKey),
    so the quick-load copy can be checked against them."""
    s = lambda k: setting_to_text(settings.get(k))     # a tiny one-line function
    return (f"time={s('timeChannel')} | ecg={s('ecgChannel')} | depth={s('depthChannel')} | "
            f"acc={s('accelX')}/{s('accelY')}/{s('accelZ')} | rate={s('sampleRateHz')}")


# =============================================================================
# Reading the numbers
# =============================================================================
def _read_columns(raw_path, layout, wanted):
    """Reads only the wanted columns (1-based numbers) from the file, with
    pandas' fast C reader. Like v5.0, reading stops at the first row that
    is not numbers (e.g. a second LabChart block); returns
    (dict column number -> numpy array, stopped_early)."""
    positions = [c - 1 for c in wanted]                 # 1-based -> 0-based
    df = pd.read_csv(
        raw_path,
        sep=r"\s+" if layout.sep == "" else layout.sep,
        header=None,                                    # names are handled by us
        skiprows=layout.n_header,                       # skip the header lines
        usecols=positions,                              # keep only what is needed
        names=range(layout.n_cols),                     # the file's columns, by position
        index_col=False,
        engine="c",
        low_memory=False,
    )
    stopped_early = False
    cut = len(df)
    out = {}
    for c, p in zip(wanted, positions):
        col = df[p]
        if not pd.api.types.is_numeric_dtype(col):      # some rows were not numbers
            num = pd.to_numeric(col, errors="coerce")
            bad = num.isna() & col.notna() & (col.astype(str).str.strip() != "")
            if bad.any():
                cut = min(cut, int(np.argmax(bad.to_numpy())))   # first non-number row
                stopped_early = True
            col = num
        out[c] = col.to_numpy(dtype=np.float64)
    if stopped_early:
        out = {c: v[:cut] for c, v in out.items()}
    return out, stopped_early


def cache_path(project_dir, deployment, settings):
    """Full path of the deployment's quick-load copy (it may not exist yet)."""
    raw_path = find_raw_file(project_dir, deployment, settings["rawFile"])
    return os.path.join(os.path.dirname(raw_path), f"{deployment}_imported_python.npz")


def raw_newer_than_copy(project_dir, deployment, settings):
    """True if a quick-load copy exists but the raw file was modified after
    it was saved. The app then asks whether to re-import (as v5.0 does)
    BEFORE the import starts, because popups can only be shown by the
    window itself, not by the background import."""
    raw_path = find_raw_file(project_dir, deployment, settings["rawFile"])
    cache = cache_path(project_dir, deployment, settings)
    return os.path.isfile(cache) and os.path.getmtime(raw_path) > os.path.getmtime(cache)


# =============================================================================
# The import itself
# =============================================================================
def import_data(project_dir, deployment, settings, ask_reimport=None):
    """Reads the deployment's raw data file (or its quick-load copy).

    project_dir  : the project folder (holds all deployment folders)
    deployment   : the deployment folder name, e.g. 'gm260922-H6'
    settings     : dictionary from read_settings_sheet (rawFile, timeChannel,
                   ecgChannel, depthChannel, accelX/Y/Z, sampleRateHz)
    ask_reimport : optional function the app uses to ask "The raw data file
                   has changed since it was last imported. Re-import it?";
                   it returns True (re-import) or False (use saved copy).
                   If not given, the file is re-imported.
    Returns an ImportResult.
    """
    raw_path = find_raw_file(project_dir, deployment, settings["rawFile"])
    cache_file = os.path.join(os.path.dirname(raw_path), f"{deployment}_imported_python.npz")
    key = _channel_key(settings)
    warnings = []

    # --- Use the quick-load copy if it is still valid -------------------------
    use_cache = os.path.isfile(cache_file)
    if use_cache and os.path.getmtime(raw_path) > os.path.getmtime(cache_file):
        reimport = ask_reimport() if ask_reimport else True
        if reimport:
            use_cache = False
        else:
            warnings.append("Using saved copy. It may not match the newer raw file.")
    if use_cache:
        z = np.load(cache_file, allow_pickle=False)
        if str(z["raw_file"]) != settings["rawFile"]:
            print("Saved copy came from a different raw file. Re-reading text file.")
            use_cache = False
        elif str(z["channel_key"]) != key:
            print("Column settings changed since last import. Re-reading text file.")
            use_cache = False
    if use_cache:
        cols = [str(c) for c in z["columns"]]
        data = pd.DataFrame({c: z[c] for c in cols})
        fs = float(z["fs"])
        info = str(z["info"]) + _basic_checks(data, fs)
        return ImportResult(data, fs, info, warnings, from_cache=True)

    # --- Read the text file -----------------------------------------------------
    start = clock.perf_counter()
    layout = read_file_layout(raw_path)
    names, n_cols = layout.names, layout.n_cols
    time_idx = find_column(settings.get("timeChannel"), names, n_cols, "settings.timeChannel")
    ecg_idx = find_column(settings.get("ecgChannel"), names, n_cols, "settings.ecgChannel")
    depth_idx = find_column(settings.get("depthChannel"), names, n_cols, "settings.depthChannel")
    acc_names = ["X", "Y", "Z"]
    acc_idx = [find_column(settings.get("accel" + a), names, n_cols, "settings.accel" + a)
               for a in acc_names]
    if ecg_idx == 0:
        raise ValueError("settings.ecgChannel must be set (a column name or number).")
    if time_idx == 0 and settings.get("sampleRateHz") is None:
        raise ValueError("settings.timeChannel is empty (no time column), so "
                         "settings.sampleRateHz is needed (e.g. 250).")

    wanted = sorted({c for c in [time_idx, ecg_idx, depth_idx, *acc_idx] if c > 0})
    print(f"Reading {settings['rawFile']} (this may take a minute)...")
    cols, stopped_early = _read_columns(raw_path, layout, wanted)
    if stopped_early:
        warnings.append("Reading stopped before the end of the file. The file may contain "
                        "more than one LabChart block, or a line that is not numbers. "
                        "Only the part before it was loaded.")
    n = min(len(v) for v in cols.values())

    # --- Time (s) and sampling rate ----------------------------------------------
    if time_idx > 0:
        time_vals = cols[time_idx][:n]
        fs = 1.0 / float(np.median(np.diff(time_vals)))     # typical gap between samples
        rate_note = "from the time column"
        if settings.get("sampleRateHz") is not None:
            print(f"Note: settings.sampleRateHz ({settings['sampleRateHz']:g}) is ignored "
                  "because the file has a time column.")
        iv = layout.interval
        if not np.isnan(iv) and abs(1 / fs - iv) > 0.01 * iv:
            warnings.append(f"The time column gives {fs:g} Hz, but the LabChart header "
                            f"says {1 / iv:g} Hz. Check the export.")
    else:
        fs = float(settings["sampleRateHz"])
        time_vals = np.arange(n) / fs                        # 0, 1/fs, 2/fs, ... seconds
        rate_note = "from settings.sampleRateHz"

    data = pd.DataFrame({
        "Time": time_vals,
        "ECG": cols[ecg_idx][:n],
        "Depth": cols[depth_idx][:n] if depth_idx > 0 else np.full(n, np.nan),
    })
    for a, idx in zip(acc_names, acc_idx):
        if idx > 0:
            data["Acc" + a] = cols[idx][:n]

    # --- Summary of what was read (same wording as v5.0) ----------------------------
    acc_parts = [_describe_column("Acc " + a, idx, names)
                 for a, idx in zip(acc_names, acc_idx) if idx > 0]
    info = (f"File type: {layout.file_type} (columns separated by {layout.sep_name})\n"
            f"Columns used: {_describe_column('Time', time_idx, names)}  |  "
            f"{_describe_column('ECG', ecg_idx, names)}  |  "
            f"{_describe_column('Depth', depth_idx, names)}\n"
            f"Acceleration: {'  |  '.join(acc_parts) if acc_parts else 'none'}\n"
            f"Sampling rate: {fs:g} Hz ({rate_note})\n")

    # --- Save the quick-load copy -----------------------------------------------------
    # (Only a speed-up: if the folder cannot be written, e.g. a drive a Mac can
    # only read, BEAT carries on without it and reads the data file each time.)
    try:
        np.savez(cache_file, columns=np.array(list(data.columns)), fs=fs, channel_key=key,
                 raw_file=settings["rawFile"], info=info,
                 **{c: data[c].to_numpy() for c in data.columns})
        print(f"Read in {clock.perf_counter() - start:.1f} s. Saved quick-load copy: {cache_file}")
    except OSError as err:
        print(f"Read in {clock.perf_counter() - start:.1f} s. Could not save the quick-load "
              f"copy ({err}); the data file is read again next time.")
        warnings.append("This folder cannot be written to, so BEAT cannot save anything here "
                        f"(results, settings or progress):\n{os.path.dirname(cache_file)}\n\n"
                        "You can look at the data, but use View only, or copy the project "
                        "folder somewhere BEAT can save to. (On a Mac this usually means the "
                        "drive is formatted for Windows (NTFS), which a Mac can only read.)")

    return ImportResult(data, fs, info + _basic_checks(data, fs), warnings)


def _basic_checks(data, fs):
    """The basic checks v5.0 prints after every import."""
    t = data["Time"].to_numpy()
    n_irregular = int(np.sum(np.abs(np.diff(t) - 1 / fs) > 0.5 / fs))
    return (f"Samples: {len(data)} | Sampling rate: {fs:g} Hz | "
            f"Duration: {(t[-1] - t[0]) / 3600:.2f} h\n"
            f"Irregular time steps: {n_irregular}\n"
            f"NaN values - ECG: {int(data['ECG'].isna().sum())}, "
            f"Depth: {int(data['Depth'].isna().sum())}\n")


# =============================================================================
# For the New deployment form
# =============================================================================
SHEET_ENDINGS = ("_Heartbeats.csv", "_Settings.csv", "_Diagnostics.csv")


def list_data_files(project_dir, deployment):
    """The data files a new deployment can use, as (label, file name)
    pairs: Processed first, then Raw (as in v5.0's setup window).
    Processed: .txt/.csv files only, leaving out BEAT's own sheets and
    backups. Raw: text files first, then any others; BEAT's quick-load
    copies are left out."""
    out = []
    proc = os.path.join(project_dir, deployment, "Data", "Processed")
    raw = os.path.join(project_dir, deployment, "Data", "Raw")
    if os.path.isdir(proc):
        names = sorted(f for f in os.listdir(proc)
                       if os.path.isfile(os.path.join(proc, f)) and not f.startswith(".")
                       and f.lower().endswith((".txt", ".csv")) and not f.endswith(SHEET_ENDINGS)
                       and "_backup_" not in f)
        out += [(f"Processed\\{f}", f) for f in names]
    if os.path.isdir(raw):
        names = [f for f in os.listdir(raw)
                 if os.path.isfile(os.path.join(raw, f)) and not f.startswith(".")
                 and not f.endswith(("_imported_time_depth_ecg.mat", "_imported_python.npz"))]
        text = sorted(f for f in names if f.lower().endswith((".txt", ".csv")))
        other = sorted(f for f in names if not f.lower().endswith((".txt", ".csv")))
        out += [(f"Raw\\{f}", f) for f in text + other]
    return out


def read_preview(raw_path, layout, n_points=20, n_rows=20):
    """Preview rows for the New deployment form (v5.0 readFileLayout step 4):
    n_rows consecutive rows at each of n_points places through the file
    (0%, 5%, ... 95%), jumping straight there so even huge files are quick.
    Returns (rows, labels): rows = lists of numbers (NaN where a value is
    missing), labels = '0%', '', '', ..., '5%', ... for the first column."""
    rows, labels = [], []
    size = os.path.getsize(raw_path)
    with open(raw_path, "rb") as f:
        for _ in range(layout.n_header):                # skip the header lines
            f.readline()
        start = f.tell()
        for k in range(n_points):
            pct = 100 * k // n_points
            f.seek(start + round(pct / 100 * (size - start)))
            if pct > 0:
                f.readline()                             # skip the partial line landed in
            block = []
            for _ in range(n_rows):
                line = f.readline().decode("utf-8", errors="replace").strip()
                if not line:
                    break
                fields = _split_fields(line, layout.sep)
                try:
                    vals = [float(x) if x != "" else float("nan") for x in fields[:layout.n_cols]]
                except ValueError:                       # a line that is not numbers
                    break
                block.append(vals + [float("nan")] * (layout.n_cols - len(vals)))
            if block:
                rows += block
                labels += [f"{pct}%"] + [""] * (len(block) - 1)
    return rows, labels


def guess_columns(names, n_cols):
    """Best guesses for the New deployment form, from the column names:
    which column is Time, ECG, Depth and Accel X/Y/Z. Returns a dict of
    column numbers (from 1; 0 = none). Every guess can be changed."""
    low = [n.lower() for n in names]

    def first(*words, exclude=()):
        for i, n in enumerate(low):
            if any(w in n for w in words) and not any(e in n for e in exclude):
                return i + 1
        return 0

    g = {"time": first("time", "sec"), "ecg": first("ecg", "ekg"),
         "depth": first("depth", "pressure"),
         "accelX": first("accx", "acc x", "accel x", "ax", exclude=("max",)),
         "accelY": first("accy", "acc y", "accel y", "ay", exclude=("day",)),
         "accelZ": first("accz", "acc z", "accel z", "az")}
    if not names:                                        # numbers only: no names to go by
        g = {k: 0 for k in g}
        g["ecg"] = 2 if n_cols >= 2 else 1
        g["time"] = 1 if n_cols >= 2 else 0
    return g
