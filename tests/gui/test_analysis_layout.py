"""Analysis and Settings controls at compact desktop widths."""

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea

from framesift.engine.plan import CategoryReport, Example
from framesift.gui.i18n import tr
from framesift.gui.models.tree import human_bytes
from framesift.gui.prefs import Prefs
from framesift.gui.views.auto import AutoView
from framesift.gui.views.settings import SettingsView
from framesift.gui.workspace import GuiWorkspace

pytestmark = pytest.mark.gui


def test_recent_uses_saved_folders_before_opening(qtbot, tmp_path: Path) -> None:
    source = str(tmp_path / ("Снимки-" * 20))
    review, delete = str(tmp_path / "Review"), str(tmp_path / "Delete")
    prefs = Prefs(tmp_path / "prefs.json")
    prefs.set_source_settings(source, review=review, delete=delete, include_subfolders=False)
    settings = SettingsView(prefs)
    qtbot.addWidget(settings)
    settings.resize(640, 580)
    settings.show()
    with qtbot.assertNotEmitted(settings.open_requested):
        qtbot.keyClick(settings.recent, Qt.Key.Key_Down)
    assert settings.source.path() == source
    assert settings.source.edit.toolTip() == source
    assert settings.findChild(QScrollArea).horizontalScrollBar().maximum() == 0
    with qtbot.waitSignal(settings.open_requested) as emitted:
        settings.open_btn.click()
    assert emitted.args == [source, review, delete, False]


def test_analysis_reflows_wide_controls_and_previews(qtbot, tmp_path: Path) -> None:
    workspace = GuiWorkspace(Prefs(tmp_path / "prefs.json"), tmp_path / "cache")
    view = AutoView(workspace)
    qtbot.addWidget(view)
    try:
        # Exercise wide font metrics deterministically, even on a compact system font.
        card = view.cards["no_camera_media"]
        card.enabled_box.setMinimumWidth(310)
        card.size_label.setMinimumWidth(76)
        view.move_aae.setMinimumWidth(450)
        report = CategoryReport(card.category, "Media", "low", True, count=12, bytes=12345)
        report.examples = [Example(i, i, f"{i}.jpg", 1024, "example") for i in range(12)]
        card.set_report(report)
        view.results.show()
        view.options.show()
        view.resize(640, 580)
        view.show()
        qtbot.waitUntil(lambda: card._labels[3].y() > card._labels[0].geometry().bottom())
        assert view.report.horizontalScrollBar().maximum() == 0
        assert all(card.examples.rect().contains(image.geometry()) for image in card._labels)
        view.resize(1080, 580)
        qtbot.waitUntil(lambda: card._labels[5].y() == card._labels[0].y())
        assert all(card.examples.rect().contains(image.geometry()) for image in card._labels)
    finally:
        workspace.shutdown()


def test_analysis_options_and_selection_summary(qtbot, tmp_path: Path, fresh) -> None:
    prefs = Prefs(tmp_path / "prefs.json")
    prefs.set("workers", 1)
    workspace = GuiWorkspace(prefs, tmp_path / "cache")
    view = AutoView(workspace)
    qtbot.addWidget(view)
    view.resize(640, 580)
    view.show()
    try:
        with qtbot.waitSignal(workspace.opened, timeout=10000):
            workspace.open_source(fresh[0])
        with qtbot.waitSignal(workspace.job_finished, timeout=60000):
            workspace.scan()
        view.activate()
        qtbot.waitUntil(view.run_btn.isEnabled)
        assert not view.apply_btn.isVisible()
        view.run_btn.click()
        qtbot.waitUntil(view.apply_btn.isEnabled, timeout=120000)
        scroll = view.report.verticalScrollBar()
        qtbot.waitUntil(lambda: scroll.maximum() > 0)
        scroll.setValue(scroll.maximum())
        view.options_btn.click()
        assert view.options.isVisible() and scroll.value() == 0
        assert view.report.horizontalScrollBar().maximum() == 0, (
            view.report.viewport().width(),
            view.results.minimumSizeHint().width(),
            view.options.minimumSizeHint().width(),
        )
        view.options_btn.click()
        for key, card in view.cards.items():
            card.enabled_box.setChecked(key == "screenshots")
        assert not view.apply_btn.isEnabled()
        assert not view.selected_label.text()
        qtbot.waitUntil(view.apply_btn.isEnabled)
        screenshots = view.plan.category("screenshots")
        assert tr("{n} selected", n=screenshots.count) in view.selected_label.text()
        assert human_bytes(screenshots.bytes) in view.selected_label.text()
    finally:
        workspace.shutdown()
