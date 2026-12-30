"""
OpenBurn - Laser Hardware Control Panel
Provides machine-profile selection, automatic GRBL/TCP/LinuxCNC connection,
Digital Readout (DRO), JogPadWidget, Air-Assist toggle, per-machine custom
G-code macro buttons, live Feed/Power overrides, and controller console.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QSlider,
    QComboBox, QPushButton, QLabel, QLineEdit, QPlainTextEdit, QProgressBar
)
from grbl_controller import GrblWorker
from jog_ui import JogPadWidget
from linuxcnc_controller import LinuxCNCWorker
from app_settings import get_active_machine


class LaserControlWidget(QWidget):
    """Hardware control tab managing machine selection, streaming, macros, and logs."""

    machine_selected = Signal(str)
    open_machine_setup_requested = Signal()
    laser_pos_updated = Signal(float, float)
    log_emitted = Signal(str)

    def __init__(self, get_gcode_callback, get_bounds_callback, full_cfg: dict):
        super().__init__()
        self.get_gcode_callback = get_gcode_callback
        self.cfg = full_cfg
        self.worker = GrblWorker()
        self._air_on = False

        layout = QVBoxLayout(self)

        # 1. Machine profile selector + one-click Connect
        conn_group = QGroupBox("Maschine + Verbindung")
        conn_layout = QHBoxLayout()
        self.machine_combo = QComboBox()
        self.machine_combo.setToolTip("Aktives Maschinenprofil wählen (konfigurierbar unter Settings -> Machines)")
        self.setup_btn = QPushButton("⚙")
        self.setup_btn.setMaximumWidth(32)
        self.setup_btn.setToolTip("Maschinen-Profile bearbeiten...")
        self.connect_btn = QPushButton("Verbinden")

        conn_layout.addWidget(self.machine_combo, stretch=3)
        conn_layout.addWidget(self.setup_btn)
        conn_layout.addWidget(self.connect_btn, stretch=1)
        conn_group.setLayout(conn_layout)
        layout.addWidget(conn_group)

        # 2. Live machine state + Digital Readout (DRO)
        dro_group = QGroupBox("Status + Position")
        dro_layout = QHBoxLayout()
        self.state_lbl = QLabel("OFFLINE")
        self.state_lbl.setStyleSheet("font-weight: bold; color: #ff5555; font-size: 13px;")
        self.pos_lbl = QLabel("X: 0.00   Y: 0.00   Z: 0.00")
        self.pos_lbl.setStyleSheet("font-family: monospace; font-size: 13px;")
        dro_layout.addWidget(self.state_lbl)
        dro_layout.addStretch()
        dro_layout.addWidget(self.pos_lbl)
        dro_group.setLayout(dro_layout)
        layout.addWidget(dro_group)

        # 3. Embedded Jog-Pad + Framing controls
        active_m = get_active_machine(self.cfg)
        self.jog_pad = JogPadWidget(
            self.worker, get_bounds_callback, self.append_log,
            has_z_axis=active_m.get("has_z_axis", False)
        )
        layout.addWidget(self.jog_pad)

        # 3b. Air-Assist manual toggle + per-machine Custom G-Code Macros
        macro_group = QGroupBox("Air-Assist + Custom Makros")
        self.macro_row = QHBoxLayout()
        self.air_btn = QPushButton("💨 Air Assist")
        self.air_btn.setCheckable(True)
        self.air_btn.clicked.connect(self._toggle_air_assist)
        self.macro_row.addWidget(self.air_btn)
        self._custom_macro_btns: list[QPushButton] = []
        macro_group.setLayout(self.macro_row)
        layout.addWidget(macro_group)

        # 4. Direct G-code streaming controls
        job_group = QGroupBox("Direkt-Laserjob")
        job_layout = QVBoxLayout()
        btn_row = QHBoxLayout()
        start_btn = QPushButton("▶ Start")
        start_btn.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold; padding: 6px;")
        pause_btn = QPushButton("⏸ Pause")
        resume_btn = QPushButton("⏯ Weiter")
        stop_btn = QPushButton("⏹ STOP")
        stop_btn.setStyleSheet("background-color: #c62828; color: white; font-weight: bold; padding: 6px;")

        for b in (start_btn, pause_btn, resume_btn, stop_btn):
            btn_row.addWidget(b)
        job_layout.addLayout(btn_row)

        self.progress = QProgressBar()
        job_layout.addWidget(self.progress)
        job_group.setLayout(job_layout)
        layout.addWidget(job_group)
        # 4b. Real-time Feed + Laser Power Overrides (10% - 200%)
        ov_group = QGroupBox("Live Overrides (Echtzeit)")
        ov_layout = QVBoxLayout()

        feed_row = QHBoxLayout()
        self.feed_ov_lbl = QLabel("Feed: 100%")
        self.feed_ov_lbl.setMinimumWidth(82)
        self.feed_slider = QSlider(Qt.Horizontal)
        self.feed_slider.setRange(10, 200)
        self.feed_slider.setSingleStep(5)
        self.feed_slider.setPageStep(10)
        self.feed_slider.setValue(100)
        feed_reset = QPushButton("100%")
        feed_reset.setMaximumWidth(48)
        feed_row.addWidget(self.feed_ov_lbl)
        feed_row.addWidget(self.feed_slider)
        feed_row.addWidget(feed_reset)

        pwr_row = QHBoxLayout()
        self.pwr_ov_lbl = QLabel("Power: 100%")
        self.pwr_ov_lbl.setMinimumWidth(82)
        self.pwr_slider = QSlider(Qt.Horizontal)
        self.pwr_slider.setRange(10, 200)
        self.pwr_slider.setSingleStep(5)
        self.pwr_slider.setPageStep(10)
        self.pwr_slider.setValue(100)
        pwr_reset = QPushButton("100%")
        pwr_reset.setMaximumWidth(48)
        pwr_row.addWidget(self.pwr_ov_lbl)
        pwr_row.addWidget(self.pwr_slider)
        pwr_row.addWidget(pwr_reset)

        ov_layout.addLayout(feed_row)
        ov_layout.addLayout(pwr_row)
        ov_group.setLayout(ov_layout)
        layout.addWidget(ov_group)

        # Wire UI signals
        self.setup_btn.clicked.connect(self.open_machine_setup_requested.emit)
        self.machine_combo.currentTextChanged.connect(self._on_machine_combo_changed)
        self.connect_btn.clicked.connect(self.toggle_connect)
        start_btn.clicked.connect(self.run_job)
        pause_btn.clicked.connect(lambda: self.worker.send_immediate(b"!"))
        resume_btn.clicked.connect(lambda: self.worker.send_immediate(b"~"))
        stop_btn.clicked.connect(lambda: self.worker.stop_job())

        self.feed_slider.valueChanged.connect(self._on_feed_override)
        feed_reset.clicked.connect(lambda: self.feed_slider.setValue(100))
        self.pwr_slider.valueChanged.connect(self._on_power_override)
        pwr_reset.clicked.connect(lambda: self.pwr_slider.setValue(100))

        self._connect_worker_signals(self.worker)
        self.apply_config(self.cfg)

    def _connect_worker_signals(self, worker) -> None:
        worker.connected_sig.connect(self.on_connected)
        worker.log_sig.connect(self.append_log)
        worker.status_sig.connect(self.on_status)
        worker.progress_sig.connect(self.on_progress)

    def apply_config(self, cfg: dict) -> None:
        """Refreshes machine dropdown, Z-axis controls, and per-machine custom macro buttons."""
        self.cfg = cfg
        machines = cfg.get("machines") or {}
        active_name = cfg.get("active_machine", "")

        self.machine_combo.blockSignals(True)
        self.machine_combo.clear()
        self.machine_combo.addItems(list(machines.keys()))
        if active_name in machines:
            self.machine_combo.setCurrentText(active_name)
        self.machine_combo.blockSignals(False)

        m = get_active_machine(cfg)
        self.jog_pad.set_z_enabled(m.get("has_z_axis", False))
        self._rebuild_macro_buttons(m.get("custom_macros", []))

    def _rebuild_macro_buttons(self, macros: list[dict]) -> None:
        for btn in self._custom_macro_btns:
            self.macro_row.removeWidget(btn)
            btn.deleteLater()
        self._custom_macro_btns.clear()

        for entry in macros:
            lbl = entry.get("label", "").strip()
            code = entry.get("gcode", "").strip()
            if lbl and code:
                btn = QPushButton(lbl)
                btn.setToolTip(code)
                btn.clicked.connect(lambda _, g=code, n=lbl: self._run_macro(n, g))
                self.macro_row.addWidget(btn)
                self._custom_macro_btns.append(btn)

    def _run_macro(self, name: str, gcode: str) -> None:
        self.append_log(f"> [Macro: {name}]")
        for line in gcode.splitlines():
            clean = line.strip()
            if clean:
                self.worker.send_command(clean)

    def _toggle_air_assist(self, checked: bool) -> None:
        self._air_on = checked
        m = get_active_machine(self.cfg)
        seq = m.get("air_on_cmd", "M8") if checked else m.get("air_off_cmd", "M9")
        self.air_btn.setText("💨 Air: AN" if checked else "💨 Air Assist")
        self.air_btn.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold;" if checked else "")
        for line in seq.splitlines():
            clean = line.strip()
            if clean:
                self.worker.send_command(clean)

    def _on_machine_combo_changed(self, name: str) -> None:
        if name and name != self.cfg.get("active_machine"):
            if self.worker.running:
                self.worker.disconnect_port()
            self.machine_selected.emit(name)

    def toggle_connect(self) -> None:
        if self.worker.running:
            self.worker.disconnect_port()
            return

        m = get_active_machine(self.cfg)
        target = str(m.get("connection_target", "")).strip()
        baud = int(m.get("baudrate", 115200))
        if not target:
            self.append_log("! Kein Verbindungsziel im Maschinenprofil hinterlegt.")
            return

        want_lcnc = m.get("protocol") == "linuxcnc" or target.startswith("linuxcnc://")
        if want_lcnc and not isinstance(self.worker, LinuxCNCWorker):
            self._swap_worker(LinuxCNCWorker())
        elif not want_lcnc and isinstance(self.worker, LinuxCNCWorker):
            self._swap_worker(GrblWorker())

        self.append_log(f"Verbinde [{m['name']}] -> {target}...")
        self.worker.connect_target(target, baud)

    def _swap_worker(self, new_worker) -> None:
        if self.worker.running:
            self.worker.disconnect_port()
        self.worker = new_worker
        self.jog_pad.worker = new_worker
        self.feed_slider.blockSignals(True)
        self.pwr_slider.blockSignals(True)
        self.feed_slider.setValue(100)
        self.pwr_slider.setValue(100)
        self.feed_ov_lbl.setText("Feed: 100%")
        self.pwr_ov_lbl.setText("Power: 100%")
        self.feed_slider.blockSignals(False)
        self.pwr_slider.blockSignals(False)
        self._connect_worker_signals(new_worker)

    def _on_feed_override(self, val: int) -> None:
        self.feed_ov_lbl.setText(f"Feed: {val}%")
        if hasattr(self.worker, "set_feed_override"):
            self.worker.set_feed_override(val)

    def _on_power_override(self, val: int) -> None:
        self.pwr_ov_lbl.setText(f"Power: {val}%")
        if hasattr(self.worker, "set_power_override"):
            self.worker.set_power_override(val)

    def on_connected(self, ok: bool, msg: str) -> None:
        self.append_log(msg)
        self.connect_btn.setText("Trennen" if ok else "Verbinden")
        self.state_lbl.setText("ONLINE" if ok else "OFFLINE")
        self.state_lbl.setStyleSheet(f"font-weight: bold; color: {'#51cf66' if ok else '#ff5555'};")

    def on_status(self, state: str, x: float, y: float, z: float) -> None:
        self.state_lbl.setText(state.upper())
        color = "#51cf66" if state == "Idle" else ("#fcc419" if state in ("Run", "Jog") else "#ff5555")
        self.state_lbl.setStyleSheet(f"font-weight: bold; color: {color}; font-size: 13px;")
        self.pos_lbl.setText(f"X: {x:.2f}   Y: {y:.2f}   Z: {z:.2f}")
        self.laser_pos_updated.emit(x, y)

    def on_progress(self, cur: int, total: int) -> None:
        self.progress.setMaximum(total)
        self.progress.setValue(cur)

    def run_job(self) -> None:
        gcode = self.get_gcode_callback()
        if gcode:
            self.worker.start_job(gcode)

    def send_console_cmd(self) -> None:
        txt = self.console_in.text().strip()
        if txt:
            self.worker.send_command(txt)
            self.console_in.clear()

    def append_log(self, text: str) -> None:
        self.log_emitted.emit(text)

class ConsoleDockWidget(QWidget):
    """Dockable controller terminal console widget."""

    def __init__(self, control_widget: LaserControlWidget):
        super().__init__()
        self.control = control_widget
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self.console_out = QPlainTextEdit()
        self.console_out.setReadOnly(True)
        self.console_out.setMaximumBlockCount(500)
        self.console_out.setStyleSheet("font-family: monospace; background: #141414; color: #8ce99a;")

        in_row = QHBoxLayout()
        self.console_in = QLineEdit()
        self.console_in.setPlaceholderText("Befehl senden (z.B. $$, $H, G0 X10)...")
        send_btn = QPushButton("Senden")
        in_row.addWidget(self.console_in)
        in_row.addWidget(send_btn)

        layout.addWidget(self.console_out)
        layout.addLayout(in_row)

        send_btn.clicked.connect(self._send_cmd)
        self.console_in.returnPressed.connect(self._send_cmd)
        self.control.log_emitted.connect(self.console_out.appendPlainText)

    def _send_cmd(self) -> None:
        txt = self.console_in.text().strip()
        if txt:
            self.control.worker.send_command(txt)
            self.console_in.clear()

