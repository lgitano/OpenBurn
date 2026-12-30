"""
OpenBurn - Cut/Engrave Layer & Job Options UI
Manages color-coded vector/raster layers, execution priority order,
material presets, double-click LayerSettingsDialog access, and job-origin
/ postprocessor selection.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox,
    QPushButton, QGroupBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QLabel, QCheckBox
)
from PySide6.QtGui import QColor, QPixmap, QIcon
from material_lib import MaterialLibraryWidget
from layer_dialog import LayerSettingsDialog
from i18n import tr

class JobSettingsWidget(QWidget):
    """Right-hand dock widget for configuring cut/engrave layers and G-code output."""

    def __init__(self, on_export_callback, on_preview_callback, initial_mode: str = "spindle"):
        super().__init__()
        self.layers: dict[str, dict] = {}
        self.current_color: str | None = None

        layout = QVBoxLayout(self)

        # Material preset bar
        self.mat_lib = MaterialLibraryWidget(self._get_current_cfg, self._apply_preset)
        layout.addWidget(self.mat_lib)

        # Layer priority table (double-click or click Details... to edit all parameters)
        self.layer_group = QGroupBox()
        layer_layout = QVBoxLayout()
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Layer", "Mode", "Speed", "Power", "Pass"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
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
        prev = self.layers.get(self.current_color, {})
        self.layers[self.current_color] = {**prev, **preset_cfg}
        self._refresh_table()

    def _open_layer_dialog(self) -> None:
        """Opens the modal detailed Layer Settings Editor for the selected layer."""
        if not self.current_color:
            return
        dlg = LayerSettingsDialog(self.current_color, self.layers[self.current_color], self)
        if dlg.exec():
            self.layers[self.current_color] = dlg.get_settings()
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
        selected = self.current_color
        self.table.setRowCount(len(self.layers))
        sel_row = 0
        for row, (color, cfg) in enumerate(self.layers.items()):
            if color == selected:
                sel_row = row
            pm = QPixmap(14, 14)
            col = QColor(color)
            pm.fill(col if col.isValid() else QColor("#888888"))
            self.table.setItem(row, 0, QTableWidgetItem(QIcon(pm), color))
            self.table.setItem(row, 1, QTableWidgetItem(cfg["mode"].upper()))
            self.table.setItem(row, 2, QTableWidgetItem(str(cfg["speed"])))
            self.table.setItem(row, 3, QTableWidgetItem(f"{cfg['power']:.0f}%"))
            self.table.setItem(row, 4, QTableWidgetItem(f"{cfg['passes']}x"))
        if self.layers:
            self.table.selectRow(sel_row)

    def _on_layer_selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        self.current_color = self.table.item(rows[0].row(), 0).text()

    def get_all_layer_settings(self) -> dict[str, dict]:
        return self.layers

