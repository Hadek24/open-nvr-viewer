import ctypes
import os
import queue
import re
import select
import subprocess
import threading
import uuid
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QImage


class FFmpegThread(QThread):
    frame_ready = pyqtSignal(QImage)
    stream_ready = pyqtSignal()
    stream_error = pyqtSignal()

    def __init__(self, url, width, height):
        super().__init__()

        self.url = url
        self.width = width
        self.height = height

        self.process = None
        self.running = True

        self._stderr_queue = queue.Queue()
        self._stderr_thread = None

        self._kernel32 = None
        self._stop_event_handle = None
        self._windows_event_lock = threading.Lock()

    def run(self):
        try:
            if os.name == "nt":
                self._run_windows_worker()
            elif os.name == "posix":
                self._run_linux_worker()
            else:
                raise RuntimeError("Unsupported operating system.")

        except Exception as exc:
            if self.running:
                print(
                    f"Error en FFmpegThread: "
                    f"{type(exc).__name__}: {exc}"
                )
                self.stream_error.emit()

        finally:
            self._cleanup_process()

    # ---------------------------------------------------------
    # Worker paths
    # ---------------------------------------------------------

    def _get_linux_worker_path(self):
        project_root = Path(__file__).resolve().parents[2]

        return (
            project_root
            / "native"
            / "linux"
            / "stream_worker"
            / "build"
            / "stream_worker"
        )

    def _get_windows_worker_path(self):
        project_root = Path(__file__).resolve().parents[2]

        return (
            project_root
            / "native"
            / "windows"
            / "stream_worker"
            / "build"
            / "stream_worker.exe"
        )

    # ---------------------------------------------------------
    # Linux native worker
    # ---------------------------------------------------------

    def _run_linux_worker(self):
        worker_path = self._get_linux_worker_path()

        if not worker_path.is_file():
            raise FileNotFoundError(
                f"Linux stream worker not found: {worker_path}"
            )

        if not os.access(worker_path, os.X_OK):
            raise PermissionError(
                "Linux stream worker is not executable."
            )

        self.process = subprocess.Popen(
            [str(worker_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0
        )

        self._start_stderr_reader()

        try:
            self.process.stdin.write(
                f"{self.url}\n0\n".encode("utf-8")
            )
            self.process.stdin.flush()
        finally:
            self.process.stdin.close()

        frame_size = self._wait_for_frame_size()

        if frame_size is None:
            self._finish_worker()
            return

        width, height = frame_size
        frame_bytes = width * height * 3

        first_frame = True

        while self.running:
            data = self._read_exactly(frame_bytes)

            if data is None:
                break

            image = QImage(
                data,
                width,
                height,
                width * 3,
                QImage.Format.Format_RGB888
            ).copy()

            if first_frame:
                self.stream_ready.emit()
                first_frame = False

            self.frame_ready.emit(image)

        self._finish_worker()

    # ---------------------------------------------------------
    # Windows native worker
    # ---------------------------------------------------------

    def _create_windows_stop_event(self):
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        kernel32.CreateEventA.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_char_p
        ]
        kernel32.CreateEventA.restype = ctypes.c_void_p

        kernel32.SetEvent.argtypes = [ctypes.c_void_p]
        kernel32.SetEvent.restype = ctypes.c_int

        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_int

        event_name = (
            f"Local\\ONV_StreamWorker_{os.getpid()}_{uuid.uuid4().hex}"
        )
        event_handle = kernel32.CreateEventA(
            None,
            True,
            False,
            event_name.encode("ascii")
        )

        if not event_handle:
            raise ctypes.WinError(ctypes.get_last_error())

        with self._windows_event_lock:
            self._kernel32 = kernel32
            self._stop_event_handle = event_handle

        return event_name

    def _signal_windows_stop(self):
        with self._windows_event_lock:
            if self._kernel32 and self._stop_event_handle:
                self._kernel32.SetEvent(self._stop_event_handle)

    def _close_windows_stop_event(self):
        with self._windows_event_lock:
            if self._kernel32 and self._stop_event_handle:
                self._kernel32.CloseHandle(self._stop_event_handle)
                self._stop_event_handle = None

    def _run_windows_worker(self):
        worker_path = self._get_windows_worker_path()

        if not worker_path.is_file():
            raise FileNotFoundError(
                f"Windows stream worker not found: {worker_path}"
            )

        if not self.running:
            return

        event_name = self._create_windows_stop_event()

        self.process = subprocess.Popen(
            [str(worker_path), event_name],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0
        )

        self._start_stderr_reader()

        try:
            self.process.stdin.write(
                f"{self.url}\n0\n".encode("utf-8")
            )
            self.process.stdin.flush()
        finally:
            self.process.stdin.close()

        frame_size = self._wait_for_frame_size()

        if frame_size is None:
            self._finish_worker()
            return

        width, height = frame_size
        frame_bytes = width * height * 3

        first_frame = True

        while self.running:
            data = self._read_exactly(frame_bytes)

            if data is None:
                break

            image = QImage(
                data,
                width,
                height,
                width * 3,
                QImage.Format.Format_RGB888
            ).copy()

            if first_frame:
                self.stream_ready.emit()
                first_frame = False

            self.frame_ready.emit(image)

        self._finish_worker()

    # ---------------------------------------------------------
    # Worker communication
    # ---------------------------------------------------------

    def _start_stderr_reader(self):
        def read_stderr():
            try:
                for raw_line in iter(
                    self.process.stderr.readline, b""
                ):
                    line = raw_line.decode(
                        "utf-8", errors="replace"
                    ).strip()

                    self._stderr_queue.put(line)

            finally:
                self._stderr_queue.put(None)

        self._stderr_thread = threading.Thread(
            target=read_stderr,
            name="StreamWorkerStderr",
            daemon=True
        )

        self._stderr_thread.start()

    def _wait_for_frame_size(self):
        pattern = re.compile(r"^FRAME_SIZE\s+(\d+)\s+(\d+)$")

        while self.running:
            try:
                line = self._stderr_queue.get(timeout=0.1)
            except queue.Empty:
                if self.process.poll() is not None:
                    break
                continue

            if line is None:
                break

            match = pattern.match(line)

            if match:
                width = int(match.group(1))
                height = int(match.group(2))

                if width <= 0 or height <= 0:
                    raise RuntimeError(
                        "Worker reported invalid frame dimensions."
                    )

                return width, height

        return None

    def _read_exactly(self, size):
        data = bytearray()

        while len(data) < size and self.running:
            if not self.process or not self.process.stdout:
                break

            if os.name == "posix":
                try:
                    readable, _, _ = select.select(
                        [self.process.stdout],
                        [],
                        [],
                        0.1
                    )
                except (OSError, ValueError):
                    break

                if not readable:
                    continue

            chunk = self.process.stdout.read(size - len(data))

            if not chunk:
                break

            data.extend(chunk)

        if len(data) == size:
            return bytes(data)

        return None

    # ---------------------------------------------------------
    # Process lifecycle and diagnostics
    # --------------------------------------------------------- 

    def _finish_worker(self):
        if not self.process:
            return

        if self.process.poll() is None:
            try:
                self.process.wait(timeout=3)

            except subprocess.TimeoutExpired:
                if os.name == "nt":
                    self._signal_windows_stop()
                else:
                    self.process.terminate()

                try:
                    self.process.wait(timeout=2)

                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()

        if self._stderr_thread:
            self._stderr_thread.join(timeout=2)

        self._report_worker_exit()

    def _report_worker_exit(self):
        if not self.process:
            return

        messages = []

        while True:
            try:
                line = self._stderr_queue.get_nowait()
            except queue.Empty:
                break

            if line is None:
                continue

            # Never expose the RTSP URL in diagnostic output.
            line = line.replace(self.url, "[RTSP URL REDACTED]")

            if line.startswith("ERROR:"):
                messages.append(line)

        return_code = self.process.poll()

        if messages:
            for message in messages:
                print(f"Stream worker: {message}")

        if self.running:
            print(
                "Stream worker terminó con código "
                f"{return_code}: "
                f"{'; '.join(messages) if messages else 'sin mensaje de error'}"
            )
            self.stream_error.emit()

    def _cleanup_process(self):
        if self.process:
            if self.process.poll() is None:
                if os.name == "nt":
                    self._signal_windows_stop()

                    try:
                        self.process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait()
                else:
                    self.process.kill()
                    self.process.wait()

            for pipe in (
                self.process.stdin,
                self.process.stdout,
                self.process.stderr
            ):
                if pipe and not pipe.closed:
                    pipe.close()

            self.process = None

        self._close_windows_stop_event()

    def stop(self):
        self.running = False

        process = self.process

        if process and process.poll() is None:
            if os.name == "nt":
                self._signal_windows_stop()
            else:
                try:
                    process.terminate()
                except OSError:
                    pass
