"""Stage an update beside a packaged installation. Never operate on a source checkout."""

from __future__ import annotations

import ctypes
import os
import plistlib
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from framesift.engine.jobs import JobControl
from framesift.gui.updates import InvalidRelease, Release, download

_WINDOWS_FILES = {"framesift-gui.exe", "framesift.exe", "_internal"}
_STAGE_PREFIX = ".framesift-update-"


def _mac_version(app: Path) -> str:
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if (
        info.get("CFBundleIdentifier") != "dev.framesift.app"
        or info.get("CFBundleExecutable") != "framesift-gui"
        or not (app / "Contents/MacOS/framesift-gui").is_file()
    ):
        raise InvalidRelease
    return info.get("CFBundleShortVersionString", "")


def _appimage(path: Path) -> bool:
    with path.open("rb") as file:
        header = file.read(11)
    return header.startswith(b"\x7fELF") and header[8:11] == b"AI\x02"


def installation_path() -> Path | None:
    if not getattr(sys, "frozen", False):
        return None
    exe = Path(sys.executable).resolve()
    if sys.platform == "darwin" and exe.parts[-3:] == ("Contents", "MacOS", "framesift-gui"):
        app = exe.parents[2]
        if app.suffix == ".app" and "AppTranslocation" not in app.parts and _mac_version(app):
            return app
    if sys.platform == "win32" and exe.name.lower() == "framesift-gui.exe":
        folder = exe.parent
        if (folder / "_internal").is_dir() and (folder / "framesift.exe").is_file():
            return folder
    if sys.platform == "linux" and os.environ.get("APPIMAGE") and os.environ.get("APPDIR"):
        image = Path(os.environ["APPIMAGE"]).resolve()
        if exe == Path(os.environ["APPDIR"]).resolve() / "usr/bin/framesift-gui" and _appimage(
            image
        ):
            return image
    return None


def _unpack_mac(package: Path, stage: Path, version: str) -> Path:
    mount = stage / "mount"
    mount.mkdir()
    new = stage / "Framesift.app"
    subprocess.run(
        ["/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, package],
        capture_output=True,
        check=True,
        timeout=120,
    )
    try:
        source = mount / "Framesift.app"
        if source.is_symlink() or _mac_version(source) != version:
            raise InvalidRelease
        subprocess.run(["/usr/bin/ditto", source, new], check=True, timeout=180)
    finally:
        subprocess.run(
            ["/usr/bin/hdiutil", "detach", mount], check=True, timeout=60, capture_output=True
        )
    subprocess.run(
        ["/usr/bin/codesign", "--verify", "--deep", "--strict", new],
        check=True,
        timeout=60,
        capture_output=True,
    )
    return new


def _unpack_windows(package: Path, stage: Path, control: JobControl) -> Path:
    new = stage / "Framesift"
    with zipfile.ZipFile(package) as archive:
        if sum(item.file_size for item in archive.infolist()) > 2 * 1024**3:
            raise InvalidRelease
        for item in archive.infolist():
            control.check()
            parts = PurePosixPath(item.filename).parts
            if (
                len(parts) < 2
                or parts[0] != "Framesift"
                or parts[1] not in _WINDOWS_FILES
                or ".." in parts
                or "\\" in item.filename
                or ":" in item.filename
                or any(part.endswith((" ", ".")) for part in parts)
                or stat.S_ISLNK(item.external_attr >> 16)
            ):
                raise InvalidRelease
            archive.extract(item, stage)
    if not (new / "_internal").is_dir() or not all(
        (new / name).is_file() for name in _WINDOWS_FILES - {"_internal"}
    ):
        raise InvalidRelease
    return new


def _restart_env() -> dict[str, str]:
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    # AppRun and PyInstaller both prepend paths inside the old bundle.
    bundle = env.get("APPDIR") or getattr(sys, "_MEIPASS", None)
    if bundle:
        env["PATH"] = os.pathsep.join(
            item for item in os.get_exec_path() if not Path(item).is_relative_to(bundle)
        )
    for key in ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "APPIMAGE", "APPDIR", "ARGV0"):
        env.pop(key, None)
    if sys.platform == "linux":
        env.pop("LD_LIBRARY_PATH", None)
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env.pop("LD_LIBRARY_PATH_ORIG")
    return env


def _smoke_test(new: Path, version: str) -> None:
    gui = new
    version_command = [new, "cli", "--version"]
    if sys.platform == "darwin":
        gui = new / "Contents/MacOS/framesift-gui"
        version_command = [gui.with_name("framesift"), "--version"]
    elif sys.platform == "win32":
        gui = new / "framesift-gui.exe"
        version_command = [new / "framesift.exe", "--version"]
    sandbox = str(new.parent / "smoke-test")
    env = dict(
        _restart_env(),
        QT_QPA_PLATFORM="offscreen",
        FRAMESIFT_CONFIG_DIR=sandbox,
        FRAMESIFT_CACHE_DIR=sandbox,
    )

    def run(command):
        return subprocess.run(
            command,
            cwd=new.parent,
            env=env,
            capture_output=True,
            check=True,
            timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    if run(version_command).stdout.strip() != f"framesift {version}".encode():
        raise InvalidRelease
    run([gui, "--smoke-test"])


@dataclass(frozen=True)
class PreparedUpdate:
    target: Path
    new: Path
    original: os.stat_result

    def __post_init__(self) -> None:
        stage = self.new.parent
        if stage.parent != self.target.parent or not stage.name.startswith(_STAGE_PREFIX):
            raise InvalidRelease

    def discard(self) -> None:
        # Only the private staging directory created in prepare() is disposable.
        shutil.rmtree(self.new.parent, ignore_errors=True)


def prepare(
    release: Release, target: Path, *, progress: Callable[[dict], None], control: JobControl
) -> PreparedUpdate:
    original = target.stat()
    stage = Path(tempfile.mkdtemp(prefix=_STAGE_PREFIX, dir=target.parent))
    try:
        package = stage / release.filename
        download(release, package, progress, control)
        progress({"stage": "verify"})
        if sys.platform == "darwin":
            new = _unpack_mac(package, stage, release.version)
        elif sys.platform == "win32":
            new = _unpack_windows(package, stage, control)
        else:
            if not _appimage(package):
                raise InvalidRelease
            package.chmod(0o755)
            new = package
        control.check()
        _smoke_test(new, release.version)
        control.check()
        return PreparedUpdate(target, new, original)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def _exchange(target: Path, new: Path) -> None:
    """Atomic exchange on the same filesystem. The old version remains available for rollback."""
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        result = libc.renamex_np(os.fsencode(target), os.fsencode(new), 2)  # RENAME_SWAP
    else:
        # AT_FDCWD, RENAME_EXCHANGE (Linux AppImage).
        result = libc.renameat2(-100, os.fsencode(target), -100, os.fsencode(new), 2)
    if result:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def _relaunch(target: Path) -> None:
    if sys.platform == "darwin":
        subprocess.run(["/usr/bin/open", "-n", target], env=_restart_env(), check=True, timeout=30)
    else:
        subprocess.Popen([target], cwd=target.parent, env=_restart_env(), start_new_session=True)


def install(update: PreparedUpdate) -> None:
    """Called after the Qt event loop and the normal archive shutdown have completed."""
    target, new = update.target, update.new
    try:
        if not os.path.samestat(target.stat(), update.original):
            raise InvalidRelease  # Another instance has replaced the installation.
        if sys.platform == "win32":
            # The running .exe and DLLs cannot be replaced until this process exits.
            ctypes.windll.kernel32.SetDllDirectoryW(None)
            script = (Path(__file__).with_name("resources") / "update.ps1").read_text(
                encoding="utf-8"
            )
            powershell = (
                Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
            )
            env = dict(
                _restart_env(),
                FRAMESIFT_PID=str(os.getpid()),
                FRAMESIFT_TARGET=str(target),
                FRAMESIFT_STAGE=str(new.parent),
            )
            subprocess.Popen(
                [powershell, "-NoProfile", "-NonInteractive", "-Command", script],
                env=env,
                cwd=target.parent,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return
        _exchange(target, new)
    except Exception:
        update.discard()
        raise
    try:
        _relaunch(target)
    except Exception:
        _exchange(target, new)  # If even rollback fails, keep both copies.
        update.discard()
        raise
    update.discard()
