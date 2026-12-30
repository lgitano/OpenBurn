"""
OpenBurn - GRBL / FluidNC / grblHAL Hardware Controller
Provides non-blocking serial (Linux/macOS/Windows) and TCP/Telnet communication
using GRBL's 128-byte character-counting streaming protocol.
"""

import os
import re
import sys
import time
import socket
import serial
import serial.tools.list_ports
from PySide6.QtCore import QThread, Signal


def list_serial_ports() -> list[str]:
    """Discovers available serial ports across Linux, macOS, and Windows."""
    ports = []
    if sys.platform.startswith("linux"):
        try:
            for entry in sorted(os.listdir("/dev")):
                if entry.startswith(("ttyACM", "ttyUSB", "rfcomm")):
                    ports.append(f"/dev/{entry}")
        except Exception:
            pass

    for p in serial.tools.list_ports.comports():
        # Filter out legacy unused ttyS* ports on Linux
        if p.device not in ports and not p.device.startswith("/dev/ttyS"):
            ports.append(p.device)
    return ports


class SerialTransport:
    """USB/UART serial transport wrapper."""

    def __init__(self, port: str, baud: int):
        self.ser = serial.Serial(port, baud, timeout=0.05)

    def write(self, data_bytes: bytes) -> None:
        self.ser.write(data_bytes)

    def read_lines(self) -> list[str]:
        lines = []
        while self.ser.in_waiting:
            raw = self.ser.readline().decode("utf-8", errors="ignore").strip()
            if raw:
                lines.append(raw)
        return lines

    def close(self) -> None:
        if self.ser and self.ser.is_open:
            self.ser.close()


class TcpTransport:
    """Non-blocking TCP/Telnet transport for FluidNC (Port 23) and grblHAL."""

    def __init__(self, host: str, port: int = 23):
        self.sock = socket.create_connection((host, port), timeout=3.0)
        self.sock.setblocking(False)
        self._buf = ""

    def write(self, data_bytes: bytes) -> None:
        # Telnet servers (like FluidNC) expect CRLF line endings for commands
        if data_bytes.endswith(b"\n") and not data_bytes.endswith(b"\r\n"):
            data_bytes = data_bytes[:-1] + b"\r\n"
        self.sock.sendall(data_bytes)

    def read_lines(self) -> list[str]:
        try:
            chunk = self.sock.recv(4096)
            if not chunk:
                return []
            # Strip Telnet IAC control bytes (>= 0x80)
            cleaned = bytes(b for b in chunk if b < 0x80)
            self._buf += cleaned.decode("utf-8", errors="ignore")
        except BlockingIOError:
            pass

        lines = []
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            line = line.strip("\r\n ")
            if line:
                lines.append(line)
        return lines

    def close(self) -> None:
        try:
            self.sock.close()
        except Exception:
            pass


class GrblWorker(QThread):
    """Background worker thread handling real-time status polling and G-code streaming."""

    connected_sig = Signal(bool, str)
    log_sig = Signal(str)
    status_sig = Signal(str, float, float, float)  # state, x, y, z
    progress_sig = Signal(int, int)                # current_line, total_lines

    def __init__(self):
        super().__init__()
        self.transport = None
        self.running = False
        self.cmd_queue: list[str] = []
        self.job_lines: list[str] = []
        self.streaming = False
        self._feed_ov = 100
        self._power_ov = 100

    def connect_target(self, target: str, baud: int = 115200) -> None:
        """Connects to either a serial device ('/dev/ttyACM0', 'COM3') or TCP ('IP:Port')."""
        target = target.strip().replace("tcp://", "")
        try:
            if target.startswith(("/dev/", "COM", "com")):
                self.transport = SerialTransport(target, baud)
                info = f"Serial connected: {target} @ {baud}"
            else:
                host, port_str = target.split(":") if ":" in target else (target, "23")
                self.transport = TcpTransport(host.strip(), int(port_str))
                info = f"Ethernet/TCP connected: {host}:{port_str}"

            self.running = True
            self.start()
            time.sleep(0.3)
            self.transport.write(b"\x18")  # Soft-reset on connect
            self.connected_sig.emit(True, info)
        except Exception as e:
            self.connected_sig.emit(False, f"Connection error: {e}")

    def disconnect_port(self) -> None:
        self.running = False
        self.streaming = False
        self.wait(1000)
        if self.transport:
            self.transport.close()
            self.transport = None
        self.connected_sig.emit(False, "Disconnected")

    def send_immediate(self, data_bytes: bytes) -> None:
        """Sends real-time GRBL bytes ('?', '!', '~', 0x18) bypassing the command queue."""
        if self.transport:
            try:
                self.transport.write(data_bytes)
            except Exception:
                pass
                
    def set_feed_override(self, target_pct: int) -> None:
        """Adjusts GRBL v1.1 real-time feed override (10% - 200%) via single-byte RT codes."""
        target = max(10, min(200, int(target_pct)))
        if target == 100:
            self.send_immediate(b"\x90")
            self._feed_ov = 100
            return
        diff = target - self._feed_ov
        step10, rem = divmod(abs(diff), 10)
        b10 = b"\x91" if diff > 0 else b"\x92"
        b1 = b"\x93" if diff > 0 else b"\x94"
        for _ in range(step10):
            self.send_immediate(b10)
        for _ in range(rem):
            self.send_immediate(b1)
        self._feed_ov = target

    def set_power_override(self, target_pct: int) -> None:
        """Adjusts GRBL v1.1 real-time spindle/laser power override (10% - 200%)."""
        target = max(10, min(200, int(target_pct)))
        if target == 100:
            self.send_immediate(b"\x99")
            self._power_ov = 100
            return
        diff = target - self._power_ov
        step10, rem = divmod(abs(diff), 10)
        b10 = b"\x9a" if diff > 0 else b"\x9b"
        b1 = b"\x9c" if diff > 0 else b"\x9d"
        for _ in range(step10):
            self.send_immediate(b10)
        for _ in range(rem):
            self.send_immediate(b1)
        self._power_ov = target

    def send_command(self, cmd: str) -> None:
        cmd = cmd.strip()
        if cmd:
            self.cmd_queue.append(cmd)

    def jog(self, dx: float = 0.0, dy: float = 0.0, dz: float = 0.0, feed: int = 1500) -> None:
        """Issues a GRBL $J= relative jog move."""
        parts = ["$J=G91"]
        if dx != 0:
            parts.append(f"X{dx:.3f}")
        if dy != 0:
            parts.append(f"Y{dy:.3f}")
        if dz != 0:
            parts.append(f"Z{dz:.3f}")
        parts.append(f"F{feed}")
        self.send_command(" ".join(parts))

    def start_job(self, gcode_text: str) -> None:
        """Strips comments and starts buffered G-code streaming."""
        lines = [raw.split(";")[0].strip() for raw in gcode_text.splitlines() if raw.split(";")[0].strip()]
        if not lines:
            return
        self.job_lines = lines
        self.streaming = True
        self.log_sig.emit(f">>> Job started ({len(lines)} lines)")

    def stop_job(self) -> None:
        """Aborts active job immediately and sends GRBL Soft-Reset (turns laser off)."""
        self.streaming = False
        self.job_lines.clear()
        self.send_immediate(b"\x18")
        self.log_sig.emit("!!! EMERGENCY STOP / Soft-Reset sent")

    def _parse_status(self, line: str) -> None:
        if not (line.startswith("<") and line.endswith(">")):
            return
        parts = line[1:-1].split("|")
        state = parts[0]
        x, y, z = 0.0, 0.0, 0.0
        for p in parts[1:]:
            if p.startswith(("MPos:", "WPos:")):
                coords = p.split(":")[1].split(",")
                if len(coords) >= 3:
                    x, y, z = float(coords[0]), float(coords[1]), float(coords[2])
            elif p.startswith("Ov:"):
                ov_vals = p.split(":")[1].split(",")
                if len(ov_vals) >= 3:
                    self._feed_ov = int(ov_vals[0])
                    self._power_ov = int(ov_vals[2])
        self.status_sig.emit(state, x, y, z)

    def run(self) -> None:
        last_poll, job_idx, sent_lengths = 0.0, 0, []
        rx_buffer_size = 127  # Safe margin for GRBL's 128-byte serial RX buffer

        while self.running and self.transport:
            now = time.time()
            if now - last_poll > 0.25:
                self.send_immediate(b"?")
                last_poll = now

            while self.cmd_queue and not self.streaming:
                cmd = self.cmd_queue.pop(0)
                self.send_immediate((cmd + "\n").encode("utf-8"))
                self.log_sig.emit(f"> {cmd}")

            if self.streaming:
                while job_idx < len(self.job_lines):
                    next_line = self.job_lines[job_idx] + "\n"
                    if sum(sent_lengths) + len(next_line) <= rx_buffer_size:
                        self.send_immediate(next_line.encode("utf-8"))
                        sent_lengths.append(len(next_line))
                        job_idx += 1
                        self.progress_sig.emit(job_idx, len(self.job_lines))
                    else:
                        break
                if job_idx >= len(self.job_lines) and not sent_lengths:
                    self.streaming = False
                    job_idx = 0
                    self.log_sig.emit(">>> Job finished successfully!")

            try:
                incoming = self.transport.read_lines()
            except Exception as e:
                self.log_sig.emit(f"!! Connection lost: {e}")
                break

            for raw in incoming:
                clean = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if clean.startswith("<"):
                    self._parse_status(clean)
                elif clean == "ok":
                    if sent_lengths:
                        sent_lengths.pop(0)
                    if not self.streaming:
                        self.log_sig.emit("ok")
                elif clean.startswith(("error:", "ALARM:")):
                    if sent_lengths:
                        sent_lengths.pop(0)
                    self.log_sig.emit(f"!! {clean}")
                else:
                    self.log_sig.emit(clean)

            self.msleep(5)

