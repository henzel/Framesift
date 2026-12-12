"""Shared controls for the single-image and comparison views."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from framesift.gui.i18n import tr
from framesift.gui.ui import button, label


class EmptyReview(QWidget):
    """Offer a way back to the source of the review queue."""

    def __init__(self, destination: str, symbol: str):
        super().__init__()
        self.message = label("", "section", wrap=True)
        self.message.setMaximumWidth(375)
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.action = button(destination, variant="primary", symbol=symbol)
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.addStretch(1)
        layout.addWidget(self.message, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.action, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        self.hide()


def review_button(
    name: str, hint: str, *, variant: str = "quiet", symbol: str = "", key: str = ""
) -> QPushButton:
    """Keep keyboard focus on the review surface after a mouse click."""
    widget = button("" if symbol else name, variant=variant, symbol=symbol)
    if symbol:
        widget.setFixedWidth(34)
    elif key:
        widget.setText(f"{tr(name)}   {key}")
    widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    widget.setAccessibleName(tr(name))
    widget.setToolTip(tr(hint))
    widget.setAccessibleDescription(tr(hint))
    return widget
