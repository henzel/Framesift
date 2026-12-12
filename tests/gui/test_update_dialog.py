"""User-initiated checks, confirmation and orderly archive shutdown."""

from threading import Event, get_ident

import pytest
from PySide6.QtCore import Qt

from framesift import __version__
from framesift.gui import update_install, updates
from framesift.gui.main_window import MainWindow
from framesift.gui.prefs import Prefs

pytestmark = pytest.mark.gui

RELEASE = updates.Release("1.2.3", "Framesift-1.2.3-macos-arm64.dmg", 450000, "a" * 64)


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("FRAMESIFT_LANG", "ru")
    prefs = Prefs(tmp_path / "settings.json")
    win = MainWindow(prefs, tmp_path / "cache")
    qtbot.addWidget(win)
    win.resize(870, 580)
    win.show()
    yield win
    win.gws.shutdown()


def test_explicit_check_and_no_update(qtbot, window, monkeypatch):
    main_thread = get_ident()
    calls = []
    waiting = Event()

    def check(**kwargs):
        calls.append(get_ident())
        assert waiting.wait(5)
        return None

    monkeypatch.setattr(updates, "check_update", check)
    window.browser.welcome.settings.click()
    assert window.settings.isVisible() and not window.gws.is_open
    assert window.settings.update_btn.text() == "Проверить обновления"
    assert not calls
    dialog = window.updates
    try:
        qtbot.mouseClick(window.settings.update_btn, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(lambda: len(calls) == 1)
        assert dialog.isVisible() and dialog.progress.isVisible()
        window.update_action.trigger()
        assert calls[0] != main_thread
    finally:
        waiting.set()
    qtbot.waitUntil(lambda: dialog.job is None)
    assert len(calls) == 1 and not dialog.action.isVisible()
    assert __version__ in dialog.detail.text()
    assert dialog.title.text() == "У вас последняя версия Framesift"
    dialog.cancel.click()
    assert not dialog.isVisible()


@pytest.fixture
def available(window, tmp_path, monkeypatch):
    target = tmp_path / "Framesift.app"
    target.mkdir()
    monkeypatch.setattr(updates, "check_update", lambda **kwargs: RELEASE)
    monkeypatch.setattr(update_install, "installation_path", lambda: target)
    return target


def offer(qtbot, window):
    dialog = window.updates
    window.update_action.trigger()
    qtbot.waitUntil(lambda: dialog.action.isVisible())
    assert RELEASE.version in dialog.title.text()
    assert dialog.cancel.text() == "Позже"
    return dialog


def test_later_and_busy_archive_prevent_download(qtbot, window, available, monkeypatch):
    calls = []
    monkeypatch.setattr(update_install, "prepare", lambda *a, **k: calls.append(a))
    dialog = offer(qtbot, window)
    assert dialog.action.text() == "Обновить и перезапустить"
    dialog.cancel.click()
    assert window.isVisible() and not dialog.isVisible()
    dialog = offer(qtbot, window)
    monkeypatch.setattr(window.gws, "wait_actions", lambda ms: False)
    dialog.action.click()
    assert "архивом" in dialog.title.text()
    assert not calls and not dialog.pending
    dialog.cancel.click()


def test_unbundled_installation_only_offers_release_page(qtbot, window, monkeypatch):
    monkeypatch.setattr(updates, "check_update", lambda **kwargs: RELEASE)
    dialog = offer(qtbot, window)
    assert dialog.action.text() == "Открыть страницу релизов"
    assert dialog.target is None
    dialog.cancel.click()


def test_cancel_download(qtbot, window, available, monkeypatch):
    def prepare(release, target, progress, control):
        progress({"received": 125, "total": 500})
        assert control.cancel.wait(5)
        control.check()

    monkeypatch.setattr(update_install, "prepare", prepare)
    dialog = offer(qtbot, window)
    dialog.action.click()
    qtbot.waitUntil(lambda: dialog.progress.value() == 125)
    dialog.cancel.click()
    qtbot.waitUntil(lambda: not dialog.isVisible())
    assert window.isVisible() and not dialog.pending


def test_offline_error_allows_retry(qtbot, window, monkeypatch):
    def offline(**kwargs):
        raise OSError("test offline")

    monkeypatch.setattr(updates, "check_update", offline)
    window.update_action.trigger()
    dialog = window.updates
    qtbot.waitUntil(lambda: dialog.job is None)
    assert dialog.title.text() == "Не удалось проверить обновления"
    dialog.cancel.click()
    monkeypatch.setattr(updates, "check_update", lambda **kwargs: None)
    window.update_action.trigger()
    qtbot.waitUntil(lambda: dialog.job is None)
    assert __version__ in dialog.detail.text()
    dialog.cancel.click()


def test_accept_waits_for_archive_shutdown(qtbot, window, available, tmp_path, monkeypatch):
    source = tmp_path / "photos"
    source.mkdir()
    with qtbot.waitSignal(window.gws.job_finished):
        assert window.open_source(str(source))
    qtbot.waitUntil(lambda: not window.gws.busy)
    before = window.prefs.path.read_bytes()
    staged = tmp_path / ".framesift-update-test" / "Framesift.app"
    staged.mkdir(parents=True)
    ready = update_install.PreparedUpdate(available, staged, available.stat())
    calls = []

    def prepare(release, target, **kwargs):
        calls.append((release, target, get_ident()))
        return ready

    monkeypatch.setattr(update_install, "prepare", prepare)
    dialog = offer(qtbot, window)
    assert not calls
    dialog.action.click()
    qtbot.waitUntil(lambda: not window.isVisible())
    assert not window.gws.is_open and not window.gws.opening
    assert dialog.pending is ready
    assert len(calls) == 1 and calls[0][:2] == (RELEASE, available)
    assert calls[0][2] != get_ident()
    assert window.prefs.path.read_bytes() == before
