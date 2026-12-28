"""
OpenBurn - Grouping & Grid Array Tools
Provides a transformable QGraphicsItemGroup subclass (supporting mouse rotation
and scaling) as well as a Columns x Rows array duplication dialog.
"""

import math
from PySide6.QtWidgets import (
    QGraphicsItemGroup, QDialog, QFormLayout, QSpinBox,
    QDoubleSpinBox, QDialogButtonBox
)
from PySide6.QtCore import Qt
from shapes import VectorShapeItem


class LaserItemGroup(QGraphicsItemGroup):
    """Interactive item group supporting move, Ctrl+drag scale, and Alt/Right-click rotate."""

    def __init__(self):
        super().__init__()
        self.setFlags(QGraphicsItemGroup.ItemIsMovable | QGraphicsItemGroup.ItemIsSelectable)
        self.mode = None
        self.start_pos = None
        self.start_angle = 0.0
        self.start_scale = 1.0

    def mousePressEvent(self, event) -> None:
        mods = event.modifiers()
        if event.button() == Qt.RightButton or (mods & Qt.AltModifier):
            self.mode = "rotate"
        elif mods & Qt.ControlModifier:
            self.mode = "scale"
        else:
            self.mode = "move"
        self.setTransformOriginPoint(self.boundingRect().center())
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


def group_selected_items(scene) -> None:
    """Combines two or more selected canvas items into a single LaserItemGroup."""
    items = scene.selectedItems()
    if len(items) < 2:
        return
    group = LaserItemGroup()
    scene.addItem(group)
    for it in items:
        group.addToGroup(it)
    group.setSelected(True)


def ungroup_selected_items(scene) -> None:
    """Dissolves any selected item groups back into individual items."""
    for item in scene.selectedItems():
        if isinstance(item, QGraphicsItemGroup):
            scene.destroyItemGroup(item)


class GridArrayDialog(QDialog):
    """Modal dialog configuring column/row counts and spacing for grid duplication."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Grid-Array (Raster-Kopien)")
        form = QFormLayout(self)

        self.cols = QSpinBox()
        self.cols.setRange(1, 50)
        self.cols.setValue(3)

        self.rows = QSpinBox()
        self.rows.setRange(1, 50)
        self.rows.setValue(2)

        self.gap_x = QDoubleSpinBox()
        self.gap_x.setRange(-500, 500)
        self.gap_x.setValue(5.0)
        self.gap_x.setSuffix(" mm")

        self.gap_y = QDoubleSpinBox()
        self.gap_y.setRange(-500, 500)
        self.gap_y.setValue(5.0)
        self.gap_y.setSuffix(" mm")

        form.addRow("Spalten (X):", self.cols)
        form.addRow("Zeilen (Y):", self.rows)
        form.addRow("Abstand X:", self.gap_x)
        form.addRow("Abstand Y:", self.gap_y)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)


def create_grid_array(scene, parent_widget) -> None:
    """Duplicates selected VectorShapeItems across a 2D grid."""
    items = [i for i in scene.selectedItems() if isinstance(i, VectorShapeItem)]
    if not items:
        return
    dlg = GridArrayDialog(parent_widget)
    if not dlg.exec():
        return

    cols, rows = dlg.cols.value(), dlg.rows.value()
    gx, gy = dlg.gap_x.value(), dlg.gap_y.value()

    for src in items:
        rect = src.mapRectToScene(src.boundingRect())
        step_x = rect.width() + gx
        step_y = rect.height() + gy
        for r in range(rows):
            for c in range(cols):
                if r == 0 and c == 0:
                    continue
                clone = VectorShapeItem(src.shape_type, src.color_hex)
                clone.set_polylines(src.raw_polylines)
                clone.setScale(src.scale())
                clone.setRotation(src.rotation())
                clone.setPos(src.pos().x() + c * step_x, src.pos().y() + r * step_y)
                scene.addItem(clone)

