# =============================================================================
# beat/core/detection.py: automatic R-wave detection (shape and rhythm)
# =============================================================================
# A line-by-line translation of BEAT.m v5.0's automatic detection:
#   detectBeats (candidate peaks and their measurements), shapeRhythmConstants,
#   detectShapeRhythm, shapeRhythmPass, slopeShapes, beatTemplates,
#   rhythmChain, localBeatInterval, beatConfidence, offRhythm.
# Nothing was changed or improved: the aim is the SAME beats as v5.0
# (checked beat for beat with tests/check_detection.py against MATLAB's own
# results). See BEAT.m v5.0 for the full description of each step; the
# short version:
#   1) every peak that stands out at least a little gets a starting score
#   2) rhythm chain: the series of peaks with the best total score and a
#      steady rhythm (between 60/maxHR and 60/minHR s apart)
#   3) the deployment's typical beat SHAPE and height are learned locally
#   4) every peak is scored again by its shape match, and the chain is run
#      again with a local heart-rate estimate
#   5) step 4 again, learning from the most confident beats
#   6) unsure beats are dropped (Strictness), then oversized peaks
#
# MATLAB DETAILS COPIED ON PURPOSE (so results match exactly):
#   - findpeaks: a flat-topped peak is placed at its FIRST sample; a peak
#     must stand out by MinPeakProminence; with 'halfheight' widths, peaks
#     below zero are dropped and each width is cut off at the lowest point
#     between the peak and its neighbouring peaks.
#   - round() rounds halves away from zero (Python's round() does not).
#   - movmedian / movmean shrink their window at the ends.
#   - interp1 'nearest' with 'extrap'.
#   - numbering: MATLAB's sample numbers start at 1. Here positions start
#     at 0, and the Index column of the results is +1 so it equals MATLAB's.
# Slow loops (peak widths, rhythm chain) are compiled with numba (@njit).
# =============================================================================

import sys

import numpy as np
import pandas as pd
from scipy import signal
# numba keeps its compiled loops in a cache next to this file, so they are
# compiled only once. Inside the packaged app (sys.frozen) there is no .py
# file to cache next to, so it compiles once each time the app starts.
NUMBA_CACHE = not getattr(sys, "frozen", False)
try:
    from numba import njit          # compiles the slow loops (installed with BEAT)
except ImportError:                 # without numba the same code runs, just slower
    def njit(*args, **kwargs):
        return args[0] if args and callable(args[0]) else (lambda f: f)

from beat.core.filtering import fill_missing_linear

EPS = np.finfo(float).eps          # MATLAB's eps (2.2e-16)


# =============================================================================
# shapeRhythmConstants: fixed values (not settings), as in v5.0
# =============================================================================
K = dict(
    looseShare=0.5,       # candidates need this share of Stands-out / Steepness
    rhythmWeight=2,       # cost of an interval out of step with the one before
    breakCost=2,          # cost of ending a chain and starting a new one
    shapeHalfMs=80,       # shape = slope within this many ms either side of the tip
    shapeWeight=6,        # score: shape (main term)
    heightWeight=0.5,     # score: penalty beyond 2x the local beat height
    standOutWeight=0.5,   # score: a little of the starting score
    templateWinS=60,      # templates from seed beats within +- this many s
    rateWeight=2,         # heart-rate anchor weight
    rateMinWinS=30,       # heart-rate estimate window: 6 beat intervals,
    rateMaxWinS=60,       #   kept between these (s)
    rateHalfShare=0.35,   # a half/third of the interval wins if this tall
    confSlot=0.35,        # competitors: within +- this share of the interval
    confWeight=2,         # off-rhythm penalty when comparing competitors
    refineConf=2,         # confidence needed to be a seed of the final pass
)


# =============================================================================
# Small MATLAB equivalents
# =============================================================================
def mround(v):
    """MATLAB's round(): halves go away from zero (2.5 -> 3, -2.5 -> -3)."""
    v = np.asarray(v, dtype=float)
    return np.sign(v) * np.floor(np.abs(v) + 0.5)


def movmedian(a, k):
    """MATLAB movmedian(a, k) with shrinking ends."""
    n = len(a)
    before = k // 2
    after = k // 2 if k % 2 else k // 2 - 1
    return np.array([np.median(a[max(0, i - before):min(n, i + after + 1)]) for i in range(n)])


def movmean(a, k):
    """MATLAB movmean(a, k) with shrinking ends."""
    n = len(a)
    before = k // 2
    after = k // 2 if k % 2 else k // 2 - 1
    c = np.concatenate(([0.0], np.cumsum(a)))
    lo = np.maximum(np.arange(n) - before, 0)
    hi = np.minimum(np.arange(n) + after + 1, n)
    return (c[hi] - c[lo]) / (hi - lo)


def interp_nearest(xg, yg, xq):
    """MATLAB interp1(xg, yg, xq, 'nearest', 'extrap'): the value at the
    nearest grid point (a query exactly halfway takes the later one)."""
    xg, yg, xq = np.asarray(xg, float), np.asarray(yg, float), np.asarray(xq, float)
    if xg.size == 1:
        return np.full(xq.shape, yg[0])
    i = np.clip(np.searchsorted(xg, xq, side="right"), 1, xg.size - 1)
    left = xg[i - 1]
    right = xg[i]
    take_right = (xq - left) >= (right - xq)
    return np.where(take_right, yg[i], yg[i - 1])


def _local_maxima(y):
    """findpeaks' peaks: samples higher than both neighbours; a flat top
    counts once, at its first sample. Never the first or last sample."""
    keep = np.r_[True, y[1:] != y[:-1]]          # first sample of each run of equal values
    it = np.flatnonzero(keep)
    s = np.sign(np.diff(y[it]))
    return it[1 + np.flatnonzero(np.diff(s) < 0)]


@njit(cache=NUMBA_CACHE)
def _half_height_widths(y, peaks, borders_left, borders_right):
    """Width (in samples) at half the peak height: between the points where
    the signal crosses that level on each side (linear interpolation),
    cut off at the borders."""
    out = np.empty(peaks.size)
    for k in range(peaks.size):
        p = peaks[k]
        ref = y[p] / 2
        i = p
        while i > borders_left[k] and y[i] > ref:
            i -= 1
        xl = i + (ref - y[i]) / (y[i + 1] - y[i]) if y[i] < ref else float(i)
        j = p
        while j < borders_right[k] and y[j] > ref:
            j += 1
        xr = j - (ref - y[j]) / (y[j - 1] - y[j]) if y[j] < ref else float(j)
        out[k] = xr - xl
    return out


def find_peaks_matlab(y, min_prominence):
    """MATLAB [pks, locs, w, p] = findpeaks(y, 'MinPeakProminence', minP,
    'WidthReference', 'halfheight'). Returns positions (from 0), heights,
    widths (samples) and prominences."""
    pk = _local_maxima(y)
    # Prominence: height above the higher of the two lowest points between
    # the peak and the nearest higher sample on each side (or the signal's
    # end). scipy's peak_prominences uses exactly findpeaks' definition.
    prom = signal.peak_prominences(y, pk)[0]
    ok = prom >= min_prominence
    pk, prom = pk[ok], prom[ok]
    # Width borders: the lowest point between neighbouring peaks (first one if tied)
    lows = np.array([a + np.argmin(y[a:b + 1]) for a, b in zip(pk[:-1], pk[1:])], dtype=np.int64)
    left = np.concatenate(([0], lows)).astype(np.int64)
    right = np.concatenate((lows, [y.size - 1])).astype(np.int64)
    pos = y[pk] > 0                                # halfheight: peaks below zero are dropped
    pk, prom, left, right = pk[pos], prom[pos], left[pos], right[pos]
    width = _half_height_widths(y, pk, left, right)
    return pk, y[pk], width, prom


# =============================================================================
# detectBeats: every peak and its measurements (only "cand" is used in v5.0)
# =============================================================================
def measure_peaks(t, x, fs, s):
    """Every peak with its measurements (v5.0 detectBeats steps 1-3):
    Time, Index (MATLAB numbering), Height, Prominence, StandOut, Steepness,
    WidthMs, GapBefore, GapAfter."""
    # 1) Typical background size, second by second
    dx = np.concatenate(([0.0], np.diff(x))) * fs
    block = int(mround(fs))
    n_blocks = x.size // block
    n_use = n_blocks * block
    amp_noise = np.median(np.abs(x[:n_use]).reshape(n_blocks, block), axis=1)
    slope_noise = np.median(np.abs(dx[:n_use]).reshape(n_blocks, block), axis=1)
    n_win = max(1, int(mround(s["noiseWindowS"])))
    amp_noise = movmedian(amp_noise, n_win)
    slope_noise = movmedian(slope_noise, n_win)
    block_time = t[0] + (np.arange(1, n_blocks + 1) - 0.5) * block / fs

    # 2) Every upward peak
    min_prom = 0.5 * np.median(amp_noise)
    idx, height, width, prom = find_peaks_matlab(x, min_prom)

    # 3) Measurements
    pk_time = t[idx]
    noise_amp = interp_nearest(block_time, amp_noise, pk_time)
    noise_slope = interp_nearest(block_time, slope_noise, pk_time)
    half = max(1, int(mround(s["maxWidthMs"] / 2 / 1000 * fs)))
    win = np.clip(idx[:, None] + np.arange(-half, half + 1), 0, dx.size - 1)
    pk_slope = np.abs(dx[win]).max(axis=1)
    gaps = np.diff(pk_time)
    return pd.DataFrame({
        "Time": pk_time, "Index": idx + 1, "Height": height, "Prominence": prom,
        "StandOut": prom / noise_amp, "Steepness": pk_slope / noise_slope,
        "WidthMs": width / fs * 1000,
        "GapBefore": np.concatenate(([np.nan], gaps)),
        "GapAfter": np.concatenate((gaps, [np.nan])),
    })


# =============================================================================
# rhythmChain (dynamic programming; compiled with numba for speed)
# =============================================================================
@njit(cache=NUMBA_CACHE)
def _rhythm_chain(tc, sc, min_gap, max_gap, rhythm_weight, break_cost, rr_exp, use_rate, rate_weight):
    n = tc.size
    best = np.full(n, -np.inf)
    prev = np.zeros(n, dtype=np.int64)     # MATLAB numbering: 0 = start, negative = after a break
    rr_in = np.full(n, np.nan)
    run_val = 0.0
    run_idx = 0
    done = 0
    lo = 1                                 # MATLAB numbering (1-based) kept inside this loop
    for j1 in range(1, n + 1):
        j = j1 - 1
        while done < n and tc[done] < tc[j] - max_gap:
            done += 1
            if best[done - 1] > run_val:
                run_val = best[done - 1]
                run_idx = done
        if run_idx > 0:
            v = run_val - break_cost + sc[j]
            pj = -run_idx
        else:
            v = sc[j]
            pj = 0
        r = np.nan
        while lo < j1 and tc[lo - 1] < tc[j] - max_gap:
            lo += 1
        m_best = -np.inf
        a_best = -1
        r_best = np.nan
        for i1 in range(lo, j1):
            i = i1 - 1
            rr = tc[j] - tc[i]
            if rr < min_gap:
                continue
            cost = rhythm_weight * np.log(rr / rr_in[i]) ** 2
            if np.isnan(cost):
                cost = 0.0
            if use_rate and not np.isnan(rr_exp[j]):
                cost = cost + rate_weight * np.log(rr / rr_exp[j]) ** 2
            val = best[i] - cost + sc[j]
            if val > m_best:               # first maximum, as MATLAB's max
                m_best = val
                a_best = i1
                r_best = rr
        if a_best > 0 and m_best > v:
            v = m_best
            pj = a_best
            r = r_best
        best[j] = v
        prev[j] = pj
        rr_in[j] = r
    chosen = np.zeros(n, dtype=np.bool_)
    if n == 0:
        return chosen
    k = int(np.argmax(best)) + 1           # first maximum
    while k > 0:
        chosen[k - 1] = True
        p = prev[k - 1]
        k = -p if p < 0 else p
    return chosen


def rhythm_chain(tc, sc, min_gap, max_gap, rhythm_weight, break_cost, rr_exp=None, rate_weight=0.0):
    """v5.0 rhythmChain: True for the candidates on the best chain."""
    use_rate = rr_exp is not None and rate_weight > 0
    rr = np.asarray(rr_exp, float) if rr_exp is not None else np.zeros(len(tc))
    return _rhythm_chain(np.asarray(tc, float), np.asarray(sc, float), float(min_gap),
                         float(max_gap), float(rhythm_weight), float(break_cost), rr,
                         use_rate, float(rate_weight))


# =============================================================================
# slopeShapes, beatTemplates, localBeatInterval, beatConfidence
# =============================================================================
def slope_shapes(x, fs, idx, half_ms):
    """Shape of each candidate: the slope within half_ms either side of the
    tip, average removed, scaled to length 1 (one row each). idx from 0."""
    dx = np.concatenate(([0.0], np.diff(x))) * fs
    h = max(1, int(mround(half_ms / 1000 * fs)))
    W = np.clip(np.asarray(idx)[:, None] + np.arange(-h, h + 1), 0, dx.size - 1)
    D = dx[W]
    D = D - D.mean(axis=1, keepdims=True)
    return D / np.maximum(np.sqrt((D ** 2).sum(axis=1, keepdims=True)), EPS)


def beat_templates(tc, D, prom, use, t0, t1, win_s):
    """Local typical shape (T) and height (Hm) every 30 s, and which one
    each candidate uses (gi, from 0)."""
    gT = np.arange(t0, t1 + 30 + 1e-9 * max(1.0, abs(t1)), 30.0)   # MATLAB t0:30:t1+30
    gT = gT[gT <= t1 + 30 + 1e-9 * max(1.0, abs(t1))]
    T = np.zeros((gT.size, D.shape[1]))
    Hm = np.full(gT.size, np.nan)
    all_shape = D[use].mean(axis=0)
    all_h = np.median(prom[use])
    for g in range(gT.size):
        near = use & (np.abs(tc - gT[g]) <= win_s)
        if near.sum() >= 5:
            T[g] = D[near].mean(axis=0)
            Hm[g] = np.median(prom[near])
        else:
            T[g] = all_shape
            Hm[g] = all_h
    T = T / np.maximum(np.sqrt((T ** 2).sum(axis=1, keepdims=True)), EPS)
    gi = np.clip(mround((tc - gT[0]) / 30) + 1, 1, gT.size).astype(int) - 1
    return T, Hm, gi


def local_beat_interval(tc, w, t0, t1, min_gap, max_gap, win_s, half_share):
    """Typical beat interval every 5 s (from how beat-shaped peaks repeat)."""
    gT = np.arange(t0, t1 + 1e-9 * max(1.0, abs(t1)), 5.0)
    gT = gT[gT <= t1 + 1e-9 * max(1.0, abs(t1))]
    rr = np.full(gT.size, np.nan)
    bin_w = 0.02
    lag_max = min(max_gap, win_s / 2)
    nb = int(np.ceil(lag_max / bin_w))
    keep = w > 0
    tc, w = tc[keep], w[keep]
    n = tc.size
    lo, hi = 0, 0                     # window = tc[lo:hi]
    for g in range(gT.size):
        a, b = gT[g] - win_s / 2, gT[g] + win_s / 2
        while lo < n and tc[lo] < a:
            lo += 1
        while hi < n and tc[hi] <= b:
            hi += 1
        if hi - lo < 4:
            continue
        ts, ws = tc[lo:hi], w[lo:hi]
        L = ts[None, :] - ts[:, None]                 # MATLAB ts' - ts
        Wp = ws[:, None] * ws[None, :]
        ok = (L >= min_gap) & (L <= lag_max)
        if not ok.any():
            continue
        # MATLAB accumarray goes through the pairs column by column
        Lo, Wo = L.T[ok.T], Wp.T[ok.T]
        bins = np.minimum(np.ceil(Lo / bin_w), nb).astype(int) - 1
        A = np.zeros(nb)
        np.add.at(A, bins, Wo)
        A = movmean(A, 5)
        i_max = int(np.argmax(A))
        a_max = A[i_max]
        if a_max <= 0:
            continue
        best_bin = i_max + 1                          # MATLAB numbering
        i_max1 = i_max + 1
        for dv in (3, 2):
            i2 = int(mround(i_max1 / dv))
            if i2 * bin_w >= min_gap:
                rng = np.arange(max(1, i2 - 2), min(nb, i2 + 2) + 1)
                if A[rng - 1].max() >= half_share * a_max:
                    best_bin = rng[int(np.argmax(A[rng - 1]))]
                    break
        rr[g] = (best_bin - 0.5) * bin_w
    return rr, gT


def _off_rhythm(tt, tc, p, q, rr_ref):
    c = np.zeros(np.shape(tt))
    if p is not None:
        c = c + np.log(np.maximum(tt - tc[p], EPS) / rr_ref) ** 2
    if q is not None:
        c = c + np.log(np.maximum(tc[q] - tt, EPS) / rr_ref) ** 2
    return c


def beat_confidence(tc, sc, chosen, rr_exp, max_gap):
    """Confidence of each chosen beat (NaN for the others)."""
    n = tc.size
    conf = np.full(n, np.nan)
    idx = np.flatnonzero(chosen)
    for m, j in enumerate(idx):
        p = idx[m - 1] if m > 0 and tc[j] - tc[idx[m - 1]] <= max_gap else None
        q = idx[m + 1] if m < idx.size - 1 and tc[idx[m + 1]] - tc[j] <= max_gap else None
        if p is not None and q is not None:
            rr_ref = (tc[q] - tc[p]) / 2
        elif rr_exp is not None and not np.isnan(rr_exp[j]):
            rr_ref = rr_exp[j]
        elif p is not None:
            rr_ref = tc[j] - tc[p]
        elif q is not None:
            rr_ref = tc[q] - tc[j]
        else:
            conf[j] = np.inf
            continue
        lo = tc[j] - K["confSlot"] * rr_ref
        hi = tc[j] + K["confSlot"] * rr_ref
        if p is not None:
            lo = max(lo, tc[p])
        if q is not None:
            hi = min(hi, tc[q])
        kk = np.flatnonzero((tc > lo) & (tc < hi))
        kk = kk[kk != j]
        if kk.size == 0:
            conf[j] = np.inf
            continue
        fit_j = sc[j] - K["confWeight"] * _off_rhythm(tc[j], tc, p, q, rr_ref)
        fit_k = sc[kk] - K["confWeight"] * _off_rhythm(tc[kk], tc, p, q, rr_ref)
        conf[j] = fit_j - fit_k.max()
    return conf


def shape_rhythm_pass(tc, D, prom, sc0, seeds, seeds1, t0, t1, min_gap, max_gap, s):
    """One shape pass (v5.0 shapeRhythmPass). Returns (chosen, confidence)."""
    T, Hm, gi = beat_templates(tc, D, prom, seeds, t0, t1, K["templateWinS"])
    r = (D * T[gi]).sum(axis=1)
    h_ratio = np.abs(np.log2(prom / Hm[gi]))
    height_pen = K["heightWeight"] * np.maximum(0, h_ratio - 1)
    sc = K["shapeWeight"] * (r - s["shapeCutoff"]) - height_pen + K["standOutWeight"] * sc0

    d = np.diff(tc[seeds1])
    d = d[d <= max_gap]
    typ_rr = 60 / np.sqrt(s["minHR"] * s["maxHR"]) if d.size == 0 else np.median(d)
    win_s = min(max(6 * typ_rr, K["rateMinWinS"]), K["rateMaxWinS"])
    w = np.maximum(r - s["shapeCutoff"], 0)
    rr_grid, grid_t = local_beat_interval(tc, w, t0, t1, min_gap, max_gap, win_s,
                                          K["rateHalfShare"])
    if grid_t.size > 1:
        rr_exp = interp_nearest(grid_t, rr_grid, tc)
    else:
        rr_exp = np.full(tc.shape, rr_grid[0])

    chosen = rhythm_chain(tc, sc, min_gap, max_gap, K["rhythmWeight"], K["breakCost"],
                          rr_exp, K["rateWeight"])
    conf = beat_confidence(tc, sc, chosen, rr_exp, max_gap)
    return chosen, conf


# =============================================================================
# detectShapeRhythm: the detector
# =============================================================================
def detect_shape_rhythm(t, x, fs, s):
    """Automatic R-wave detection on the filtered ECG x (times t, rate fs),
    with the detection settings in s (minHR, maxHR, strictness,
    shapeCutoff, minStandOut, minSteepness, maxWidthMs, noiseWindowS,
    maxRelSize, nNeighbors).
    Returns (beats, cand, n_oversized): the detected beats and every peak
    (tables with the same columns as v5.0, plus IsBeat and Oversized), and
    how many beats were removed as oversized."""
    t = np.asarray(t, dtype=float)
    x, _ = fill_missing_linear(x)           # detection cannot run over gaps

    # 1) Candidates and starting scores
    cand = measure_peaks(t, x, fs, s)
    cand["IsBeat"] = False
    cand["Oversized"] = False
    is_cand = ((cand["StandOut"] >= K["looseShare"] * s["minStandOut"]) &
               (cand["Steepness"] >= K["looseShare"] * s["minSteepness"]) &
               (cand["WidthMs"] <= s["maxWidthMs"] / K["looseShare"])).to_numpy()
    rows = np.flatnonzero(is_cand)
    c = cand.iloc[rows]
    tc = c["Time"].to_numpy()
    prom_c = c["Prominence"].to_numpy()
    if tc.size < 2:
        return cand[cand["IsBeat"]], cand, 0
    sc0 = (np.log(c["StandOut"].to_numpy() / s["minStandOut"]) +
           0.5 * np.log(c["Steepness"].to_numpy() / s["minSteepness"]))
    min_gap = 60 / s["maxHR"]
    max_gap = 60 / s["minHR"]

    # 2) Pass 1: rhythm chain on the starting scores
    chosen1 = rhythm_chain(tc, sc0, min_gap, max_gap, K["rhythmWeight"], K["breakCost"])
    seeds1 = chosen1 & (sc0 > 0)
    if seeds1.sum() < 3:
        seeds1 = chosen1

    if seeds1.sum() < 3:
        chosen = chosen1
    else:
        # 3) Shapes; 4) pass 2; 5) pass 3 (refine); 6) strictness
        D = slope_shapes(x, fs, c["Index"].to_numpy() - 1, K["shapeHalfMs"])
        chosen, conf = shape_rhythm_pass(tc, D, prom_c, sc0, seeds1, seeds1,
                                         t[0], t[-1], min_gap, max_gap, s)
        seeds2 = chosen & (conf >= K["refineConf"])
        if seeds2.sum() >= 3:
            chosen, conf = shape_rhythm_pass(tc, D, prom_c, sc0, seeds2, seeds1,
                                             t[0], t[-1], min_gap, max_gap, s)
        chosen = chosen & ~(conf < s["strictness"])

    # 7) Oversized
    beat_idx = np.flatnonzero(chosen)
    prom = prom_c[beat_idx]
    k = int(s["nNeighbors"])
    nB = beat_idx.size
    neighbour_med = np.full(nB, np.nan)
    for b in range(nB):
        nb = list(range(max(0, b - k), b)) + list(range(b + 1, min(nB, b + k + 1)))
        if nb:
            neighbour_med[b] = np.median(prom[nb])
    too_big = prom > s["maxRelSize"] * neighbour_med
    n_oversized = int(too_big.sum())
    cand.loc[rows[beat_idx[too_big]], "Oversized"] = True
    cand.loc[rows[beat_idx[~too_big]], "IsBeat"] = True
    beats = cand[cand["IsBeat"]].reset_index(drop=True)
    return beats, cand, n_oversized
