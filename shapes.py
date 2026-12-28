"""
OpenBurn - Native Vector Shape Primitives
Provides interactive canvas items for rectangles, ellipses, polygons, polylines,
and vectorized text with mouse-based rotation, scaling, and Shift-snapping.
"""

import math
from PySide6.QtWidgets import QGraphicsPathItem
from PySide6.QtGui import QPainterPath, QPen, QColor, QFont
from PySide6.QtCore import Qt, QPointF


class VectorShapeItem(QGraphicsPathItem):
    """Canvas graphics item storing both a Qt display path and raw export polylines."""

    def __init__(self, shape_type: str, color_hex: str = "#000000"):
        super().__init__()
        self.shape_type = shape_type
        self.color_hex = color_hex
        self.raw_polylines: list[list[tuple[float, float]]] = []

        self.setFlags(QGraphicsPathItem.ItemIsMovable | QGraphicsPathItem.ItemIsSelectable)
        self.set_layer_color(color_hex)

        self.mode = None
        self.start_pos = None
        self.start_angle = 0.0
        self.start_scale = 1.0

    def set_layer_color(self, color_hex: str) -> None:
        self.color_hex = color_hex
        self.setPen(QPen(QColor(color_hex), 0.4))

    def set_polylines(self, polylines: list[list[tuple[float, float]]]) -> None:
        """Updates internal geometry and rebuilds the QPainterPath for rendering."""
        self.raw_polylines = polylines
        path = QPainterPath()
        for poly in polylines:
            if not poly:
                continue
            path.moveTo(poly[0][0], poly[0][1])
            for x, y in poly[1:]:
                path.lineTo(x, y)
        self.setPath(path)
        self.setTransformOriginPoint(self.boundingRect().center())

    def get_scene_polylines(self) -> list[list[tuple[float, float]]]:
        """Returns all polylines mapped into scene (bed millimeter) coordinates."""
        result = []
        for poly in self.raw_polylines:
            pts = [(self.mapToScene(QPointF(x, y)).x(), self.mapToScene(QPointF(x, y)).y()) for x, y in poly]
            if len(pts) >= 2:
                result.append(pts)
        return result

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
            # Snap rotation to 15-degree increments when Shift is held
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


def build_rect_points(x1: float, y1: float, x2: float, y2: float) -> list[list[tuple[float, float]]]:
    lx, rx = min(x1, x2), max(x1, x2)
    ty, by = min(y1, y2), max(y1, y2)
    return [[(lx, ty), (rx, ty), (rx, by), (lx, by), (lx, ty)]]


def build_ellipse_points(x1: float, y1: float, x2: float, y2: float, segments: int = 64) -> list[list[tuple[float, float]]]:
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    rx, ry = abs(x2 - x1) / 2.0, abs(y2 - y1) / 2.0
    pts = [(cx + rx * math.cos(2.0 * math.pi * i / segments),
            cy + ry * math.sin(2.0 * math.pi * i / segments)) for i in range(segments + 1)]
    return [pts]


def build_polygon_points(x1: float, y1: float, x2: float, y2: float, sides: int = 6) -> list[list[tuple[float, float]]]:
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    rx, ry = abs(x2 - x1) / 2.0, abs(y2 - y1) / 2.0
    pts = [(cx + rx * math.cos(2.0 * math.pi * i / sides - math.pi / 2.0),
            cy + ry * math.sin(2.0 * math.pi * i / sides - math.pi / 2.0)) for i in range(sides + 1)]
    return [pts]


def build_text_polylines(text: str, x: float, y: float, size_mm: float = 12.0, font_family: str = "Sans Serif") -> list:
    """Converts text glyphs into closed vector subpath polylines for Line or Fill operations."""
    tp = QPainterPath()
    font = QFont(font_family)
    font.setPointSizeF(size_mm)
    tp.addText(x, y, font, text)
    return [[(p.x(), p.y()) for p in sub] for sub in tp.toSubpathPolygons() if len(sub) >= 2]

