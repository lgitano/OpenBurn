"""
OpenBurn - Top Numeric Transform & Geometry Toolbar
Synchronizes X, Y, Width, Height, and Rotation spinboxes with the active
canvas selection and provides quick access to Grouping, Grid Arrays,
and Shapely Boolean operations.
"""

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QDoubleSpinBox, QCheckBox, QPushButton
)
from boolean_tools import apply_boolean_op
from i18n import tr


class TransformBarWidget(QWidget):
    """Horizontal toolbar positioned above the workspace canvas."""

    def __init__(self, canvas, machine_cfg_getter, group_cb, ungroup_cb, array_cb):
        super().__init__()
        self.canvas = canvas
        self.get_machine_cfg = machine_cfg_getter
        self._updating = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)

        self.x_spin = self._make_spin(-5000, 5000, " mm")
        self.y_spin = self._make_spin(-5000, 5000, " mm")
        self.w_spin = self._make_spin(0.1, 5000, " mm")
        self.h_spin = self._make_spin(0.1, 5000, " mm")
        self.rot_spin = self._make_spin(-360, 360, " °")
        self.lock_ratio = QCheckBox("🔒")
        self.lock_ratio.setChecked(True)
        self.lock_ratio.setToolTip("Lock aspect ratio")

        for lbl, w in [("X:", self.x_spin), ("Y:", self.y_spin),
                       ("B:", self.w_spin), ("H:", self.h_spin)]:
            layout.addWidget(QLabel(lbl))
            layout.addWidget(w)

        layout.addWidget(self.lock_ratio)
        layout.addWidget(QLabel("Winkel:"))
        layout.addWidget(self.rot_spin)

        # Grouping & Grid Array controls
        grp_btn = QPushButton(tr("btn_group"))
        ungrp_btn = QPushButton(tr("btn_ungroup"))
        arr_btn = QPushButton(tr("btn_array"))
        grp_btn.clicked.connect(group_cb)
        ungrp_btn.clicked.connect(ungroup_cb)
        arr_btn.clicked.connect(array_cb)

        layout.addSpacing(10)
        layout.addWidget(grp_btn)
        layout.addWidget(ungrp_btn)
        layout.addWidget(arr_btn)

        # Shapely Boolean operations (Union, Difference, Intersection)
        layout.addSpacing(10)
        for key, op in [("btn_union", "union"), ("btn_diff", "diff"), ("btn_inter", "inter")]:
            b_btn = QPushButton(tr(key))
            b_btn.clicked.connect(lambda _, o=op: self._run_boolean(o))
            layout.addWidget(b_btn)

        layout.addStretch()

        self.x_spin.valueChanged.connect(self._apply_pos)
        self.y_spin.valueChanged.connect(self._apply_pos)
        self.w_spin.valueChanged.connect(lambda v: self._apply_size(v, is_width=True))
        self.h_spin.valueChanged.connect(lambda v: self._apply_size(v, is_width=False))
        self.rot_spin.valueChanged.connect(self._apply_rot)

        self.canvas.scene.selectionChanged.connect(self.sync_from_selection)

    def _run_boolean(self, op_type: str) -> None:
        new_color = apply_boolean_op(self.canvas.scene, op_type)
        if new_color:
            self.canvas.shape_created.emit(new_color)

    def _make_spin(self, lo: float, hi: float, suffix: str) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(2)
        s.setSuffix(suffix)
        s.setFixedWidth(88)
        return s

    def sync_from_selection(self) -> None:
        """Reads scene bounds of the selected item and updates the toolbar spinboxes."""
        items = self.canvas.scene.selectedItems()
        if not items:
            return
        item = items[0]
        rect = item.mapRectToScene(item.boundingRect())
        cfg = self.get_machine_cfg()
        y_val = (cfg["bed_height"] - rect.bottom()) if cfg["origin"] == "bottom_left" else rect.top()

        self._updating = True
        self.x_spin.setValue(rect.left())
        self.y_spin.setValue(y_val)
        self.w_spin.setValue(rect.width())
        self.h_spin.setValue(rect.height())
        self.rot_spin.setValue(item.rotation())
        self._updating = False

    def _apply_pos(self) -> None:
        if self._updating:
            return
        items = self.canvas.scene.selectedItems()
        if not items:
            return
        item = items[0]
        rect = item.mapRectToScene(item.boundingRect())
        cfg = self.get_machine_cfg()
        target_y = (
            (cfg["bed_height"] - self.y_spin.value() - rect.height())
            if cfg["origin"] == "bottom_left" else self.y_spin.value()
        )
        item.moveBy(self.x_spin.value() - rect.left(), target_y - rect.top())

    def _apply_size(self, val: float, is_width: bool) -> None:
        if self._updating:
            return
        items = self.canvas.scene.selectedItems()
        if not items:
            return
        item = items[0]
        rect = item.mapRectToScene(item.boundingRect())
        cur = rect.width() if is_width else rect.height()
        if cur > 0:
            item.setScale(item.scale() * (val / cur))
            self.sync_from_selection()

    def _apply_rot(self, angle: float) -> None:
        if self._updating:
            return
        for item in self.canvas.scene.selectedItems():
            item.setRotation(angle)

