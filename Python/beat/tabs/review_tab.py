# =============================================================================
# beat/tabs/review_tab.py: the Review tab
# =============================================================================
# Replaces the REVIEW section of BEAT.m v5.0 (the review window), built in
# steps:
#   e1: looking - every marker, the hover label, moving through time
#   e2 (this version): EDITING (not saved yet)
#   e3: saving   e4: the settings panel on the right
#
# MARKERS (as v5.0)
#   red circle    = certain beat (Certainty 1)
#   green circle  = possible beat (Certainty 2)
#   red x         = certain beat with no known beat before it (NoPriorBeat 1)
#   orange circle = arrhythmia; orange x = arrhythmia with no beat before it
#   black ring    = the beat has a comment
# Markers sit a little above their peak (Marker gap, 5% of the visible
# height). Hover over a marker: its heart rate and RR interval (or "no
# prior beat"), "arrhythmia", and its comment.
# MOVING: drag = move along time, scroll = zoom, Left / Right arrow keys =
# back / forward by 80% of the window (click the plot first so it has the
# keyboard).
#
# EDITING (as v5.0; on a Mac, Cmd does what Ctrl does)
#   Click on empty space      -> add a red circle
#   Shift + click             -> add a green circle
#   Ctrl + click              -> add a red x
#   A + click (hold A)        -> add an orange circle (arrhythmia)
#   Click on a marker         -> remove it
#   Shift + click on a marker -> red <-> green (not on an x or arrhythmia)
#   Ctrl + click on a marker  -> circle <-> x (green becomes a red x; the
#                                first beat always stays an x)
#   A + click on a marker     -> arrhythmia on / off (green becomes orange)
#   Right-click = Ctrl + click; middle-click = Shift + click (as v5.0)
#   Shift + drag              -> select a span (drag past the left/right edge
#                                to scroll: faster the further past)
#   Delete / Backspace        -> remove every marker in the span; the first
#                                beat after it becomes an x
#   Esc (or any click)        -> cancel the selection
#   Z                         -> undo (repeat to undo more; up to 200 steps)
#   C (pointer over a marker) -> add, edit or remove its comment
# New markers snap to the highest point of the filtered ECG within the snap
# distance (100 ms) of the click. After every edit: the first beat, and any
# beat after a gap longer than 60 / Min heart rate, is an x.
# =============================================================================

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QInputDialog, QLabel, QVBoxLayout, QWidget

from beat.core.review import Beats, enforce_min_hr, heart_rates
from beat.trace_view import StripToggles, TraceView

RED = (217, 0, 0)            # v5.0 [0.85 0 0]
GREEN = (0, 153, 0)          # v5.0 [0 0.6 0]
ORANGE = (255, 128, 0)       # v5.0 [1 0.5 0]
BLACK = (0, 0, 0)

def sym(colour, char="●"):
    """A coloured marker symbol for the text above the plot, e.g. a red dot."""
    return f"<span style='color:rgb{colour}; font-size:15px'>{char}</span>"


RED_DOT, GREEN_DOT, ORANGE_DOT = sym(RED), sym(GREEN), sym(ORANGE)
RED_X, ORANGE_X, RING = sym(RED, "✕"), sym(ORANGE, "✕"), sym(BLACK, "○")

# Review preferences (v5.0 defaults; the settings panel in e4 will let you
# change them, saved for you on this computer)
REVIEW_WINDOW_S = 20         # length of the first view (s)
CLICK_TOLERANCE_PX = 8       # how close (pixels) the pointer must be to a marker
MARKER_GAP_PCT = 5           # gap between a peak and its marker (% of visible height)
SNAP_MS = 100                # a new marker goes on the highest point within this distance
UNDO_STEPS = 200             # how many edits Z can undo


class ReviewTab(QWidget):
    """The Review tab."""

    edited = Signal()                         # an edit was made (unsaved changes)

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
        self.status.setStyleSheet("color: #a00;")
        self.toggles = StripToggles()
        self.toggles.changed.connect(self._draw)
        self.view = TraceView()
        self.view.mouse_moved.connect(self._hover)
        self.view.mouse_left.connect(self._hide_hover)
        self.view.key_pressed.connect(self._key)
        self.view.key_released.connect(self._key_release)
        self.view.clicked.connect(self._click)
        self.view.drag_hook = self._drag

        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(self.legend)
        layout.addWidget(self.help)
        layout.addWidget(self.counts)
        layout.addWidget(self.status)
        layout.addWidget(self.toggles)
        layout.addWidget(self.view, stretch=1)

    # -------------------------------------------------------------------------
    def load(self, deployment, tagged, filtered, beats, source_text=""):
        """Shows a review: the tag-on period, its filtered ECG and the beats."""
        self.tagged, self.filtered, self.beats = tagged, filtered, beats
        self.t = tagged["Time"].to_numpy()
        self.fs = deployment.fs
        self.min_hr = float(deployment.settings["minHR"])
        self.undo, self.selection, self.unsaved = [], None, False
        self.title.setText(f"Review: {deployment.name}" + (f"   ({source_text})" if source_text else ""))
        ctrl = "Cmd" if __import__("sys").platform == "darwin" else "Ctrl"
        bar = " &nbsp;|&nbsp; "
        self.legend.setText(
            f"{RED_DOT} certain beat &nbsp;&nbsp; {GREEN_DOT} possible beat &nbsp;&nbsp; "
            f"{RED_X} no beat before it &nbsp;&nbsp; {ORANGE_DOT} {ORANGE_X} arrhythmia "
            f"&nbsp;&nbsp; {RING} has a comment")
        self.help.setText(
            f"<b>Click:</b> add {RED_DOT}{bar}<b>Shift+click:</b> add {GREEN_DOT}{bar}"
            f"<b>{ctrl}+click:</b> add {RED_X}{bar}<b>A+click:</b> add {ORANGE_DOT}{bar}"
            f"<b>On a marker:</b> click removes, <b>Shift</b> {RED_DOT}↔{GREEN_DOT}, "
            f"<b>{ctrl}</b> {RED_DOT}↔{RED_X}, <b>A</b> {ORANGE_DOT} on/off<br>"
            f"<b>Drag / scroll:</b> move / zoom{bar}<b>Shift+drag:</b> select a span{bar}"
            f"<b>Arrows:</b> move{bar}<b>Z:</b> undo{bar}"
            f"<b>C</b> (pointer over a marker): comment<br>"
            f"<span style='color:#a00'>Python version, stage e2: edits are NOT saved yet "
            f"(saving comes in e3).</span>")
        self.toggles.offer(tagged)
        self.view.panels = []
        self._draw()
        self.view.show_range(self.t[0], min(self.t[0] + REVIEW_WINDOW_S, self.t[-1]))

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
        self._draw_markers()

    def _beat_heights(self):
        """The filtered ECG at each beat (its marker sits just above it)."""
        idx = np.clip(np.round((self.beats.time - self.t[0]) * self.fs).astype(int),
                      0, self.t.size - 1)                 # v5.0: round((time - t1) * fs) + 1
        return self.filtered[idx]

    def _draw_markers(self):
        """Red, green and orange circles, red and orange x's, black rings."""
        self._hide_hover()                                 # markers moving: hide any label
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
            ("ring", np.array([c != "" for c in b.comment], dtype=bool), BLACK, "o", 18, False, 1.5),
        ]
        for name, sel, colour, symbol, size, filled, width in groups:
            self.view.set_markers(name, b.time[sel], y[sel], colour, size=size,
                                  gap_pct=MARKER_GAP_PCT, symbol=symbol, filled=filled, width=width)
        self._update_counts()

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
        tol = CLICK_TOLERANCE_PX * self.view.seconds_per_pixel()
        k = int(np.argmin(np.abs(b.time - xt)))
        if abs(b.time[k] - xt) > tol:
            self._hide_hover()
            return
        rr, hr = heart_rates(b)
        lines = ["no prior beat"] if (b.no_prior[k] or k == 0) else \
            [f"{hr[k]:.1f} bpm (RR {rr[k]:.2f} s)"]
        if b.arrhythmia[k]:
            lines.append("arrhythmia")
        if b.comment[k]:
            lines.append(f"Comment: {b.comment[k]}")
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
            lo, hi = self.t[0], self.t[-1]
            a = min(max(x0 + shift, lo), hi - span)        # stay inside the recording
            self.view.show_range(a, a + span)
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
        self.undo.append(Beats(b.time.copy(), b.certainty.copy(), b.no_prior.copy(),
                               b.arrhythmia.copy(), list(b.comment)))
        if len(self.undo) > UNDO_STEPS:
            self.undo.pop(0)

    def _after_edit(self):
        """After every change (v5.0 afterEdit): the first beat, and every
        beat after a gap longer than 60 / Min HR s, is an x; then redraw."""
        b = self.beats
        b.no_prior, _ = enforce_min_hr(b.time, b.no_prior, self.min_hr)
        if len(b):
            b.no_prior[0] = True
        self.unsaved = True
        self._draw_markers()
        self.edited.emit()

    def _click(self, event):
        """A click on the main panel (v5.0 reviewMouseUp)."""
        if self.beats is None or event.double():
            return
        self.view.setFocus()                               # keys (Z, C, arrows) work after a click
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
        tol = CLICK_TOLERANCE_PX * self.view.seconds_per_pixel()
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
            snap_n = int(np.floor(SNAP_MS / 1000 * self.fs + 0.5))
            i0 = int(np.floor((xc - self.t[0]) * self.fs + 0.5))
            i1, i2 = max(0, i0 - snap_n), min(self.t.size - 1, i0 + snap_n)
            if i1 > i2:
                self.undo.pop()
                return
            new_t = self.t[i1 + int(np.nanargmax(self.filtered[i1:i2 + 1]))]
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
        tol = 2 * CLICK_TOLERANCE_PX * self.view.seconds_per_pixel()   # a little more generous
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
