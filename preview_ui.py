"""
OpenBurn - G-Code Toolpath Simulator & Runtime Estimator
Parses generated G-code into cut (G1) and rapid travel (G0) segments,
estimates total execution time, and renders an interactive scrubbable preview.
"""

import re
import math
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGraphicsView, QGraphicsScene,
    QLabel, QSlider, QCheckBox
)
from PySide6.QtGui import QPen, QColor, QPainter
from PySide6.QtCore import Qt


class PreviewDialog(QDialog):
    """Modal preview window displaying cut paths, rapid moves, and time estimates."""

    def __init__(self, gcode_text: str, machine_cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("OpenBurn - Toolpath Preview")
        self.resize(900, 700)
        self.segments: list[tuple[bool, float, float, float, float]] = []
        self.total_time_sec = 0.0
        self.cut_dist = 0.0
        self.rapid_dist = 0.0

        self._parse_gcode(gcode_text, machine_cfg)

        layout = QVBoxLayout(self)

        # Summary metrics bar
        info_row = QHBoxLayout()
        mins, secs = divmod(int(self.total_time_sec), 60)
        self.stats_lbl = QLabel(
            f"<b>Geschätzte Zeit:</b> {mins:02d}:{secs:02d} min  |  "
            f"<b>Laserweg:</b> {self.cut_dist:.1f} mm  |  "
            f"<b>Eilgang:</b> {self.rapid_dist:.1f} mm"
        )
        self.show_rapids = QCheckBox("Eilgänge (G0) anzeigen")
        self.show_rapids.setChecked(True)
        self.show_rapids.toggled.connect(self._redraw)
        info_row.addWidget(self.stats_lbl)
        info_row.addStretch()
        info_row.addWidget(self.show_rapids)
        layout.addLayout(info_row)

        # Toolpath graphics view
        self.scene = QGraphicsScene(0, 0, machine_cfg["bed_width"], machine_cfg["bed_height"])
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.Antialiasing)
        self.view.setBackgroundBrush(QColor("#141414"))
        self.view.scale(1.6, 1.6)
        layout.addWidget(self.view)

        # Scrub slider to step through job execution
        slider_row = QHBoxLayout()
        slider_row.addWidget(QLabel("Simulation:"))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, len(self.segments))
        self.slider.setValue(len(self.segments))
        self.slider.valueChanged.connect(self._redraw)
        slider_row.addWidget(self.slider)
        layout.addLayout(slider_row)

        self._redraw()

    def _parse_gcode(self, gcode_text: str, cfg: dict) -> None:
        """Extracts G0/G1 vectors and accumulates travel distance and estimated time."""
        cx, cy = 0.0, 0.0
        feed = 1200.0
        rapid_feed = 4000.0
        bed_h = cfg["bed_height"]
        flip_y = cfg["origin"] == "bottom_left"

        for raw in gcode_text.splitlines():
            line = raw.split(";")[0].strip().upper()
            if not line:
                continue
            xm = re.search(r"X([+-]?\d*\.?\d+)", line)
            ym = re.search(r"Y([+-]?\d*\.?\d+)", line)
            fm = re.search(r"F(\d*\.?\d+)", line)
            if fm:
                feed = max(1.0, float(fm.group(1)))

            nx = float(xm.group(1)) if xm else cx
            ny = float(ym.group(1)) if ym else cy
            dist = math.hypot(nx - cx, ny - cy)

            if line.startswith("G0") and dist > 0:
                sy1 = (bed_h - cy) if flip_y else cy
                sy2 = (bed_h - ny) if flip_y else ny
                self.segments.append((False, cx, sy1, nx, sy2))
                self.rapid_dist += dist
                self.total_time_sec += (dist / rapid_feed) * 60.0
            elif line.startswith("G1") and dist > 0:
                sy1 = (bed_h - cy) if flip_y else cy
                sy2 = (bed_h - ny) if flip_y else ny
                self.segments.append((True, cx, sy1, nx, sy2))
                self.cut_dist += dist
                self.total_time_sec += (dist / feed) * 60.0

            cx, cy = nx, ny

    def _redraw(self) -> None:
        self.scene.clear()
        self.scene.addRect(self.scene.sceneRect(), QPen(QColor("#555555"), 0.5))

        pen_cut = QPen(QColor("#00e5ff"), 0.25)
        pen_rapid = QPen(QColor("#ff4444"), 0.2, Qt.DashLine)
        show_r = self.show_rapids.isChecked()
        limit = self.slider.value()

        for is_cut, x1, y1, x2, y2 in self.segments[:limit]:
            if is_cut:
                self.scene.addLine(x1, y1, x2, y2, pen_cut)
            elif show_r:
                self.scene.addLine(x1, y1, x2, y2, pen_rapid)

