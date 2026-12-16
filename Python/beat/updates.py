# =============================================================================
# beat/updates.py: "Check for updates" (the version button, top right)
# =============================================================================
# Asks GitHub for BEAT's newest published release and compares its version
# with this one. Then one popup:
#   - up to date;
#   - a newer version: "Open download page" opens THAT release's page in your
#     web browser (the zips are under Assets there);
#   - GitHub could not be reached (e.g. no internet in the field).
# BEAT only goes online when the button is clicked, sends nothing about you
# or your data, and never downloads or installs anything itself.
# =============================================================================

import json
import re
import sys

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QMessageBox

from beat import __version__

REPO = "cameronnemeth/BEAT-Biologging-ECG-Analysis-Tool"
LATEST_URL = f"https://api.github.com/repos/{REPO}/releases/latest"    # answers in JSON
RELEASES_PAGE = f"https://github.com/{REPO}/releases"                  # for people
TIMEOUT_MS = 10000           # give up after 10 s without an answer


def version_numbers(text):
    """'v6.1.0' or '6.1.0' -> (6, 1, 0), so 6.10.0 counts as newer than
    6.9.0. None if it does not look like a version."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", str(text).strip())
    return tuple(int(n or 0) for n in m.groups()) if m else None


def read_release(answer):
    """GitHub's answer (JSON) -> (tag, e.g. 'v6.1.0'; is the app for this kind
    of computer there yet?). Raises ValueError if it is not a release."""
    release = json.loads(bytes(answer).decode("utf-8"))
    tag = release.get("tag_name") if isinstance(release, dict) else None
    if version_numbers(tag) is None:
        raise ValueError("no version in the answer")
    # GitHub builds the zips in the ~5 minutes after a release is published
    word = "-Mac-" if sys.platform == "darwin" else "-Windows"
    ready = any(word in str(a.get("name", "")) for a in release.get("assets") or [])
    return tag, ready


class UpdateChecker(QObject):
    """Does one check at a time, in the background (the window never freezes)."""
    finished = Signal()                     # the answer is in (or it failed)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.net = QNetworkAccessManager(self)
        self.reply = None

    def check(self):
        if self.reply is not None:          # already checking
            return
        request = QNetworkRequest(QUrl(LATEST_URL))
        request.setRawHeader(b"User-Agent", b"BEAT")              # GitHub requires a name
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setTransferTimeout(TIMEOUT_MS)
        self.reply = self.net.get(request)
        self.reply.finished.connect(self._answered)

    def _answered(self):
        reply, self.reply = self.reply, None
        ok = reply.error() == QNetworkReply.NetworkError.NoError
        answer = reply.readAll().data()
        reply.deleteLater()
        self.finished.emit()
        try:
            if not ok:
                raise ValueError("no answer")
            tag, ready = read_release(answer)
        except ValueError:                  # (also: an answer that is not JSON)
            self._popup("Could not check for updates",
                        "BEAT could not reach GitHub. Check your internet connection and try "
                        f"again.\n\nYou have version {__version__}. BEAT works normally offline.",
                        "Open releases page", RELEASES_PAGE)
            return
        if version_numbers(tag) <= version_numbers(__version__):
            self._popup("BEAT is up to date", f"You have the newest version ({__version__}).")
            return
        text = f"BEAT {tag.lstrip('v')} is available. You have version {__version__}."
        if ready:
            text += ("\n\nThe download page opens in your web browser: the downloads are under "
                     "Assets. Save your work and close BEAT before replacing it. Your data and "
                     "preferences are not touched by an update.")
        else:
            text += ("\n\nIts download for this computer is not there yet (it takes a few "
                     "minutes after a release). Try again a little later.")
        self._popup("A new version is available", text, "Open download page",
                    f"{RELEASES_PAGE}/tag/{tag}")

    def _popup(self, title, text, open_label=None, url=None):
        box = QMessageBox(QMessageBox.Information, title, text, parent=self.window)
        go = box.addButton(open_label, QMessageBox.AcceptRole) if url else None
        close = box.addButton("Close", QMessageBox.RejectRole)
        box.setEscapeButton(close)
        box.exec()
        if go is not None and box.clickedButton() is go:
            QDesktopServices.openUrl(QUrl(url))
