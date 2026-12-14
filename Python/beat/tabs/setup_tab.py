# =============================================================================
# beat/tabs/setup_tab.py: the Setup tab
# =============================================================================
# Replaces (in part) the START section of BEAT.m v5.0. (Its tab is called
# "Deployment"; the heading inside stays "Setup".)
#
# The project folder; opening an EXISTING deployment (one with a
# <deployment>_Settings.csv in its Data/Processed folder: its settings are
# read from that sheet and its data are imported); and "New deployment…",
# which switches this tab to the New deployment form (new_deployment.py),
# with a Back button.
# =============================================================================

import os
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QProgressBar, QPushButton,
                               QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from beat import preferences
from beat.core.saving import progress_status, where_left_off
from beat.core.sheets import SETUP_STEPS, read_settings_sheet
from beat.tabs.new_deployment import NewDeploymentForm
from beat import theme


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
        # A table: one row per deployment, with its progress (from the
        # project's progress sheet), sized to its rows so it does not leave a
        # big empty box (Cameron)
        self.deps = QTreeWidget()
        self.deps.setColumnCount(4)
        self.deps.setHeaderLabels(["Deployment", "Species", "Progress", "Last session"])
        self.deps.setRootIsDecorated(False)              # a plain table, no tree arrows
        self.deps.setAlternatingRowColors(True)
        self.deps.setSelectionMode(QAbstractItemView.SingleSelection)
        self.deps.setSortingEnabled(True)
        self.deps.sortByColumn(0, Qt.AscendingOrder)
        head = self.deps.header()
        for c in range(4):
            head.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        head.setStretchLastSection(True)
        # Room between the columns, so each is easy to read (Cameron)
        self.deps.setStyleSheet("QTreeWidget::item { padding: 3px 28px 3px 6px; }"
                                "QHeaderView::section { padding: 3px 28px 3px 6px; }")
        self.deps.itemDoubleClicked.connect(lambda item, col: self._open())
        self.open_btn = QPushButton("Open")
        theme.primary(self.open_btn)
        self.open_btn.clicked.connect(self._open)
        new_btn = QPushButton("New deployment…")
        new_btn.clicked.connect(self._new)
        btns = QHBoxLayout()
        btns.addWidget(self.open_btn)
        btns.addWidget(new_btn)
        btns.addStretch()
        col = QVBoxLayout(dep_box)
        col.addWidget(QLabel("Double-click a deployment, or select it and click Open."))
        col.addWidget(self.deps)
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
        layout.addWidget(dep_box)
        layout.addStretch(1)                             # spare room below, not inside the box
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
                progress, last = "", ""
                if step in SETUP_STEPS[:-1]:
                    progress = f"Set-up unfinished (done up to '{step}')"
                else:
                    try:
                        progress = progress_status(self.project_dir, name, None,
                                                   vals.get("tagOnTime"),
                                                   vals.get("tagOffTime"))["text"]
                        progress = " | ".join(p.strip() for p in progress.split("|"))
                        stages = [st for st in where_left_off(self.project_dir, name, 0, 1e12)
                                  if st["when"] or st["who"]]
                        if stages:
                            st = stages[-1]                 # the later stage (review)
                            last = f"{st['when']}  {st['who']}  ({st['stage'].lower()})".strip()
                    except Exception:
                        progress = ""
                item = QTreeWidgetItem([name, species, progress, last])
                item.setData(0, Qt.UserRole, name)    # keep the plain folder name
                if step in SETUP_STEPS[:-1]:
                    item.setForeground(2, Qt.darkRed)
                self.deps.addTopLevelItem(item)
                found += 1
        self._fit_table()
        self.status.setText(f"{found} deployment(s) with a settings sheet in this project folder."
                            if found else "No deployments with a settings sheet were found here.")

    def _fit_table(self):
        """Makes the table just tall enough for its rows (up to 25 rows; more
        than that scroll)."""
        n = self.deps.topLevelItemCount()
        row = self.deps.sizeHintForRow(0) if n else 22
        head = self.deps.header().sizeHint().height()
        self.deps.setFixedHeight(head + row * min(max(n, 3), 25) + 2 * self.deps.frameWidth() + 4)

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
            self.open_requested.emit(self.project_dir, item.data(0, Qt.UserRole))

    # -------------------------------------------------------------------------
    def set_busy(self, busy, message=""):
        """Shows or hides the busy bar while a deployment is imported."""
        self.progress.setVisible(busy)
        self.open_btn.setEnabled(not busy)
        self.deps.setEnabled(not busy)
        self.form.setEnabled(not busy)
        self.status.setText(message)
