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
