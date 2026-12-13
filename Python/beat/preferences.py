# =============================================================================
# beat/preferences.py: the app's own preferences (not your data)
# =============================================================================
# Remembers things between runs: the project folder, the recently used
# project folders, and the window's size and position. (Later also light or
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
