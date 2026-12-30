"""
OpenBurn - Laser Hardware Control Panel
Provides USB Serial, Ethernet/TCP, and direct LinuxCNC IPC connection controls,
Digital Readout (DRO), embeds the JogPadWidget, live Feed/Power overrides,
manages direct G-code streaming (Start/Pause/Stop), and exposes a console.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QSlider,
    QComboBox, QPushButton, QLabel, QLineEdit, QPlainTextEdit, QProgressBar
)
from grbl_controller import GrblWorker, list_serial_ports
from jog_ui import JogPadWidget
from linuxcnc_controller import LinuxCNCWorker, linuxcnc as _has_linuxcnc


class LaserControlWidget(QWidget):
    """Hardware control tab managing connection state, job streaming, and console logs."""

    def __init__(self, get_gcode_callback, get_bounds_callback, has_z_axis: bool = False):
        super().__init__()
        self.get_gcode_callback = get_gcode_callback
        self.worker = GrblWorker()

        layout = QVBoxLayout(self)

        # 1. Serial (/dev/tty*, COM*), Ethernet/TCP (IP:Port), or LinuxCNC IPC bar
        conn_group = QGroupBox("Verbindung (USB /dev/tty*, Ethernet IP:Port oder LinuxCNC)")
        conn_layout = QHBoxLayout()
        self.port_combo = QComboBox()
        self.port_combo.setEditable(True)
        self.port_combo.setToolTip("Select /dev/ttyACM0, COM3, IP:23, or linuxcnc://local")
        self.baud_combo = QComboBox()
        self.baud_combo.addItems(["115200", "250000", "9600"])
        refresh_btn = QPushButton("↻")
        refresh_btn.setMaximumWidth(30)
        self.connect_btn = QPushButton("Verbinden")

        conn_layout.addWidget(self.port_combo, stretch=2)
        conn_layout.addWidget(refresh_btn)
        conn_layout.addWidget(self.baud_combo, stretch=1)
        conn_layout.addWidget(self.connect_btn, stretch=1)
        conn_group.setLayout(conn_layout)
        layout.addWidget(conn_group)

        # 2. Live machine state & Digital Readout (DRO)
        dro_group = QGroupBox("Status & Position")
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

        # 3. Embedded Jog-Pad & Framing controls
        self.jog_pad = JogPadWidget(self.worker, get_bounds_callback, self.append_log, has_z_axis=has_z_axis)
        layout.addWidget(self.jog_pad)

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

        # 4b. Real-time Feed & Laser Power Overrides (10% - 200%)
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

        # 5. Interactive serial/TCP/MDI console
        cons_group = QGroupBox("Controller Konsole")
        cons_layout = QVBoxLayout()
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

        cons_layout.addWidget(self.console_out)
        cons_layout.addLayout(in_row)
        cons_group.setLayout(cons_layout)
        layout.addWidget(cons_group)

        # Wire UI signals to worker thread
        self.refresh_ports()
        refresh_btn.clicked.connect(self.refresh_ports)
        self.connect_btn.clicked.connect(self.toggle_connect)
        start_btn.clicked.connect(self.run_job)
        pause_btn.clicked.connect(lambda: self.worker.send_immediate(b"!"))
        resume_btn.clicked.connect(lambda: self.worker.send_immediate(b"~"))
        stop_btn.clicked.connect(lambda: self.worker.stop_job())
        send_btn.clicked.connect(self.send_console_cmd)
        self.console_in.returnPressed.connect(self.send_console_cmd)

        self.feed_slider.valueChanged.connect(self._on_feed_override)
        feed_reset.clicked.connect(lambda: self.feed_slider.setValue(100))
        self.pwr_slider.valueChanged.connect(self._on_power_override)
        pwr_reset.clicked.connect(lambda: self.pwr_slider.setValue(100))

        self._connect_worker_signals(self.worker)

    def _connect_worker_signals(self, worker) -> None:
        worker.connected_sig.connect(self.on_connected)
        worker.log_sig.connect(self.append_log)
        worker.status_sig.connect(self.on_status)
        worker.progress_sig.connect(self.on_progress)

    def apply_config(self, cfg: dict) -> None:
        self.jog_pad.set_z_enabled(cfg.get("has_z_axis", False))

    def refresh_ports(self) -> None:
        self.port_combo.clear()
        ports = list_serial_ports()
        ports.append("192.168.1.50:23")
        self.port_combo.addItems(ports)
        if _has_linuxcnc is not None:
            self.port_combo.addItem("linuxcnc://local")

    def toggle_connect(self) -> None:
        if self.worker.running:
            self.worker.disconnect_port()
        else:
            target = self.port_combo.currentText().strip()
            if not target:
                return
            want_lcnc = target.startswith("linuxcnc://")
            if want_lcnc and not isinstance(self.worker, LinuxCNCWorker):
                self._swap_worker(LinuxCNCWorker())
            elif not want_lcnc and isinstance(self.worker, LinuxCNCWorker):
                self._swap_worker(GrblWorker())

            self.append_log(f"Verbinde mit {target}...")
            self.worker.connect_target(target, int(self.baud_combo.currentText()))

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
        self.console_out.appendPlainText(text)

    def _on_feed_override(self, val: int) -> None:
     self.feed_ov_lbl.setText(f"Feed: {val}%")
     if hasattr(self.worker, "set_feed_override"):
         self.worker.set_feed_override(val)

    def _on_power_override(self, val: int) -> None:
     self.pwr_ov_lbl.setText(f"Power: {val}%")
     if hasattr(self.worker, "set_power_override"):
         self.worker.set_power_override(val)

