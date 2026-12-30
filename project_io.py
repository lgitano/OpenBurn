"""
OpenBurn - Native Project Serialization (.oburn)
Saves and restores workspace items (native vector shapes, SVG references,
transforms) along with all configured cut/engrave layer parameters in JSON format.
"""

import json
import os
from shapes import VectorShapeItem
from svg_item import TransformableSvgItem

def _to_plain_floats(polylines) -> list[list[list[float]]]:
    return [[[float(x), float(y)] for x, y in poly] for poly in polylines]

def save_oburn_project(filepath: str, scene, layers_cfg: dict) -> None:
    """Serializes all supported canvas items and layer settings to a .oburn JSON file."""
    items_data = []
    for item in scene.items():
        if isinstance(item, VectorShapeItem):
            items_data.append({
                "type": "shape",
                "shape_type": item.shape_type,
                "color": item.color_hex,
                "polylines": item.raw_polylines,
                "pos": [item.pos().x(), item.pos().y()],
                "scale": item.scale(),
                "rotation": item.rotation(),
            })
        elif isinstance(item, TransformableSvgItem):
            items_data.append({
                "type": "svg",
                "filepath": item.filepath,
                "pos": [item.pos().x(), item.pos().y()],
                "scale": item.scale(),
                "rotation": item.rotation(),
            })

    data = {"version": 1, "layers": layers_cfg, "items": items_data}
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_oburn_project(filepath: str, canvas, settings_widget) -> None:
    """Clears the current workspace and reconstructs items and layers from a .oburn file."""
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    canvas.scene.clear()
    settings_widget.clear_layers()

    for entry in data.get("items", []):
        if entry["type"] == "shape":
            it = VectorShapeItem(entry["shape_type"], entry["color"])
            it.set_polylines(entry["polylines"])
            it.setPos(*entry["pos"])
            it.setScale(entry["scale"])
            it.setRotation(entry["rotation"])
            canvas.scene.addItem(it)
        elif entry["type"] == "svg" and os.path.exists(entry["filepath"]):
            it = canvas.load_svg(entry["filepath"])
            it.setPos(*entry["pos"])
            it.setScale(entry["scale"])
            it.setRotation(entry["rotation"])

    saved_layers = data.get("layers", {})
    if saved_layers:
        settings_widget.layers = saved_layers
        settings_widget._refresh_table()

