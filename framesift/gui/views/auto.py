"""Analysis, suggestions and confirmed moves into the candidates folder."""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from typing import Any

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QImage, QPainter, QPainterPath, QPalette
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from framesift.engine import api
from framesift.engine.classify import classify
from framesift.engine.config import CATEGORY_ORDER, ClassifyConfig
from framesift.engine.i18n import t
from framesift.engine.plan import CategoryReport, Plan
from framesift.gui.i18n import tr
from framesift.gui.models.catalog_list import catalog_rows, meta_for_thumbnail
from framesift.gui.models.tree import human_bytes
from framesift.gui.ui import button, draw_icon, label, page
from framesift.gui.workers import ThumbKey, thumbnail_key
from framesift.gui.workspace import GuiWorkspace

EXAMPLES = 12
EXAMPLE_COLUMNS = 6
COMPACT_COLUMNS = 3
MIN_PREVIEW_WIDTH = 26
ANALYSIS_JOBS = {"classify", "apply", "scan", "live_photos"}


def _plan_payload(ws: api.Workspace, config: ClassifyConfig | None) -> tuple:
    cfg = config or ws.config()
    plan = api.get_plan(ws, cfg, examples=EXAMPLES)
    ids = [ex.file_id for category in plan.categories for ex in category.examples]
    apply_jobs = ws.catalog.jobs(kind="apply", limit=1)
    interrupted = bool(apply_jobs and apply_jobs[0]["state"] == "interrupted")
    return cfg, plan, catalog_rows(ws.catalog, ids), interrupted


def _update_rules(ws: api.Workspace, cfg: ClassifyConfig, *, progress, control) -> bool:
    control.check()
    run_id = ws.catalog.latest_run_id()
    if run_id is not None:
        classify(ws.catalog, ws.roots, cfg, run_id=run_id, compute=False, cancel=control.cancel)
    control.check()
    ws.catalog.save_classify_config(cfg)
    return True


class ExamplePreview(QWidget):
    """Keep the original pixels for Retina and adapt to the available row width."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setMinimumWidth(MIN_PREVIEW_WIDTH)
        self.setContentsMargins(0, 0, 6, 0)
        self.setFixedHeight(46)
        self.image = QImage()

    def set_image(self, image: QImage) -> None:
        self.image = image
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bounds = self.contentsRect()
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(bounds), 6, 6)
        painter.setClipPath(shape)
        painter.fillRect(bounds, self.palette().brush(QPalette.ColorRole.Midlight))
        if self.image.isNull():
            box = QRectF(0, 0, 18, 18)
            box.moveCenter(QRectF(bounds).center())
            draw_icon(painter, box, "library", self.palette().color(QPalette.ColorRole.Mid))
        else:
            size = self.image.size().scaled(bounds.size(), Qt.AspectRatioMode.KeepAspectRatio)
            box = QRectF(0, 0, size.width(), size.height())
            box.moveCenter(QRectF(bounds).center())
            painter.drawImage(box, self.image)
        painter.end()


class CategoryCard(QWidget):
    def __init__(self, category: str, parent=None):
        super().__init__(parent)
        self.category = category
        title = t(f"category.{category}")
        self.enabled_box = QCheckBox(title, self)
        font = self.enabled_box.font()
        font.setWeight(QFont.Weight.DemiBold)
        self.enabled_box.setFont(font)
        self.enabled_box.setAccessibleName(f"{title} · {tr('Select for review')}")
        self.enabled_box.setChecked(True)
        self.summary = label("", "caption")
        self.summary.setMinimumWidth(210)
        self.summary.setContentsMargins(21, 0, 0, 0)
        details = QVBoxLayout()
        details.setSpacing(2)
        details.addWidget(self.enabled_box)
        details.addWidget(self.summary)

        self.count_label = label("0", "section")
        self.size_label = label("", "caption")
        stats = QVBoxLayout()
        stats.setSpacing(1)
        stats.addWidget(self.count_label, 0, Qt.AlignmentFlag.AlignRight)
        stats.addWidget(self.size_label, 0, Qt.AlignmentFlag.AlignRight)

        self.examples = QWidget(self)
        self.examples.setMinimumWidth(COMPACT_COLUMNS * MIN_PREVIEW_WIDTH)
        self.examples.setMaximumWidth(EXAMPLE_COLUMNS * 74)
        self.grid = QGridLayout(self.examples)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setVerticalSpacing(6)
        self.grid.setHorizontalSpacing(0)
        self._labels: list[ExamplePreview] = []
        self._columns = EXAMPLE_COLUMNS
        self._layout_examples()
        self.examples.installEventFilter(self)
        self.thumbs: dict[int, ExamplePreview] = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        layout.setSpacing(16)
        layout.addLayout(details, 2)
        layout.addWidget(self.examples, 3)
        layout.addLayout(stats, 1)
        layout.setAlignment(details, Qt.AlignmentFlag.AlignVCenter)
        layout.setAlignment(stats, Qt.AlignmentFlag.AlignVCenter)

    def eventFilter(self, obj, event) -> bool:
        if obj is self.examples and event.type() == QEvent.Type.Resize:
            compact = self.examples.width() < EXAMPLE_COLUMNS * MIN_PREVIEW_WIDTH
            columns = COMPACT_COLUMNS if compact else EXAMPLE_COLUMNS
            if self._columns != columns:
                self._columns = columns
                self._layout_examples()
        return super().eventFilter(obj, event)

    def _layout_examples(self) -> None:
        for col in range(EXAMPLE_COLUMNS):
            self.grid.setColumnStretch(col, int(col < self._columns))
        for i, image in enumerate(self._labels):
            self.grid.removeWidget(image)
            self.grid.addWidget(image, i // self._columns, i % self._columns)

    def set_report(self, report: CategoryReport) -> None:
        self.count_label.setText(f"{report.count:,}")
        self.size_label.setText(human_bytes(report.bytes))
        self.summary.setText(f"{tr('Confidence')} · {t(f'confidence.{report.confidence}')}")
        for i in range(len(self._labels), min(len(report.examples), EXAMPLES)):
            image = ExamplePreview(self.examples)
            self.grid.addWidget(image, i // self._columns, i % self._columns)
            self._labels.append(image)
        self.thumbs.clear()
        for image in self._labels:
            image.set_image(QImage())
            image.hide()
        for image, ex in zip(self._labels, report.examples, strict=False):
            image.setToolTip(ex.rel_path + "\n" + ex.reason)
            image.setAccessibleName(ex.rel_path)
            image.show()
            self.thumbs[ex.file_id] = image
        self.examples.setVisible(bool(self.thumbs))


class AutoView(QWidget):
    open_groups = Signal()

    def __init__(self, gws: GuiWorkspace, parent=None):
        super().__init__(parent)
        self.gws = gws
        self.plan: Plan | None = None
        self.cards: dict[str, CategoryCard] = {}
        self._active = self._loading = self._edited = self._initialized = False
        self._config = ClassifyConfig()
        self._example_keys: dict[int, ThumbKey] = {}
        self._rules_timer = QTimer(self, singleShot=True, interval=250)
        self._rules_timer.timeout.connect(self._recompute_now)

        self.scan_btn = button("", variant="quiet", symbol="refresh")
        self.scan_btn.setToolTip(tr("Rescan folder"))
        self.scan_btn.setAccessibleName(tr("Rescan folder"))
        self.run_btn = button("Run analysis", variant="primary")
        self.apply_btn = button("Move selected", variant="primary")
        self.live_btn = button("Move Live Photo videos…", variant="quiet")
        self.groups_btn = button("Compare groups", variant="quiet", symbol="compare")
        self.pause_btn = button("Pause", variant="quiet")
        self.cancel_btn = button("Cancel", variant="quiet")
        self.options_btn = button("Analysis options", variant="quiet", symbol="settings")
        self.options_btn.setCheckable(True)
        self.progress_label = label("", "context", wrap=True)
        self.progress_label.hide()
        self.selected_label = label("", "context", wrap=True)
        self.empty = label(
            tr("Run an analysis to find photos and videos worth reviewing."), "notice", wrap=True
        )
        self.options = self._make_options()

        cards_widget = QWidget(self)
        cards_widget.setObjectName("scrollContent")
        self.cards_layout = QVBoxLayout(cards_widget)
        self.cards_layout.setContentsMargins(0, 0, 8, 5)
        self.cards_layout.setSpacing(12)
        self.cards_layout.addWidget(self.options)
        self.options.hide()
        self.cards_layout.addWidget(self.empty)
        self.results = QWidget(cards_widget)
        self.results.setObjectName("inspector")
        results_layout = QVBoxLayout(self.results)
        results_layout.setContentsMargins(16, 2, 16, 2)
        results_layout.setSpacing(0)
        for category in CATEGORY_ORDER:
            if self.cards:
                separator = QFrame(self.results)
                separator.setProperty("role", "divider")
                separator.setFixedHeight(1)
                results_layout.addWidget(separator)
            card = CategoryCard(category, self.results)
            self.cards[category] = card
            results_layout.addWidget(card)
        self.cards_layout.addWidget(self.results)
        self.results.hide()
        self.report_only = label("", "context", wrap=True)
        self.cards_layout.addWidget(self.report_only)
        self.videos_btn = button("Largest videos", variant="quiet")
        self.videos_btn.setCheckable(True)
        self.videos = label("", "caption", wrap=True)
        self.videos.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.videos.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.videos_btn.toggled.connect(self.videos.setVisible)
        self.cards_layout.addWidget(self.videos_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.cards_layout.addWidget(self.videos)
        self.cards_layout.addWidget(self.live_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.cards_layout.addStretch(1)
        self.report = QScrollArea(self)
        self.report.setProperty("role", "flat")
        self.report.setWidgetResizable(True)
        self.report.setWidget(cards_widget)

        header = QHBoxLayout()
        header.addWidget(label(tr("Analysis"), "title"), 1)
        header.addWidget(self.scan_btn)
        header.addWidget(self.options_btn)
        header.addWidget(self.run_btn)
        footer = QHBoxLayout()
        footer.addWidget(self.pause_btn)
        footer.addWidget(self.cancel_btn)
        footer.addWidget(self.selected_label, 1)
        footer.addWidget(self.groups_btn)
        footer.addWidget(self.apply_btn)
        layout = page(self)
        layout.addLayout(header)
        layout.addWidget(self.progress_label)
        layout.addWidget(self.report, 1)
        layout.addLayout(footer)

        self.scan_btn.clicked.connect(lambda: self.gws.scan())
        self.run_btn.clicked.connect(self.run_classify)
        self.apply_btn.clicked.connect(self.apply)
        self.live_btn.clicked.connect(self.move_live)
        self.groups_btn.clicked.connect(self.open_groups)
        self.pause_btn.clicked.connect(self.toggle_pause)
        self.cancel_btn.clicked.connect(self.cancel)
        self.options_btn.toggled.connect(self._show_options)
        for w in (
            self.short_video,
            self.similar_window,
            self.blur,
            self.dark,
            self.similar_distance,
        ):
            w.valueChanged.connect(self.recompute)
        self.move_aae.toggled.connect(self.recompute)
        for card in self.cards.values():
            card.enabled_box.toggled.connect(self.recompute)
        gws.closed.connect(self._reset)
        gws.state_changed.connect(self._update_buttons)
        gws.job_progress.connect(self.on_progress)
        gws.job_finished.connect(self.on_finished)
        gws.job_failed.connect(self.on_failed)
        gws.action_done.connect(self._refresh_after_action)
        gws.thumb_loader.signals.ready.connect(self._thumb_ready)
        self._update_buttons()

    def _show_options(self, visible: bool) -> None:
        self.options.setVisible(visible)
        if visible:
            self.report.verticalScrollBar().setValue(0)

    def _make_options(self) -> QWidget:
        self.short_video = QDoubleSpinBox(self)
        self.short_video.setRange(0.5, 60.0)
        self.short_video.setSingleStep(0.5)
        self.similar_window = QSpinBox(self)
        self.similar_window.setRange(1, 3600)
        self.similar_distance = QSlider(Qt.Orientation.Horizontal, self)
        self.similar_distance.setRange(0, 20)
        self.similar_distance_label = label("", "caption")
        self.similar_distance.valueChanged.connect(
            lambda value: self.similar_distance_label.setText(str(value))
        )
        self.blur = QDoubleSpinBox(self)
        self.blur.setRange(0, 500)
        self.dark = QDoubleSpinBox(self)
        self.dark.setRange(0, 0.5)
        self.dark.setSingleStep(0.01)
        self.move_aae = QCheckBox(tr("Move all .AAE files to junk"), self)
        self.low_priority = QCheckBox(tr("Low priority"), self)
        self.workers = QSpinBox(self)
        self.workers.setRange(0, 64)
        self.workers.setSpecialValueText(tr("Automatic workers"))
        options = QWidget(self)
        options.setObjectName("inspector")
        form = QFormLayout(options)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setContentsMargins(16, 14, 16, 14)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(10)
        form.addRow(label(tr("Analysis options"), "section"))
        form.addRow(tr("Short video threshold (s)"), self.short_video)
        form.addRow(tr("Similar window (s)"), self.similar_window)
        dist = QHBoxLayout()
        dist.addWidget(self.similar_distance)
        dist.addWidget(self.similar_distance_label)
        form.addRow(tr("Similar distance"), dist)
        form.addRow(tr("Blur threshold"), self.blur)
        form.addRow(tr("Dark threshold"), self.dark)
        form.addRow("", self.move_aae)
        form.addRow(tr("Worker processes"), self.workers)
        form.addRow("", self.low_priority)
        return options

    def config(self) -> ClassifyConfig:
        return replace(
            self._config,
            short_video_seconds=float(self.short_video.value()),
            similar_window_seconds=float(self.similar_window.value()),
            similar_distance=int(self.similar_distance.value()),
            blur_threshold=float(self.blur.value()),
            dark_mean=float(self.dark.value()),
            move_all_aae=self.move_aae.isChecked(),
            enabled={key: card.enabled_box.isChecked() for key, card in self.cards.items()},
        )

    def load_config(self, cfg: ClassifyConfig) -> None:
        self._loading = True
        self._config = cfg
        self.short_video.setValue(cfg.short_video_seconds)
        self.similar_window.setValue(int(cfg.similar_window_seconds))
        self.similar_distance.setValue(cfg.similar_distance)
        self.similar_distance_label.setText(str(cfg.similar_distance))
        self.blur.setValue(cfg.blur_threshold)
        self.dark.setValue(cfg.dark_mean)
        self.move_aae.setChecked(cfg.move_all_aae)
        for key, card in self.cards.items():
            card.enabled_box.setChecked(cfg.is_enabled(key))
        self.workers.setValue(int(self.gws.prefs.get("workers", 0)))
        self.low_priority.setChecked(bool(self.gws.prefs.get("low_priority", False)))
        self._loading = False

    def _reset(self) -> None:
        self._rules_timer.stop()
        self._edited = self._initialized = self._loading = False
        self.plan = None
        self._example_keys.clear()
        self._set_progress("")
        self.report_only.clear()
        self.videos.clear()
        self.empty.show()
        self.results.hide()
        self._update_buttons()

    def activate(self) -> None:
        self._active = True
        if self._edited:
            self._rules_timer.start()
        else:
            self.refresh_plan()

    def deactivate(self) -> None:
        self._active = False
        self._rules_timer.stop()
        self._loading = False
        self.gws.cancel_requests("analysis.")
        self.gws.thumb_loader.discard_waiting("analysis")

    def refresh_plan(self) -> None:
        if not self._active or self.gws.ws is None or self._edited:
            return
        self._loading = True
        self.gws.request(
            "analysis.plan",
            partial(_plan_payload, self.gws.ws, self.config() if self._initialized else None),
            self._set_plan,
            self._plan_failed,
        )
        self._update_buttons()

    def _set_plan(self, payload: tuple) -> None:
        self._loading = False
        cfg, self.plan, rows, interrupted = payload
        if not self._initialized:
            self.load_config(cfg)
            self._initialized = True
            if interrupted and not self.gws.read_only:
                self._set_progress(tr("Resume unfinished job?"))
        have_results = self.plan.run_id is not None
        self.empty.setVisible(not have_results)
        self.results.setVisible(have_results)
        self._example_keys.clear()
        for report in self.plan.categories:
            self.cards[report.category].set_report(report)
        for row in rows.values():
            self._example_keys[row["id"]] = thumbnail_key(row)
            self.gws.thumb_loader.request(
                self.gws.catalog_uuid,
                self.gws.roots,
                row,
                meta_for_thumbnail(row),
                scope="analysis",
            )
        n_live = self.plan.live_photos["count"]
        n_pairs = self.plan.edited_pairs["count"]
        self.report_only.setText(
            tr(
                "Live Photo videos: {n} ({size})",
                n=n_live,
                size=human_bytes(self.plan.live_photos["bytes"]),
            )
            + "   ·   "
            + tr(
                "Original + edited pairs: {n} ({size})",
                n=n_pairs,
                size=human_bytes(self.plan.edited_pairs["bytes"]),
            )
        )
        self.report_only.setVisible(have_results or bool(n_live or n_pairs))
        lines = []
        for video in self.plan.large_videos:
            estimate = video["hevc_savings_estimate"]
            lines.append(
                f"{video['rel_path']}  ·  {human_bytes(video['size'])}  ·  "
                f"{video['codec'] or '?'}  ·  {video['width'] or '?'} × {video['height'] or '?'}"
                + (f"  ·  HEVC ≈ −{human_bytes(estimate)}" if estimate else "")
            )
        self.videos.setText("\n".join(lines))
        self._update_buttons()

    def _plan_failed(self, message: str) -> None:
        self._loading = self._initialized = False
        self.plan = None
        self.results.hide()
        self.report_only.hide()
        self.empty.hide()
        self._set_progress(message)
        self._update_buttons()

    def _thumb_ready(self, key: ThumbKey, image: QImage) -> None:
        fid = key[0]
        if not self._active or self._example_keys.get(fid) != key:
            return
        for card in self.cards.values():
            target = card.thumbs.get(fid)
            if target is not None:
                target.set_image(image)

    def recompute(self, *_args: Any) -> None:
        if self._loading or not self._initialized or not self.gws.is_open or self.gws.read_only:
            return
        self._edited = True
        self._rules_timer.start()
        self._update_buttons()

    def _recompute_now(self) -> None:
        ws = self.gws.ws
        if self._edited and self._active and ws is not None and self.gws.can_write:
            self._edited = False
            if self.gws.run_job("recompute", partial(_update_rules, ws, self.config())) is None:
                self._edited = True

    def run_classify(self) -> None:
        if not self.gws.can_write or not self._initialized:
            return
        self.gws.prefs.set("workers", int(self.workers.value()))
        self.gws.prefs.set("low_priority", self.low_priority.isChecked())
        self._rules_timer.stop()
        self._edited = False
        if self.gws.classify(self.config()) is not None:
            self._set_progress(tr("Analyzing media"))

    def apply(self) -> None:
        ws, plan = self.gws.ws, self.plan
        if ws is None or plan is None or not self.apply_btn.isEnabled():
            return
        cfg = self.config()
        selected = [key for key in CATEGORY_ORDER if cfg.is_enabled(key)]
        reports = [report for report in plan.categories if report.category in selected]
        count = sum(report.count for report in reports)
        if not count:
            return
        size = human_bytes(sum(report.bytes for report in reports))
        if (
            QMessageBox.question(
                self,
                tr("Analysis"),
                tr("Move {n} items ({size}) to Candidates?", n=f"{count:,}", size=size),
            )
            == QMessageBox.StandardButton.Yes
            and self.gws.ws is ws
        ):
            self.gws.run_job(
                "apply", partial(api.run_apply, ws, cfg, categories=selected, dry_run=False)
            )

    def move_live(self) -> None:
        ws, plan = self.gws.ws, self.plan
        if ws is None or plan is None or not self.gws.can_write:
            return
        n = plan.live_photos["count"]
        if not n:
            return
        text = tr(
            "Live Photo videos: {n} ({size})", n=n, size=human_bytes(plan.live_photos["bytes"])
        )
        text += "\n\n" + tr(
            "After this the photos become still images; the videos stay in Review until you decide."
        )
        if (
            QMessageBox.question(self, tr("Analysis"), text) == QMessageBox.StandardButton.Yes
            and self.gws.ws is ws
        ):
            self.gws.run_job("live_photos", partial(api.run_live_photos, ws, dry_run=False))

    def _current_job(self):
        return next(
            (job for kind in ANALYSIS_JOBS if (job := self.gws.job(kind)) is not None), None
        )

    def toggle_pause(self) -> None:
        job = self._current_job()
        if job is not None:
            if job.control.paused:
                job.control.resume()
            else:
                job.control.pause()
        self._update_buttons()

    def cancel(self) -> None:
        job = self._current_job()
        if job is not None:
            job.control.cancel.set()
            job.control.resume()

    def _update_buttons(self) -> None:
        writable = self.gws.can_write and self._initialized and not self._loading
        plan = self.plan
        have_results = plan is not None and plan.run_id is not None
        variant = "secondary" if have_results else "primary"
        if self.run_btn.property("variant") != variant:
            self.run_btn.setProperty("variant", variant)
            self.run_btn.style().unpolish(self.run_btn)
            self.run_btn.style().polish(self.run_btn)
        self.apply_btn.setVisible(have_results)
        self.groups_btn.setVisible(have_results)
        if plan and have_results and not (self._edited or self._loading or self.gws.busy):
            totals = plan.totals
            self.selected_label.setText(
                tr("{n} selected", n=f"{totals['candidates']:,}")
                + "  ·  "
                + human_bytes(totals["bytes"])
            )
        else:
            self.selected_label.clear()
        self.run_btn.setEnabled(writable)
        self.scan_btn.setEnabled(self.gws.can_write)
        self.apply_btn.setEnabled(
            bool(
                writable
                and not self._edited
                and plan
                and plan.run_id is not None
                and any(
                    report.count and self.cards[report.category].enabled_box.isChecked()
                    for report in plan.categories
                )
            )
        )
        self.live_btn.setVisible(bool(plan and plan.live_photos["count"]))
        self.videos_btn.setVisible(bool(plan and plan.large_videos))
        self.videos.setVisible(self.videos_btn.isChecked() and bool(plan and plan.large_videos))
        self.live_btn.setEnabled(writable)
        self.groups_btn.setEnabled(bool(plan and plan.run_id is not None and not self._edited))
        self.options_btn.setEnabled(self._initialized)
        self.options.setEnabled(not self.gws.read_only and not self.gws.busy and not self._loading)
        for card in self.cards.values():
            card.enabled_box.setEnabled(writable)
        job = self._current_job()
        self.pause_btn.setVisible(job is not None and self.gws.job("scan") is None)
        self.cancel_btn.setVisible(job is not None)
        self.pause_btn.setText(tr("Resume") if job and job.control.paused else tr("Pause"))
        if (
            self._active
            and self._edited
            and self.gws.can_write
            and not self._rules_timer.isActive()
        ):
            self._rules_timer.start()

    def _set_progress(self, message: str) -> None:
        self.progress_label.setText(message)
        self.progress_label.setVisible(bool(message))

    def on_progress(self, kind: str, _data: dict) -> None:
        if kind == "recompute":
            self._set_progress(tr("Updating suggestions"))

    def on_finished(self, kind: str, result: Any) -> None:
        if kind == "apply" and result is not None:
            self._set_progress(
                tr(
                    "Moved {items} item(s) ({size}) to Review.",
                    items=result.items,
                    size=human_bytes(result.bytes),
                )
            )
        elif kind == "recompute" or (kind == "scan" and result is not None):
            self._set_progress("")
        elif kind in ANALYSIS_JOBS:
            self._set_progress(tr("Done") if result is not None else tr("Cancelled"))
        self.refresh_plan()

    def on_failed(self, _kind: str, message: str) -> None:
        self._set_progress(message)
        self.refresh_plan()

    def _refresh_after_action(self, _tag: Any, _payload: Any) -> None:
        if self._active:
            self.refresh_plan()
