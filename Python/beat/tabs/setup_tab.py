# =============================================================================
# beat/tabs/setup_tab.py: the Setup tab
# =============================================================================
# Replaces (in part) the START section of BEAT.m v5.0.
#
# The project folder; opening an EXISTING deployment (one with a
# <deployment>_Settings.csv in its Data/Processed folder: its settings are
# read from that sheet and its data are imported); and "New deployment…",
# which switches this tab to the New deployment form (new_deployment.py),
# with a Back button.
# =============================================================================

import os
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QProgressBar, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from beat import preferences
from beat.core.sheets import SETUP_STEPS, read_settings_sheet
from beat.tabs.new_deployment import NewDeploymentForm


def settings_sheet(project_dir, deployment):
    """Path of a deployment's settings sheet."""
    return os.path.join(project_dir, deployment, "Data", "Processed", f"{deployment}_Settings.csv")


class SetupTab(QWidget):
    """The Setup tab."""

    open_requested = Signal(str, str)        # (project folder, deployment name)
    new_requested = Signal(str, str, dict)   # (project folder, deployment, settings)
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
        new_btn.clicked.connect(self._new)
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

        # Page 1: project folder + existing deployments; page 2: the New deployment form
        main_page = QWidget()
        layout = QVBoxLayout(main_page)
        layout.addWidget(title)
        layout.addWidget(proj_box)
        layout.addWidget(dep_box, stretch=1)
        self.form = NewDeploymentForm()
        self.form.back.connect(lambda: self.pages.setCurrentIndex(0))
        self.form.open_existing.connect(self._open_from_form)
        self.form.create.connect(self.new_requested.emit)
        self.pages = QStackedWidget()
        self.pages.addWidget(main_page)
        self.pages.addWidget(self.form)
        outer = QVBoxLayout(self)
        outer.addWidget(self.pages, stretch=1)
        outer.addWidget(self.status)
        outer.addWidget(self.progress)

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
                vals = read_settings_sheet(sheet)
                species = vals.get("species") or ""
                step = vals.get("setupStep")
                unfinished = (f"   [set-up unfinished: done up to '{step}']"
                              if step in SETUP_STEPS[:-1] else "")
                item = QListWidgetItem((f"{name}    ({species})" if species else name) + unfinished)
                item.setData(Qt.UserRole, name)       # keep the plain folder name
                self.deps.addItem(item)
                found += 1
        self.status.setText(f"{found} deployment(s) with a settings sheet in this project folder."
                            if found else "No deployments with a settings sheet were found here.")

    def _new(self):
        """New deployment…: show the form."""
        if not self.project_dir:
            self.choose_project()
            if not self.project_dir:
                return
        self.form.start(self.project_dir)
        self.pages.setCurrentIndex(1)

    def _open_from_form(self, project_dir, name):
        self.pages.setCurrentIndex(0)
        self.open_requested.emit(project_dir, name)

    def show_list(self):
        """Back to the list of deployments (refreshed)."""
        self._refresh()
        self.pages.setCurrentIndex(0)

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
        self.form.setEnabled(not busy)
        self.status.setText(message)
