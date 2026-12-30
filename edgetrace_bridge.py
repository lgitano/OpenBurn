"""
OpenBurn - OpenEdgeTrace v1.2.0 Plugin Bridge
Embeds OpenEdgeTrace's `EdgeTraceWidget` inside OpenBurn's side panel, shares
OpenBurn's active hardware connection via `MachineInterface`, provides an
optical camera selector, stacks viewports vertically, and integrates v1.2.0's
interactive CAD Geometry Reconstruction directly onto the laser bed.
"""

import os
import sys
import math
import glob
import cv2
import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QSplitter, QMessageBox, QGroupBox, QFormLayout
)
from shapes import VectorShapeItem

_BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
_SIBLING_PATH = os.path.abspath(os.path.join(_BASE_DIR, "..", "OpenEdgeTrace"))
for p in (_BASE_DIR, _SIBLING_PATH):
    if os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)

_IMPORT_ERR = ""
try:
    from plugin_widget import EdgeTraceWidget
    from machine import MachineInterface
    from camera_utils import open_camera_capture
except Exception as exc:
    EdgeTraceWidget = None
    MachineInterface = object
    open_camera_capture = None
    _IMPORT_ERR = str(exc)

try:
    from cad_dialog import CadReconstructionDialog
    from cad_fit import LineSegment, ArcSegment
except Exception:
    CadReconstructionDialog = None
    LineSegment = None
    ArcSegment = None


def _probe_working_cameras() -> list[tuple[int, str]]:
    """Probes capture-capable cameras using explicit /dev/videoN paths on Linux."""
    found: list[tuple[int, str]] = []
    if sys.platform.startswith("linux"):
        paths = sorted(
            glob.glob("/dev/video*"),
            key=lambda p: int(p.replace("/dev/video", "")) if p.replace("/dev/video", "").isdigit() else 999
        )
        for dev_path in paths:
            suffix = dev_path.replace("/dev/video", "")
            if not suffix.isdigit():
                continue
            idx = int(suffix)
            cap = cv2.VideoCapture(dev_path, cv2.CAP_V4L2)
            if cap.isOpened():
                ok, _ = cap.read()
                cap.release()
                if ok:
                    found.append((idx, f"Camera {idx} ({dev_path})"))
        return found

    backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
    for idx in range(6):
        cap = cv2.VideoCapture(idx, backend)
        if cap.isOpened():
            ok, _ = cap.read()
            cap.release()
            if ok:
                found.append((idx, f"Camera {idx}"))
    return found

class OpenBurnMachineAdapter(MachineInterface):
    """Forwards OpenEdgeTrace motion & camera calls to OpenBurn's active worker."""

    def __init__(self, control_widget):
        super().__init__()
        self.control = control_widget
        self._pos = [0.0, 0.0, 0.0]
        self._cap = None
        if self.control is not None:
            self.control.worker.status_sig.connect(self._on_status)

    def set_camera(self, cam_index: int) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        if sys.platform.startswith("linux"):
            cap = cv2.VideoCapture(f"/dev/video{cam_index}", cv2.CAP_V4L2)
            if cap.isOpened():
                self._cap = cap
                return
        if open_camera_capture is not None:
            self._cap = open_camera_capture(cam_index)

    def get_camera_frame(self) -> np.ndarray:
        if self._cap is not None and self._cap.isOpened():
            ok, frame = self._cap.read()
            if ok and frame is not None:
                return frame
        return np.zeros((360, 480, 3), dtype=np.uint8)

    def _on_status(self, state: str, x: float, y: float, z: float) -> None:
        self._pos = [x, y, z]

    def get_position(self) -> tuple[float, float]:
        return (self._pos[0], self._pos[1])

    def jog_velocity(self, vx_mm_s: float, vy_mm_s: float) -> None:
        if self.control is None:
            return
        speed = float(math.hypot(vx_mm_s, vy_mm_s)) * 60.0
        if speed < 1.0:
            return
        dt = 0.045
        self.control.worker.jog(dx=vx_mm_s * dt, dy=vy_mm_s * dt, feed=int(speed))

    def stop(self) -> None:
        if self.control is not None:
            self.control.worker.send_immediate(b"\x85")

    def send_raw_command(self, cmd: str) -> None:
        if self.control is not None:
            self.control.worker.send_command(cmd)

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


def _tessellate_cad_primitives(primitives: list, is_closed: bool) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for prim in primitives:
        if LineSegment is not None and isinstance(prim, LineSegment):
            if not pts:
                pts.append(prim.p1)
            pts.append(prim.p2)
        elif ArcSegment is not None and isinstance(prim, ArcSegment):
            cx, cy = prim.center
            r = prim.radius
            a1 = prim.start_angle_deg
            a2 = prim.end_angle_deg
            span = ((a2 - a1) % 360.0) if prim.ccw else -((a1 - a2) % 360.0)
            steps = max(8, int(abs(span) / 4.0))
            for i in range(steps + 1):
                if i == 0 and pts:
                    continue
                ang = math.radians(a1 + span * (i / steps))
                pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    if is_closed and len(pts) >= 3 and pts[0] != pts[-1]:
        pts.append(pts[0])
    return pts


class OpenEdgeTraceTab(QWidget):
    """Side-panel tab hosting OpenEdgeTrace v1.2.0 backed by OpenBurn's machine."""

    contour_imported = Signal(str)

    def __init__(self, canvas, machine_cfg_getter, control_widget=None):
        super().__init__()
        self.canvas = canvas
        self.get_machine_cfg = machine_cfg_getter
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        if EdgeTraceWidget is None:
            hint = QLabel(
                f"<b>OpenEdgeTrace Plugin not loaded</b><br><br>"
                f"Details: <code>{_IMPORT_ERR}</code><br><br>"
                "Ensure <code>OpenEdgeTrace</code> is cloned next to <code>OpenBurn</code>."
            )
            hint.setWordWrap(True)
            layout.addWidget(hint)
            layout.addStretch()
            return

        self.adapter = OpenBurnMachineAdapter(control_widget)

        cam_box = QGroupBox("Optical Camera")
        cam_form = QFormLayout(cam_box)
        self.cam_combo = QComboBox()

        cams = _probe_working_cameras()
        if not cams:
            cams = [(0, "Camera 0"), (2, "Camera 2")]
        for dev_idx, label in cams:
            self.cam_combo.addItem(label, dev_idx)

        btn_row = QHBoxLayout()
        btn_open_cam = QPushButton("Open Camera")
        btn_open_cam.clicked.connect(self._open_selected_camera)
        btn_rel_cam = QPushButton("Release")
        btn_rel_cam.clicked.connect(self.adapter.close)
        btn_row.addWidget(btn_open_cam)
        btn_row.addWidget(btn_rel_cam)

        cam_form.addRow("Device:", self.cam_combo)
        cam_form.addRow(btn_row)
        layout.addWidget(cam_box)

        self.tracer = EdgeTraceWidget(external_machine=self.adapter)

        splitter = self.tracer.findChild(QSplitter)
        if splitter is not None:
            splitter.setOrientation(Qt.Vertical)
            splitter.setChildrenCollapsible(False)
            self.tracer.viewport.setMinimumHeight(200)
            self.tracer.preview_widget.setMinimumHeight(180)
            splitter.setSizes([320, 260])

        if CadReconstructionDialog is not None and hasattr(self.tracer, "scan_box"):
            btn_cad = QPushButton("📐 CAD Reconstruct && Insert")
            btn_cad.setStyleSheet("padding: 5px; font-weight: bold;")
            btn_cad.clicked.connect(self._open_cad_reconstruction)
            scan_layout = self.tracer.scan_box.layout()
            if scan_layout is not None:
                scan_layout.insertWidget(max(0, scan_layout.count() - 1), btn_cad)

        layout.addWidget(self.tracer, 1)

#        if self.cam_combo.count() > 0:
#            self._open_selected_camera()

        self.tracer.contourReady.connect(self.import_traced_points)

    def _open_selected_camera(self) -> None:
        if self.cam_combo.count() > 0:
            self.adapter.set_camera(int(self.cam_combo.currentData()))

    def _open_cad_reconstruction(self) -> None:
        pts = getattr(self.tracer, "recorded_points", [])
        if len(pts) < 3:
            QMessageBox.warning(
                self, "CAD Reconstruction", "Record a contour first before reconstructing CAD primitives."
            )
            return

        dlg = CadReconstructionDialog(pts, self)
        insert_requested = False

        def _do_insert() -> None:
            nonlocal insert_requested
            insert_requested = True
            dlg.accept()

        btn_insert = QPushButton("Insert into Canvas")
        btn_insert.setStyleSheet("font-weight: bold; padding: 4px 10px;")
        btn_insert.clicked.connect(_do_insert)

        for lay in dlg.findChildren(QHBoxLayout):
            if lay.count() == 2 and any(
                isinstance(lay.itemAt(i).widget(), QPushButton) for i in range(lay.count())
            ):
                lay.insertWidget(0, btn_insert)
                break

        dlg.exec()
        if insert_requested and dlg.primitives:
            poly_pts = _tessellate_cad_primitives(dlg.primitives, dlg.is_closed)
            self.import_traced_points(poly_pts, dlg.is_closed)

    def import_traced_points(self, machine_pts: list[tuple[float, float]], is_closed: bool = False) -> None:
        if len(machine_pts) < 2:
            return

        cfg = self.get_machine_cfg()
        bed_h = cfg["bed_height"]
        flip_y = cfg["origin"] == "bottom_left"

        scene_pts = [(x, (bed_h - y) if flip_y else y) for x, y in machine_pts]
        if is_closed and scene_pts[0] != scene_pts[-1]:
            scene_pts.append(scene_pts[0])

        color = "#00aa00"
        item = VectorShapeItem("traced", color)
        item.set_polylines([scene_pts])
        self.canvas.scene.addItem(item)
        item.setSelected(True)
        self.contour_imported.emit(color)

