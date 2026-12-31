import select
import os
import queue
import re
import subprocess
import threading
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

    def run(self):
        try:
            if os.name == "nt":
                self._run_ffmpeg_cli()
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
    # Linux native worker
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

    def _finish_worker(self):
        if not self.process:
            return

        if self.process.poll() is None:
            try:
                self.process.wait(timeout=3)

            except subprocess.TimeoutExpired:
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

    # ---------------------------------------------------------
    # Windows / temporary FFmpeg CLI implementation
    # ---------------------------------------------------------

    def _run_ffmpeg_cli(self):
        frame_size = self.width * self.height * 3

        self.process = subprocess.Popen(
            [
                "ffmpeg",
                "-rtsp_transport", "tcp",
                "-loglevel", "error",
                "-i", self.url,
                "-an",
                "-f", "rawvideo",
                "-pix_fmt", "rgb24",
                "pipe:1"
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        first_frame = True

        while self.running:
            data = self._read_exactly(frame_size)

            if not data:
                break

            image = QImage(
                data,
                self.width,
                self.height,
                self.width * 3,
                QImage.Format.Format_RGB888
            ).copy()

            if first_frame:
                self.stream_ready.emit()
                first_frame = False

            self.frame_ready.emit(image)

        if self.process:
            return_code = self.process.wait()

            if self.running:
                error = self.process.stderr.read().decode(
                    "utf-8", errors="replace"
                ).strip()

                print(
                    f"FFmpeg terminó con código {return_code}: "
                    f"{error or 'sin mensaje de error'}"
                )

                self.stream_error.emit()

    # ---------------------------------------------------------
    # Process lifecycle
    # ---------------------------------------------------------

    def _cleanup_process(self):
        if self.process:
            if self.process.poll() is None:
                self.process.kill()

            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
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

    def stop(self):
        self.running = False

        process = self.process

        if process and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass
