"""
OpenBurn - Scene Geometry Collector & Job Builder
Aggregates transformed polylines from SVGs, native shapes, and imported G-code
in user-defined layer priority order (optionally restricted to selected items)
and builds complete G-code jobs or frame bounds.
"""

from PySide6.QtCore import QPointF
from svg_item import TransformableSvgItem
from svg_parser import extract_svg_layers
from shapes import VectorShapeItem
from gcode_importer import GCodeCanvasItem
from gcode_gen import GCodeGenerator
from raster_engraver import RasterImageItem, generate_raster_gcode

def collect_scene_layers(scene, only_selected: bool = False) -> dict[str, list]:
    """Collects vector polylines on the canvas grouped by layer hex color."""
    combined: dict[str, list] = {}
    items = scene.selectedItems() if only_selected else scene.items()
    for item in items:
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
    only_sel = job_options.get("cut_selected", False)
    layers = collect_scene_layers(scene, only_selected=only_sel)
    all_pts = [pt for polys in layers.values() for poly in polys for pt in poly]

    items = scene.selectedItems() if only_sel else scene.items()
    for it in items:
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
    """Generates full G-code respecting layer order and 'Cut Selected Graphics Only'."""
    job_opts = settings_widget.get_job_options()
    only_sel = job_opts.get("cut_selected", False)

    combined = collect_scene_layers(scene, only_selected=only_sel)
    items = scene.selectedItems() if only_sel else scene.items()
    raster_items = [i for i in items if isinstance(i, RasterImageItem)]
    if not combined and not raster_items:
        return None

    active_cfg = {**machine_cfg, **job_opts}
    layer_cfgs = settings_widget.get_all_layer_settings()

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

