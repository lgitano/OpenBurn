"""
OpenBurn - Direct LinuxCNC NML / IPC Controller
Communicates directly with a running local LinuxCNC instance via Python's
`linuxcnc` module (`stat` & `command`), matching `GrblWorker`'s exact signal
and method interface (`connected_sig`, `connect_target`, `status_sig`, `progress_sig`).
"""

import os
import time
import gc
import tempfile
from PySide6.QtCore import QThread, Signal

try:
    import linuxcnc
except ImportError:
    linuxcnc = None


class LinuxCNCWorker(QThread):
    """Background worker polling LinuxCNC NML status and dispatching commands."""

    connected_sig = Signal(bool, str)
    status_sig = Signal(str, float, float, float)  # state, x, y, z
    log_sig = Signal(str)
    progress_sig = Signal(int, int)                # current, total

    def __init__(self):
        super().__init__()
        self.running = False
        self.paused = False
        self.stat = None
        self.cmd = None
        self._job_active = False
        self._total_lines = 1

    def connect_target(self, target: str = "linuxcnc://local", baud: int = 115200) -> None:
        if linuxcnc is None:
            self.connected_sig.emit(False, "! Python 'linuxcnc' module not available on this system.")
            return
        try:
            self.stat = linuxcnc.stat()
            self.cmd = linuxcnc.command()
            self.stat.poll()
            self.running = True
            self.paused = False
            self.connected_sig.emit(True, "[LinuxCNC] Connected via local NML shared memory.")
            if not self.isRunning():
                self.start()
        except Exception as exc:
            self.connected_sig.emit(False, f"! LinuxCNC connection failed: {exc}")

    connect_port = connect_target

    def disconnect_port(self) -> None:
        self.running = False
        self._job_active = False
        self.wait(1000)
        self.cmd = None
        self.stat = None
        gc.collect()
        self.connected_sig.emit(False, "[LinuxCNC] Disconnected.")

    def _ensure_mode(self, target_mode: int) -> None:
        if not self.stat or not self.cmd:
            return
        self.stat.poll()
        if self.stat.estop:
            self.cmd.state(linuxcnc.STATE_ESTOP_RESET)
            self.cmd.wait_complete(1.0)
        if not self.stat.enabled:
            self.cmd.state(linuxcnc.STATE_ON)
            self.cmd.wait_complete(1.0)
        if self.stat.task_mode != target_mode:
            self.cmd.mode(target_mode)
            self.cmd.wait_complete(1.0)

    def send_command(self, line: str) -> None:
        if not self.cmd or not self.stat:
            return
        clean = line.strip()
        if not clean:
            return
        try:
            if clean == "$H":
                self._ensure_mode(linuxcnc.MODE_MANUAL)
                self.cmd.home(-1)
                self.log_sig.emit("> [LinuxCNC] Homing all axes")
            elif clean == "$X":
                self.cmd.state(linuxcnc.STATE_ESTOP_RESET)
                self.cmd.state(linuxcnc.STATE_ON)
                self.log_sig.emit("> [LinuxCNC] E-Stop Reset & Machine ON")
            elif clean == "?":
                self.stat.poll()
            else:
                self._ensure_mode(linuxcnc.MODE_MDI)
                self.cmd.mdi(clean)
                self.log_sig.emit(f"> {clean}")
        except Exception as exc:
            self.log_sig.emit(f"! LinuxCNC cmd error: {exc}")

    def send_immediate(self, data: bytes) -> None:
        if not self.cmd or not self.stat:
            return
        try:
            self.stat.poll()
            if data == b"!":
                if self.stat.task_mode == linuxcnc.MODE_AUTO:
                    self.cmd.auto(linuxcnc.AUTO_PAUSE)
                    self.cmd.wait_complete(0.5)
                    self.paused = True
                    self.log_sig.emit("⏸ [LinuxCNC] Job paused.")
            elif data == b"~":
                if self.stat.task_mode == linuxcnc.MODE_AUTO:
                    self.cmd.auto(linuxcnc.AUTO_RESUME)
                    self.cmd.wait_complete(0.5)
                    self.paused = False
                    self.log_sig.emit("▶ [LinuxCNC] Job resumed.")
            elif data in (b"\x18", b"\x85"):
                self.cmd.abort()
                if data == b"\x18":
                    self.cmd.state(linuxcnc.STATE_ESTOP)
                self._job_active = False
                self.paused = False
        except Exception as exc:
            self.log_sig.emit(f"! [LinuxCNC] Immediate cmd error: {exc}")

    def stop_job(self) -> None:
        self.send_immediate(b"\x18")
        self.progress_sig.emit(0, self._total_lines)
        self.log_sig.emit("⏹ [LinuxCNC] Job aborted & laser OFF.")

    def jog(self, dx: float, dy: float, dz: float = 0.0, feed: int = 1500) -> None:
        if not self.cmd or not self.stat:
            return
        try:
            self._ensure_mode(linuxcnc.MODE_MANUAL)
            vel = max(1.0, float(feed) / 60.0)
            for axis, dist in enumerate((dx, dy, dz)):
                if abs(dist) > 1e-5:
                    self.cmd.jog(linuxcnc.JOG_INCREMENT, False, axis, vel, dist)
        except Exception as exc:
            self.log_sig.emit(f"! LinuxCNC jog error: {exc}")

    def start_job(self, gcode_text: str) -> None:
        if not self.cmd or not self.stat:
            self.log_sig.emit("! Connect to LinuxCNC first.")
            return
        try:
            ngc_path = os.path.join(tempfile.gettempdir(), "openburn_job.ngc")
            clean_body = gcode_text.strip()
            if clean_body.splitlines()[-1].strip().upper() not in ("M2", "M30"):
                clean_body += "\nM2"
            wrapped_gcode = clean_body + "\n"

            lines = [ln for ln in wrapped_gcode.splitlines() if ln.strip()]
            self._total_lines = max(1, len(lines))
            with open(ngc_path, "w", encoding="utf-8") as f:
                f.write(wrapped_gcode)

            self._ensure_mode(linuxcnc.MODE_AUTO)
            self.cmd.program_open(ngc_path)
            self.cmd.wait_complete(2.0)
            self.cmd.auto(linuxcnc.AUTO_RUN, 0)
            self._job_active = True
            self.paused = False
            self.log_sig.emit(f"[LinuxCNC] Loaded & started {ngc_path}")
        except Exception as exc:
            self.log_sig.emit(f"! LinuxCNC job start error: {exc}")

    def set_feed_override(self, target_pct: int) -> None:
        """Sets LinuxCNC live feedrate override (10% - 200%)."""
        if not self.cmd:
            return
        pct = max(10, min(200, int(target_pct)))
        try:
            self.cmd.feedrate(pct / 100.0)
        except Exception:
            pass

    def set_power_override(self, target_pct: int) -> None:
        """Sets LinuxCNC live spindle/laser power override (10% - 200%)."""
        if not self.cmd:
            return
        pct = max(10, min(200, int(target_pct)))
        try:
            self.cmd.spindleoverride(pct / 100.0)
        except Exception:
            pass

    def stop_job(self) -> None:
        self.send_immediate(b"\x18")
        self.progress_sig.emit(0, self._total_lines)
        self.log_sig.emit("! [LinuxCNC] Job aborted.")

    def run(self) -> None:
        while self.running:
            try:
                self.stat.poll()
                pos = self.stat.actual_position
                g5x = self.stat.g5x_offset
                g92 = self.stat.g92_offset
                wx = pos[0] - g5x[0] - g92[0]
                wy = pos[1] - g5x[1] - g92[1]
                wz = pos[2] - g5x[2] - g92[2]

                if self.stat.estop:
                    state = "Alarm"
                elif not self.stat.enabled:
                    state = "Offline"
                elif self.stat.paused:
                    state = "Hold"
                elif self.stat.interp_state != linuxcnc.INTERP_IDLE:
                    state = "Run"
                else:
                    state = "Idle"

                self.status_sig.emit(state, wx, wy, wz)

                if self._job_active:
                    cur_line = min(self._total_lines, max(1, getattr(self.stat, "motion_line", 1)))
                    if state == "Idle" and self.stat.interp_state == linuxcnc.INTERP_IDLE:
                        self._job_active = False
                        self.progress_sig.emit(self._total_lines, self._total_lines)
                        self.log_sig.emit("✓ [LinuxCNC] Job abgeschlossen!")
                    else:
                        self.progress_sig.emit(cur_line, self._total_lines)
            except Exception:
                pass
            time.sleep(0.1)

