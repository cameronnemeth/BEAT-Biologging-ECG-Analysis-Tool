# =============================================================================
# beat/tabs/detection_tab.py: the Automatic detection tab
# =============================================================================
# Replaces the AUTOMATIC R-WAVE DETECTION section of BEAT.m v5.0 and its
# detection tuning window (detectionTuningWindow, detectTuneUpdate).
#
# Panels: acceleration and depth strips (if any; "Show" boxes) and the
# FILTERED ECG with RED CIRCLES on the detected beats. Settings on the
# right, in two tabs (as in v5.0):
#   Main     - Min and Max heart rate (usually the only values to check)
#   Advanced - Strictness and Shape cut-off, then the peak measurements
#              (hover over a name or box for its description)
# Every change (arrows, or typing then Enter) re-runs detection on the
# whole tag-on period, in the background so the window never freezes.
#   Reset           : back to the starting values
#   Apply & continue: uses the current values and moves on
#
# LOCKED (stage f): once the deployment has a review (saved, or with edits),
# this tab is view-only: the settings used are shown, detection runs with
# them so you can see what it found, but nothing can be changed. "Redo
# automatic detection..." asks first (the review would be replaced), then
# unlocks the tab; the saved review is copied to a dated backup before the
# new one is saved over it (main_window.py does that).
# =============================================================================

import numpy as np
from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import (QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QScrollArea, QSpinBox, QTabWidget, QVBoxLayout,
                               QWidget)

from beat.core.defaults import DETECTION_DEFAULTS
from beat.core.detection import detect_shape_rhythm
from beat.core.sheets import species_ranges
from beat.trace_view import StripToggles, TraceView
from beat import theme

BEAT_RED = (218, 26, 50)             # Senators red #DA1A32, as on the Review tab
FIRST_VIEW_S = 30

# The settings: field, label, typical range, description, tab, group heading,
# then the box: decimals, step, minimum, maximum (as in v5.0's spec table)
SPEC = [
    ("minHR", "Min heart rate (bpm)", "slowest expected",
     "A gap longer than 60 / min HR seconds ends the rhythm (the detector starts again "
     "after it), and in the review any beat after such a gap becomes an x. Set a little "
     "below the slowest real heart rate expected.", "main", "", 1, 1, 0.1, 1000),
    ("maxHR", "Max heart rate (bpm)", "fastest expected",
     "Beats can never be closer together than 60 / max HR seconds. Set a little above "
     "the fastest real heart rate expected (e.g. at the surface).", "main", "", 1, 1, 0.1, 2000),
    ("strictness", "Strictness", "typical 0-2",
     "How sure the detector must be before it keeps a beat. For each beat it looks at the "
     "other peaks close by that could have been the beat instead: those within about a third "
     "of a beat interval either side of it (and between its neighbouring beats). Confidence = "
     "how much better the chosen peak fits (shape, height, timing) than the best of those. "
     "Beats with a confidence below Strictness are dropped. 0 = keep all; higher = fewer "
     "false beats, more missed.", "adv", "Choosing beats", 2, 0.25, 0, 20),
    ("shapeCutoff", "Shape cut-off", "typical 0.75-0.90",
     "How closely a peak must match the typical beat shape of this deployment (1 = "
     "identical, 0 = unrelated); peaks below it are penalised. Lower (e.g. 0.75) if beat "
     "shape varies: more beats found, but more false. Higher (e.g. 0.90): fewer false, "
     "more missed.", "adv", "", 2, 0.01, 0, 1),
    ("minStandOut", "Stands-out ratio", "typical 3-30",
     "Times taller than the background (typical level between beats). Peaks reaching only "
     "half of this are still considered, so small real beats are not thrown away before "
     "their shape and rhythm are judged; they just start with a lower score. Raise: fewer "
     "noise bumps; lower: catches small beats.",
     "adv", "Peak measurements", 1, 1, 0.1, 1000),
    ("minSteepness", "Steepness ratio", "typical 3-20",
     "Times steeper its rise/fall must be than the background. As for Stands-out, peaks "
     "reaching half of this are still considered, with a lower starting score. Raise to "
     "reject rounded bumps (T waves, movement).", "adv", "", 1, 0.5,
     0.1, 1000),
    ("maxWidthMs", "Max width (ms)", "typical 50-120",
     "Widest a peak can be (at half its height); peaks up to twice this are still "
     "considered (for the same reason). Lower to reject broad bumps; raise for wide QRS.",
     "adv", "", 0, 5, 1, 2000),
    ("noiseWindowS", "Noise window (s)", "typical 3-10",
     "Seconds used to measure the background (typical level between beats). The "
     "background is measured every second (typical size of the signal and of its slope), "
     "then smoothed over this many seconds; each peak's Stands-out and Steepness are its "
     "size and slope divided by the background where it sits. Shorter adapts faster to "
     "noisy patches.", "adv", "", 0, 1, 1, 600),
    ("maxRelSize", "Oversized size (x)", "typical 2-5",
     "A beat this many times bigger than its neighbours is removed (e.g. surfacing). "
     "Lower removes more.", "adv", "", 1, 0.5, 1, 100),
    ("nNeighbors", "Neighbours each side", "typical 3-10",
     "How many beats on each side it is compared with, for the oversized check.",
     "adv", "", 0, 1, 1, 50),
]
FIELDS = [row[0] for row in SPEC]


class DetectThread(QThread):
    """Runs detection in the background."""
    done = Signal(object, object, int, dict)        # beats, cand, n_oversized, settings used

    def __init__(self, t, x, fs, settings):
        super().__init__()
        self.args = (t, x, fs, settings)

    def run(self):
        beats, cand, n_over = detect_shape_rhythm(*self.args)
        self.done.emit(beats, cand, n_over, self.args[3])


def _grey(text, size=11):
    label = QLabel(text)
    theme.role(label, "note")
    label.setStyleSheet(f"font-size: {size}px;")
    label.setWordWrap(True)
    return label


class DetectionTab(QWidget):
    """The Automatic detection tab."""

    applied = Signal(dict, object)       # Apply & continue: (detection values, beats table)
    redo_requested = Signal()            # "Redo automatic detection..." on the locked tab

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tagged = None
        self.filtered = None
        self.beats = None
        self.start_values = {}
        self.thread = None
        self.rerun = False               # a change came in while detecting: run again after
        self.auto_apply = False          # True: Apply & continue by itself when detection is done
        self.locked = False              # view-only: the deployment has a review

        # --- Left: title, Show boxes, panels --------------------------------------
        self.title = QLabel("Automatic detection")
        self.title.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.summary = QLabel("")
        self.toggles = StripToggles()
        self.toggles.changed.connect(self._draw)
        self.view = TraceView()
        left = QVBoxLayout()
        left.addWidget(self.title)
        left.addWidget(self.summary)
        left.addWidget(self.toggles)
        left.addWidget(self.view, stretch=1)

        # --- Right: Main / Advanced tabs ---------------------------------------------
        self.box, self.range_label = {}, {}
        pages = {"main": QWidget(), "adv": QWidget()}
        grids = {"main": QVBoxLayout(pages["main"]), "adv": QGridLayout(pages["adv"])}
        grids["main"].addWidget(_grey(
            "Shape and rhythm detector: beats are chosen by their shape (learned from this "
            "deployment) and by their rhythm. Check the heart rate range here; everything "
            "else is on Advanced."))
        grids["adv"].addWidget(_grey("Each setting with its description (also shown when "
                                     "you hover over it)."), 0, 0, 1, 3)
        adv_row = 1
        for field, label, typical, desc, tab, group, dec, step, lo, hi in SPEC:
            box = QSpinBox() if dec == 0 and field == "nNeighbors" else QDoubleSpinBox()
            if isinstance(box, QDoubleSpinBox):
                box.setDecimals(dec)
            box.setRange(lo, hi)
            box.setSingleStep(step)
            box.setKeyboardTracking(False)          # typing applies on Enter
            box.setToolTip(desc)
            box.valueChanged.connect(self._schedule)
            name = QLabel(label)
            name.setToolTip(desc)
            rng = QLabel("")
            theme.role(rng, "range")
            rng.setStyleSheet("font-size: 11px;")
            rng.setToolTip("Range used in other deployments of the same species "
                           "(n = number of deployments)")
            self.box[field], self.range_label[field] = box, rng
            if tab == "main":
                name.setStyleSheet("font-weight: bold;")
                g = grids["main"]
                g.addSpacing(8)
                g.addWidget(name)
                g.addWidget(rng)
                row = QHBoxLayout()
                row.addWidget(box)
                row.addWidget(QLabel(typical))
                g.addLayout(row)
                g.addWidget(_grey(desc))
            else:
                g = grids["adv"]
                if group:
                    head = QLabel(group)
                    head.setStyleSheet("font-weight: bold; font-size: 15px;")
                    head.setIndent(0)                # line up with the bold names below
                    head.setMargin(0)
                    head.setContentsMargins(0, 10, 0, 0)
                    g.addWidget(head, adv_row, 0, 1, 3)
                    adv_row += 1
                name.setStyleSheet("font-weight: bold;")
                g.addWidget(name, adv_row, 0)
                g.addWidget(box, adv_row, 1)
                g.addWidget(_grey(typical), adv_row, 2)
                g.addWidget(rng, adv_row + 1, 0, 1, 3)
                g.addWidget(_grey(desc), adv_row + 2, 0, 1, 3)   # description written out
                adv_row += 3
        grids["main"].addStretch()
        grids["adv"].setRowStretch(adv_row, 1)
        settings_tabs = QTabWidget()
        settings_tabs.addTab(pages["main"], "Main")
        adv_scroll = QScrollArea()                  # scrolls if the window is short
        adv_scroll.setWidget(pages["adv"])
        adv_scroll.setWidgetResizable(True)
        adv_scroll.setFrameShape(QFrame.NoFrame)
        settings_tabs.addTab(adv_scroll, "Advanced")

        self.status = QLabel("")
        self.status.setWordWrap(True)
        reset = QPushButton("Reset")
        reset.setToolTip("Back to the starting values")
        reset.clicked.connect(self._reset)
        self.reset_btn = reset

        # The lock note (only shown when the deployment has a review)
        self.lock_frame = QFrame()
        theme.role(self.lock_frame, "lock")             # gold note (beat/theme.py)
        lock_box = QVBoxLayout(self.lock_frame)
        self.lock_text = QLabel("")
        self.lock_text.setWordWrap(True)
        redo = QPushButton("Redo automatic detection…")
        redo.setToolTip("Asks first: the review would be replaced by new automatic detections")
        redo.clicked.connect(self.redo_requested.emit)
        self.redo_btn = redo
        lock_box.addWidget(self.lock_text)
        lock_box.addWidget(redo)
        self.lock_frame.hide()
        self.apply_btn = QPushButton("Apply && continue")
        self.apply_btn.setDefault(True)
        theme.primary(self.apply_btn)
        self.apply_btn.clicked.connect(self._apply)
        buttons = QHBoxLayout()
        buttons.addWidget(reset)
        buttons.addWidget(self.apply_btn)

        panel = QFrame()
        panel.setFrameShape(QFrame.StyledPanel)
        panel.setFixedWidth(380)
        right = QVBoxLayout(panel)
        heading = QLabel("Detection settings")
        heading.setStyleSheet("font-weight: bold;")
        right.addWidget(heading)
        self.source = _grey("")
        right.addWidget(self.source)
        right.addWidget(self.lock_frame)
        right.addWidget(settings_tabs, stretch=1)
        right.addWidget(self.status)
        right.addLayout(buttons)

        layout = QHBoxLayout(self)
        layout.addLayout(left, stretch=1)
        layout.addWidget(panel)

        self.timer = QTimer(self)                  # wait for quick clicks to finish
        self.timer.setSingleShot(True)
        self.timer.setInterval(300)
        self.timer.timeout.connect(self._detect)

    # -------------------------------------------------------------------------
    def load(self, deployment, tagged, filtered, keep_view=False, start_values=None,
             source=None):
        """Shows the tag-on period with its filtered ECG, and runs detection
        with the deployment's detection settings."""
        old_range = self.view.view_range() if (keep_view and self.view.panels) else None
        self.tagged, self.filtered, self.fs = tagged, filtered, deployment.fs
        self.title.setText(f"Automatic detection: {deployment.name}")
        s = deployment.settings
        # What Reset goes back to: the starting values given (new deployment),
        # else the values recorded in the sheet (built-in values for missing ones)
        self.start_values = start_values or {
            f: (deployment.recorded.get(f) if deployment.recorded.get(f) is not None
                else DETECTION_DEFAULTS[f]) for f in FIELDS}
        rng = species_ranges(deployment.project_dir, s.get("species"), deployment.name, FIELDS)
        for f in FIELDS:
            self.range_label[f].setText(rng[f])
        if source:
            self.source.setText(f"Starting values from: {source}.")
        else:
            missing = [f for f in FIELDS if deployment.recorded.get(f) is None]
            self.source.setText("Starting values from: this deployment's settings sheet"
                                + (f" (not in the sheet, so v5.0's starting values: "
                                   f"{', '.join(missing)})" if missing else "") + ".")
        self._show_values({f: s.get(f) if s.get(f) is not None else self.start_values[f]
                           for f in FIELDS})
        self.toggles.offer(tagged)
        self.view.panels = []
        self.beats = None
        self._draw()
        t = tagged["Time"].to_numpy()
        if old_range:
            self.view.show_range(*old_range)
        else:
            self.view.show_range(t[0], min(t[0] + FIRST_VIEW_S, t[-1]))
        self._detect()

    def set_locked(self, locked, n_beats=0, saved=True, view_only=False):
        """View-only (the deployment has a review) or editable. view_only:
        the review itself was opened view only (no Redo button)."""
        self.locked = locked
        for box in self.box.values():
            box.setEnabled(not locked)
        self.reset_btn.setEnabled(not locked)
        self.apply_btn.setEnabled(not locked and not (self.thread is not None
                                                      and self.thread.isRunning()))
        self.redo_btn.setVisible(not view_only)
        if locked and view_only:
            self.lock_text.setText("<b>View only.</b> This deployment was opened view only: the "
                                   "settings shown are the ones used, and the circles show what "
                                   "they detect. (Start editing on the Review tab to change "
                                   "anything.)")
        elif locked:
            what = "a saved review" if saved else "a review with edits"
            self.lock_text.setText(
                f"<b>View only.</b> This deployment has {what} ({n_beats} beats), so detection "
                "is locked: changing it would replace the review. The settings shown are the "
                "ones used, and the circles show what they detect.")
        self.lock_frame.setVisible(locked)

    def _show_values(self, v):
        for f in FIELDS:
            self.box[f].blockSignals(True)
            self.box[f].setValue(float(v[f]) if isinstance(self.box[f], QDoubleSpinBox)
                                 else int(v[f]))
            self.box[f].blockSignals(False)

    def values(self):
        return {f: self.box[f].value() for f in FIELDS}

    # -------------------------------------------------------------------------
    def _draw(self):
        if self.tagged is None:
            return
        keep = self.view.view_range() if self.view.panels else None
        traces = self.toggles.strips(self.tagged) + [("Filtered ECG", self.filtered, "main")]
        self.view.set_traces(self.tagged["Time"].to_numpy(), traces)
        if keep:
            self.view.show_range(*keep)
        self._draw_beats()

    def _draw_beats(self):
        if self.beats is None:
            return
        # Red circles a little above each peak (5% of the visible height, as v5.0)
        self.view.set_markers("beats", self.beats["Time"].to_numpy(),
                              self.filtered[self.beats["Index"].to_numpy() - 1], BEAT_RED,
                              gap_pct=5)

    def _schedule(self, *args):
        if not self.locked:
            self.timer.start()

    def _detect(self):
        """Runs detection in the background with the values in the boxes.
        If it is already running, it runs again when that finishes."""
        v = self.values()
        if v["minHR"] >= v["maxHR"]:
            self.status.setText("<span style='color:#DA1A32'>Min heart rate must be below "
                                "Max heart rate.</span>")
            return
        if self.thread is not None and self.thread.isRunning():
            self.rerun = True
            return
        self.status.setText("Detecting…")
        self.apply_btn.setEnabled(False)          # (set again when it is done)
        self.thread = DetectThread(self.tagged["Time"].to_numpy(), self.filtered, self.fs, v)
        self.thread.done.connect(self._detected)
        self.thread.start()

    def _detected(self, beats, cand, n_over, used):
        self.beats = beats
        self.apply_btn.setEnabled(not self.locked)
        if self.rerun:                          # values changed meanwhile: go again
            self.rerun = False
            self._detect()
            return
        typical = "-"
        if len(beats) > 1:
            typical = f"{60 / np.median(np.diff(beats['Time'].to_numpy())):.1f} bpm"
        self.summary.setText(f"Detected beats: {len(beats)}   |   peaks in the signal: "
                             f"{len(cand)}   |   removed as oversized: {n_over}   |   "
                             f"typical heart rate: {typical}")
        self.status.setText("Detection up to date." + (" (View only.)" if self.locked else ""))
        self.used = used
        self._draw_beats()
        if self.auto_apply:                     # picking up an unfinished set-up whose
            self.auto_apply = False             # detection was already applied: go on
            self._apply()

    def _reset(self):
        self._show_values(self.start_values)
        self._detect()

    def _apply(self):
        self.timer.stop()
        if self.locked:
            return
        if self.thread is not None and self.thread.isRunning():
            return
        if self.beats is not None and self.used == self.values():
            self.applied.emit(self.values(), self.beats)
        else:
            self._detect()                      # out of date: detect first, then click again
