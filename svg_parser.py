"""
OpenBurn - SVG Vector & Layer Parser
Parses SVG documents, resolves nested <g> group transforms and inherited styles,
converts primitives (rect, circle, ellipse, line, polygon) to paths, and scales
Inkscape/CSS 96-DPI units to exact physical millimeters.
"""

import re
import xml.etree.ElementTree as ET
from svgpathtools import parse_path
from PySide6.QtCore import QPointF
from PySide6.QtGui import QTransform

# Conversion factors to millimeters according to SVG / CSS3 specification (96 DPI)
UNIT_TO_MM = {
    "mm": 1.0,
    "cm": 10.0,
    "in": 25.4,
    "pt": 25.4 / 72.0,
    "pc": 25.4 / 6.0,
    "px": 25.4 / 96.0,
    "": 25.4 / 96.0,
}


def _parse_length_mm(val_str: str | None) -> float | None:
    """Parses a CSS/SVG length string (e.g., '24.6mm', '100px') into millimeters."""
    if not val_str:
        return None
    m = re.match(r"^\s*([+-]?\d*\.?\d+(?:[eE][+-]?\d+)?)\s*([a-zA-Z%]*)\s*$", val_str)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2).lower()
    return num * UNIT_TO_MM[unit] if unit in UNIT_TO_MM else None


def get_svg_exact_scale(svg_filepath: str, qt_bounding_width: float) -> float:
    """
    Computes the scale multiplier required so a QGraphicsSvgItem matches
    the physical width in millimeters defined in the SVG header.
    """
    if qt_bounding_width <= 0:
        return 1.0
    tree = ET.parse(svg_filepath)
    root = tree.getroot()
    w_mm = _parse_length_mm(root.attrib.get("width"))
    if w_mm and w_mm > 0:
        return w_mm / qt_bounding_width
    return 25.4 / 96.0


def _normalize_hex(hex_str: str) -> str:
    """Expands shorthand '#f00' hex colors to full '#ff0000' lowercase format."""
    h = hex_str.lower()
    if len(h) == 4:
        return "#" + "".join([c * 2 for c in h[1:]])
    return h


def _extract_color_from_elem(elem: ET.Element, inherited_color: str = "#000000") -> str:
    """Reads stroke or fill hex color from inline style or attributes, inheriting from parent."""
    style = elem.attrib.get("style", "")
    for prop in ("stroke", "fill"):
        m = re.search(rf"{prop}\s*:\s*(#[0-9a-fA-F]{{3,6}})", style)
        if m:
            return _normalize_hex(m.group(1))
        val = elem.attrib.get(prop, "")
        if val.startswith("#"):
            return _normalize_hex(val)
    return inherited_color


def _parse_svg_transform(transform_str: str) -> QTransform:
    """Parses SVG transform attributes (translate, scale, rotate, matrix) into a QTransform."""
    t = QTransform()
    if not transform_str:
        return t
    for func, args_str in re.findall(r"([a-zA-Z]+)\s*\(([^)]+)\)", transform_str):
        args = [float(x) for x in re.split(r"[\s,]+", args_str.strip()) if x]
        if func == "translate":
            t.translate(args[0], args[1] if len(args) > 1 else 0.0)
        elif func == "scale":
            sx = args[0]
            t.scale(sx, args[1] if len(args) > 1 else sx)
        elif func == "rotate":
            angle = args[0]
            if len(args) == 3:
                t.translate(args[1], args[2])
                t.rotate(angle)
                t.translate(-args[1], -args[2])
            else:
                t.rotate(angle)
        elif func == "matrix" and len(args) == 6:
            t = QTransform(args[0], args[1], args[2], args[3], args[4], args[5]) * t
    return t


def _elem_to_path_d(elem: ET.Element) -> str:
    """Converts basic SVG shape elements into standard SVG path 'd' strings."""
    tag = elem.tag.split("}")[-1]
    if tag == "path":
        return elem.attrib.get("d", "")
    elif tag == "rect":
        x, y = float(elem.attrib.get("x", 0)), float(elem.attrib.get("y", 0))
        w, h = float(elem.attrib.get("width", 0)), float(elem.attrib.get("height", 0))
        return f"M {x},{y} L {x+w},{y} L {x+w},{y+h} L {x},{y+h} Z"
    elif tag in ("circle", "ellipse"):
        cx, cy = float(elem.attrib.get("cx", 0)), float(elem.attrib.get("cy", 0))
        rx = float(elem.attrib.get("r", elem.attrib.get("rx", 0)))
        ry = float(elem.attrib.get("r", elem.attrib.get("ry", 0)))
        return (f"M {cx-rx},{cy} A {rx},{ry} 0 1,0 {cx+rx},{cy} "
                f"A {rx},{ry} 0 1,0 {cx-rx},{cy} Z")
    elif tag in ("polygon", "polyline"):
        pts = [p for p in re.split(r"\s+", elem.attrib.get("points", "").strip()) if p]
        if not pts:
            return ""
        return "M " + " L ".join(pts) + (" Z" if tag == "polygon" else "")
    elif tag == "line":
        return (f"M {elem.attrib.get('x1', 0)},{elem.attrib.get('y1', 0)} "
                f"L {elem.attrib.get('x2', 0)},{elem.attrib.get('y2', 0)}")
    return ""


def extract_svg_layers(svg_filepath: str, qgraphics_item, curve_resolution: float = 0.25) -> dict:
    """
    Traverses the SVG DOM tree, flattens curves into linear segments at `curve_resolution` mm,
    applies the canvas item's scene transform, and groups polylines by hex color.
    """
    tree = ET.parse(svg_filepath)
    root = tree.getroot()

    vb = root.attrib.get("viewBox")
    qt_w = qgraphics_item.boundingRect().width()
    vb_to_qt = 1.0
    if vb and qt_w > 0:
        parts = [float(x) for x in re.split(r"[\s,]+", vb.strip()) if x]
        if len(parts) == 4 and parts[2] > 0:
            vb_to_qt = qt_w / parts[2]

    layers: dict[str, list] = {}

    def walk(elem: ET.Element, parent_transform: QTransform, parent_color: str) -> None:
        color = _extract_color_from_elem(elem, parent_color)
        current_tf = _parse_svg_transform(elem.attrib.get("transform", "")) * parent_transform

        d_str = _elem_to_path_d(elem)
        if d_str:
            path = parse_path(d_str)
            if len(path) > 0:
                steps = max(4, int(path.length() / curve_resolution))
                points = []
                for i in range(steps + 1):
                    c_pt = path.point(i / steps)
                    p = current_tf.map(QPointF(c_pt.real, c_pt.imag))
                    scene_pt = qgraphics_item.mapToScene(QPointF(p.x() * vb_to_qt, p.y() * vb_to_qt))
                    points.append((scene_pt.x(), scene_pt.y()))
                if len(points) >= 2:
                    layers.setdefault(color, []).append(points)

        for child in elem:
            walk(child, current_tf, color)

    walk(root, QTransform(), "#000000")
    return layers

