<img width="1920" height="1200" alt="Screenshot from 2026-12-30 23-55-18" src="https://github.com/user-attachments/assets/27af4b1b-9048-4f55-b282-f298265eb05e" />


# OpenBurn

**OpenBurn** is a lightweight, modular, cross-platform Open-Source Laser CAM and Controller software written in Python (`PySide6` + `Shapely`).

Built for makers, hackerspaces, and CNC enthusiasts who want a fast, native workflow on **Linux, Windows, and macOS** without proprietary lock-in.

## 📸 Screenshots & Live Hardware Demos

| Modular Dockable Workspace | OpenEdgeTrace CAD Reconstruction |
| :---: | :---: |
| ![Workspace]<img width="1920" height="1200" alt="Screenshot from 2026-12-30 23-56-31" src="https://github.com/user-attachments/assets/5668666a-35e7-4a99-848a-e791ece22eb9" />
 | ![EdgeTrace]<img width="1920" height="1200" alt="Screenshot from 2026-12-30 23-58-39" src="https://github.com/user-attachments/assets/246e66a3-7cc9-4e2c-ae7a-b8a8aaae6ba5" /> |
| **Multi-Machine Control & Live Overrides** | **Direct LinuxCNC IPC (`QtDragon`) & FluidNC WiFi** |
| ![FluidNC]<img width="1920" height="1200" alt="Screenshot from 2026-12-31 00-10-46" src="https://github.com/user-attachments/assets/db96202b-9f82-4c73-b4f2-56149cb5022c" />
 | ![LinuxCNC]<img width="1920" height="1080" alt="Screenshot from 2026-12-31 00-12-03" src="https://github.com/user-attachments/assets/35124be5-96b8-4d6a-8868-ee7a4c694607" />
|

---

## Features

- **1:1 Vector Import & Creation:**
  - Exact physical millimeter import for **SVG** files (resolving Inkscape 96-DPI scaling, nested `<g>` transforms, and inherited colors) as well as **G-Code** (`.nc`, `.gcode`, `.ngc`) and **Raster Images** (`.png`, `.jpg`, `.bmp`).
  - Built-in vector primitives: **Lines/Polylines, Rectangles, Ellipses, Polygons, and Vector Text** with Shift-snapping, grouping, grid arrays, and **Boolean operations** (Union, Subtract, Intersect).
- **Multi-Layer CAM Engine:**
  - Automatic color-based layer detection with customizable cut priority order.
  - Supports **Line (Cut)**, **Fill (Bidirectional Hatching)**, **Kerf Offset**, **Multi-Pass Z-Stepping**, **Raster Overscanning**, and a built-in **Material Library** + **Material Test Grid Generator**.
  - Selectable Job Origin: **Absolute Coordinates** or **Current Position**.
- **Multi-Controller Postprocessors:**
  - **GRBL** (`M4` Dynamic Power / `M3` Constant Power)
  - **FluidNC / grblHAL**
  - **LinuxCNC** (`M67 E0 Q...` real-time analog output or `M3 S...`)
- **Live Hardware Control & Preview:**
  - Non-blocking **USB Serial** (`/dev/ttyACM*`, `/dev/ttyUSB*`, `COM*`, `/dev/cu.*`) and **Ethernet/WiFi TCP Telnet** (`IP:23`) streaming with GRBL's 128-byte character-counting buffer.
  - Real-time laser position crosshair on the bed, Jog-Pad, safe laser-off Framing (Box & Convex Hull), interactive console, and a **Toolpath Preview** with time estimation.

---
## Optical Template Scanning (OpenEdgeTrace Integration)

<img width="1920" height="1173" alt="Screenshot from 2026-12-28 20-40-52" src="https://github.com/user-attachments/assets/0b040fbd-ce80-44c0-97f0-e4314595affa" />

OpenBurn automatically detects a sibling [OpenEdgeTrace](https://github.com) installation (`../OpenEdgeTrace`) and embeds it as a live **EdgeTrace** tab:
- Shares OpenBurn's active USB Serial or FluidNC Ethernet/TCP machine connection.
- Trace physical templates or irregular workpieces with a downward-facing USB microscope/webcam and insert closed contours directly onto the laser bed in 1:1 millimeters.

## Roadmap

- [x] 1:1 millimeter SVG import, native vector shapes, Booleans, and Grid Arrays
- [x] Multi-layer CAM engine with Kerf Offset, Bidirectional Hatching, Multi-Pass Z-Step, and Overscanning
- [x] GRBL, FluidNC (USB Serial & Ethernet/TCP), and LinuxCNC (`M67` & native IPC) support
- [x] G-code Toolpath Preview with runtime estimation & Material Test Matrix Generator
- [x] Embedded **OpenEdgeTrace** optical edge-following tab with shared machine backend
- [x] SMD Solder-Stencil pad shrink & corner fillet optimizer + Floyd-Steinberg dithering
- [ ] **SVG-to-Editable-Vector Conversion**: Convert imported SVG paths into native `VectorShapeItem`s for direct Boolean and Stencil-Offset editing
- [ ] **Per-Layer Air-Assist (`M8` / `M9`) & Relay Control**
- [ ] **Live Feed & Laser Power Overrides** during active jobs
- [ ] **Overhead Bed Camera Alignment** with 4-point perspective calibration
- [ ] **Prebuilt Cross-Platform Releases** (Linux AppImage, Windows `.exe`, macOS `.dmg` via GitHub Actions)


---
## Quick Start

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/OpenBurn.git
cd OpenBurn
pip install -r requirements.txt
```

### 2. Run OpenBurn
```bash
python3 main.py
```

*(Linux Note: For USB serial access to `/dev/ttyACM0` or `/dev/ttyUSB0`, make sure your user is in the `dialout` or `uucp` group: `sudo usermod -aG dialout $USER`.)*

---

## Modular Architecture

OpenBurn intentionally keeps every module concise and decoupled so contributors can easily add new tools, postprocessors, or transport protocols:

```text
OpenBurn/
├── main.py             # Application entry point & UI assembly
├── canvas.py           # 2D QGraphicsView bed, rulers, drag & drop, live crosshair
├── shapes.py           # Vector shape items & geometry builders
├── svg_parser.py       # DOM-walking SVG parser with exact mm scaling
├── svg_item.py         # Transformable SVG canvas wrapper
├── gcode_gen.py        # Shapely kerf/hatching engine & GRBL/LinuxCNC postprocessor
├── gcode_importer.py   # G-code reader for canvas visualization
├── raster_engraver.py  # Grayscale image converter with overscanning
├── boolean_tools.py    # Shapely Union / Difference / Intersection helpers
├── arrange_tools.py    # Grouping & Grid Array generator
├── test_grid_gen.py    # Automated Power × Speed material test matrix
├── preview_ui.py       # Toolpath simulator & runtime estimator
├── grbl_controller.py  # Threaded USB Serial & TCP/Telnet streamer
├── control_ui.py       # Hardware connection, DRO & live console UI
├── jog_ui.py           # Jog-Pad & Box/Contour framing controls
├── settings_ui.py      # Cut/Engrave layer table & parameter editor
├── material_lib.py     # Persistent material preset manager
├── machine_setup.py    # Bed size, origin & custom M-code configuration
├── app_settings.py     # Cross-platform config storage & theme colors
├── project_io.py       # .oburn JSON project save/load
└── i18n.py             # Localization dictionary (DE / EN)
```

---

## Contributing

Contributions are very welcome! Whether you want to add **Halftone/Dithering algorithms**, **Solder-Stencil undercut offsets**, **OpenCV camera alignment**, **DXF import**, or additional open G-code dialects (**Marlin**, **Smoothieware**), feel free to open an issue or submit a Pull Request.

---

## License & Disclaimer

Released under the **GNU General Public License v3.0 (GPL-3.0)** (see `LICENSE`).

*Disclaimer: OpenBurn is an independent community open-source project and is not affiliated with, endorsed by, or connected to LightBurn Software LLC or any hardware manufacturer.*

