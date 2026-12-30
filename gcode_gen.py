"""
OpenBurn - Toolpath & G-Code Generator
Computes kerf offsets, angled & cross-hatch scanline fills with overscanning via Shapely,
handles per-layer Output enable and Air Assist (M8/M9), applies coordinate origin flips,
multi-pass Z-stepping, and emits G-code for GRBL and LinuxCNC.
"""

from shapely.geometry import Polygon, LineString
from shapely.affinity import rotate

class GCodeGenerator:
    """Converts layered 2D polylines into machine-specific G-code."""

    def __init__(self, layer_configs: dict, machine_cfg: dict):
        self.layer_configs = layer_configs
        self.machine = machine_cfg

    def _power_val(self, power_pct: float) -> str:
        """Maps percentage (0-100%) to the machine's S-max or Q-max range."""
        val = (power_pct / 100.0) * self.machine["s_max"]
        return f"{val:.3f}" if self.machine["s_max"] <= 1.0 else str(int(round(val)))

    def _to_machine_coords(self, x: float, y: float) -> tuple[float, float]:
        """Converts top-left Qt scene coordinates to machine bed coordinates."""
        if self.machine["origin"] == "bottom_left":
            return x, self.machine["bed_height"] - y
        return x, y

    def _hatch_polygon(self, poly, interval: float, angle: float, bidir: bool, overscan: float) -> list[list]:
        """Generates rotated scanline fill paths with optional overscan margins."""
        origin = poly.centroid
        rot_poly = rotate(poly, -angle, origin=origin, use_radians=False) if angle != 0 else poly
        minx, miny, maxx, maxy = rot_poly.bounds
        y, direction = miny, 1
        paths = []

        while y <= maxy:
            scanline = LineString([(minx - 1, y), (maxx + 1, y)])
            inter = rot_poly.intersection(scanline)
            if not inter.is_empty:
                geoms = [inter] if inter.geom_type == "LineString" else list(inter.geoms)
                if bidir and direction == -1:
                    geoms.reverse()
                for seg in geoms:
                    pts = list(seg.coords)
                    if bidir and direction == -1:
                        pts.reverse()
                    if overscan > 0 and len(pts) >= 2:
                        dx = pts[-1][0] - pts[0][0]
                        sign = 1.0 if dx >= 0 else -1.0
                        pts = [(pts[0][0] - sign * overscan, pts[0][1])] + pts + [(pts[-1][0] + sign * overscan, pts[-1][1])]
                    if angle != 0:
                        rot_line = rotate(LineString(pts), angle, origin=origin, use_radians=False)
                        pts = list(rot_line.coords)
                    paths.append(pts)
            y += interval
            direction *= -1
        return paths

    def process_geometry(self, coords: list[tuple[float, float]], cfg: dict) -> list[list]:
        """Applies kerf offset and generates contour or angled/cross-hatch fill paths."""
        is_closed = (
            abs(coords[0][0] - coords[-1][0]) < 1e-4
            and abs(coords[0][1] - coords[-1][1]) < 1e-4
            and len(coords) >= 4
        )
        kerf_offset = cfg.get("kerf", 0.0) / 2.0
        paths = []

        if cfg["mode"] == "line":
            if is_closed and kerf_offset != 0:
                poly = Polygon(coords).buffer(kerf_offset, join_style=2)
                if not poly.is_empty:
                    geoms = [poly] if poly.geom_type == "Polygon" else list(poly.geoms)
                    for g in geoms:
                        paths.append(list(g.exterior.coords))
            else:
                paths.append(coords)

        elif cfg["mode"] == "fill" and len(coords) >= 3:
            poly = Polygon(coords)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if kerf_offset != 0:
                poly = poly.buffer(kerf_offset, join_style=2)

            if not poly.is_empty:
                angle = cfg.get("scan_angle", 0.0)
                bidir = cfg.get("bidirectional", True)
                overscan = cfg.get("overscan", 0.0)
                paths.extend(self._hatch_polygon(poly, cfg["interval"], angle, bidir, overscan))
                if cfg.get("cross_hatch", False):
                    paths.extend(self._hatch_polygon(poly, cfg["interval"], angle + 90.0, bidir, overscan))
        return paths

    def generate(self, layered_polygons: dict) -> str:
        """Builds the complete G-code program across all configured layers and passes."""
        is_m67 = self.machine["control_mode"] == "linuxcnc_m67"
        is_current = self.machine.get("start_from") == "current"
        has_z = self.machine.get("has_z_axis", False)
        z_safe = float(self.machine.get("z_safe_height", 5.0))
        ch = self.machine["m67_channel"]
        laser_on = self.machine["laser_on_cmd"]
        laser_off = self.machine["laser_off_cmd"]

        offset_x, offset_y = 0.0, 0.0
        if is_current:
            all_m_pts = [
                self._to_machine_coords(*pt)
                for polys in layered_polygons.values()
                for poly in polys
                for pt in poly
            ]
            if all_m_pts:
                offset_x = min(p[0] for p in all_m_pts)
                offset_y = min(p[1] for p in all_m_pts)

        lines = [
            f"; Generated by OpenBurn ({self.machine['name']})",
            self.machine["start_gcode"],
            f"M67 E{ch} Q0" if is_m67 else f"{laser_on} S0",
        ]
        if is_m67 and laser_on:
            lines.append(laser_on)
        if has_z:
            lines.append(f"G0 Z{z_safe:.3f} ; Move to Safe Z")

        for color, polygons in layered_polygons.items():
            cfg = self.layer_configs.get(color, {
                "output": True, "air_assist": False, "mode": "line", "speed": 1200,
                "power": 80.0, "passes": 1, "z_step": 0.0, "kerf": 0.0, "interval": 0.1,
            })
            if not cfg.get("output", True):
                lines.append(f"\n; --- Layer {color} SKIPPED (Output=OFF) ---")
                continue

            speed = cfg["speed"]
            p_str = self._power_val(cfg["power"])
            passes = cfg.get("passes", 1)
            z_step = cfg.get("z_step", 0.0)
            air_on = cfg.get("air_assist", False)
            air_on_cmd = self.machine.get("air_on_cmd", "M8") or "M8"
            air_off_cmd = self.machine.get("air_off_cmd", "M9") or "M9"

            lines.append(f"\n; --- Layer {color} ({cfg['mode'].upper()} | {passes}x | F{speed} | {cfg['power']}%) ---")
            if air_on:
                lines.append("; Air Assist ON")
                lines.extend(ln.strip() for ln in air_on_cmd.splitlines() if ln.strip())

            layer_paths = []
            for poly_coords in polygons:
                layer_paths.extend(self.process_geometry(poly_coords, cfg))

            for p_idx in range(passes):
                if passes > 1:
                    lines.append(f"; Pass {p_idx + 1}/{passes}")
                if has_z and z_step != 0.0 and p_idx > 0:
                    lines.append(f"G91\nG0 Z{z_step:.3f}\nG90")

                for path in layer_paths:
                    if len(path) < 2:
                        continue
                    mx, my = self._to_machine_coords(*path[0])
                    sx, sy = mx - offset_x, my - offset_y

                    if is_m67:
                        lines.append(f"M67 E{ch} Q0")
                        lines.append(f"G0 X{sx:.3f} Y{sy:.3f}")
                        lines.append(f"M67 E{ch} Q{p_str}")
                        for pt in path[1:]:
                            pmx, pmy = self._to_machine_coords(*pt)
                            lines.append(f"G1 X{pmx - offset_x:.3f} Y{pmy - offset_y:.3f} F{speed}")
                    else:
                        lines.append(f"G0 X{sx:.3f} Y{sy:.3f} S0")
                        for pt in path[1:]:
                            pmx, pmy = self._to_machine_coords(*pt)
                            lines.append(f"G1 X{pmx - offset_x:.3f} Y{pmy - offset_y:.3f} F{speed} S{p_str}")

            if air_on:
                lines.append("; Air Assist OFF")
                lines.extend(ln.strip() for ln in air_off_cmd.splitlines() if ln.strip())

        if is_m67:
            lines.append(f"M67 E{ch} Q0")
        lines.append(laser_off)
        lines.append("G0 X0 Y0 ; Return to job origin" if is_current else self.machine["end_gcode"])
        return "\n".join(lines)

