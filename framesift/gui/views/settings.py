"""Settings page: the three folders, language, cache, workers, purge."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from framesift import DEFAULT_DELETE_DIRNAME, DEFAULT_REVIEW_DIRNAME, __version__
from framesift.gui.i18n import tr
from framesift.gui.prefs import Prefs
from framesift.gui.ui import button, label, page


class FolderPicker(QWidget):
    changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.edit = QLineEdit(self)
        self.edit.setProperty("role", "path")
        self.edit.textChanged.connect(self.edit.setToolTip)
        self.button = button("Choose…", variant="secondary")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.edit, 1)
        layout.addWidget(self.button)
        self.button.clicked.connect(self._browse)
        self.edit.editingFinished.connect(lambda: self.changed.emit(self.edit.text()))

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, tr("Choose…"), self.edit.text() or str(Path.home())
        )
        if folder:
            self.edit.setText(folder)
            self.changed.emit(folder)

    def path(self) -> str:
        return self.edit.text().strip()

    def set_path(self, text: str) -> None:
        self.edit.setText(text)


class SettingsView(QWidget):
    open_requested = Signal(str, str, str, bool)  # source, review, delete, include_subfolders
    purge_requested = Signal()
    language_changed = Signal(str)

    def __init__(self, prefs: Prefs, parent=None):
        super().__init__(parent)
        self.prefs = prefs
        self.source = FolderPicker(self)
        self.review = FolderPicker(self)
        self.delete = FolderPicker(self)
        self.subfolders = QCheckBox(tr("Include subfolders"), self)
        self.subfolders.setChecked(True)
        self.language = QComboBox(self)
        self.language.addItem(tr("System"), "system")
        self.language.addItem("English", "en")
        self.language.addItem("Русский", "ru")
        self.cache_limit = QDoubleSpinBox(self)
        self.cache_limit.setRange(0.1, 200.0)
        self.cache_limit.setDecimals(1)
        self.cache_limit.setValue(float(prefs.get("cache_limit_gb", 2.0)))
        self.workers = QSpinBox(self)
        self.workers.setRange(0, 64)
        self.workers.setSpecialValueText(tr("Automatic workers"))
        self.workers.setValue(int(prefs.get("workers", 0)))
        self.low_priority = QCheckBox(tr("Low priority"), self)
        self.low_priority.setChecked(bool(prefs.get("low_priority", False)))
        self.open_btn = button("Open archive", variant="primary", symbol="folder")
        self.open_btn.setEnabled(False)
        self.purge_btn = button("Empty the Delete folder…", variant="danger", symbol="trash")
        self.purge_btn.setEnabled(False)
        self.recent = QComboBox(self)
        self.recent.setAccessibleName(tr("Recent"))
        self.recent.setPlaceholderText(tr("Recent"))
        self.recent.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.recent.setMinimumContentsLength(13)

        content = QWidget(self)
        content.setObjectName("scrollContent")
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 0, 8, 8)
        body.setSpacing(10)
        folders = QHBoxLayout()
        folders.addWidget(label(tr("Archive folders"), "section"), 1)
        folders.addWidget(self.recent)
        body.addLayout(folders)

        archive = QWidget(content)
        archive.setObjectName("inspector")
        archive_layout = QVBoxLayout(archive)
        archive_layout.setContentsMargins(16, 14, 16, 14)
        archive_layout.setSpacing(12)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        for key, picker in (
            ("Source folder", self.source),
            ("Review folder", self.review),
            ("Delete folder", self.delete),
        ):
            title = label(tr(key))
            title.setBuddy(picker.edit)
            picker.edit.setAccessibleName(tr(key))
            picker.button.setAccessibleName(f"{tr(key)} · {tr('Choose…')}")
            form.addRow(title, picker)
        archive_layout.addLayout(form)
        actions = QHBoxLayout()
        actions.addWidget(self.subfolders)
        actions.addStretch(1)
        actions.addWidget(self.open_btn)
        archive_layout.addLayout(actions)
        body.addWidget(archive)

        body.addSpacing(10)
        body.addWidget(label(tr("General"), "section"))
        general = QWidget(content)
        general.setObjectName("inspector")
        settings = QVBoxLayout(general)
        settings.setContentsMargins(16, 14, 16, 14)
        settings.setSpacing(12)
        for key, control in (
            ("Language", self.language),
            ("Thumbnail cache limit (GB)", self.cache_limit),
            ("Worker processes", self.workers),
        ):
            title = label(tr(key))
            title.setBuddy(control)
            row = QHBoxLayout()
            row.addWidget(title)
            row.addStretch(1)
            row.addWidget(control)
            settings.addLayout(row)
        settings.addWidget(self.low_priority, 0, Qt.AlignmentFlag.AlignLeft)
        body.addWidget(general)

        body.addSpacing(10)
        storage = QHBoxLayout()
        storage.addWidget(label(tr("Storage"), "section"), 1)
        storage.addWidget(self.purge_btn)
        body.addLayout(storage)
        body.addStretch(1)

        scroll = QScrollArea(self)
        scroll.setProperty("role", "flat")
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        layout = page(self)
        header = QHBoxLayout()
        header.addWidget(label(tr("Settings"), "title"), 1)
        header.addWidget(label(f"Framesift {__version__}", "caption"))
        self.update_btn = button("Check for updates", variant="secondary")
        header.addWidget(self.update_btn)
        layout.addLayout(header)
        layout.addWidget(scroll, 1)

        idx = self.language.findData(prefs.get("language", "system"))
        self.language.setCurrentIndex(max(idx, 0))
        self.source.changed.connect(self._source_changed)
        self.open_btn.clicked.connect(self._open)
        self.purge_btn.clicked.connect(self.purge_requested)
        self.language.currentIndexChanged.connect(self._language)
        self.cache_limit.valueChanged.connect(lambda v: prefs.set("cache_limit_gb", float(v)))
        self.workers.valueChanged.connect(lambda v: prefs.set("workers", int(v)))
        self.low_priority.toggled.connect(lambda c: prefs.set("low_priority", bool(c)))
        self.recent.activated.connect(self._select_recent)
        self.reload_recent()

    def reload_recent(self) -> None:
        self.recent.clear()
        recent = self.prefs.get("recent", [])
        self.recent.setVisible(bool(recent))
        for source in recent:
            self.recent.addItem(source)
        self.recent.setCurrentIndex(-1)

    def _select_recent(self, index: int) -> None:
        self.set_source(self.recent.itemText(index))
        self.recent.setCurrentIndex(-1)

    def set_source(self, source: str) -> None:
        self.source.set_path(source)
        self._source_changed(source)

    def _source_changed(self, source: str) -> None:
        saved = self.prefs.source_settings(source)
        if source:
            self.review.set_path(saved.get("review") or str(Path(source) / DEFAULT_REVIEW_DIRNAME))
            self.delete.set_path(saved.get("delete") or str(Path(source) / DEFAULT_DELETE_DIRNAME))
            self.subfolders.setChecked(bool(saved.get("include_subfolders", True)))
        self.open_btn.setEnabled(bool(source))

    def _open(self) -> None:
        if not self.source.path():
            return
        self.open_requested.emit(
            self.source.path(), self.review.path(), self.delete.path(), self.subfolders.isChecked()
        )

    def _language(self, _index: int) -> None:
        code = self.language.currentData()
        self.prefs.set("language", code)
        self.language_changed.emit(code)
