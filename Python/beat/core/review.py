# =============================================================================
# beat/core/review.py: the review's beats (no windows)
# =============================================================================
# Replaces these parts of BEAT.m v5.0's REVIEW section and local functions:
#   loading a saved _Heartbeats.csv, starting from the automatic detections,
#   preplaceBreaks, enforceMinHR, buildHeartbeatTable.
#
# A review is a list of beats, each with:
#   time        - seconds (on the recording's own clock)
#   certainty   - 1 = certain (red), 2 = uncertain (green; "possible" in v5.0)
#   no_prior    - True = x: no known beat before it (RR and heart rate NaN)
#   arrhythmia  - True = orange: out of the normal rhythm (always certain)
#   comment     - text ('' = none)
# =============================================================================

import os

import numpy as np
import pandas as pd

HEARTBEAT_COLUMNS = ["Time", "Certainty", "NoPriorBeat", "Arrhythmia", "RRInterval",
                     "HeartRate", "Segment", "Comment"]


class Beats:
    """The beats of a review (arrays of equal length, in time order)."""

    def __init__(self, time, certainty=None, no_prior=None, arrhythmia=None, comment=None):
        n = len(time)
        self.time = np.asarray(time, dtype=float)
        self.certainty = (np.ones(n, dtype=int) if certainty is None
                          else np.asarray(certainty, dtype=int))
        self.no_prior = (np.zeros(n, dtype=bool) if no_prior is None
                         else np.asarray(no_prior, dtype=bool))
        self.arrhythmia = (np.zeros(n, dtype=bool) if arrhythmia is None
                           else np.asarray(arrhythmia, dtype=bool))
        self.comment = [""] * n if comment is None else list(comment)

    def __len__(self):
        return self.time.size

    def counts(self):
        """Counts for the title line: total, red, green, x, arrhythmia."""
        x = self.no_prior
        red = ~x & ~self.arrhythmia & (self.certainty == 1)
        green = ~x & ~self.arrhythmia & (self.certainty == 2)
        return len(self), int(red.sum()), int(green.sum()), int(x.sum()), int(self.arrhythmia.sum())


def heartbeats_file(project_dir, deployment):
    return os.path.join(project_dir, deployment, "Data", "Processed", f"{deployment}_Heartbeats.csv")


def load_heartbeats(file):
    """Reads a saved review (<deployment>_Heartbeats.csv), as v5.0 does.
    Files from before v5.0 have no Arrhythmia column: no arrhythmias.
    Files from before comments existed: no comments."""
    H = pd.read_csv(file, keep_default_na=True)
    comment = (H["Comment"].fillna("").astype(str).tolist() if "Comment" in H
               else [""] * len(H))
    arrhythmia = ((H["Arrhythmia"] == 1).to_numpy() if "Arrhythmia" in H
                  else np.zeros(len(H), dtype=bool))
    return Beats(H["Time"].to_numpy(), H["Certainty"].to_numpy(),
                 (H["NoPriorBeat"] == 1).to_numpy(), arrhythmia, comment)


def preplace_breaks(time, min_hr, factor, k):
    """Which beats START as x's when a review starts from the automatic
    detections (v5.0 preplaceBreaks): the first beat, plus any beat whose
    gap from the previous beat is longer than 60 / minHR s, or more than
    factor x the median of the k gaps on each side."""
    time = np.asarray(time, float)
    n = time.size
    no_prior = np.zeros(n, dtype=bool)
    if n == 0:
        return no_prior
    no_prior[0] = True
    gaps = np.diff(time)                         # gaps[j] = gap before beat j+1
    k = int(k)
    for j in range(gaps.size):
        nb = list(range(max(0, j - k), j)) + list(range(j + 1, min(gaps.size, j + k + 1)))
        typical = np.median(gaps[nb]) if nb else np.nan
        if gaps[j] > 60 / min_hr or gaps[j] > factor * typical:
            no_prior[j + 1] = True
    return no_prior


def enforce_min_hr(time, no_prior, min_hr):
    """Any beat whose gap from the previous beat is longer than 60 / minHR s
    becomes an x (v5.0 enforceMinHR). Only adds x's. Returns (no_prior,
    number of x's added)."""
    no_prior = np.asarray(no_prior, bool).copy()
    if len(time) < 2 or not min_hr or min_hr <= 0:
        return no_prior, 0
    long_gap = np.concatenate(([False], np.diff(np.asarray(time, float)) > 60 / min_hr))
    n_new = int((long_gap & ~no_prior).sum())
    no_prior[long_gap] = True
    return no_prior, n_new


def from_detection(beat_times, settings):
    """A review starting from the automatic detections: all red, the
    pre-placed x's, no arrhythmias, no comments (as v5.0)."""
    t = np.asarray(beat_times, float)
    no_prior = preplace_breaks(t, settings["minHR"], settings["breakFactor"],
                               settings["breakNeighbors"])
    return Beats(t, no_prior=no_prior)


def heart_rates(beats):
    """RR interval (s) and heart rate (bpm) of each beat; NaN for x's
    (as in the Heartbeats sheet)."""
    rr = np.concatenate(([np.nan], np.diff(beats.time)))
    rr[beats.no_prior] = np.nan
    return rr, 60 / rr


# -----------------------------------------------------------------------------
# Changing the tag on/off times of a deployment that has a review
# (v5.0: Adjust tag on/off - confirmTagAdjust and detectAddedParts)
# -----------------------------------------------------------------------------
ADDED_MARGIN_S = 120         # data used either side of an added part (v5.0)
DUPLICATE_S = 0.2            # a new beat this close to an existing one is dropped (v5.0)


def outside_count(beats, on, off):
    """How many beats fall outside the tag-on period on..off."""
    return int(((beats.time < on) | (beats.time > off)).sum())


def added_parts(old_on, old_off, new_on, new_off):
    """The parts of the new tag-on period that were outside the old one,
    as (from, to) pairs in s."""
    parts = []
    if new_on < old_on:
        parts.append((new_on, min(old_on, new_off)))
    if new_off > old_off:
        parts.append((max(old_off, new_on), new_off))
    return parts


def adjust_tag_period(beats, new_on, new_off, parts, t, x, fs, settings, detect):
    """The review after a tag on/off change (v5.0):
      - beats outside new_on..new_off are removed;
      - every beat inside is kept exactly as it is (colour, x, arrhythmia,
        comment);
      - each ADDED part gets automatic detections (detect = the detector,
        run with ADDED_MARGIN_S of data either side, keeping only beats
        inside the part), as a new review would (red, with pre-placed x's
        among themselves); a new beat within DUPLICATE_S of an existing one
        is dropped.
    t, x: times and filtered ECG of the NEW tag-on period.
    Returns (new Beats, number removed, number added)."""
    keep = (beats.time >= new_on) & (beats.time <= new_off)
    n_removed = int((~keep).sum())
    kept = Beats(beats.time[keep], beats.certainty[keep], beats.no_prior[keep],
                 beats.arrhythmia[keep], [c for c, k in zip(beats.comment, keep) if k])
    new_t = []
    for a, b in parts:
        sel = (t >= a - ADDED_MARGIN_S) & (t <= b + ADDED_MARGIN_S)
        if sel.sum() < 2:
            continue
        found, _, _ = detect(t[sel], x[sel], fs, settings)
        ft = found["Time"].to_numpy()
        new_t.extend(ft[(ft >= a) & (ft <= b)])
    new_t = np.asarray(sorted(new_t), float)
    if kept.time.size and new_t.size:            # drop near-duplicates of existing beats
        idx = np.searchsorted(kept.time, new_t)
        near = np.full(new_t.size, np.inf)
        for j in (idx - 1, idx):
            ok = (j >= 0) & (j < kept.time.size)
            near[ok] = np.minimum(near[ok], np.abs(kept.time[j[ok]] - new_t[ok]))
        new_t = new_t[near >= DUPLICATE_S]
    added = from_detection(new_t, settings)
    time = np.concatenate((kept.time, added.time))
    order = np.argsort(time, kind="stable")
    merged = Beats(time[order],
                   np.concatenate((kept.certainty, added.certainty))[order],
                   np.concatenate((kept.no_prior, added.no_prior))[order],
                   np.concatenate((kept.arrhythmia, added.arrhythmia))[order],
                   [(kept.comment + added.comment)[i] for i in order])
    return merged, n_removed, int(new_t.size)


# -----------------------------------------------------------------------------
# Extreme beats (v5.0: extremeHeartRates, extremeRecompute, extremeFlags,
# extremeShow, extremeYClip)
# -----------------------------------------------------------------------------
def arrhythmia_affected(arr):
    """Each arrhythmic beat AND the beat after it."""
    arr = np.asarray(arr, bool)
    return arr | np.concatenate(([False], arr[:-1]))


def extreme_heart_rates(beats):
    """Heart rate of each beat (60 / the gap before it), NaN for x's,
    arrhythmias and the beat after each: these never count as extreme."""
    _, hr = heart_rates(beats)
    hr = hr.copy()
    hr[arrhythmia_affected(beats.arrhythmia)] = np.nan
    return hr


def extreme_cutoffs(hr, in_range, mode, pct, num):
    """(slow cut-off, fast cut-off) in bpm: the (pct/2)% slowest and
    fastest beats with a heart rate (mode 'pct'), or the num/2 slowest and
    fastest (mode 'num'), among the beats in_range. At least 1 at each end
    when there are beats; never more than half at each end. Beats AT a
    cut-off count too."""
    v = np.sort(hr[~np.isnan(hr) & in_range])
    if mode == "num":
        n_each = int(np.floor(num / 2 + 0.5))
    else:
        n_each = int(np.floor(v.size * pct / 200 + 0.5))
    if v.size:
        n_each = max(n_each, 1)
    n_each = min(n_each, v.size // 2)
    if n_each < 1:
        return -np.inf, np.inf
    return float(v[n_each - 1]), float(v[-n_each])


def extreme_flags(beats, low, high, in_range, which="extreme", certainty=None):
    """(which beats are flagged, number slow, number fast).
    which = "extreme": the slowest and fastest beats; certainty = 1 or 2
      keeps only the red (certain) or green (uncertain) ones among them (the
      cut-offs stay those of all beats);
    which = "arrhythmia" / "uncertain": every gold circle or x / every green
      circle in range instead (all counted as 'slow')."""
    if which == "arrhythmia":
        flag = beats.arrhythmia & in_range
        return flag, int(flag.sum()), 0
    if which == "uncertain":                      # as the green count (Beats.counts)
        flag = (beats.certainty == 2) & ~beats.no_prior & ~beats.arrhythmia & in_range
        return flag, int(flag.sum()), 0
    if certainty is not None:
        in_range = in_range & (beats.certainty == certainty)
    hr = extreme_heart_rates(beats)
    with np.errstate(invalid="ignore"):
        slow = (hr <= low) & in_range
        fast = (hr >= high) & in_range
    return slow | fast, int(slow.sum()), int(fast.sum())


EXTREME_BEATS_EACH_SIDE = 5   # typical beats shown either side of the beat being checked


def extreme_half_width(beats, k):
    """Half the view width (s) for checking beat k: 5 x the typical RR
    nearby (median RR within 30 s, x's left out), so about 5 beats show on
    each side (v5.0 used 3; Cameron: more context), widened so the previous
    beat is in view (1.15 x its own RR), between 0.5 and 30 s."""
    rr, _ = heart_rates(beats)
    near = (np.abs(beats.time - beats.time[k]) <= 30) & ~np.isnan(rr)
    typ = float(np.median(rr[near])) if near.any() else 2.0
    own = 0.0 if np.isnan(rr[k]) else float(rr[k])
    return min(max(EXTREME_BEATS_EACH_SIDE * typ, 1.15 * own, 0.5), 30.0)
