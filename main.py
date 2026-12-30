"""
OpenBurn - Open Source Laser CAM & Controller Software
Main application entry point assembling the central workspace canvas,
dockable Layers / Laser Control / Console panels, and the Plugins menu.
"""

import os
import sys
import base64
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QBoxLayout,
    QFileDialog, QMessageBox, QDockWidget, QTabWidget, QScrollArea, QToolBar
)
from PySide6.QtCore import Qt, QByteArray
from PySide6.QtGui import QAction, QKeySequence, QIcon
from history import HistoryManager
from canvas import LaserCanvas
from settings_ui import JobSettingsWidget
from app_settings import (
    load_full_config, save_full_config, apply_ui_theme,
    sync_flat_machine_keys, AppSettingsDialog
)
from machine_setup import MachineSetupDialog
from svg_parser import extract_svg_layers
from gcode_importer import GCodeCanvasItem
from control_ui import LaserControlWidget, ConsoleDockWidget
from tools_ui import LeftToolbarWidget
from transform_bar import TransformBarWidget
from arrange_tools import group_selected_items, ungroup_selected_items, create_grid_array
from job_builder import compute_frame_data, build_job_gcode, collect_scene_layers
from preview_ui import PreviewDialog
from project_io import save_oburn_project, load_oburn_project
from raster_engraver import RasterImageItem
from test_grid_gen import generate_material_test
from boolean_tools import apply_boolean_op
from about_dialog import show_about_dialog
from i18n import set_language, tr
from edgetrace_bridge import OpenEdgeTraceTab
from stencil_tools import optimize_selected_stencil
from vector_exporter import export_layers_to_svg, export_layers_to_dxf

APP_VERSION = "v0.5.1"

class MainWindow(QMainWindow):
    """Primary application window coordinating dockable panels and document state."""

    def __init__(self):
        super().__init__()
        self.cfg = load_full_config()
        set_language(self.cfg.get("language", "en"))
        self.setWindowTitle(f"OpenBurn {APP_VERSION} - Open Source Laser CAM & Controller")
        self.setDockNestingEnabled(True)
        self.setTabPosition(Qt.AllDockWidgetAreas, QTabWidget.North)

        base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        icon_path = os.path.join(base_dir, "icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.resize(1420, 880)

        self._setup_ui()
        self._setup_menus()
        self._restore_dock_state()

    def _wrap_dock_scroll(self, widget: QWidget) -> QScrollArea:
        """Wraps a dock widget in a frameless scroll area so QMainWindow stays freely resizable."""
        scroll = QScrollArea()
        scroll.setWidget(widget)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        return scroll

    def _setup_ui(self) -> None:
        self.canvas = LaserCanvas(self.cfg)
        self.setCentralWidget(self.canvas)

        # 1. Movable Top Transform Toolbar (FreeCAD-style)
        self.transform_bar = TransformBarWidget(
            self.canvas,
            lambda: self.cfg,
            lambda: group_selected_items(self.canvas.scene),
            lambda: ungroup_selected_items(self.canvas.scene),
            lambda: create_grid_array(self.canvas.scene, self)
        )
        self.tb_top = QToolBar("Transform & Arrange", self)
        self.tb_top.setObjectName("tb_transform")
        self.tb_top.setMovable(True)
        self.tb_top.setFloatable(True)
        self.tb_top.addWidget(self.transform_bar)
        self.addToolBar(Qt.TopToolBarArea, self.tb_top)

        # 2. Movable Left Drawing Toolbar (FreeCAD-style with auto-rotation)
        self.left_tools = LeftToolbarWidget()
        self.tb_left = QToolBar("Drawing Tools", self)
        self.tb_left.setObjectName("tb_tools")
        self.tb_left.setMovable(True)
        self.tb_left.setFloatable(True)
        self.tb_left.addWidget(self.left_tools)
        self.addToolBar(Qt.LeftToolBarArea, self.tb_left)

        self.tb_top.orientationChanged.connect(
            lambda o: self._on_toolbar_rotated(self.tb_top, self.transform_bar, o)
        )
        self.tb_left.orientationChanged.connect(
            lambda o: self._on_toolbar_rotated(self.tb_left, self.left_tools, o)
        )


        # 3. Dockable Right Panels (wrapped in QScrollArea for unrestricted resizing & stacking)
        self.settings = JobSettingsWidget(self.export_gcode_to_file, self.open_preview, self.cfg["control_mode"])
        self.control = LaserControlWidget(self.get_gcode, self.get_frame, self.cfg)
        self.console_widget = ConsoleDockWidget(self.control)

        self.dock_layers = QDockWidget(tr("tab_layers"), self)
        self.dock_layers.setObjectName("dock_layers")
        self.dock_layers.setWidget(self._wrap_dock_scroll(self.settings))
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_layers)

        self.dock_control = QDockWidget(tr("tab_control"), self)
        self.dock_control.setObjectName("dock_control")
        self.dock_control.setWidget(self._wrap_dock_scroll(self.control))
        self.splitDockWidget(self.dock_layers, self.dock_control, Qt.Vertical)

        self.dock_console = QDockWidget("Console", self)
        self.dock_console.setObjectName("dock_console")
        self.dock_console.setWidget(self.console_widget)
        self.tabifyDockWidget(self.dock_control, self.dock_console)
        self.dock_control.raise_()

        # 4. Floating / Dockable OpenEdgeTrace Plugin
        self.edge_tab = OpenEdgeTraceTab(self.canvas, lambda: self.cfg, self.control)
        self.edge_tab.contour_imported.connect(lambda c: self.settings.register_colors([c]))
        self.dock_edgetrace = QDockWidget("📷 OpenEdgeTrace (Optical Scanner)", self)
        self.dock_edgetrace.setObjectName("dock_edgetrace")
        self.dock_edgetrace.setWidget(self._wrap_dock_scroll(self.edge_tab))
        self.dock_edgetrace.setFloating(True)
        self.dock_edgetrace.resize(440, 720)
        self.dock_edgetrace.hide()
        self.dock_edgetrace.visibilityChanged.connect(
         lambda vis: self.edge_tab.adapter.close() if not vis else None
     )


        # Wire signals
        self.left_tools.tool_changed.connect(self.canvas.set_tool)
        self.left_tools.color_changed.connect(self.canvas.set_active_color)
        self.left_tools.delete_requested.connect(self.canvas.delete_selected)
        self.left_tools.boolean_requested.connect(self.run_boolean)
        self.left_tools.sides_spin.valueChanged.connect(lambda v: setattr(self.canvas, "polygon_sides", v))
        self.canvas.shape_created.connect(lambda c: self.settings.register_colors([c]))
        self.canvas.file_dropped.connect(self.handle_dropped_file)

        self.control.laser_pos_updated.connect(self.canvas.set_laser_position)
        self.control.machine_selected.connect(self.on_machine_profile_changed)
        self.control.open_machine_setup_requested.connect(self.open_machine_settings)

        self.history = HistoryManager(self.canvas, self.settings)
        self.history.reset()
        self.canvas.scene_modified.connect(self.history.record)

    def _setup_menus(self) -> None:
        menubar = self.menuBar()
        menubar.clear()

        file_menu = menubar.addMenu(tr("menu_file"))
        file_menu.addAction(QAction(tr("menu_load_svg"), self, triggered=self.open_svg))
        file_menu.addAction(QAction(tr("menu_load_gcode"), self, triggered=self.open_gcode))
        file_menu.addAction(QAction(tr("menu_load_img"), self, triggered=self.open_image))
        file_menu.addSeparator()
        file_menu.addAction(QAction(tr("menu_open_proj"), self, triggered=self.open_project))
        self.recent_menu = file_menu.addMenu("Open Recent")
        self._rebuild_recent_menu()
        file_menu.addAction(QAction(tr("menu_save_proj"), self, triggered=self.save_project))
        file_menu.addAction(QAction("Export SVG / DXF...", self, triggered=self.export_vectors))
        file_menu.addSeparator()
        file_menu.addAction(QAction(tr("menu_clear"), self, triggered=self.clear_canvas))

        edit_menu = menubar.addMenu("Edit")
        act_undo = QAction("Undo", self, triggered=lambda: self.history.undo())
        act_undo.setShortcut(QKeySequence.Undo)
        act_redo = QAction("Redo", self, triggered=lambda: self.history.redo())
        act_redo.setShortcuts([QKeySequence.Redo, QKeySequence("Ctrl+Y")])
        edit_menu.addAction(act_undo)
        edit_menu.addAction(act_redo)

        tools_menu = menubar.addMenu(tr("menu_tools"))
        tools_menu.addAction(QAction(tr("menu_union"), self, triggered=lambda: self.run_boolean("union")))
        tools_menu.addAction(QAction(tr("menu_diff"), self, triggered=lambda: self.run_boolean("diff")))
        tools_menu.addAction(QAction(tr("menu_inter"), self, triggered=lambda: self.run_boolean("inter")))

        plugins_menu = menubar.addMenu("Plugins")
        act_et = QAction("📷 OpenEdgeTrace (Optical Edge Scanner)", self)
        act_et.triggered.connect(self._toggle_edgetrace_plugin)
        plugins_menu.addAction(act_et)
        plugins_menu.addSeparator()
        plugins_menu.addAction(QAction(
            "SMD Solder-Stencil Optimize...", self,
            triggered=lambda: optimize_selected_stencil(self.canvas.scene, self)
        ))
        plugins_menu.addAction(QAction(
            tr("menu_test_grid"), self,
            triggered=lambda: generate_material_test(self.canvas.scene, self.settings, self)
        ))

        view_menu = menubar.addMenu("View")
        view_menu.addAction(self.dock_layers.toggleViewAction())
        view_menu.addAction(self.dock_control.toggleViewAction())
        view_menu.addAction(self.dock_console.toggleViewAction())
        view_menu.addAction(self.dock_edgetrace.toggleViewAction())
        view_menu.addSeparator()
        view_menu.addAction(QAction("Reset Window Layout", self, triggered=self._reset_dock_layout))

        settings_menu = menubar.addMenu(tr("menu_settings"))
        settings_menu.addAction(QAction(tr("menu_app_settings"), self, triggered=self.open_app_settings))
        settings_menu.addAction(QAction(tr("menu_machine_settings"), self, triggered=self.open_machine_settings))

        help_menu = menubar.addMenu(tr("menu_help"))
        help_menu.addAction(QAction(tr("menu_about"), self, triggered=lambda: show_about_dialog(self)))

    def run_boolean(self, op_type: str) -> None:
        new_color = apply_boolean_op(self.canvas.scene, op_type)
        if new_color:
            self.settings.register_colors([new_color])

    def _toggle_edgetrace_plugin(self) -> None:
        if self.dock_edgetrace.isVisible():
            self.dock_edgetrace.hide()
        else:
            self.dock_edgetrace.show()
            self.dock_edgetrace.raise_()

    def _on_toolbar_rotated(self, toolbar: QToolBar, inner_widget: QWidget, orientation: Qt.Orientation) -> None:
        lay = inner_widget.layout()
        if isinstance(lay, QBoxLayout):
            lay.setDirection(
                QBoxLayout.LeftToRight if orientation == Qt.Horizontal else QBoxLayout.TopToBottom
            )
        if inner_widget is self.left_tools:
            if orientation == Qt.Horizontal:
                inner_widget.setMaximumWidth(16777215)
                inner_widget.setMaximumHeight(56)
            else:
                inner_widget.setMaximumHeight(16777215)
                inner_widget.setMaximumWidth(68)
        inner_widget.adjustSize()
        toolbar.adjustSize()

    def _reset_dock_layout(self) -> None:
        self.cfg.pop("window_state", None)
        save_full_config(self.cfg)

        for tb in (self.tb_top, self.tb_left):
            self.removeToolBar(tb)

        self.addToolBar(Qt.TopToolBarArea, self.tb_top)
        self.addToolBar(Qt.LeftToolBarArea, self.tb_left)
        self.tb_top.show()
        self.tb_left.show()


        for dock in (self.dock_layers, self.dock_control, self.dock_console):
            dock.setFloating(False)
            self.removeDockWidget(dock)

        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_layers)
        self.splitDockWidget(self.dock_layers, self.dock_control, Qt.Vertical)
        self.tabifyDockWidget(self.dock_control, self.dock_console)
        self.dock_layers.show()
        self.dock_control.show()
        self.dock_console.show()
        self.dock_control.raise_()

    def _restore_dock_state(self) -> None:
        raw = self.cfg.get("window_state")
        if raw:
            try:
                self.restoreState(QByteArray.fromBase64(raw.encode("ascii")))
            except Exception:
                pass

    def open_app_settings(self) -> None:
        dlg = AppSettingsDialog(self.cfg, self)
        if dlg.exec():
            self.cfg = dlg.get_config()
            set_language(self.cfg["language"])
            apply_ui_theme(QApplication.instance(), self.cfg.get("ui_theme", "system"))
            save_full_config(self.cfg)
            self.canvas.apply_config(self.cfg)
            self._setup_menus()
            self.settings.retranslate_ui()
            self.dock_layers.setWindowTitle(tr("tab_layers"))
            self.dock_control.setWindowTitle(tr("tab_control"))

    def open_machine_settings(self) -> None:
        dlg = MachineSetupDialog(self.cfg, self)
        if dlg.exec():
            self.cfg = dlg.get_config()
            save_full_config(self.cfg)
            self.canvas.apply_config(self.cfg)
            self.control.apply_config(self.cfg)

    def _add_recent_file(self, path: str) -> None:
        recent = [p for p in self.cfg.get("recent_files", []) if p != path]
        recent.insert(0, path)
        self.cfg["recent_files"] = recent[:8]
        save_full_config(self.cfg)
        self._rebuild_recent_menu()

    def _rebuild_recent_menu(self) -> None:
        self.recent_menu.clear()
        recent = [p for p in self.cfg.get("recent_files", []) if os.path.exists(p)]
        if not recent:
            empty = self.recent_menu.addAction("(No recent files)")
            empty.setEnabled(False)
            return
        for path in recent:
            act = QAction(os.path.basename(path), self)
            act.setToolTip(path)
            act.triggered.connect(lambda _, p=path: self.handle_dropped_file(p))
            self.recent_menu.addAction(act)

    def handle_dropped_file(self, path: str) -> None:
        low = path.lower()
        if low.endswith(".svg"):
            self.load_svg_file(path)
        elif low.endswith((".nc", ".gcode", ".ngc")):
            self.load_gcode_file(path)
        elif low.endswith((".png", ".jpg", ".jpeg", ".bmp")):
            self.canvas.scene.addItem(RasterImageItem(path))
            self.settings.register_image_layer()
            self._add_recent_file(path)
        elif low.endswith(".oburn"):
            load_oburn_project(path, self.canvas, self.settings)
            self.history.reset()
            self._add_recent_file(path)
            
    def on_machine_profile_changed(self, machine_name: str) -> None:
        self.cfg["active_machine"] = machine_name
        sync_flat_machine_keys(self.cfg)
        save_full_config(self.cfg)
        self.canvas.apply_config(self.cfg)
        self.control.apply_config(self.cfg)
        
    def open_svg(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("menu_load_svg"), "", "SVG (*.svg)")
        if path:
            self.load_svg_file(path)

    def load_svg_file(self, path: str) -> None:
        item = self.canvas.load_svg(path)
        layers = extract_svg_layers(path, item)
        if layers:
            self.settings.register_colors(layers.keys())
        self.history.record()
        self._add_recent_file(path)

    def open_gcode(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("menu_load_gcode"), "", "G-Code (*.nc *.gcode *.ngc)")
        if path:
            self.load_gcode_file(path)

    def load_gcode_file(self, path: str) -> None:
        self.canvas.scene.addItem(GCodeCanvasItem(path, self.cfg))
        self.settings.register_colors(["#ff9900"])
        self._add_recent_file(path)

    def open_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("menu_load_img"), "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path:
            self.canvas.scene.addItem(RasterImageItem(path))
            self.settings.register_image_layer()
            self._add_recent_file(path)

    def save_project(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
        self, "Save OpenBurn Project", "project.oburn",
         "OpenBurn Project (*.oburn)", options=QFileDialog.DontUseNativeDialog
     )

        if path:
            save_oburn_project(path, self.canvas.scene, self.settings.get_all_layer_settings())
            self.history.is_dirty = False
            self._add_recent_file(path)
 
    def export_vectors(self) -> None:
        layers = collect_scene_layers(self.canvas.scene)
        if not layers:
            QMessageBox.warning(self, tr("msg_no_vectors_title"), tr("msg_no_vectors_body"))
            return
        path, filt = QFileDialog.getSaveFileName(
            self,
            "Export Vectors",
            "openburn_export.svg",
            "SVG (*.svg);;AutoCAD DXF (*.dxf)",
            options=QFileDialog.DontUseNativeDialog
        )
        if not path:
            return
        if path.lower().endswith(".dxf") or "DXF" in filt:
            if not path.lower().endswith(".dxf"):
                path += ".dxf"
            export_layers_to_dxf(path, layers, self.cfg["bed_height"])
        else:
            if not path.lower().endswith(".svg"):
                path += ".svg"
            export_layers_to_svg(path, layers, self.cfg["bed_width"], self.cfg["bed_height"])
        QMessageBox.information(self, tr("msg_done"), tr("msg_saved", path=path))

    def open_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("menu_open_proj"), "", "OpenBurn (*.oburn)", options=QFileDialog.DontUseNativeDialog)
        if path:
            load_oburn_project(path, self.canvas, self.settings)
            self.history.reset()
            self._add_recent_file(path)

    def clear_canvas(self) -> None:
        self.canvas.scene.clear()
        self.settings.clear_layers()
        self.history.reset()

    def get_frame(self):
        return compute_frame_data(self.canvas.scene, self.cfg, self.settings.get_job_options())

    def get_gcode(self):
        gcode = build_job_gcode(self.canvas.scene, self.cfg, self.settings)
        if not gcode:
            QMessageBox.warning(self, tr("msg_no_vectors_title"), tr("msg_no_vectors_body"))
        return gcode

    def open_preview(self) -> None:
        gcode = self.get_gcode()
        if gcode:
            active_cfg = {**self.cfg, **self.settings.get_job_options()}
            PreviewDialog(gcode, active_cfg, self).exec()

    def export_gcode_to_file(self) -> None:
        gcode = self.get_gcode()
        if gcode:
            path, _ = QFileDialog.getSaveFileName(self, tr("btn_export"), "openburn_job.nc", "G-Code (*.nc *.gcode)")
            if path:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(gcode)
                QMessageBox.information(self, tr("msg_done"), tr("msg_saved", path=path))

    def closeEvent(self, event) -> None:
        self.cfg["window_state"] = base64.b64encode(bytes(self.saveState())).decode("ascii")
        save_full_config(self.cfg)

        if getattr(self, "history", None) and self.history.is_dirty:
            res = QMessageBox.question(
                self,
                "Unsaved Changes",
                "You have unsaved changes. Save project before exiting?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
                QMessageBox.Save
            )
            if res == QMessageBox.Cancel:
                event.ignore()
                return
            if res == QMessageBox.Save:
                self.save_project()
                if self.history.is_dirty:
                    event.ignore()
                    return

        if self.control.worker.running:
            self.control.worker.disconnect_port()
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    cfg = load_full_config()
    apply_ui_theme(app, cfg.get("ui_theme", "system"))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

