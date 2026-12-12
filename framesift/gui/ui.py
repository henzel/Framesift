"""Shared presentation for the desktop workspace."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from framesift.gui.i18n import tr
from framesift.gui.theme import is_dark

PAGE_MARGIN = 22


def application_icon() -> QIcon:
    return QIcon(str(Path(__file__).with_name("resources") / "framesift.png"))


def label(text: str = "", role: str = "", *, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(wrap)
    if role:
        widget.setProperty("role", role)
    return widget


class ElidedLabel(QLabel):
    """Keep the original string for accessibility, even in narrow layouts."""

    def paintEvent(self, event) -> None:
        rect = self.contentsRect()
        short = self.fontMetrics().elidedText(
            self.text(), Qt.TextElideMode.ElideMiddle, rect.width()
        )
        if short == self.text():
            super().paintEvent(event)
            return
        painter = QPainter(self)
        painter.setPen(self.palette().windowText().color())
        painter.drawText(rect, self.alignment(), short)
        painter.end()

    def setText(self, text: str) -> None:
        super().setText(text)
        self.setToolTip(text)


def elided_label(text: str = "", role: str = "") -> QLabel:
    widget = ElidedLabel()
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setText(text)
    widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    if role:
        widget.setProperty("role", role)
    return widget


def button(text: str, *, variant: str = "", symbol: str = "") -> QPushButton:
    widget = QPushButton(tr(text))
    widget.setAutoDefault(False)
    if variant:
        widget.setProperty("variant", variant)
    if symbol:
        widget.setProperty("symbol", symbol)
        set_button_icon(widget, is_dark(QApplication.instance()))
    return widget


def set_button_icon(widget: QPushButton, dark: bool) -> None:
    name = widget.property("symbol")
    if name:
        color = {
            "primary": "#ffffff",
            "danger": "#ff8884" if dark else "#bf302d",
        }.get(widget.property("variant"), "#d6dbe4" if dark else "#444b57")
        widget.setIcon(icon(name, QColor(color)))


def search_field(placeholder: str, parent: QWidget) -> QLineEdit:
    field = QLineEdit(parent)
    field.setProperty("role", "search")
    field.setPlaceholderText(tr(placeholder))
    field.setAccessibleName(tr(placeholder))
    field.setClearButtonEnabled(True)
    field.addAction(icon("search", QColor("#818894")), QLineEdit.ActionPosition.LeadingPosition)
    return field


def page(widget: QWidget) -> QVBoxLayout:
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(PAGE_MARGIN, 18, PAGE_MARGIN, 14)
    layout.setSpacing(12)
    return layout


def draw_icon(painter: QPainter, rect: QRectF, name: str, color: QColor) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(rect.topLeft())
    painter.scale(rect.width() / 24, rect.height() / 24)
    painter.setPen(
        QPen(color, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    )
    path = QPainterPath()
    if name == "library":
        path.addRoundedRect(3, 4, 18, 16, 3, 3)
        path.addEllipse(7, 7, 3, 3)
        path.moveTo(4, 17)
        path.lineTo(9, 13)
        path.lineTo(12, 15)
        path.lineTo(16, 11)
        path.lineTo(21, 15)
    elif name == "review":
        path.addRoundedRect(3, 4, 18, 16, 3, 3)
        path.moveTo(8, 12)
        path.lineTo(11, 15)
        path.lineTo(16, 9)
    elif name == "compare":
        path.addRoundedRect(2, 5, 8, 14, 2, 2)
        path.addRoundedRect(14, 5, 8, 14, 2, 2)
    elif name == "analysis":
        path.moveTo(12, 2)
        path.quadTo(13, 11, 22, 12)
        path.quadTo(13, 13, 12, 22)
        path.quadTo(11, 13, 2, 12)
        path.quadTo(11, 11, 12, 2)
    elif name == "history":
        path.addEllipse(3.5, 3.5, 17, 17)
        path.moveTo(12, 7)
        path.lineTo(12, 12)
        path.lineTo(16, 14)
    elif name == "settings":
        for y, x in ((6, 8), (12, 16), (18, 10)):
            path.moveTo(3, y)
            path.lineTo(x - 2, y)
            path.addEllipse(x - 2, y - 2, 4, 4)
            path.moveTo(x + 2, y)
            path.lineTo(21, y)
    elif name == "trash":
        path.moveTo(4, 6)
        path.lineTo(20, 6)
        path.moveTo(9, 6)
        path.lineTo(9, 3)
        path.lineTo(15, 3)
        path.lineTo(15, 6)
        path.moveTo(6, 6)
        path.lineTo(7, 20)
        path.lineTo(17, 20)
        path.lineTo(18, 6)
        path.moveTo(11, 10)
        path.lineTo(11, 16)
        path.moveTo(14, 10)
        path.lineTo(14, 16)
    elif name in ("search", "zoom"):
        path.addEllipse(4, 4, 11, 11)
        path.moveTo(14, 14)
        path.lineTo(20, 20)
        if name == "zoom":
            path.moveTo(7, 9.5)
            path.lineTo(12, 9.5)
            path.moveTo(9.5, 7)
            path.lineTo(9.5, 12)
    elif name == "info":
        path.addEllipse(3, 3, 18, 18)
        path.moveTo(11, 11)
        path.lineTo(12, 11)
        path.lineTo(12, 16)
        path.moveTo(12, 7.5)
        path.lineTo(12, 7.7)
    elif name in ("back", "forward"):
        start, end = (15, 8) if name == "back" else (9, 16)
        path.moveTo(start, 5)
        path.lineTo(end, 12)
        path.lineTo(start, 19)
    elif name == "undo":
        path.moveTo(9, 4)
        path.lineTo(3, 10)
        path.lineTo(9, 16)
        path.moveTo(3, 10)
        path.lineTo(14, 10)
        path.quadTo(21, 10, 21, 18)
    elif name == "sidebar":
        path.addRoundedRect(2, 4, 20, 16, 3, 3)
        path.moveTo(9, 4)
        path.lineTo(9, 20)
        for y in (8, 11, 14):
            path.moveTo(5, y)
            path.lineTo(6, y)
    elif name in ("minus", "plus"):
        path.moveTo(5, 12)
        path.lineTo(19, 12)
        if name == "plus":
            path.moveTo(12, 5)
            path.lineTo(12, 19)
    elif name == "refresh":
        path.arcMoveTo(4, 4, 16, 16, 33)
        path.arcTo(4, 4, 16, 16, 33, 308)
        path.moveTo(20, 4)
        path.lineTo(20, 10)
        path.lineTo(14, 10)
    elif name == "play":
        path.moveTo(8, 5)
        path.lineTo(19, 12)
        path.lineTo(8, 19)
        path.closeSubpath()
    else:
        path.moveTo(2.5, 8)
        path.quadTo(2.5, 5, 5, 5)
        path.lineTo(10, 5)
        path.lineTo(12, 7)
        path.lineTo(19, 7)
        path.quadTo(21.5, 7, 21.5, 9.5)
        path.lineTo(21.5, 17)
        path.quadTo(21.5, 19.5, 19, 19.5)
        path.lineTo(5, 19.5)
        path.quadTo(2.5, 19.5, 2.5, 17)
        path.closeSubpath()
    painter.drawPath(path)
    painter.restore()


def icon(name: str, color: QColor, size: int = 17) -> QIcon:
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    draw_icon(painter, QRectF(0, 0, size, size), name, color)
    painter.end()
    return QIcon(pixmap)


def workspace_style(dark: bool) -> str:
    if dark:
        surface, sidebar, panel = "#1c1d20", "#25272c", "#292b30"
        text, secondary, border = "#f4f5f8", "#b2b7c1", "#3b3e46"
        hover, selected, selected_text = "#353840", "#263f60", "#a9d2ff"
        accent, accent_hover, danger = "#146bd2", "#1874dd", "#ff8884"
        disabled, segment, well = "#858a95", "#51545c", "#303239"
    else:
        surface, sidebar, panel = "#fdfdfe", "#f0f2f6", "#f4f5f8"
        text, secondary, border = "#1d2027", "#5d6471", "#dee1e8"
        hover, selected, selected_text = "#e7eaf0", "#dcecff", "#095cbf"
        accent, accent_hover, danger = "#0869d9", "#075fc3", "#bf302d"
        disabled, segment, well = "#747b86", "#ffffff", "#eaecef"
    return f"""
        QWidget#workspace, QStackedWidget#pages, QWidget#scrollContent {{
            background: {surface}; color: {text};
        }}
        QWidget#sidebar {{ background: {sidebar}; border-right: 1px solid {border}; }}
        QWidget#sidebar QLabel {{ background: transparent; }}
        QFrame[role="divider"] {{ background: {border}; border: 0; }}
        QLabel[role="title"] {{ font-size: 22px; font-weight: 700; color: {text}; }}
        QLabel[role="hero"] {{ font-size: 29px; font-weight: 700; color: {text}; }}
        QLabel[role="brand"] {{ font-size: 17px; font-weight: 700; color: {text}; }}
        QLabel[role="section"] {{ font-size: 15px; font-weight: 600; color: {text}; }}
        QLabel[role="context"], QLabel[role="caption"] {{ color: {secondary}; }}
        QLabel[role="caption"] {{ font-size: 12px; }}
        QLabel[role="folderSection"] {{ font-weight: 600; font-size: 12px; color: {secondary}; }}
        QLabel[role="notice"] {{ background: {panel}; color: {text}; border-radius: 9px; padding: 8px 12px; }}
        QLabel[role="error"] {{ color: {danger}; }}
        QWidget#welcome[dragging="true"] {{ background: {selected}; }}
        QToolButton[role="navigation"] {{
            border: 1px solid transparent; background: transparent; border-radius: 9px;
            color: {text}; padding: 6px 9px; text-align: left; font-size: 14px; font-weight: 500;
        }}
        QToolButton[role="navigation"]:hover {{ background: {hover}; }}
        QToolButton[role="navigation"]:checked {{
            background: {accent}; color: white; font-weight: 600;
        }}
        QToolButton[role="navigation"]:focus {{ border-color: {accent}; }}
        QToolButton[role="navigation"]:checked:focus {{ border-color: {selected_text}; }}
        QToolButton[role="navigation"]:disabled {{ color: {disabled}; }}
        QPushButton[variant] {{
            color: {text}; background: {panel}; border: 1px solid {border};
            border-radius: 9px; padding: 6px 11px; min-height: 18px; font-size: 13px;
        }}
        QPushButton[variant]:hover {{ background: {hover}; }}
        QPushButton[variant="primary"] {{
            color: white; background: {accent}; border-color: transparent; font-weight: 600;
        }}
        QPushButton#chooseArchive {{ padding: 10px 24px; font-size: 14px; border-radius: 11px; }}
        QPushButton[variant="primary"]:hover {{ background: {accent_hover}; }}
        QPushButton[variant="quiet"] {{ background: transparent; border-color: transparent; }}
        QPushButton[variant="quiet"]:hover {{ background: {hover}; }}
        QPushButton[variant="quiet"]:checked {{ background: {selected}; color: {selected_text}; }}
        QPushButton[variant="danger"] {{ color: {danger}; }}
        QPushButton[variant]:pressed {{ background: {well}; }}
        QPushButton[variant="primary"]:pressed {{ background: #0853ae; }}
        QPushButton[variant]:focus {{ border-color: {accent}; }}
        QPushButton[variant="primary"]:focus {{ border-color: {selected_text}; }}
        QPushButton[variant]:disabled {{
            background: {panel}; color: {disabled}; border-color: transparent;
        }}
        QPushButton[variant="quiet"]:disabled {{ background: transparent; }}
        QLineEdit[role="search"], QLineEdit[role="path"] {{
            color: {text}; background: {panel}; border: 1px solid {border};
            border-radius: 9px; padding: 6px 9px; selection-background-color: {accent};
            placeholder-text-color: {secondary};
        }}
        QLineEdit[role="search"] {{ background: {well}; border-color: transparent; padding-left: 3px; }}
        QWidget#inspector QLineEdit[role="path"] {{ background: {surface}; }}
        QLineEdit[role="search"]:focus, QLineEdit[role="path"]:focus,
        QWidget#inspector QLineEdit[role="path"]:focus {{ border-color: {accent}; }}
        QWidget#segments {{ background: {well}; border-radius: 9px; }}
        QWidget#segments QPushButton {{
            color: {secondary}; background: transparent; border: 1px solid transparent;
            padding: 3px 12px; min-height: 18px; font-size: 13px; border-radius: 7px;
        }}
        QWidget#segments QPushButton:hover {{ color: {text}; background: {hover}; }}
        QWidget#segments QPushButton:checked {{
            color: {text}; background: {segment}; font-weight: 600;
        }}
        QWidget#segments QPushButton:focus {{ border-color: {accent}; }}
        QTreeView#folders, QListView#gallery, QListWidget#filmstrip, QScrollArea[role="flat"] {{
            border: 0; background: transparent;
        }}
        QTreeView#folders::item {{ border-radius: 7px; min-height: 27px; color: {text}; }}
        QTreeView#folders::item:hover {{ background: {hover}; }}
        QTreeView#folders::item:selected {{ background: {selected}; color: {selected_text}; }}
        QListView#gallery:focus, QTreeView#folders:focus {{ outline: 0; }}
        QWidget#reviewCanvas {{ background: #111214; border-radius: 10px; }}
        QWidget#inspector {{ background: {panel}; border-radius: 12px; }}
        QTableView#history {{
            background: {surface}; alternate-background-color: {panel};
            border: 1px solid {border}; border-radius: 9px; gridline-color: transparent;
            selection-background-color: {selected}; selection-color: {selected_text};
        }}
        QTableView#history::item {{ padding: 0 5px; }}
        QHeaderView::section {{ background: {well}; color: {secondary}; border: 0; padding: 8px 6px; font-weight: 600; }}
        QStatusBar {{ background: {sidebar}; border-top: 1px solid {border}; }}
        QStatusBar::item {{ border: 0; }}
    """
