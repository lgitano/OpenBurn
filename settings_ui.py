"""
OpenBurn - Cut/Engrave Layer & Job Options UI
Manages color-coded vector/raster layers, execution priority order,
per-layer laser parameters (mode, speed, power, passes, Z-step, kerf, interval),
and postprocessor / job-origin selection.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QDoubleSpinBox,
    QSpinBox, QPushButton, QGroupBox, QTableWidget, QTableWidgetItem,
    QHeaderView
)
from PySide6.QtGui import QColor, QPixmap, QIcon
from material_lib import MaterialLibraryWidget
from i18n import tr


class JobSettingsWidget(QWidget):
    """Right-hand panel widget for configuring cut/engrave layers and G-code output."""

    def __init__(self, on_export_callback, on_preview_callback, initial_mode: str = "spindle"):
        super().__init__()
        self.layers: dict[str, dict] = {}
        self.current_color: str | None = None
        self._updating_ui = False

        layout = QVBoxLayout(self)

        # Material preset bar (load/save reusable material profiles)
        self.mat_lib = MaterialLibraryWidget(self._get_current_cfg, self._apply_preset)
        layout.addWidget(self.mat_lib)

        # Layer priority table (top-to-bottom order defines G-code execution sequence)
        layer_group = QGroupBox("Cut / Engrave Layer (Reihenfolge = Schnittfolge)")
        layer_layout = QVBoxLayout()
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Layer", "Modus", "Speed", "Power", "Pass"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.itemSelectionChanged.connect(self._on_layer_selected)
        layer_layout.addWidget(self.table)

        order_row = QHBoxLayout()
        up_btn = QPushButton("▲ Hoch")
        dn_btn = QPushButton("▼ Runter")
        up_btn.clicked.connect(lambda: self._move_layer(-1))
        dn_btn.clicked.connect(lambda: self._move_layer(1))
        order_row.addWidget(up_btn)
        order_row.addWidget(dn_btn)
        layer_layout.addLayout(order_row)

        layer_group.setLayout(layer_layout)
        layout.addWidget(layer_group)

        # Per-layer laser operation parameters
        op_group = QGroupBox("Layer-Parameter")
        op_layout = QFormLayout()

        self.op_type = QComboBox()
        self.op_type.addItems(["Line (Strich / Schneiden)", "Fill (Fläche / Schraffur)"])

        self.speed_spin = QSpinBox()
        self.speed_spin.setRange(10, 30000)
        self.speed_spin.setValue(1200)
        self.speed_spin.setSuffix(" mm/min")

        self.power_spin = QDoubleSpinBox()
        self.power_spin.setRange(0.0, 100.0)
        self.power_spin.setValue(80.0)
        self.power_spin.setSuffix(" %")

        self.passes_spin = QSpinBox()
        self.passes_spin.setRange(1, 50)
        self.passes_spin.setValue(1)

        self.z_step_spin = QDoubleSpinBox()
        self.z_step_spin.setRange(-10.0, 10.0)
        self.z_step_spin.setSingleStep(0.1)
        self.z_step_spin.setValue(0.0)
        self.z_step_spin.setSuffix(" mm / Pass")

        self.kerf_spin = QDoubleSpinBox()
        self.kerf_spin.setRange(-2.0, 2.0)
        self.kerf_spin.setSingleStep(0.01)
        self.kerf_spin.setValue(0.0)
        self.kerf_spin.setSuffix(" mm")

        self.interval_spin = QDoubleSpinBox()
        self.interval_spin.setRange(0.02, 2.0)
        self.interval_spin.setSingleStep(0.01)
        self.interval_spin.setValue(0.10)
        self.interval_spin.setSuffix(" mm")

        for w in (self.op_type, self.speed_spin, self.power_spin, self.passes_spin,
                  self.z_step_spin, self.kerf_spin, self.interval_spin):
            sig = w.valueChanged if hasattr(w, "valueChanged") else w.currentIndexChanged
            sig.connect(self._save_current_layer_params)

        op_layout.addRow("Operation:", self.op_type)
        op_layout.addRow("Geschwindigkeit:", self.speed_spin)
        op_layout.addRow("Intensität:", self.power_spin)
        op_layout.addRow("Durchgänge:", self.passes_spin)
        op_layout.addRow("Z-Zustellung:", self.z_step_spin)
        op_layout.addRow("Kerf Offset:", self.kerf_spin)
        op_layout.addRow("Füll-Abstand:", self.interval_spin)
        op_group.setLayout(op_layout)
        layout.addWidget(op_group)

        # Job origin ("Start From") and target controller dialect
        export_group = QGroupBox("Job-Ursprung & Postprozessor")
        export_layout = QFormLayout()

        self.start_from_combo = QComboBox()
        self.start_from_combo.addItems([
            "Absolute Koordinaten (Bett)",
            "Aktuelle Position (Unten-Links vom Job)"
        ])

        self.target_combo = QComboBox()
        self.target_combo.addItems([
            "GRBL (M4 Dynamic S...)",
            "LinuxCNC (M67 E0 Q... Echtzeit)",
            "LinuxCNC / Standard (M3 S...)"
        ])
        if initial_mode == "linuxcnc_m67":
            self.target_combo.setCurrentIndex(1)

        export_layout.addRow("Starten von:", self.start_from_combo)
        export_layout.addRow("Dialekt:", self.target_combo)
        export_group.setLayout(export_layout)
        layout.addWidget(export_group)

        # Preview and Export action buttons
        btn_row = QHBoxLayout()
        self.preview_btn = QPushButton(tr("btn_preview"))
        self.preview_btn.setStyleSheet("padding: 8px; font-weight: bold;")
        self.preview_btn.clicked.connect(on_preview_callback)

        self.export_btn = QPushButton(tr("btn_export"))
        self.export_btn.setStyleSheet("padding: 8px; font-weight: bold;")
        self.export_btn.clicked.connect(on_export_callback)

        btn_row.addWidget(self.preview_btn)
        btn_row.addWidget(self.export_btn)
        layout.addLayout(btn_row)

    def _get_current_cfg(self) -> dict | None:
        return self.layers.get(self.current_color)

    def _apply_preset(self, preset_cfg: dict) -> None:
        if not self.current_color:
            return
        self.layers[self.current_color] = preset_cfg
        self._on_layer_selected()
        self._save_current_layer_params()

    def get_job_options(self) -> dict:
        """Returns active postprocessor overrides and start-from origin mode."""
        idx = self.target_combo.currentIndex()
        dialect = {"control_mode": "spindle", "laser_on_cmd": "M4"} if idx == 0 else (
            {"control_mode": "linuxcnc_m67", "laser_on_cmd": "M3"} if idx == 1 else
            {"control_mode": "spindle", "laser_on_cmd": "M3"}
        )
        return {
            **dialect,
            "start_from": "current" if self.start_from_combo.currentIndex() == 1 else "absolute"
        }

    def register_colors(self, hex_colors) -> None:
        """Registers newly discovered SVG/shape hex colors with default cut parameters."""
        for c in hex_colors:
            if c not in self.layers:
                self.layers[c] = {
                    "mode": "line", "speed": 1200, "power": 80.0,
                    "passes": 1, "z_step": 0.0, "kerf": 0.0, "interval": 0.10
                }
        self._refresh_table()

    def register_image_layer(self) -> None:
        """Creates a dedicated layer entry for raster image engraving."""
        key = "IMAGE (Raster)"
        if key not in self.layers:
            self.layers[key] = {
                "mode": "fill", "speed": 2500, "power": 60.0,
                "passes": 1, "z_step": 0.0, "kerf": 0.0, "interval": 0.12
            }
        self._refresh_table()

    def clear_layers(self) -> None:
        self.layers.clear()
        self.current_color = None
        self.table.setRowCount(0)

    def _move_layer(self, delta: int) -> None:
        """Shifts the currently selected layer up (-1) or down (+1) in cut order."""
        keys = list(self.layers.keys())
        if self.current_color not in keys:
            return
        idx = keys.index(self.current_color)
        new_idx = idx + delta
        if 0 <= new_idx < len(keys):
            keys[idx], keys[new_idx] = keys[new_idx], keys[idx]
            self.layers = {k: self.layers[k] for k in keys}
            self._refresh_table()
            self.table.selectRow(new_idx)

    def _refresh_table(self) -> None:
        self.table.setRowCount(len(self.layers))
        for row, (color, cfg) in enumerate(self.layers.items()):
            pm = QPixmap(14, 14)
            col = QColor(color)
            pm.fill(col if col.isValid() else QColor("#888888"))
            self.table.setItem(row, 0, QTableWidgetItem(QIcon(pm), color))
            self.table.setItem(row, 1, QTableWidgetItem(cfg["mode"].upper()))
            self.table.setItem(row, 2, QTableWidgetItem(str(cfg["speed"])))
            self.table.setItem(row, 3, QTableWidgetItem(f"{cfg['power']:.0f}%"))
            self.table.setItem(row, 4, QTableWidgetItem(f"{cfg['passes']}x"))
        if self.layers and self.current_color is None:
            self.table.selectRow(0)

    def _on_layer_selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        color = self.table.item(rows[0].row(), 0).text()
        self.current_color = color
        cfg = self.layers[color]

        self._updating_ui = True
        self.op_type.setCurrentIndex(0 if cfg["mode"] == "line" else 1)
        self.speed_spin.setValue(cfg["speed"])
        self.power_spin.setValue(cfg["power"])
        self.passes_spin.setValue(cfg["passes"])
        self.z_step_spin.setValue(cfg["z_step"])
        self.kerf_spin.setValue(cfg["kerf"])
        self.interval_spin.setValue(cfg["interval"])
        self._updating_ui = False

    def _save_current_layer_params(self) -> None:
        if self._updating_ui or not self.current_color:
            return
        self.layers[self.current_color] = {
            "mode": "line" if self.op_type.currentIndex() == 0 else "fill",
            "speed": self.speed_spin.value(),
            "power": self.power_spin.value(),
            "passes": self.passes_spin.value(),
            "z_step": self.z_step_spin.value(),
            "kerf": self.kerf_spin.value(),
            "interval": self.interval_spin.value()
        }
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).text() == self.current_color:
                cfg = self.layers[self.current_color]
                self.table.item(row, 1).setText(cfg["mode"].upper())
                self.table.item(row, 2).setText(str(cfg["speed"]))
                self.table.item(row, 3).setText(f"{cfg['power']:.0f}%")
                self.table.item(row, 4).setText(f"{cfg['passes']}x")

    def get_all_layer_settings(self):
        return self.layers

