
#!/usr/bin/env python3

import getpass
import queue
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path

WORKER = Path(__file__).resolve().parents[1] / "build" / "stream_worker"

FRAMES_TO_CONSUME = 5
PAUSE_SECONDS = 15
STOP_TIMEOUT = 10


def read_diagnostics(pipe, lines):
    for raw_line in iter(pipe.readline, b""):
        line = raw_line.decode("utf-8", errors="replace").rstrip()
        print(line, flush=True)
        lines.put(line)


def read_exact(pipe, size):
    data = bytearray()

    while len(data) < size:
        chunk = pipe.read(size - len(data))

        if not chunk:
            raise RuntimeError(
                f"El worker cerro stdout antes de completar un frame "
                f"({len(data)} de {size} bytes)."
            )

        data.extend(chunk)

    return len(data)


def main():
    print("\n=== ONV - Prueba de consumidor bloqueado + SIGTERM ===\n")

    if not WORKER.is_file():
        print(f"ERROR: No se encontro el worker: {WORKER}")
        return 1

    ip = input("IP del NVR: ").strip()
    port = input("Puerto RTSP [554]: ").strip() or "554"
    channel = input("Canal RTSP [201]: ").strip() or "201"
    username = input("Usuario del NVR: ").strip()
    password = getpass.getpass("Contrasena del NVR: ")

    if not all((ip, port, channel, username, password)):
        print("ERROR: Todos los datos son obligatorios.")
        return 1

    encoded_user = urllib.parse.quote(username, safe="")
    encoded_password = urllib.parse.quote(password, safe="")

    rtsp_url = (
        f"rtsp://{encoded_user}:{encoded_password}@{ip}:{port}"
        f"/Streaming/channels/{channel}"
    )

    process = subprocess.Popen(
        [str(WORKER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )

    diagnostic_lines = queue.Queue()

    diagnostic_thread = threading.Thread(
        target=read_diagnostics,
        args=(process.stderr, diagnostic_lines),
        daemon=True,
    )

    diagnostic_thread.start()

    try:
        process.stdin.write(f"{rtsp_url}\n0\n".encode("utf-8"))
        process.stdin.flush()
        process.stdin.close()

        frame_size = None
        deadline = time.monotonic() + 20

        while time.monotonic() < deadline:
            try:
                line = diagnostic_lines.get(timeout=0.5)
            except queue.Empty:
                if process.poll() is not None:
                    break
                continue

            if line.startswith("FRAME_SIZE "):
                parts = line.split()

                if len(parts) == 3:
                    width = int(parts[1])
                    height = int(parts[2])
                    frame_size = width * height * 3

                break

        if frame_size is None:
            raise RuntimeError(
                "No se recibio FRAME_SIZE. Revisar los diagnosticos anteriores."
            )

        print(
            f"\nResolucion: {width} x {height} "
            f"({frame_size:,} bytes por frame)."
        )

        print(
            f"Consumiremos {FRAMES_TO_CONSUME} frames "
            "y luego dejaremos de leer."
        )

        for number in range(1, FRAMES_TO_CONSUME + 1):
            read_exact(process.stdout, frame_size)
            print(f"Frames consumidos: {number}", flush=True)

        print(
            f"\nDejando de leer stdout durante {PAUSE_SECONDS} segundos. "
            "El pipe deberia llenarse."
        )

        time.sleep(PAUSE_SECONDS)

        if process.poll() is not None:
            raise RuntimeError(
                "El worker termino inesperadamente durante la pausa "
                f"(codigo {process.returncode})."
            )

        print("\nPipe bajo presion. Enviando SIGTERM al worker...")

        process.terminate()

        try:
            return_code = process.wait(timeout=STOP_TIMEOUT)

        except subprocess.TimeoutExpired:
            print(
                "ERROR: El worker no respondio a SIGTERM dentro del plazo."
            )

            process.kill()
            return_code = process.wait(timeout=5)

            print(f"Se tuvo que utilizar kill. Codigo final: {return_code}")
            return 1

        diagnostic_thread.join(timeout=2)
        process.stdout.close()

        all_diagnostics = []

        while not diagnostic_lines.empty():
            all_diagnostics.append(diagnostic_lines.get_nowait())

        stop_requested = any(
            "STOP_REQUESTED" in line
            for line in all_diagnostics
        )

        print("\n=== RESULTADO ===")
        print(f"Frames consumidos por Python: {FRAMES_TO_CONSUME}")
        print(f"Tiempo sin consumir: {PAUSE_SECONDS} segundos")
        print(f"Codigo de finalizacion: {return_code}")

        print("\n=== EVALUACION ===")

        if return_code == 0 and stop_requested:
            print(
                "RESULTADO: Prueba superada. El worker respondio a SIGTERM "
                "aunque el consumidor habia dejado de leer stdout."
            )
            return 0

        print(
            "RESULTADO: Prueba NO superada. Revisar codigo de salida "
            "y diagnosticos."
        )

        return 1

    except Exception as exc:
        print(f"\nERROR EN LA PRUEBA: {exc}")

        if process.poll() is None:
            process.terminate()

            try:
                process.wait(timeout=STOP_TIMEOUT)

            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        return 1

    finally:
        if process.stdin and not process.stdin.closed:
            process.stdin.close()

        if process.stdout and not process.stdout.closed:
            process.stdout.close()

        if process.stderr:
            process.stderr.close()


if __name__ == "__main__":
    raise SystemExit(main())
