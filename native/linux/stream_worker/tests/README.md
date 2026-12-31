# Linux Stream Worker Tests

These Python probes test the standalone Linux `stream_worker` executable.

Run the scripts from the `native/linux/stream_worker` directory.

## Test execution

```bash
python3 tests/input_validation_probe.py
python3 tests/rtsp_auth_probe.py
python3 tests/rtsp_limit_probe.py
python3 tests/rtsp_duration_probe.py
python3 tests/rtsp_blocked_consumer_probe.py
python3 tests/rtsp_probe.py
python3 tests/rtsp_disconnect_probe.py
python3 tests/rtsp_startup_probe.py
```

Some tests require an accessible RTSP source and valid credentials.

## Test coverage

| Script | Purpose |
|---|---|
| `input_validation_probe.py` | Invalid and boundary input validation |
| `rtsp_auth_probe.py` | RTSP authentication failure |
| `rtsp_limit_probe.py` | Exact decoded frame limit |
| `rtsp_duration_probe.py` | Sustained streaming and memory monitoring |
| `rtsp_blocked_consumer_probe.py` | Shutdown while stdout consumer is blocked |
| `rtsp_probe.py` | RTSP streaming and closed consumer handling |
| `rtsp_disconnect_probe.py` | Detection of RTSP connectivity loss |
| `rtsp_startup_probe.py` | Cancellation during RTSP startup |

## Requirements

- A compiled `build/stream_worker` executable.
- Python 3.
- Network access to the RTSP source for tests requiring a real stream.
- Valid RTSP credentials for successful authentication tests.

The startup cancellation test can use an unreachable IP address.

## Validation results

The following checks have been executed successfully:

- Input validation, including malformed and out-of-range values.
- Successful RTSP authentication and streaming.
- Failed RTSP authentication without exposing the password in diagnostics.
- Exact frame-limit handling.
- Sustained streaming, including a five-minute run.
- Memory usage monitoring during sustained streaming.
- Temporary consumer backpressure.
- Shutdown while the consumer is blocked.
- Closed stdout pipe detection.
- RTSP connectivity loss detection.
- Startup cancellation through SIGTERM.

The worker was also tested after modularization and relocation
to `native/linux/stream_worker`.

## Pending tests

- Real stream exceeding the configured resolution or pixel-count limits.
- Natural finite-stream EOF and decoder flushing.

These tests are not currently automated.

## Application integration

The standalone probes validate the worker independently.
Additional application-level validation is documented in the
parent `README.md`.

The application integration does not replace these standalone tests.
