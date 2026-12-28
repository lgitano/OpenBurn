"""
OpenBurn - Raster Image Engraver
Loads PNG/JPG/BMP images, composites transparent alpha channels onto a white
background, converts to 8-bit grayscale, applies Floyd-Steinberg dithering,
and generates bidirectional scanline G-code with overscanning.
"""

from PySide6.QtWidgets import QGraphicsPixmapItem
from PySide6.QtGui import QPixmap, QImage, QPainter
from PySide6.QtCore import Qt
from halftone import floyd_steinberg_dither

class RasterImageItem(QGraphicsPixmapItem):
    """Canvas item holding a grayscale image scaled to physical millimeters."""

    def __init__(self, filepath: str, width_mm: float = 60.0):
        super().__init__()
        self.filepath = filepath

        raw = QImage(filepath)
        # Composite transparent pixels onto white so alpha=0 does not burn black
        white_bg = QImage(raw.size(), QImage.Format_RGB32)
        white_bg.fill(Qt.white)
        painter = QPainter(white_bg)
        painter.drawImage(0, 0, raw)
        painter.end()

        self.qimg = white_bg.convertToFormat(QImage.Format_Grayscale8)
        pm = QPixmap.fromImage(self.qimg)
        self.setPixmap(pm)
        self.setFlags(QGraphicsPixmapItem.ItemIsMovable | QGraphicsPixmapItem.ItemIsSelectable)
        if pm.width() > 0:
            self.setScale(width_mm / pm.width())

def generate_raster_gcode(item: RasterImageItem, cfg: dict, machine_cfg: dict) -> str:
    """Generates row-by-row variable-power G-code with overscan lead-in/out."""
    rect = item.mapRectToScene(item.boundingRect())
    step_y = cfg.get("interval", 0.12)
    overscan = cfg.get("overscan", 2.5)
    speed = cfg["speed"]
    max_power = (cfg["power"] / 100.0) * machine_cfg["s_max"]
    bed_h = machine_cfg["bed_height"]
    flip_y = machine_cfg["origin"] == "bottom_left"

    cols = max(2, int(rect.width() / step_y))
    rows = max(2, int(rect.height() / step_y))
    scaled = item.qimg.scaled(cols, rows, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    if cfg.get("dither", True):
        scaled = floyd_steinberg_dither(scaled)

    lines = [f"\n; --- Raster Image ({cols}x{rows} px | Overscan {overscan}mm) ---"]
    for r in range(rows):
        y_scene = rect.top() + (r * step_y)
        my = (bed_h - y_scene) if flip_y else y_scene
        x_range = range(cols) if r % 2 == 0 else range(cols - 1, -1, -1)
        dir_sign = 1 if r % 2 == 0 else -1

        # Rapid move to overscan lead-in position with laser off
        start_x = rect.left() + (x_range[0] * step_y) - (dir_sign * overscan)
        lines.append(f"G0 X{start_x:.3f} Y{my:.3f} S0")

        for c in x_range:
            gray = scaled.pixelColor(c, r).red()  # 0 = black (100%), 255 = white (0%)
            pwr = ((255 - gray) / 255.0) * max_power
            px = rect.left() + (c * step_y)
            p_str = f"{pwr:.3f}" if machine_cfg["s_max"] <= 1.0 else str(int(round(pwr)))
            lines.append(f"G1 X{px:.3f} Y{my:.3f} F{speed} S{p_str}")

        # Decelerate beyond image edge with laser off
        end_x = rect.left() + (x_range[-1] * step_y) + (dir_sign * overscan)
        lines.append(f"G1 X{end_x:.3f} Y{my:.3f} F{speed} S0")

    return "\n".join(lines)

