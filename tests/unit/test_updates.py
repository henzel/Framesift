"""Exercise the release contract, private staging and rollback without network access."""

import hashlib
import io
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from framesift.engine.jobs import Cancelled, JobControl
from framesift.gui import update_install, updates
from framesift.gui.updates import InvalidRelease, Release

PAYLOAD = b"Framesift test download"
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()


def metadata() -> dict:
    return {
        "tag_name": "v0.10.0",
        "draft": False,
        "prerelease": False,
        "assets": [
            {
                "name": f"Framesift-0.10.0-{suffix}",
                "browser_download_url": "https://unrelated.invalid/download",
                "size": len(PAYLOAD),
                "state": "uploaded",
                "digest": "sha256:" + DIGEST,
            }
            for suffix in (
                "macos-arm64.dmg",
                "macos-x86_64.dmg",
                "linux-x86_64.AppImage",
                "windows-x64.zip",
            )
        ],
    }


@pytest.mark.parametrize(
    ("system", "machine", "suffix"),
    [
        ("darwin", "arm64", "macos-arm64.dmg"),
        ("darwin", "x86_64", "macos-x86_64.dmg"),
        ("win32", "AMD64", "windows-x64.zip"),
        ("linux", "x86_64", "linux-x86_64.AppImage"),
    ],
)
def test_matching_release(system, machine, suffix):
    assert updates.package_suffix(system, machine) == suffix
    release = updates.newer_release(metadata(), "0.9.9", suffix)
    assert release == Release("0.10.0", f"Framesift-0.10.0-{suffix}", len(PAYLOAD), DIGEST)
    assert (
        release.url
        == f"https://github.com/henzel/Framesift/releases/download/v0.10.0/Framesift-0.10.0-{suffix}"
    )
    assert updates.newer_release(metadata(), "0.10.0", suffix) is None
    assert updates.newer_release(metadata(), "1.0.0", suffix) is None


@pytest.mark.parametrize(
    "changes",
    [
        {"draft": True},
        {"prerelease": True},
        {"tag_name": "v1.0.0-rc1"},
        {"tag_name": "v1.2.3/../other"},
        {"assets": []},
        {"assets": None},
    ],
)
def test_incomplete_or_unstable_release(changes):
    with pytest.raises(InvalidRelease):
        updates.newer_release(metadata() | changes, "0.3.0", "macos-arm64.dmg")


@pytest.mark.parametrize(
    "changes",
    [
        {"size": 0},
        {"size": 2**40},
        {"digest": None},
        {"digest": "sha256:abcd"},
        {"state": "open"},
    ],
)
def test_invalid_asset(changes):
    data = metadata()
    data["assets"][0].update(changes)
    with pytest.raises(InvalidRelease):
        updates.newer_release(data, "0.3.0", "macos-arm64.dmg")


@pytest.mark.parametrize(
    "url", ["http://github.com/file", "file:///tmp/file", "https://github.com.example.com/"]
)
def test_deny_untrusted_redirect(url):
    with pytest.raises(InvalidRelease):
        updates._GitHubRedirect().redirect_request(None, None, 302, "", None, url)


@pytest.mark.parametrize("payload", [PAYLOAD[:-1], PAYLOAD + b"x", PAYLOAD.upper()])
def test_bad_download_never_reaches_installer(tmp_path, monkeypatch, payload):
    release = updates.newer_release(metadata(), "0.3.0", "macos-arm64.dmg")
    target = tmp_path / "existing"
    target.write_bytes(b"old")
    monkeypatch.setattr(updates, "_open", lambda url: io.BytesIO(payload))
    with pytest.raises(InvalidRelease):
        update_install.prepare(release, target, progress=lambda d: None, control=JobControl())
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"old"


def test_download_progress_and_cancel(tmp_path, monkeypatch):
    release = updates.newer_release(metadata(), "0.3.0", "macos-arm64.dmg")
    monkeypatch.setattr(updates, "_open", lambda url: io.BytesIO(PAYLOAD))
    control = JobControl()
    progress = []
    updates.download(release, tmp_path / "package", progress.append, control)
    assert (tmp_path / "package").read_bytes() == PAYLOAD
    assert progress == [{"received": len(PAYLOAD), "total": len(PAYLOAD)}]
    with pytest.raises(Cancelled):
        updates.download(release, tmp_path / "other", lambda d: control.cancel.set(), control)


def test_source_has_no_install_target():
    assert update_install.installation_path() is None
    assert updates.package_suffix("linux", "aarch64") is None


def test_appimage_requires_both_magic_values(tmp_path):
    image = tmp_path / "Framesift.AppImage"
    image.write_bytes(b"\x7fELF\x02\x01\x01\x00AI\x02")
    assert update_install._appimage(image)
    image.write_bytes(b"\x7fELF\x02\x01\x01\x00bad")
    assert not update_install._appimage(image)


def test_smoke_test_rejects_mismatched_cli_before_launch(tmp_path, monkeypatch):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
        assert kwargs["env"]["FRAMESIFT_CONFIG_DIR"] == str(tmp_path / "smoke-test")
        return subprocess.CompletedProcess(command, 0, stdout=b"framesift 0.9.9\n")

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(InvalidRelease):
        update_install._smoke_test(tmp_path / "new", "0.10.0")
    assert len(calls) == 1 and calls[0][-1] == "--version"


def test_prepared_update_requires_private_staging(tmp_path):
    target = tmp_path / "app"
    target.mkdir()
    with pytest.raises(InvalidRelease):
        update_install.PreparedUpdate(target, tmp_path / "another app", target.stat())


@pytest.mark.parametrize(
    "bad_path",
    [
        "Framesift/_internal/../../outside",
        "Framesift/_internal/.. /other",
        "Other/app.exe",
        "Framesift/_internal/C:/bad",
        r"Framesift/_internal/..\evil",
        "Framesift/unrelated.txt",
    ],
)
def test_windows_zip_rejects_unexpected_paths(tmp_path, bad_path):
    package = tmp_path / "download.zip"
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr(bad_path, PAYLOAD)
    with pytest.raises(InvalidRelease):
        update_install._unpack_windows(package, tmp_path, JobControl())
    assert list(tmp_path.iterdir()) == [package]


def test_windows_zip(tmp_path):
    package = tmp_path / "download.zip"
    with zipfile.ZipFile(package, "w") as archive:
        for name in ("framesift-gui.exe", "framesift.exe", "_internal/lib.dll"):
            archive.writestr("Framesift/" + name, PAYLOAD)
    new = update_install._unpack_windows(package, tmp_path, JobControl())
    assert (new / "framesift-gui.exe").read_bytes() == PAYLOAD


@pytest.mark.skipif(sys.platform not in ("darwin", "linux"), reason="POSIX atomic exchange")
@pytest.mark.parametrize("launch_error", [False, True])
def test_atomic_replace_and_rollback(tmp_path: Path, monkeypatch, launch_error: bool):
    target = tmp_path / "Мои программы.app"
    stage = tmp_path / ".framesift-update-test"
    new = stage / "Framesift.app"
    target.mkdir()
    new.mkdir(parents=True)
    (target / "app").write_text("old")
    (new / "app").write_text("new")
    prepared = update_install.PreparedUpdate(target, new, target.stat())

    def launch(path):
        assert path == target
        assert (target / "app").read_text() == "new"
        assert (new / "app").read_text() == "old"
        if launch_error:
            raise OSError("test launch failure")

    monkeypatch.setattr(update_install, "_relaunch", launch)
    if launch_error:
        with pytest.raises(OSError):
            update_install.install(prepared)
    else:
        update_install.install(prepared)
    assert (target / "app").read_text() == ("old" if launch_error else "new")
    assert not stage.exists()


def test_refuse_to_overwrite_a_different_installation(tmp_path):
    target = tmp_path / "app"
    stage = tmp_path / ".framesift-update-test"
    stage.mkdir()
    target.write_bytes(b"original")
    prepared = update_install.PreparedUpdate(target, stage / "new", target.stat())
    target.rename(tmp_path / "previous")
    target.write_bytes(b"other update")
    with pytest.raises(InvalidRelease):
        update_install.install(prepared)
    assert target.read_bytes() == b"other update"
    assert not stage.exists()
