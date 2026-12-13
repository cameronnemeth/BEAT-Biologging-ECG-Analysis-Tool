# =============================================================================
# beat/core/filtering.py: cropping to the tag-on period and filtering the ECG
# =============================================================================
# Replaces from BEAT.m v5.0: the crop at the end of OVERVIEW PLOT AND TAG
# ON/OFF, and the FILTERING section's filterECG (without the polarity
# suggestion, which Cameron decided to drop: inverting is judged by eye).
#
# The filter: a Butterworth band-pass from highPassHz to lowPassHz, run
# forward and then backward ("zero-phase"), so filtered peaks stay at the
# same times as the raw peaks. The raw ECG is never changed. Missing values
# (NaN) are filled in (straight lines) for the filter, then put back.
#
# MATCHING MATLAB EXACTLY: MATLAB's filtfilt runs the filter one
# "second-order section" at a time (forward and backward for each, with
# mirrored samples added at both ends: 3 x the filter order, e.g. 24 for
# order 4, which is 8 poles), while Python's usual sosfiltfilt
# runs all sections forward and then all backward, with longer padding.
# Away from the ends the two agree, but the first and last seconds differ
# slightly. matlab_filtfilt() below copies MATLAB's way, step by step, so
# the filtered ECG matches v5.0 everywhere (checked with tests/check_filter.py).
# =============================================================================

import numpy as np
from scipy import signal



def crop_to_tag_on(data, tag_on, tag_off):
    """The samples from tag on to tag off, inclusive, with the original
    times kept (v5.0: keep = data.Time >= tagOn & data.Time <= tagOff)."""
    keep = (data["Time"] >= tag_on) & (data["Time"] <= tag_off)
    return data.loc[keep].reset_index(drop=True)      # reset_index: rows numbered 0, 1, 2, ...


def check_cutoffs(fs, high_pass_hz, low_pass_hz):
    """Raises an error with a plain message if the cutoffs cannot work."""
    nyq = fs / 2                     # highest frequency the data can hold
    if not (0 < high_pass_hz < low_pass_hz < nyq):
        raise ValueError(f"Check filter cutoffs: need 0 < High-pass < Low-pass < {nyq:g} Hz.")


def design_bandpass(fs, high_pass_hz, low_pass_hz, order):
    """The band-pass filter as second-order sections plus an overall gain,
    like MATLAB's [z,p,k] = butter(order, [hp lp]/nyq, 'bandpass');
    [sos, g] = zp2sos(z, p, k). Returns (sos, g)."""
    check_cutoffs(fs, high_pass_hz, low_pass_hz)
    nyq = fs / 2
    z, p, k = signal.butter(int(order), [high_pass_hz / nyq, low_pass_hz / nyq],
                            btype="bandpass", output="zpk")
    sos = signal.zpk2sos(z, p, 1.0)          # sections without the gain...
    return sos, k                            # ...and the gain kept separately, as MATLAB does


def matlab_filtfilt(sos, g, x):
    """Zero-phase filtering done exactly the way MATLAB's filtfilt(sos, g, x)
    does it: each section in turn is run forward and backward, on the
    signal with NFACT mirrored samples added at both ends ("odd" mirror
    around the end values), starting from MATLAB's steady-state initial
    conditions. The gain g is applied once per direction (g squared).
    The number of mirrored samples per end is 3 x the filter order
    (2 per section), which was found to reproduce MATLAB R2026a exactly
    (tests/check_filter.py)."""
    y = np.asarray(x, dtype=np.float64)
    n = 3 * 2 * len(sos)
    if y.size <= 3 * n:
        raise ValueError("The signal is too short to filter.")
    for b, a in zip(sos[:, :3], sos[:, 3:]):
        zi = signal.lfilter_zi(b, a)                 # MATLAB's zi for this section
        # MATLAB: y = [2*y(1)-y(nfact+1:-1:2); y; 2*y(end)-y(end-1:-1:end-nfact)]
        y = np.concatenate((2 * y[0] - y[n:0:-1], y, 2 * y[-1] - y[-2:-n - 2:-1]))
        y, _ = signal.lfilter(b, a, y, zi=zi * y[0])   # forward
        y = y[::-1]                                     # reverse
        y, _ = signal.lfilter(b, a, y, zi=zi * y[0])   # forward again (= backward)
        # MATLAB: y = y(end-nfact:-1:nfact+1): un-reverse and drop the padding
        y = y[len(y) - n - 1:n - 1:-1]
    return y * g * g


def fill_missing_linear(x):
    """Fills NaN values with straight lines between the neighbouring values,
    and straight-line extrapolation at the ends (like MATLAB's
    fillmissing(x, 'linear')). Returns (filled copy, where the NaNs were)."""
    x = np.asarray(x, dtype=np.float64)
    missing = np.isnan(x)
    if not missing.any():
        return x.copy(), missing
    good = np.flatnonzero(~missing)
    if good.size < 2:
        raise ValueError("The ECG has fewer than 2 values that are not missing.")
    filled = x.copy()
    idx = np.flatnonzero(missing)
    filled[idx] = np.interp(idx, good, x[good])     # in between: straight lines
    # Ends: extend the line through the first two / last two good values
    lo, hi = idx[idx < good[0]], idx[idx > good[-1]]
    if lo.size:
        slope = (x[good[1]] - x[good[0]]) / (good[1] - good[0])
        filled[lo] = x[good[0]] + slope * (lo - good[0])
    if hi.size:
        slope = (x[good[-1]] - x[good[-2]]) / (good[-1] - good[-2])
        filled[hi] = x[good[-1]] + slope * (hi - good[-1])
    return filled, missing


def filter_ecg(ecg, fs, high_pass_hz, low_pass_hz, order, invert):
    """The filtered copy of the ECG (v5.0: filterECG). The input is never
    changed. If invert is True the filtered copy is flipped (R waves up)."""
    filled, missing = fill_missing_linear(ecg)
    sos, g = design_bandpass(fs, high_pass_hz, low_pass_hz, order)
    out = matlab_filtfilt(sos, g, filled)
    out[missing] = np.nan                            # put missing values back
    return -out if invert else out
