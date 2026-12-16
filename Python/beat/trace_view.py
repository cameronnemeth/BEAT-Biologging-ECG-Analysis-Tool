# =============================================================================
# beat/trace_view.py: the stacked trace panels used by every tab
# =============================================================================
# Replaces these local functions of BEAT.m v5.0:
#   panelLayout, addStrips, setTimeOnlyNavigation, keepYFitted,
#   fitToVisible, fitYAxis, refreshTraces, minMaxDecimate
#
# A TraceView is a stack of panels sharing one time axis: thin strips on
# top (acceleration, depth) and a tall main panel (ECG) at the bottom.
# Navigation, as in v5.0 (and as tested in tests/try_navigation.py):
#   drag = move along time, scroll = zoom in time (never up/down),
#   each panel's y-axis always fits the visible data with a 5% margin.
# Long traces are drawn fast: only the visible part, and each pixel column
# as its min and max (same idea as v5.0's minMaxDecimate).
#
# Vertical lines (e.g. tag on/off) can be added across every panel, and
# clicks on the plot can be caught (e.g. for "Set on plot").
# =============================================================================

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QFontMetricsF, QPainter, QPainterPath

# White background and black axes, like MATLAB. antialias = smooth lines.
pg.setConfigOptions(background="w", foreground="k", antialias=True)   # (theme.py sets these)


class TimeViewBox(pg.ViewBox):
    """pyqtgraph's ViewBox (the plotting area of a panel), with one
    addition: before a mouse drag moves the view, the TraceView's
    drag_hook can take the drag over (e.g. Shift + drag = select a span on
    the Review tab). If the hook is not set or returns False, the drag
    moves along time as usual."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def mouseDragEvent(self, ev, axis=None):
        hook = self.owner.drag_hook
        if hook is not None and hook(ev, self):
            ev.accept()
            return
        super().mouseDragEvent(ev, axis)


# -----------------------------------------------------------------------------
# Labels above the markers (the Review tab's heart rate labels)
# -----------------------------------------------------------------------------
LABEL_ROWS = 3            # crowded labels step up to this many rows; the rest are hidden
LABEL_GAP_PX = 3          # space between a marker and its label, and between rows
LABEL_PAD_PX = 4          # space between the text and its outline, left and right
LABEL_CHUNK = 32          # beats are placed in blocks of this many (see _place)


class MarkerLabels(pg.UIGraphicsItem):
    """A small rounded box with a text above each marker, outline and text in
    the marker's colour, no fill. Sizes are in screen pixels, so they look
    the same at any zoom. The mouse ignores them: clicking, dragging,
    scrolling and hovering work as if they were not there."""

    def __init__(self, view, font):
        super().__init__()
        self.view = view                  # the TraceView
        self.font = font
        self.x = self.y = self.radius = np.array([])
        self.text, self.colors = [], []
        self.setZValue(50)                # over the markers, under the hover label
        self.setAcceptedMouseButtons(Qt.NoButton)

    def set_labels(self, x, y, text, colors, radius):
        """x, y = the peak of EVERY marker, in time order (y before the marker
        gap is added); text = its label ("" = no label, but other labels
        still stay off its marker); radius = the marker's size (px)."""
        self.x, self.y = np.asarray(x, float), np.asarray(y, float)
        self.text, self.colors = list(text), list(colors)
        self.radius = np.asarray(radius, float)
        fm = QFontMetricsF(self.font)
        self.height = fm.height() + 2
        widths = {t: fm.horizontalAdvance(t) + 2 * LABEL_PAD_PX for t in set(self.text) if t}
        self.width = np.array([widths.get(t, 0.0) for t in self.text])
        self.update()

    def shape(self):
        return QPainterPath()             # nothing for the mouse to hit

    def place(self, x0, x1, x_per_px, y_per_px, lift):
        """Where the labels go: a list of (beat number, left, top, distance
        from marker to label top), in pixels (x = time / x_per_px; y counts
        downwards). Each label goes just above its marker if it fits there,
        else one or two rows higher, else it is left out. If fewer than about
        half would fit (zoomed far out), none are shown.

        Same beats, same zoom -> same rows, so labels do not jump about while
        moving along time: beats are placed in fixed blocks of LABEL_CHUNK,
        first the even-numbered blocks (which do not depend on anything
        else), then the odd-numbered ones, which fit in around them."""
        i0, i1 = np.searchsorted(self.x, [x0, x1])
        wide = self.width[i0:i1]
        if not wide.any() or wide.sum() > 2 * LABEL_ROWS * (x1 - x0) / x_per_px:
            return []
        first = max(i0 // LABEL_CHUNK - 1, 0)
        last = min((i1 - 1) // LABEL_CHUNK + 1, (self.x.size - 1) // LABEL_CHUNK)
        blocks = [k for k in range(first, last + 1) if k % 2 == 0] + \
                 [k for k in range(first, last + 1) if k % 2 == 1]
        a, b = first * LABEL_CHUNK, min((last + 1) * LABEL_CHUNK, self.x.size)
        px, py = self.x / x_per_px, -(self.y + lift) / y_per_px
        taken = {}                        # column of the screen -> rectangles in it
        col = 100.0                       # (only nearby rectangles are compared)

        def columns(left, right):
            return range(int(left // col), int(right // col) + 1)

        def free(left, top, right, bottom):
            return not any(left < r and right > l and top < bt and bottom > t
                           for c in columns(left, right) for l, t, r, bt in taken.get(c, ()))

        def take(*rect):
            for c in columns(rect[0], rect[2]):
                taken.setdefault(c, []).append(rect)

        for i in range(a, b):             # no label on top of any marker
            r = self.radius[i]
            take(px[i] - r, py[i] - r, px[i] + r, py[i] + r)
        out = []
        for k in blocks:
            for i in range(k * LABEL_CHUNK, min((k + 1) * LABEL_CHUNK, self.x.size)):
                if not self.width[i]:
                    continue
                left, right = px[i] - self.width[i] / 2, px[i] + self.width[i] / 2
                for row in range(LABEL_ROWS):
                    up = self.radius[i] + LABEL_GAP_PX + self.height \
                        + row * (self.height + LABEL_GAP_PX)
                    if free(left, py[i] - up, right, py[i] - up + self.height):
                        take(left, py[i] - up, right, py[i] - up + self.height)
                        if i0 <= i < i1:
                            out.append((i, left, py[i] - up, up))
                        break
        return out

    def room_for(self, x0, x1, lo, hi, lift):
        """The top of the y-axis needed so that no label in view is cut off
        (hi itself if there is room already)."""
        vb = self.view.main_plot.getViewBox()
        w, h = vb.width(), vb.height()
        if w < 10 or h < 10 * self.height:
            return hi
        top = hi
        for _ in range(2):                # a new height can move a label up a row: check again
            for i, _, _, up in self.place(x0, x1, (x1 - x0) / w, (top - lo) / h, lift):
                share = (up + 2) / h
                top = max(top, (self.y[i] + lift - share * lo) / (1 - share))
        return top

    def paint(self, p, *args):
        vb = self.getViewBox()
        if vb is None or not self.x.size:
            return
        (x0, x1), (y0, y1) = vb.viewRange()
        w, h = vb.width(), vb.height()
        if w < 1 or h < 1 or x1 <= x0 or y1 <= y0:
            return
        xpp, ypp = (x1 - x0) / w, (y1 - y0) / h
        corner = p.transform().map(QPointF(x0, y1))     # the plot's top left corner
        p.resetTransform()                # from here on: screen pixels
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(self.font)
        p.setBrush(Qt.NoBrush)            # no fill
        for i, left, top, _ in self.place(x0, x1, xpp, ypp, self.view.marker_lift()):
            box = QRectF(corner.x() + left - x0 / xpp, corner.y() + top + y1 / ypp,
                         self.width[i], self.height)
            p.setPen(pg.mkPen(self.colors[i], width=1))
            p.drawRoundedRect(box, 5, 5)
            p.drawText(box, Qt.AlignCenter, self.text[i])


class TraceView(pg.GraphicsLayoutWidget):
    """A stack of time-linked trace panels.

    "class TraceView(pg.GraphicsLayoutWidget)" means: a TraceView is a
    pyqtgraph plot area with extra abilities added below. Each "def" inside
    a class is a function that belongs to it ("method"); "self" is the
    object itself (MATLAB's obj in a class method).
    """

    # A "signal" is a message the view sends out when something happens;
    # other code connects a function to it (like a MATLAB callback).
    plot_clicked = Signal(float)          # left-click on any panel: the time (s)
    mouse_moved = Signal(float, float)    # pointer over the main panel: (time s, y value)
    mouse_left = Signal()                 # pointer not over the main panel
    key_pressed = Signal(object)          # a key press (the Qt key event)
    key_released = Signal(object)         # a key let go (the Qt key event)
    clicked = Signal(object)              # any click on the main panel: (the pyqtgraph click event)

    def __init__(self, parent=None):
        super().__init__(parent)          # set up the pyqtgraph part first
        self.t = np.array([])             # time (s) of every sample
        self.panels = []                  # list of (plot, data) pairs, top to bottom
        self.curves = []                  # the drawn line of each panel
        self.markers = {}                 # name -> markers drawn on the main panel
        self.labels = None                # the labels above the markers (None = not shown)
        self.y_clip = None          # optional: function(x0, x1) -> (lo, hi) to zoom y
        self.vlines = {}                  # name -> list of lines (one per panel)
        self.drag_hook = None             # function(drag event, view box) -> True if it took the drag
        self.scene().sigMouseClicked.connect(self._on_click)
        self.scene().sigMouseMoved.connect(self._on_move)

    # -------------------------------------------------------------------------
    def set_traces(self, t, traces):
        """Draws the traces. t = time (s); traces = list of
        (label, values, kind) or (label, values, kind, color) from top to
        bottom. kind is 'strip' (thin panel), 'depth' (thin, deeper =
        lower), 'main' (tall) or 'secondary' (medium, e.g. the raw ECG
        above the filtered ECG on the Filter tab). color defaults to black, e.g. 'r' or
        (204, 0, 0) for red. The time axis is labelled on the bottom panel."""
        self.clear()
        self.panels, self.vlines, self.curves, self.markers = [], {}, [], {}
        self.labels = None
        self.t = np.asarray(t, dtype=float)
        first = None
        for row, trace in enumerate(traces):
            label, y, kind = trace[:3]
            color = trace[3] if len(trace) > 3 else theme.c("trace")   # black (light grey in dark mode)
            y = np.asarray(y, dtype=float)
            p = self.addPlot(row=row, col=0, viewBox=TimeViewBox(self))
            curve = p.plot(self.t, y, pen=pg.mkPen(color, width=1), connect="finite")
            p.setDownsampling(auto=True, mode="peak")   # min/max per pixel
            p.setClipToView(True)                       # draw only what is visible
            p.setMouseEnabled(x=True, y=False)          # drag/scroll: time only
            p.setMenuEnabled(False)                     # no right-click menu
            p.hideButtons()
            p.setLabel("left", label)
            p.getAxis("bottom").enableAutoSIPrefix(False)   # 26000 s, not "26 ks"
            p.getAxis("left").setWidth(60)              # line the panels up
            p.getViewBox().setLimits(xMin=self.t[0], xMax=self.t[-1],
                                     minXRange=0.5)    # closest zoom: 0.5 s (as v5.0)
            if kind == "depth":
                p.invertY(True)                         # deeper = lower on the plot
            if kind in ("main", "secondary"):
                p.showGrid(x=True, y=True, alpha=0.15)
            if row == len(traces) - 1:
                p.setLabel("bottom", "Time (s)")       # time label on the bottom panel only
            if first is None:
                first = p
            else:
                p.setXLink(first)                       # all panels move together
            stretch = {"main": 4, "secondary": 2}.get(kind, 1)   # relative panel heights
            if row == len(traces) - 1 and kind == "main":
                stretch += 1        # the bottom panel also holds "Time (s)": a little extra,
                                    # so two "main" panels (Filter tab) end up the same size
            self.ci.layout.setRowStretchFactor(row, stretch)
            self.panels.append((p, y))
            self.curves.append(curve)
        self.main_plot = self.panels[-1][0]
        self.main_plot.getViewBox().sigXRangeChanged.connect(self.fit_y)
        self.main_plot.getViewBox().sigResized.connect(self._resized)

    def update_trace(self, index, y):
        """Replaces the data of panel number index (0 = top panel), e.g. the
        filtered ECG after the filter settings change, keeping the view."""
        y = np.asarray(y, dtype=float)
        self.curves[index].setData(self.t, y, connect="finite")
        self.panels[index] = (self.panels[index][0], y)
        self.fit_y()

    def set_markers(self, name, x, y, color, size=7, gap_pct=5, symbol="o", filled=True,
                    width=1):
        """Draws (or replaces) markers called name on the bottom (main)
        panel, e.g. red circles on the detected beats. Each marker sits
        gap_pct % of the visible trace height ABOVE its y value, so the gap
        looks the same at any zoom (v5.0: markerGapPct = 5).
        symbol: 'o' circle, 'x' cross, 'star' star; filled=False draws only
        the outline (e.g. the black ring around a beat with a comment);
        width = outline thickness."""
        old = self.markers.pop(name, None)
        if old is not None:
            self.main_plot.removeItem(old[0])
        x, y = np.asarray(x, float), np.asarray(y, float)
        brush = pg.mkBrush(color) if filled else None
        item = self.main_plot.plot(x, y, pen=None, symbol=symbol, symbolSize=size,
                                   symbolBrush=brush, symbolPen=pg.mkPen(color, width=width))
        item.setClipToView(True)                  # only draw the ones in view
        self.markers[name] = (item, x, y, gap_pct)
        self.fit_y()

    def set_labels(self, x, y, text, colors, radius):
        """Shows a label above each marker (see MarkerLabels.set_labels),
        replacing any there were. The y-axis then leaves room for them."""
        if self.labels is None:
            self.labels = MarkerLabels(self, self.font())
            self.main_plot.addItem(self.labels, ignoreBounds=True)
        self.labels.set_labels(x, y, text, colors, radius)
        self.fit_y()

    def clear_labels(self):
        """Takes the labels away; the y-axis is as without them again at the
        next fit_y (e.g. the next set_markers)."""
        if self.labels is not None:
            self.main_plot.removeItem(self.labels)
            self.labels = None

    def _resized(self, *args):
        """The plot changed size: the room for the labels changes with it."""
        if self.labels is not None:
            self.fit_y()

    def set_marker_gap(self, gap_pct):
        """Changes the gap above every marker (the Marker gap preference)."""
        for name, (item, x, y, _) in list(self.markers.items()):
            self.markers[name] = (item, x, y, gap_pct)
        self.fit_y()

    def marker_lift(self):
        """How far markers are currently lifted above their peaks (in the
        filtered ECG's units), for placing the hover label beside them."""
        for item, mx, my, gap in self.markers.values():
            x0, x1 = self.view_range()
            clip = self.y_clip(x0, x1) if self.y_clip else None
            if clip is not None:                    # y zoomed to the beats: that height
                return gap / 100 * (clip[1] - clip[0])
            i0, i1 = np.searchsorted(self.t, [x0, x1])
            seg = self.panels[-1][1][max(i0 - 1, 0):i1 + 1]
            if seg.size and not np.all(np.isnan(seg)):
                rng = float(np.nanmax(seg) - np.nanmin(seg)) or 1.0
                return gap / 100 * rng
        return 0.0

    def seconds_per_pixel(self):
        """How many seconds one screen pixel covers on the main panel."""
        vb = self.main_plot.getViewBox()
        width = max(vb.sceneBoundingRect().width(), 1)
        x0, x1 = self.view_range()
        return (x1 - x0) / width

    def show_range(self, x0, x1):
        """Shows the time range x0..x1 (s)."""
        self.main_plot.setXRange(x0, x1, padding=0)
        self.fit_y()

    def view_range(self):
        """The visible time range (x0, x1) in s."""
        return tuple(self.main_plot.getViewBox().viewRange()[0])

    # -------------------------------------------------------------------------
    def fit_y(self, *args):
        """Fits each panel's y-axis to the data in the visible time range,
        with a 5% margin (v5.0: fitToVisible / fitYAxis). Uses the full
        data, so no peak is ever cut off. (*args: ignores whatever the
        signal that calls this function passes along.)"""
        if not self.panels:
            return
        x0, x1 = self.view_range()
        i0, i1 = np.searchsorted(self.t, [x0, x1])
        for p, y in self.panels:
            seg = y[max(i0 - 1, 0):i1 + 1]
            if seg.size == 0 or np.all(np.isnan(seg)):
                continue
            lo, hi = float(np.nanmin(seg)), float(np.nanmax(seg))
            clip = self.y_clip(x0, x1) if (p is self.main_plot and self.y_clip) else None
            if clip is not None:
                # Zoomed to the beats (Extreme beats): the markers follow the
                # zoomed height, and the y-axis is exactly the zoom
                lo, hi = clip
                for item, mx, my, gap in self.markers.values():
                    item.setData(mx, my + gap / 100 * (hi - lo))
                if self.labels is not None:             # room for the labels
                    hi = self.labels.room_for(x0, x1, lo, hi, self.marker_lift())
                p.setYRange(lo, hi, padding=0)
                continue
            if p is self.main_plot and self.markers:
                # Markers sit a fixed share of the visible height above their
                # peaks; the y-axis then fits the trace AND the markers
                rng = hi - lo if hi > lo else 1.0
                for item, mx, my, gap in self.markers.values():
                    lifted = my + gap / 100 * rng
                    item.setData(mx, lifted)
                    vis = lifted[(mx >= x0) & (mx <= x1)]
                    if vis.size:
                        lo, hi = min(lo, float(np.nanmin(vis))), max(hi, float(np.nanmax(vis)))
            if hi == lo:                                # flat: avoid zero height
                lo, hi = lo - 1, hi + 1
            pad = 0.05 * (hi - lo)
            top = hi + pad
            if p is self.main_plot and self.labels is not None:   # room for the labels
                top = self.labels.room_for(x0, x1, lo - pad, top, self.marker_lift())
            p.setYRange(lo - pad, top, padding=0)

    # -------------------------------------------------------------------------
    def set_vline(self, name, x, color, label="", movable=False, on_moved=None):
        """Draws (or moves) a vertical line called name at time x on every
        panel, e.g. the green tag-on line. x = None removes it.
        movable=True lets the user drag it; on_moved(x) is then called when
        the drag ends (with the line's new time)."""
        if x is None:
            self.remove_vline(name)
            return
        if name in self.vlines:                         # already there: just move it
            for line in self.vlines[name]:
                line.blockSignals(True)
                line.setValue(x)
                line.blockSignals(False)
            return
        lines = []
        for k, (p, _) in enumerate(self.panels):
            line = pg.InfiniteLine(
                pos=x, angle=90, movable=movable,
                pen=pg.mkPen(color, width=2),
                hoverPen=pg.mkPen(color, width=4),     # thicker when the mouse is on it
                label=label if k == 0 else None,        # label on the top panel only
                labelOpts={"position": 0.9, "color": color, "fill": (255, 255, 255, 200)})
            p.addItem(line)
            lines.append(line)
        self.vlines[name] = lines

        # Dragging one line moves its copies on the other panels too
        def follow(moved):
            for other in lines:
                if other is not moved:
                    other.blockSignals(True)
                    other.setValue(moved.value())
                    other.blockSignals(False)
        for line in lines:
            line.sigPositionChanged.connect(follow)
            if on_moved is not None:
                line.sigPositionChangeFinished.connect(lambda ln: on_moved(ln.value()))

    def remove_vline(self, name):
        """Removes the line called name from every panel."""
        for (p, _), line in zip(self.panels, self.vlines.pop(name, [])):
            p.removeItem(line)

    def snap(self, x):
        """The time of the sample nearest to x (s)."""
        i = int(np.clip(np.searchsorted(self.t, x), 1, len(self.t) - 1))
        return float(self.t[i - 1] if x - self.t[i - 1] <= self.t[i] - x else self.t[i])

    def keyPressEvent(self, event):
        """Key presses go to whoever listens (e.g. the Review tab's arrows);
        if nobody handles them, pyqtgraph gets them as usual."""
        event.ignore()
        self.key_pressed.emit(event)
        if not event.isAccepted():
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        self.key_released.emit(event)
        super().keyReleaseEvent(event)

    def _on_move(self, pos):
        """The pointer moved: report where it is over the main panel."""
        if not self.panels:
            return
        vb = self.main_plot.getViewBox()
        if vb.sceneBoundingRect().contains(pos):
            p = vb.mapSceneToView(pos)
            self.mouse_moved.emit(p.x(), p.y())
        else:
            self.mouse_left.emit()

    # -------------------------------------------------------------------------
    def _on_click(self, event):
        """A click anywhere in the view: if it was a left-click inside a
        panel, send out plot_clicked with the time clicked. (A drag is not
        a click, so dragging to move along time does not trigger this.)"""
        if not self.panels:
            return
        pos = event.scenePos()
        if self.main_plot.getViewBox().sceneBoundingRect().contains(pos):
            self.clicked.emit(event)                    # every detail, for the Review tab
        if event.button() != Qt.MouseButton.LeftButton:
            return
        for p, _ in self.panels:
            vb = p.getViewBox()
            if vb.sceneBoundingRect().contains(pos):
                self.plot_clicked.emit(vb.mapSceneToView(pos).x())
                return


# =============================================================================
# Acceleration / depth strips, with "Show" check boxes
# =============================================================================
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QWidget   # noqa: E402
from beat import theme


def strip_traces(data, show_acc=True, show_depth=True):
    """The thin strips for the top of a TraceView: acceleration (AccX/Y/Z)
    and depth, if the deployment has them and they are switched on."""
    traces = []
    if show_acc:
        for axis in ("X", "Y", "Z"):
            if "Acc" + axis in data:
                traces.append((f"Acc {axis}", data["Acc" + axis].to_numpy(), "strip"))
    if show_depth and "Depth" in data and not data["Depth"].isna().all():
        traces.append(("Depth (m)", data["Depth"].to_numpy(), "depth"))
    return traces


class StripToggles(QWidget):
    """'Show: [x] Acceleration [x] Depth' check boxes. Only the strips the
    deployment actually has are offered. Switching one off removes it, and
    the ECG panels grow to fill the space."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("Show:"))
        self.acc = QCheckBox("Acceleration")
        self.depth = QCheckBox("Depth")
        for box in (self.acc, self.depth):
            box.setChecked(True)
            box.toggled.connect(lambda checked: self.changed.emit())
            row.addWidget(box)
        row.addStretch()

    def offer(self, data):
        """Shows only the boxes for strips this deployment has."""
        has_acc = any("Acc" + a in data for a in ("X", "Y", "Z"))
        has_depth = "Depth" in data and not data["Depth"].isna().all()
        self.acc.setVisible(has_acc)
        self.depth.setVisible(has_depth)
        self.setVisible(has_acc or has_depth)

    def strips(self, data):
        return strip_traces(data, self.acc.isChecked(), self.depth.isChecked())
