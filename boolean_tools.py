"""
OpenBurn - 2D Boolean Geometry Operations
Uses Shapely to perform Union, Difference (A - B), and Intersection
on selected VectorShapeItems, preserving both exterior contours and interior holes.
"""

from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapes import VectorShapeItem


def _item_to_polygon(item: VectorShapeItem):
    """Converts a VectorShapeItem's scene polylines into a valid Shapely geometry."""
    polys = item.get_scene_polylines()
    valid = []
    for pts in polys:
        if len(pts) >= 3:
            p = Polygon(pts)
            if not p.is_valid:
                p = p.buffer(0)
            if not p.is_empty:
                valid.append(p)
    return unary_union(valid) if valid else None


def apply_boolean_op(scene, op_type: str) -> str | None:
    """
    Executes a boolean operation ('union', 'diff', 'inter') on selected shapes.
    Replaces input items with the resulting polygon shape and returns its layer color.
    """
    selected = [i for i in scene.selectedItems() if isinstance(i, VectorShapeItem)]
    if len(selected) < 2:
        return None

    poly_a = _item_to_polygon(selected[0])
    other_polys = [_item_to_polygon(it) for it in selected[1:]]
    other_polys = [p for p in other_polys if p is not None]
    if not poly_a or not other_polys:
        return None

    poly_b = unary_union(other_polys)

    if op_type == "union":
        res = poly_a.union(poly_b)
    elif op_type == "diff":
        res = poly_a.difference(poly_b)
    elif op_type == "inter":
        res = poly_a.intersection(poly_b)
    else:
        return None

    if res.is_empty:
        return None

    geoms = [res] if res.geom_type == "Polygon" else list(res.geoms)
    out_polylines = []
    for g in geoms:
        if g.geom_type == "Polygon":
            out_polylines.append(list(g.exterior.coords))
            for interior in g.interiors:
                out_polylines.append(list(interior.coords))

    if not out_polylines:
        return None

    color = selected[0].color_hex
    for it in selected:
        scene.removeItem(it)

    new_item = VectorShapeItem("boolean", color)
    new_item.set_polylines(out_polylines)
    scene.addItem(new_item)
    new_item.setSelected(True)
    return color

