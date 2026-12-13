# =============================================================================
# beat/tabs/setup_tab.py: the Setup tab
# =============================================================================
# Replaces (in part) the START section of BEAT.m v5.0.
#
# STAGE b VERSION: the project folder, and opening an EXISTING deployment
# (one with a <deployment>_Settings.csv in its Data/Processed folder). Its
# settings are read from that sheet and its data are imported.
# The "New deployment" form (choosing the raw file, species and columns,
# with a preview of the file) is added in a later stage.
# =============================================================================

import os
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from beat import preferences
from beat.core.sheets import read_settings_sheet


def settings_sheet(project_dir, deployment):
    """Path of a deployment's settings sheet."""
    return os.path.join(project_dir, deployment, "Data", "Processed", f"{deployment}_Settings.csv")


class SetupTab(QWidget):
    """The Setup tab."""

    open_requested = Signal(str, str)        # (project folder, deployment name)
    project_changed = Signal(str)            # a new project folder was chosen

    def __init__(self, parent=None):
        super().__init__(parent)
        title = QLabel("Setup")
        title.setStyleSheet("font-size: 15px; font-weight: bold;")

        # --- Project folder ------------------------------------------------------
        proj_box = QGroupBox("Project folder (the folder that holds all your deployment folders)")
        self.recent = QComboBox()
        self.recent.setMinimumWidth(500)
        self.recent.activated.connect(lambda i: self.use_project(self.recent.itemText(i)))
        change = QPushButton("Change…")
        change.clicked.connect(self.choose_project)
        row = QHBoxLayout(proj_box)
        row.addWidget(self.recent, stretch=1)
        row.addWidget(change)

        # --- Deployments ------------------------------------------------------------
        dep_box = QGroupBox("Open an existing deployment")
        self.deps = QListWidget()
        self.deps.itemDoubleClicked.connect(lambda item: self._open())
        self.open_btn = QPushButton("Open")
        self.open_btn.clicked.connect(self._open)
        new_btn = QPushButton("New deployment…")
        new_btn.setEnabled(False)
        new_btn.setToolTip("Coming in a later stage of the Python version")
        btns = QHBoxLayout()
        btns.addWidget(self.open_btn)
        btns.addWidget(new_btn)
        btns.addStretch()
        col = QVBoxLayout(dep_box)
        col.addWidget(QLabel("Double-click a deployment, or select it and click Open."))
        col.addWidget(self.deps, stretch=1)
        col.addLayout(btns)

        # --- Progress while importing --------------------------------------------------
        self.status = QLabel("")
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)          # 0..0 = "busy" bar (moving, no percentage)
        self.progress.hide()

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(proj_box)
        layout.addWidget(dep_box, stretch=1)
        layout.addWidget(self.status)
        layout.addWidget(self.progress)

        self.project_dir = preferences.project_folder()
        self._refresh()

    # -------------------------------------------------------------------------
    def choose_project(self):
        """Asks for the project folder (first launch, or Change…)."""
        folder = QFileDialog.getExistingDirectory(
            self, "Choose your project folder: the folder that holds all your deployment folders",
            self.project_dir or os.path.expanduser("~"))
        if folder:
            self.use_project(os.path.normpath(folder))

    def use_project(self, folder):
        preferences.set_project_folder(folder)
        self.project_dir = folder
        self._refresh()
        self.project_changed.emit(folder)

    def _refresh(self):
        """Fills the recent-folders list and the list of deployments."""
        self.recent.blockSignals(True)
        self.recent.clear()
        self.recent.addItems(preferences.recent_folders())
        self.recent.blockSignals(False)
        self.deps.clear()
        if not self.project_dir:
            self.status.setText("No project folder chosen yet: click Change….")
            return
        found = 0
        for name in sorted(os.listdir(self.project_dir), key=str.lower):
            sheet = settings_sheet(self.project_dir, name)
            if os.path.isfile(sheet):
                species = read_settings_sheet(sheet).get("species") or ""
                item = QListWidgetItem(f"{name}    ({species})" if species else name)
                item.setData(Qt.UserRole, name)       # keep the plain folder name
                self.deps.addItem(item)
                found += 1
        self.status.setText(f"{found} deployment(s) with a settings sheet in this project folder."
                            if found else "No deployments with a settings sheet were found here.")

    def _open(self):
        item = self.deps.currentItem()
        if item is not None:
            self.open_requested.emit(self.project_dir, item.data(Qt.UserRole))

    # -------------------------------------------------------------------------
    def set_busy(self, busy, message=""):
        """Shows or hides the busy bar while a deployment is imported."""
        self.progress.setVisible(busy)
        self.open_btn.setEnabled(not busy)
        self.deps.setEnabled(not busy)
        self.status.setText(message)
