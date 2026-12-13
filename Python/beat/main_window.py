# =============================================================================
# beat/main_window.py: the BEAT app window
# =============================================================================
# One window with the steps as tabs across the top, left to right =
# start to finish:
#   Setup | Deployment overview | Filter | Automatic detection | Review | Extreme beats
# A tab is greyed out until the earlier steps are done. The ⚙ button (top
# right) will hold app-wide settings (light/dark from stage g); the project
# folder has its own button next to it.
#
# STAGE b: Setup (open an existing deployment) and Deployment overview
# work. The other tabs are placeholders, added stage by stage.
# =============================================================================

import os
import sys
import traceback
from dataclasses import dataclass, field

import pandas as pd
from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox,
                               QPushButton, QTabWidget, QToolButton, QWidget)

from beat import __version__, preferences
from beat.core.importing import import_data, raw_newer_than_copy
from beat.core.sheets import read_settings_sheet
from beat.core.defaults import with_defaults
from beat.core.filtering import crop_to_tag_on
from beat.tabs.detection_tab import DetectionTab
from beat.tabs.filter_tab import FilterTab
from beat.tabs.overview_tab import OverviewTab
from beat.tabs.setup_tab import SetupTab, settings_sheet

TAB_NAMES = ["Setup", "Deployment overview", "Filter", "Automatic detection",
             "Review", "Extreme beats"]
SETUP, OVERVIEW, FILTER, DETECTION = 0, 1, 2, 3   # tab positions (Python counts from 0)


@dataclass
class Deployment:
    """Everything the app knows about the open deployment."""
    project_dir: str
    name: str
    settings: dict              # from the settings sheet (plus changes made in the app)
    data: pd.DataFrame          # Time, ECG, Depth (+ AccX/Y/Z)
    fs: float                   # sampling rate (Hz)
    info: str                   # import summary
    warnings: list = field(default_factory=list)
    recorded: dict = field(default_factory=dict)   # the values in the settings sheet, unchanged
    tagged: pd.DataFrame = None # the tag-on period (cropped data)
    filtered: object = None     # the filtered ECG of the tag-on period
    beats: pd.DataFrame = None  # the automatically detected beats


class ImportThread(QThread):
    """Runs the import in the background, so the window never freezes
    ("Not Responding") while a large file is read."""
    done = Signal(object)               # the ImportResult
    failed = Signal(str, str)           # (short message, full details)

    def __init__(self, project_dir, name, settings, reimport):
        super().__init__()
        self.args = (project_dir, name, settings)
        self.reimport = reimport

    def run(self):                      # this part runs in the background
        try:
            result = import_data(*self.args, ask_reimport=lambda: self.reimport)
            self.done.emit(result)
        except Exception as err:        # any error: send it to the window to show
            self.failed.emit(str(err), traceback.format_exc())


class MainWindow(QMainWindow):
    """The BEAT window."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"BEAT: Biologging ECG Analysis Tool  (Python version {__version__})")
        self.deployment = None
        self.thread = None

        # --- The tabs ----------------------------------------------------------------
        self.tabs = QTabWidget()
        self.setup = SetupTab()
        self.overview = OverviewTab()
        self.tabs.addTab(self.setup, TAB_NAMES[SETUP])
        self.tabs.addTab(self.overview, TAB_NAMES[OVERVIEW])
        self.filter = FilterTab()
        self.tabs.addTab(self.filter, TAB_NAMES[FILTER])
        self.detection = DetectionTab()
        self.tabs.addTab(self.detection, TAB_NAMES[DETECTION])
        for name in TAB_NAMES[4:]:                       # placeholders for later stages
            later = QLabel(f"The {name} tab is added in a later stage of the Python version.")
            later.setAlignment(Qt.AlignCenter)
            self.tabs.addTab(later, name)
        for i in range(1, len(TAB_NAMES)):
            self.tabs.setTabEnabled(i, False)            # greyed out until reached
        self.setCentralWidget(self.tabs)

        # --- Top right of the tab row: the project folder button and ⚙ ----------------
        # The project folder has its own button, so it is always visible and
        # one click to change (Cameron, stage b).
        self.folder_btn = QPushButton()
        self.folder_btn.setToolTip("The project folder: the folder that holds all your "
                                   "deployment folders. Click to change it.")
        self.folder_btn.clicked.connect(self.setup.choose_project)
        self._show_project_folder()
        self.setup.project_changed.connect(self._show_project_folder)

        gear = QToolButton()
        gear.setText("⚙")
        gear.setStyleSheet("font-size: 18px; padding: 0 8px;")
        gear.setToolTip("Settings")
        gear.setPopupMode(QToolButton.InstantPopup)
        self.gear_menu = QMenu(self)
        self.gear_menu.aboutToShow.connect(self._fill_gear_menu)
        gear.setMenu(self.gear_menu)
        corner = QWidget()                               # holds both buttons side by side
        row = QHBoxLayout(corner)
        row.setContentsMargins(0, 0, 4, 0)
        row.addWidget(self.folder_btn)
        row.addWidget(gear)
        self.tabs.setCornerWidget(corner, Qt.TopRightCorner)

        # --- What happens when... ------------------------------------------------------
        self.setup.open_requested.connect(self.open_deployment)
        self.overview.continued.connect(self._tags_accepted)
        self.filter.applied.connect(self._filter_applied)
        self.detection.applied.connect(self._detection_applied)
        self.tabs.currentChanged.connect(self._tab_shown)

        # --- Window size and position from last time --------------------------------
        geometry = preferences.window_geometry()
        if geometry is not None:
            self.restoreGeometry(geometry)
        else:
            self.resize(1400, 850)

        QTimer.singleShot(0, self._first_launch)         # once the window is showing

    def _tab_shown(self, index):
        """A tab was clicked. Deployment overview: always opens framed on
        the tag-on period (with a little margin)."""
        if index == OVERVIEW:
            self.overview.frame_tags()

    # -------------------------------------------------------------------------
    def _first_launch(self):
        """First launch (no project folder yet): ask for it."""
        if self.setup.project_dir is None:
            QMessageBox.information(
                self, "Welcome to BEAT",
                "First, choose your project folder: the folder that holds all your "
                "deployment folders. BEAT remembers it for next time (you can change it "
                "with the Project folder button at the top right, or on the Setup tab).")
            self.setup.choose_project()

    def _show_project_folder(self, *args):
        """Shows the current project folder on its button."""
        folder = self.setup.project_dir
        self.folder_btn.setText(f"📁  Project folder: {folder}" if folder
                                else "📁  Choose project folder…")

    def _fill_gear_menu(self):
        self.gear_menu.clear()
        later = self.gear_menu.addAction("Light / Dark / Match my computer (coming in stage g)")
        later.setEnabled(False)                          # placeholder for now

    # -------------------------------------------------------------------------
    def open_deployment(self, project_dir, name):
        """Reads the deployment's settings sheet and imports its data in
        the background."""
        if self.thread is not None and self.thread.isRunning():
            return                                       # already importing
        try:
            settings = read_settings_sheet(settings_sheet(project_dir, name))
            reimport = True
            if raw_newer_than_copy(project_dir, name, settings):
                answer = QMessageBox.question(
                    self, "Newer raw file found",
                    "The raw data file has changed since it was last imported. Re-import it?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
                reimport = answer == QMessageBox.Yes
        except Exception as err:
            self._show_error(f"Could not open {name}.", str(err), traceback.format_exc())
            return

        self.setup.set_busy(True, f"Importing {name}… (the first time can take a minute)")
        self.pending = (project_dir, name, settings)     # remembered for when it finishes
        self.thread = ImportThread(project_dir, name, settings, reimport)
        # When the background import finishes, one of these two runs (back in
        # the window's own thread, where it is safe to update the window):
        self.thread.done.connect(self._imported)
        self.thread.failed.connect(self._import_failed)
        self.thread.start()

    def _imported(self, result):
        project_dir, name, settings = self.pending
        self.deployment = Deployment(project_dir, name, with_defaults(settings), result.data,
                                     result.fs, result.info, result.warnings,
                                     recorded=dict(settings))
        print(f"\n{name}\n{result.info}")                 # also in the Console, for checking
        self.setup.set_busy(False, f"Opened {name}  ({len(result.data):,} samples, "
                                   f"{result.fs:g} Hz).")
        for w in result.warnings:
            QMessageBox.warning(self, "Import note", w)
        self.overview.load(self.deployment)
        for i in range(1, len(TAB_NAMES)):               # a new deployment: later tabs locked
            self.tabs.setTabEnabled(i, False)
        self.tabs.setTabEnabled(OVERVIEW, True)
        self.tabs.setCurrentIndex(OVERVIEW)

    def _import_failed(self, message, details):
        name = self.pending[1]
        self.setup.set_busy(False, f"Could not open {name}.")
        self._show_error(f"Could not open {name}.", message, details)

    def _tags_accepted(self, on, off):
        """Continue on the Deployment overview tab: crop to the tag-on period
        and go to the Filter tab. (Coming back later and changing the times
        updates the Filter tab, keeping its filter values.)"""
        dep = self.deployment
        returning = self.tabs.isTabEnabled(FILTER)
        dep.settings["tagOnTime"] = on                   # kept in memory only for now
        dep.settings["tagOffTime"] = off
        dep.tagged = crop_to_tag_on(dep.data, on, off)
        print(f"Cropped to {on:.3f} - {off:.3f} s: {len(dep.tagged)} samples "
              f"({(off - on) / 3600:.2f} h)")
        try:
            self.filter.load(dep, dep.tagged, keep_view=returning)
        except Exception as err:
            self._show_error("Could not filter the ECG.", str(err), traceback.format_exc())
            return
        self.tabs.setTabEnabled(FILTER, True)
        self.tabs.setCurrentIndex(FILTER)

    def _filter_applied(self, values, filtered):
        """Apply & continue on the Filter tab: go to Automatic detection
        (coming back later and changing the filter updates it)."""
        dep = self.deployment
        returning = self.tabs.isTabEnabled(DETECTION)
        dep.settings.update(values)                      # kept in memory only for now
        dep.filtered = filtered
        self.detection.load(dep, dep.tagged, filtered, keep_view=returning)
        self.tabs.setTabEnabled(DETECTION, True)
        self.tabs.setCurrentIndex(DETECTION)

    def _detection_applied(self, values, beats):
        """Apply & continue on the Automatic detection tab."""
        dep = self.deployment
        dep.settings.update(values)                      # kept in memory only for now
        dep.beats = beats
        QMessageBox.information(
            self, "Detection applied",
            f"{len(beats)} beats detected (heart rate {values['minHR']:g}-{values['maxHR']:g} "
            f"bpm, strictness {values['strictness']:g}, shape cut-off "
            f"{values['shapeCutoff']:g}).\n\n"
            "(Python version, stage d: nothing is saved yet, and the Review tab is added "
            "in the next stage.)")

    # -------------------------------------------------------------------------
    def _show_error(self, title, message, details):
        """An error popup; 'Show Details…' holds the full technical text,
        which can be selected and copied."""
        print(details)                                   # also in the Console
        box = QMessageBox(QMessageBox.Critical, "BEAT", f"{title}\n\n{message}", parent=self)
        box.setDetailedText(details)
        box.exec()

    def closeEvent(self, event):
        """The window is closing: remember its size and position."""
        preferences.set_window_geometry(self.saveGeometry())
        super().closeEvent(event)


def run():
    """Starts the app (called by beat/main.py)."""
    import pyqtgraph as pg
    app = pg.mkQApp("BEAT")              # Qt's application object (one per app)
    window = MainWindow()
    window.show()
    app.exec()                          # runs until the window is closed
