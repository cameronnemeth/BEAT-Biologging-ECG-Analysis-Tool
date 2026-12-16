# =============================================================================
# beat/main_window.py: the BEAT app window
# =============================================================================
# One window with the steps as tabs across the top, left to right =
# start to finish (tab names; the headings inside in brackets):
#   Deployment (Setup) | Tag on/off times (Deployment overview) | Filter |
#   Automatic detection | Review | Extreme beats
# A tab is greyed out until the earlier steps are done. The project folder
# button, the version / "Check for updates" button and the ⚙ menu (Light /
# Dark / Match my computer) sit top right.
# =============================================================================

import os
import sys
import traceback
from dataclasses import dataclass, field

import pandas as pd
from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QVBoxLayout,
                               QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QPushButton,
                               QTabWidget, QToolButton, QWidget)

from beat import __version__, preferences, theme
from beat.updates import UpdateChecker
from beat.core.importing import import_data, raw_newer_than_copy
from beat.core.sheets import (SETUP_STEPS, read_settings_sheet, species_hr_bounds,
                              species_starting_values, write_settings_sheet)
from beat.core.defaults import DETECTION_DEFAULTS, FILTER_DEFAULTS, with_defaults
from beat.core.filtering import crop_to_tag_on
from beat.core import review, saving
from beat.core.detection import detect_shape_rhythm
from beat.tabs.detection_tab import DetectionTab
from beat.tabs.review_tab import ReviewTab
from beat.tabs.filter_tab import FilterTab
from beat.tabs.overview_tab import OverviewTab
from beat.tabs.setup_tab import SetupTab, settings_sheet

TAB_NAMES = ["Deployment", "Tag on/off times", "Filter", "Automatic detection",
             "Review", "Extreme beats"]      # (the headings inside: Setup, Deployment overview)
SETUP, OVERVIEW, FILTER, DETECTION, REVIEW, EXTREME = 0, 1, 2, 3, 4, 5   # tab positions (from 0)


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
        self.setWindowTitle(f"BEAT {__version__}: Biologging ECG Analysis Tool")
        self.deployment = None
        self.thread = None

        # --- The tabs ----------------------------------------------------------------
        self.setWindowIcon(theme.icon())                 # temporary icon (until the real logo)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("mainTabs")              # the black tab bar (theme.py)
        self.tabs.setDocumentMode(True)
        self.setup = SetupTab()
        self.overview = OverviewTab()
        self.tabs.addTab(self.setup, TAB_NAMES[SETUP])
        self.tabs.addTab(self.overview, TAB_NAMES[OVERVIEW])
        self.filter = FilterTab()
        self.tabs.addTab(self.filter, TAB_NAMES[FILTER])
        self.detection = DetectionTab()
        self.tabs.addTab(self.detection, TAB_NAMES[DETECTION])
        # Review and Extreme beats show the SAME review (one plot, one set of
        # beats): it moves to whichever of the two tabs is showing.
        self.review = ReviewTab()
        self.review_holder, self.extreme_holder = QWidget(), QWidget()
        for holder, name in ((self.review_holder, TAB_NAMES[REVIEW]),
                             (self.extreme_holder, TAB_NAMES[EXTREME])):
            QVBoxLayout(holder).setContentsMargins(0, 0, 0, 0)
            self.tabs.addTab(holder, name)
        self.review_holder.layout().addWidget(self.review)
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

        # The version and "Check for updates" (beat/updates.py)
        self.update_btn = QPushButton(f"v{__version__}  ·  Check for updates")
        self.update_btn.setToolTip("Looks on GitHub for a newer version of BEAT. Goes online only "
                                   "when you click; nothing is installed.")
        self.updates = UpdateChecker(self)
        self.update_btn.clicked.connect(self._check_updates)
        self.updates.finished.connect(lambda: self.update_btn.setEnabled(True))

        gear = QToolButton()
        gear.setText("⚙")
        gear.setStyleSheet("font-size: 16px;")
        gear.setToolTip("Settings")
        gear.setPopupMode(QToolButton.InstantPopup)
        self.gear_menu = QMenu(self)
        self.gear_menu.aboutToShow.connect(self._fill_gear_menu)
        gear.setMenu(self.gear_menu)
        corner = QWidget()                               # holds both buttons side by side
        corner.setObjectName("cornerBar")
        corner.setAttribute(Qt.WA_StyledBackground, True)
        row = QHBoxLayout(corner)
        row.setContentsMargins(0, 0, 4, 0)
        row.addWidget(self.folder_btn)
        row.addWidget(self.update_btn)
        row.addWidget(gear)
        self.tabs.setCornerWidget(corner, Qt.TopRightCorner)

        # --- What happens when... ------------------------------------------------------
        self.setup.open_requested.connect(self.open_deployment)
        self.setup.new_requested.connect(self.new_deployment)
        self.settings_changed = False      # Min HR changed in the review, not yet in the sheets
        self.redo_ok = False               # "Redo automatic detection" confirmed: tab unlocked
        self.replacing_review = False      # a redone review: back up the saved one at next save
        self.detection_stale = False       # tags/filter changed under a review: reload detection
        self.syncing = False               # (guards against re-entering _sync_review)
        self.extreme_first = True          # next Extreme beats visit starts at extreme beat 1
        self.extreme_offered = False       # Save & finish session has offered the check
        self.overview.continued.connect(self._tags_accepted)
        self.filter.applied.connect(self._filter_applied)
        self.detection.applied.connect(self._detection_applied)
        self.review.save_clicked.connect(self.save_review)
        self.review.finish_clicked.connect(self.finish_session)
        self.review.min_hr_changed.connect(self._min_hr_changed)
        self.detection.redo_requested.connect(self._redo_detection)
        self.review.start_editing.connect(self._start_editing)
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
        if index != EXTREME and self.review.parent() is self.extreme_holder:
            self.review.leave_extreme()                  # back exactly where Review was
            self.review_holder.layout().addWidget(self.review)
        if index == OVERVIEW:
            self.overview.frame_tags()
        elif index in (REVIEW, DETECTION, EXTREME) and self._review_open():
            # Changes made on the Deployment overview / Filter tabs reach the review
            if not self._sync_review():
                return
            if index == EXTREME:
                self.extreme_holder.layout().addWidget(self.review)
                self.review.show()
                self.review.enter_extreme(first=self.extreme_first)
                self.extreme_first = False
            if index == DETECTION:
                if self.detection_stale:
                    self.detection.load(self.deployment, self.deployment.tagged,
                                        self.deployment.filtered, keep_view=True)
                    self.detection_stale = False
                self._lock_detection()
        elif index == DETECTION:
            self._lock_detection()

    # -------------------------------------------------------------------------
    # Changing the tags or the filter of a deployment that has a review
    # -------------------------------------------------------------------------
    def _review_open(self):
        return (self.deployment is not None and self.tabs.isTabEnabled(REVIEW)
                and self.review.beats is not None)

    def _set_review_mode(self, on):
        """Once there is a review, Continue / Apply & continue on the
        Deployment overview and Filter tabs read "Back to Review"."""
        self.overview.set_review_mode(on)
        self.filter.set_review_mode(on)

    def _sync_review(self):
        """Going (back) to Review or Automatic detection after the Deployment
        overview or Filter tab: brings their changes into the review.
          Filter changed: the review uses the new filtered ECG; beats stay.
          Tag on/off changed (v5.0 Adjust tag on/off): beats inside the new
            times are kept as they are; parts added get automatic
            detections; beats that would fall outside are only removed after
            a popup (or the new times are undone).
        Recorded in the sheets at the next save (with a backup of the saved
        review first, after a tag change). Returns False if it could not go
        ahead (it then shows the tab that needs fixing)."""
        if self.syncing:
            return True
        self.syncing = True
        try:
            return self._sync_review_inner()
        finally:
            self.syncing = False

    def _sync_review_inner(self):
        dep = self.deployment
        if not self.overview.tags_ok():
            self.tabs.setCurrentIndex(OVERVIEW)
            return False
        if not self.filter.up_to_date():
            QMessageBox.warning(self, "Filter", "The filter values on the Filter tab are not "
                                "valid: please fix them first.")
            self.tabs.setCurrentIndex(FILTER)
            return False
        fv = self.filter.values()
        old_on, old_off = dep.settings["tagOnTime"], dep.settings["tagOffTime"]
        new_on, new_off = self.overview.tag["on"], self.overview.tag["off"]
        notes = []
        tag_changed = (new_on, new_off) != (old_on, old_off)
        if self.review.view_only:
            # View only: the tag times stay; a different filter is only shown
            if tag_changed:
                self.overview._set_tag("on", old_on)
                self.overview._set_tag("off", old_off)
            if self.filter.changed_from(dep.settings) or self.review.filtered is not self.filter.filtered:
                dep.filtered = self.filter.filtered
                self.detection_stale = True
                desc = (f"{fv['highPassHz']:g}–{fv['lowPassHz']:g} Hz, order "
                        f"{int(fv['filterOrder'])}" + (", inverted" if fv["invertECG"] else ""))
                self.review.set_data(dep.tagged, dep.filtered, None,
                                     f"View only: showing the filter {desc} (not recorded)."
                                     if self.filter.changed_from(dep.settings) else "")
            return True
        if tag_changed:
            n_out = review.outside_count(self.review.beats, new_on, new_off)
            if n_out:
                box = QMessageBox(QMessageBox.Warning, "Beats outside the new times",
                                  f"{n_out} reviewed beat{'s' if n_out != 1 else ''} fall"
                                  f"{'s' if n_out == 1 else ''} outside the new tag on/off "
                                  f"times ({new_on:.1f} – {new_off:.1f} s) and will be "
                                  "removed.\n\nYour saved review is backed up first (at the "
                                  "next save).", parent=self)
                remove = box.addButton("Remove them", QMessageBox.AcceptRole)
                box.addButton("Undo the new tag on/off times", QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() is not remove:
                    self.overview._set_tag("on", old_on)
                    self.overview._set_tag("off", old_off)
                    tag_changed = False
                    notes.append(f"New tag on/off times undone ({old_on:.1f} – "
                                 f"{old_off:.1f} s kept).")
        if tag_changed:
            # The Filter tab works on the tag-on period: give it the new one
            # (keeping the filter values shown there)
            tagged = crop_to_tag_on(dep.data, new_on, new_off)
            self.filter.load(dep, tagged, keep_view=True)
            self.filter._show_values(fv)
            self.filter.up_to_date()
        old_f = {f: dep.settings.get(f) for f in fv}
        filter_changed = self.filter.changed_from(dep.settings)
        if not tag_changed and not filter_changed:
            if notes:
                self.review.status.setText(" ".join(notes))
            return True

        beats, parts = None, []
        if tag_changed:
            parts = review.added_parts(old_on, old_off, new_on, new_off)
            self.setCursor(Qt.WaitCursor)
            try:
                beats, n_rem, n_add = review.adjust_tag_period(
                    self.review.beats, new_on, new_off, parts, tagged["Time"].to_numpy(),
                    self.filter.filtered, dep.fs, dep.settings, detect_shape_rhythm)
            finally:
                self.unsetCursor()
            dep.settings["tagOnTime"], dep.settings["tagOffTime"] = new_on, new_off
            dep.tagged = tagged
            self.replacing_review = True           # back up the saved review at the next save
            text = (f"Tag on/off changed: {old_on:.1f} – {old_off:.1f} s → {new_on:.1f} – "
                    f"{new_off:.1f} s")
            if n_rem:
                text += f"; {n_rem} beat{'s' if n_rem != 1 else ''} outside removed"
            if parts:
                text += (f"; {n_add} automatic detection{'s' if n_add != 1 else ''} in the "
                         "added part" + ("s" if len(parts) > 1 else ""))
            notes.append(text + ". Every other beat is unchanged.")
        if filter_changed:
            desc = lambda v: (f"{v['highPassHz']:g}–{v['lowPassHz']:g} Hz, order "
                              f"{int(v['filterOrder'])}" + (", inverted" if v["invertECG"] else ""))
            notes.append(f"Filter changed: {desc(old_f)} → {desc(fv)} (beats unchanged).")
        if filter_changed:
            dep.settings.update(fv)
        dep.filtered = self.filter.filtered
        self.settings_changed = True
        self.detection_stale = True
        self.review.set_data(dep.tagged, dep.filtered, beats,
                             " ".join(notes) + " Recorded at the next save.")
        if tag_changed:
            self.review.offer_jump(parts)
        print(" ".join(notes))
        return True

    def _lock_detection(self):
        """Automatic detection is view-only once the deployment has a review
        (a saved one, or one with edits), until "Redo" is confirmed. A review
        straight from the detections, not edited or saved yet, is not locked:
        changing detection then just starts it again."""
        if self.deployment is None:
            return
        file = review.heartbeats_file(self.deployment.project_dir, self.deployment.name)
        has_review = self.review.beats is not None and self.tabs.isTabEnabled(REVIEW)
        saved = os.path.isfile(file)
        view_only = has_review and self.review.view_only
        lock = view_only or (has_review and (saved or self.review.has_edits()) and not self.redo_ok)
        self.detection.set_locked(lock, len(self.review.beats) if has_review else 0, saved,
                                  view_only=view_only)

    def _redo_detection(self):
        """"Redo automatic detection..." on the locked tab: ask, then unlock."""
        dep = self.deployment
        n = len(self.review.beats)
        file = review.heartbeats_file(dep.project_dir, dep.name)
        saved = os.path.isfile(file)
        text = (f"{dep.name} has a review ({n} beats"
                + (", with unsaved changes" if self.review.unsaved and saved else "") + ").\n\n"
                "Redoing automatic detection unlocks this tab. When you then click Apply & "
                "continue, the review is REPLACED by the new automatic detections (all red, "
                "x's after long gaps): your review edits are not kept.\n\n")
        if saved:
            text += ("Your saved review file is kept safe: before the new review is saved over "
                     "it, it is copied to\n"
                     f"{dep.name}_Heartbeats_backup_<date>_<time>.csv\n\n")
        text += "Redo automatic detection?"
        answer = QMessageBox.warning(self, "Redo automatic detection?", text,
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        self.redo_ok = True
        self.detection.set_locked(False)
        self.detection.status.setText("Unlocked: change the settings, then Apply & continue to "
                                      "replace the review (or go back to Review to keep it).")

    # -------------------------------------------------------------------------
    def _first_launch(self):
        """First launch (no project folder yet): ask for it."""
        if self.setup.project_dir is None:
            QMessageBox.information(
                self, "Welcome to BEAT",
                "First, choose your project folder: the folder that holds all your "
                "deployment folders. BEAT remembers it for next time (you can change it "
                "with the Project folder button at the top right, or on the Deployment tab).")
            self.setup.choose_project()

    def _show_project_folder(self, *args):
        """Shows the current project folder on its button."""
        folder = self.setup.project_dir
        self.folder_btn.setText(f"📁  Project folder: {folder}" if folder
                                else "📁  Choose project folder…")

    def _check_updates(self):
        """The version button: greyed out until GitHub has answered."""
        self.update_btn.setEnabled(False)
        self.updates.check()

    def _fill_gear_menu(self):
        """The ⚙ menu: Light / Dark / Match my computer (remembered)."""
        self.gear_menu.clear()
        self.gear_menu.addSection("Look")
        now = preferences.theme_mode()
        for mode, label in (("light", "Light"), ("dark", "Dark"),
                            ("system", "Match my computer")):
            act = self.gear_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(mode == now)
            act.triggered.connect(lambda checked, m=mode: self.set_theme(m))

    def set_theme(self, mode):
        """Switches light / dark straight away and remembers it. The plots
        are redrawn in the new colours, keeping where you are."""
        from PySide6.QtWidgets import QApplication
        preferences.set_theme_mode(mode)
        theme.apply(QApplication.instance(), mode)
        for tab in (self.overview, self.filter, self.detection, self.review):
            tab.view.setBackground(theme.c("plot_bg"))
            try:
                tab._draw()                              # (nothing happens if not loaded yet)
            except Exception:
                pass
        if self.review.beats is not None:
            self.review.legend_and_help()

    # -------------------------------------------------------------------------
    def _ok_to_leave(self):
        """Before closing BEAT or opening another deployment: if the review
        has unsaved changes, ask whether to save them first (v5.0)."""
        if self.deployment is None or not self.review.unsaved:
            return True
        box = QMessageBox(QMessageBox.Question, "Unsaved changes",
                          "There are unsaved changes in the review. Save them first?", parent=self)
        save = box.addButton("Save", QMessageBox.AcceptRole)
        discard = box.addButton("Don't save", QMessageBox.DestructiveRole)
        box.addButton("Cancel", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is save:
            return self.save_review()
        return box.clickedButton() is discard

    def open_deployment(self, project_dir, name):
        """An existing deployment: reads its settings sheet and imports its
        data in the background."""
        if not self._ok_to_leave():
            return
        try:
            settings = read_settings_sheet(settings_sheet(project_dir, name))
        except Exception as err:
            self._show_error(f"Could not open {name}.", str(err), traceback.format_exc())
            return
        self._start_import(project_dir, name, settings, is_new=False)

    def new_deployment(self, project_dir, name, settings):
        """Continue on the New deployment form: import the chosen file."""
        if not self._ok_to_leave():
            return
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
        self.settings_changed = False
        self.redo_ok = self.replacing_review = self.detection_stale = False
        self.extreme_first, self.extreme_offered = True, False
        self._set_review_mode(False)
        self.overview.set_view_only(False)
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
            # Reviewed before? No saved beats yet: the review starts again from
            # the automatic detections (with the recorded detection settings)
            self.detection.auto_apply = True
            self._filter_applied(self.filter.values(), self.filter.filtered, save=False)
            return
        try:
            beats = review.load_heartbeats(file)
        except Exception as err:
            self._show_error("Could not read the saved review.", str(err), traceback.format_exc())
            return
        self.review.load(dep, dep.tagged, dep.filtered, beats, "saved review")
        self._show_progress()
        self.tabs.setTabEnabled(REVIEW, True)
        self.tabs.setTabEnabled(EXTREME, True)
        # Automatic detection: view only (its recorded settings, run in the background)
        self.detection.load(dep, dep.tagged, dep.filtered)
        self.tabs.setTabEnabled(DETECTION, True)
        self._set_review_mode(True)
        self._ask_how_to_open()                         # continue (where?) or view only
        self._lock_detection()
        self.tabs.setCurrentIndex(REVIEW)

    def _ask_how_to_open(self):
        """A saved review opens (v5.0's two popups in one): where this
        deployment was left off (HeartRate_Progress.csv), and Continue at the
        checkpoint / Continue from the start / View only. Closing the popup
        = View only (nothing can be changed by accident)."""
        dep = self.deployment
        t = self.review.t
        try:
            stages = saving.where_left_off(dep.project_dir, dep.name, t[0], t[-1])
        except Exception:
            stages = []
        lines = [s["text"] for s in stages] or ["No progress recorded yet."]
        box = QMessageBox(QMessageBox.Question, dep.name,
                          f"<b>{dep.name}</b><br><br>" + "<br>".join(lines), parent=self)
        go = {}
        for s in stages:
            if s["go_to"] is not None:
                label = (f"Continue at {s['checkpoint']:.0f} s" if len(
                    [x for x in stages if x["go_to"] is not None]) == 1
                    else f"Continue at {s['stage'].lower()} checkpoint ({s['checkpoint']:.0f} s)")
                go[box.addButton(label, QMessageBox.AcceptRole)] = s["go_to"]
        start = box.addButton("Continue from the start" if go else "Continue",
                              QMessageBox.AcceptRole)
        view = box.addButton("View only", QMessageBox.RejectRole)
        box.setDefaultButton(next(iter(go), start))
        box.setEscapeButton(view)
        box.exec()
        clicked = box.clickedButton()
        if clicked in go:
            self.review.go_to(go[clicked])
            print(f"Moved to the checkpoint: {go[clicked]:.0f} s")
        view_only = clicked is not start and clicked not in go
        self.review.set_view_only(view_only)
        self.overview.set_view_only(view_only)
        if view_only:
            print("View only: nothing can be changed or saved.")

    def _start_editing(self):
        """Start editing (view-only review): everything unlocks; a filter
        looked at while viewing is now used (recorded at the next save)."""
        self.review.set_view_only(False)
        self.overview.set_view_only(False)
        self._lock_detection()
        if self.filter.changed_from(self.deployment.settings):
            self._sync_review()
        self.review.view.setFocus()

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
            if done >= SETUP_STEPS.index("detection"):
                self.detection.auto_apply = True     # detection was applied: on to Review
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
        if self._review_open():                          # "Back to Review"
            self.tabs.setCurrentIndex(REVIEW)            # (_sync_review does the rest)
            return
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
        if self._review_open():                          # "Back to Review"
            self.tabs.setCurrentIndex(REVIEW)
            return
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
        if self.redo_ok:
            # Redone: the new settings go into the sheets, and the saved review
            # is backed up, at the next save
            self.redo_ok = False
            self.replacing_review = True
            self.settings_changed = True
        dep.settings.update(values)
        self._save_progress("detection")
        dep.beats = beats
        # The review starts from the automatic detections: all red, with the
        # pre-placed x's (v5.0), then any gap longer than Min HR allows -> x
        start = review.from_detection(beats["Time"].to_numpy(), dep.settings)
        start.no_prior, _ = review.enforce_min_hr(start.time, start.no_prior, dep.settings["minHR"])
        self.review.load(dep, dep.tagged, dep.filtered, start, "starting from the automatic detections"
                         + (" (redone: not saved yet)" if self.replacing_review else ""))
        self.review.set_unsaved(True)                    # nothing saved yet: orange
        self._save_progress("review")                    # the review opens: record the settings
        self._show_progress()
        self.tabs.setTabEnabled(REVIEW, True)
        self.tabs.setTabEnabled(EXTREME, True)
        self._set_review_mode(True)
        self.tabs.setCurrentIndex(REVIEW)

    # -------------------------------------------------------------------------
    def _backup_old_sheet(self):
        """Setting a deployment up again: keep a dated copy of its old sheet."""
        import shutil
        import time as clock
        dep = self.deployment
        sheet = settings_sheet(dep.project_dir, dep.name)
        if os.path.isfile(sheet):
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
        if self._write_with_retry(lambda: write_settings_sheet(sheet, row), sheet,
                                  "The settings sheet is saved again at the next step."):
            print(f"Saved progress ({dep.step}) to {sheet}")
        if dep.step == "review":
            # The review opens: the shared reference sheet gets this deployment's
            # settings (as v5.0; only now, so unfinished set-ups never count)
            self._write_reference(row)

    def _write_reference(self, row):
        """This deployment's settings into HeartRate_Reference_Settings.csv."""
        dep = self.deployment
        ref = os.path.join(dep.project_dir, "HeartRate_Reference_Settings.csv")
        return self._write_with_retry(
            lambda: saving.update_reference_sheet(dep.project_dir, row), ref,
            "The reference sheet is updated at the next save.")

    def _min_hr_changed(self, value):
        """Min heart rate changed on the Review tab: recorded in the settings
        sheets at the next save."""
        self.deployment.settings["minHR"] = value
        self.settings_changed = True

    def _record_settings(self):
        """A reviewed deployment's settings changed (Min heart rate, or
        detection redone): write its settings sheet and the reference sheet
        again."""
        dep = self.deployment
        row = dict(dep.settings, setupStep="review")
        sheet = settings_sheet(dep.project_dir, dep.name)
        ok = self._write_with_retry(
            lambda: write_settings_sheet(sheet, row), sheet,
            "The settings sheet is saved again at the next save.")
        ok = self._write_reference(row) and ok
        if ok:
            self.settings_changed = False
            print(f"Settings recorded in {sheet}")

    # -------------------------------------------------------------------------
    # Saving the review (e3)
    # -------------------------------------------------------------------------
    def _write_with_retry(self, write, file, skip_note):
        """Runs write(). If the file cannot be written (usually open in
        Excel), asks to close it and Retry, or Skip (v5.0 writeWithRetry).
        Returns True if it was written."""
        while True:
            try:
                write()
                return True
            except PermissionError:
                box = QMessageBox(QMessageBox.Warning, "Close the file, then Retry",
                                  f"Could not save {os.path.basename(file)}\n\nIt is probably "
                                  "open in Excel (or another program). Close it there, then click "
                                  f"Retry.\n\nSkip: {skip_note}\n\nFull path:\n{file}", parent=self)
                retry = box.addButton("Retry", QMessageBox.AcceptRole)
                box.addButton("Skip", QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() is not retry:
                    print(f"NOT saved: {file}. {skip_note}")
                    return False
            except Exception as err:
                self._show_error(f"Could not save {os.path.basename(file)}.", str(err),
                                 traceback.format_exc())
                return False

    def _show_progress(self):
        """Stage and % complete on the Review tab (v5.0 progressStatus)."""
        dep = self.deployment
        try:
            P = saving.progress_status(dep.project_dir, dep.name, self.review.last_edit_time,
                                       dep.settings.get("tagOnTime"), dep.settings.get("tagOffTime"))
            self.review.progress.setText(P["text"])
        except Exception:
            self.review.progress.setText("")

    def save_review(self):
        """Save & keep working / Ctrl+S: writes the Heartbeats file, then
        the deployment information and % complete (v5.0 saveReview).
        Returns True if the beats were saved."""
        dep = self.deployment
        if dep is None or self.review.beats is None or self.review.view_only:
            return False
        file = review.heartbeats_file(dep.project_dir, dep.name)
        if self.replacing_review and os.path.isfile(file):
            # A redone review is about to replace the saved one: keep a dated copy
            import shutil
            import time as clock
            backup = file.replace("_Heartbeats.csv",
                                  f"_Heartbeats_backup_{clock.strftime('%Y%m%d_%H%M%S')}.csv")
            try:
                shutil.copy2(file, backup)
                print(f"Old review backed up to {backup}")
            except Exception as err:
                self._show_error("Could not back up the old review, so nothing was saved.",
                                 str(err), traceback.format_exc())
                return False
        if not self._write_with_retry(lambda: saving.write_heartbeats(file, self.review.beats), file,
                                      "Your edits are kept in the window (unsaved): click Save "
                                      "again later."):
            return False
        self.review.set_unsaved(False)
        self.replacing_review = False
        print(f"Saved {len(self.review.beats)} beats to {file}")
        if self.settings_changed:
            self._record_settings()
        on, off = dep.settings.get("tagOnTime"), dep.settings.get("tagOffTime")
        info = os.path.join(dep.project_dir, "HeartRate_Deployment_Information.csv")
        self._write_with_retry(
            lambda: saving.update_deployment_info(dep.project_dir, dep.name,
                                                  dep.settings.get("species"), on, off,
                                                  self.review.beats),
            info, "The deployment information sheet is updated again at the next save.")
        prog = saving.progress_file(dep.project_dir)
        self._write_with_retry(
            lambda: saving.save_progress_percent(dep.project_dir, dep.name,
                                                 self.review.last_edit_time, on, off),
            prog, "% complete was not recorded this time (the next save tries again).")
        self._show_progress()
        return True

    def finish_session(self):
        """Save & finish session: save, record progress (who / how far /
        complete / comment), then close the deployment (v5.0 finishReview).
        Once per session it first offers to check the extreme beats (v5.0):
        the Extreme beats tab opens at extreme beat 1; click Save & finish
        session again when done."""
        if not self.save_review():
            return
        if not self.extreme_offered and not self.review.view_only:
            self.extreme_offered = True
            box = QMessageBox(QMessageBox.Question, "Check the extreme beats?",
                              "Check the extreme beats before finishing?\n\nThe slowest and "
                              "fastest heart rates, one at a time (Next / Previous). When you "
                              "are done, click Save & finish session again.", parent=self)
            check = box.addButton("Check extreme beats", QMessageBox.AcceptRole)
            box.addButton("Finish now", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is check:
                self.extreme_first = True
                if self.tabs.currentIndex() == EXTREME:
                    self.review.enter_extreme(first=True)
                    self.extreme_first = False
                else:
                    self.tabs.setCurrentIndex(EXTREME)
                return
        dep = self.deployment
        box = QMessageBox(QMessageBox.Question, "Progress",
                          "Record this session in the progress sheet as:", parent=self)
        first = box.addButton("First pass", QMessageBox.AcceptRole)
        rev = box.addButton("Review", QMessageBox.AcceptRole)
        box.addButton("Skip", QMessageBox.RejectRole)
        box.exec()
        role = {first: "First pass", rev: "Review"}.get(box.clickedButton())
        if role:
            checkpoint = (self.review.last_edit_time if self.review.last_edit_time is not None
                          else self.review.view.view_range()[1])
            dlg = QDialog(self)
            dlg.setWindowTitle(f"Progress: {role}")
            form = QFormLayout(dlg)
            name = QLineEdit()
            cp = QLineEdit(f"{checkpoint:.0f}")
            comment = QLineEdit()
            done = QCheckBox(f"The {role.lower()} of this deployment is complete")
            form.addRow("Your name:", name)
            form.addRow("Checkpoint time (s): how far through the deployment you worked", cp)
            form.addRow("Comments (optional):", comment)
            form.addRow(done)
            ok = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            ok.accepted.connect(dlg.accept)
            ok.rejected.connect(dlg.reject)
            form.addRow(ok)
            dlg.resize(560, dlg.sizeHint().height())
            if dlg.exec() == QDialog.Accepted:
                prog = saving.progress_file(dep.project_dir)
                on, off = dep.settings.get("tagOnTime"), dep.settings.get("tagOffTime")
                if self._write_with_retry(
                        lambda: saving.log_progress(dep.project_dir, dep.name, role, name.text(),
                                                    cp.text(), done.isChecked(), comment.text(),
                                                    on, off),
                        prog, "Progress was NOT recorded."):
                    print(f"Progress recorded in: {prog}")
                info = os.path.join(dep.project_dir, "HeartRate_Deployment_Information.csv")
                self._write_with_retry(
                    lambda: saving.update_deployment_info(dep.project_dir, dep.name,
                                                          dep.settings.get("species"), on, off,
                                                          self.review.beats),
                    info, "The deployment information sheet is updated again at the next save.")
        # Close the deployment: back to Setup
        self.deployment = None
        self.review.beats = None
        for i in range(1, len(TAB_NAMES)):
            self.tabs.setTabEnabled(i, False)
        self.setup.show_list()
        self.tabs.setCurrentIndex(SETUP)
        QMessageBox.information(self, "Session finished",
                                f"{dep.name}: saved and closed. Open it again from the list "
                                "to carry on.")

    # -------------------------------------------------------------------------
    def _show_error(self, title, message, details):
        """An error popup; 'Show Details…' holds the full technical text,
        which can be selected and copied."""
        print(details)                                   # also in the Console
        box = QMessageBox(QMessageBox.Critical, "BEAT", f"{title}\n\n{message}", parent=self)
        box.setDetailedText(details)
        box.exec()

    def closeEvent(self, event):
        """The window is closing: unsaved review changes? Then remember the
        window's size and position."""
        if not self._ok_to_leave():
            event.ignore()
            return
        preferences.set_window_geometry(self.saveGeometry())
        super().closeEvent(event)


def run():
    """Starts the app (called by beat/main.py)."""
    import pyqtgraph as pg
    app = pg.mkQApp("BEAT")              # Qt's application object (one per app)
    app.setWindowIcon(theme.icon())
    theme.apply(app, preferences.theme_mode())    # light / dark (the ⚙ menu)
    window = MainWindow()
    window.show()
    app.exec()                          # runs until the window is closed
