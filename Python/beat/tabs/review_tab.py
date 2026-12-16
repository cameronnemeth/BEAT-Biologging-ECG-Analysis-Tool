# =============================================================================
# beat/tabs/review_tab.py: the Review tab
# =============================================================================
# Replaces the REVIEW section of BEAT.m v5.0 (the review window), built in
# steps:
#   e1: looking - every marker, the hover label, moving through time
#   e2: editing
#   e3: SAVING - Save & keep working (orange = unsaved changes, green = all
#      saved; also Ctrl+S / Cmd+S) and Save & finish session (records
#      progress). The saving itself is done by the main window
#      (main_window.py) with beat/core/saving.py.
#   f3b: EXTREME BEATS mode (the Extreme beats tab shows this same review,
#      with the extreme-beats controls on the right; see enter_extreme)
#   e4: the "Review settings" box at the top right:
#      Min heart rate (recorded in the settings sheets at the next save) and
#      your preferences (saved for you on this computer, in BEAT.ini)
#
# MARKERS (as v5.0)
#   red circle    = certain beat (Certainty 1)
#   green circle  = uncertain beat (Certainty 2; "possible" in v5.0)
#   red x         = certain beat with no known beat before it (NoPriorBeat 1)
#   gold circle   = arrhythmia; gold x = arrhythmia with no beat before it (v5.0: orange)
#   black ring    = the beat has a comment
# Markers sit a little above their peak (Marker gap, 5% of the visible
# height). Hover over a marker: its heart rate and RR interval (or "no
# prior beat"), "arrhythmia", and its comment. Preferences can also show the
# heart rate above every beat (HR labels), and switch the hover label off
# (comments still show when hovering).
# MOVING: drag = move along time, scroll = zoom, Left / Right arrow keys =
# back / forward by 80% of the window (click the plot first so it has the
# keyboard).
#
# EDITING (as v5.0; on a Mac, Cmd does what Ctrl does)
#   Click on empty space      -> add a red circle
#   Shift + click             -> add a green circle
#   Ctrl + click              -> add a red x
#   A + click (hold A)        -> add a gold circle (arrhythmia)
#   Click on a marker         -> remove it
#   Shift + click on a marker -> red <-> green (not on an x or arrhythmia)
#   Ctrl + click on a marker  -> circle <-> x (green becomes a red x; the
#                                first beat always stays an x)
#   A + click on a marker     -> arrhythmia on / off (green becomes gold)
#   Right-click = Ctrl + click; middle-click = Shift + click (as v5.0)
#   Shift + drag              -> select a span (drag past the left/right edge
#                                to scroll: faster the further past)
#   Delete / Backspace        -> remove every marker in the span; the first
#                                beat after it becomes an x
#   Esc (or any click)        -> cancel the selection
#   Z                         -> undo (repeat to undo more; up to 200 steps)
#   (a Min heart rate change has its own Undo button beside the box)
#   C (pointer over a marker) -> add, edit or remove its comment
# New markers snap to the highest point of the filtered ECG within the snap
# distance (100 ms unless changed in Review settings) of the click. After every edit: the first beat, and any
# beat after a gap longer than 60 / Min heart rate, is an x.
# =============================================================================

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout,
                               QHBoxLayout, QLineEdit, QMessageBox,
                               QInputDialog, QLabel, QPushButton, QRadioButton, QTabWidget,
                               QVBoxLayout,
                               QWidget)

from beat import preferences
from beat.core.sheets import species_ranges

from beat.core.review import (Beats, enforce_min_hr, extreme_cutoffs, extreme_flags,
                              extreme_half_width, extreme_heart_rates, heart_rates)
from beat.trace_view import StripToggles, TraceView
from beat import theme

RED = (218, 26, 50)          # Senators red #DA1A32 (v5.0 used [0.85 0 0]; Cameron's choice)
GREEN = (0, 153, 0)          # v5.0 [0 0.6 0]
ORANGE = (183, 146, 87)      # arrhythmias: Senators gold #B79257 (v5.0: orange [1 0.5 0];
                             # Cameron's choice). The name ORANGE is kept in the code.
BLACK = (0, 0, 0)

def sym(colour, char="●"):
    """A coloured marker symbol for the text above the plot, e.g. a red dot."""
    return f"<span style='color:rgb{colour}; font-size:15px'>{char}</span>"


RED_DOT, GREEN_DOT, ORANGE_DOT = sym(RED), sym(GREEN), sym(ORANGE)
RED_X, ORANGE_X = sym(RED, "✕"), sym(ORANGE, "✕")


def theme_ring():
    """The comment ring: black, or light grey in dark mode (so it shows)."""
    return theme.c("ring")

# Review preferences (snap distance, click tolerance, marker gap, window
# length) live in beat/preferences.py: v5.0's defaults, or what you set in
# the Review settings box (saved for you on this computer).
CLIMB_S = 0.25               # a click just beside a peak: climb up to this far to its top
UNDO_STEPS = 200             # how many edits Z can undo


class ReviewTab(QWidget):
    """The Review tab."""

    edited = Signal()                         # an edit was made (unsaved changes)
    save_clicked = Signal()                   # Save & keep working (or Ctrl+S)
    finish_clicked = Signal()                 # Save & finish session
    min_hr_changed = Signal(float)            # Min heart rate changed (recorded at the next save)
    start_editing = Signal()                  # "Start editing" clicked in view-only mode

    def __init__(self, parent=None):
        super().__init__(parent)
        self.beats = None
        self.tagged = None
        self.filtered = None
        self.view_only = False
        self.undo = []                        # earlier states of the beats, for Z
        self.selection = None                 # (start, end) of a Shift + drag span, or None
        self.sel_start = None                 # where the Shift + drag began (s)
        self.scroll_px = 0                    # pixels past the plot's edge while selecting
        self.a_held = False                   # A key held: the next click is an arrhythmia click
        self.unsaved = False
        self.last_edit_time = None            # time of the last edit (for % complete, e3)
        self.prefs = preferences.review_prefs()  # snap, click tolerance, marker gap, window length
        self.min_hr_history = []              # (old value, x's it added, from re-ticking?)
        self.auto_x = True                    # Automatic x's (from Min HR) after every edit
        mode, pct, num = preferences.extreme_prefs()
        # Extreme beats (v5.0 R.ext): on = the Extreme beats tab is showing;
        # low/high = the slow/fast cut-offs (bpm), fixed between steps;
        # cur = time of the beat being checked (the star), last = its time
        # after it was edited (star hidden); state = its colour/x/arrhythmia
        # when it got the star (a change = it was edited); which = the list
        # being stepped through (the panel's tabs, EXT_LISTS); certainty =
        # only red (1) or green (2) extreme beats, None = both
        self.ext = dict(on=False, mode=mode, pct=pct, num=num, low=-np.inf, high=np.inf,
                        cur=None, last=None, state=None, which="extreme", certainty=None,
                        zoomed=False)
        self.ext_looped = set()               # lists that loop round without asking (after one OK)
        self.crop = None                      # (from, to) s: the Extreme beats time range
        self.review_range = None              # where Review was (restored when you go back)
        self.ext_range = None                 # where Extreme beats was
        self.ext_waiting = None               # "start" / "end": the next click sets that time
        self.scroll_timer = QTimer(self)      # auto-scroll while a selection is past the edge
        self.scroll_timer.setInterval(50)     # every 0.05 s (as v5.0)
        self.scroll_timer.timeout.connect(self._auto_scroll)

        self.title = QLabel("Review")
        self.title.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.help = QLabel("")
        self.help.setWordWrap(True)
        self.legend = QLabel("")                # what each marker means
        self.counts = QLabel("")
        self.counts.setStyleSheet("font-weight: bold;")
        self.status = QLabel("")                # short messages (e.g. how to comment)
        theme.role(self.status, "status")
        self.status.setWordWrap(True)
        self.jump_btn = QPushButton("Go to added part")   # after a tag on/off change
        self.jump_btn.clicked.connect(self._jump)
        self.jump_btn.hide()
        self.jump_parts, self.jump_next = [], 0
        self.toggles = StripToggles()
        self.toggles.changed.connect(self._draw)
        self.view = TraceView()
        self.view.mouse_moved.connect(self._hover)
        self.view.mouse_left.connect(self._hide_hover)
        self.view.key_pressed.connect(self._key)
        self.view.key_released.connect(self._key_release)
        self.view.clicked.connect(self._click)
        self.view.drag_hook = self._drag

        self.progress = QLabel("")              # stage and % complete (from the last save)
        self.progress.setStyleSheet("font-weight: bold;")
        self.save_btn = QPushButton("Save && keep working")
        self.save_btn.clicked.connect(self.save_clicked.emit)
        self.finish_btn = QPushButton("Save && finish session")
        self.finish_btn.clicked.connect(self.finish_clicked.emit)
        self.edit_btn = QPushButton("Start editing")       # view-only mode only
        theme.primary(self.edit_btn)
        self.edit_btn.setToolTip("Switch from view only to editing this review")
        self.edit_btn.clicked.connect(self.start_editing.emit)
        self.edit_btn.hide()
        self.view_note = QLabel("View only: nothing can be changed or saved.")
        theme.role(self.view_note, "note")
        self.view_note.hide()
        buttons = QHBoxLayout()
        buttons.addWidget(self.progress)
        buttons.addStretch()
        buttons.addWidget(self.view_note)
        buttons.addWidget(self.edit_btn)
        buttons.addWidget(self.save_btn)
        buttons.addWidget(self.finish_btn)
        save_key = QShortcut(QKeySequence.Save, self)    # Ctrl+S (Cmd+S on a Mac)
        save_key.setContext(Qt.WidgetWithChildrenShortcut)
        save_key.activated.connect(self.save_clicked.emit)

        # Top: the text on the left, the Review settings box on the right
        left = QVBoxLayout()
        status_row = QHBoxLayout()
        status_row.addWidget(self.status)
        status_row.addSpacing(10)
        status_row.addWidget(self.jump_btn)      # right after the message
        status_row.addStretch(1)
        for w in (self.title, self.legend, self.help, self.counts):
            left.addWidget(w)
        left.addLayout(status_row)
        left.addWidget(self.toggles)
        left.addStretch()
        top = QHBoxLayout()
        top.addLayout(left, stretch=1)
        top.addWidget(self._settings_box(), alignment=Qt.AlignTop)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        self.ext_panel = self._extreme_panel()
        self.ext_panel.hide()
        middle = QHBoxLayout()
        middle.addWidget(self.view, stretch=1)
        middle.addWidget(self.ext_panel)
        layout.addLayout(middle, stretch=1)
        layout.addLayout(buttons)

    # -------------------------------------------------------------------------
    # The Review settings box (e4; v5.0's review panel)
    # -------------------------------------------------------------------------
    PREF_SPEC = [  # name, label, smallest, largest, step, decimals, typical, description
        ("snapMs", "Snap distance (ms)", 0, 1000, 10, 0, "typ. 50–150",
         "New markers jump to the highest point of the filtered ECG within this distance of "
         "the click. Raise it if markers land beside the peak; lower it if they jump to a "
         "neighbouring bump."),
        ("clickTolerancePx", "Click tolerance (px)", 1, 50, 1, 0, "typ. 5–12",
         "How close (in pixels) a click must be to a marker to count as clicking ON it (which "
         "removes it). Raise it if removing markers takes precise aim; lower it if clicks near "
         "a marker remove it by accident."),
        ("markerGapPct", "Marker gap (%)", 0, 30, 1, 0, "typ. 2–10",
         "Space between each peak and its marker, as % of the plot height on screen (looks the "
         "same however far you zoom)."),
        ("reviewWindowS", "Window length (s)", 1, 3600, 5, 0, "e.g. 10–60",
         "Width of the view when a review opens (applies from the next review). Zoom freely "
         "after."),
    ]

    def _settings_box(self):
        """Two tabs at the top right: Review settings (this deployment) and
        Preferences (you, on this computer)."""
        tabs = QTabWidget()
        page = QWidget()
        tabs.addTab(page, "Review settings")
        grid = QGridLayout(page)
        grid.setVerticalSpacing(4)
        grid.setContentsMargins(8, 6, 8, 6)
        grey, blue = "note", "range"                      # text roles (beat/theme.py)

        # --- Min heart rate (this deployment; recorded in the settings sheets)
        d_hr = ("Any beat after a gap longer than 60 / min HR seconds becomes an x, after every "
                "edit (x's are never removed). Set slightly below the slowest real heart rate "
                "expected. This deployment only: recorded in the settings sheets at the next save.")
        lab = QLabel("<b>Min heart rate (bpm)</b>")
        lab.setToolTip(d_hr)
        self.min_hr_box = QDoubleSpinBox()
        self.min_hr_box.setRange(0.1, 300)
        self.min_hr_box.setDecimals(2)
        self.min_hr_box.setSingleStep(0.5)
        self.min_hr_box.setKeyboardTracking(False)   # act on Enter, not every keystroke
        # Typing + Enter only: no arrows, and the mouse wheel does not change it
        # (each step would be a change with its own Undo)
        self.min_hr_box.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self.min_hr_box.wheelEvent = lambda event: event.ignore()
        self.min_hr_box.keyPressEvent = self._min_hr_key(self.min_hr_box.keyPressEvent)
        self.min_hr_box.setToolTip(d_hr)
        self.min_hr_box.valueChanged.connect(self._min_hr_set)
        self.gap_text = QLabel("")
        self.gap_text.setStyleSheet("font-weight: normal;")
        self.min_hr_range = QLabel("")
        theme.role(self.min_hr_range, blue)
        self.min_hr_range.setToolTip("Range used in other deployments of the same species "
                                     "(n = number of deployments)")
        self.min_hr_undo_btn = QPushButton("Undo")
        self.min_hr_undo_btn.setStyleSheet("font-weight: normal;")
        self.min_hr_undo_btn.setToolTip("Undo the last Min heart rate change: the old value "
                                        "comes back and the x's it added are removed (your "
                                        "other edits stay)")
        self.min_hr_undo_btn.setEnabled(False)
        self.min_hr_undo_btn.clicked.connect(self._min_hr_undo)
        grid.addWidget(lab, 0, 0)
        grid.addWidget(self.min_hr_box, 0, 1)
        grid.addWidget(self.gap_text, 0, 2)
        grid.addWidget(self.min_hr_undo_btn, 0, 3)
        self.auto_x_box = QCheckBox("Automatic x's")
        self.auto_x_box.setStyleSheet("font-weight: normal;")
        self.auto_x_box.setChecked(True)
        self.auto_x_box.setToolTip("Untick for full manual control: x's already there stay, but "
                                   "no new ones are added after edits (until ticked again). "
                                   "On again each time a review opens.")
        self.auto_x_box.toggled.connect(self._auto_x_set)
        grid.addWidget(self.auto_x_box, 0, 4, 1, 2)
        grid.addWidget(self.min_hr_range, 1, 1, 1, 3)
        why = QLabel("Places the automatic x's: after every edit, a beat after a longer gap than "
                     "this allows becomes an x. Set it below the slowest expected heart rate "
                     "(type, then Enter). Too high turns real beats into x's: click Undo. "
                     "Untick Automatic x's for full manual control (existing x's stay).")
        theme.role(why, grey)
        why.setWordWrap(True)
        grid.addWidget(why, 2, 0, 1, 6)

        grid.setRowStretch(3, 1)

        # --- Preferences tab (you, on this computer), two per row
        page = QWidget()
        tabs.addTab(page, "Preferences")
        grid = QGridLayout(page)
        grid.setVerticalSpacing(4)
        grid.setContentsMargins(8, 6, 8, 6)
        head = QLabel("Saved for you on this computer (hover over a name for what it does).")
        theme.role(head, blue)
        grid.addWidget(head, 0, 0, 1, 6)
        self.pref_boxes = {}
        for i, (name, label, lo, hi, step, dec, typical, desc) in enumerate(self.PREF_SPEC):
            row, col = 1 + i // 2, (i % 2) * 3
            lab = QLabel(label)
            lab.setStyleSheet("font-weight: normal;")
            lab.setToolTip(desc)
            spin = QDoubleSpinBox()
            spin.setRange(lo, hi)
            spin.setSingleStep(step)
            spin.setDecimals(dec)
            spin.setKeyboardTracking(False)
            spin.setValue(self.prefs[name])
            spin.setToolTip(desc)
            spin.valueChanged.connect(lambda v, n=name: self._pref_set(n, v))
            typ = QLabel(typical)
            theme.role(typ, grey)
            grid.addWidget(lab, row, col)
            grid.addWidget(spin, row, col + 1)
            grid.addWidget(typ, row, col + 2)
            self.pref_boxes[name] = spin
        defaults = QPushButton("Defaults")
        defaults.setToolTip("Your preferences back to BEAT's defaults (snap 100 ms, click "
                            "tolerance 8 px, marker gap 5%, window 20 s, HR labels off, hover "
                            "labels on)")
        defaults.setStyleSheet("font-weight: normal;")
        defaults.clicked.connect(self._pref_defaults)
        grid.addWidget(defaults, 3, 0, alignment=Qt.AlignLeft)
        # Tick boxes beside Defaults: the labels
        row = QHBoxLayout()
        row.setSpacing(16)
        for name, label, desc in (
                ("hrLabels", "Show HR labels",
                 "The heart rate above every beat, in the beat's colour (x's have none). When "
                 "beats are close together the labels stack up to 3 rows; those that still do "
                 "not fit are hidden until you zoom in."),
                ("hoverLabels", "Show hover labels",
                 "Heart rate and RR interval when the pointer is on a marker. Comments always "
                 "show when hovering, also with this off.")):
            box = QCheckBox(label)
            box.setStyleSheet("font-weight: normal;")
            box.setToolTip(desc)
            box.setChecked(bool(self.prefs[name]))
            box.toggled.connect(lambda on, n=name: self._pref_set(n, int(on)))
            row.addWidget(box)
            self.pref_boxes[name] = box
        row.addStretch()
        grid.addLayout(row, 3, 1, 1, 5)
        grid.setRowStretch(4, 1)
        return tabs

    def _pref_set(self, name, value):
        """A preference changed: save it for you and use it straight away
        (the window length is used from the next review)."""
        self.prefs[name] = value
        preferences.set_review_pref(name, value)
        if name in ("markerGapPct", "hrLabels") and self.beats is not None:
            self._draw_markers()

    def _pref_defaults(self):
        for name, default in preferences.REVIEW_PREF_DEFAULTS.items():
            box = self.pref_boxes[name]                      # saves and applies each one
            if isinstance(box, QCheckBox):
                box.setChecked(bool(default))
            else:
                box.setValue(default)

    def _auto_x_set(self, on):
        """Automatic x's ticked / unticked. Off: nothing changes now, and no
        new x's are added after edits (Min HR is not used). On again: Min HR
        applies again straight away (Undo takes those new x's back)."""
        self.auto_x = on
        self.min_hr_box.setEnabled(on and not self.view_only)
        if self.beats is None:
            return
        if not on:
            self.status.setText("Automatic x's off: full manual control (the x's already "
                                "there stay).")
            return
        was_x = self.beats.no_prior.copy()
        self._after_edit()
        new_x = self.beats.time[self.beats.no_prior & ~was_x]
        if new_x.size:                          # the Undo button can take these back
            self.min_hr_history.append((self.min_hr, new_x, True))
            self.min_hr_undo_btn.setEnabled(True)
        self.status.setText(f"Automatic x's on again: {new_x.size} new x"
                            f"{'' if new_x.size == 1 else 's'}"
                            + (" (Undo takes them back)." if new_x.size else "."))

    @staticmethod
    def _min_hr_key(original):
        """The Up / Down / Page keys would step the value: ignore them."""
        def handler(event):
            if event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_PageUp, Qt.Key_PageDown):
                event.ignore()
                return
            original(event)
        return handler

    def _show_min_hr(self):
        self.min_hr_box.blockSignals(True)                   # showing it is not a change
        self.min_hr_box.setValue(self.min_hr)
        self.min_hr_box.blockSignals(False)
        self.gap_text.setText(f"= gaps > {60 / self.min_hr:.3g} s")

    def _min_hr_set(self, value):
        """Min heart rate changed (v5.0 reviewSetMinHR): beats after a gap
        longer than 60 / min HR become x's (none are removed)."""
        if self.beats is None or value == self.min_hr:
            return
        if self.view_only:
            self._show_min_hr()
            return
        was_x = self.beats.no_prior.copy()
        old = self.min_hr
        self.min_hr = value
        self._show_min_hr()
        self._after_edit()                                   # adds the x's, marks unsaved
        new_x = self.beats.time[self.beats.no_prior & ~was_x]
        # Remember the change, for the Undo button beside the box
        self.min_hr_history.append((old, new_x, False))
        self.min_hr_undo_btn.setEnabled(True)
        added = new_x.size
        self.status.setText(f"Min heart rate {old:g} → {value:g} bpm: {added} new x"
                            f"{'' if added == 1 else 's'} (Undo beside the box takes it back). "
                            "Recorded in the settings sheets at the next save.")
        self.min_hr_changed.emit(value)

    def _min_hr_undo(self):
        """The Undo button beside Min heart rate: the previous value comes
        back and the x's that change added become circles again (if those
        beats are still there). Other edits are kept."""
        if not self.min_hr_history or self.view_only:
            return
        old, new_x, was_tick = self.min_hr_history.pop()
        b = self.beats
        hit = np.isin(b.time, new_x)
        b.no_prior[hit] = False
        if was_tick:
            # Those x's came from ticking Automatic x's again: undoing that means
            # unticking it (otherwise the same rule would put them straight back)
            self.auto_x_box.blockSignals(True)
            self.auto_x_box.setChecked(False)
            self.auto_x_box.blockSignals(False)
            self.auto_x = False
            self.min_hr_box.setEnabled(False)
        self.min_hr = old
        self._show_min_hr()
        self._after_edit()                     # (the first beat stays an x)
        back = int((hit & ~b.no_prior).sum())  # what really went back (not just tried)
        self.min_hr_undo_btn.setEnabled(bool(self.min_hr_history))
        what = ("Automatic x's off again" if was_tick
                else f"Min heart rate back to {old:g} bpm")
        self.status.setText(f"Undone: {what}; {back} x{'' if back == 1 else 's'} back to "
                            f"circle{'' if back == 1 else 's'}.")
        self.min_hr_changed.emit(old)

    # -------------------------------------------------------------------------
    def load(self, deployment, tagged, filtered, beats, source_text=""):
        """Shows a review: the tag-on period, its filtered ECG and the beats."""
        self.tagged, self.filtered, self.beats = tagged, filtered, beats
        self.t = tagged["Time"].to_numpy()
        self.fs = deployment.fs
        self.min_hr = float(deployment.settings["minHR"])
        self._show_min_hr()
        rng = species_ranges(deployment.project_dir, deployment.settings.get("species"),
                             deployment.name, ["minHR"])["minHR"]
        self.min_hr_range.setText(rng)
        self.min_hr_box.setEnabled(not self.view_only)
        self.undo, self.selection, self.unsaved = [], None, False
        self.offer_jump([])
        # A new review: extreme beats start afresh (and Review mode is shown)
        self.ext.update(on=False, cur=None, last=None, state=None, zoomed=False)
        self.crop, self.review_range, self.ext_range, self.ext_waiting = None, None, None, None
        self.ext_panel.hide()
        self.ext_colour[None].setChecked(True)           # Red / Green / Both: back to Both
        self.ext_looped = set()
        self.view.y_clip = None
        self.ext_from.clear()
        self.ext_to.clear()
        self.min_hr_history = []
        self.min_hr_undo_btn.setEnabled(False)
        self.auto_x_box.blockSignals(True)     # each review opens with Automatic x's on
        self.auto_x_box.setChecked(True)
        self.auto_x_box.blockSignals(False)
        self.auto_x = True
        self.min_hr_box.setEnabled(not self.view_only)
        self.last_edit_time = None
        self.title.setText(f"Review: {deployment.name}" + (f"   ({source_text})" if source_text else ""))
        self.legend_and_help()
        self.toggles.offer(tagged)
        self.view.panels = []
        self._draw()
        self.view.show_range(self.t[0], min(self.t[0] + self.prefs["reviewWindowS"], self.t[-1]))
        self.set_unsaved(False)
        self.set_view_only(False)                        # (the main window may then set it)

    def _draw(self):
        if self.tagged is None:
            return
        keep = self.view.view_range() if self.view.panels else None
        traces = self.toggles.strips(self.tagged) + [("Filtered ECG", self.filtered, "main")]
        self.view.set_traces(self.t, traces)
        self.hover = pg.TextItem("", color=(0, 0, 0), fill=pg.mkBrush(255, 255, 224),
                                 border=pg.mkPen(100, 100, 100), anchor=(0, 0.5))
        self.hover.setZValue(100)
        self.hover.hide()
        self.view.main_plot.addItem(self.hover, ignoreBounds=True)
        # The selection band (light blue, full height), hidden until used
        self.band = pg.LinearRegionItem(values=(0, 0), movable=False,
                                        brush=pg.mkBrush(77, 128, 255, 50),
                                        pen=pg.mkPen(None))
        self.band.setZValue(-10)
        self.band.hide()
        self.view.main_plot.addItem(self.band, ignoreBounds=True)
        if keep:
            self.view.show_range(*keep)
        if self.ext["on"]:
            self._apply_crop_limits()
        self._draw_markers()

    def _beat_heights(self):
        """The filtered ECG at each beat (its marker sits just above it)."""
        return self.filtered[self._sample_at(self.beats.time)]

    def _climb(self, j, i1, i2):
        """From sample j at the edge of the window i1..i2, walk uphill on the
        filtered ECG to the top of the peak, at most CLIMB_S seconds."""
        x = self.filtered
        limit = int(round(CLIMB_S * self.fs))
        if j == i1:
            k = j
            while k > 0 and j - k < limit and x[k - 1] > x[k]:
                k -= 1
            return k
        if j == i2:
            k = j
            while k < x.size - 1 and k - j < limit and x[k + 1] > x[k]:
                k += 1
            return k
        return j

    def _sample_at(self, times):
        """The sample nearest to each time, looked up in the time column
        itself. (v5.0 worked it out as round((time - t1) * fs), which drifts
        if the time column has a gap or its rate is not exactly fs: markers
        then sat beside their peaks, and clicks searched in the wrong place.)"""
        times = np.atleast_1d(np.asarray(times, float))
        i = np.clip(np.searchsorted(self.t, times), 1, self.t.size - 1)
        left_closer = (times - self.t[i - 1]) <= (self.t[i] - times)
        return np.where(left_closer, i - 1, i)

    def _draw_markers(self):
        """Red, green and gold (arrhythmia) circles, red and gold x's, rings."""
        self._hide_hover()                                 # markers moving: hide any label
        self.view.clear_labels()                           # (drawn again below, if on)
        b = self.beats
        y = self._beat_heights()
        x = b.no_prior
        arr = b.arrhythmia
        groups = [  # name, which beats, colour, symbol, size, filled, outline width
            ("red", ~x & ~arr & (b.certainty == 1), RED, "o", 9, True, 1),
            ("green", ~x & ~arr & (b.certainty == 2), GREEN, "o", 9, True, 1),
            ("orange", ~x & arr, ORANGE, "o", 9, True, 1),
            ("x", x & ~arr, RED, "x", 14, True, 2),
            ("orange_x", x & arr, ORANGE, "x", 14, True, 2),
            ("ring", np.array([c != "" for c in b.comment], dtype=bool), theme_ring(), "o", 18,
             False, 1.5),
        ]
        for name, sel, colour, symbol, size, filled, width in groups:
            self.view.set_markers(name, b.time[sel], y[sel], colour, size=size,
                                  gap_pct=self.prefs["markerGapPct"], symbol=symbol, filled=filled, width=width)
        star = self._ext_star()                            # Extreme beats: the beat being checked
        if star is None:
            self.view.set_markers("star", [], [], RED)
        else:
            self.view.set_markers("star", [star[0]], [star[1]], star[2], size=22,
                                  gap_pct=self.prefs["markerGapPct"], symbol="star",
                                  width=1.5)
        if self.prefs["hrLabels"]:
            self._draw_hr_labels(y, star)
        if self.ext["on"]:
            self.ext_counter.setText(self._ext_counter_text())
        self._update_counts()

    def _draw_hr_labels(self, y, star):
        """The heart rate above every beat (the HR labels preference), in the
        beat's colour. None on x's and the first beat: no heart rate."""
        b = self.beats
        _, hr = heart_rates(b)
        text = ["" if np.isnan(v) else f"{v:.1f} bpm" for v in hr]
        colours = [ORANGE if a else (GREEN if c == 2 else RED)
                   for a, c in zip(b.arrhythmia, b.certainty)]
        # Marker sizes (px from the middle): circle or x, comment ring, star
        radius = np.where([c != "" for c in b.comment], 10.0, np.where(b.no_prior, 8.0, 5.0))
        if star is not None:
            radius[b.time == star[0]] = 12.0
        self.view.set_labels(b.time, y, text, colours, radius)

    def _update_counts(self):
        """The count line, plus the selected span's count while selecting."""
        n, red, green, xs, arrh = self.beats.counts()
        bar = " &nbsp;|&nbsp; "
        text = (f"Beats: {n} &nbsp; ({RED_DOT} {red}{bar}{GREEN_DOT} {green}{bar}"
                f"{RED_X} {xs}{bar}{ORANGE_DOT} {arrh})")
        if self.selection is not None:
            a, b = self.selection
            n_sel = int(((self.beats.time >= a) & (self.beats.time <= b)).sum())
            text += f" &nbsp;&nbsp;&nbsp; >> &nbsp;{n_sel} selected: Delete to remove, Esc to cancel"
        self.counts.setText(text)

    # -------------------------------------------------------------------------
    def _hover(self, xt, yv):
        """Pointer over the plot: if it is within the click tolerance of a
        marker, show that beat's label beside it (v5.0 reviewHover)."""
        self.pointer_time = xt                             # for C (comment)
        b = self.beats
        if b is None or len(b) == 0:
            return
        tol = self.prefs["clickTolerancePx"] * self.view.seconds_per_pixel()
        k = int(np.argmin(np.abs(b.time - xt)))
        if abs(b.time[k] - xt) > tol:
            self._hide_hover()
            return
        lines = []
        if self.prefs["hoverLabels"]:                      # (off: only a comment shows)
            rr, hr = heart_rates(b)
            lines = ["no prior beat"] if (b.no_prior[k] or k == 0) else \
                [f"{hr[k]:.1f} bpm (RR {rr[k]:.2f} s)"]
            if b.arrhythmia[k]:
                lines.append("arrhythmia")
        if b.comment[k]:
            lines.append(f"Comment: {b.comment[k]}")
        if not lines:
            self._hide_hover()
            return
        x0, x1 = self.view.view_range()
        dx = 10 * self.view.seconds_per_pixel()            # 10 pixels to the side
        right_side = b.time[k] > x0 + 0.7 * (x1 - x0)       # near the right edge: label on the left
        self.hover.setAnchor((1, 0.5) if right_side else (0, 0.5))
        self.hover.setText("\n".join(lines))
        self.hover.setPos(b.time[k] - dx if right_side else b.time[k] + dx,
                          self._beat_heights()[k] + self.view.marker_lift())
        self.hover.show()

    def _hide_hover(self):
        if hasattr(self, "hover"):
            self.hover.hide()

    def _key(self, event):
        """Keys (v5.0 reviewKey): arrows move; Z undo; Delete removes the
        selected span; C comment; A held = arrhythmia clicks; Esc cancels."""
        if self.beats is None:
            return
        key = event.key()
        if key in (Qt.Key_Right, Qt.Key_Left):
            x0, x1 = self.view.view_range()
            span = x1 - x0
            shift = 0.8 * span if key == Qt.Key_Right else -0.8 * span
            lo, hi = self._bounds()
            a = min(max(x0 + shift, lo), hi - span)        # stay inside the recording
            self.view.show_range(a, a + span)
        elif key in (Qt.Key_Up, Qt.Key_Down) and self.ext["on"]:
            self._ext_step(+1 if key == Qt.Key_Up else -1)   # Extreme beats: next / previous
        elif key == Qt.Key_A:
            if not event.isAutoRepeat():
                self.a_held = True
        elif key == Qt.Key_Z and not self.view_only:
            if self.undo:
                self.beats = self.undo.pop()
                self._after_edit()
        elif key in (Qt.Key_Delete, Qt.Key_Backspace) and not self.view_only:
            self._delete_span()
        elif key == Qt.Key_C and not self.view_only:
            self._comment()
        elif key == Qt.Key_Escape:
            self._set_selection(None)
        else:
            return
        event.accept()

    def _key_release(self, event):
        if event.key() == Qt.Key_A and not event.isAutoRepeat():
            self.a_held = False

    # -------------------------------------------------------------------------
    # Editing
    # -------------------------------------------------------------------------
    def _save_undo(self):
        """Remembers the beats before an edit, so Z can bring them back."""
        b = self.beats
        snap = Beats(b.time.copy(), b.certainty.copy(), b.no_prior.copy(),
                     b.arrhythmia.copy(), list(b.comment))
        self.undo.append(snap)
        if len(self.undo) > UNDO_STEPS:
            self.undo.pop(0)

    def _after_edit(self):
        """After every change (v5.0 afterEdit): the first beat, and every
        beat after a gap longer than 60 / Min HR s, is an x; then redraw."""
        b = self.beats
        if self.auto_x:                        # off = full manual control (no new x's)
            b.no_prior, _ = enforce_min_hr(b.time, b.no_prior, self.min_hr)
        if len(b):
            b.no_prior[0] = True
        self.set_unsaved(True)
        self._draw_markers()
        self.edited.emit()

    # -------------------------------------------------------------------------
    # EXTREME BEATS (v5.0 section 5): the slowest and fastest heart rates,
    # one at a time. x's, arrhythmias and the beat after each are left out of
    # the list (they are still drawn as usual).
    # -------------------------------------------------------------------------
    EXT_LISTS = [  # the panel's tabs, in order: list name, one, many (for the messages)
        ("extreme", "Extreme beat", "Extreme beats"),
        ("arrhythmia", "Arrhythmia", "Arrhythmias"),
        ("uncertain", "Uncertain beat", "Uncertain beats"),
    ]

    def _extreme_panel(self):
        panel = QFrame()
        panel.setFrameShape(QFrame.StyledPanel)
        panel.setFixedWidth(320)
        box = QVBoxLayout(panel)
        def note(text):
            lab = QLabel(text)
            lab.setWordWrap(True)
            return theme.role(lab, "note")

        self.ext_counter = QLabel("")
        theme.role(self.ext_counter, "counter")
        self.ext_counter.setWordWrap(True)
        box.addWidget(self.ext_counter)

        # Three tabs: the extreme beats, the arrhythmias or the uncertain beats
        # (each one at a time)
        self.ext_tabs = QTabWidget()
        page = QWidget()
        pbox = QVBoxLayout(page)
        pbox.addWidget(note("The slowest and fastest heart rates, one at a time (the star). Not "
                            "listed: x's, arrhythmias and the beat after each."))
        # Red / Green / Both: which of the extreme beats to step through
        row = QHBoxLayout()
        row.addWidget(QLabel("Step through:"))
        self.ext_colour = {}                              # certainty (None = both) -> button
        for certainty, label, colour in ((1, "Red", RED), (2, "Green", GREEN),
                                         (None, "Both", None)):
            btn = QRadioButton(label)
            # Word and dot in the beats' colour; a clear ring, also in dark mode
            btn.setStyleSheet(
                (f"QRadioButton {{ color: rgb{colour}; font-weight: bold; }}" if colour else "")
                + "QRadioButton::indicator { width: 11px; height: 11px; border-radius: 6px;"
                  " border: 1px solid #8A8A8A; background: transparent; }"
                + f"QRadioButton::indicator:checked {{ background: rgb{colour or ORANGE}; }}")
            btn.setFocusPolicy(Qt.NoFocus)                # (the arrow keys stay with the plot)
            btn.setToolTip("Which of the extreme beats Previous / Next go to: red (certain), "
                           "green (uncertain) or both. Every beat stays on the plot, and the "
                           "cut-offs do not change. Both again each time a deployment opens.")
            btn.setChecked(certainty is None)
            btn.toggled.connect(lambda on, c=certainty: self._ext_set_colour(c) if on else None)
            self.ext_colour[certainty] = btn
            row.addWidget(btn)
        row.addStretch()
        pbox.addLayout(row)
        self.ext_mode = QComboBox()
        self.ext_mode.addItems(["Percent of beats (total)", "Number of beats (total)"])
        self.ext_mode.setCurrentIndex(1 if self.ext["mode"] == "num" else 0)
        self.ext_mode.currentIndexChanged.connect(self._ext_set_mode)
        pbox.addWidget(self.ext_mode)
        row = QHBoxLayout()
        self.ext_value = QLineEdit()
        self.ext_value.setFixedWidth(70)
        self.ext_value.editingFinished.connect(self._ext_set_value)
        self.ext_each = QLabel("")
        row.addWidget(self.ext_value)
        row.addWidget(self.ext_each, stretch=1)
        pbox.addLayout(row)
        pbox.addWidget(note("The total, split evenly between slowest and fastest. Uses the "
                            "time range, if set."))
        self.ext_count = QLabel("")
        self.ext_count.setWordWrap(True)
        pbox.addWidget(self.ext_count)
        pbox.addStretch()
        self.ext_tabs.addTab(page, "Extreme beats")

        page = QWidget()
        pbox = QVBoxLayout(page)
        pbox.addWidget(note("Every arrhythmia (gold), one at a time: the one being checked is "
                            "a star. Uses the time range, if set. Edit as usual."))
        self.arr_count = QLabel("")
        self.arr_count.setWordWrap(True)
        pbox.addWidget(self.arr_count)
        pbox.addStretch()
        self.ext_tabs.addTab(page, "Arrhythmias")

        page = QWidget()
        pbox = QVBoxLayout(page)
        pbox.addWidget(note("Every uncertain beat (green), one at a time: the one being checked "
                            "is a star. Uses the time range, if set. Edit as usual (Shift+click "
                            "on it: green to red)."))
        self.unc_count = QLabel("")
        self.unc_count.setWordWrap(True)
        pbox.addWidget(self.unc_count)
        pbox.addStretch()
        self.ext_tabs.addTab(page, "Uncertain")
        self.ext_tabs.setUsesScrollButtons(False)         # always show all three tabs
        self.ext_tabs.currentChanged.connect(lambda i: self._ext_set_list(self.EXT_LISTS[i][0]))
        box.addWidget(self.ext_tabs)

        row = QHBoxLayout()
        prev = QPushButton("◀ Previous")
        prev.setToolTip("Previous one (down arrow)")
        prev.clicked.connect(lambda: self._ext_step(-1))
        nxt = QPushButton("Next ▶")
        theme.primary(nxt)
        nxt.setToolTip("Next one (up arrow)")
        nxt.clicked.connect(lambda: self._ext_step(+1))
        row.addWidget(prev)
        row.addWidget(nxt)
        box.addLayout(row)
        box.addWidget(note("Or the ↓ / ↑ arrow keys (in time order)."))

        rng = QLabel("Time range")
        rng.setStyleSheet("font-weight: bold;")
        box.addSpacing(8)
        box.addWidget(rng)
        self.ext_from, self.ext_to, self.ext_set = QLineEdit(), QLineEdit(), {}
        for which, edit, label in (("start", self.ext_from, "From (s)"),
                                   ("end", self.ext_to, "To (s)")):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            edit.setPlaceholderText("recording " + which)
            row.addWidget(edit)
            btn = QPushButton(f"Set {which}")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, w=which: self._ext_wait(w, checked))
            row.addWidget(btn)
            self.ext_set[which] = btn
            box.addLayout(row)
        row = QHBoxLayout()
        crop = QPushButton("Crop to range")
        crop.clicked.connect(self._ext_crop)
        whole = QPushButton("Whole deployment")
        whole.clicked.connect(self._ext_whole)
        row.addWidget(crop)
        row.addWidget(whole)
        box.addLayout(row)
        box.addWidget(note("Click Set start / Set end, then the plot (or type a time). Crop to "
                           "range: only beats inside it are used, and the view stays inside it "
                           "(e.g. one dive)."))
        box.addStretch()
        self._ext_show_value()
        return panel

    # --- entering and leaving the Extreme beats tab ---------------------------
    def enter_extreme(self, first=False):
        """The Extreme beats tab opens: Review's position is remembered; this
        tab goes back to the beat being checked (or where it was), or to
        extreme beat 1 the first time (first=True: always extreme beat 1)."""
        if self.beats is None:
            return
        if not self.ext["on"]:
            self.review_range = self.view.view_range()
            self.ext["on"] = True
            self.ext_panel.show()
            self.view.y_clip = self._ext_y_clip
        if first:
            self.ext["cur"] = self.ext["last"] = None
            self.ext_range = None
        self._apply_crop_limits()
        self._ext_recompute()
        if self.ext["cur"] is not None and np.any(self.beats.time == self.ext["cur"]):
            self._ext_show()
        elif self.ext_range is not None:
            self.view.show_range(*self.ext_range)
        else:
            self._ext_go_first()

    def leave_extreme(self):
        """Back to Review: exactly where Review was."""
        if not self.ext["on"]:
            return
        self.ext["on"] = False
        self.ext_panel.hide()
        self.view.y_clip = None
        self._ext_wait(None, False)
        if self.beats is None or not self.view.panels:   # the review was closed meanwhile
            return
        self.ext_range = self.view.view_range()
        self._set_limits(self.t[0], self.t[-1])
        self._draw_markers()                              # (no star)
        if self.review_range is not None:
            a, b = self.review_range
            a, b = max(a, self.t[0]), min(b, self.t[-1])
            if b > a:
                self.view.show_range(a, b)

    # --- the list -----------------------------------------------------------------
    def _in_range(self):
        if self.crop is None:
            return np.ones(len(self.beats), dtype=bool)
        return (self.beats.time >= self.crop[0]) & (self.beats.time <= self.crop[1])

    def _ext_recompute(self):
        """New cut-offs from the beats as they are now (v5.0 extremeRecompute):
        when the tab opens, the percent/number or range changes, and at
        every Previous / Next (so edits count). Fixed in between."""
        hr = extreme_heart_rates(self.beats)
        self.ext["low"], self.ext["high"] = extreme_cutoffs(
            hr, self._in_range(), self.ext["mode"], self.ext["pct"], self.ext["num"])
        self._ext_update_text()
        self._draw_markers()

    def _ext_flags(self):
        return extreme_flags(self.beats, self.ext["low"], self.ext["high"], self._in_range(),
                             self.ext["which"], self.ext["certainty"])

    def _ext_names(self):
        """(one, many) names of what is being stepped through, e.g.
        ("Extreme beat", "Extreme beats") or "Green extreme beats"."""
        one, many = {name: (a, b) for name, a, b in self.EXT_LISTS}[self.ext["which"]]
        if self.ext["which"] == "extreme" and self.ext["certainty"] is not None:
            colour = {1: "Red", 2: "Green"}[self.ext["certainty"]]
            one, many = f"{colour} {one.lower()}", f"{colour} {many.lower()}"
        return one, many

    def _ext_update_text(self):
        flag, n_slow, n_fast = self._ext_flags()
        where = " (in the range)" if self.crop else ""
        if self.ext["which"] == "uncertain":
            self.unc_count.setText(f"= {n_slow} uncertain beat{'s' if n_slow != 1 else ''}{where}"
                                   if n_slow else f"No uncertain beats{where}.")
            return
        if self.ext["which"] == "arrhythmia":
            self.arr_count.setText(f"= {n_slow} arrhythmia{'s' if n_slow != 1 else ''}{where}"
                                   if n_slow else f"No arrhythmias marked{where}.")
            return
        colour = {1: "red", 2: "green"}.get(self.ext["certainty"])
        total = n_slow + n_fast
        if colour:                                        # all the extreme beats, both colours
            total = int(extreme_flags(self.beats, self.ext["low"], self.ext["high"],
                                      self._in_range())[0].sum())
        if total == 0:
            self.ext_count.setText("No beats with a heart rate here.")
        else:
            n = f"{n_slow + n_fast} {colour} of {total}" if colour else f"{total}"
            self.ext_count.setText(f"= {n} beats{where}<br>"
                                   f"{n_slow} slow (≤ {self.ext['low']:.1f} bpm)<br>"
                                   f"{n_fast} fast (≥ {self.ext['high']:.1f} bpm)")

    def _ext_counter_text(self):
        flag, _, _ = self._ext_flags()
        tf = self.beats.time[flag]
        one, many = self._ext_names()
        if tf.size == 0:
            txt = f"{many}: none here"
        else:
            k = np.flatnonzero(tf == self.ext["cur"]) if self.ext["cur"] is not None else []
            txt = (f"{one} {k[0] + 1} of {tf.size}" if len(k)
                   else f"{many}: {tf.size}  (Next or ↑ to step through)")
        return txt

    # --- moving through it ------------------------------------------------------
    def _ext_step(self, direction):
        """Previous (-1) / Next (+1) (v5.0 extremeStep): refreshes the list
        from the beats as they are now, then steps from the beat being
        checked (or, if it was just edited, from its time; before the first
        step, from the edge of the view)."""
        if not self.ext["on"] or self.beats is None:
            return
        self._ext_recompute()
        if self.ext["cur"] is None and self.ext["last"] is not None:
            self.ext["cur"] = self.ext["last"]
        self.ext["last"] = None
        flag, _, _ = self._ext_flags()
        tf = self.beats.time[flag]
        what = self._ext_names()[1].lower()
        if tf.size == 0:
            self.status.setText(f"No {what} here.")
            return
        cur = self.ext["cur"]
        if cur is None:
            x0, x1 = self.view.view_range()
            cand = tf[tf >= x0] if direction > 0 else tf[tf <= x1]
            nxt = (cand[0] if direction > 0 else cand[-1]) if cand.size else None
        else:
            cand = tf[tf > cur] if direction > 0 else tf[tf < cur]
            nxt = (cand[0] if direction > 0 else cand[-1]) if cand.size else None
        if nxt is None:                                   # past the end: loop round
            if tf.size == 1 and tf[0] == cur:
                self.status.setText(f"No other {what}.")
                return
            if not self._ext_ask_loop(direction, what):
                return
            nxt = tf[0] if direction > 0 else tf[-1]
        self.status.setText("")
        self.ext["cur"] = float(nxt)
        self._ext_show()

    def _ext_ask_loop(self, direction, what):
        """Next at the last one / Previous at the first one: the first time, a
        popup says so (OK = loop round, Cancel = stay here). After an OK the
        same list loops without asking, until another deployment opens.
        True = go on."""
        this_list = (self.ext["which"], self.ext["certainty"], self.crop, direction)
        if this_list in self.ext_looped:
            return True
        end, start = ("last", "first") if direction > 0 else ("first", "last")
        box = QMessageBox(QMessageBox.Information, f"The {end} one",
                          f"No more {what} {'after' if direction > 0 else 'before'} this one.\n\n"
                          f"OK: go to the {start} one.", parent=self)
        box.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
        box.setDefaultButton(QMessageBox.Ok)
        ok = box.exec() == QMessageBox.Ok
        if ok:
            self.ext_looped.add(this_list)
        self.view.setFocus()                              # arrow keys work straight away
        return ok

    def _ext_go_first(self):
        flag, _, _ = self._ext_flags()
        tf = self.beats.time[flag]
        self.ext["last"] = None
        if tf.size:
            self.ext["cur"] = float(tf[0])
            self._ext_show()
        else:
            self.ext["cur"] = None
            self._draw_markers()

    def _ext_show(self):
        """Centres the beat being checked, zoomed to the local heart rate
        (v5.0 extremeShow)."""
        k = np.flatnonzero(self.beats.time == self.ext["cur"])
        if not k.size:
            return
        k = int(k[0])
        b = self.beats
        self.ext["state"] = (int(b.certainty[k]), bool(b.no_prior[k]), bool(b.arrhythmia[k]))
        half = extreme_half_width(b, k)
        lo, hi = self._bounds()
        a, z = b.time[k] - half, b.time[k] + half
        if a < lo:
            a, z = lo, min(hi, lo + 2 * half)
        if z > hi:
            a, z = max(lo, hi - 2 * half), hi
        self.view.show_range(a, z)
        self._draw_markers()

    def _ext_star(self):
        """(time, height, colour) of the star, or None. If the beat being
        checked was removed or changed (an edit), the star is hidden and
        the next Previous / Next carries on from its time (v5.0)."""
        if not self.ext["on"] or self.ext["cur"] is None:
            return None
        b = self.beats
        k = np.flatnonzero(b.time == self.ext["cur"])
        state = ((int(b.certainty[k[0]]), bool(b.no_prior[k[0]]), bool(b.arrhythmia[k[0]]))
                 if k.size else None)
        if state is None or state != self.ext["state"]:
            self.ext["last"], self.ext["cur"] = self.ext["cur"], None
            return None
        k = int(k[0])
        colour = ORANGE if b.arrhythmia[k] else (GREEN if b.certainty[k] == 2 else RED)
        return b.time[k], self._beat_heights()[k], colour

    def _ext_y_clip(self, x0, x1):
        """If something in view is far bigger than the beats (e.g. a movement
        artefact over 4 x the tallest marked beat), zoom y to the beats
        (+-2 x that beat), within the trace's own range (v5.0 extremeYClip)."""
        self.ext["zoomed"] = False
        if not self.ext["on"] or self.beats is None or not len(self.beats):
            return None
        vis = (self.beats.time >= x0) & (self.beats.time <= x1)
        if not vis.any():
            return None
        pk = float(np.nanmax(self._beat_heights()[vis]))
        i0, i1 = np.searchsorted(self.t, [x0, x1])
        seg = self.filtered[max(i0 - 1, 0):i1 + 1]
        if pk <= 0 or not seg.size or np.nanmax(np.abs(seg)) <= 4 * pk:
            return None
        self.ext["zoomed"] = True
        lo, hi = max(-2 * pk, float(np.nanmin(seg))), min(2 * pk, float(np.nanmax(seg)))
        return (lo, hi) if hi > lo else None

    # --- settings in the panel ----------------------------------------------------
    def _ext_show_value(self):
        if self.ext["mode"] == "num":
            self.ext_value.setText(f"{self.ext['num']:g}")
            self.ext_each.setText(f"= {self.ext['num'] / 2:g} at each end")
        else:
            self.ext_value.setText(f"{self.ext['pct']:g}")
            self.ext_each.setText(f"= {self.ext['pct'] / 2:g}% at each end")

    def _ext_set_mode(self, index):
        self.ext["mode"] = "num" if index == 1 else "pct"
        preferences.set_extreme_pref("mode", self.ext["mode"])
        self._ext_show_value()
        if self.ext["on"]:
            self._ext_recompute()

    def _ext_set_value(self):
        try:
            v = float(self.ext_value.text())
        except ValueError:
            v = float("nan")
        if self.ext["mode"] == "num":
            if not (v >= 2 and v == int(v)):
                QMessageBox.warning(self, "Check value", "Number must be a whole number, 2 or "
                                    "more (the total of both ends).")
                self._ext_show_value()
                return
            self.ext["num"] = int(v)
            preferences.set_extreme_pref("num", int(v))
        else:
            if not (0 < v <= 50):
                QMessageBox.warning(self, "Check value", "Percent must be a number above 0 "
                                    "and up to 50 (the total of both ends).")
                self._ext_show_value()
                return
            self.ext["pct"] = v
            preferences.set_extreme_pref("pct", v)
        self._ext_show_value()
        if self.ext["on"]:
            self._ext_recompute()

    def _ext_set_colour(self, certainty):
        """Red / Green / Both: changes which extreme beats are stepped
        through, keeping your place: the beat being checked keeps its star if
        it is in the new list; if not, Previous / Next carry on from there."""
        self.ext["certainty"] = certainty
        if not self.ext["on"] or self.beats is None:
            return
        cur = self.ext["cur"]
        if cur is not None:
            flag, _, _ = self._ext_flags()
            if not np.any(self.beats.time[flag] == cur):
                self.ext.update(cur=None, last=cur, state=None)
        self._ext_recompute()
        self.view.setFocus()                              # arrow keys work straight away

    def _ext_set_list(self, which):
        """Another tab of the panel (extreme beats, arrhythmias or uncertain
        beats): straight to the first one of that list."""
        self.ext["which"] = which
        self.ext["cur"] = self.ext["last"] = None
        self.ext_range = None
        if self.ext["on"]:
            self._ext_recompute()
            self._ext_go_first()

    # --- time range ---------------------------------------------------------------
    def _bounds(self):
        """The time limits for moving: the range if cropped (Extreme beats),
        else the tag-on period."""
        if self.ext["on"] and self.crop is not None:
            return self.crop
        return self.t[0], self.t[-1]

    def _set_limits(self, a, b):
        for p, _ in self.view.panels:
            p.getViewBox().setLimits(xMin=a, xMax=b)

    def _apply_crop_limits(self):
        lo, hi = self._bounds()
        self._set_limits(lo, hi)

    def _ext_wait(self, which, checked):
        """Set start / Set end: the next click on the plot sets that time."""
        self.ext_waiting = which if checked else None
        for w, btn in self.ext_set.items():
            btn.setChecked(w == self.ext_waiting)
        if self.ext_waiting:
            self.status.setText(f"Click the plot to set the range {which}.")

    def _ext_crop(self):
        try:
            a = float(self.ext_from.text()) if self.ext_from.text().strip() else self.t[0]
            b = float(self.ext_to.text()) if self.ext_to.text().strip() else self.t[-1]
        except ValueError:
            QMessageBox.warning(self, "Check times", "From and To must be times in seconds.")
            return
        a, b = max(a, self.t[0]), min(b, self.t[-1])
        if b <= a:
            QMessageBox.warning(self, "Check times", "To must be later than From (inside the "
                                f"tag-on period, {self.t[0]:.1f} – {self.t[-1]:.1f} s).")
            return
        self.crop = (a, b)
        self.ext["cur"] = self.ext["last"] = None
        self._apply_crop_limits()
        x0, x1 = self.view.view_range()
        if x0 < a or x1 > b:
            self.view.show_range(a, min(b, a + max(x1 - x0, 1)))
        self._ext_recompute()
        self.status.setText(f"Range: {a:.1f} – {b:.1f} s.")

    def _ext_whole(self):
        self.crop = None
        self.ext_from.clear()
        self.ext_to.clear()
        self.ext["cur"] = self.ext["last"] = None
        self._apply_crop_limits()
        self._ext_recompute()
        self.status.setText("Range: whole deployment.")

    def set_data(self, tagged, filtered, beats=None, note=""):
        """The tag-on period or the filter changed (Deployment overview /
        Filter tab): redraw with the new data, keeping the view. beats: the
        adjusted beats after a tag change (the undo history then starts
        afresh, since older states may hold beats outside the new times)."""
        self.tagged, self.filtered = tagged, filtered
        self.t = tagged["Time"].to_numpy()
        if beats is not None:
            self.beats = beats
            self.undo, self.min_hr_history = [], []
            self.min_hr_undo_btn.setEnabled(False)
        x0, x1 = self.view.view_range() if self.view.panels else (self.t[0], self.t[0] + 20)
        self.view.panels = []
        self._draw()
        x0, x1 = max(x0, self.t[0]), min(x1, self.t[-1])
        if x1 <= x0:                                     # old view outside the new period
            x0, x1 = self.t[0], min(self.t[0] + self.prefs["reviewWindowS"], self.t[-1])
        self.view.show_range(x0, x1)
        if self.view_only:
            self._draw_markers()                         # view only: nothing changes
        else:
            self._after_edit()                           # x's, counts, orange Save button
        self.status.setText(note)

    def offer_jump(self, parts):
        """A "Go to added part" button for the parts added to the tag-on period."""
        self.jump_parts, self.jump_next = list(parts), 0
        self.jump_btn.setVisible(bool(parts))
        self._label_jump()

    def _label_jump(self):
        n = len(self.jump_parts)
        self.jump_btn.setText("Go to added part" + (f" ({self.jump_next + 1} of {n})" if n > 1 else ""))

    def _jump(self):
        a, b = self.jump_parts[self.jump_next]
        self.view.show_range(a, min(a + self.prefs["reviewWindowS"], self.t[-1]))
        self.jump_next = (self.jump_next + 1) % len(self.jump_parts)
        self._label_jump()
        self.view.setFocus()

    def legend_and_help(self):
        """The marker legend and the click / key help above the plot (in the
        current light / dark colours)."""
        ctrl = "Cmd" if __import__("sys").platform == "darwin" else "Ctrl"
        bar = " &nbsp;|&nbsp; "
        self.legend.setText(
            f"{RED_DOT} certain beat &nbsp;&nbsp; {GREEN_DOT} uncertain beat &nbsp;&nbsp; "
            f"{RED_X} no beat before it &nbsp;&nbsp; {ORANGE_DOT} arrhythmia "
            f"&nbsp;&nbsp; {sym(theme_ring(), '○')} has a comment")
        self.help.setText(
            f"<b>Click:</b> add {RED_DOT}{bar}<b>Shift+click:</b> add {GREEN_DOT}{bar}"
            f"<b>{ctrl}+click:</b> add {RED_X}{bar}<b>A+click:</b> add {ORANGE_DOT}{bar}"
            f"<b>On a marker:</b> click removes, <b>Shift</b> {RED_DOT}↔{GREEN_DOT}, "
            f"<b>{ctrl}</b> {RED_DOT}↔{RED_X}, <b>A</b> {ORANGE_DOT} on/off<br>"
            f"<b>Drag / scroll:</b> move / zoom{bar}<b>Shift+drag:</b> select a span{bar}"
            f"<b>Arrows:</b> move{bar}<b>Z:</b> undo{bar}"
            f"<b>C</b> (pointer over a marker): comment{bar}<b>{ctrl}+S:</b> save")

    def set_view_only(self, on):
        """View only (v5.0): no edits, no saving; the Start editing button
        switches to editing."""
        self.view_only = on
        for w in (self.save_btn, self.finish_btn):
            w.setVisible(not on)
        self.edit_btn.setVisible(on)
        self.view_note.setVisible(on)
        self.min_hr_box.setEnabled(not on and self.auto_x)
        self.auto_x_box.setEnabled(not on)
        self.min_hr_undo_btn.setEnabled(not on and bool(self.min_hr_history))
        base = self.title.text().replace("   (view only)", "")
        self.title.setText(base + ("   (view only)" if on else ""))
        if on:
            self._set_selection(None)

    def go_to(self, t, half_width=60):
        """Shows half_width s either side of time t (inside the tag-on period)."""
        lo, hi = self.t[0], self.t[-1]
        a, b = t - half_width, t + half_width
        if a < lo:
            a, b = lo, min(hi, lo + 2 * half_width)
        if b > hi:
            a, b = max(lo, hi - 2 * half_width), hi
        self.view.show_range(a, b)

    def has_edits(self):
        """Any change since this review was opened (an edit, Min HR, ticking)."""
        return bool(self.undo or self.min_hr_history)

    def set_unsaved(self, unsaved):
        """Colours the Save button: orange = unsaved changes, green = all saved."""
        self.unsaved = unsaved
        if unsaved:
            self.save_btn.setText("Save && keep working (unsaved changes)")
            self.save_btn.setStyleSheet("background: #FF9933; color: black;")
        else:
            self.save_btn.setText("Save && keep working (all saved)")
            self.save_btn.setStyleSheet("background: #73CC73; color: black;")

    def _click(self, event):
        """A click on the main panel (v5.0 reviewMouseUp)."""
        if self.beats is None or event.double():
            return
        self.view.setFocus()                               # keys (Z, C, arrows) work after a click
        if self.ext_waiting:                               # Extreme beats: Set start / Set end
            x = self.view.main_plot.getViewBox().mapSceneToView(event.scenePos()).x()
            (self.ext_from if self.ext_waiting == "start" else self.ext_to).setText(f"{x:.3f}")
            self._ext_wait(None, False)
            self.status.setText("Now click Crop to range (or set the other end).")
            return
        if self.selection is not None:                     # a click just cancels a selection
            self._set_selection(None)
            return
        if self.view_only:
            return
        # Which kind of click: A held > Shift (or middle button) > Ctrl/Cmd (or right button)
        mods = event.modifiers()
        button = event.button()
        if self.a_held:
            kind = "arrhythmia"
        elif mods & Qt.ShiftModifier or button == Qt.MouseButton.MiddleButton:
            kind = "shift"
        elif mods & Qt.ControlModifier or button == Qt.MouseButton.RightButton:
            kind = "ctrl"
        elif button == Qt.MouseButton.LeftButton:
            kind = "plain"
        else:
            return
        vb = self.view.main_plot.getViewBox()
        xc = vb.mapSceneToView(event.scenePos()).x()
        b = self.beats
        self._save_undo()
        tol = self.prefs["clickTolerancePx"] * self.view.seconds_per_pixel()
        k = int(np.argmin(np.abs(b.time - xc))) if len(b) else -1
        if k >= 0 and abs(b.time[k] - xc) <= tol:
            # --- On a marker
            if kind == "arrhythmia":                       # arrhythmia on / off
                b.arrhythmia[k] = not b.arrhythmia[k]
                if b.arrhythmia[k]:
                    b.certainty[k] = 1                     # arrhythmias are always certain
            elif kind == "shift":                          # red <-> green
                if b.arrhythmia[k] or b.no_prior[k]:       # always certain: no change
                    self.undo.pop()
                    return
                b.certainty[k] = 3 - b.certainty[k]
            elif kind == "ctrl":                           # circle <-> x
                if b.no_prior[k]:
                    if k == 0:                             # the first beat always stays an x
                        self.undo.pop()
                        return
                    b.no_prior[k] = False                  # (_after_edit puts it back if the
                else:                                      #  gap before it is too long)
                    b.no_prior[k] = True
                    b.certainty[k] = 1                     # x's are always certain
            else:                                          # plain click: remove
                keep = np.ones(len(b), dtype=bool)
                keep[k] = False
                self.beats = Beats(b.time[keep], b.certainty[keep], b.no_prior[keep],
                                   b.arrhythmia[keep], [c for i, c in enumerate(b.comment) if keep[i]])
        else:
            # --- On empty space: add a marker on the highest point nearby
            snap_s = self.prefs["snapMs"] / 1000            # within this distance of the click
            i1 = int(np.searchsorted(self.t, xc - snap_s, side="left"))
            i2 = min(int(np.searchsorted(self.t, xc + snap_s, side="right")) - 1, self.t.size - 1)
            if i1 > i2:
                self.undo.pop()
                return
            j = i1 + int(np.nanargmax(self.filtered[i1:i2 + 1]))
            # If the highest point is at the EDGE of the search window, the real
            # peak is just outside it (the click was a little off): keep going
            # uphill to the top of that peak (up to CLIMB_S further), so the
            # marker never lands on the side of a peak (Cameron, Nando-1).
            j = self._climb(j, i1, i2)
            new_t = self.t[j]
            if len(b) and np.any(np.abs(b.time - new_t) < 0.5 / self.fs):
                self.undo.pop()                            # a marker is already on that peak
                return
            cert, np_, arr = {"arrhythmia": (1, False, True), "shift": (2, False, False),
                              "ctrl": (1, True, False), "plain": (1, False, False)}[kind]
            time = np.append(b.time, new_t)
            order = np.argsort(time, kind="stable")        # keep beats in time order
            comments = b.comment + [""]
            self.beats = Beats(time[order], np.append(b.certainty, cert)[order],
                               np.append(b.no_prior, np_)[order],
                               np.append(b.arrhythmia, arr)[order],
                               [comments[i] for i in order])
        self.last_edit_time = xc
        self._after_edit()

    def _comment(self):
        """C: add, edit or remove the comment on the marker under the pointer."""
        b = self.beats
        if not len(b) or not hasattr(self, "pointer_time"):
            return
        tol = 2 * self.prefs["clickTolerancePx"] * self.view.seconds_per_pixel()   # a little more generous
        k = int(np.argmin(np.abs(b.time - self.pointer_time)))
        if abs(b.time[k] - self.pointer_time) > tol:
            self.status.setText("To comment, hover the pointer over a marker, then press C.")
            return
        self.status.setText("")
        text, ok = QInputDialog.getText(
            self, "Beat comment",
            f"Comment for the beat at {b.time[k]:.3f} s (leave empty to remove):",
            text=b.comment[k])
        self.view.setFocus()                               # back to the plot for the next key
        if not ok or text.strip() == b.comment[k]:
            return
        self._save_undo()
        b.comment[k] = text.strip()
        self.last_edit_time = b.time[k]
        self._after_edit()

    # -------------------------------------------------------------------------
    # Shift + drag selection, Delete
    # -------------------------------------------------------------------------
    def _set_selection(self, sel):
        self.selection = sel
        if sel is None:
            self.band.hide()
        else:
            self.band.setRegion(sel)
            self.band.show()
        self._update_counts()

    def _drag(self, ev, vb):
        """Drag hook: Shift + left drag selects a span (v5.0 reviewMouseMove);
        any other drag returns False and moves along time as usual."""
        if self.beats is None or self.view_only:
            return False
        if ev.isStart():
            self.sel_start = None
            if ev.button() == Qt.MouseButton.LeftButton and ev.modifiers() & Qt.ShiftModifier:
                self.sel_start = vb.mapSceneToView(ev.buttonDownScenePos()).x()
        if self.sel_start is None:
            return False
        x = self.view.main_plot.getViewBox().mapSceneToView(ev.scenePos()).x()
        x0, x1 = self.view.view_range()
        px = 1 / self.view.seconds_per_pixel()
        if x > x1:                                         # past the right edge: scroll right
            self.scroll_px, x = (x - x1) * px, x1
        elif x < x0:                                       # past the left edge: scroll left
            self.scroll_px, x = (x - x0) * px, x0
        else:
            self.scroll_px = 0
        self._set_selection(tuple(sorted((self.sel_start, x))))
        if ev.isFinish():
            self.scroll_px = 0
            self.sel_start = None
        if self.scroll_px and not self.scroll_timer.isActive():
            self.scroll_timer.start()
        elif not self.scroll_px:
            self.scroll_timer.stop()
        return True

    def _auto_scroll(self):
        """One auto-scroll step (v5.0 autoScrollStep): speed = pixels past the
        edge / 100 windows per second, kept between 0.25 and 4."""
        if not self.scroll_px or self.sel_start is None:
            self.scroll_timer.stop()
            return
        x0, x1 = self.view.view_range()
        span = x1 - x0
        speed = min(4, max(0.25, abs(self.scroll_px) / 100))
        step = np.sign(self.scroll_px) * speed * span * 0.05
        a = min(max(x0 + step, self.t[0]), self.t[-1] - span)
        if a == x0:
            return                                         # at the start / end
        self.view.show_range(a, a + span)
        edge = a + span if self.scroll_px > 0 else a
        self._set_selection(tuple(sorted((self.sel_start, edge))))

    def _delete_span(self):
        """Delete / Backspace: remove every marker in the selected span; the
        first beat after it becomes an x (v5.0)."""
        if self.selection is None:
            return
        a, z = self.selection
        b = self.beats
        inside = (b.time >= a) & (b.time <= z)
        if inside.any():
            self._save_undo()
            keep = ~inside
            self.beats = Beats(b.time[keep], b.certainty[keep], b.no_prior[keep],
                               b.arrhythmia[keep], [c for i, c in enumerate(b.comment) if keep[i]])
            after = np.flatnonzero(self.beats.time > z)
            if after.size:
                self.beats.no_prior[after[0]] = True
            self.last_edit_time = z
        self.selection = None
        self.band.hide()
        self._after_edit()
