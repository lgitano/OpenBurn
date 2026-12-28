"""
OpenBurn - Persistent Material Preset Library
Stores and applies reusable cut/engrave parameter presets in a cross-platform
user configuration directory.
"""

import json
import os
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QComboBox, QPushButton, QInputDialog
)

DEFAULT_MATERIALS = {
    "3mm Pappelsperrholz (Cut)": {"mode": "line", "speed": 450, "power": 95.0, "passes": 1, "z_step": 0.0, "kerf": 0.08, "interval": 0.1},
    "3mm Pappelsperrholz (Engrave)": {"mode": "fill", "speed": 3000, "power": 35.0, "passes": 1, "z_step": 0.0, "kerf": 0.0, "interval": 0.12},
    "Schiefer (Engrave)": {"mode": "fill", "speed": 2500, "power": 50.0, "passes": 1, "z_step": 0.0, "kerf": 0.0, "interval": 0.10},
    "Karton / Papier (Cut)": {"mode": "line", "speed": 1800, "power": 40.0, "passes": 1, "z_step": 0.0, "kerf": 0.05, "interval": 0.1},
}


def _get_materials_filepath() -> str:
    config_dir = QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation)
    if not config_dir:
        config_dir = os.path.expanduser("~/.openburn")
    os.makedirs(config_dir, exist_ok=True)
    return os.path.join(config_dir, "materials.json")


class MaterialLibraryWidget(QGroupBox):
    """Compact preset selector allowing users to load or save layer parameters."""

    def __init__(self, get_layer_cfg_cb, apply_layer_cfg_cb):
        super().__init__("Material-Bibliothek")
        self.get_layer_cfg = get_layer_cfg_cb
        self.apply_layer_cfg = apply_layer_cfg_cb
        self.materials = self._load()

        row = QHBoxLayout(self)
        self.combo = QComboBox()
        self.combo.addItems(sorted(self.materials.keys()))

        apply_btn = QPushButton("Laden")
        save_btn = QPushButton("+ Speichern")
        apply_btn.clicked.connect(self._on_apply)
        save_btn.clicked.connect(self._on_save)

        row.addWidget(self.combo, stretch=2)
        row.addWidget(apply_btn)
        row.addWidget(save_btn)

    def _load(self) -> dict:
        path = _get_materials_filepath()
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return {**DEFAULT_MATERIALS, **json.load(f)}
            except Exception:
                pass
        return DEFAULT_MATERIALS.copy()

    def _save(self) -> None:
        with open(_get_materials_filepath(), "w", encoding="utf-8") as f:
            json.dump(self.materials, f, indent=4)

    def _on_apply(self) -> None:
        name = self.combo.currentText()
        if name in self.materials:
            self.apply_layer_cfg(self.materials[name].copy())

    def _on_save(self) -> None:
        cfg = self.get_layer_cfg()
        if not cfg:
            return
        name, ok = QInputDialog.getText(self, "Material speichern", "Material-Name (z.B. 4mm Birke Cut):")
        if ok and name.strip():
            self.materials[name.strip()] = cfg.copy()
            self._save()
            self.combo.clear()
            self.combo.addItems(sorted(self.materials.keys()))
            self.combo.setCurrentText(name.strip())

