"""
OpenBurn - SMD Solder Stencil Optimizer
Shrinks individual SMD pad apertures inward by a precise millimeter offset
to compensate for laser kerf and solder paste squeeze-out, rendering crisp
cosmetic outlines without altering pad spacing.
"""

from shapely.geometry import Polygon
from PySide6.QtCore import Qt
from PySide6.QtGui import QPen, QColor
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QDoubleSpinBox, QDialogButtonBox, QMessageBox
)
from shapes import VectorShapeItem
from svg_item import TransformableSvgItem
from svg_parser import extract_svg_layers

class StencilDialog(QDialog):
    """Dialog for configuring SMD pad inward shrink and optional corner radius."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SMD Solder-Stencil Optimizer")
        form = QFormLayout(self)

        self.shrink_spin = QDoubleSpinBox()
        self.shrink_spin.setRange(-0.25, 0.25)
        self.shrink_spin.setDecimals(3)
        self.shrink_spin.setSingleStep(0.005)
        self.shrink_spin.setValue(0.025)
        self.shrink_spin.setSuffix(" mm")

        self.radius_spin = QDoubleSpinBox()
        self.radius_spin.setRange(0.0, 0.20)
        self.radius_spin.setDecimals(3)
        self.radius_spin.setSingleStep(0.005)
        self.radius_spin.setValue(0.000)
        self.radius_spin.setSuffix(" mm")

        form.addRow("Pad Shrink (Inward Offset):", self.shrink_spin)
        form.addRow("Corner Fillet (Optional):", self.radius_spin)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

def _shrink_pads(polylines: list, shrink: float, radius: float) -> list:
    """Offsets each closed pad contour individually around its own center."""
    out = []
    for coords in polylines:
        if len(coords) < 3:
            continue
        poly = Polygon(coords)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if shrink != 0:
            poly = poly.buffer(-shrink, join_style=2, mitre_limit=5.0)
        if radius > 0 and not poly.is_empty:
            poly = poly.buffer(-radius, join_style=1).buffer(radius, join_style=1)
        if not poly.is_empty:
            geoms = [poly] if poly.geom_type == "Polygon" else list(poly.geoms)
            for g in geoms:
                if g.geom_type == "Polygon":
                    out.append(list(g.exterior.coords))
    return out

def _make_crisp_stencil_item(polylines: list, color: str) -> VectorShapeItem:
    """Creates a VectorShapeItem with a 1px cosmetic pen so tiny SMD pads stay sharp."""
    item = VectorShapeItem("stencil", color)
    item.setBrush(Qt.NoBrush)
    pen = QPen(QColor(color), 0)
    pen.setCosmetic(True)  # Always 1px wide on screen regardless of zoom level
    item.setPen(pen)
    item.set_polylines(polylines)
    return item

def optimize_selected_stencil(scene, parent=None) -> str | None:
    """Shrinks selected SMD pads in-place while preserving exact pad centers."""
    selected = [
        i for i in scene.selectedItems()
        if isinstance(i, (VectorShapeItem, TransformableSvgItem))
    ]
    if not selected:
        QMessageBox.information(
            parent,
            "SMD Solder-Stencil Optimizer",
            "Please select at least one shape or imported SVG on the bed first."
        )
        return None

    dlg = StencilDialog(parent)
    if not dlg.exec():
        return None

    shrink = dlg.shrink_spin.value()
    radius = dlg.radius_spin.value()
    last_color = None

    for item in selected:
        if isinstance(item, VectorShapeItem):
            new_polys = _shrink_pads(item.get_scene_polylines(), shrink, radius)
            if new_polys:
                item.setPos(0, 0)
                item.setRotation(0)
                item.setScale(1.0)
                item.setBrush(Qt.NoBrush)
                pen = QPen(QColor(item.color_hex), 0)
                pen.setCosmetic(True)
                item.setPen(pen)
                item.set_polylines(new_polys)
                last_color = item.color_hex

        elif isinstance(item, TransformableSvgItem):
            orig_rect = item.mapRectToScene(item.boundingRect())
            layers = extract_svg_layers(item.filepath, item)

            all_pts = [pt for polys in layers.values() for poly in polys for pt in poly]
            if not all_pts:
                continue
            minx, miny = min(p[0] for p in all_pts), min(p[1] for p in all_pts)
            maxx, maxy = max(p[0] for p in all_pts), max(p[1] for p in all_pts)
            sx = orig_rect.width() / max(1e-6, maxx - minx)
            sy = orig_rect.height() / max(1e-6, maxy - miny)

            scene.removeItem(item)
            for color, polys in layers.items():
                norm_polys = [
                    [(orig_rect.left() + (x - minx) * sx, orig_rect.top() + (y - miny) * sy) for x, y in poly]
                    for poly in polys
                ]
                new_polys = _shrink_pads(norm_polys, shrink, radius)
                if new_polys:
                    vec_item = _make_crisp_stencil_item(new_polys, color)
                    scene.addItem(vec_item)
                    vec_item.setSelected(True)
                    last_color = color

    return last_color

