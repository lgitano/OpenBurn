"""
OpenBurn - OpenEdgeTrace Plugin Bridge
Shares OpenBurn's active hardware connection (USB Serial / FluidNC TCP / LinuxCNC)
with EdgeTraceWidget so only one connection and one jog pad exist, and stacks
the camera & live trace viewports vertically to fit cleanly in the side panel.
"""

import os
import sys
import numpy as np
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PySide6.QtCore import Signal
from shapes import VectorShapeItem

_SIBLING_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "OpenEdgeTrace"))
if os.path.isdir(_SIBLING_PATH) and _SIBLING_PATH not in sys.path:
    sys.path.insert(0, _SIBLING_PATH)

try:
    from plugin_widget import EdgeTraceWidget
    from machine import MachineInterface
    from camera_utils import open_camera_capture
except ImportError:
    EdgeTraceWidget = None
    MachineInterface = object
    open_camera_capture = None

class OpenBurnMachineAdapter(MachineInterface):
    """Forwards OpenEdgeTrace motion & camera calls to OpenBurn's active worker."""

    def __init__(self, control_widget):
        super().__init__()
        self.control = control_widget
        self._pos = [0.0, 0.0, 0.0]
        self._cap = None
        self.control.worker.status_sig.connect(self._on_status)

    def set_camera(self, cam_index: int) -> None:
        if self._cap is not None:
            self._cap.release()
        self._cap = open_camera_capture(cam_index)

    def get_camera_frame(self):
        if self._cap is not None and self._cap.isOpened():
            ok, frame = self._cap.read()
            if ok:
                return frame
        import numpy as np
        return np.zeros((480, 640, 3), dtype=np.uint8)

    def _on_status(self, state: str, x: float, y: float, z: float) -> None:
        self._pos = [x, y, z]

    def get_position(self) -> tuple[float, float]:
        return (self._pos[0], self._pos[1])

    def jog_velocity(self, vx_mm_s: float, vy_mm_s: float) -> None:
        speed = float((vx_mm_s**2 + vy_mm_s**2) ** 0.5) * 60.0
        if speed < 1.0:
            return
        dt = 0.045
        self.control.worker.jog(dx=vx_mm_s * dt, dy=vy_mm_s * dt, feed=int(speed))

    def stop(self) -> None:
        self.control.worker.send_immediate(b"\x85")

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()


class OpenEdgeTraceTab(QWidget):
    """Side-panel tab hosting EdgeTraceWidget backed by OpenBurn's machine connection."""

    contour_imported = Signal(str)

    def __init__(self, canvas, machine_cfg_getter, control_widget=None):
        super().__init__()
        self.canvas = canvas
        self.get_machine_cfg = machine_cfg_getter
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)

        if EdgeTraceWidget is None:
            hint = QLabel(
                "<b>OpenEdgeTrace Plugin not found</b><br><br>"
                "Clone <code>OpenEdgeTrace</code> next to the <code>OpenBurn</code> folder "
                "to enable live optical template scanning."
            )
            hint.setWordWrap(True)
            layout.addWidget(hint)
            layout.addStretch()
            return

        adapter = OpenBurnMachineAdapter(control_widget) if control_widget else None

        # Try passing the clean embedded layout flags; fall back gracefully if older version
        try:
            self.tracer = EdgeTraceWidget(
                external_machine=adapter,
                hide_jog=False,
                vertical_viewports=True
            )
        except TypeError:
            self.tracer = EdgeTraceWidget(external_machine=adapter)

        layout.addWidget(self.tracer)
        self.tracer.contourReady.connect(self.import_traced_points)

    def import_traced_points(self, machine_pts: list[tuple[float, float]], is_closed: bool = False) -> None:
        """Converts traced machine-space (mm) points into an editable VectorShapeItem."""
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

