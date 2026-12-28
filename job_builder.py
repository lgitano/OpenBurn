"""
OpenBurn - Scene Geometry Collector & Job Builder
Aggregates transformed polylines from SVGs, native shapes, and imported G-code
in user-defined layer priority order and builds complete G-code jobs or frame bounds.
"""

from PySide6.QtCore import QPointF
from svg_item import TransformableSvgItem
from svg_parser import extract_svg_layers
from shapes import VectorShapeItem
from gcode_importer import GCodeCanvasItem
from gcode_gen import GCodeGenerator
from raster_engraver import RasterImageItem, generate_raster_gcode


def collect_scene_layers(scene) -> dict[str, list]:
    """Collects all vector polylines on the canvas grouped by layer hex color."""
    combined: dict[str, list] = {}
    for item in scene.items():
        if isinstance(item, TransformableSvgItem):
            for color, polys in extract_svg_layers(item.filepath, item).items():
                combined.setdefault(color, []).extend(polys)
        elif isinstance(item, VectorShapeItem):
            polys = item.get_scene_polylines()
            if polys:
                combined.setdefault(item.color_hex, []).extend(polys)
        elif isinstance(item, GCodeCanvasItem):
            for poly in item.paths_data:
                pts = [(item.mapToScene(QPointF(x, y)).x(), item.mapToScene(QPointF(x, y)).y()) for x, y in poly]
                combined.setdefault("#ff9900", []).append(pts)
    return combined


def compute_frame_data(scene, machine_cfg: dict, job_options: dict):
    """Returns all machine-space points and whether 'Current Position' origin is active."""
    layers = collect_scene_layers(scene)
    all_pts = [pt for polys in layers.values() for poly in polys for pt in poly]
    for it in scene.items():
        if isinstance(it, RasterImageItem):
            r = it.mapRectToScene(it.boundingRect())
            all_pts.extend([(r.left(), r.top()), (r.right(), r.bottom())])
    if not all_pts:
        return None

    bed_h = machine_cfg["bed_height"]
    flip_y = machine_cfg["origin"] == "bottom_left"
    m_pts = [(p[0], (bed_h - p[1]) if flip_y else p[1]) for p in all_pts]
    return (m_pts, job_options["start_from"] == "current")


def build_job_gcode(scene, machine_cfg: dict, settings_widget) -> str | None:
    """Generates full G-code respecting the layer table's top-to-bottom priority order."""
    combined = collect_scene_layers(scene)
    raster_items = [i for i in scene.items() if isinstance(i, RasterImageItem)]
    if not combined and not raster_items:
        return None

    active_cfg = {**machine_cfg, **settings_widget.get_job_options()}
    layer_cfgs = settings_widget.get_all_layer_settings()

    # Preserve exact priority order defined in the UI layer table
    ordered_layers = {c: combined[c] for c in layer_cfgs.keys() if c in combined}
    for c, polys in combined.items():
        if c not in ordered_layers:
            ordered_layers[c] = polys

    gen = GCodeGenerator(layer_cfgs, active_cfg)
    gcode = gen.generate(ordered_layers) if ordered_layers else ""

    if raster_items:
        img_cfg = layer_cfgs.get("IMAGE (Raster)", {"speed": 2500, "power": 60.0, "interval": 0.12, "overscan": 2.5})
        r_blocks = [generate_raster_gcode(it, img_cfg, active_cfg) for it in raster_items]
        gcode = gcode + "\n" + "\n".join(r_blocks)
    return gcode

