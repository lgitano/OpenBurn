# Changelog

All notable changes to **OpenBurn** are documented in this file.

## - 2026-12-28
### Added
- **Embedded OpenEdgeTrace Plugin (`edgetrace_bridge.py`)**: Dockable `EdgeTrace` tab sharing OpenBurn's active hardware connection (USB Serial / FluidNC TCP) with stacked camera & path viewports and one-click `Insert into Canvas`.
- **SMD Solder-Stencil Optimizer (`stencil_tools.py`)**: Inward pad shrinkage (kerf/paste compensation) and interior corner fillet rounding via Shapely.
- **Halftone Photo Engraving (`halftone.py`)**: Floyd-Steinberg error-diffusion dithering integrated into the raster scanline generator.
- **Direct LinuxCNC IPC Bridge (`linuxcnc_controller.py`)**: Native shared-memory status polling, MDI execution, and one-click `.ngc` loading.
- **Live EN/DE Localization & About Dialog (`i18n.py`, `about_dialog.py`)**: Instant UI language switching and GPLv3 attribution dialog.

### Changed
- Replaced fixed right-panel layout with a resizable `QSplitter` for flexible workspace sizing.
- Moved Boolean operations (`Union`, `Subtract`, `Intersect`) to the left creation toolbar and `Tools` menu.
- Replaced text background coloring in the layer table with high-contrast color swatch icons.

## - 2026-12-28
### Added
- Initial release with 1:1 millimeter SVG import, native vector primitives, Shapely kerf offsetting & bidirectional hatching, G-code toolpath preview, material library, automated `Power x Speed` test grid generator, `.oburn` project persistence, and GRBL/FluidNC Serial + TCP control.

## - 2026-12-28
### Added
- **Undo / Redo History (`history.py`)**: Full `Ctrl+Z` / `Ctrl+Y` snapshot stack across shape creation, moves, deletions, Booleans, and imports.
- **CAD-Style Viewport Navigation (`canvas.py`)**: Smooth zoom centered under the mouse cursor (`AnchorUnderMouse`) and middle-mouse-button canvas panning.
- **Recent Files & Unsaved Changes Guard (`main.py`)**: Persistent `File -> Open Recent` submenu (last 8 files) and confirmation prompt before closing with unsaved changes.

### Changed
- **SMD Solder-Stencil Optimizer (`stencil_tools.py`)**: Added direct support for imported SVGs (such as KiCad paste masks), exact 1:1 bounding-box preservation, and crisp 1px cosmetic outline rendering.
- **Left Toolbar Layout (`tools_ui.py`)**: Standardized button dimensions (`46x36 px`), grouped Polygon corner controls directly beneath the Polygon tool, and unified layer swatch proportions.

## - 2026-12-28
### Added
- **Detailed Layer Settings Editor (`layer_dialog.py`)**: Double-click any layer row or click `Details...` to configure `Output` enable, `Air Assist (M8/M9)`, synchronized `Line Interval (mm) <-> Lines per Inch (LPI)`, `Scan Angle`, `Cross-Hatch (0° + 90°)`, `Bi-directional Fill`, `Overscanning`, `Passes`, `Z-Step`, and `Kerf Offset`.
- **Cut Selected Graphics Only (`settings_ui.py`, `job_builder.py`)**: Filter framing, preview, and G-code generation exclusively to currently selected canvas items.
- **Canvas Right-Click Context Menu (`canvas.py`)**: Quick context actions for Duplicate, Group/Ungroup, Layer Color assignment, Delete, Select All, and Zoom to Fit Bed.

## - 2026-12-30
### Added
- **OpenEdgeTrace v1.2.0 Integration (`edgetrace_bridge.py`)**: Full support for interactive CAD Geometry Reconstruction (`LineSegment` / `ArcSegment` live preview and direct `Insert into Canvas`), V4L2/DirectShow camera probing with Connect/Release controls, and vertically stacked viewports.
- **Configurable Z-Axis Hardware (`machine_setup.py`, `gcode_gen.py`, `jog_ui.py`)**: Toggle between 2-axis diode lasers (suppressing Z-moves and `Z0` offsets) and 3-axis CNC machines (`Safe Z`, `Z Step per Pass`, and dynamic `Z+`/`Z-` jog buttons).
- **1:1 Millimeter SVG & DXF Export (`vector_exporter.py`)**: Export workspace layers to W3C-compliant millimeter SVGs or Y-up ASCII DXF files without native portal-dialog freezes.
- **Native OS Theme Integration (`app_settings.py`)**: Preserves native GTK/desktop styling in `System` mode while offering optional Fusion `Dark` and `Light` overrides.

## - 2026-12-30
### Added
- **Direct LinuxCNC IPC Controller (`linuxcnc_controller.py`)**: Connect directly to local LinuxCNC instances (`linuxcnc://local`) via NML shared memory with live DRO tracking, manual/MDI jogging, homing, automatic `M2` program wrapping, and instant `ABORT` + `ESTOP` emergency stop.
- **Real-Time Feed & Laser Power Overrides (`control_ui.py`, `grbl_controller.py`, `linuxcnc_controller.py`)**: Adjust feedrate and laser power live from `10%` to `200%` during active jobs across both GRBL (`0x90–0x9D` real-time bytes) and LinuxCNC (`feedrate` / `spindleoverride`).
- **GNOME/Portal-Safe Project Save/Load (`main.py`, `project_io.py`)**: Prevents native file-dialog freezes on Linux and safely serializes NumPy coordinates from `OpenEdgeTrace` contours.

## - 2026-12-30
### Added
- **Multi-Machine Profile Manager (`machine_setup.py`, `app_settings.py`, `control_ui.py`)**: Create, duplicate, delete, and switch between named machine profiles (`GRBL/FluidNC Serial/TCP` and `LinuxCNC Local IPC`), each storing its own connection endpoint, bed dimensions, Z-axis hardware flag, multi-line Air-Assist sequences (`M62`/`G4`/`M63` pulse toggles), and up to 3 custom G-code macro buttons.
- **FreeCAD-Style Modular `QDockWidget` & `QToolBar` Workspace (`main.py`)**: Freely movable, auto-rotating toolbars and stackable, multi-monitor-ready dock panels (`Layers`, `Laser Control`, `Console`, and floating/dockable `OpenEdgeTrace`) with persistent window layout saving and `View -> Reset Window Layout`.
- **Dedicated `Plugins` Menu & Streamlined Layer Dock (`settings_ui.py`)**: Moved `OpenEdgeTrace`, `Material Test Grid`, and `SMD Solder-Stencil Optimizer` into a top-level `Plugins` menu, removed redundant inline layer parameter forms in favor of the double-click `LayerSettingsDialog`, and fixed GNOME/GTK `QColorDialog` freezes.

