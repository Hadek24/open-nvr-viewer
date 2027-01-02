#!/usr/bin/env python3
"""Standalone test runner for the Windows ONV stream worker.

The RTSP URL is sent through stdin. It is never added to the worker command line.
No third-party Python packages are required.
"""

from __future__ import annotations

import argparse
import ctypes
import getpass
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote


if os.name != "nt":
    raise SystemExit("ERROR: This test runner must be executed on Windows.")

KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
PSAPI = ctypes.WinDLL("psapi", use_last_error=True)

HANDLE = ctypes.c_void_p
DWORD = ctypes.c_uint32
SIZE_T = ctypes.c_size_t

KERNEL32.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
KERNEL32.CreateEventW.restype = HANDLE
KERNEL32.SetEvent.argtypes = [HANDLE]
KERNEL32.SetEvent.restype = ctypes.c_int
KERNEL32.CloseHandle.argtypes = [HANDLE]
KERNEL32.CloseHandle.restype = ctypes.c_int
KERNEL32.OpenProcess.argtypes = [DWORD, ctypes.c_int, DWORD]
KERNEL32.OpenProcess.restype = HANDLE


class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", DWORD),
        ("PageFaultCount", DWORD),
        ("PeakWorkingSetSize", SIZE_T),
        ("WorkingSetSize", SIZE_T),
        ("QuotaPeakPagedPoolUsage", SIZE_T),
        ("QuotaPagedPoolUsage", SIZE_T),
        ("QuotaPeakNonPagedPoolUsage", SIZE_T),
        ("QuotaNonPagedPoolUsage", SIZE_T),
        ("PagefileUsage", SIZE_T),
        ("PeakPagefileUsage", SIZE_T),
        ("PrivateUsage", SIZE_T),
    ]


PSAPI.GetProcessMemoryInfo.argtypes = [HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX), DWORD]
PSAPI.GetProcessMemoryInfo.restype = ctypes.c_int

WORKER = Path(__file__).resolve().parents[1] / "build" / "stream_worker.exe"


def windows_error(message: str) -> OSError:
    return OSError(ctypes.get_last_error(), message)


def read_pipe(
    pipe,
    destination: list[bytes] | None,
    byte_counter: list[int] | None = None,
    errors: list[str] | None = None,
    on_error=None,
) -> None:
    """Drain a pipe without retaining binary video data in memory."""
    try:
        while True:
            chunk = pipe.read(65536)
            if not chunk:
                break
            if destination is not None:
                destination.append(chunk)
            if byte_counter is not None:
                byte_counter[0] += len(chunk)
    except Exception as exc:
        message = f"{type(exc).__name__}: {exc}"
        if errors is not None:
            errors.append(message)
        if on_error is not None:
            on_error()


def make_rtsp_url(args: argparse.Namespace) -> str:
    username = args.username
    password = getpass.getpass("RTSP password: ")
    userinfo = f"{quote(username, safe='')}:{quote(password, safe='')}"
    path = args.path.lstrip("/")
    return f"rtsp://{userinfo}@{args.host}:{args.port}/{path}"


def get_memory_mb(pid: int) -> tuple[float, float]:
    PROCESS_QUERY_INFORMATION = 0x0400
    PROCESS_VM_READ = 0x0010
    handle = KERNEL32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not handle:
        raise windows_error("OpenProcess failed while sampling worker memory")
    try:
        counters = PROCESS_MEMORY_COUNTERS_EX()
        counters.cb = ctypes.sizeof(counters)
        if not PSAPI.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            raise windows_error("GetProcessMemoryInfo failed")
        return counters.WorkingSetSize / (1024 * 1024), counters.PrivateUsage / (1024 * 1024)
    finally:
        KERNEL32.CloseHandle(handle)


class WorkerRun:
    def __init__(self, url: str, frame_limit: int, drain_stdout: bool):
        self.event_name = f"Local\\ONV_StreamWorker_Test_{os.getpid()}_{int(time.time())}"
        self.event = KERNEL32.CreateEventW(None, True, False, self.event_name)
        if not self.event:
            raise windows_error("Could not create the worker stop event")

        self.stdout_byte_count = [0]
        self.stderr_chunks: list[bytes] = []
        self.reader_errors: list[str] = []
        self.process: subprocess.Popen | None = None
        self.stdout_thread: threading.Thread | None = None
        self.stderr_thread: threading.Thread | None = None
        self.drain_stdout = drain_stdout

        try:
            self.process = subprocess.Popen(
                [str(WORKER), self.event_name],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            assert self.process.stdin is not None
            assert self.process.stdout is not None
            assert self.process.stderr is not None

            if drain_stdout:
                self.stdout_thread = threading.Thread(
                    target=read_pipe,
                    args=(
                        self.process.stdout, None, self.stdout_byte_count,
                        self.reader_errors, self.request_stop,
                    ),
                    daemon=True,
                )
                self.stdout_thread.start()

            self.stderr_thread = threading.Thread(
                target=read_pipe,
                args=(self.process.stderr, self.stderr_chunks, None, self.reader_errors, self.request_stop),
                daemon=True,
            )
            self.stderr_thread.start()

            self.process.stdin.write((url + "\n" + str(frame_limit) + "\n").encode("utf-8"))
            self.process.stdin.flush()
            self.process.stdin.close()
        except Exception:
            self.close()
            raise

    def request_stop(self) -> None:
        if not KERNEL32.SetEvent(self.event):
            raise windows_error("SetEvent failed")

    def wait(self, timeout: float) -> int:
        assert self.process is not None
        try:
            return self.process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            print("WARNING: Worker did not stop in time; forcing termination.")
            self.process.kill()
            return self.process.wait(timeout=10)

    def finish_readers(self) -> None:
        assert self.process is not None
        if self.process.stdout is not None and not self.drain_stdout:
            self.process.stdout.close()
        for thread in (self.stdout_thread, self.stderr_thread):
            if thread is not None:
                thread.join(timeout=5)
                if thread.is_alive():
                    self.reader_errors.append(f"{thread.name} did not finish after the worker exited")

    def diagnostics(self) -> str:
        return b"".join(self.stderr_chunks).decode("utf-8", errors="replace")

    def stdout_bytes(self) -> int:
        return self.stdout_byte_count[0]

    def close(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.kill()
            self.process.wait()
        if self.event:
            KERNEL32.CloseHandle(self.event)
            self.event = None


def print_result(run: WorkerRun, exit_code: int) -> str:
    run.finish_readers()
    diagnostics = run.diagnostics()
    print("\n========== WORKER RESULT ==========")
    print(f"Exit code: {exit_code}")
    print("\n========== WORKER DIAGNOSTICS ==========")
    print(diagnostics.rstrip() or "<no diagnostics>")
    if run.drain_stdout:
        print(f"\nBytes read from stdout: {run.stdout_bytes():,}")
    return diagnostics


def run_argument_test() -> int:
    result = subprocess.run(
        [str(WORKER)], capture_output=True, text=True, timeout=10,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    print(f"Exit code: {result.returncode}")
    print((result.stderr or result.stdout).strip())
    if result.returncode != 1 or "stop-event" not in (result.stderr + result.stdout).lower():
        print("FAIL: Unexpected argument-validation result.")
        return 1
    print("PASS: Missing stop-event argument is rejected.")
    return 0


def run_rtsp_test(args: argparse.Namespace) -> int:
    if not WORKER.is_file():
        print(f"ERROR: Worker executable not found: {WORKER}")
        return 2

    url = make_rtsp_url(args)
    frame_limit = args.frames if args.mode == "frames" else 0
    drain = args.mode not in ("blocked", "broken-pipe")
    run = WorkerRun(url, frame_limit, drain)
    url = "<redacted>"

    try:
        if args.mode == "frames":
            print(f"Waiting for the worker to decode {args.frames} frames...")
            exit_code = run.wait(args.timeout)
        elif args.mode == "blocked":
            print(f"Worker running without an output consumer for {args.duration} seconds...")
            time.sleep(args.duration)
            print("Requesting shutdown while stdout is blocked...")
            run.request_stop()
            exit_code = run.wait(args.timeout)
        elif args.mode == "broken-pipe":
            print(f"Worker running before stdout is closed ({args.duration} seconds)...")
            time.sleep(args.duration)
            print("Closing the stdout reader to simulate a disconnected consumer...")
            assert run.process is not None and run.process.stdout is not None
            run.process.stdout.close()
            exit_code = run.wait(args.timeout)
        elif args.mode in ("stream", "memory"):
            print(f"Streaming for {args.duration} seconds...")
            if args.mode == "memory":
                print(f"Memory sampling interval: {args.interval} seconds")
            start = time.monotonic()
            samples: list[tuple[int, float, float]] = []
            while True:
                elapsed = int(time.monotonic() - start)
                if elapsed >= args.duration:
                    break
                if run.process is not None and run.process.poll() is not None:
                    print("WARNING: Worker exited before the requested duration.")
                    break
                wait_for = min(args.interval if args.mode == "memory" else 1, args.duration - elapsed)
                time.sleep(wait_for)
                if args.mode == "memory" and run.process is not None and run.process.poll() is None:
                    ws, private = get_memory_mb(run.process.pid)
                    actual_elapsed = int(time.monotonic() - start)
                    samples.append((actual_elapsed, ws, private))
                    print(f"t={actual_elapsed:>4}s  WorkingSet={ws:>7.1f} MB  Private={private:>7.1f} MB")

            print("Requesting graceful shutdown...")
            if run.process is not None and run.process.poll() is None:
                run.request_stop()
            exit_code = run.wait(args.timeout)
            if samples:
                print("\n========== MEMORY SUMMARY ==========")
                print(f"First Working Set: {samples[0][1]:.1f} MB")
                print(f"Maximum Working Set: {max(s[1] for s in samples):.1f} MB")
                print(f"Last Working Set: {samples[-1][1]:.1f} MB")
                print(f"First Private Memory: {samples[0][2]:.1f} MB")
                print(f"Maximum Private Memory: {max(s[2] for s in samples):.1f} MB")
                print(f"Last Private Memory: {samples[-1][2]:.1f} MB")
        else:
            raise ValueError(f"Unsupported mode: {args.mode}")

        diagnostics = print_result(run, exit_code)
        if run.reader_errors:
            print("\n========== PIPE READER ERRORS ==========")
            for error in run.reader_errors:
                print(error)
            print("FAIL: A pipe reader failed or did not finish.")
            return 1
        if args.mode == "broken-pipe":
            if exit_code != 16 or "stdout consumer closed the pipe" not in diagnostics.lower():
                print("FAIL: Worker did not report the expected broken-stdout-pipe error.")
                return 1
            print("PASS: Closed stdout pipe is detected and reported.")
            return 0
        if exit_code != 0:
            print("FAIL: Worker returned a non-zero exit code.")
            return 1
        if args.mode in ("stream", "blocked", "memory") and "STOP_REQUESTED" not in diagnostics:
            print("FAIL: STOP_REQUESTED was not found in worker diagnostics.")
            return 1
        if args.mode == "frames" and f"DECODED_FRAMES {args.frames}" not in diagnostics:
            print("FAIL: Expected decoded-frame count was not found.")
            return 1
        print("PASS: Test completed with the expected result.")
        return 0
    finally:
        run.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run standalone Windows stream-worker tests.")
    parser.add_argument("--mode", choices=("args", "frames", "stream", "blocked", "broken-pipe", "memory"), required=True)
    parser.add_argument("--host", default="192.168.100.15")
    parser.add_argument("--port", type=int, default=554)
    parser.add_argument("--username", default="admin")
    parser.add_argument("--path", default="Streaming/Channels/201")
    parser.add_argument("--frames", type=int, default=30)
    parser.add_argument("--duration", type=int, default=None)
    parser.add_argument("--interval", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()

    if args.mode == "args":
        return args
    if args.duration is None:
        args.duration = 10 if args.mode in ("blocked", "broken-pipe") else (900 if args.mode == "memory" else 60)
    if args.frames < 1 or args.frames > 300:
        parser.error("--frames must be between 1 and 300")
    if args.duration < 1 or args.interval < 1 or args.timeout < 1:
        parser.error("duration, interval, and timeout must be positive")
    return args


if __name__ == "__main__":
    try:
        options = parse_args()
        exit_code = run_argument_test() if options.mode == "args" else run_rtsp_test(options)
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
        exit_code = 130
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        exit_code = 1
    raise SystemExit(exit_code)
