"""
OpenBurn - Application & UI Settings Module
Handles cross-platform configuration storage (Linux, Windows, macOS)
and provides the Program Settings dialog.
"""

import json
import os
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QPushButton,
    QColorDialog, QDialogButtonBox, QComboBox
)
from PySide6.QtGui import QColor
from machine_setup import DEFAULT_CONFIG as DEFAULT_MACHINE
from i18n import tr

DEFAULT_APP_CONFIG = {
    "language": "en",
    "canvas_bg": "#1e1e1e",
    "grid_major": "#3d3d3d",
    "grid_minor": "#2a2a2a",
    **DEFAULT_MACHINE
}


def get_config_filepath() -> str:
    """Returns a writable, OS-appropriate path for openburn_config.json."""
    config_dir = QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation)
    if not config_dir:
        config_dir = os.path.expanduser("~/.openburn")
    os.makedirs(config_dir, exist_ok=True)
    return os.path.join(config_dir, "openburn_config.json")


def load_full_config() -> dict:
    """Loads persisted settings from disk, falling back to defaults."""
    path = get_config_filepath()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return {**DEFAULT_APP_CONFIG, **json.load(f)}
        except Exception:
            pass
    return DEFAULT_APP_CONFIG.copy()


def save_full_config(cfg: dict) -> None:
    """Saves the current configuration dictionary to disk as formatted JSON."""
    path = get_config_filepath()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4)


class AppSettingsDialog(QDialog):
    """Dialog for configuring UI language and workspace grid colors."""

    def __init__(self, current_cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("app_settings_title"))
        self.resize(420, 260)
        self.cfg = current_cfg.copy()

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.lang_combo = QComboBox()
        self.lang_combo.addItem("Deutsch (DE)", "de")
        self.lang_combo.addItem("English (EN)", "en")
        self.lang_combo.setCurrentIndex(0 if self.cfg.get("language", "de") == "de" else 1)

        self.bg_btn = self._make_color_btn(self.cfg["canvas_bg"])
        self.maj_btn = self._make_color_btn(self.cfg["grid_major"])
        self.min_btn = self._make_color_btn(self.cfg["grid_minor"])

        self.bg_btn.clicked.connect(lambda: self._pick_color("canvas_bg", self.bg_btn))
        self.maj_btn.clicked.connect(lambda: self._pick_color("grid_major", self.maj_btn))
        self.min_btn.clicked.connect(lambda: self._pick_color("grid_minor", self.min_btn))

        form.addRow(tr("lbl_language"), self.lang_combo)
        form.addRow(tr("lbl_canvas_bg"), self.bg_btn)
        form.addRow(tr("lbl_grid_major"), self.maj_btn)
        form.addRow(tr("lbl_grid_minor"), self.min_btn)
        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _make_color_btn(self, hex_c: str) -> QPushButton:
        btn = QPushButton(hex_c)
        txt_col = "#fff" if QColor(hex_c).lightness() < 128 else "#000"
        btn.setStyleSheet(f"background-color: {hex_c}; color: {txt_col}; padding: 5px;")
        return btn

    def _pick_color(self, key: str, btn: QPushButton) -> None:
        col = QColorDialog.getColor(QColor(self.cfg[key]), self, "Select Color")
        if col.isValid():
            self.cfg[key] = col.name()
            txt_col = "#fff" if col.lightness() < 128 else "#000"
            btn.setText(col.name())
            btn.setStyleSheet(f"background-color: {col.name()}; color: {txt_col}; padding: 5px;")

    def get_config(self) -> dict:
        self.cfg["language"] = self.lang_combo.currentData()
        return self.cfg

