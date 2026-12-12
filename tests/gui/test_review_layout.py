"""Interaction checks for the media toolbar, inspector and comparison filmstrip."""

from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import Qt

from framesift.gui.main_window import MainWindow
from framesift.gui.prefs import Prefs

pytestmark = pytest.mark.gui


@pytest.fixture
def gallery(qtbot, tmp_path: Path):
    root = tmp_path / "Pictures"
    root.mkdir()
    image = Image.new("RGB", (880, 660), "teal")
    image.save(root / ("a" * 100 + ".jpg"))
    image.save(root / "b.jpg")
    prefs = Prefs(tmp_path / "prefs.json")
    prefs.set("workers", 1)
    window = MainWindow(prefs, cache_dir=tmp_path / "thumbs")
    qtbot.addWidget(window)
    window.resize(870, 580)
    window.show()
    try:
        with qtbot.waitSignal(window.gws.job_finished, timeout=10000):
            window.open_source(str(root))
        qtbot.waitUntil(lambda: window.browser.open_btn.isEnabled())
        yield window
    finally:
        window.gws.shutdown()


def test_inspector_wraps_long_names_and_retains_shortcuts(qtbot, gallery) -> None:
    browser = gallery.browser
    name = "a" * 100 + ".jpg"
    browser.search.setText("aaaaa")
    qtbot.waitUntil(lambda: browser.model.rowCount() == 1 and browser.open_btn.isEnabled())
    browser.open_btn.click()
    view = gallery.review
    qtbot.waitUntil(lambda: view.current_id in view.images)
    view.buttons["info"].click()
    value = view.info.labels["Name"]
    qtbot.waitUntil(lambda: value.height() > value.fontMetrics().height())
    assert view.title.text() == value.toPlainText() == name
    assert view.info.horizontalScrollBar().maximum() == 0
    assert view.title.geometry().right() < view.buttons["zoom"].geometry().left()
    view.buttons["zoom"].click()
    assert not view.image_view.fit_mode
    qtbot.keyClick(view, Qt.Key.Key_Z)
    assert view.image_view.fit_mode and not view.buttons["zoom"].isChecked()
    view.buttons["skip"].click()
    assert view.empty.isVisible() and not view.stack.isVisible()
    view.empty.action.click()
    assert gallery.pages.currentWidget() is browser


def test_compare_preview_and_decision_are_independent(qtbot, gallery) -> None:
    with qtbot.waitSignal(gallery.gws.job_finished, timeout=30000):
        gallery.gws.classify(gallery.gws.ws.config())
    gallery.show_page("groups")
    view = gallery.groups
    qtbot.waitUntil(lambda: len(view.members) == 2 and view.buttons["mark"].isEnabled())
    assert view.buttons["mark"].isChecked()
    qtbot.keyClick(view, Qt.Key.Key_Z)
    assert not view.image_view.fit_mode and view.buttons["zoom"].isChecked()
    qtbot.keyClick(view, Qt.Key.Key_Right)
    assert not view.buttons["mark"].isChecked()
    assert view.strip.item(0).data(Qt.ItemDataRole.UserRole)
    assert not view.strip.item(1).data(Qt.ItemDataRole.UserRole)
    view.buttons["mark"].click()
    assert view.strip.item(1).data(Qt.ItemDataRole.UserRole)
    assert len(view.marked) == 2 and view.strip.currentRow() == 1
    view.buttons["skip"].click()
    assert view.empty.isVisible() and not view.canvas.isVisible()
    view.empty.action.click()
    assert gallery.pages.currentWidget() is gallery.auto
