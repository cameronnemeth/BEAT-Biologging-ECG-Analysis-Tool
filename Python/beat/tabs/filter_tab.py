# =============================================================================
# beat/tabs/filter_tab.py: the Filter tab
# =============================================================================
# Replaces the FILTERING section of BEAT.m v5.0 and its filter tuning window
# (filterTuningWindow). Also replaces the review's "Change filter..." button:
# from the app, you simply come back to this tab.
#
# Panels (top to bottom): acceleration and depth strips (if the deployment
# has them; "Show" boxes switch them off, and the ECG panels then fill the
# space), the RAW ECG in red, and the FILTERED ECG in black (same height). Same drag /
# scroll / y-fit as the other tabs. Only the tag-on period is shown.
#
# Settings panel on the right. Each value has up/down arrows: every click
# re-filters the whole tag-on period and redraws straight away. Typing a
# value works too (it applies when you press Enter or click elsewhere).
#   Reset           : back to the starting values
#   Apply & continue: uses the current values and moves on
#
# STAGE c NOTE: nothing is saved to the sheets yet (v5.0 records the
# settings when the review opens, so that comes with the Review tab).
# =============================================================================

import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout,
                               QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from beat.core.filtering import check_cutoffs, filter_ecg
from beat.core.sheets import species_ranges
from beat.trace_view import StripToggles, TraceView
from beat import theme

FILTER_FIELDS = ["highPassHz", "lowPassHz", "filterOrder", "invertECG"]
RAW_RED = (204, 0, 0)               # v5.0: raw ECG in red ([0.8 0 0]) on this window
FIRST_VIEW_S = 30                   # first view: this many seconds from tag on


def _note(text):
    """A small grey help line under a setting."""
    label = QLabel(text)
    theme.role(label, "note")
    label.setStyleSheet("font-size: 11px;")
    label.setWordWrap(True)
    return label


class FilterTab(QWidget):
    """The Filter tab."""

    applied = Signal(dict, object)      # Apply & continue: (filter values, filtered ECG)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None                 # the tag-on period (Time, ECG, Depth, Acc...)
        self.filtered = None             # the current filtered ECG
        self.start_values = {}           # what Reset goes back to

        # --- Left: title, Show boxes, panels -------------------------------------
        self.title = QLabel("Filter")
        self.title.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.toggles = StripToggles()
        self.toggles.changed.connect(self._draw)
        self.view = TraceView()
        left = QVBoxLayout()
        left.addWidget(self.title)
        left.addWidget(_note("Drag = move along time, scroll = zoom. Raw ECG (red) on top, "
                             "filtered ECG below."))
        left.addWidget(self.toggles)
        left.addWidget(self.view, stretch=1)

        # --- Right: the settings panel ------------------------------------------------
        # keyboardTracking False: typing only applies on Enter (or leaving the
        # box), not at every key press; the arrows apply at once.
        self.high = QDoubleSpinBox()
        self.high.setDecimals(2)
        self.high.setSingleStep(0.1)
        self.low = QDoubleSpinBox()
        self.low.setDecimals(1)
        self.low.setSingleStep(1.0)
        self.order = QSpinBox()
        self.order.setRange(1, 10)
        self.invert = QCheckBox("Invert ECG (flip the filtered copy)")
        for box in (self.high, self.low, self.order):
            box.setKeyboardTracking(False)
            box.valueChanged.connect(self._schedule)
        self.invert.toggled.connect(self._schedule)

        self.species_note = {}
        form = QFormLayout()
        form.addRow("High-pass (Hz)", self.high)
        self.high_note = _note("")
        form.addRow(self.high_note)
        form.addRow("Low-pass (Hz)", self.low)
        self.low_note = _note("")
        form.addRow(self.low_note)
        form.addRow("Filter order", self.order)
        self.order_note = _note("")
        form.addRow(self.order_note)
        form.addRow(self.invert)
        self.invert_note = _note("")
        form.addRow(self.invert_note)

        self.source = _note("")
        self.status = QLabel("")
        self.status.setWordWrap(True)
        reset = QPushButton("Reset")
        reset.setToolTip("Back to the starting values")
        reset.clicked.connect(self._reset)
        self.apply_btn = QPushButton("Apply && continue")      # && shows a single &
        self.apply_btn.setDefault(True)
        theme.primary(self.apply_btn)
        self.apply_btn.clicked.connect(self._apply)

        panel = QFrame()
        panel.setFrameShape(QFrame.StyledPanel)
        panel.setFixedWidth(330)
        right = QVBoxLayout(panel)
        heading = QLabel("Filter settings")
        heading.setStyleSheet("font-weight: bold;")
        right.addWidget(heading)
        right.addWidget(self.source)
        right.addLayout(form)
        right.addWidget(self.status)
        right.addStretch()
        buttons = QHBoxLayout()
        buttons.addWidget(reset)
        buttons.addWidget(self.apply_btn)
        right.addLayout(buttons)

        layout = QHBoxLayout(self)
        layout.addLayout(left, stretch=1)
        layout.addWidget(panel)

        # Re-filter shortly after the last change, so several quick arrow
        # clicks only re-filter once
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(250)                    # milliseconds
        self.timer.timeout.connect(self._refilter)

    # -------------------------------------------------------------------------
    def load(self, deployment, tagged, keep_view=False, start_values=None, source=None):
        """Shows the tag-on period (tagged) of a deployment. Filter values
        come from deployment.settings (recorded values for existing
        deployments); Reset goes back to the values recorded in its sheet."""
        old_range = self.view.view_range() if (keep_view and self.view.panels) else None
        self.data = tagged
        self.fs = deployment.fs
        nyq = self.fs / 2
        self.high.setRange(0.01, nyq - 0.02)
        self.low.setRange(0.1, nyq - 0.01)
        self.title.setText(f"Filter: {deployment.name}  (tag-on period "
                           f"{tagged['Time'].iloc[0]:.3f} – {tagged['Time'].iloc[-1]:.3f} s)")

        s = deployment.settings
        # What Reset goes back to: the starting values given (new deployment),
        # else the values recorded in the deployment's sheet
        self.start_values = start_values or {f: deployment.recorded.get(f, s.get(f))
                                             for f in FILTER_FIELDS}
        rng = species_ranges(deployment.project_dir, s.get("species"), deployment.name,
                             FILTER_FIELDS)
        self.high_note.setText(f"typical 0.5-5 | {rng['highPassHz']}")
        self.low_note.setText(f"typical 25-50 (< {nyq:g}) | {rng['lowPassHz']}")
        self.order_note.setText(f"typical 2-4; 4 unless there is a reason | {rng['filterOrder']}")
        self.invert_note.setText("Tick if R waves point DOWN in the filtered ECG (only the "
                                 "filtered copy is flipped; the raw ECG never is).")
        where = source or "this deployment's settings sheet"
        self.source.setText(f"Starting values from: {where}.\n"
                            "Click the arrows (or type, then Enter) to try other values.")
        self._show_values({f: s.get(f) for f in FILTER_FIELDS})

        self.toggles.offer(self.data)
        self.view.panels = []
        self._refilter(redraw=False)
        self._draw()
        t = self.data["Time"].to_numpy()
        if old_range:
            self.view.show_range(*old_range)
        else:
            self.view.show_range(t[0], min(t[0] + FIRST_VIEW_S, t[-1]))

    def _show_values(self, v):
        """Puts values in the boxes without re-filtering for each one."""
        for box in (self.high, self.low, self.order, self.invert):
            box.blockSignals(True)
        self.high.setValue(float(v.get("highPassHz") or 1))
        self.low.setValue(float(v.get("lowPassHz") or 40))
        self.order.setValue(int(v.get("filterOrder") or 4))
        self.invert.setChecked(bool(v.get("invertECG")))
        for box in (self.high, self.low, self.order, self.invert):
            box.blockSignals(False)

    def values(self):
        """The filter values currently in the boxes."""
        return {"highPassHz": self.high.value(), "lowPassHz": self.low.value(),
                "filterOrder": self.order.value(), "invertECG": self.invert.isChecked()}

    # -------------------------------------------------------------------------
    def _draw(self):
        """(Re)draws the panels, keeping the current view."""
        if self.data is None or self.filtered is None:
            return
        keep = self.view.view_range() if self.view.panels else None
        traces = self.toggles.strips(self.data) + [
            ("Raw ECG", self.data["ECG"].to_numpy(), "main", RAW_RED),
            ("Filtered ECG", self.filtered, "main")]
        self.view.set_traces(self.data["Time"].to_numpy(), traces)
        if keep:
            self.view.show_range(*keep)

    def _schedule(self, *args):
        self.timer.start()                             # (re)starts the 250 ms wait

    def _refilter(self, redraw=True):
        """Filters the whole tag-on period with the values in the boxes."""
        v = self.values()
        try:
            check_cutoffs(self.fs, v["highPassHz"], v["lowPassHz"])
        except ValueError as err:
            self.status.setText(f"<span style='color:#DA1A32'>{err}</span>")
            return
        self.setCursor(Qt.WaitCursor)
        start = time.perf_counter()
        self.filtered = filter_ecg(self.data["ECG"].to_numpy(), self.fs, v["highPassHz"],
                                   v["lowPassHz"], v["filterOrder"], v["invertECG"])
        self.filtered_values = v                       # what self.filtered was made with
        self.unsetCursor()
        self.status.setText(f"Filtered: {v['highPassHz']:g}-{v['lowPassHz']:g} Hz, order "
                            f"{v['filterOrder']}, inverted: {'yes' if v['invertECG'] else 'no'} "
                            f"({time.perf_counter() - start:.1f} s)")
        if redraw:
            self.view.update_trace(len(self.view.panels) - 1, self.filtered)

    def set_review_mode(self, on):
        """Once the deployment has a review: the button goes straight back to
        it (the review then uses the new filter; beats are kept)."""
        self.apply_btn.setText("Back to Review" if on else "Apply && continue")
        self.apply_btn.setToolTip("The review uses this filter (your beats stay as they are; "
                                  "recorded at the next save)" if on else "")

    def changed_from(self, settings):
        """True if the boxes hold a different filter than settings (compared
        at the boxes' own precision, so a recorded 1.234 Hz shown as 1.23
        is not a change)."""
        v = self.values()
        same = (round(float(settings.get("highPassHz") or 0), self.high.decimals()) == v["highPassHz"]
                and round(float(settings.get("lowPassHz") or 0), self.low.decimals()) == v["lowPassHz"]
                and int(settings.get("filterOrder") or 0) == v["filterOrder"]
                and bool(settings.get("invertECG")) == v["invertECG"])
        return not same

    def up_to_date(self):
        """Filters again if the values changed (a change still waiting for
        its 250 ms pause). False if the values are not valid."""
        self.timer.stop()
        if getattr(self, "filtered_values", None) != self.values():
            self._refilter()
        return self.filtered is not None and self.filtered_values == self.values()

    def _reset(self):
        self._show_values(self.start_values)
        self._refilter()

    def _apply(self):
        self.timer.stop()
        self._refilter()                               # make sure it is up to date
        if self.filtered is not None and "color:#DA1A32" not in self.status.text():
            self.applied.emit(self.values(), self.filtered)
