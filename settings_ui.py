"""
OpenBurn - Cut/Engrave Layer & Job Options UI
Manages color-coded vector/raster layers, execution priority order,
per-layer laser parameters (mode, speed, power, passes, Z-step, kerf, interval),
advanced LayerSettingsDialog access, and postprocessor / job-origin selection.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QDoubleSpinBox,
    QSpinBox, QPushButton, QGroupBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QLabel, QCheckBox
)
from PySide6.QtGui import QColor, QPixmap, QIcon
from material_lib import MaterialLibraryWidget
from layer_dialog import LayerSettingsDialog
from i18n import tr

class JobSettingsWidget(QWidget):
    """Right-hand panel widget for configuring cut/engrave layers and G-code output."""

    def __init__(self, on_export_callback, on_preview_callback, initial_mode: str = "spindle"):
        super().__init__()
        self.layers: dict[str, dict] = {}
        self.current_color: str | None = None
        self._updating_ui = False

        layout = QVBoxLayout(self)

        # Material preset bar
        self.mat_lib = MaterialLibraryWidget(self._get_current_cfg, self._apply_preset)
        layout.addWidget(self.mat_lib)

        # Layer priority table
        self.layer_group = QGroupBox()
        layer_layout = QVBoxLayout()
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Layer", "Mode", "Speed", "Power", "Pass"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.itemSelectionChanged.connect(self._on_layer_selected)
        self.table.cellDoubleClicked.connect(lambda r, c: self._open_layer_dialog())
        layer_layout.addWidget(self.table)

        order_row = QHBoxLayout()
        self.up_btn = QPushButton()
        self.dn_btn = QPushButton()
        self.adv_btn = QPushButton("⚙ Details...")
        self.up_btn.clicked.connect(lambda: self._move_layer(-1))
        self.dn_btn.clicked.connect(lambda: self._move_layer(1))
        self.adv_btn.clicked.connect(self._open_layer_dialog)
        order_row.addWidget(self.up_btn)
        order_row.addWidget(self.dn_btn)
        order_row.addWidget(self.adv_btn)
        layer_layout.addLayout(order_row)

        self.layer_group.setLayout(layer_layout)
        layout.addWidget(self.layer_group)

        # Per-layer laser operation parameters
        self.op_group = QGroupBox()
        self.op_layout = QFormLayout()

        self.op_type = QComboBox()
        self.op_type.addItems(["Line (Cut)", "Fill (Engrave)"])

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

        self.lbl_op = QLabel()
        self.lbl_speed = QLabel()
        self.lbl_power = QLabel()
        self.lbl_passes = QLabel()
        self.lbl_zstep = QLabel()
        self.lbl_kerf = QLabel()
        self.lbl_interval = QLabel()

        self.op_layout.addRow(self.lbl_op, self.op_type)
        self.op_layout.addRow(self.lbl_speed, self.speed_spin)
        self.op_layout.addRow(self.lbl_power, self.power_spin)
        self.op_layout.addRow(self.lbl_passes, self.passes_spin)
        self.op_layout.addRow(self.lbl_zstep, self.z_step_spin)
        self.op_layout.addRow(self.lbl_kerf, self.kerf_spin)
        self.op_layout.addRow(self.lbl_interval, self.interval_spin)
        self.op_group.setLayout(self.op_layout)
        layout.addWidget(self.op_group)

        # Job origin & postprocessor
        self.export_group = QGroupBox()
        export_layout = QFormLayout()

        self.start_from_combo = QComboBox()
        self.start_from_combo.addItems([
            "Absolute Coordinates (Bed)",
            "Current Position (Job Bottom-Left)"
        ])

        self.target_combo = QComboBox()
        self.target_combo.addItems([
            "GRBL (M4 Dynamic S...)",
            "LinuxCNC (M67 E0 Q... Real-Time)",
            "LinuxCNC / Standard (M3 S...)"
        ])
        if initial_mode == "linuxcnc_m67":
            self.target_combo.setCurrentIndex(1)

        self.lbl_start_from = QLabel()
        self.lbl_dialect = QLabel()
        export_layout.addRow(self.lbl_start_from, self.start_from_combo)
        export_layout.addRow(self.lbl_dialect, self.target_combo)
        self.export_group.setLayout(export_layout)
        layout.addWidget(self.export_group)

        # Selection filter & Preview / Export buttons
        self.cut_selected_chk = QCheckBox("Cut Selected Graphics Only")
        layout.addWidget(self.cut_selected_chk)

        btn_row = QHBoxLayout()
        self.preview_btn = QPushButton()
        self.preview_btn.setStyleSheet("padding: 8px; font-weight: bold;")
        self.preview_btn.clicked.connect(on_preview_callback)

        self.export_btn = QPushButton()
        self.export_btn.setStyleSheet("padding: 8px; font-weight: bold;")
        self.export_btn.clicked.connect(on_export_callback)

        btn_row.addWidget(self.preview_btn)
        btn_row.addWidget(self.export_btn)
        layout.addLayout(btn_row)

        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        """Applies the active language translations to all labels and buttons."""
        self.layer_group.setTitle(tr("grp_layers"))
        self.up_btn.setText(tr("btn_up"))
        self.dn_btn.setText(tr("btn_down"))
        self.op_group.setTitle(tr("grp_params"))
        self.lbl_op.setText(tr("lbl_op"))
        self.lbl_speed.setText(tr("lbl_speed"))
        self.lbl_power.setText(tr("lbl_power"))
        self.lbl_passes.setText(tr("lbl_passes"))
        self.lbl_zstep.setText(tr("lbl_zstep"))
        self.lbl_kerf.setText(tr("lbl_kerf"))
        self.lbl_interval.setText(tr("lbl_interval"))
        self.export_group.setTitle(tr("grp_origin"))
        self.lbl_start_from.setText(tr("lbl_start_from"))
        self.lbl_dialect.setText(tr("lbl_dialect"))
        self.preview_btn.setText(tr("btn_preview"))
        self.export_btn.setText(tr("btn_export"))

    def _get_current_cfg(self) -> dict | None:
        return self.layers.get(self.current_color)

    def _apply_preset(self, preset_cfg: dict) -> None:
        if not self.current_color:
            return
        self.layers[self.current_color] = preset_cfg
        self._on_layer_selected()
        self._save_current_layer_params()

    def _open_layer_dialog(self) -> None:
        """Opens the modal detailed Layer Settings Editor for the selected layer."""
        if not self.current_color:
            return
        dlg = LayerSettingsDialog(self.current_color, self.layers[self.current_color], self)
        if dlg.exec():
            self.layers[self.current_color] = dlg.get_settings()
            self._on_layer_selected()
            self._refresh_table()

    def get_job_options(self) -> dict:
        """Returns active postprocessor overrides, start-from origin, and selection filter."""
        idx = self.target_combo.currentIndex()
        dialect = {"control_mode": "spindle", "laser_on_cmd": "M4"} if idx == 0 else (
            {"control_mode": "linuxcnc_m67", "laser_on_cmd": "M3"} if idx == 1 else
            {"control_mode": "spindle", "laser_on_cmd": "M3"}
        )
        return {
            **dialect,
            "start_from": "current" if self.start_from_combo.currentIndex() == 1 else "absolute",
            "cut_selected": self.cut_selected_chk.isChecked(),
        }

    def register_colors(self, hex_colors) -> None:
        """Registers newly discovered SVG/shape hex colors with default cut parameters."""
        for c in hex_colors:
            if c not in self.layers:
                self.layers[c] = {
                    "output": True, "air_assist": False, "mode": "line",
                    "speed": 1200, "power": 80.0, "passes": 1,
                    "z_step": 0.0, "kerf": 0.0, "interval": 0.10,
                }
        self._refresh_table()

    def register_image_layer(self) -> None:
        """Creates a dedicated layer entry for raster image engraving."""
        key = "IMAGE (Raster)"
        if key not in self.layers:
            self.layers[key] = {
                "output": True, "air_assist": False, "mode": "fill",
                "speed": 2500, "power": 60.0, "passes": 1,
                "z_step": 0.0, "kerf": 0.0, "interval": 0.12,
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
        prev = self.layers.get(self.current_color, {})
        self.layers[self.current_color] = {
            **prev,
            "mode": "line" if self.op_type.currentIndex() == 0 else "fill",
            "speed": self.speed_spin.value(),
            "power": self.power_spin.value(),
            "passes": self.passes_spin.value(),
            "z_step": self.z_step_spin.value(),
            "kerf": self.kerf_spin.value(),
            "interval": self.interval_spin.value(),
        }
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).text() == self.current_color:
                cfg = self.layers[self.current_color]
                self.table.item(row, 1).setText(cfg["mode"].upper())
                self.table.item(row, 2).setText(str(cfg["speed"]))
                self.table.item(row, 3).setText(f"{cfg['power']:.0f}%")
                self.table.item(row, 4).setText(f"{cfg['passes']}x")

    def get_all_layer_settings(self) -> dict[str, dict]:
        return self.layers

