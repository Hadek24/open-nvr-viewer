# ONV Linux Stream Worker

## Purpose

`stream_worker` is a standalone RTSP decoding process designed to be
launched and supervised by the Open NVR Viewer Python application.

It uses FFmpeg libraries to decode video and writes raw RGB24 frames
to standard output.

The worker is responsible for:
- RTSP connection and stream decoding.
- RGB24 frame conversion.
- Frame delivery through standard output.
- Reporting status and errors through standard error.
- Handling shutdown requests.

The worker does not implement camera reconnection, GUI behavior,
scheduling, or application-level camera lifecycle management.
Those responsibilities remain in the Python application.

## Project layout

```text
include/stream_worker/  Module interfaces
src/main.cpp            Process entry point, signals and input validation
src/input.cpp           Bounded standard-input reader
src/frame_writer.cpp    Frame validation, RGB conversion and stdout delivery
src/rtsp_worker.cpp     FFmpeg initialization, RTSP session and cleanup
tests/                  Independent Python test probes
```

## Dependencies

- C++17 compiler
- CMake 3.16 or newer
- pkg-config
- FFmpeg development libraries:
  - libavformat
  - libavcodec
  - libavutil
  - libswscale

The current implementation uses POSIX APIs and is intended for Linux.
Windows requires a separate platform-specific implementation.

## Build (Linux)

Run from the `native/linux/stream_worker` directory:

```bash
cmake -S . -B build
cmake --build build
```

The executable is created at:

```text
build/stream_worker
```

## Input protocol

The process reads two lines from standard input:

1. RTSP URL (maximum 4096 bytes).
2. Frame limit (maximum 16 characters; decimal integer from 0 to 300).

A frame limit of `0` means continuous streaming.

Credentials must be included in the RTSP URL sent through standard input.
They must never be placed in the worker's command-line arguments.

## Output protocol

- Standard output: consecutive raw RGB24 frames, without headers or separators.
- Standard error: human-readable diagnostics and status records.

Status records:

- `FRAME_SIZE width height`: dimensions of the first decoded frame.
- `DECODED_FRAMES count`: number of complete frames delivered.
- `STOP_REQUESTED`: shutdown was requested through SIGTERM or SIGINT.

Each frame contains:

`width * height * 3` bytes.

The consumer must obtain the dimensions from `FRAME_SIZE` before
interpreting the binary frame stream.

Standard output is non-blocking and uses `poll()` so the worker can
observe shutdown requests while the consumer is not reading.

## Exit codes

| Code | Meaning |
|---:|---|
| 0 | Normal stop, frame limit reached, or clean end of stream |
| 1 | Invalid or missing standard-input parameters |
| 2 | RTSP context allocation or RTSP open failure |
| 3 | Stream inspection failure |
| 4 | No video stream found |
| 5 | No decoder found |
| 6 | Decoder context allocation failure |
| 7 | Decoder parameter setup failure |
| 8 | Decoder initialization failure |
| 9 | Packet/frame allocation failure |
| 10 | Packet read failure |
| 11 | Packet submission/decoder progress failure |
| 12 | Frame decoding failure |
| 13 | Unsupported frame dimensions or resolution change |
| 14 | RGB converter or frame buffer allocation failure |
| 15 | Incomplete RGB conversion |
| 16 | Standard-output delivery failure or closed consumer |
| 17 | Could not configure non-blocking standard output |
| 18 | FFmpeg network initialization failure |
| 19 | Decoder flush failure |

## Current constraints

- RTSP transport is forced to TCP.
- The RTSP timeout option is set to 10 seconds.
- Maximum frame dimensions are 8192 x 4320.
- Maximum pixel count is 8192 * 4320.
- Resolution changes during a session are rejected.
- The worker exits when RTSP packet reading fails.
- Reconnection is the caller's responsibility.
- RGB frames are written as a byte stream.
- No frame metadata is embedded in standard output.

## Security notes

Passing the RTSP URL through standard input avoids exposing credentials
in the process argument list.

This does not encrypt the URL in memory or protect it from root,
privileged process inspection, or debugging tools.

FFmpeg logging is suppressed. Application diagnostics must never print
the RTSP URL or password.

## Standalone validation status

The modular implementation has been compiled and regression-tested.

Completed checks include:

- Input validation and boundary values.
- Successful RTSP authentication.
- Unsuccessful RTSP authentication.
- Exact frame-limit handling.
- Continuous streaming.
- Sustained streaming and memory usage monitoring.
- Consumer backpressure.
- Shutdown with a blocked consumer.
- Detection of a closed stdout pipe.
- RTSP connectivity loss.
- Startup cancellation through SIGTERM.

Pending standalone validation:

- A real stream exceeding the configured resolution or pixel-count limits.
- A natural finite-stream EOF test exercising decoder flushing.

The EOF test remains pending because the available NVR provides
a continuously streaming source.

See `tests/README.md` for the test scripts and execution instructions.

## Open NVR Viewer integration status

The Linux worker has been integrated into the Python/PyQt6 application.

The existing `FFmpegThread` interface and its public signals are retained.
On Linux, the thread launches the native worker instead of launching
the FFmpeg command-line executable.

The RTSP URL is delivered to the worker through standard input.
The worker executable is launched without credentials in its arguments.

The Python application remains responsible for:
- Camera lifecycle management.
- Reconnection scheduling.
- GUI updates and frame display.
- Process supervision.

The Windows implementation is not yet available. Windows currently
uses the previous FFmpeg CLI path as a temporary fallback.

### Application validation

The following integration checks have been completed on Linux:

- ONV starts successfully and restores its saved state.
- Three simultaneous camera streams.
- Individual camera stop without interrupting other streams.
- Normal application shutdown and restart.
- RTSP connectivity loss detection.
- Automatic recovery after connectivity is restored.
- Sustained three-camera operation for approximately 30 minutes.
- Worker processes disappear when ONV is closed.
- RTSP credentials are not visible in the worker or Python process arguments.

### Observations

The following observations have been recorded and are not currently
classified as confirmed defects:

- Occasional short playback stutters or jumps.
- A small playback time offset compared with the previous application
  installation.
- A brief `Connected` indicator fluctuation after RTSP connectivity loss,
  potentially related to buffered frames.
- Increased CPU usage while decoding three HEVC 2560 x 1440 streams
  inside a virtual machine with two CPU cores.

The playback and CPU observations require further comparison on physical
hardware before deciding whether application changes are necessary.

A resource comparison between the VM with ONV closed and ONV running
has also been captured for future reference.

## Remaining work

- Review Python process supervision, blocking reads and shutdown handling.
- Implement and independently validate the Windows worker.
- Integrate platform-specific worker selection into Python.
- Validate the complete application on Windows.
- Revisit performance observations on physical hardware.

The Linux worker is considered functionally validated for the current
integration, subject to the pending edge-case checks and Python lifecycle
review described above.
