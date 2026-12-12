"""A single, cancellable dialog for a user-initiated desktop update."""

from __future__ import annotations

import os
from collections.abc import Callable
from functools import partial
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QProgressBar, QWidget

from framesift import __version__
from framesift.gui import update_install, updates
from framesift.gui.i18n import tr
from framesift.gui.models.tree import human_bytes
from framesift.gui.ui import button, label, page
from framesift.gui.workers import JobThread
from framesift.gui.workspace import GuiWorkspace


class UpdateDialog(QDialog):
    def __init__(self, gws: GuiWorkspace, parent: QWidget):
        super().__init__(parent)
        self.gws = gws
        self.job: JobThread | None = None
        self.pending: update_install.PreparedUpdate | None = None
        self.release: updates.Release | None = None
        self.target: Path | None = None
        self.setWindowTitle(tr("Software update"))
        self.setMinimumWidth(420)
        self.title = label("", "section", wrap=True)
        self.detail = label("", "context", wrap=True)
        self.progress = QProgressBar(self)
        self.cancel = button("Cancel", variant="secondary")
        self.action = button("Update and restart", variant="primary")
        self.cancel.clicked.connect(self.reject)
        self.action.clicked.connect(self._confirm)
        layout = page(self)
        layout.addWidget(self.title)
        layout.addWidget(self.detail)
        layout.addWidget(self.progress)
        controls = QHBoxLayout()
        controls.addStretch(1)
        controls.addWidget(self.cancel)
        controls.addWidget(self.action)
        layout.addLayout(controls)

    def check(self) -> None:
        if self.job or self.isVisible() or self.pending:
            return
        self.release = self.target = None
        self._start(updates.check_update, tr("Checking for updates…"))
        self.open()

    def _start(self, fn: Callable, title: str) -> None:
        self.title.setText(title)
        self.detail.setText(tr("Installed version: {version}", version=__version__))
        self.action.hide()
        self.cancel.setText(tr("Cancel"))
        self.progress.setRange(0, 0)
        self.progress.show()
        self.job = JobThread(fn, self.gws.dispatcher, parent=self)
        self.job.progress.connect(self._progress)
        self.job.finished_ok.connect(self._finished)
        self.job.failed.connect(self._failed)
        self.job.finished.connect(self.job.deleteLater)
        self.job.start()

    def _progress(self, data: dict) -> None:
        if not self.job or self.job.control.cancel.is_set():
            return
        if data.get("stage") == "verify":
            self.title.setText(tr("Testing the new version…"))
            self.progress.setRange(0, 0)
            return
        received, total = data["received"], data["total"]
        self.progress.setRange(0, total)
        self.progress.setValue(received)
        self.detail.setText(f"{human_bytes(received)} / {human_bytes(total)}")

    def reject(self) -> None:
        if self.job:
            self.job.control.cancel.set()
            self.title.setText(tr("Cancelling…"))
            self.cancel.setEnabled(False)
            return
        super().reject()

    def _message(self, title: str, detail: str) -> None:
        self.title.setText(title)
        self.detail.setText(detail)
        self.progress.hide()
        self.cancel.setText(tr("Close"))
        self.action.hide()
        self.adjustSize()

    def _busy(self) -> bool:
        if self.gws.opening or self.gws.busy or not self.gws.wait_actions(0):
            self._message(
                tr("The archive is busy"),
                tr("Wait for the current operation to finish, then check again."),
            )
            return True
        return False

    def _finished(self, result: updates.Release | update_install.PreparedUpdate | None) -> None:
        job, self.job = self.job, None
        self.cancel.setEnabled(True)
        if job.control.cancel.is_set():
            if isinstance(result, update_install.PreparedUpdate):
                result.discard()
            self.reject()
        elif isinstance(result, update_install.PreparedUpdate):
            if self._busy():
                result.discard()
            else:
                self.pending = result
                self.accept()
        elif result is None:
            self._message(
                tr("Framesift is up to date"),
                tr("Installed version: {version}", version=__version__),
            )
        else:
            self._offer(result)

    def _offer(self, release: updates.Release) -> None:
        self.release = release
        title = tr("Framesift {version} is available", version=release.version)
        try:
            self.target = update_install.installation_path()
        except (OSError, ValueError, updates.InvalidRelease):
            self.target = None
        if self.target is None or not os.access(self.target.parent, os.W_OK):
            self.target = None
            self._message(
                title, tr("Automatic installation requires a writable desktop installation.")
            )
            self.action.setText(tr("Open releases"))
        else:
            self._message(
                title,
                tr(
                    "Framesift will download {size}, close version {version} and restart. Your archives and settings will be kept.",
                    version=__version__,
                    size=human_bytes(release.size),
                ),
            )
            self.action.setText(tr("Update and restart"))
        self.cancel.setText(tr("Later"))
        self.action.show()
        self.adjustSize()

    def _confirm(self) -> None:
        if not self.release or self.job:
            return
        if self.target is None:
            QDesktopServices.openUrl(QUrl(updates.RELEASES))
            self.reject()
        elif not self._busy():
            self._start(
                partial(update_install.prepare, self.release, self.target),
                tr("Downloading update…"),
            )

    def _failed(self, error: str) -> None:
        if self.job.control.cancel.is_set():
            self._finished(None)
            return
        self.job = None
        if error.startswith("InvalidRelease:"):
            detail = tr(
                "The update could not be verified for this computer. Nothing was installed."
            )
        elif self.release:
            detail = tr(
                "Check your connection, available disk space and folder permissions. Nothing was installed."
            )
        else:
            detail = tr("Could not reach GitHub. Check your connection and try again later.")
        self._message(
            tr("Could not prepare the update" if self.release else "Could not check for updates"),
            detail,
        )
