# =============================================================================
# beat/theme.py: how BEAT looks (colours, light / dark mode, the icon)
# =============================================================================
# The app frame uses the Ottawa Senators palette (Cameron's choice):
#   black #000000, red #DA1A32, gold #B79257, white #FFFFFF
#   - the tab row is a black bar; the open tab is red, with a gold edge
#   - important buttons (Continue, Apply & continue, Back to Review, Open,
#     Next, Start editing) are red with white text
#   - gold for accents: box titles, the focus outline, selected rows
# The PLOT marker colours stay exactly as v5.0 (red / green / orange circles
# and x's, black comment ring) and are not part of this file, except the
# trace and comment-ring colour, which become light in dark mode.
#
# Modes (chosen in the ⚙ menu, remembered in BEAT.ini): "light", "dark",
# or "system" (match the computer's own light / dark setting).
#
# How widgets take part (instead of fixed colours in each file):
#   label.setProperty("role", "note")     grey explanation text
#   label.setProperty("role", "range")    blue-ish species range text
#   label.setProperty("role", "status")   red status messages
#   label.setProperty("role", "counter")  the big red counter (Extreme beats)
#   frame.setProperty("role", "lock")     the gold "View only" note
#   button.setProperty("primary", True)   a red main button
#
# The icon files are in beat/resources: beat_icon.png (256 px),
# beat_icon_1024.png and beat_icon.ico (Windows, 16-256 px).
# =============================================================================

import os

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPalette

BLACK, RED, GOLD, WHITE = "#000000", "#DA1A32", "#B79257", "#FFFFFF"

# Everything else is worked out from the palette, for each mode
COLOURS = {
    "light": dict(window="#FAFAFA", base="#FFFFFF", alt="#F3EFE8", text="#000000",
                  note="#595959", range="#7A5C2E", status="#B0102A", button="#F2F2F2",
                  border="#C8C8C8", disabled="#A0A0A0", lock_bg="#F3EBDD",
                  plot_bg="w", plot_fg="k", trace="k", ring=(0, 0, 0)),
    "dark": dict(window="#161616", base="#1F1F1F", alt="#2A2622", text="#EDEDED",
                 note="#A8A8A8", range="#D2B383", status="#FF5A6E", button="#2C2C2C",
                 border="#444444", disabled="#6A6A6A", lock_bg="#2E2618",
                 plot_bg="#121212", plot_fg="#D8D8D8", trace="#E6E6E6", ring=(235, 235, 235)),
}

_current = "light"


def resource(name):
    """Path of a file in beat/resources (e.g. the icon)."""
    return os.path.join(os.path.dirname(__file__), "resources", name)


def icon():
    """The app icon: Cameron's BEAT logo (a heart in a starry-night swirl).
    256 px for normal screens, 1024 px for sharp high-resolution screens."""
    ic = QIcon(resource("beat_icon.png"))
    ic.addFile(resource("beat_icon_1024.png"))
    return ic


def resolve(mode):
    """'system' -> 'light' or 'dark', from the computer's own setting."""
    if mode == "system":
        try:
            scheme = QGuiApplication.styleHints().colorScheme()
            return "dark" if scheme == Qt.ColorScheme.Dark else "light"
        except Exception:
            return "light"
    return mode if mode in COLOURS else "light"


def current():
    """'light' or 'dark' (what is showing now)."""
    return _current


def c(name):
    """A colour of the current mode, e.g. c('trace')."""
    return COLOURS[_current][name]


def _stylesheet(k):
    """The app's style sheet: Qt's version of CSS (the language web pages use
    for colours and spacing), applied to every window and widget."""
    return f"""
    QWidget {{ color: {k['text']}; }}
    QMainWindow, QStackedWidget, QDialog {{ background: {k['window']}; }}

    /* The tab row: a black bar; the open tab red with a gold edge */
    QTabWidget#mainTabs::pane {{ border: none; border-top: 3px solid {GOLD}; }}
    QTabWidget#mainTabs > QTabBar {{ background: {BLACK}; }}
    QTabWidget#mainTabs > QTabBar::tab {{
        background: {BLACK}; color: {WHITE}; padding: 7px 18px; margin: 4px 4px 0 0;
        border: 1px solid {GOLD}; border-bottom: none;          /* gold trim around each tab */
        border-top-left-radius: 5px; border-top-right-radius: 5px; font-size: 14px; }}
    QTabWidget#mainTabs > QTabBar::tab:first {{ margin-left: 4px; }}
    QTabWidget#mainTabs > QTabBar::tab:selected {{
        background: {RED}; color: {WHITE}; font-weight: bold; border: 2px solid {GOLD};
        border-bottom: none; }}
    QTabWidget#mainTabs > QTabBar::tab:hover:!selected {{ background: #262626; color: {GOLD}; }}
    QTabWidget#mainTabs > QTabBar::tab:disabled {{ color: #6E6E6E; border-color: #5A4A30; }}
    #cornerBar {{ background: {BLACK}; }}
    #cornerBar QPushButton, #cornerBar QToolButton {{
        background: {BLACK}; color: {WHITE}; border: 1px solid {GOLD}; border-radius: 4px;
        padding: 4px 10px; }}
    #cornerBar QPushButton:hover, #cornerBar QToolButton:hover {{ color: {GOLD}; }}

    /* Smaller tab rows inside the tabs (Review settings, Extreme beats...) */
    QTabWidget::pane {{ border: 1px solid {k['border']}; background: {k['base']}; }}
    QTabBar::tab {{ background: {k['button']}; color: {k['text']}; padding: 5px 12px;
                    border: 1px solid {k['border']}; border-bottom: none; margin-right: 2px; }}
    QTabBar::tab:selected {{ background: {k['base']}; border-top: 3px solid {RED}; }}

    /* Buttons */
    QPushButton {{ background: {k['button']}; color: {k['text']}; border: 1px solid {k['border']};
                   border-radius: 4px; padding: 5px 12px; }}
    QPushButton:hover {{ border-color: {GOLD}; }}
    QPushButton:pressed, QPushButton:checked {{ background: {GOLD}; color: {BLACK}; }}
    QPushButton:disabled {{ color: {k['disabled']}; }}
    QPushButton[primary="true"] {{ background: {RED}; color: {WHITE}; border: 1px solid {RED};
                                   font-weight: bold; }}
    QPushButton[primary="true"]:hover {{ border: 2px solid {GOLD}; }}
    QPushButton[primary="true"]:disabled {{ background: #C98C95; border-color: #C98C95; }}

    /* Boxes and fields */
    QGroupBox {{ border: 1px solid {k['border']}; border-radius: 4px; margin-top: 14px;
                 padding-top: 8px; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; color: {GOLD};
                        font-weight: bold; }}
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background: {k['base']}; color: {k['text']}; border: 1px solid {k['border']};
        border-radius: 3px; padding: 3px 5px; }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 2px solid {GOLD}; }}
    QLineEdit:read-only, QLineEdit:disabled, QDoubleSpinBox:disabled, QSpinBox:disabled {{
        color: {k['disabled']}; }}
    QTreeWidget, QListWidget, QTableWidget {{ background: {k['base']};
        alternate-background-color: {k['alt']}; border: 1px solid {k['border']}; }}
    QTreeWidget::item:selected, QListWidget::item:selected, QTableWidget::item:selected {{
        background: {GOLD}; color: {BLACK}; }}
    QHeaderView::section {{ background: {k['button']}; color: {k['text']}; border: none;
        border-bottom: 2px solid {GOLD}; font-weight: bold; }}
    QFrame[frameShape="6"] {{ border: 1px solid {k['border']}; background: {k['base']}; }}
    QScrollArea {{ background: transparent; }}
    QToolTip {{ background: {k['base']}; color: {k['text']}; border: 1px solid {GOLD}; }}
    QProgressBar {{ border: 1px solid {k['border']}; border-radius: 3px; background: {k['base']}; }}
    QProgressBar::chunk {{ background: {RED}; }}

    /* Text roles */
    QLabel[role="note"] {{ color: {k['note']}; }}
    QLabel[role="range"] {{ color: {k['range']}; }}
    QLabel[role="status"] {{ color: {k['status']}; }}
    QLabel[role="counter"] {{ color: {RED}; font-weight: bold; font-size: 15px; }}
    QLabel[role="heading"] {{ font-size: 15px; font-weight: bold; }}
    QFrame[role="lock"] {{ background: {k['lock_bg']}; border: 1px solid {GOLD};
                           border-radius: 4px; }}
    QFrame[role="lock"] QLabel {{ border: none; background: transparent; }}
    """


def apply(app, mode):
    """Applies light / dark / system mode to the whole app (also while it
    runs). Plots are redrawn by the tabs afterwards (main_window.py)."""
    global _current
    _current = resolve(mode)
    k = COLOURS[_current]
    app.setStyle("Fusion")           # the same look on Windows and Mac
    pal = QPalette()
    for role, colour in ((QPalette.Window, k["window"]), (QPalette.Base, k["base"]),
                         (QPalette.AlternateBase, k["alt"]), (QPalette.Text, k["text"]),
                         (QPalette.WindowText, k["text"]), (QPalette.Button, k["button"]),
                         (QPalette.ButtonText, k["text"]), (QPalette.ToolTipBase, k["base"]),
                         (QPalette.ToolTipText, k["text"]), (QPalette.Highlight, GOLD),
                         (QPalette.HighlightedText, BLACK), (QPalette.PlaceholderText, k["note"])):
        pal.setColor(role, QColor(colour))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(k["disabled"]))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor(k["disabled"]))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(k["disabled"]))
    app.setPalette(pal)
    app.setStyleSheet(_stylesheet(k))
    pg.setConfigOptions(background=k["plot_bg"], foreground=k["plot_fg"])


def role(widget, name):
    """Gives a widget a text role (see the top of this file)."""
    widget.setProperty("role", name)
    return widget


def primary(button):
    """Makes a button one of the red main buttons."""
    button.setProperty("primary", True)
    return button
