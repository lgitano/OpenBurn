"""
OpenBurn - Undo/Redo History & Dirty-State Manager
Maintains an in-memory snapshot stack of workspace items and layer settings
for Ctrl+Z / Ctrl+Y history traversal and unsaved-changes tracking.
"""

import copy
import os
from shapes import VectorShapeItem
from svg_item import TransformableSvgItem

class HistoryManager:
    """Manages undo/redo snapshots and tracks unsaved document modifications."""

    def __init__(self, canvas, settings_widget, max_steps: int = 30):
        self.canvas = canvas
        self.settings = settings_widget
        self.max_steps = max_steps
        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []
        self.is_dirty: bool = False

    def _capture_snapshot(self) -> dict:
        items_data = []
        # Preserve bottom-to-top stacking order
        for item in reversed(self.canvas.scene.items()):
            if isinstance(item, VectorShapeItem):
                items_data.append({
                    "type": "shape",
                    "shape_type": item.shape_type,
                    "color": item.color_hex,
                    "polylines": copy.deepcopy(item.raw_polylines),
                    "pos": (item.pos().x(), item.pos().y()),
                    "scale": item.scale(),
                    "rotation": item.rotation(),
                })
            elif isinstance(item, TransformableSvgItem):
                items_data.append({
                    "type": "svg",
                    "filepath": item.filepath,
                    "pos": (item.pos().x(), item.pos().y()),
                    "scale": item.scale(),
                    "rotation": item.rotation(),
                })
        return {
            "items": items_data,
            "layers": copy.deepcopy(self.settings.get_all_layer_settings()),
        }

    def _restore_snapshot(self, snap: dict) -> None:
        self.canvas.scene.clear()
        for entry in snap["items"]:
            if entry["type"] == "shape":
                it = VectorShapeItem(entry["shape_type"], entry["color"])
                it.set_polylines(entry["polylines"])
                it.setPos(*entry["pos"])
                it.setScale(entry["scale"])
                it.setRotation(entry["rotation"])
                self.canvas.scene.addItem(it)
            elif entry["type"] == "svg" and os.path.exists(entry["filepath"]):
                it = self.canvas.load_svg(entry["filepath"])
                it.setPos(*entry["pos"])
                it.setScale(entry["scale"])
                it.setRotation(entry["rotation"])

        self.settings.layers = copy.deepcopy(snap["layers"])
        self.settings.current_color = None
        self.settings._refresh_table()

    def reset(self) -> None:
        """Initializes history with the current clean state (e.g., after load/clear)."""
        self.undo_stack = [self._capture_snapshot()]
        self.redo_stack.clear()
        self.is_dirty = False

    def record(self) -> None:
        """Records a new state snapshot after a user modification."""
        snap = self._capture_snapshot()
        if self.undo_stack and snap == self.undo_stack[-1]:
            return
        self.undo_stack.append(snap)
        if len(self.undo_stack) > self.max_steps:
            self.undo_stack.pop(0)
        self.redo_stack.clear()
        self.is_dirty = True

    def undo(self) -> bool:
        if len(self.undo_stack) <= 1:
            return False
        current = self.undo_stack.pop()
        self.redo_stack.append(current)
        self._restore_snapshot(self.undo_stack[-1])
        self.is_dirty = True
        return True

    def redo(self) -> bool:
        if not self.redo_stack:
            return False
        next_snap = self.redo_stack.pop()
        self.undo_stack.append(next_snap)
        self._restore_snapshot(next_snap)
        self.is_dirty = True
        return True

