"""
OpenBurn - Transformable SVG Canvas Item
Wraps QGraphicsSvgItem to automatically normalize physical millimeter scaling
and support mouse-based dragging, Ctrl+drag scaling, and Alt/Right-click rotation
with optional Shift-key angle/ratio snapping.
"""

import math
from PySide6.QtSvgWidgets import QGraphicsSvgItem
from PySide6.QtCore import Qt
from svg_parser import get_svg_exact_scale


class TransformableSvgItem(QGraphicsSvgItem):
    """Interactive SVG graphics item calibrated to 1:1 physical millimeters."""

    def __init__(self, filepath: str):
        super().__init__(filepath)
        self.filepath = filepath
        self.setFlags(QGraphicsSvgItem.ItemIsMovable | QGraphicsSvgItem.ItemIsSelectable)

        # Normalize Qt's internal pixel dimensions to exact millimeters
        rect = self.boundingRect()
        mm_scale = get_svg_exact_scale(filepath, rect.width())
        self.setScale(mm_scale)
        self.setTransformOriginPoint(rect.width() / 2, rect.height() / 2)

        self.mode = None
        self.start_pos = None
        self.start_angle = 0.0
        self.start_scale = mm_scale

    def mousePressEvent(self, event) -> None:
        mods = event.modifiers()
        if event.button() == Qt.RightButton or (mods & Qt.AltModifier):
            self.mode = "rotate"
        elif mods & Qt.ControlModifier:
            self.mode = "scale"
        else:
            self.mode = "move"

        self.start_pos = event.scenePos()
        self.start_angle = self.rotation()
        self.start_scale = self.scale()

        if self.mode == "move":
            if mods & Qt.ShiftModifier:
                self.setSelected(not self.isSelected())
                event.accept()
                return
            super().mousePressEvent(event)
        else:
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        snap = bool(event.modifiers() & Qt.ShiftModifier)
        if self.mode == "rotate":
            center = self.mapToScene(self.transformOriginPoint())
            a1 = math.atan2(self.start_pos.y() - center.y(), self.start_pos.x() - center.x())
            a2 = math.atan2(event.scenePos().y() - center.y(), event.scenePos().x() - center.x())
            ang = self.start_angle + math.degrees(a2 - a1)
            self.setRotation(round(ang / 15.0) * 15.0 if snap else ang)
        elif self.mode == "scale":
            diff_x = event.scenePos().x() - self.start_pos.x()
            ratio = max(0.05, 1.0 + (diff_x / 100.0))
            if snap:
                ratio = max(0.1, round(ratio * 10.0) / 10.0)
            self.setScale(self.start_scale * ratio)
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self.mode == "move":
            super().mouseReleaseEvent(event)
        self.mode = None

