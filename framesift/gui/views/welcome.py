"""Start screen. All entry points use the same validated archive opener."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMimeData, QSize, Qt, Signal
from PySide6.QtGui import QColor, QDragEnterEvent, QDragLeaveEvent, QDropEvent, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from framesift.gui.i18n import tr
from framesift.gui.ui import button, elided_label, icon, label, page


class RecentArchive(QPushButton):
    def __init__(self):
        super().__init__()
        self.setProperty("variant", "quiet")
        self.setFixedHeight(36)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(11, 0, 11, 0)
        mark = QLabel()
        mark.setPixmap(icon("folder", QColor("#3289e7")).pixmap(QSize(18, 18), 2))
        self.name = elided_label()
        self.parent_path = elided_label("", "caption")
        self.parent_path.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(mark)
        layout.addWidget(self.name, 2)
        layout.addWidget(self.parent_path, 3)
        for child in (mark, self.name, self.parent_path):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_path(self, folder: str) -> None:
        self.folder = folder
        path = Path(folder)
        name = path.name or folder
        self.setToolTip(folder)
        self.setAccessibleName(tr("Open {folder}", folder=name))
        self.setAccessibleDescription(folder)
        self.name.setText(name)
        self.parent_path.setText(str(path.parent))


class WelcomeView(QWidget):
    choose_folder = Signal()
    open_folder = Signal(str)
    settings_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("welcome")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAcceptDrops(True)
        layout = page(self)
        layout.setSpacing(0)
        self.settings = button("Settings", variant="quiet", symbol="settings")
        self.settings.clicked.connect(self.settings_requested)
        layout.addWidget(self.settings, 0, Qt.AlignmentFlag.AlignRight)
        layout.addStretch(3)

        art = QLabel(self)
        pixmap = QPixmap(str(Path(__file__).parents[1] / "resources" / "welcome.png"))
        pixmap = pixmap.scaled(
            QSize(640, 310),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        pixmap.setDevicePixelRatio(2)
        art.setPixmap(pixmap)
        layout.addWidget(art, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(14)
        self.title = label(tr("Open a photo archive"), "hero")
        layout.addWidget(self.title, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(8)
        detail = label(
            tr("Drop a folder here to sort photos and videos and find duplicates."),
            "context",
            wrap=True,
        )
        detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        detail.setFixedWidth(360)
        detail.setMinimumHeight(detail.heightForWidth(detail.width()))
        self.detail = detail
        layout.addWidget(detail, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(20)
        self.choose = button("Choose Folder…", variant="primary", symbol="folder")
        self.choose.setObjectName("chooseArchive")
        self.choose.clicked.connect(self.choose_folder)
        layout.addWidget(self.choose, 0, Qt.AlignmentFlag.AlignHCenter)

        self.recent = QWidget(self)
        self.recent.setFixedWidth(412)
        recent_layout = QVBoxLayout(self.recent)
        recent_layout.setContentsMargins(0, 24, 0, 0)
        recent_layout.setSpacing(2)
        heading = label(tr("Recent"), "folderSection")
        heading.setContentsMargins(11, 0, 0, 3)
        recent_layout.addWidget(heading)
        self.rows = [RecentArchive() for _ in range(3)]
        for row in self.rows:
            row.clicked.connect(lambda _checked, item=row: self.open_folder.emit(item.folder))
            recent_layout.addWidget(row)
        layout.addWidget(self.recent, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(4)

    def update_archives(self, paths: list[str], opening: bool) -> None:
        self.choose.setEnabled(not opening)
        self.recent.setVisible(bool(paths))
        self.recent.setEnabled(not opening)
        self.setAcceptDrops(not opening)
        for i, row in enumerate(self.rows):
            row.setVisible(i < len(paths))
            if i < len(paths):
                row.set_path(paths[i])

    @staticmethod
    def _folder(data: QMimeData) -> str:
        urls = data.urls()
        if len(urls) != 1 or not urls[0].isLocalFile():
            return ""
        path = urls[0].toLocalFile()
        return path if path and Path(path).is_dir() else ""

    def _highlight(self, active: bool) -> None:
        self.title.setText(tr("Drop to open" if active else "Open a photo archive"))
        self.setProperty("dragging", active)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if (
            self.acceptDrops()
            and event.possibleActions() & Qt.DropAction.CopyAction
            and self._folder(event.mimeData())
        ):
            self._highlight(True)
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._highlight(False)
        event.accept()

    def dropEvent(self, event: QDropEvent) -> None:
        self._highlight(False)
        folder = self._folder(event.mimeData())
        if self.acceptDrops() and event.possibleActions() & Qt.DropAction.CopyAction and folder:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self.open_folder.emit(folder)
