"""
OpenBurn - G-Code Importer
Parses existing .nc / .gcode / .ngc files into visual canvas paths and raw
polyline segments so imported toolpaths can be inspected, moved, or re-exported.
"""

import re
from PySide6.QtWidgets import QGraphicsPathItem
from PySide6.QtGui import QPainterPath, QPen, QColor


class GCodeCanvasItem(QGraphicsPathItem):
    """Canvas item representing imported G0/G1 toolpath moves."""

    def __init__(self, filepath: str, machine_cfg: dict):
        super().__init__()
        self.filepath = filepath
        self.paths_data: list[list[tuple[float, float]]] = []
        self.setFlags(QGraphicsPathItem.ItemIsMovable | QGraphicsPathItem.ItemIsSelectable)

        painter_path = QPainterPath()
        cur_x, cur_y = 0.0, 0.0
        current_poly: list[tuple[float, float]] = []

        bed_h = machine_cfg["bed_height"]
        flip_y = machine_cfg["origin"] == "bottom_left"

        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for raw_line in f:
                line = raw_line.split(";")[0].strip().upper()
                if not line:
                    continue

                x_match = re.search(r"X([+-]?\d*\.?\d+)", line)
                y_match = re.search(r"Y([+-]?\d*\.?\d+)", line)

                new_x = float(x_match.group(1)) if x_match else cur_x
                new_y = float(y_match.group(1)) if y_match else cur_y

                canvas_x = new_x
                canvas_y = (bed_h - new_y) if flip_y else new_y

                if line.startswith("G0"):
                    if len(current_poly) >= 2:
                        self.paths_data.append(current_poly)
                    current_poly = [(canvas_x, canvas_y)]
                    painter_path.moveTo(canvas_x, canvas_y)
                elif line.startswith("G1"):
                    if not current_poly:
                        current_poly.append((cur_x, (bed_h - cur_y) if flip_y else cur_y))
                    current_poly.append((canvas_x, canvas_y))
                    painter_path.lineTo(canvas_x, canvas_y)

                cur_x, cur_y = new_x, new_y

        if len(current_poly) >= 2:
            self.paths_data.append(current_poly)

        self.setPath(painter_path)
        self.setPen(QPen(QColor("#ff9900"), 0.3))

