# Windows Stream Worker Tests

These standalone tests exercise `stream_worker.exe` on Windows. They use only the Python standard library; no `pytest` or third-party package is required.

## Requirements

- Windows 10 or newer.
- A successfully built worker at `native/windows/stream_worker/build/stream_worker.exe`.
- MSYS2 UCRT64 runtime and FFmpeg DLLs available to the process. If running from PowerShell, add the UCRT64 directory to the current session only:

  ```powershell
  $env:Path = "C:\msys64\ucrt64\bin;$env:Path"
  ```

- Network access to the test NVR for RTSP tests.

## Run from PowerShell

Change to the repository root, then run the script with the project's Python or any Python 3 installation:

```powershell
python .\native\windows\stream_worker\tests\run_worker_test.py --mode args
python .\native\windows\stream_worker\tests\run_worker_test.py --mode frames
python .\native\windows\stream_worker\tests\run_worker_test.py --mode stream
python .\native\windows\stream_worker\tests\run_worker_test.py --mode blocked
python .\native\windows\stream_worker\tests\run_worker_test.py --mode broken-pipe
python .\native\windows\stream_worker\tests\run_worker_test.py --mode memory
```

The RTSP tests prompt for the password using `getpass`. The password is URL-encoded and the complete RTSP URL is sent to the worker through stdin. It is not included in the worker command line or printed by the test runner.

Default RTSP target: `192.168.100.15:554`, user `admin`, path `Streaming/Channels/201`.

Optional target overrides:

```powershell
python .\native\windows\stream_worker\tests\run_worker_test.py --mode frames --host 192.168.100.15 --port 554 --username admin --path Streaming/Channels/201
```

## Test modes

| Mode | Purpose | Default duration |
|---|---|---:|
| `args` | Confirms that the worker rejects a missing stop-event argument. No NVR credentials required. | — |
| `frames` | Requests 30 frames and checks the worker's decoded-frame diagnostic. | Until 30 frames are decoded |
| `stream` | Streams continuously while stdout is consumed, then requests graceful shutdown. | 60 seconds |
| `blocked` | Does not consume stdout, then requests shutdown while the output pipe may be blocked. | 10 seconds |
| `broken-pipe` | Closes the parent stdout reader and checks that the worker reports a broken pipe instead of hanging. | 10 seconds |
| `memory` | Consumes stdout, samples Working Set and private memory, then requests graceful shutdown. | 900 seconds (15 minutes) |

Change the duration or memory sampling interval when needed:

```powershell
python .\native\windows\stream_worker\tests\run_worker_test.py --mode stream --duration 300
python .\native\windows\stream_worker\tests\run_worker_test.py --mode memory --duration 900 --interval 10
python .\native\windows\stream_worker\tests\run_worker_test.py --mode blocked --duration 10
python .\native\windows\stream_worker\tests\run_worker_test.py --mode broken-pipe --duration 10
```

## Expected results

- `args`: exit code `1` and an error mentioning the required Windows stop-event name.
- `frames`: exit code `0` and `DECODED_FRAMES 30`.
- `stream`, `blocked`, and `memory`: exit code `0` and `STOP_REQUESTED` after graceful shutdown.
- `broken-pipe`: exit code `16` and a diagnostic that stdout consumer closed the pipe.
- `memory`: reports periodic Working Set and private-memory samples plus first, maximum, and last values.

A test failure, pipe-reader exception, reader-thread timeout, or unexpected worker exit code is reported by the runner. A pipe-reader error also requests worker shutdown. The `broken-pipe` mode intentionally expects worker exit code `16`. The runner uses a named Windows event for shutdown. The event name is a non-secret command-line argument; RTSP credentials are sent only through stdin.

## Notes

- The `blocked` mode intentionally leaves the worker's stdout pipe unread. It should only be used as a controlled test, not as normal application behavior.
- Memory values are observations, not hard pass/fail thresholds. Compare trends and repeatability rather than expecting an exact number.
- These tests do not yet cover camera disconnect/reconnect behavior or Python/PyQt integration.
