# =============================================================================
# beat/core/__init__.py
# =============================================================================
# Marks "core" as a package. core holds BEAT's maths and file handling, with
# no windows at all, so it can be checked automatically against MATLAB BEAT
# v5.0 without clicking anything:
#   sheets.py     reading (and later writing) the CSV sheets
#   importing.py  reading the raw data file (BEAT.m: IMPORT)
# Added in later stages: filtering.py, detection.py, stats.py
# =============================================================================
