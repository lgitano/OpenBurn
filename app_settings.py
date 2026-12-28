"""
OpenBurn - Persistent Application & Machine Configuration
Stores platform-specific JSON config (Linux/macOS ~/.config/openburn,
Windows %APPDATA%/openburn) and provides the Program Settings dialog
with live EN/DE language and System/Dark/Light theme switching.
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

DEFAULT_APP_CONFIG = {
    "language": "en",
    "ui_theme": "system",  # "system", "dark", or "light"
    "canvas_bg": "#1e1e1e",
    "grid_major": "#444444",
    "grid_minor": "#2a2a2a",
    "name": "Default Laser",
    "bed_width": 400.0,
    "bed_height": 400.0,
    "origin": "bottom_left",
    "control_mode": "spindle",
    "s_max": 1000.0,
    "m67_channel": 0,
    "laser_on_cmd": "M4",
    "laser_off_cmd": "M5",
    "start_gcode": "G21\nG90",
    "end_gcode": "M5\nG0 X0 Y0",
    "recent_files": [],
}

def load_full_config() -> dict:
    """Loads saved config merged with defaults."""
    cfg = dict(DEFAULT_APP_CONFIG)
    path = get_config_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg

def save_full_config(cfg: dict) -> None:
    """Writes full application and machine config to disk."""
    with open(get_config_path(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

def apply_ui_theme(app: QApplication, theme_mode: str = "system") -> None:
    """Applies Fusion style and matches system color scheme (or forced Dark/Light)."""
    if app is None:
        return
    app.setStyle("Fusion")
    is_dark = (
        theme_mode == "dark"
        or (theme_mode == "system" and app.styleHints().colorScheme() == Qt.ColorScheme.Dark)
    )
    if not is_dark:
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
        col = QColorDialog.getColor(QColor(self.cfg[key]), self)
        if col.isValid():
            self.cfg[key] = col.name()
            btn.setText(col.name())
            btn.setStyleSheet(f"background-color: {col.name()}; color: #ffffff; font-weight: bold;")

    def get_config(self) -> dict:
        self.cfg["language"] = self.lang_combo.currentData()
        self.cfg["ui_theme"] = self.theme_combo.currentData()
        return self.cfg

