"""
OpenBurn - Jog-Pad & Safe Framing Widget
Provides directional X/Y/Z jogging controls (with dynamic Z-axis visibility),
homing ($H), zero-offset (G92), alarm unlock ($X), low-power focus fire,
and Box/Convex-Hull framing.
"""

from shapely.geometry import MultiPoint
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QPushButton, QLabel, QDoubleSpinBox, QSpinBox, QComboBox, QCheckBox
)


class JogPadWidget(QWidget):
    """Directional movement and workspace alignment controls."""

    def __init__(self, worker, get_frame_data_callback, log_callback, has_z_axis: bool = False):
        super().__init__()
        self.worker = worker
        self.get_frame_data_callback = get_frame_data_callback
        self.log = log_callback
        self.fire_on = False
        self.has_z_axis = has_z_axis
        self._z_buttons: list[QPushButton] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox("Jog-Pad & Framing")
        main_box = QVBoxLayout()

        # 3x4 directional button matrix (including diagonals and Z-axis)
        grid = QGridLayout()
        buttons = [
            ("↖", 0, 0, (-1, 1, 0)),  ("↑ Y+", 0, 1, (0, 1, 0)),  ("↗", 0, 2, (1, 1, 0)),  ("Z+", 0, 3, (0, 0, 1)),
            ("← X-", 1, 0, (-1, 0, 0)), ("⌂ Home", 1, 1, None),    ("X+ →", 1, 2, (1, 0, 0)),
            ("↙", 2, 0, (-1, -1, 0)), ("↓ Y-", 2, 1, (0, -1, 0)), ("↘", 2, 2, (1, -1, 0)), ("Z-", 2, 3, (0, 0, -1)),
        ]
        for label, row, col, vec in buttons:
            btn = QPushButton(label)
            btn.setMinimumHeight(30)
            if vec is None:
                btn.clicked.connect(lambda: self.worker.send_command("$H"))
            else:
                btn.clicked.connect(lambda _, v=vec: self.do_jog(*v))
                if vec[2] != 0:
                    self._z_buttons.append(btn)
            grid.addWidget(btn, row, col)
        main_box.addLayout(grid)

        # Jog distance & feedrate inputs
        step_row = QHBoxLayout()
        self.step_spin = QDoubleSpinBox()
        self.step_spin.setRange(0.05, 500.0)
        self.step_spin.setValue(10.0)
        self.step_spin.setSuffix(" mm")

        self.feed_spin = QSpinBox()
        self.feed_spin.setRange(50, 20000)
        self.feed_spin.setValue(2000)
        self.feed_spin.setSuffix(" mm/m")

        step_row.addWidget(QLabel("Schritt:"))
        step_row.addWidget(self.step_spin)
        step_row.addWidget(QLabel("Speed:"))
        step_row.addWidget(self.feed_spin)
        main_box.addLayout(step_row)

        # Quick machine setup actions
        util_row = QHBoxLayout()
        zero_btn = QPushButton("Nullpunkt (G92)")
        unlock_btn = QPushButton("Unlock ($X)")
        self.fire_btn = QPushButton("Test-Laser")
        zero_btn.clicked.connect(self._zero_work_coords)
        unlock_btn.clicked.connect(lambda: self.worker.send_command("$X"))
        self.fire_btn.clicked.connect(self.toggle_test_fire)
        for b in (zero_btn, unlock_btn, self.fire_btn):
            util_row.addWidget(b)
        main_box.addLayout(util_row)

        # Safe framing bar (laser stays OFF unless explicitly checked)
        frame_row = QHBoxLayout()
        self.frame_mode = QComboBox()
        self.frame_mode.addItems(["Box-Frame", "Kontur-Frame"])
        self.frame_laser_chk = QCheckBox("Laser (1%)")
        self.frame_laser_chk.setChecked(False)
        frame_btn = QPushButton("⛶ Frame fahren")
        frame_btn.clicked.connect(self.run_frame)

        frame_row.addWidget(self.frame_mode)
        frame_row.addWidget(self.frame_laser_chk)
        frame_row.addWidget(frame_btn)
        main_box.addLayout(frame_row)

        group.setLayout(main_box)
        layout.addWidget(group)
        self.set_z_enabled(has_z_axis)

    def set_z_enabled(self, enabled: bool) -> None:
        """Shows or hides Z+ / Z- controls depending on machine Z-axis configuration."""
        self.has_z_axis = enabled
        for btn in self._z_buttons:
            btn.setVisible(enabled)

    def _zero_work_coords(self) -> None:
        cmd = "G92 X0 Y0 Z0" if self.has_z_axis else "G92 X0 Y0"
        self.worker.send_command(cmd)

    def do_jog(self, sx: int, sy: int, sz: int = 0) -> None:
        self.worker.jog(
            sx * self.step_spin.value(),
            sy * self.step_spin.value(),
            (sz * self.step_spin.value()) if self.has_z_axis else 0.0,
            self.feed_spin.value()
        )

    def toggle_test_fire(self) -> None:
        """Toggles a low-power (1%) continuous beam for manual focus alignment."""
        self.fire_on = not self.fire_on
        if self.fire_on:
            self.worker.send_command("M3 S10")
            self.fire_btn.setText("Laser AUS")
            self.fire_btn.setStyleSheet("background-color: #e67700; color: white;")
        else:
            self.worker.send_command("M5 S0")
            self.fire_btn.setText("Test-Laser")
            self.fire_btn.setStyleSheet("")

    def run_frame(self) -> None:
        """Traces either the rectangular bounding box or convex hull of the current job."""
        data = self.get_frame_data_callback()
        if not data:
            self.log("! Kein Objekt für Frame auf dem Bett.")
            return

        pts, is_current = data
        minx, miny = min(p[0] for p in pts), min(p[1] for p in pts)
        maxx, maxy = max(p[0] for p in pts), max(p[1] for p in pts)
        ox, oy = (minx, miny) if is_current else (0.0, 0.0)

        if self.frame_mode.currentIndex() == 0:
            loop = [(minx, miny), (maxx, miny), (maxx, maxy), (minx, maxy), (minx, miny)]
        else:
            hull = MultiPoint(pts).convex_hull
            loop = list(hull.exterior.coords) if hull.geom_type == "Polygon" else [(minx, miny), (maxx, maxy)]

        use_laser = self.frame_laser_chk.isChecked()
        cmds = ["G90", "M3 S10" if use_laser else "M5 S0"]
        sx, sy = loop[0][0] - ox, loop[0][1] - oy
        cmds.append(f"G0 X{sx:.3f} Y{sy:.3f}")
        for px, py in loop[1:]:
            if use_laser:
                cmds.append(f"G1 X{px - ox:.3f} Y{py - oy:.3f} F3000")
            else:
                cmds.append(f"G0 X{px - ox:.3f} Y{py - oy:.3f}")
        cmds.extend(["M5 S0", f"G0 X{sx:.3f} Y{sy:.3f}"])
        self.worker.start_job("\n".join(cmds))

