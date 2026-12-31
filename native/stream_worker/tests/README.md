
# Stream Worker Tests

These Python probes test the standalone `stream_worker` executable.

Run the scripts from the `native/stream_worker` directory:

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

## Pending tests

- Real stream exceeding the configured resolution or pixel-count limits.
- Natural finite-stream EOF and decoder flushing.

These tests are not currently automated.

