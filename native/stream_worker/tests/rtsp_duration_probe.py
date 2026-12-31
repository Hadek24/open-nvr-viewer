#!/usr/bin/env python3

import getpass
import queue
import re
import subprocess
import threading
import time
from urllib.parse import quote
from pathlib import Path

TEST_DURATION = 300
WORKER = Path(__file__).resolve().parents[1] / "build" / "stream_worker"


def read_exact(stream, size):
    data = bytearray()
    while len(data) < size:
        chunk = stream.read(size - len(data))
        if not chunk:
            return None
        data.extend(chunk)
    return data

def read_rss(pid):
    try:
        with open(f"/proc/{pid}/status", "r", encoding="utf-8") as status:
            for line in status:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        return None

    return None

def main():
    print("\n=== ONV - Prueba de reproducción continua y detención ===\n")

    ip = input("IP del NVR: ").strip()
    port = input("Puerto RTSP [554]: ").strip() or "554"
    channel = input("Canal RTSP [201]: ").strip() or "201"
    username = input("Usuario del NVR: ").strip()
    password = getpass.getpass("Contrasena del NVR: ")

    if not all((ip, port, channel, username, password)):
        print("ERROR: Todos los datos son obligatorios.")
        return 1

    safe_user = quote(username, safe="")
    safe_password = quote(password, safe="")
    rtsp_url = (
        f"rtsp://{safe_user}:{safe_password}@{ip}:{port}"
        f"/Streaming/Channels/{channel}"
    )

    if not WORKER.is_file():
        print(f"ERROR: No se encontro el worker: {WORKER}")
        return 1

    process = subprocess.Popen(
        [str(WORKER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )

    diagnostics = queue.Queue()
    
    memory_samples = []
    memory_stop = threading.Event()


    def monitor_memory():
        while not memory_stop.is_set():
            rss = read_rss(process.pid)

            if rss is not None:
                memory_samples.append((time.monotonic(), rss))

            memory_stop.wait(5)


    memory_thread = threading.Thread(
        target=monitor_memory,
        daemon=True,
    )
    memory_thread.start()

    def read_diagnostics():
        for raw_line in iter(process.stderr.readline, b""):
            diagnostics.put(raw_line.decode("utf-8", errors="replace").rstrip())
        diagnostics.put(None)

    diagnostic_thread = threading.Thread(
        target=read_diagnostics,
        daemon=True,
    )
    diagnostic_thread.start()

    try:
        process.stdin.write(f"{rtsp_url}\n0\n".encode("utf-8"))
        process.stdin.flush()
        process.stdin.close()

        frame_size = None
        diagnostic_finished = False

        while frame_size is None and not diagnostic_finished:
            try:
                line = diagnostics.get(timeout=0.2)
            except queue.Empty:
                if process.poll() is not None:
                    break
                continue

            if line is None:
                diagnostic_finished = True
                continue

            print(line)
            match = re.fullmatch(r"FRAME_SIZE (\d+) (\d+)", line)
            if match:
                width, height = map(int, match.groups())
                frame_size = width * height * 3

        if frame_size is None:
            print("ERROR: El worker no informo el tamano de frame.")
            return_code = process.wait(timeout=5)
            print(f"Codigo de finalizacion: {return_code}")
            return 1

        print(
            f"\nReproduccion continua durante {TEST_DURATION} segundos."
            "\nAl finalizar, Python enviara SIGTERM al worker.\n"
        )

        frames = 0
        received_bytes = 0
        start = time.monotonic()
        deadline = start + TEST_DURATION
        last_report = start

        while time.monotonic() < deadline:
            frame = read_exact(process.stdout, frame_size)
            if frame is None:
                print("\nERROR: El worker cerro stdout antes de completar la prueba.")
                break

            frames += 1
            received_bytes += len(frame)

            now = time.monotonic()
            if now - last_report >= 10:
                elapsed = now - start
                print(f"Tiempo: {elapsed:.0f}s | Frames recibidos: {frames}")
                last_report = now

        elapsed = time.monotonic() - start

        if process.poll() is None:
            print("\nTiempo cumplido. Enviando SIGTERM al worker...")
            process.terminate()

        try:
            return_code = process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            print("ERROR: El worker no respondio a SIGTERM; enviando kill.")
            process.kill()
            return_code = process.wait(timeout=5)

        diagnostic_thread.join(timeout=2)
        memory_stop.set()
        memory_thread.join(timeout=2)

        remaining = []
        while True:
            try:
                line = diagnostics.get_nowait()
            except queue.Empty:
                break
            if line is not None:
                remaining.append(line)

        for line in remaining:
            print(line)

        print("\n=== RESULTADO ===")
        print(f"Duracion: {elapsed:.1f} segundos")
        print(f"Frames recibidos: {frames}")
        print(f"Bytes RGB recibidos: {received_bytes:,}")
        print(f"Codigo de finalizacion: {return_code}")

        print("\n=== MEMORIA DEL AUXILIAR ===")

        if memory_samples:
            rss_values = [sample[1] for sample in memory_samples]

            print(f"Muestras tomadas: {len(memory_samples)}")
            print(f"RSS inicial: {rss_values[0]:.2f} MiB")
            print(f"RSS final: {rss_values[-1]:.2f} MiB")
            print(f"RSS minimo: {min(rss_values):.2f} MiB")
            print(f"RSS maximo: {max(rss_values):.2f} MiB")
            print(
                f"Diferencia inicial/final: "
                f"{rss_values[-1] - rss_values[0]:+.2f} MiB"
            )

            print("\nEvolucion del RSS:")

            for timestamp, rss in memory_samples:
                elapsed_sample = timestamp - start
                print(f"Segundo {elapsed_sample:5.1f}: {rss:8.2f} MiB")
        else:
            print("No se pudieron obtener muestras de memoria.")

        print("\n=== EVALUACION ===")
        if (
            elapsed >= TEST_DURATION
            and frames > 0
            and return_code == 0
            and "STOP_REQUESTED" in remaining
        ):
            print(
                "RESULTADO: Prueba superada. El worker mantuvo el stream "
                f"durante {TEST_DURATION} segundos y finalizo correctamente al recibir SIGTERM."
            )
            return 0

        print(
            "RESULTADO: Prueba no concluyente o fallida. "
            "Revisar el diagnostico anterior."
        )
        return 1

    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        if process.stdin and not process.stdin.closed:
            process.stdin.close()
        if process.stdout:
            process.stdout.close()
        if process.stderr:
            process.stderr.close()


if __name__ == "__main__":
    raise SystemExit(main())
