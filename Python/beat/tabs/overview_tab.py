# =============================================================================
# beat/tabs/overview_tab.py: the Deployment overview tab
# =============================================================================
# Replaces the OVERVIEW PLOT AND TAG ON/OFF section of BEAT.m v5.0, and the
# local functions setTagTime, drawTagLines, tagEdited and finishTags.
#
# Shows the whole recording, in seconds: acceleration and depth strips at
# the top (if the deployment has them) and the raw ECG below.
# Tag on/off, three ways (all keep each other up to date):
#   - type a time in the box and press Enter (an empty box clears it; a time
#     outside the recording puts the previous value back, as in v5.0)
#   - click "Set on plot", then click the plot (snaps to the nearest sample)
#   - drag the green (tag on) or red (tag off) line (snaps when released)
# "Clear" removes a time. Recorded times (from the settings sheet) are
# filled in when the tab opens. "Continue" checks both times are set and
# that tag off is later than tag on.
#
# Once the deployment has a review, Continue becomes "Back to Review": the
# review then follows v5.0's "Adjust tag on/off" rules (main_window.py):
# beats inside the new times are kept as they are, added parts get
# automatic detections, and beats that would fall outside are only removed
# after a popup.
# =============================================================================

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from beat.trace_view import StripToggles, TraceView
from beat import theme

GREEN = (0, 153, 0)          # tag on  (v5.0: [0 0.6 0])
RED = (204, 0, 0)            # tag off (v5.0: [0.8 0 0])


class OverviewTab(QWidget):
    """The Deployment overview tab."""

    continued = Signal(float, float)     # Continue was accepted: (tag on, tag off)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tag = {"on": None, "off": None}   # current tag times (s), None = not set
        self.waiting_for = None                # 'on'/'off' while "Set on plot" waits for a click
        self.t = None
        self.data = None
        self.title_text = "Deployment overview"

        # --- Instructions and file summary at the top --------------------------
        self.title = QLabel()
        self.title.setStyleSheet("font-size: 15px; font-weight: bold;")
        self.hint = QLabel(
            "Drag = move along time, scroll = zoom. Set the tag on/off times: type them "
            "(then Enter), click Set on plot and then the plot, or drag the green/red lines.")
        self.hint.setWordWrap(True)
        self.summary = QLabel()
        theme.role(self.summary, "note")

        # --- The tag on/off controls -----------------------------------------------
        controls = QHBoxLayout()
        self.box, self.set_btn, self.clear_btns = {}, {}, []
        self.view_only = False
        self.hint_text = self.hint.text()
        for which, color in (("on", GREEN), ("off", RED)):
            name = QLabel(f"Tag {which} (s):")
            name.setStyleSheet(f"color: rgb{color}; font-weight: bold;")
            box = QLineEdit()
            box.setFixedWidth(110)
            box.setPlaceholderText("not set")
            # "lambda" makes a small function on the spot; "w=which" fixes
            # the value of which for this particular box (on or off)
            box.editingFinished.connect(lambda w=which: self._typed(w))
            set_btn = QPushButton("Set on plot")
            set_btn.setCheckable(True)          # stays pressed while waiting for the click
            set_btn.clicked.connect(lambda checked, w=which: self._start_set_on_plot(w, checked))
            clear_btn = QPushButton("Clear")
            clear_btn.clicked.connect(lambda checked, w=which: self._set_tag(w, None))
            self.clear_btns.append(clear_btn)
            for widget in (name, box, set_btn, clear_btn):
                controls.addWidget(widget)
            controls.addSpacing(30)
            self.box[which], self.set_btn[which] = box, set_btn
        controls.addStretch()
        self.continue_btn = QPushButton("Continue")
        self.continue_btn.setDefault(True)
        theme.primary(self.continue_btn)
        self.continue_btn.clicked.connect(self._continue)
        controls.addWidget(self.continue_btn)

        # --- The plot, and check boxes to show/hide the acceleration and depth strips
        self.view = TraceView()
        self.view.plot_clicked.connect(self._plot_clicked)
        self.toggles = StripToggles()
        self.toggles.changed.connect(self._draw)
        controls.insertWidget(0, self.toggles)
        controls.insertSpacing(1, 30)

        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(self.hint)
        layout.addWidget(self.summary)
        layout.addLayout(controls)
        layout.addWidget(self.view, stretch=1)

    # -------------------------------------------------------------------------
    def load(self, deployment):
        """Shows a deployment (a Deployment object from main_window.py)."""
        self.tag = {"on": None, "off": None}
        self.data = deployment.data
        self.t = self.data["Time"].to_numpy()
        self.toggles.offer(self.data)
        self.view.panels = []                               # new deployment: start afresh
        self._draw()

        self.title_text = f"Deployment overview: {deployment.name}"
        self.title.setText(self.title_text)
        hours = (self.t[-1] - self.t[0]) / 3600
        self.summary.setText(
            f"{deployment.settings.get('species') or ''}  |  {deployment.settings['rawFile']}  |  "
            f"{deployment.fs:g} Hz  |  {hours:.2f} h  |  "
            f"recording {self.t[0]:.3f} – {self.t[-1]:.3f} s")
        self.tag = {"on": None, "off": None}
        self._set_tag("on", deployment.settings.get("tagOnTime"))
        self._set_tag("off", deployment.settings.get("tagOffTime"))
        self.frame_tags()

    def frame_tags(self):
        """Shows the tag-on period with a little margin (5% of its length)
        on each side; if the tag times are not both set, the whole
        recording. Used when a deployment opens and whenever you come back
        to this tab (Cameron, stage c)."""
        if self.t is None:
            return
        on, off = self.tag["on"], self.tag["off"]
        if on is not None and off is not None and off > on:
            pad = 0.05 * (off - on)
            self.view.show_range(max(self.t[0], on - pad), min(self.t[-1], off + pad))
        else:
            self.view.show_range(self.t[0], self.t[-1])

    def set_review_mode(self, on):
        """Once the deployment has a review: Continue goes back to it."""
        self.continue_btn.setText("Back to Review" if on else "Continue")
        self.continue_btn.setToolTip("Your beats inside the new times are kept; added parts "
                                     "get automatic detections" if on else "")

    def set_view_only(self, on):
        """View-only review: the tag times can be looked at, not changed."""
        self.view_only = on
        for which in ("on", "off"):
            self.box[which].setReadOnly(on)
            self.set_btn[which].setEnabled(not on)
            for line in self.view.vlines.get(which, []):
                line.setMovable(not on)
        for b in self.clear_btns:
            b.setEnabled(not on)
        self.hint.setText("View only: the tag on/off times cannot be changed (click Start "
                          "editing on the Review tab to change them)." if on else self.hint_text)

    def tags_ok(self, quiet=False):
        """Both times set, tag off after tag on (with a message if not)."""
        on, off = self.tag["on"], self.tag["off"]
        if on is None or off is None:
            if not quiet:
                QMessageBox.warning(self, "Missing time",
                                    "Please set both Tag on and Tag off first.")
            return False
        if off <= on:
            if not quiet:
                QMessageBox.warning(self, "Check times", "Tag off must be later than Tag on.")
            return False
        return True

    def _draw(self):
        """(Re)draws the panels: the strips that are switched on, and the raw
        ECG. Keeps the current view and the tag lines."""
        if self.data is None:
            return
        keep = self.view.view_range() if self.view.panels else None
        traces = self.toggles.strips(self.data) + [("Raw ECG", self.data["ECG"].to_numpy(), "main")]
        self.view.set_traces(self.t, traces)
        if keep:
            self.view.show_range(*keep)
        for which in ("on", "off"):
            if self.tag.get(which) is not None:
                self._set_tag(which, self.tag[which])

    # -------------------------------------------------------------------------
    def _set_tag(self, which, x):
        """Sets (or clears, x = None) one tag time, and updates its box and line."""
        self.tag[which] = None if x is None else float(x)
        self.box[which].setText("" if x is None else f"{x:.3f}")
        self.view.set_vline(which, self.tag[which],
                            GREEN if which == "on" else RED,
                            label=f"Tag {which}", movable=not self.view_only,
                            on_moved=lambda v, w=which: self._set_tag(w, self.view.snap(v)))

    def _typed(self, which):
        """A time was typed in a box (v5.0: tagEdited)."""
        txt = self.box[which].text().strip()
        cur = self.tag[which]
        if cur is not None and txt == f"{cur:.3f}":
            return                  # unchanged (leaving the box must not round the time)
        if txt == "":
            self._set_tag(which, None)
            return
        try:
            v = float(txt)
        except ValueError:
            v = np.nan
        if self.t is None or np.isnan(v) or v < self.t[0] or v > self.t[-1]:
            QMessageBox.warning(self, "Check time",
                                f"Tag {which} must be a time in seconds between "
                                f"{self.t[0]:.3f} and {self.t[-1]:.3f}.")
            self._set_tag(which, self.tag[which])            # back to the previous value
            return
        if v != self.tag[which]:
            self._set_tag(which, v)

    def _start_set_on_plot(self, which, checked):
        """'Set on plot' was pressed: wait for one click on the plot."""
        other = "off" if which == "on" else "on"
        self.set_btn[other].setChecked(False)
        self.waiting_for = which if checked else None
        self.view.setCursor(Qt.CrossCursor if checked else Qt.ArrowCursor)
        self.title.setText(f"Click on the plot to set TAG {which.upper()}" if checked
                           else self.title_text)

    def _plot_clicked(self, x):
        """A click on the plot: used only while 'Set on plot' is waiting."""
        if self.waiting_for is None:
            return
        which = self.waiting_for
        self._set_tag(which, self.view.snap(x))              # snap to the nearest sample
        self.set_btn[which].setChecked(False)
        self.waiting_for = None
        self.view.setCursor(Qt.ArrowCursor)
        self.title.setText(self.title_text)

    def _continue(self):
        if self.tags_ok():
            self.continued.emit(self.tag["on"], self.tag["off"])
