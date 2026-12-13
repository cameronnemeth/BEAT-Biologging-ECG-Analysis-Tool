# =============================================================================
# beat/core/defaults.py: BEAT's built-in starting values
# =============================================================================
# The values at the top of the FILTERING and AUTOMATIC R-WAVE DETECTION
# sections of BEAT.m v5.0. They are used only for a setting that a
# deployment's sheet does not have (e.g. sheets from before v5.0 have no
# strictness or shapeCutoff) and, later, for a brand-new species.
# (Agreed: no "edit defaults" screen; everything is adjustable in the tabs.)
# =============================================================================

FILTER_DEFAULTS = {
    "highPassHz": 1,        # high-pass cutoff (Hz)
    "lowPassHz": 40,        # low-pass cutoff (Hz)
    "filterOrder": 4,       # filter order
    "invertECG": False,     # flip the filtered copy
}

DETECTION_DEFAULTS = {
    "minHR": 3,             # minimum heart rate (bpm)
    "maxHR": 20,            # maximum heart rate (bpm)
    "strictness": 1,        # drop beats with a confidence below this
    "shapeCutoff": 0.85,    # how closely a peak must match the beat shape
    "minStandOut": 20,      # stands-out ratio
    "minSteepness": 3,      # steepness ratio
    "maxWidthMs": 80,       # max width (ms)
    "noiseWindowS": 3,      # noise window (s)
    "maxRelSize": 3,        # oversized size (x neighbours)
    "nNeighbors": 3,        # neighbours each side (oversized check)
}


REVIEW_DEFAULTS = {
    "breakFactor": 1.5,     # review: break / x settings (BEAT.m REVIEW section)
    "breakNeighbors": 5,
}


def with_defaults(settings):
    """A copy of settings with the built-in value filled in for any filter
    or detection setting that is missing (None or absent)."""
    out = dict(settings)
    for field, value in {**FILTER_DEFAULTS, **DETECTION_DEFAULTS, **REVIEW_DEFAULTS}.items():
        if out.get(field) is None:
            out[field] = value
    return out
