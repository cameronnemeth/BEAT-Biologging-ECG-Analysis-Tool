# =============================================================================
# beat/core/sheets.py: reading BEAT's CSV sheets
# =============================================================================
# Replaces these local functions of BEAT.m v5.0:
#   settingToText, textToSetting, readSettingsSheet
#
# The sheets keep EXACTLY the v5.0 format, so deployments processed in
# MATLAB open and carry on in the app. This stage only READS the
# <deployment>_Settings.csv sheet; writing the sheets comes in later stages.
#
# A settings sheet is two rows: column names, then the recorded values, e.g.
#   Species,Deployment,settings.rawFile,settings.timeChannel,...
#   Pilot whale,gm260922-H6,gm260922-H6.csv,Time,...
# =============================================================================

import csv                 # Python's built-in CSV reader (keeps text exactly as written)
import math


def text_to_setting(txt):
    """Turns text from a settings sheet into a setting value, as in v5.0:
    '' -> None (MATLAB: []), 'true'/'false' -> True/False,
    numbers -> numbers (e.g. '1' -> 1.0), anything else stays text.

    A function's first line in triple quotes (like this one) is its help
    text, the same as the comment block under a MATLAB function line.
    """
    txt = txt.strip()
    if txt == "":
        return None
    if txt.lower() in ("true", "false"):
        return txt.lower() == "true"
    try:
        num = float(txt)               # try to read it as a number...
    except ValueError:                 # ...and if that fails, it is text
        return txt
    if math.isnan(num):                # 'NaN' in a sheet means empty, as in MATLAB
        return None
    return num


def setting_to_text(v):
    """Turns a setting value into text, as in v5.0: numbers with up to 10
    significant digits, True/False as 'true'/'false', empty as ''.
    Commas become semicolons so they cannot split a CSV column.
    Used here to build the 'column settings' line that the quick-load copy
    is checked against (and later to write the sheets)."""
    if v is None:
        txt = ""
    elif isinstance(v, bool):          # check bool before numbers: in Python True is also a number
        txt = "true" if v else "false"
    elif isinstance(v, (int, float)):
        txt = "" if math.isnan(v) else f"{v:.10g}"    # same as MATLAB's sprintf('%.10g')
    else:
        txt = str(v)
    return txt.strip().replace(",", ";")


def read_settings_sheet(file):
    """Reads a <deployment>_Settings.csv sheet into a dictionary of settings.

    A dictionary ("dict") is Python's version of a MATLAB struct: values
    looked up by name, e.g. vals["highPassHz"] instead of vals.highPassHz.

    Columns named 'settings.xxx' become 'xxx'; 'Species', 'Deployment' and
    'Notes' become 'species', 'deployment' and 'notes'; any other column is
    ignored. Settings missing from an older sheet (e.g. 'strictness' in
    sheets made before v5.0) are simply not in the dictionary, and the
    built-in defaults are used for them later.
    """
    # "with open(...) as f:" opens the file and closes it again automatically
    # at the end of the indented block. utf-8-sig also handles the invisible
    # marker Excel sometimes puts at the start of a CSV file.
    with open(file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    vals = {}
    if len(rows) < 2:                  # header only: nothing recorded
        return vals
    names, values = rows[0], rows[1]
    for j, name in enumerate(names):   # j = 0, 1, 2, ... (Python counts from 0)
        name = name.strip()
        txt = values[j] if j < len(values) else ""
        if name.startswith("settings."):
            field = name[len("settings."):]
        elif name in ("Species", "Deployment", "Notes"):
            field = name.lower()
        else:
            continue                   # any other column is ignored
        vals[field] = text_to_setting(txt)
    return vals


def species_ranges(project_dir, species, deployment, fields):
    """For each setting in fields, text such as 'species: 15-20 (n=3)': the
    range of values used for this species in OTHER deployments, read from
    HeartRate_Reference_Settings.csv (n = number of deployments). Shown on
    the tuning tabs. 'species: none yet' if there are none.
    (v5.0: speciesRanges)"""
    import os
    txt = {f: "species: none yet" for f in fields}
    ref_file = os.path.join(project_dir, "HeartRate_Reference_Settings.csv")
    if not os.path.isfile(ref_file) or not species:
        return txt
    with open(ref_file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if len(rows) < 2:
        return txt
    head = [h.strip() for h in rows[0]]
    if "Species" not in head or "Deployment" not in head:
        return txt
    sc, dc = head.index("Species"), head.index("Deployment")
    same = [r for r in rows[1:]
            if len(r) > max(sc, dc) and r[sc].strip().lower() == str(species).lower()
            and r[dc].strip() != deployment]            # same species, other deployments
    for field in fields:
        name = "settings." + field
        if name not in head or not same:
            continue
        col = head.index(name)
        vals = []
        for r in same:
            v = text_to_setting(r[col]) if col < len(r) else None
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                vals.append(float(v))
        if not vals:
            continue
        lo, hi = min(vals), max(vals)
        rng = f"{lo:g}" if lo == hi else f"{lo:g}-{hi:g}"
        txt[field] = f"species: {rng} (n={len(vals)})"
    return txt


# =============================================================================
# Writing a deployment's settings sheet (v5.0 format)
# =============================================================================
# The columns, in v5.0's order (BEAT.m: recNames). "settings.setupStep" is
# new in the Python version and added at the END, so every v5.0 column keeps
# its place (MATLAB v5.0 simply ignores it). It records how far the first
# run-through got: setup -> tags -> filter -> detection -> review.
SETTINGS_COLUMNS = [
    "Species", "Deployment", "settings.rawFile", "settings.tagOnTime", "settings.tagOffTime",
    "settings.timeChannel", "settings.ecgChannel", "settings.depthChannel", "settings.accelX",
    "settings.accelY", "settings.accelZ", "settings.sampleRateHz", "settings.highPassHz",
    "settings.lowPassHz", "settings.filterOrder", "settings.invertECG", "settings.minStandOut",
    "settings.minSteepness", "settings.maxWidthMs", "settings.noiseWindowS", "settings.maxHR",
    "settings.maxRelSize", "settings.nNeighbors", "settings.minHR", "settings.breakFactor",
    "settings.breakNeighbors", "settings.strictness", "settings.shapeCutoff", "Notes",
    "settings.setupStep",
]
SETUP_STEPS = ["setup", "tags", "filter", "detection", "review"]


def settings_row(settings):
    """The sheet's values (as text, v5.0 settingToText) for a settings dict."""
    row = []
    for col in SETTINGS_COLUMNS:
        if col.startswith("settings."):
            key = col[len("settings."):]
        else:
            key = col.lower()                  # Species, Deployment, Notes
        row.append(setting_to_text(settings.get(key)))
    return row


def write_settings_sheet(file, settings):
    """Writes <deployment>_Settings.csv: a header row and one row of values,
    in v5.0's format. Written to a temporary file first and then swapped
    in, so a crash can never leave a half-written sheet. If the sheet is
    open in Excel (locked), raises PermissionError with a plain message."""
    import os
    os.makedirs(os.path.dirname(file), exist_ok=True)
    tmp = file + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(SETTINGS_COLUMNS)
        writer.writerow(settings_row(settings))
    try:
        os.replace(tmp, file)                  # swap in the new sheet in one step
    except PermissionError:
        os.remove(tmp)
        raise PermissionError(f"Could not save {os.path.basename(file)}: it is probably open "
                              "in Excel. Close it and try again.")


# =============================================================================
# Starting values for a NEW deployment
# =============================================================================
WHOLE_NUMBER_SETTINGS = {"filterOrder", "nNeighbors"}


def _reference_rows(project_dir):
    """The rows of HeartRate_Reference_Settings.csv as dicts (column -> text)."""
    import os
    ref_file = os.path.join(project_dir, "HeartRate_Reference_Settings.csv")
    if not os.path.isfile(ref_file):
        return []
    with open(ref_file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if len(rows) < 2:
        return []
    head = [h.strip() for h in rows[0]]
    return [{h: (r[i] if i < len(r) else "") for i, h in enumerate(head)} for r in rows[1:]]


def species_list(project_dir):
    """The species in the reference sheet, one per species (ignoring
    capitals), in alphabetical order (for the New deployment form)."""
    seen = {}
    for r in _reference_rows(project_dir):
        sp = r.get("Species", "").strip()
        if sp and sp.lower() not in seen:
            seen[sp.lower()] = sp
    return sorted(seen.values(), key=str.lower)


def species_starting_values(project_dir, species, deployment, fields, defaults):
    """NEW deployments: starting values for the settings in fields.
    PYTHON VERSION CHANGE (agreed with Cameron, Dec 2026): the MEDIAN of all
    earlier deployments of the same species in the reference sheet (v5.0
    used the most recent one), so one unusual deployment cannot set them.
    Whole-number settings are rounded; Invert ECG (yes/no) takes what most
    of them used (a tie: the most recent). Settings with no earlier value
    use the built-in defaults. Returns (values, description of the source)."""
    import numpy as np
    rows = [r for r in _reference_rows(project_dir)
            if r.get("Species", "").strip().lower() == str(species or "").strip().lower()
            and r.get("Deployment", "").strip() != deployment]
    vals = {}
    for f in fields:
        recorded = [text_to_setting(r.get("settings." + f, "")) for r in rows]
        if f == "invertECG":
            flags = [v for v in recorded if isinstance(v, bool)]
            if flags:
                yes, no = flags.count(True), flags.count(False)
                vals[f] = flags[-1] if yes == no else yes > no
                continue
        else:
            nums = [float(v) for v in recorded
                    if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if nums:
                med = float(np.median(nums))
                vals[f] = float(round(med)) if f in WHOLE_NUMBER_SETTINGS else med
                continue
        vals[f] = defaults[f]
    if rows:
        source = f"median of {len(rows)} earlier {species} deployment(s)"
    else:
        source = f"BEAT's built-in values (no earlier {species or 'same-species'} deployment)"
    return vals, source


def species_hr_bounds(project_dir, species, deployment):
    """NEW deployments: Min and Max heart rate (v5.0 speciesHRBounds).
    1) From the REVIEWED heart rates of the species' other deployments (red
       beats with Certainty 1, not after an x, not the two beats around an
       arrhythmia): Min = 0.8 x the 0.5th percentile, Max = 1.5 x the 99.5th
       percentile, to 0.1 bpm (needs at least 20 beats).
    2) Otherwise the widest range in the reference sheet (lowest Min HR,
       highest Max HR).
    Returns (dict with minHR and maxHR, or None; description of the source)."""
    import math
    import os
    import numpy as np
    import pandas as pd
    hr, n_dep = [], 0
    for name in sorted(os.listdir(project_dir)):
        proc = os.path.join(project_dir, name, "Data", "Processed")
        if name.startswith(".") or name == deployment or not os.path.isdir(proc):
            continue
        files = os.listdir(proc)
        sheets = [f for f in files if f.endswith("_Settings.csv")]
        beats = [f for f in files if f.endswith("_Heartbeats.csv") and "_backup_" not in f]
        if len(sheets) != 1 or len(beats) != 1:
            continue
        try:                                   # a sheet that cannot be read is skipped
            v = read_settings_sheet(os.path.join(proc, sheets[0]))
            if str(v.get("species") or "").strip().lower() != str(species).strip().lower():
                continue
            H = pd.read_csv(os.path.join(proc, beats[0]))
            ok = ((H["Certainty"] == 1) & (H["NoPriorBeat"] == 0) &
                  np.isfinite(H["HeartRate"]) & (H["HeartRate"] > 0)).to_numpy()
            if "Arrhythmia" in H:              # not the two beats around an arrhythmia
                arr = (H["Arrhythmia"] == 1).to_numpy()
                ok &= ~(arr | np.concatenate(([False], arr[:-1])))
        except Exception:
            continue
        if ok.any():
            hr.extend(H["HeartRate"].to_numpy()[ok])
            n_dep += 1
    if len(hr) >= 20:
        hr = np.sort(np.asarray(hr, float))
        pct = lambda p: hr[max(1, math.ceil(p / 100 * hr.size)) - 1]   # p-th percentile
        r10 = lambda v: math.floor(10 * v + 0.5) / 10                    # MATLAB round, 0.1 bpm
        return ({"minHR": r10(0.8 * pct(0.5)), "maxHR": r10(1.5 * pct(99.5))},
                f"heart rates reviewed in {n_dep} other {species} deployment(s), {hr.size} "
                "beats (0.8 x the 0.5th and 1.5 x the 99.5th percentile)")
    rows = [r for r in _reference_rows(project_dir)
            if r.get("Species", "").strip().lower() == str(species).strip().lower()
            and r.get("Deployment", "").strip() != deployment]
    mins = [v for v in (text_to_setting(r.get("settings.minHR", "")) for r in rows)
            if isinstance(v, float) and v > 0]
    maxs = [v for v in (text_to_setting(r.get("settings.maxHR", "")) for r in rows)
            if isinstance(v, float) and v > 0]
    if not mins or not maxs:
        return None, ""
    return ({"minHR": min(mins), "maxHR": max(maxs)},
            f"the widest range used in other {species} deployments (lowest min HR, highest "
            f"max HR; {len(rows)} deployments)")
