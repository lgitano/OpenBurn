"""
OpenBurn - Machine Configuration Dialog
Defines physical bed dimensions, coordinate origin (bottom-left vs. top-left),
optional Z-axis hardware support (2-axis diode vs. 3-axis CNC), power scaling
(S-max), LinuxCNC M67 analog channels, and custom start/end G-code.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QSpinBox, QDoubleSpinBox,
    QLineEdit, QPlainTextEdit, QDialogButtonBox, QGroupBox, QComboBox, QCheckBox
)

DEFAULT_CONFIG = {
    "name": "CR-Laser Falcon / GRBL",
    "bed_width": 400,
    "bed_height": 415,
    "origin": "bottom_left",      # "bottom_left" (CNC/GRBL) or "top_left" (SVG/K40)
    "has_z_axis": False,          # False = 2-axis diode laser, True = 3-axis CNC / motorized Z
    "z_safe_height": 5.0,
    "control_mode": "spindle",    # "spindle" (M4/M3 + S) or "linuxcnc_m67" (M67 E0 Q)
    "s_max": 1000.0,
    "m67_channel": 0,
    "laser_on_cmd": "M4",
    "laser_off_cmd": "M5",
    "start_gcode": "G21 ; Millimeters\nG90 ; Absolute positioning",
    "end_gcode": "M5 ; Laser off\nG0 X0 Y0 ; Return home"
}


class MachineSetupDialog(QDialog):
    """Modal dialog for editing physical machine dimensions and G-code dialect settings."""

    def __init__(self, current_cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("OpenBurn - Maschinen-Einstellungen")
        self.resize(480, 620)
        self.cfg = current_cfg.copy()

        layout = QVBoxLayout(self)

        # Bed dimensions, coordinate origin & Z-axis hardware
        bed_group = QGroupBox("Arbeitsbereich & Achsen")
        bed_form = QFormLayout()
        self.width_spin = QSpinBox()
        self.width_spin.setRange(50, 5000)
        self.width_spin.setValue(int(self.cfg["bed_width"]))
        self.width_spin.setSuffix(" mm")

        self.height_spin = QSpinBox()
        self.height_spin.setRange(50, 5000)
        self.height_spin.setValue(int(self.cfg["bed_height"]))
        self.height_spin.setSuffix(" mm")

        self.origin_combo = QComboBox()
        self.origin_combo.addItems([
            "Unten-Links (Standard CNC / CAMotics / GRBL)",
            "Oben-Links (SVG / K40 Whisperer)"
        ])
        if self.cfg["origin"] == "top_left":
            self.origin_combo.setCurrentIndex(1)

        self.has_z_chk = QCheckBox("Motorisierte Z-Achse aktiv (3-Achs CNC / Fokus-Z)")
        self.has_z_chk.setChecked(self.cfg.get("has_z_axis", False))

        self.z_safe_spin = QDoubleSpinBox()
        self.z_safe_spin.setRange(-100.0, 200.0)
        self.z_safe_spin.setDecimals(2)
        self.z_safe_spin.setValue(float(self.cfg.get("z_safe_height", 5.0)))
        self.z_safe_spin.setSuffix(" mm")
        self.z_safe_spin.setEnabled(self.has_z_chk.isChecked())
        self.has_z_chk.toggled.connect(self.z_safe_spin.setEnabled)

        bed_form.addRow("Breite (X):", self.width_spin)
        bed_form.addRow("Tiefe (Y):", self.height_spin)
        bed_form.addRow("Nullpunkt (0,0):", self.origin_combo)
        bed_form.addRow("Z-Achse:", self.has_z_chk)
        bed_form.addRow("Sichere Z-Höhe:", self.z_safe_spin)
        bed_group.setLayout(bed_form)
        layout.addWidget(bed_group)

        # Laser power mode & custom M-commands
        cmd_group = QGroupBox("Laser-Steuerung & Postprozessor")
        cmd_form = QFormLayout()

        self.mode_combo = QComboBox()
        self.mode_combo.addItems([
            "Standard S-Word (M4/M3 S...)",
            "LinuxCNC Echtzeit Analog (M67 E... Q...)"
        ])
        if self.cfg["control_mode"] == "linuxcnc_m67":
            self.mode_combo.setCurrentIndex(1)

        self.s_max_spin = QDoubleSpinBox()
        self.s_max_spin.setRange(0.01, 100000.0)
        self.s_max_spin.setDecimals(2)
        self.s_max_spin.setValue(self.cfg["s_max"])

        self.m67_spin = QSpinBox()
        self.m67_spin.setRange(0, 15)
        self.m67_spin.setValue(self.cfg["m67_channel"])

        self.laser_on_edit = QLineEdit(self.cfg["laser_on_cmd"])
        self.laser_off_edit = QLineEdit(self.cfg["laser_off_cmd"])

        self.start_gcode_edit = QPlainTextEdit(self.cfg["start_gcode"])
        self.start_gcode_edit.setMaximumHeight(70)

        self.end_gcode_edit = QPlainTextEdit(self.cfg["end_gcode"])
        self.end_gcode_edit.setMaximumHeight(70)

        cmd_form.addRow("Leistungs-Modus:", self.mode_combo)
        cmd_form.addRow("Max Wert (100%):", self.s_max_spin)
        cmd_form.addRow("LinuxCNC E-Kanal (M67):", self.m67_spin)
        cmd_form.addRow("Laser An Befehl:", self.laser_on_edit)
        cmd_form.addRow("Laser Aus Befehl:", self.laser_off_edit)
        cmd_form.addRow("Start G-Code:", self.start_gcode_edit)
        cmd_form.addRow("Ende G-Code:", self.end_gcode_edit)
        cmd_group.setLayout(cmd_form)
        layout.addWidget(cmd_group)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_config(self) -> dict:
        return {
            **self.cfg,
            "name": self.cfg.get("name", "Mein Laser"),
            "bed_width": self.width_spin.value(),
            "bed_height": self.height_spin.value(),
            "origin": "bottom_left" if self.origin_combo.currentIndex() == 0 else "top_left",
            "has_z_axis": self.has_z_chk.isChecked(),
            "z_safe_height": self.z_safe_spin.value(),
            "control_mode": "spindle" if self.mode_combo.currentIndex() == 0 else "linuxcnc_m67",
            "s_max": self.s_max_spin.value(),
            "m67_channel": self.m67_spin.value(),
            "laser_on_cmd": self.laser_on_edit.text().strip(),
            "laser_off_cmd": self.laser_off_edit.text().strip(),
            "start_gcode": self.start_gcode_edit.toPlainText().strip(),
            "end_gcode": self.end_gcode_edit.toPlainText().strip(),
        }

