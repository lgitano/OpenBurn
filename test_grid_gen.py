"""
OpenBurn - Automated Material Test Matrix Generator
Builds a labeled Power x Speed calibration grid where each test tile is
assigned a distinct layer color with its corresponding cut/engrave settings.
"""

from PySide6.QtWidgets import (
    QDialog, QFormLayout, QSpinBox, QDoubleSpinBox, QComboBox, QDialogButtonBox
)
from shapes import VectorShapeItem, build_rect_points, build_text_polylines


class MaterialTestDialog(QDialog):
    """Configuration dialog for Power x Speed test grid parameters."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Material-Lasertest Generator")
        form = QFormLayout(self)

        self.mode = QComboBox()
        self.mode.addItems(["Fill (Gravur-Test)", "Line (Schnitt-Test)"])

        self.cols = QSpinBox(); self.cols.setRange(2, 10); self.cols.setValue(5)
        self.rows = QSpinBox(); self.rows.setRange(2, 10); self.rows.setValue(5)
        self.size = QDoubleSpinBox(); self.size.setRange(3.0, 30.0); self.size.setValue(8.0); self.size.setSuffix(" mm")

        self.pwr_min = QDoubleSpinBox(); self.pwr_min.setRange(1, 100); self.pwr_min.setValue(20); self.pwr_min.setSuffix(" %")
        self.pwr_max = QDoubleSpinBox(); self.pwr_max.setRange(1, 100); self.pwr_max.setValue(100); self.pwr_max.setSuffix(" %")
        self.spd_min = QSpinBox(); self.spd_min.setRange(50, 20000); self.spd_min.setValue(500); self.spd_min.setSuffix(" mm/m")
        self.spd_max = QSpinBox(); self.spd_max.setRange(50, 20000); self.spd_max.setValue(3000); self.spd_max.setSuffix(" mm/m")

        for lbl, w in [
            ("Test-Modus:", self.mode), ("Spalten (Power):", self.cols), ("Zeilen (Speed):", self.rows),
            ("Feldgröße:", self.size), ("Power Min:", self.pwr_min), ("Power Max:", self.pwr_max),
            ("Speed Min:", self.spd_min), ("Speed Max:", self.spd_max)
        ]:
            form.addRow(lbl, w)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)


def generate_material_test(scene, settings_widget, parent) -> None:
    """Populates the canvas and layer table with a Power x Speed test matrix."""
    dlg = MaterialTestDialog(parent)
    if not dlg.exec():
        return

    cols, rows, sz = dlg.cols.value(), dlg.rows.value(), dlg.size.value()
    gap = 2.5
    op_mode = "fill" if dlg.mode.currentIndex() == 0 else "line"
    ox, oy = 30.0, 30.0

    # Dedicated low-power layer for axis labels
    lbl_color = "#000000"
    settings_widget.layers[lbl_color] = {
        "mode": "line", "speed": 2000, "power": 25.0, "passes": 1, "z_step": 0.0, "kerf": 0.0, "interval": 0.1
    }

    for r in range(rows):
        spd = int(dlg.spd_min.value() + (r / max(1, rows - 1)) * (dlg.spd_max.value() - dlg.spd_min.value()))
        t_spd = VectorShapeItem("text", lbl_color)
        t_spd.set_polylines(build_text_polylines(f"{spd}", ox - 22, oy + r * (sz + gap) + sz * 0.7, 3.2))
        scene.addItem(t_spd)

        for c in range(cols):
            pwr = round(dlg.pwr_min.value() + (c / max(1, cols - 1)) * (dlg.pwr_max.value() - dlg.pwr_min.value()), 1)
            if r == 0:
                t_pwr = VectorShapeItem("text", lbl_color)
                t_pwr.set_polylines(build_text_polylines(f"{int(pwr)}%", ox + c * (sz + gap), oy - 2, 3.2))
                scene.addItem(t_pwr)

            hex_c = f"#{(r * 25 + 20):02x}{(c * 25 + 40):02x}cc"
            settings_widget.layers[hex_c] = {
                "mode": op_mode, "speed": spd, "power": pwr, "passes": 1, "z_step": 0.0, "kerf": 0.0, "interval": 0.12
            }
            box = VectorShapeItem("rect", hex_c)
            x1, y1 = ox + c * (sz + gap), oy + r * (sz + gap)
            box.set_polylines(build_rect_points(x1, y1, x1 + sz, y1 + sz))
            scene.addItem(box)

    settings_widget._refresh_table()

