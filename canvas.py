"""
OpenBurn - Interactive 2D Workspace Canvas
Renders the millimeter grid, dynamic origin rulers, live laser crosshair,
CAD-style zoom-under-mouse & middle-click panning, rubber-band multi-selection,
file drag-and-drop, and shape creation.
"""

import os
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene, QInputDialog, QMenu
from arrange_tools import group_selected_items, ungroup_selected_items
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPen, QColor, QPainter
from svg_item import TransformableSvgItem
from shapes import (
    VectorShapeItem, build_rect_points, build_ellipse_points,
    build_polygon_points, build_text_polylines
)

class LaserCanvas(QGraphicsView):
    """Zoomable 2D laser bed view (1 scene unit = 1 millimeter)."""

    shape_created = Signal(str)  # Emits hex color when a new vector shape is finalized
    file_dropped = Signal(str)   # Emits local file path on drag-and-drop
    scene_modified = Signal()    # Emits when items are created, moved, or deleted

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self.laser_pos: tuple[float, float] | None = None
        self.active_tool = "select"
        self.active_color = "#000000"
        self.polygon_sides = 6
        self.draw_start, self.temp_item, self.poly_points = None, None, []
        self._pan_start = None

        self.scene = QGraphicsScene(0, 0, cfg["bed_width"], cfg["bed_height"])
        self.setScene(self.scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setViewportMargins(28, 28, 0, 0)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setAcceptDrops(True)

        # CAD-style zoom centered on cursor position (like FreeCAD / QCad)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.scale(1.8, 1.8)

    def apply_config(self, cfg: dict) -> None:
        self.cfg = cfg
        self.scene.setSceneRect(0, 0, cfg["bed_width"], cfg["bed_height"])
        self.viewport().update()

    def set_tool(self, tool_name: str) -> None:
        self.active_tool = tool_name
        self.poly_points.clear()
        self.temp_item = None
        if tool_name == "select":
            self.setDragMode(QGraphicsView.RubberBandDrag)
            self.setCursor(Qt.ArrowCursor)
        else:
            self.setDragMode(QGraphicsView.NoDrag)
            self.setCursor(Qt.CrossCursor)

    def set_active_color(self, color_hex: str) -> None:
        self.active_color = color_hex
        changed = False
        for item in self.scene.selectedItems():
            if isinstance(item, VectorShapeItem):
                item.set_layer_color(color_hex)
                self.shape_created.emit(color_hex)
                changed = True
        if changed:
            self.scene_modified.emit()

    def delete_selected(self) -> None:
        items = self.scene.selectedItems()
        if not items:
            return
        for item in items:
            self.scene.removeItem(item)
        self.scene_modified.emit()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.isfile(path):
                self.file_dropped.emit(path)
        event.acceptProposedAction()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete_selected()
        elif event.key() == Qt.Key_Escape:
            self._finish_polyline()
            self.set_tool("select")
        else:
            super().keyPressEvent(event)

    def _finish_polyline(self) -> None:
        if self.temp_item and len(self.poly_points) >= 2:
            self.temp_item.set_polylines([self.poly_points])
            self.shape_created.emit(self.active_color)
            self.scene_modified.emit()
        elif self.temp_item:
            self.scene.removeItem(self.temp_item)
        self.temp_item, self.poly_points = None, []

    def mousePressEvent(self, event) -> None:
        # Middle mouse button pans the canvas smoothly like FreeCAD / QCad
        if event.button() == Qt.MiddleButton:
            self._pan_start = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return

        if self.active_tool == "select":
            return super().mousePressEvent(event)

        pt = self.mapToScene(event.pos())
        if self.active_tool == "line":
            if event.button() == Qt.RightButton:
                return self._finish_polyline()
            if not self.temp_item:
                self.temp_item = VectorShapeItem("line", self.active_color)
                self.scene.addItem(self.temp_item)
            self.poly_points.append((pt.x(), pt.y()))
            self.temp_item.set_polylines([self.poly_points])
        elif self.active_tool == "text" and event.button() == Qt.LeftButton:
            txt, ok = QInputDialog.getText(self, "Vector Text", "Enter text:")
            if ok and txt.strip():
                sz, ok2 = QInputDialog.getDouble(self, "Font Size", "Height (mm):", 12.0, 2.0, 200.0, 1)
                if ok2:
                    polys = build_text_polylines(txt.strip(), pt.x(), pt.y(), sz)
                    if polys:
                        item = VectorShapeItem("text", self.active_color)
                        item.set_polylines(polys)
                        self.scene.addItem(item)
                        self.shape_created.emit(self.active_color)
                        self.scene_modified.emit()
        elif event.button() == Qt.LeftButton:
            self.draw_start = pt
            self.temp_item = VectorShapeItem(self.active_tool, self.active_color)
            self.scene.addItem(self.temp_item)

    def mouseMoveEvent(self, event) -> None:
        if self._pan_start is not None:
            delta = event.pos() - self._pan_start
            self._pan_start = event.pos()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            event.accept()
            return

        if self.active_tool == "select":
            return super().mouseMoveEvent(event)
        pt = self.mapToScene(event.pos())
        if self.active_tool == "line" and self.temp_item and self.poly_points:
            self.temp_item.set_polylines([self.poly_points + [(pt.x(), pt.y())]])
        elif self.draw_start and self.temp_item:
            x1, y1, x2, y2 = self.draw_start.x(), self.draw_start.y(), pt.x(), pt.y()
            if event.modifiers() & Qt.ShiftModifier:
                side = max(abs(x2 - x1), abs(y2 - y1))
                x2 = x1 + (side if x2 >= x1 else -side)
                y2 = y1 + (side if y2 >= y1 else -side)
            builders = {
                "rect": lambda: build_rect_points(x1, y1, x2, y2),
                "ellipse": lambda: build_ellipse_points(x1, y1, x2, y2),
                "polygon": lambda: build_polygon_points(x1, y1, x2, y2, self.polygon_sides),
            }
            if self.active_tool in builders:
                self.temp_item.set_polylines(builders[self.active_tool]())

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MiddleButton and self._pan_start is not None:
            self._pan_start = None
            self.setCursor(Qt.ArrowCursor if self.active_tool == "select" else Qt.CrossCursor)
            event.accept()
            return

        if self.active_tool == "select":
            super().mouseReleaseEvent(event)
            if self.scene.selectedItems():
                self.scene_modified.emit()
            return

        if self.active_tool in ("rect", "ellipse", "polygon") and self.temp_item:
            if self.temp_item.boundingRect().width() < 0.5:
                self.scene.removeItem(self.temp_item)
            else:
                self.shape_created.emit(self.active_color)
                self.scene_modified.emit()
            self.temp_item, self.draw_start = None, None

    def set_laser_position(self, x_mm: float, y_mm: float) -> None:
        """Updates real-time laser head coordinates for the crosshair overlay."""
        self.laser_pos = (x_mm, y_mm)
        self.viewport().update()

    def drawBackground(self, painter: QPainter, rect) -> None:
        painter.fillRect(self.sceneRect(), QColor(self.cfg["canvas_bg"]))
        w, h = int(self.sceneRect().width()), int(self.sceneRect().height())
        c_maj, c_min = QColor(self.cfg["grid_major"]), QColor(self.cfg["grid_minor"])
        for x in range(0, w + 1, 10):
            painter.setPen(QPen(c_maj if x % 50 == 0 else c_min, 0.3))
            painter.drawLine(x, 0, x, h)
        for y in range(0, h + 1, 10):
            painter.setPen(QPen(c_maj if y % 50 == 0 else c_min, 0.3))
            painter.drawLine(0, y, w, y)
        painter.setPen(QPen(QColor("#aa3333"), 0.8))
        painter.drawRect(self.sceneRect())
        oy = h if self.cfg["origin"] == "bottom_left" else 0
        painter.fillRect(-2, oy - 2, 4, 4, QColor("#00ff66"))

    def drawForeground(self, painter: QPainter, rect) -> None:
        w, h = int(self.sceneRect().width()), int(self.sceneRect().height())
        if self.laser_pos is not None:
            lx, ly = self.laser_pos
            sy = (h - ly) if self.cfg["origin"] == "bottom_left" else ly
            painter.setPen(QPen(QColor("#ff3333"), 0.6))
            painter.drawLine(lx - 6, sy, lx + 6, sy)
            painter.drawLine(lx, sy - 6, lx, sy + 6)
            painter.drawEllipse(lx - 3, sy - 3, 6, 6)

        painter.resetTransform()
        painter.fillRect(0, 0, self.width(), 28, QColor("#252526"))
        painter.fillRect(0, 0, 28, self.height(), QColor("#252526"))
        painter.setPen(QColor("#cccccc"))
        for mm in range(0, w + 1, 50):
            pt = self.mapFromScene(mm, 0)
            if 28 <= pt.x() <= self.width():
                painter.drawLine(pt.x(), 18, pt.x(), 28)
                painter.drawText(pt.x() + 2, 15, str(mm))
        for mm in range(0, h + 1, 50):
            pt = self.mapFromScene(0, (h - mm) if self.cfg["origin"] == "bottom_left" else mm)
            if 28 <= pt.y() <= self.height():
                painter.drawLine(18, pt.y(), 28, pt.y())
                painter.drawText(2, pt.y() - 2, str(mm))

    def wheelEvent(self, event) -> None:
        zoom = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(zoom, zoom)

    def load_svg(self, filepath: str) -> TransformableSvgItem:
        item = TransformableSvgItem(filepath)
        self.scene.addItem(item)
        return item

    def duplicate_selected(self, offset_mm: float = 10.0) -> None:
        """Duplicates selected VectorShapeItems with a slight offset."""
        items = [i for i in self.scene.selectedItems() if isinstance(i, VectorShapeItem)]
        if not items:
            return
        self.scene.clearSelection()
        for src in items:
            clone = VectorShapeItem(src.shape_type, src.color_hex)
            clone.set_polylines(src.raw_polylines)
            clone.setScale(src.scale())
            clone.setRotation(src.rotation())
            clone.setPos(src.pos().x() + offset_mm, src.pos().y() + offset_mm)
            self.scene.addItem(clone)
            clone.setSelected(True)
        self.scene_modified.emit()

    def zoom_to_fit(self) -> None:
        """Fits the entire laser bed cleanly inside the viewport."""
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)

    def contextMenuEvent(self, event) -> None:
        """Opens a context menu on right-click when in Select mode."""
        if self.active_tool != "select":
            return

        clicked_item = self.itemAt(event.pos())
        if clicked_item and not clicked_item.isSelected():
            self.scene.clearSelection()
            clicked_item.setSelected(True)

        selected = self.scene.selectedItems()
        menu = QMenu(self)

        if selected:
            menu.addAction("Duplicate (+10 mm)", self.duplicate_selected)
            if len(selected) >= 2:
                menu.addAction("Group Selected", lambda: group_selected_items(self.scene))
            menu.addAction("Ungroup", lambda: ungroup_selected_items(self.scene))

            color_menu = menu.addMenu("Assign Layer Color")
            for hex_c, label in [
                ("#000000", "00 - Black"), ("#0000ff", "01 - Blue"),
                ("#ff0000", "02 - Red"), ("#00aa00", "03 - Green"),
                ("#ff8800", "04 - Orange")
            ]:
                color_menu.addAction(label, lambda c=hex_c: self.set_active_color(c))

            menu.addSeparator()
            menu.addAction("Delete", self.delete_selected)
            menu.addSeparator()

        menu.addAction("Select All", lambda: [it.setSelected(True) for it in self.scene.items()])
        menu.addAction("Zoom to Fit Bed", self.zoom_to_fit)
        menu.exec(event.globalPos())

