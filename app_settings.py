"""
OpenBurn - Persistent Application & Multi-Machine Configuration
Stores platform-specific JSON config (Linux/macOS ~/.config/openburn,
Windows %APPDATA%/openburn), manages multiple named machine profiles
(each with connection endpoint, bed size, Z-axis flag, custom Air-Assist
M-codes, and custom macro buttons), and provides the Program Settings dialog.
"""

import json
import os
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QApplication, QDialog, QFormLayout, QComboBox, QPushButton,
    QColorDialog, QDialogButtonBox
)
from i18n import tr

def get_config_path() -> str:
    """Returns cross-platform path to OpenBurn's persistent config.json."""
    if os.name == "nt":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    else:
        base = os.path.join(os.path.expanduser("~"), ".config")
    cfg_dir = os.path.join(base, "openburn")
    os.makedirs(cfg_dir, exist_ok=True)
    return os.path.join(cfg_dir, "config.json")

DEFAULT_MACHINE_PROFILE = {
    "name": "CR-Laser Falcon / GRBL",
    "connection_target": "/dev/ttyUSB0",
    "baudrate": 115200,
    "bed_width": 400.0,
    "bed_height": 415.0,
    "origin": "bottom_left",
    "has_z_axis": False,
    "z_safe_height": 5.0,
    "control_mode": "spindle",
    "s_max": 1000.0,
    "m67_channel": 0,
    "laser_on_cmd": "M4",
    "laser_off_cmd": "M5",
    "air_on_cmd": "M8",
    "air_off_cmd": "M9",
    "start_gcode": "G21 ; Millimeters\nG90 ; Absolute positioning",
    "end_gcode": "M5 ; Laser off\nG0 X0 Y0 ; Return home",
    "custom_macros": [
        {"label": "Park Rear", "gcode": "G90\nG0 X0 Y400"},
        {"label": "Center Bed", "gcode": "G90\nG0 X200 Y207"},
    ],
}

DEFAULT_LINUXCNC_PROFILE = {
    **DEFAULT_MACHINE_PROFILE,
    "name": "LinuxCNC Local (M67)",
    "connection_target": "linuxcnc://local",
    "baudrate": 115200,
    "bed_width": 400.0,
    "bed_height": 400.0,
    "has_z_axis": True,
    "z_safe_height": 5.0,
    "control_mode": "linuxcnc_m67",
    "s_max": 1.0,
    "m67_channel": 0,
    "laser_on_cmd": "M3 S1",
    "laser_off_cmd": "M5",
    "air_on_cmd": "M8",
    "air_off_cmd": "M9",
    "start_gcode": "G21\nG90",
    "end_gcode": "M5\nG0 X0 Y0",
    "custom_macros": [
        {"label": "Safe Z", "gcode": "G90\nG0 Z5"},
        {"label": "Park X0 Y0", "gcode": "G90\nG0 X0 Y0"},
    ],
}

DEFAULT_APP_CONFIG = {
    "language": "en",
    "ui_theme": "system",
    "canvas_bg": "#1e1e1e",
    "grid_major": "#444444",
    "grid_minor": "#2a2a2a",
    "recent_files": [],
    "active_machine": "CR-Laser Falcon / GRBL",
    "machines": {
        "CR-Laser Falcon / GRBL": dict(DEFAULT_MACHINE_PROFILE),
        "LinuxCNC Local (M67)": dict(DEFAULT_LINUXCNC_PROFILE),
    },
}

def get_active_machine(cfg: dict) -> dict:
    """Returns the currently selected machine profile merged with safe defaults."""
    machines = cfg.get("machines") or {}
    active_name = cfg.get("active_machine", "")
    if active_name not in machines and machines:
        active_name = next(iter(machines.keys()))
        cfg["active_machine"] = active_name
    base = dict(DEFAULT_MACHINE_PROFILE)
    if active_name in machines:
        base.update(machines[active_name])
        base["name"] = active_name
    return base

def sync_flat_machine_keys(cfg: dict) -> dict:
    """Mirrors active machine profile keys onto top-level cfg for seamless compatibility."""
    m = get_active_machine(cfg)
    for k, v in m.items():
        cfg[k] = v
    return cfg

def load_full_config() -> dict:
    """Loads saved config, migrating legacy single-machine configs to multi-machine profiles."""
    cfg = json.loads(json.dumps(DEFAULT_APP_CONFIG))
    path = get_config_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            cfg.update(saved)

            if "machines" not in saved or not saved.get("machines"):
                migrated = dict(DEFAULT_MACHINE_PROFILE)
                for key in DEFAULT_MACHINE_PROFILE:
                    if key in saved:
                        migrated[key] = saved[key]
                m_name = migrated.get("name") or "Default Laser"
                migrated["name"] = m_name
                cfg["machines"] = {
                    m_name: migrated,
                    "LinuxCNC Local (M67)": dict(DEFAULT_LINUXCNC_PROFILE),
                }
                cfg["active_machine"] = m_name
        except Exception:
            pass
    return sync_flat_machine_keys(cfg)

def save_full_config(cfg: dict) -> None:
    """Writes full application and multi-machine config to disk."""
    sync_flat_machine_keys(cfg)
    with open(get_config_path(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

def apply_ui_theme(app: QApplication, theme_mode: str = "system") -> None:
    """Leaves native OS/desktop styling untouched in 'system' mode, or applies Fusion Dark/Light."""
    if app is None or theme_mode == "system":
        return

    app.setStyle("Fusion")
    if theme_mode == "light":
        app.setPalette(app.style().standardPalette())
        return

    dark = QPalette()
    dark.setColor(QPalette.Window, QColor("#252526"))
    dark.setColor(QPalette.WindowText, Qt.white)
    dark.setColor(QPalette.Base, QColor("#1e1e1e"))
    dark.setColor(QPalette.AlternateBase, QColor("#2d2d30"))
    dark.setColor(QPalette.Text, Qt.white)
    dark.setColor(QPalette.Button, QColor("#333337"))
    dark.setColor(QPalette.ButtonText, Qt.white)
    dark.setColor(QPalette.Highlight, QColor("#007acc"))
    dark.setColor(QPalette.HighlightedText, Qt.white)
    app.setPalette(dark)

class AppSettingsDialog(QDialog):
    """Modal dialog for UI language, UI theme, and workspace grid colors."""

    def __init__(self, current_cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("app_settings_title"))
        self.cfg = dict(current_cfg)
        form = QFormLayout(self)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem("English", "en")
        self.lang_combo.addItem("Deutsch", "de")
        idx = self.lang_combo.findData(self.cfg.get("language", "en"))
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("System (Auto)", "system")
        self.theme_combo.addItem("Dark", "dark")
        self.theme_combo.addItem("Light", "light")
        t_idx = self.theme_combo.findData(self.cfg.get("ui_theme", "system"))
        if t_idx >= 0:
            self.theme_combo.setCurrentIndex(t_idx)

        self.bg_btn = self._color_btn("canvas_bg")
        self.maj_btn = self._color_btn("grid_major")
        self.min_btn = self._color_btn("grid_minor")

        form.addRow(tr("lbl_language"), self.lang_combo)
        form.addRow("UI Theme:", self.theme_combo)
        form.addRow(tr("lbl_canvas_bg"), self.bg_btn)
        form.addRow(tr("lbl_grid_major"), self.maj_btn)
        form.addRow(tr("lbl_grid_minor"), self.min_btn)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def _color_btn(self, key: str) -> QPushButton:
        btn = QPushButton(self.cfg[key])
        btn.setStyleSheet(f"background-color: {self.cfg[key]}; color: #ffffff; font-weight: bold;")
        btn.clicked.connect(lambda: self._pick_color(key, btn))
        return btn

    def _pick_color(self, key: str, btn: QPushButton) -> None:
        col = QColorDialog.getColor(
            QColor(self.cfg[key]), self, "Select Color", QColorDialog.DontUseNativeDialog
        )
        if col.isValid():
            self.cfg[key] = col.name()
            btn.setText(col.name())
            btn.setStyleSheet(f"background-color: {col.name()}; color: #ffffff; font-weight: bold;")

    def get_config(self) -> dict:
        self.cfg["language"] = self.lang_combo.currentData()
        self.cfg["ui_theme"] = self.theme_combo.currentData()
        return self.cfg

