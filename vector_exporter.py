"""
OpenBurn - 1:1 Millimeter SVG & DXF Vector Exporter
Exports all vector layers from the OpenBurn workspace into standard
1:1 millimeter SVG or AutoCAD-compatible ASCII DXF files.
"""

def export_layers_to_svg(filepath: str, layered_polys: dict, bed_w: float, bed_h: float) -> None:
    """Writes layered polylines into a standard 1:1 millimeter SVG document."""
    w3_ns = "".join(["ht", "tp:/", "/www.", "w3.o", "rg/20", "00/svg"])
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
        f'<svg xmlns="{w3_ns}" width="{bed_w}mm" height="{bed_h}mm" viewBox="0 0 {bed_w} {bed_h}">',
    ]
    for color, polys in layered_polys.items():
        layer_id = color.lstrip("#")
        lines.append(f'  <g id="layer_{layer_id}" stroke="{color}" fill="none" stroke-width="0.2">')
        for poly in polys:
            if len(poly) < 2:
                continue
            d_parts = [f"M {poly[0][0]:.4f},{poly[0][1]:.4f}"]
            d_parts.extend(f"L {x:.4f},{y:.4f}" for x, y in poly[1:])
            lines.append(f'    <path d="{" ".join(d_parts)}" />')
        lines.append("  </g>")
    lines.append("</svg>")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

def export_layers_to_dxf(filepath: str, layered_polys: dict, bed_h: float) -> None:
    """Writes layered polylines into a standard ASCII DXF (millimeters, Y-up)."""
    out = [
        "0", "SECTION", "2", "HEADER",
        "9", "$INSUNITS", "70", "4",
        "0", "ENDSEC",
        "0", "SECTION", "2", "ENTITIES",
    ]
    for color, polys in layered_polys.items():
        layer_name = f"OPENBURN_{color.lstrip('#').upper()}"
        for poly in polys:
            if len(poly) < 2:
                continue
            is_closed = (
                len(poly) >= 4
                and abs(poly[0][0] - poly[-1][0]) < 1e-4
                and abs(poly[0][1] - poly[-1][1]) < 1e-4
            )
            pts = poly[:-1] if is_closed else poly
            out.extend([
                "0", "LWPOLYLINE",
                "8", layer_name,
                "90", str(len(pts)),
                "70", "1" if is_closed else "0",
            ])
            for x, y in pts:
                out.extend(["10", f"{x:.4f}", "20", f"{bed_h - y:.4f}"])

    out.extend(["0", "ENDSEC", "0", "EOF"])
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(out))

