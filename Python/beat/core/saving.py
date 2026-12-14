# =============================================================================
# beat/core/saving.py: writing the review and the project sheets (no windows)
# =============================================================================
# Replaces these local functions of BEAT.m v5.0, writing EXACTLY the same
# files (checked: a MATLAB-saved Heartbeats file is reproduced byte for byte):
#   buildHeartbeatTable + writetable  -> write_heartbeats
#   updateDeploymentInfo, arrhythmiaAffected, timeWeightedHR, twoDecimals
#                                     -> update_deployment_info
#   progressStatus, percentAt, saveProgressPercent, logProgress,
#   progressColumns, readProgressRows, writeProgressRows
#                                     -> the progress functions
#   the reference-sheet update when the review opens -> update_reference_sheet
# Every write goes through _write_rows / write_heartbeats, which write to a
# temporary file and swap it in; if the file is open in Excel they raise
# PermissionError, and the window offers "close it, then Retry" (as v5.0).
# =============================================================================

import csv
import datetime
import os

import numpy as np

from beat.core.sheets import SETTINGS_COLUMNS, setting_to_text

PROGRESS_COLUMNS = ["Deployment", "ProcessedBy", "ProcessedDate", "CheckpointTime",
                    "FirstPassComplete", "PercentageComplete", "ReviewedBy", "ReviewDate",
                    "ReviewCheckpointTime", "ReviewComplete", "ReviewPercentageComplete",
                    "Comments"]
INFO_COLUMNS = ["Deployment", "Species", "Complete", "TagOnTime_s", "TagOffTime_s",
                "DeploymentDuration_h", "NumHeartbeats", "NumCertainBeats", "NumPossibleBeats",
                "NumArrhythmias", "NumSegments", "NumRRIntervals", "MeanSegmentDuration_min",
                "MedianSegmentDuration_min", "SDSegmentDuration_min", "MeanBeatsPerSegment",
                "MedianBeatsPerSegment", "SDBeatsPerSegment", "PercentCleanECG",
                "MeanHeartRate_bpm", "MedianHeartRate_bpm", "SDHeartRate_bpm",
                "MinHeartRate_bpm", "MaxHeartRate_bpm", "LastUpdated", "Comments"]


def today():
    return datetime.date.today().strftime("%Y-%m-%d")


def _swap_in(tmp, file):
    """Replaces file with the finished temporary file in one step."""
    try:
        os.replace(tmp, file)
    except PermissionError:
        os.remove(tmp)
        raise PermissionError(f"Could not save {os.path.basename(file)}: it is probably open in "
                              "Excel (or another program).")


# =============================================================================
# The Heartbeats file
# =============================================================================
def _num(v):
    """A number as MATLAB's writetable writes it: up to 15 significant
    digits, NaN as 'NaN'."""
    return "NaN" if np.isnan(v) else f"{v:.15g}"


def heartbeat_rows(beats):
    """The Heartbeats sheet's rows (v5.0 buildHeartbeatTable):
    RRInterval = time since the previous beat (NaN for x's); HeartRate =
    60 / RRInterval; Segment = 1, 2, 3, ...: a new segment at every x."""
    t = beats.time
    rr = np.concatenate(([np.nan], np.diff(t))) if t.size else np.zeros(0)
    rr[beats.no_prior] = np.nan
    np_ = beats.no_prior.copy()
    if np_.size:
        np_[0] = True                                   # the first beat starts segment 1
    seg = np.cumsum(np_)
    with np.errstate(divide="ignore", invalid="ignore"):
        hr = 60 / rr
    for i in range(t.size):
        yield [_num(t[i]), str(int(beats.certainty[i])), str(int(beats.no_prior[i])),
               str(int(beats.arrhythmia[i])), _num(rr[i]), _num(hr[i]), str(int(seg[i])),
               beats.comment[i]]


def write_heartbeats(file, beats):
    """Writes <deployment>_Heartbeats.csv exactly as v5.0 does (Comment
    always in double quotes; Windows line endings on Windows)."""
    tmp = file + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:          # "\n" becomes "\r\n" on Windows
        f.write("Time,Certainty,NoPriorBeat,Arrhythmia,RRInterval,HeartRate,Segment,Comment\n")
        for row in heartbeat_rows(beats):
            comment = row[-1].replace('"', '""')
            f.write(",".join(row[:-1]) + f',"{comment}"\n')
    _swap_in(tmp, file)


# =============================================================================
# Simple sheets (reference, progress, deployment information)
# =============================================================================
def _read_rows(file, columns):
    """Rows of a project sheet as lists of text, in the order of columns
    (matched by name; missing columns come back empty)."""
    if not os.path.isfile(file):
        return []
    with open(file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        return []
    head = [h.strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not any(x.strip() for x in r):
            continue
        out.append([setting_to_text(r[head.index(c)]) if c in head and head.index(c) < len(r)
                    else "" for c in columns])
    return out


def _write_rows(file, columns, rows):
    tmp = file + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)                           # Windows line endings, as MATLAB
        writer.writerow(columns)
        writer.writerows(rows)
    _swap_in(tmp, file)


def update_reference_sheet(project_dir, settings):
    """Replaces (or adds) this deployment's row in
    HeartRate_Reference_Settings.csv and sorts by Species, then Deployment
    (v5.0, when the review opens). The reference sheet has v5.0's columns
    only (no setupStep)."""
    from beat.core.sheets import settings_row
    file = os.path.join(project_dir, "HeartRate_Reference_Settings.csv")
    cols = SETTINGS_COLUMNS[:-1]                         # without settings.setupStep
    rows = [r for r in _read_rows(file, cols) if r[1] != settings.get("deployment")]
    rows.append(settings_row(settings)[:-1])
    rows.sort(key=lambda r: (r[0] + "\x01" + r[1]).lower())
    _write_rows(file, cols, rows)


def progress_file(project_dir):
    return os.path.join(project_dir, "HeartRate_Progress.csv")


def read_progress(project_dir, deployment):
    """(all rows, index of this deployment's row) of HeartRate_Progress.csv;
    a new empty row is added if the deployment is not in it yet."""
    rows = _read_rows(progress_file(project_dir), PROGRESS_COLUMNS)
    for k, r in enumerate(rows):
        if r[0] == deployment:
            return rows, k
    rows.append([deployment] + [""] * (len(PROGRESS_COLUMNS) - 1))
    return rows, len(rows) - 1


def write_progress(project_dir, rows):
    rows = sorted(rows, key=lambda r: r[0].lower())      # deployments in alphabetical order
    _write_rows(progress_file(project_dir), PROGRESS_COLUMNS, rows)


def percent_at(t, tag_on, tag_off):
    """How far time t is through the tag-on period, as a whole number 0-100
    (v5.0 percentAt); None if not usable."""
    if t is None or tag_on is None or tag_off is None or tag_off <= tag_on or np.isnan(t):
        return None
    v = 100 * (t - tag_on) / (tag_off - tag_on)
    return int(min(100, max(0, np.floor(v + 0.5))))


def progress_status(project_dir, deployment, last_edit, tag_on, tag_off):
    """Stage and % complete (v5.0 progressStatus). Returns a dict with
    stage ('First pass', 'Review', 'Complete'), pct (or None) and text."""
    rows, k = read_progress(project_dir, deployment)
    r = dict(zip(PROGRESS_COLUMNS, rows[k]))
    if r["ReviewComplete"].lower() == "yes":
        return {"stage": "Complete", "pct": 100, "text": "Review complete (100%)"}
    if r["FirstPassComplete"].lower() == "yes":
        stage, cp, label = "Review", r["ReviewCheckpointTime"], "First pass complete   |   Review"
    else:
        stage, cp, label = "First pass", r["CheckpointTime"], "First pass"
    try:
        cp = float(cp)
    except ValueError:
        cp = None
    point = last_edit if last_edit is not None else (cp if cp is not None else tag_on)
    pct = percent_at(point, tag_on, tag_off)
    return {"stage": stage, "pct": pct,
            "text": label if pct is None else f"{label}: {pct}%"}


def save_progress_percent(project_dir, deployment, last_edit, tag_on, tag_off):
    """At every save: this stage's % complete in the progress sheet (v5.0
    saveProgressPercent). Stages already complete get 100. Nothing else in
    the row changes; the sheet is only rewritten if something changed."""
    P = progress_status(project_dir, deployment, last_edit, tag_on, tag_off)
    rows, k = read_progress(project_dir, deployment)
    c = {name: i for i, name in enumerate(PROGRESS_COLUMNS)}
    before = list(rows[k])
    if rows[k][c["FirstPassComplete"]].lower() == "yes":
        rows[k][c["PercentageComplete"]] = "100"
    if rows[k][c["ReviewComplete"]].lower() == "yes":
        rows[k][c["ReviewPercentageComplete"]] = "100"
    if P["pct"] is not None:
        if P["stage"] == "First pass":
            rows[k][c["PercentageComplete"]] = str(P["pct"])
        elif P["stage"] == "Review":
            rows[k][c["ReviewPercentageComplete"]] = str(P["pct"])
    if rows[k] != before:
        write_progress(project_dir, rows)


def log_progress(project_dir, deployment, role, name, checkpoint, complete, comment,
                 tag_on, tag_off):
    """Save & finish session: records who / how far / complete / comment in
    the progress sheet (v5.0 logProgress). Comments are added to the end of
    the Comments column as 'date name (role): comment'."""
    rows, k = read_progress(project_dir, deployment)
    c = {n: i for i, n in enumerate(PROGRESS_COLUMNS)}
    if complete:
        pct = 100
    else:
        try:
            pct = percent_at(float(checkpoint), tag_on, tag_off)
        except ValueError:
            pct = None
    names = (["ProcessedBy", "ProcessedDate", "CheckpointTime", "FirstPassComplete",
              "PercentageComplete"] if role == "First pass" else
             ["ReviewedBy", "ReviewDate", "ReviewCheckpointTime", "ReviewComplete",
              "ReviewPercentageComplete"])
    vals = [setting_to_text(v) for v in (name, today(), checkpoint, "Yes" if complete else "No",
                                         "" if pct is None else str(pct))]
    for n, v in zip(names, vals):
        rows[k][c[n]] = v
    comment = setting_to_text(comment)
    if comment:
        entry = f"{today()} {vals[0]} ({role}): {comment}"
        old = rows[k][c["Comments"]]
        rows[k][c["Comments"]] = entry if not old else f"{old}; {entry}"
    write_progress(project_dir, rows)


# =============================================================================
# Deployment information
# =============================================================================
def arrhythmia_affected(arr):
    """Each arrhythmic beat AND the beat after it (v5.0 arrhythmiaAffected)."""
    arr = np.asarray(arr, bool)
    return arr | np.concatenate(([False], arr[:-1]))


def time_weighted_hr(rr):
    """Time-weighted mean, median and SD of heart rate (v5.0 timeWeightedHR:
    each interval's heart rate weighted by its length)."""
    rr = np.asarray(rr, float)
    rr = rr[~np.isnan(rr) & (rr > 0)]
    if rr.size == 0:
        return np.nan, np.nan, np.nan
    hr = 60 / rr
    w = rr / rr.sum()
    mean = float((w * hr).sum())
    order = np.argsort(hr, kind="stable")
    cw = np.cumsum(w[order])
    median = float(hr[order][np.argmax(cw >= 0.5)])
    sd = float(np.sqrt((w * (hr - mean) ** 2).sum()))
    return mean, median, sd


def _two(x):
    return "" if x is None or np.isnan(x) else f"{x:.2f}"


def deployment_info_row(deployment, species, tag_on, tag_off, beats, status, comments):
    """This deployment's row of HeartRate_Deployment_Information.csv (v5.0
    updateDeploymentInfo); every value as text."""
    t, cert = beats.time, beats.certainty
    np_ = beats.no_prior.copy()
    n = t.size
    if n:
        np_[0] = True
        seg = np.cumsum(np_)
        seg_dur = np.array([t[seg == s].max() - t[seg == s].min() for s in range(1, seg[-1] + 1)])
        seg_beats = np.bincount(seg)[1:].astype(float)
        rr = np.concatenate(([np.nan], np.diff(t)))
        rr[np_] = np.nan
        n_rr = int((~np.isnan(rr)).sum())
        rr[arrhythmia_affected(beats.arrhythmia)] = np.nan
        rr_use = rr[~np.isnan(rr)]
        hr = 60 / rr_use
    else:
        seg_dur = seg_beats = hr = rr_use = np.zeros(0)
        n_rr = 0
    mean_hr, med_hr, sd_hr = time_weighted_hr(rr_use)
    dur = tag_off - tag_on
    seg_min = seg_dur / 60

    def stat(f, a):
        return f(a) if a.size else np.nan

    std = lambda a: float(np.std(a, ddof=1)) if a.size > 1 else (0.0 if a.size == 1 else np.nan)
    vals = [deployment, species, status, tag_on, tag_off, round(dur / 3600, 3),
            n, int((cert == 1).sum()), int((cert == 2).sum()), int(beats.arrhythmia.sum()),
            seg_dur.size, n_rr,
            _two(stat(np.mean, seg_min)), _two(stat(np.median, seg_min)), _two(std(seg_min)),
            _two(stat(np.mean, seg_beats)), _two(stat(np.median, seg_beats)), _two(std(seg_beats)),
            _two(100 * seg_dur.sum() / dur),
            _two(mean_hr), _two(med_hr), _two(sd_hr),
            _two(stat(np.min, hr)), _two(stat(np.max, hr)), today(), comments]
    return [setting_to_text(v) for v in vals]


def update_deployment_info(project_dir, deployment, species, tag_on, tag_off, beats):
    """Replaces this deployment's row in HeartRate_Deployment_Information.csv
    (with status and comments from the progress sheet), sorted by name."""
    rows, k = read_progress(project_dir, deployment)
    r = dict(zip(PROGRESS_COLUMNS, rows[k]))
    status = ("Review complete" if r["ReviewComplete"].lower() == "yes" else
              "First pass complete" if r["FirstPassComplete"].lower() == "yes" else "In progress")
    file = os.path.join(project_dir, "HeartRate_Deployment_Information.csv")
    info = [x for x in _read_rows(file, INFO_COLUMNS) if x[0] != deployment]
    info.append(deployment_info_row(deployment, species, tag_on, tag_off, beats, status,
                                    r["Comments"]))
    info.sort(key=lambda x: x[0].lower())
    _write_rows(file, INFO_COLUMNS, info)


def where_left_off(project_dir, deployment, t_start, t_end):
    """For the popup when a saved review opens (v5.0 reviewCheckpointPopup):
    each stage's state from HeartRate_Progress.csv.
    Returns a list of dicts, one per stage (First pass, Review), with
      stage, complete (True/False), who, when, checkpoint (s, as recorded,
      or None), go_to (the checkpoint moved inside t_start..t_end, or None
      if the stage is complete or has no checkpoint), and text (one line).
    Stages with nothing recorded are left out."""
    stages = [("First pass", "ProcessedBy", "ProcessedDate", "CheckpointTime",
               "FirstPassComplete"),
              ("Review", "ReviewedBy", "ReviewDate", "ReviewCheckpointTime", "ReviewComplete")]
    rows = _read_rows(progress_file(project_dir), PROGRESS_COLUMNS)
    row = next((r for r in rows if r[0] == deployment), None)
    if row is None:
        return []
    col = {c: i for i, c in enumerate(PROGRESS_COLUMNS)}
    out = []
    for stage, by, date, cp, done in stages:
        who, when, cp_txt = row[col[by]].strip(), row[col[date]].strip(), row[col[cp]].strip()
        complete = row[col[done]].strip().lower() == "yes"
        try:
            cp_val = float(cp_txt)
        except ValueError:
            cp_val = None
        if not (who or when or cp_txt or complete):
            continue                                     # nothing recorded for this stage
        if complete:
            out.append(dict(stage=stage, complete=True, who=who, when=when, checkpoint=cp_val,
                            go_to=None, text=f"{stage}: complete."))
            continue
        go_to, note = None, ""
        if cp_val is not None and np.isfinite(cp_val):
            go_to = min(max(cp_val, t_start), t_end)
            if cp_val < t_start:
                note = f" (before tag on, so Continue shows the start)"
            elif cp_val > t_end:
                note = f" (after tag off, so Continue shows the end)"
        reached = f" reached {cp_val:.0f} s" if cp_val is not None else " (no checkpoint)"
        text = (f"{stage} (not complete): {who or 'someone'}"
                + (f" on {when}" if when else "") + reached + note + ".")
        out.append(dict(stage=stage, complete=False, who=who, when=when, checkpoint=cp_val,
                        go_to=go_to, text=text))
    return out
