"""
OpenBurn - Detailed Layer Settings Editor Dialog
Opened by double-clicking any layer row or clicking 'Advanced...'.
Provides LightBurn-style parameter controls including Output toggle,
Air Assist (M8/M9), synchronized Line Interval / LPI, Scan Angle,
Cross-Hatch, Bi-directional fill, Overscanning, Passes, Z-Step, and Kerf.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox,
    QComboBox, QDoubleSpinBox, QSpinBox, QCheckBox, QDialogButtonBox
)

class LayerSettingsDialog(QDialog):
    """Modal editor for all cut/engrave parameters of a single layer."""

    def __init__(self, color_hex: str, cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Layer Settings Editor — {color_hex}")
        self.resize(460, 480)
        self._syncing = False

        layout = QVBoxLayout(self)

        # Top toggles: Output & Air Assist
        top_row = QHBoxLayout()
        self.output_chk = QCheckBox("Output (Enable Layer)")
        self.output_chk.setChecked(cfg.get("output", True))
        self.air_chk = QCheckBox("Air Assist (M8 / M9)")
        self.air_chk.setChecked(cfg.get("air_assist", False))
        top_row.addWidget(self.output_chk)
        top_row.addWidget(self.air_chk)
        top_row.addStretch()
        layout.addLayout(top_row)

        # Core cut / engrave parameters
        core_group = QGroupBox("Basic Parameters")
        core_form = QFormLayout()

        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Line (Cut)", "Fill (Engrave)"])
        self.mode_combo.setCurrentIndex(0 if cfg.get("mode", "line") == "line" else 1)

        self.speed_spin = QSpinBox()
        self.speed_spin.setRange(10, 30000)
        self.speed_spin.setValue(int(cfg.get("speed", 1200)))
        self.speed_spin.setSuffix(" mm/min")

        self.power_spin = QDoubleSpinBox()
        self.power_spin.setRange(0.0, 100.0)
        self.power_spin.setValue(float(cfg.get("power", 80.0)))
        self.power_spin.setSuffix(" %")

        self.passes_spin = QSpinBox()
        self.passes_spin.setRange(1, 50)
        self.passes_spin.setValue(int(cfg.get("passes", 1)))

        self.z_step_spin = QDoubleSpinBox()
        self.z_step_spin.setRange(-10.0, 10.0)
        self.z_step_spin.setSingleStep(0.1)
        self.z_step_spin.setValue(float(cfg.get("z_step", 0.0)))
        self.z_step_spin.setSuffix(" mm / pass")

        self.kerf_spin = QDoubleSpinBox()
        self.kerf_spin.setRange(-2.0, 2.0)
        self.kerf_spin.setDecimals(3)
        self.kerf_spin.setSingleStep(0.01)
        self.kerf_spin.setValue(float(cfg.get("kerf", 0.0)))
        self.kerf_spin.setSuffix(" mm")

        core_form.addRow("Mode:", self.mode_combo)
        core_form.addRow("Speed:", self.speed_spin)
        core_form.addRow("Max Power:", self.power_spin)
        core_form.addRow("Number of Passes:", self.passes_spin)
        core_form.addRow("Z Step per Pass:", self.z_step_spin)
        core_form.addRow("Kerf Offset:", self.kerf_spin)
        core_group.setLayout(core_form)
        layout.addWidget(core_group)

        # Fill & Hatching options
        fill_group = QGroupBox("Fill & Scan Options")
        fill_form = QFormLayout()

        self.bidir_chk = QCheckBox("Bi-directional Fill")
        self.bidir_chk.setChecked(cfg.get("bidirectional", True))
        self.cross_chk = QCheckBox("Cross-Hatch (0° + 90°)")
        self.cross_chk.setChecked(cfg.get("cross_hatch", False))

        chk_row = QHBoxLayout()
        chk_row.addWidget(self.bidir_chk)
        chk_row.addWidget(self.cross_chk)
        fill_form.addRow(chk_row)

        self.interval_spin = QDoubleSpinBox()
        self.interval_spin.setRange(0.01, 5.0)
        self.interval_spin.setDecimals(4)
        self.interval_spin.setSingleStep(0.01)
        self.interval_spin.setValue(float(cfg.get("interval", 0.10)))
        self.interval_spin.setSuffix(" mm")

        self.lpi_spin = QDoubleSpinBox()
        self.lpi_spin.setRange(5.0, 2540.0)
        self.lpi_spin.setDecimals(2)
        self.lpi_spin.setValue(round(25.4 / max(0.01, self.interval_spin.value()), 2))
        self.lpi_spin.setSuffix(" LPI")

        self.angle_spin = QDoubleSpinBox()
        self.angle_spin.setRange(-180.0, 180.0)
        self.angle_spin.setSingleStep(15.0)
        self.angle_spin.setValue(float(cfg.get("scan_angle", 0.0)))
        self.angle_spin.setSuffix(" °")

        self.overscan_spin = QDoubleSpinBox()
        self.overscan_spin.setRange(0.0, 20.0)
        self.overscan_spin.setSingleStep(0.5)
        self.overscan_spin.setValue(float(cfg.get("overscan", 0.0)))
        self.overscan_spin.setSuffix(" mm")

        self.interval_spin.valueChanged.connect(self._on_interval_changed)
        self.lpi_spin.valueChanged.connect(self._on_lpi_changed)

        fill_form.addRow("Line Interval:", self.interval_spin)
        fill_form.addRow("Lines per Inch:", self.lpi_spin)
        fill_form.addRow("Scan Angle:", self.angle_spin)
        fill_form.addRow("Overscanning:", self.overscan_spin)
        fill_group.setLayout(fill_form)
        layout.addWidget(fill_group)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _on_interval_changed(self, val: float) -> None:
        if self._syncing or val <= 0:
            return
        self._syncing = True
        self.lpi_spin.setValue(round(25.4 / val, 2))
        self._syncing = False

    def _on_lpi_changed(self, lpi: float) -> None:
        if self._syncing or lpi <= 0:
            return
        self._syncing = True
        self.interval_spin.setValue(round(25.4 / lpi, 4))
        self._syncing = False

    def get_settings(self) -> dict:
        return {
            "output": self.output_chk.isChecked(),
            "air_assist": self.air_chk.isChecked(),
            "mode": "line" if self.mode_combo.currentIndex() == 0 else "fill",
            "speed": self.speed_spin.value(),
            "power": self.power_spin.value(),
            "passes": self.passes_spin.value(),
            "z_step": self.z_step_spin.value(),
            "kerf": self.kerf_spin.value(),
            "interval": self.interval_spin.value(),
            "scan_angle": self.angle_spin.value(),
            "cross_hatch": self.cross_chk.isChecked(),
            "bidirectional": self.bidir_chk.isChecked(),
            "overscan": self.overscan_spin.value(),
        }

