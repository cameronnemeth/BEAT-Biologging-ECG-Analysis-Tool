# =============================================================================
# beat/core/review.py: the review's beats (no windows)
# =============================================================================
# Replaces these parts of BEAT.m v5.0's REVIEW section and local functions:
#   loading a saved _Heartbeats.csv, starting from the automatic detections,
#   preplaceBreaks, enforceMinHR, buildHeartbeatTable.
#
# A review is a list of beats, each with:
#   time        - seconds (on the recording's own clock)
#   certainty   - 1 = certain (red), 2 = possible (green)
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
