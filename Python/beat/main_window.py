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
from beat.core.sheets import (SETUP_STEPS, read_settings_sheet, species_hr_bounds,
                              species_starting_values, write_settings_sheet)
from beat.core.defaults import DETECTION_DEFAULTS, FILTER_DEFAULTS, with_defaults
from beat.core.filtering import crop_to_tag_on
from beat.core import review
from beat.tabs.detection_tab import DetectionTab
from beat.tabs.review_tab import ReviewTab
from beat.tabs.filter_tab import FilterTab
from beat.tabs.overview_tab import OverviewTab
from beat.tabs.setup_tab import SetupTab, settings_sheet

TAB_NAMES = ["Setup", "Deployment overview", "Filter", "Automatic detection",
             "Review", "Extreme beats"]
SETUP, OVERVIEW, FILTER, DETECTION, REVIEW = 0, 1, 2, 3, 4   # tab positions (from 0)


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
    step: str = "review"        # how far the first run-through got (sheets.SETUP_STEPS);
                                # "review" = set up already (e.g. in MATLAB): no step saving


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
        self.review = ReviewTab()
        self.tabs.addTab(self.review, TAB_NAMES[REVIEW])
        for name in TAB_NAMES[5:]:                       # placeholders for later stages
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
        self.setup.new_requested.connect(self.new_deployment)
        self.main_folder_ok = False          # "save into D:\HeartRate anyway?" answered yes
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
        """An existing deployment: reads its settings sheet and imports its
        data in the background."""
        try:
            settings = read_settings_sheet(settings_sheet(project_dir, name))
        except Exception as err:
            self._show_error(f"Could not open {name}.", str(err), traceback.format_exc())
            return
        self._start_import(project_dir, name, settings, is_new=False)

    def new_deployment(self, project_dir, name, settings):
        """Continue on the New deployment form: import the chosen file."""
        sheet = settings_sheet(project_dir, name)
        if os.path.isfile(sheet):
            answer = QMessageBox.question(
                self, "Set up again?",
                f"{name} already has a settings sheet. Setting it up again replaces it (a "
                "backup copy of the old one is kept in the same folder). Carry on?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        self._start_import(project_dir, name, settings, is_new=True)

    def _start_import(self, project_dir, name, settings, is_new):
        if self.thread is not None and self.thread.isRunning():
            return                                       # already importing
        try:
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
        self.pending = (project_dir, name, settings, is_new)   # remembered for when it finishes
        self.thread = ImportThread(project_dir, name, settings, reimport)
        # When the background import finishes, one of these two runs (back in
        # the window's own thread, where it is safe to update the window):
        self.thread.done.connect(self._imported)
        self.thread.failed.connect(self._import_failed)
        self.thread.start()

    def _imported(self, result):
        project_dir, name, settings, is_new = self.pending
        if is_new:
            step = "setup"
        else:                                            # no setupStep column = set up before
            step = settings.get("setupStep") if settings.get("setupStep") in SETUP_STEPS else "review"
        self.deployment = Deployment(project_dir, name, with_defaults(settings), result.data,
                                     result.fs, result.info, result.warnings,
                                     recorded=dict(settings), step=step)
        print(f"\n{name}\n{result.info}")               # also in the Console, for checking
        self.setup.set_busy(False, f"Opened {name}  ({len(result.data):,} samples, "
                                   f"{result.fs:g} Hz).")
        for w in result.warnings:
            QMessageBox.warning(self, "Import note", w)
        if is_new:
            self._backup_old_sheet()
            self._save_progress("setup")
            self.setup.show_list()
        self.overview.load(self.deployment)
        for i in range(1, len(TAB_NAMES)):               # a deployment opens: later tabs locked
            self.tabs.setTabEnabled(i, False)
        self.tabs.setTabEnabled(OVERVIEW, True)
        self.tabs.setCurrentIndex(OVERVIEW)
        if step in ("tags", "filter", "detection"):
            self._resume()
        elif step == "review":
            self._open_review()

    def _open_review(self):
        """A deployment set up before (e.g. reviewed in MATLAB): straight to
        the Review tab with its saved beats, as v5.0 does for an existing
        deployment. With no saved review yet, it stops at Automatic
        detection instead (the review then starts from the detections)."""
        dep = self.deployment
        on, off = dep.settings.get("tagOnTime"), dep.settings.get("tagOffTime")
        if on is None or off is None:
            return
        self._tags_accepted(on, off, save=False)        # crop + filter (recorded values)
        dep.filtered = self.filter.filtered
        file = review.heartbeats_file(dep.project_dir, dep.name)
        if not os.path.isfile(file):
            self._filter_applied(self.filter.values(), self.filter.filtered, save=False)
            return
        try:
            beats = review.load_heartbeats(file)
        except Exception as err:
            self._show_error("Could not read the saved review.", str(err), traceback.format_exc())
            return
        self.review.load(dep, dep.tagged, dep.filtered, beats, "saved review")
        self.tabs.setTabEnabled(REVIEW, True)
        self.tabs.setCurrentIndex(REVIEW)

    def _import_failed(self, message, details):
        name = self.pending[1]
        self.setup.set_busy(False, f"Could not open {name}.")
        self._show_error(f"Could not open {name}.", message, details)

    def _resume(self):
        """An unfinished deployment: go straight to the next step, with the
        steps already done filled in from its settings sheet."""
        dep = self.deployment
        done = SETUP_STEPS.index(dep.step)
        on, off = dep.settings.get("tagOnTime"), dep.settings.get("tagOffTime")
        if on is None or off is None:
            return
        self._tags_accepted(on, off, save=False)
        if done >= SETUP_STEPS.index("filter"):
            self._filter_applied(self.filter.values(), self.filter.filtered, save=False)
        nxt = {"tags": "Filter", "filter": "Automatic detection",
               "detection": "Review"}[dep.step]
        QMessageBox.information(self, "Picking up where you left off",
                                f"{dep.name} was set up as far as '{dep.step}'. The steps "
                                f"already done are filled in; next: {nxt}.")

    # -------------------------------------------------------------------------
    def _tags_accepted(self, on, off, save=True):
        """Continue on the Deployment overview tab: crop to the tag-on period
        and go to the Filter tab. (Coming back later and changing the times
        updates the Filter tab, keeping its filter values.)"""
        dep = self.deployment
        returning = self.tabs.isTabEnabled(FILTER)
        dep.settings["tagOnTime"] = on
        dep.settings["tagOffTime"] = off
        if save:
            self._save_progress("tags")
        dep.tagged = crop_to_tag_on(dep.data, on, off)
        print(f"Cropped to {on:.3f} - {off:.3f} s: {len(dep.tagged)} samples "
              f"({(off - on) / 3600:.2f} h)")
        start, source = None, None
        if not returning and SETUP_STEPS.index(dep.step) < SETUP_STEPS.index("filter"):
            # First time on the Filter tab of a new deployment: the species' starting values
            start, source = species_starting_values(dep.project_dir, dep.settings.get("species"),
                                                    dep.name, list(FILTER_DEFAULTS), FILTER_DEFAULTS)
            dep.settings.update(start)
        try:
            self.filter.load(dep, dep.tagged, keep_view=returning, start_values=start, source=source)
        except Exception as err:
            self._show_error("Could not filter the ECG.", str(err), traceback.format_exc())
            return
        self.tabs.setTabEnabled(FILTER, True)
        self.tabs.setCurrentIndex(FILTER)

    def _filter_applied(self, values, filtered, save=True):
        """Apply & continue on the Filter tab: go to Automatic detection
        (coming back later and changing the filter updates it)."""
        dep = self.deployment
        returning = self.tabs.isTabEnabled(DETECTION)
        dep.settings.update(values)
        if save:
            self._save_progress("filter")
        dep.filtered = filtered
        start, source = None, None
        if not returning and SETUP_STEPS.index(dep.step) < SETUP_STEPS.index("detection"):
            # First time on Automatic detection of a new deployment: the species'
            # starting values, with Min/Max heart rate from its reviewed beats (v5.0)
            species = dep.settings.get("species")
            start, source = species_starting_values(dep.project_dir, species, dep.name,
                                                    list(DETECTION_DEFAULTS), DETECTION_DEFAULTS)
            bounds, hr_source = species_hr_bounds(dep.project_dir, species, dep.name)
            if bounds:
                start.update(bounds)
                source += f"; Min / Max heart rate from {hr_source}"
            dep.settings.update(start)
        self.detection.load(dep, dep.tagged, filtered, keep_view=returning,
                            start_values=start, source=source)
        self.tabs.setTabEnabled(DETECTION, True)
        self.tabs.setCurrentIndex(DETECTION)

    def _detection_applied(self, values, beats):
        """Apply & continue on the Automatic detection tab."""
        dep = self.deployment
        dep.settings.update(values)
        self._save_progress("detection")
        dep.beats = beats
        # The review starts from the automatic detections: all red, with the
        # pre-placed x's (v5.0), then any gap longer than Min HR allows -> x
        start = review.from_detection(beats["Time"].to_numpy(), dep.settings)
        start.no_prior, _ = review.enforce_min_hr(start.time, start.no_prior, dep.settings["minHR"])
        self.review.load(dep, dep.tagged, dep.filtered, start, "starting from the automatic detections")
        self.tabs.setTabEnabled(REVIEW, True)
        self.tabs.setCurrentIndex(REVIEW)

    # -------------------------------------------------------------------------
    def _confirm_write(self, path):
        """While the Python version is in development: ask before writing
        into the main data folder D:\\HeartRate (asked once per session)."""
        main = os.path.normcase(os.path.abspath("D:\\HeartRate"))
        if self.main_folder_ok or not os.path.normcase(os.path.abspath(path)).startswith(main):
            return True
        answer = QMessageBox.warning(
            self, "Main data folder",
            f"This looks like your main data folder:\n{path}\n\nThe Python version of BEAT "
            "is still being developed. Save anyway?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        self.main_folder_ok = answer == QMessageBox.Yes
        return self.main_folder_ok

    def _backup_old_sheet(self):
        """Setting a deployment up again: keep a dated copy of its old sheet."""
        import shutil
        import time as clock
        dep = self.deployment
        sheet = settings_sheet(dep.project_dir, dep.name)
        if os.path.isfile(sheet) and self._confirm_write(sheet):
            stamp = clock.strftime("%Y%m%d_%H%M%S")
            shutil.copy2(sheet, sheet.replace("_Settings.csv", f"_Settings_backup_{stamp}.csv"))

    def _save_progress(self, step):
        """Saves the first run-through so far to the deployment's settings
        sheet (v5.0 format + settings.setupStep), so an unfinished set-up
        can be picked up later. Settings of steps not reached yet are left
        empty. Deployments already set up (step "review") are not touched
        here: saving the review comes with the Review tab. The shared
        HeartRate_Reference_Settings sheet is only updated when the review
        opens (as in v5.0)."""
        dep = self.deployment
        if dep.step == "review":
            return
        if SETUP_STEPS.index(step) > SETUP_STEPS.index(dep.step):
            dep.step = step
        row = dict(dep.settings, setupStep=dep.step)
        done = SETUP_STEPS.index(dep.step)
        if done < SETUP_STEPS.index("tags"):
            row.update(tagOnTime=None, tagOffTime=None)
        if done < SETUP_STEPS.index("filter"):
            row.update({f: None for f in FILTER_DEFAULTS})
        if done < SETUP_STEPS.index("detection"):
            row.update({f: None for f in DETECTION_DEFAULTS})
        sheet = settings_sheet(dep.project_dir, dep.name)
        if not self._confirm_write(sheet):
            return
        try:
            write_settings_sheet(sheet, row)
            print(f"Saved progress ({dep.step}) to {sheet}")
        except Exception as err:
            self._show_error("Could not save the settings sheet.", str(err),
                             traceback.format_exc())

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
