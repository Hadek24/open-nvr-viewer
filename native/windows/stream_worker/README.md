# ONV Stream Worker - Windows

This directory contains the standalone Windows implementation of the ONV stream worker.

## Requirements

- Windows 10 or newer.
- MSYS2 UCRT64 toolchain.
- CMake and pkg-config from the UCRT64 environment.
- FFmpeg development libraries available through pkg-config.

## Build

Run these commands from the MSYS2 UCRT64 terminal, from this directory:

```bash
cmake -S . -B build -G Ninja
cmake --build build
```

The executable is `build/stream_worker.exe`.

## Process protocol

The worker requires one command-line argument: the name of an already-created Windows event used only for graceful cancellation. The event name contains no RTSP credentials.

The RTSP URL and frame limit remain on standard input, each on its own line:

1. RTSP URL
2. Frame limit (`0` means unlimited; otherwise 1-300)

The parent process must keep the event handle open while the worker runs. To request a graceful stop, the parent calls `SetEvent` on that event. The worker sets its atomic stop flag, interrupts FFmpeg through its interrupt callback, and repeatedly requests cancellation of a pending synchronous stdout write until the worker exits that operation.

Standard output contains only RGB24 frame bytes. Diagnostics and the `FRAME_SIZE`, `DECODED_FRAMES`, and `STOP_REQUESTED` records are written to standard error. The current `DECODED_FRAMES` counter is incremented after a complete frame has been written to stdout; it therefore represents fully delivered frames, not every frame decoded internally.

## Validation status

The standalone worker has been built with MSYS2 UCRT64 and tested against the target NVR on Windows.

Validated scenarios:

- Startup and graceful cancellation during RTSP connection establishment.
- Authentication and decoding of the target 2560x1440 RTSP stream.
- Fixed 30-frame output.
- Continuous streaming with graceful event-based shutdown.
- Shutdown while the stdout pipe is connected but its consumer is not reading.
- Detection and reporting of a closed stdout consumer (exit code 16).
- 15-minute continuous streaming with stable working-set and private-memory measurements.

The Python/PyQt application integration is a separate step and must be tested independently.
