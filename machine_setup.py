"""
OpenBurn - Multi-Machine Profile Manager Dialog
Allows creating, duplicating, deleting, and configuring multiple named machine
profiles (connection endpoint, bed dimensions, Z-axis hardware, multi-line
Air-Assist M-code sequences, start/end G-code, and custom macro buttons).
"""

import json
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QSpinBox, QDoubleSpinBox,
    QLineEdit, QPlainTextEdit, QDialogButtonBox, QGroupBox, QComboBox,
    QCheckBox, QPushButton, QInputDialog, QMessageBox, QTabWidget, QWidget
)
from grbl_controller import list_serial_ports
from linuxcnc_controller import linuxcnc as _has_linuxcnc
from app_settings import DEFAULT_MACHINE_PROFILE, sync_flat_machine_keys


class MachineSetupDialog(QDialog):
    """Modal dialog for managing and editing multiple machine profiles."""

    def __init__(self, full_cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("OpenBurn - Maschinen-Profile (Machines)")
        self.resize(540, 680)
        self.cfg = json.loads(json.dumps(full_cfg))
        self.machines: dict = self.cfg.setdefault("machines", {})
        if not self.machines:
            self.machines["CR-Laser Falcon / GRBL"] = dict(DEFAULT_MACHINE_PROFILE)
        self.current_name = self.cfg.get("active_machine")
        if self.current_name not in self.machines:
            self.current_name = next(iter(self.machines.keys()))

        layout = QVBoxLayout(self)

        # Top profile selector + CRUD buttons
        prof_bar = QHBoxLayout()
        self.prof_combo = QComboBox()
        self.prof_combo.addItems(list(self.machines.keys()))
        self.prof_combo.setCurrentText(self.current_name)

        btn_new = QPushButton("+ Neu")
        btn_dup = QPushButton("Duplizieren")
        btn_del = QPushButton("Löschen")
        prof_bar.addWidget(self.prof_combo, 1)
        prof_bar.addWidget(btn_new)
        prof_bar.addWidget(btn_dup)
        prof_bar.addWidget(btn_del)
        layout.addLayout(prof_bar)

        tabs = QTabWidget()

        # Tab 1: Connection, Bed + Axes
        tab_hw = QWidget()
        hw_lay = QVBoxLayout(tab_hw)

        conn_group = QGroupBox("Verbindung + Profilname")
        conn_form = QFormLayout(conn_group)
        self.name_edit = QLineEdit()

        self.proto_combo = QComboBox()
        self.proto_combo.addItem("GRBL / FluidNC (Serial / TCP)", "grbl")
        self.proto_combo.addItem("LinuxCNC (Local IPC / M67)", "linuxcnc")
        self.proto_combo.currentIndexChanged.connect(self._on_protocol_preset_changed)

        self.port_combo = QComboBox()
        self.port_combo.setEditable(True)
        ports = list_serial_ports()
        ports.append("192.168.1.50:23")
        if _has_linuxcnc is not None:
            ports.append("linuxcnc://local")
        self.port_combo.addItems(ports)

        self.baud_combo = QComboBox()
        self.baud_combo.addItems(["115200", "250000", "9600"])

        conn_form.addRow("Profilname:", self.name_edit)
        conn_form.addRow("Controller / Protokoll:", self.proto_combo)
        conn_form.addRow("Port / IP / IPC:", self.port_combo)
        conn_form.addRow("Baudrate (Serial):", self.baud_combo)
        hw_lay.addWidget(conn_group)


        bed_group = QGroupBox("Arbeitsbereich + Achsen")
        bed_form = QFormLayout(bed_group)
        self.width_spin = QDoubleSpinBox()
        self.width_spin.setRange(20.0, 5000.0)
        self.width_spin.setSuffix(" mm")

        self.height_spin = QDoubleSpinBox()
        self.height_spin.setRange(20.0, 5000.0)
        self.height_spin.setSuffix(" mm")

        self.origin_combo = QComboBox()
        self.origin_combo.addItems([
            "Unten-Links (Standard CNC / GRBL / LinuxCNC)",
            "Oben-Links (SVG / K40 Whisperer)"
        ])

        self.has_z_chk = QCheckBox("Motorisierte Z-Achse aktiv (3-Achs CNC / Fokus-Z)")
        self.z_safe_spin = QDoubleSpinBox()
        self.z_safe_spin.setRange(-100.0, 200.0)
        self.z_safe_spin.setDecimals(2)
        self.z_safe_spin.setSuffix(" mm")
        self.has_z_chk.toggled.connect(self.z_safe_spin.setEnabled)

        bed_form.addRow("Breite (X):", self.width_spin)
        bed_form.addRow("Tiefe (Y):", self.height_spin)
        bed_form.addRow("Nullpunkt (0,0):", self.origin_combo)
        bed_form.addRow("Z-Achse:", self.has_z_chk)
        bed_form.addRow("Sichere Z-Höhe:", self.z_safe_spin)
        hw_lay.addWidget(bed_group)
        hw_lay.addStretch()
        tabs.addTab(tab_hw, "Hardware")
        # Tab 2: Postprocessor, Multi-Line Air-Assist + G-Code
        tab_gcode = QWidget()
        gc_lay = QVBoxLayout(tab_gcode)
        cmd_form = QFormLayout()

        self.mode_combo = QComboBox()
        self.mode_combo.addItems([
            "Standard S-Word (M4/M3 S...)",
            "LinuxCNC Echtzeit Analog (M67 E... Q...)"
        ])
        self.s_max_spin = QDoubleSpinBox()
        self.s_max_spin.setRange(0.01, 100000.0)
        self.s_max_spin.setDecimals(2)

        self.m67_spin = QSpinBox()
        self.m67_spin.setRange(0, 15)

        self.laser_on_edit = QLineEdit()
        self.laser_off_edit = QLineEdit()

        self.air_on_edit = QPlainTextEdit()
        self.air_on_edit.setMaximumHeight(46)
        self.air_on_edit.setPlaceholderText("M8 (oder z.B. M62 P0 / G4 P0.2 / M63 P0)")

        self.air_off_edit = QPlainTextEdit()
        self.air_off_edit.setMaximumHeight(46)
        self.air_off_edit.setPlaceholderText("M9 (oder Toggle-Impuls)")

        self.start_gcode_edit = QPlainTextEdit()
        self.start_gcode_edit.setMaximumHeight(64)
        self.end_gcode_edit = QPlainTextEdit()
        self.end_gcode_edit.setMaximumHeight(64)

        cmd_form.addRow("Leistungs-Modus:", self.mode_combo)
        cmd_form.addRow("Max Wert (100%):", self.s_max_spin)
        cmd_form.addRow("LinuxCNC E-Kanal (M67):", self.m67_spin)
        cmd_form.addRow("Laser An Befehl:", self.laser_on_edit)
        cmd_form.addRow("Laser Aus Befehl:", self.laser_off_edit)
        cmd_form.addRow("Air-Assist AN:", self.air_on_edit)
        cmd_form.addRow("Air-Assist AUS:", self.air_off_edit)
        cmd_form.addRow("Start G-Code:", self.start_gcode_edit)
        cmd_form.addRow("Ende G-Code:", self.end_gcode_edit)
        gc_lay.addLayout(cmd_form)
        tabs.addTab(tab_gcode, "G-Code + Air-Assist")

        # Tab 3: Custom G-Code Macro Buttons
        tab_macros = QWidget()
        mac_lay = QVBoxLayout(tab_macros)
        self.macro_edits: list[tuple[QLineEdit, QPlainTextEdit]] = []
        for idx in range(3):
            grp = QGroupBox(f"Custom Makro-Button #{idx + 1}")
            mf = QFormLayout(grp)
            lbl_in = QLineEdit()
            lbl_in.setPlaceholderText("Button-Text (leer = deaktiviert)")
            code_in = QPlainTextEdit()
            code_in.setMaximumHeight(50)
            code_in.setPlaceholderText("G-Code Zeilen (z.B. G90\\nG0 X0 Y400)")
            mf.addRow("Label:", lbl_in)
            mf.addRow("G-Code:", code_in)
            mac_lay.addWidget(grp)
            self.macro_edits.append((lbl_in, code_in))
        tabs.addTab(tab_macros, "Custom Makros")

        layout.addWidget(tabs)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._load_profile_into_ui(self.current_name)
        self.prof_combo.currentTextChanged.connect(self._on_profile_switched)
        btn_new.clicked.connect(self._add_profile)
        btn_dup.clicked.connect(self._duplicate_profile)
        btn_del.clicked.connect(self._delete_profile)

    def _load_profile_into_ui(self, name: str) -> None:
        m = {**DEFAULT_MACHINE_PROFILE, **self.machines.get(name, {})}
        self.name_edit.setText(name)
        proto = m.get(
            "protocol",
            "linuxcnc" if str(m.get("connection_target", "")).startswith("linuxcnc://") else "grbl"
        )
        p_idx = self.proto_combo.findData(proto)
        self.proto_combo.blockSignals(True)
        if p_idx >= 0:
            self.proto_combo.setCurrentIndex(p_idx)
        self.proto_combo.blockSignals(False)
        self.port_combo.setCurrentText(str(m.get("connection_target", "/dev/ttyUSB0")))
        self.baud_combo.setCurrentText(str(m.get("baudrate", 115200)))
        self.width_spin.setValue(float(m.get("bed_width", 400.0)))
        self.height_spin.setValue(float(m.get("bed_height", 415.0)))
        self.origin_combo.setCurrentIndex(1 if m.get("origin") == "top_left" else 0)
        self.has_z_chk.setChecked(bool(m.get("has_z_axis", False)))
        self.z_safe_spin.setValue(float(m.get("z_safe_height", 5.0)))
        self.z_safe_spin.setEnabled(self.has_z_chk.isChecked())

        self.mode_combo.setCurrentIndex(1 if m.get("control_mode") == "linuxcnc_m67" else 0)
        self.s_max_spin.setValue(float(m.get("s_max", 1000.0)))
        self.m67_spin.setValue(int(m.get("m67_channel", 0)))
        self.laser_on_edit.setText(m.get("laser_on_cmd", "M4"))
        self.laser_off_edit.setText(m.get("laser_off_cmd", "M5"))
        self.air_on_edit.setPlainText(m.get("air_on_cmd", "M8"))
        self.air_off_edit.setPlainText(m.get("air_off_cmd", "M9"))
        self.start_gcode_edit.setPlainText(m.get("start_gcode", "G21\nG90"))
        self.end_gcode_edit.setPlainText(m.get("end_gcode", "M5\nG0 X0 Y0"))

        macros = m.get("custom_macros", [])
        for i, (lbl_in, code_in) in enumerate(self.macro_edits):
            if i < len(macros):
                lbl_in.setText(macros[i].get("label", ""))
                code_in.setPlainText(macros[i].get("gcode", ""))
            else:
                lbl_in.clear()
                code_in.clear()

    def _collect_ui_into_profile(self, old_name: str) -> str:
        new_name = self.name_edit.text().strip() or old_name
        macros = []
        for lbl_in, code_in in self.macro_edits:
            lbl = lbl_in.text().strip()
            code = code_in.toPlainText().strip()
            if lbl and code:
                macros.append({"label": lbl, "gcode": code})

        profile = {
            "name": new_name,
            "protocol": self.proto_combo.currentData(),
            "connection_target": self.port_combo.currentText().strip(),
            "baudrate": int(self.baud_combo.currentText()),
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
            "air_on_cmd": self.air_on_edit.toPlainText().strip() or "M8",
            "air_off_cmd": self.air_off_edit.toPlainText().strip() or "M9",
            "start_gcode": self.start_gcode_edit.toPlainText().strip(),
            "end_gcode": self.end_gcode_edit.toPlainText().strip(),
            "custom_macros": macros,
        }
        if new_name != old_name and old_name in self.machines:
            del self.machines[old_name]
        self.machines[new_name] = profile
        return new_name

    def _on_profile_switched(self, new_name: str) -> None:
        if not new_name or new_name == self.current_name:
            return
        saved_name = self._collect_ui_into_profile(self.current_name)
        self.prof_combo.blockSignals(True)
        self.prof_combo.clear()
        self.prof_combo.addItems(list(self.machines.keys()))
        self.prof_combo.setCurrentText(new_name)
        self.prof_combo.blockSignals(False)
        self.current_name = new_name if new_name in self.machines else saved_name
        self._load_profile_into_ui(self.current_name)

    def _on_protocol_preset_changed(self) -> None:
        proto = self.proto_combo.currentData()
        if proto == "linuxcnc":
            if not self.port_combo.currentText().startswith("linuxcnc://"):
                self.port_combo.setCurrentText("linuxcnc://local")
            self.mode_combo.setCurrentIndex(1)
            self.s_max_spin.setValue(1.0)
            self.laser_on_edit.setText("M3 S1")
            self.has_z_chk.setChecked(True)
        else:
            if self.port_combo.currentText().startswith("linuxcnc://"):
                self.port_combo.setCurrentText("/dev/ttyACM0")
            self.mode_combo.setCurrentIndex(0)
            if self.s_max_spin.value() <= 1.0:
                self.s_max_spin.setValue(1000.0)
            self.laser_on_edit.setText("M4")

    def _add_profile(self) -> None:
        name, ok = QInputDialog.getText(self, "Neues Maschinenprofil", "Name der Maschine:")
        if ok and name.strip():
            name = name.strip()
            self._collect_ui_into_profile(self.current_name)
            self.machines[name] = {**DEFAULT_MACHINE_PROFILE, "name": name}
            self.current_name = name
            self.prof_combo.blockSignals(True)
            self.prof_combo.clear()
            self.prof_combo.addItems(list(self.machines.keys()))
            self.prof_combo.setCurrentText(name)
            self.prof_combo.blockSignals(False)
            self._load_profile_into_ui(name)

    def _duplicate_profile(self) -> None:
        cur = self._collect_ui_into_profile(self.current_name)
        copy_name = f"{cur} (Kopie)"
        self.machines[copy_name] = {**json.loads(json.dumps(self.machines[cur])), "name": copy_name}
        self.current_name = copy_name
        self.prof_combo.blockSignals(True)
        self.prof_combo.clear()
        self.prof_combo.addItems(list(self.machines.keys()))
        self.prof_combo.setCurrentText(copy_name)
        self.prof_combo.blockSignals(False)
        self._load_profile_into_ui(copy_name)

    def _delete_profile(self) -> None:
        if len(self.machines) <= 1:
            QMessageBox.warning(self, "Maschinenprofile", "Mindestens ein Maschinenprofil muss erhalten bleiben.")
            return
        del self.machines[self.current_name]
        self.current_name = next(iter(self.machines.keys()))
        self.prof_combo.blockSignals(True)
        self.prof_combo.clear()
        self.prof_combo.addItems(list(self.machines.keys()))
        self.prof_combo.setCurrentText(self.current_name)
        self.prof_combo.blockSignals(False)
        self._load_profile_into_ui(self.current_name)

    def _save_and_accept(self) -> None:
        final_name = self._collect_ui_into_profile(self.current_name)
        self.cfg["machines"] = self.machines
        self.cfg["active_machine"] = final_name
        sync_flat_machine_keys(self.cfg)
        self.accept()

    def get_config(self) -> dict:
        return self.cfg

