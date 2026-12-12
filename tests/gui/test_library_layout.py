"""Public controls on the start screen and in the Library."""

from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl, qVersion
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QApplication

from framesift.gui.main_window import MainWindow
from framesift.gui.prefs import Prefs

pytestmark = pytest.mark.gui


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    root = tmp_path / ("Семейный архив " * 5).strip()
    root.mkdir()
    for i in range(24):
        Image.new("RGB", (96, 64), "teal").save(root / f"photo-{i}.jpg")
    return root


@pytest.fixture
def window(qtbot, tmp_path: Path, archive: Path, monkeypatch):
    monkeypatch.setenv("FRAMESIFT_LANG", "ru")
    prefs = Prefs(tmp_path / "settings.json")
    prefs.set("recent", [str(tmp_path / "Other"), str(archive), str(tmp_path / "Places")])
    win = MainWindow(prefs, cache_dir=tmp_path / "thumbs")
    qtbot.addWidget(win)
    win.resize(870, 580)
    win.show()
    try:
        yield win
    finally:
        win.gws.shutdown()


def test_recent_and_navigation(qtbot, window, archive) -> None:
    start = window.browser.welcome
    assert start.isVisible() and not window.sidebar.isVisible()
    assert start.detail.height() >= start.detail.heightForWidth(start.detail.width())
    assert start.rows[1].name.text() == archive.name
    assert start.rows[1].name.toolTip() == archive.name
    start.settings.click()
    assert window.settings.isVisible() and window.sidebar.isVisible()
    window.nav_buttons["browser"].click()
    assert start.isVisible() and not window.sidebar.isVisible()
    with qtbot.waitSignal(window.gws.opened, timeout=10000):
        qtbot.mouseClick(start.rows[1], Qt.MouseButton.LeftButton)
    assert window.gws.roots.source.resolve() == archive.resolve()
    assert window.sidebar.isVisible()
    window.browser.toggle_sidebar.click()
    assert not window.sidebar.isVisible()
    window.browser.toggle_sidebar.click()
    assert window.sidebar.isVisible()


def test_drop_one_directory_only(qtbot, window, archive) -> None:
    start = window.browser.welcome
    data = QMimeData()
    args = (
        QPointF(40, 40)
        if tuple(map(int, qVersion().split(".")[:2])) >= (6, 12)
        else QPoint(40, 40),
        Qt.DropAction.CopyAction,
        data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    for paths in [[archive / "photo-0.jpg"], [archive, archive.parent]]:
        data.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        enter = QDragEnterEvent(*args)
        QApplication.sendEvent(start, enter)
        assert not enter.isAccepted()
    data.setUrls([QUrl.fromLocalFile(str(archive))])
    enter = QDragEnterEvent(*args)
    QApplication.sendEvent(start, enter)
    assert enter.isAccepted() and start.property("dragging")
    with qtbot.waitSignal(window.gws.job_finished, timeout=10000):
        drop = QDropEvent(*args)
        QApplication.sendEvent(start, drop)
    assert drop.isAccepted() and not start.property("dragging")
    qtbot.waitUntil(lambda: window.browser.model.rowCount() == 24)
    assert len(list(archive.glob("*.jpg"))) == 24


def test_zoom_selection_and_filter_recovery(qtbot, window, archive) -> None:
    browser = window.browser
    with qtbot.waitSignal(window.gws.job_finished, timeout=10000):
        window.open_saved(str(archive))
    qtbot.waitUntil(lambda: browser.model.rowCount() == 24 and not browser.model.loading)
    grid = browser.list
    qtbot.waitUntil(lambda: grid.visualRect(browser.model.index(0)).isValid())
    width = grid.gridSize().width()
    columns = (grid.viewport().width() - 1) // width
    assert grid.visualRect(browser.model.index(columns - 1)).top() == 0
    assert columns >= 3
    assert not browser.keep_btn.isVisible()
    qtbot.mouseClick(
        grid.viewport(),
        Qt.MouseButton.LeftButton,
        pos=grid.visualRect(browser.model.index(1)).center(),
    )
    assert browser.keep_btn.isVisible() and browser.delete_btn.isEnabled()
    selected = browser.selected_ids()
    browser.larger.click()
    qtbot.waitUntil(lambda: grid.gridSize().width() > width)
    assert browser.selected_ids() == selected
    assert window.prefs.get("thumbnail_width") == grid.target_width
    browser.smaller.click()
    assert grid.gridSize().width() == width
    browser.filter_box.group.button(2).click()
    qtbot.waitUntil(browser.reset.isVisible)
    assert not browser.open_btn.isEnabled() and not browser.delete_btn.isVisible()
    browser.search.setText("unmatched")
    browser.show_reviewed.setChecked(False)
    qtbot.waitUntil(browser.reset.isVisible)
    browser.reset.click()
    qtbot.waitUntil(lambda: browser.model.rowCount() == 24 and not browser.model.loading)
    assert not browser.search.text() and browser.show_reviewed.isChecked()
    assert browser.filter_box.currentData() == "all"
