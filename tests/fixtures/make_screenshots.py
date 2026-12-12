"""Capture the README from real widgets and a disposable, synthetic Iceland trip.

Run once per language: python tests/fixtures/make_screenshots.py [--language ru]
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "cocoa" if sys.platform == "darwin" else "offscreen")
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from exifwriter import ExifSpec  # noqa: E402
from make_dataset import IPHONE, LIVE_ID_A, save_jpeg  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtCore import QEventLoop, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from framesift.engine.i18n import set_language  # noqa: E402
from framesift.gui.main_window import MainWindow  # noqa: E402
from framesift.gui.prefs import Prefs  # noqa: E402
from framesift.gui.theme import apply_theme  # noqa: E402

ART = Path(__file__).with_name("showcase")


def clip(photo: Path, path: Path, *, live: bool = False) -> None:
    """The still makes a recognizable video preview in the analysis report."""
    if not shutil.which("ffmpeg"):
        return
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-loop",
        "1",
        "-i",
        str(photo),
        "-t",
        "1.5",
        "-r",
        "10",
        "-c:v",
        "mpeg4",
        "-pix_fmt",
        "yuv420p",
    ]
    if live:
        command += [
            "-movflags",
            "use_metadata_tags",
            "-metadata",
            f"com.apple.quicktime.content.identifier={LIVE_ID_A}",
        ]
    subprocess.run([*command, str(path)], check=True, timeout=30)


def make_album(root: Path, russian: bool) -> None:
    """Read the 4 × 4 synthetic contact sheet as individual test camera frames."""
    folders = (
        ("Вестфирдир", "Южный берег", "Нагорье", "Кольцевая дорога")
        if russian
        else ("Westfjords", "South Coast", "Highlands", "Ring Road")
    )
    originals = []
    with Image.open(ART / "iceland.webp") as sheet:
        for i in range(16):
            row, col = divmod(i, 4)
            x, y = col * sheet.width // 4, row * sheet.height // 4
            frame = sheet.crop((x + 5, y + 4, x + 357, y + 268))
            path = root / folders[row] / f"IMG_{4216 + i}.JPG"
            spec = ExifSpec(
                **IPHONE,
                datetime_original=f"2025:07:{13 + row} {9 + col:02d}:25:48",
                content_id=LIVE_ID_A if i == 4 else None,
            )
            save_jpeg(path, frame, spec, quality=95)
            originals.append(path)
    clip(originals[4], originals[4].with_suffix(".MOV"), live=True)
    with Image.open(ART / "highlands.webp") as landscape:
        save_jpeg(
            root / folders[2] / "IMG_4232.JPG",
            landscape,
            ExifSpec(**IPHONE, datetime_original="2025:07:17 21:45:13"),
            quality=95,
        )
    # Different compression and timestamps create similar shots, not byte-identical copies.
    with Image.open(ART / "puffin.webp") as bird:
        for i, quality in enumerate((96, 88, 82, 91, 85, 94)):
            save_jpeg(
                root / folders[0] / f"IMG_{4240 + i}.JPG",
                bird,
                ExifSpec(**IPHONE, datetime_original=f"2025:07:18 18:20:0{i}"),
                quality=quality,
            )
    shared = root / ("Общие" if russian else "Shared")
    shared.mkdir()
    for i in (0, 3, 5, 6, 9, 14):
        shutil.copyfile(originals[i], shared / f"Trip_{i + 1:02d}.JPG")
    for i in (2, 4, 7, 11):
        with Image.open(originals[i]) as image:
            save_jpeg(shared / f"Screen_{i:02d}.JPG", image, ExifSpec(user_comment="Screenshot"))
    for i in (1, 8, 10, 15):
        with Image.open(originals[i]) as image:
            save_jpeg(shared / f"Travel_{i:02d}.JPG", image)
    clip(originals[8], shared / "Sunset.MOV")
    clip(originals[6], shared / "Waves.MOV")
    clip(originals[7], shared / "RPReplay_Final1752771900.MOV")


def wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(predicate, timeout: int = 60) -> None:
    deadline = monotonic() + timeout
    while not predicate():
        if monotonic() >= deadline:
            raise TimeoutError(
                f"Screenshot stage did not finish ({predicate.__code__.co_firstlineno})"
            )
        wait(35)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--appearance", choices=["light", "dark", "system", "both"], default="both")
    parser.add_argument("--language", choices=["en", "ru"], default="en")
    parser.add_argument("--size", default="1220x694")
    args = parser.parse_args()
    russian = args.language == "ru"
    out = args.output or Path("docs/screenshots") / ("ru" if russian else "")
    out.mkdir(parents=True, exist_ok=True)
    set_language(args.language)
    app = QApplication([])
    apply_theme(app)

    def theme(scheme: str) -> None:
        app.styleHints().setColorScheme(
            {
                "light": Qt.ColorScheme.Light,
                "dark": Qt.ColorScheme.Dark,
                "system": Qt.ColorScheme.Unknown,
            }[scheme if args.appearance == "both" else args.appearance]
        )
        wait(160)

    def capture(name: str) -> None:
        wait(180)
        target = out / f"{name}.webp"
        if not win.grab().save(str(target), "WEBP", 94):
            raise OSError(target)
        print(target, target.stat().st_size, "bytes", flush=True)

    with tempfile.TemporaryDirectory(prefix="framesift-shots-") as directory:
        work = Path(directory)
        archive = work / ("Исландия 2025" if russian else "Iceland 2025")
        make_album(archive, russian)
        prefs = Prefs(work / "prefs.json")
        prefs.set("workers", 1)
        prefs.set("thumbnail_width", 192)
        theme("light")
        win = MainWindow(prefs, cache_dir=work / "cache")
        win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        win.resize(*(int(side) for side in args.size.split("x")))
        win.show()
        try:
            capture("welcome")
            win.open_source(str(archive))
            wait_until(
                lambda: win.gws.is_open and not win.gws.busy and win.browser.model.rowCount() > 0
            )
            win.browser.sort_box.setCurrentIndex(1)
            model = win.browser.model
            wait_until(lambda: not model.loading and bool(model._thumbs) and not win.gws.media_busy)
            capture("browser")
            if args.appearance == "both":
                theme("dark")
                capture("browser-dark")

            names = [model.index(pos).data() for pos in range(model.rowCount())]
            win.browser._open_at(names.index("IMG_4232.JPG"))
            wait_until(lambda: win.review.current_id in win.review.images)
            win.review.toggle_info()
            win.sidebar_action.setChecked(False)
            wait_until(lambda: not win.gws.media_busy)
            capture("review")

            win.sidebar_action.setChecked(True)
            theme("light")
            win.show_page("auto")
            wait_until(win.auto.run_btn.isEnabled)
            win.auto.run_btn.click()
            wait_until(lambda: win.auto.apply_btn.isEnabled() and not win.gws.media_busy)
            capture("auto")
            for name, card in win.auto.cards.items():
                card.enabled_box.setChecked(name in ("similar", "duplicates"))
            wait_until(win.auto.apply_btn.isEnabled)
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                win.auto.apply_btn.click()
            wait_until(lambda: not win.gws.busy)
            theme("dark")
            win.show_page("groups")
            wait_until(lambda: bool(win.groups.members))
            while win.groups.groups[win.groups.gpos]["category"] != "similar":
                win.groups.skip_group()
                wait_until(lambda: bool(win.groups.members))
            wait_until(lambda: win.groups._current_loaded and not win.gws.media_busy)
            capture("groups")
            win.groups.buttons["apply"].click()
            wait_until(lambda: not win.groups._pending)

            theme("light")
            win.show_page("journal")
            win.sidebar_action.setChecked(False)
            wait_until(lambda: win.journal.model.rowCount() > 0)
            capture("journal")
        finally:
            win.gws.shutdown()


if __name__ == "__main__":
    main()
