# =============================================================================
# beat/tabs/new_deployment.py: the New deployment form (on the Setup tab)
# =============================================================================
# Replaces BEAT.m v5.0's setup window (setupWindow). Choose:
#   Deployment folder - a folder directly inside the project folder
#   Data file         - a text file in its Data\Processed or Data\Raw folder
#   Species           - from the reference sheet, or type a new one
#   Columns           - Time, ECG, Depth, Accel X/Y/Z (guessed from the
#                       column names; every guess can be changed)
#   Sampling rate     - only needed when there is no time column
#   Notes             - optional
# The preview shows 20 rows from 20 places through the file, with each
# chosen column tinted (and its header saying what it is used for), so a
# mix-up (e.g. Temperature chosen as Depth) is easy to spot.
# Continue: checks the choices and starts the import.
# =============================================================================

import math
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from beat.core.importing import guess_columns, list_data_files, read_file_layout, read_preview
from beat.core.sheets import read_settings_sheet, species_list
from beat import theme

# Column choices: setting name, label, tint (Senators-inspired: greys, reds, golds)
COLUMNS = [
    ("timeChannel", "Time", "#E6E6E6"),       # light grey
    ("ecgChannel", "ECG", "#F6C4CB"),         # light red
    ("depthChannel", "Depth", "#EADCBE"),     # light gold
    ("accelX", "Accel X", "#C9C9C9"),         # mid grey
    ("accelY", "Accel Y", "#EE96A2"),         # mid red
    ("accelZ", "Accel Z", "#D3B786"),         # mid gold
]
GUESS_KEYS = {"timeChannel": "time", "ecgChannel": "ecg", "depthChannel": "depth",
              "accelX": "accelX", "accelY": "accelY", "accelZ": "accelZ"}


class NewDeploymentForm(QWidget):
    """The New deployment form."""

    back = Signal()
    open_existing = Signal(str, str)        # (project folder, deployment): has a sheet already
    create = Signal(str, str, dict)         # (project folder, deployment, settings)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.project_dir = None
        self.layout_info = None
        self.files = []                     # (label, file name) of the chosen folder

        title = QLabel("New deployment")
        title.setStyleSheet("font-size: 15px; font-weight: bold;")

        # --- Folder, file, species, rate, notes ---------------------------------
        self.folder = QComboBox()
        self.folder.currentIndexChanged.connect(self._folder_chosen)
        self.folder_note = QLabel("")
        self.folder_note.setWordWrap(True)
        self.open_btn = QPushButton("Open it as an existing deployment")
        self.open_btn.clicked.connect(
            lambda: self.open_existing.emit(self.project_dir, self.folder.currentText()))
        self.open_btn.hide()
        self.file = QComboBox()
        self.file.currentIndexChanged.connect(self._file_chosen)
        self.species = QComboBox()
        self.species.setEditable(True)        # pick one, or type a new species
        self.species.setInsertPolicy(QComboBox.NoInsert)
        self.rate = QDoubleSpinBox()
        self.rate.setRange(0, 100000)
        self.rate.setDecimals(3)
        self.rate.setSpecialValueText("(not needed: the file has a time column)")
        self.notes = QLineEdit()

        top = QGridLayout()
        top.addWidget(QLabel("Deployment folder:"), 0, 0)
        top.addWidget(self.folder, 0, 1)
        top.addWidget(self.folder_note, 1, 1)
        top.addWidget(self.open_btn, 2, 1, Qt.AlignLeft)
        top.addWidget(QLabel("Data file:"), 3, 0)
        top.addWidget(self.file, 3, 1)
        top.addWidget(QLabel("Species:"), 4, 0)
        top.addWidget(self.species, 4, 1)
        top.addWidget(QLabel("Sampling rate (Hz):"), 5, 0)
        top.addWidget(self.rate, 5, 1)
        top.addWidget(QLabel("Notes (optional):"), 6, 0)
        top.addWidget(self.notes, 6, 1)
        top.setColumnStretch(1, 1)

        # --- Column choices, each with its colour ------------------------------------
        col_box = QGroupBox("Columns (guessed from their names: check them against the preview)")
        grid = QGridLayout(col_box)
        self.col = {}
        for k, (field, label, tint) in enumerate(COLUMNS):
            name = QLabel(f" {label} ")
            name.setStyleSheet(f"background: {tint}; color: black; font-weight: bold; "
                               "padding: 2px 6px;")
            box = QComboBox()
            box.currentIndexChanged.connect(self._columns_changed)
            self.col[field] = box
            grid.addWidget(name, k // 3, 2 * (k % 3))
            grid.addWidget(box, k // 3, 2 * (k % 3) + 1)

        # --- Preview ----------------------------------------------------------------------
        self.preview = QTableWidget()
        self.preview.setEditTriggers(QTableWidget.NoEditTriggers)
        self.file_info = QLabel("")
        theme.role(self.file_info, "note")

        back = QPushButton("Back")
        back.clicked.connect(self.back.emit)
        go = QPushButton("Continue")
        go.setDefault(True)
        theme.primary(go)
        go.clicked.connect(self._continue)
        buttons = QHBoxLayout()
        buttons.addWidget(back)
        buttons.addStretch()
        buttons.addWidget(go)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addLayout(top)
        layout.addWidget(col_box)
        layout.addWidget(QLabel("Preview: 20 rows from 20 places through the file (0%, 5%, … "
                                "95%). Check that each tinted column holds what you chose."))
        layout.addWidget(self.file_info)
        layout.addWidget(self.preview, stretch=1)
        layout.addLayout(buttons)

    # -------------------------------------------------------------------------
    def start(self, project_dir):
        """Fills the form for a project folder (called when it opens)."""
        self.project_dir = project_dir
        self.species.clear()
        self.species.addItems(species_list(project_dir))
        self.species.setCurrentText("")
        folders = sorted((d for d in os.listdir(project_dir)
                          if os.path.isdir(os.path.join(project_dir, d))
                          and not d.startswith((".", "_"))), key=str.lower)
        self.folder.blockSignals(True)
        self.folder.clear()
        self.folder.addItems(folders)
        self.folder.setCurrentIndex(-1)
        self.folder.blockSignals(False)
        self.folder_note.setText("Choose the deployment's folder.")
        self.file.clear()
        self.preview.clear()
        self.preview.setRowCount(0)

    def _folder_chosen(self, _=None):
        name = self.folder.currentText()
        if not name:
            return
        sheet = os.path.join(self.project_dir, name, "Data", "Processed", f"{name}_Settings.csv")
        has_sheet = os.path.isfile(sheet)
        self.open_btn.setVisible(has_sheet)
        self.folder_note.setText(
            "<span style='color:#DA1A32'>This deployment already has a settings sheet "
            "(it was set up before).</span> Open it as an existing deployment, or carry on "
            "to set it up again from scratch." if has_sheet else "")
        prefill = read_settings_sheet(sheet) if has_sheet else {}
        self.files = list_data_files(self.project_dir, name)
        self.file.blockSignals(True)
        self.file.clear()
        self.file.addItems([label for label, _ in self.files])
        if not self.files:
            self.folder_note.setText("<span style='color:#DA1A32'>No data files found in "
                                     "Data\\Processed or Data\\Raw.</span>")
        names = [f for _, f in self.files]
        if prefill.get("rawFile") in names:
            self.file.setCurrentIndex(names.index(prefill["rawFile"]))
        self.file.blockSignals(False)
        if prefill.get("species"):
            self.species.setCurrentText(str(prefill["species"]))
        if prefill.get("notes"):
            self.notes.setText(str(prefill["notes"]))
        self._file_chosen()

    def _raw_path(self):
        i = self.file.currentIndex()
        if i < 0 or i >= len(self.files):
            return None
        label, name = self.files[i]
        sub = "Processed" if label.startswith("Processed") else "Raw"
        return os.path.join(self.project_dir, self.folder.currentText(), "Data", sub, name)

    def _file_chosen(self, _=None):
        """Reads the file's layout and preview, and guesses the columns."""
        path = self._raw_path()
        self.layout_info = None
        if path is None:
            return
        try:
            L = read_file_layout(path)
            rows, labels = read_preview(path, L)
        except Exception as err:
            QMessageBox.warning(self, "Cannot read this file", f"Cannot read this file:\n{err}")
            return
        self.layout_info, self.rows, self.row_labels = L, rows, labels
        names = L.names if L.names else [f"Column {i + 1}" for i in range(L.n_cols)]
        self.col_names = names
        guess = guess_columns(L.names, L.n_cols)
        for field, _, _ in COLUMNS:
            box = self.col[field]
            box.blockSignals(True)
            box.clear()
            box.addItems(["(none)"] + names)
            box.setCurrentIndex(guess[GUESS_KEYS[field]])
            box.blockSignals(False)
        rate_note = (f", LabChart interval {L.interval:g} s" if not math.isnan(L.interval) else "")
        self.file_info.setText(f"File type: {L.file_type} (columns separated by {L.sep_name})"
                               f"{rate_note}")
        self._columns_changed()

    def _columns_changed(self, _=None):
        """Re-tints the preview and its headers for the chosen columns."""
        if self.layout_info is None:
            return
        used = {}                                       # column number (from 1) -> (label, tint)
        for field, label, tint in COLUMNS:
            c = self.col[field].currentIndex()
            if c > 0:
                used.setdefault(c, (label, tint))
        self.rate.setEnabled(self.col["timeChannel"].currentIndex() == 0)
        n = self.layout_info.n_cols
        self.preview.clear()
        self.preview.setColumnCount(n)
        self.preview.setRowCount(len(self.rows))
        headers = []
        for c in range(n):
            name = self.col_names[c]
            headers.append(f"{used[c + 1][0]} ← {name}" if c + 1 in used else name)
        self.preview.setHorizontalHeaderLabels(headers)
        self.preview.setVerticalHeaderLabels(self.row_labels)
        for r, row in enumerate(self.rows):
            for c in range(n):
                v = row[c]
                item = QTableWidgetItem("" if math.isnan(v) else f"{v:g}")
                if c + 1 in used:
                    item.setBackground(QBrush(QColor(used[c + 1][1])))
                    item.setForeground(QBrush(QColor("black")))     # readable in dark mode too
                self.preview.setItem(r, c, item)
        self.preview.resizeColumnsToContents()

    # -------------------------------------------------------------------------
    def _continue(self):
        """Checks the choices and asks the window to create the deployment."""
        dep = self.folder.currentText()
        problems = []
        if not dep:
            problems.append("Choose the deployment folder.")
        if self._raw_path() is None or self.layout_info is None:
            problems.append("Choose a data file that BEAT can read.")
        if not self.species.currentText().strip():
            problems.append("Choose or type the species.")
        if self.layout_info is not None:
            if self.col["ecgChannel"].currentIndex() == 0:
                problems.append("Choose the ECG column.")
            if self.col["timeChannel"].currentIndex() == 0 and self.rate.value() <= 0:
                problems.append("With no time column, type the sampling rate (Hz).")
            chosen = [self.col[f].currentIndex() for f, _, _ in COLUMNS]
            chosen = [c for c in chosen if c > 0]
            if len(chosen) != len(set(chosen)):
                problems.append("The same column is chosen twice.")
        if problems:
            QMessageBox.warning(self, "New deployment", "\n".join(problems))
            return
        L = self.layout_info
        settings = {"species": self.species.currentText().strip(), "deployment": dep,
                    "rawFile": self.files[self.file.currentIndex()][1],
                    "notes": self.notes.text().strip() or None,
                    "sampleRateHz": self.rate.value() if self.rate.isEnabled() else None}
        for field, _, _ in COLUMNS:
            c = self.col[field].currentIndex()
            # Column names when the file has them (as v5.0 records), else numbers
            settings[field] = None if c == 0 else (L.names[c - 1] if L.names else float(c))
        self.create.emit(self.project_dir, dep, settings)
