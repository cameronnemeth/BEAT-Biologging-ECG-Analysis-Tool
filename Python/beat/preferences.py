# =============================================================================
# beat/preferences.py: the app's own preferences (not your data)
# =============================================================================
# Remembers things between runs: the project folder, the recently used
# project folders, the window's size and position, and your review
# preferences (snap distance, click tolerance, marker gap, window length). (Later also light or
# dark mode.) They are kept in a small text file in your computer's usual
# place for app settings:
#   Windows: C:\Users\<you>\AppData\Roaming\BEAT\BEAT.ini
#   Mac:     ~/Library/Preferences (or ~/.config)/BEAT/BEAT.ini
# Deleting that file simply makes BEAT ask for the project folder again.
# =============================================================================

import os
from PySide6.QtCore import QSettings

MAX_RECENT = 5             # how many recent project folders to remember


def _store():
    # QSettings is Qt's preferences file. IniFormat = a plain text file.
    return QSettings(QSettings.IniFormat, QSettings.UserScope, "BEAT", "BEAT")


def project_folder():
    """The current project folder, or None if not chosen yet (or it no
    longer exists, e.g. a USB drive that is not plugged in)."""
    folder = _store().value("project_folder", "")
    return folder if folder and os.path.isdir(folder) else None


def recent_folders():
    """Recently used project folders, most recent first (existing ones only)."""
    folders = _store().value("recent_folders", []) or []
    if isinstance(folders, str):                 # a single folder is read back as text
        folders = [folders]
    return [f for f in folders if os.path.isdir(f)]


def set_project_folder(folder):
    """Makes folder the current project folder and puts it first in the
    recent list."""
    store = _store()
    store.setValue("project_folder", folder)
    recent = [folder] + [f for f in recent_folders() if os.path.normcase(f) != os.path.normcase(folder)]
    store.setValue("recent_folders", recent[:MAX_RECENT])


def window_geometry():
    return _store().value("window_geometry")


def set_window_geometry(geometry):
    _store().setValue("window_geometry", geometry)


# -----------------------------------------------------------------------------
# Review preferences (v5.0: "Preferences, saved for you on this computer").
# The built-in defaults are v5.0's; values you set on the Review tab are
# saved here and used instead, in every deployment.
# -----------------------------------------------------------------------------
REVIEW_PREF_DEFAULTS = {
    "snapMs": 100,              # a new marker goes on the highest point within this distance
    "clickTolerancePx": 8,      # how close (pixels) a click must be to a marker
    "markerGapPct": 5,          # gap between a peak and its marker (% of visible height)
    "reviewWindowS": 20,        # length of the first view when a review opens (s)
    "hrLabels": 0,              # heart rate written above every beat (1 = on, 0 = off)
    "hoverLabels": 1,           # heart rate and RR interval when hovering (1 = on, 0 = off)
}


def review_prefs():
    """Your review preferences: saved values, or the defaults."""
    store = _store()
    prefs = {}
    for name, default in REVIEW_PREF_DEFAULTS.items():
        try:                                      # the file keeps text: back to a number
            prefs[name] = float(store.value("review/" + name, default))
        except (TypeError, ValueError):
            prefs[name] = default
    return prefs


def set_review_pref(name, value):
    _store().setValue("review/" + name, value)


# -----------------------------------------------------------------------------
# Extreme beats tab: how many beats to check (v5.0: extremeMode / extremePct /
# extremeNum, remembered on this computer)
# -----------------------------------------------------------------------------
def extreme_prefs():
    """(mode 'pct' or 'num', percent, number)."""
    store = _store()
    mode = store.value("extreme/mode", "pct")
    try:
        pct = float(store.value("extreme/pct", 5))
        num = int(float(store.value("extreme/num", 100)))
    except (TypeError, ValueError):
        pct, num = 5.0, 100
    return (mode if mode in ("pct", "num") else "pct"), pct, num


def set_extreme_pref(name, value):
    _store().setValue("extreme/" + name, value)


# -----------------------------------------------------------------------------
# Look: light / dark / match my computer (the ⚙ menu)
# -----------------------------------------------------------------------------
def theme_mode():
    mode = _store().value("theme", "light")
    return mode if mode in ("light", "dark", "system") else "light"


def set_theme_mode(mode):
    _store().setValue("theme", mode)
