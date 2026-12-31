
#!/usr/bin/env python3

import getpass
import queue
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import quote

INITIAL_FRAMES = 30
DISCONNECT_DURATION = 20

WORKER = (
    Path(__file__).resolve().parents[1]
    / "build"
    / "stream_worker"
)


def read_exact(stream, size):
    consumed = 0

    while consumed < size:
        chunk = stream.read(min(1024 * 1024, size - consumed))

        if not chunk:
            return consumed

        consumed += len(chunk)

    return consumed


def main():
    print("\n=== ONV - Prueba de perdida de conectividad RTSP ===\n")

    ip = input("IP del NVR: ").strip()
    port = input("Puerto RTSP [554]: ").strip() or "554"
    channel = input("Canal RTSP [201]: ").strip() or "201"
    username = input("Usuario del NVR: ").strip()
    password = getpass.getpass("Contrasena del NVR: ")

    if not all((ip, port, channel, username, password)):
        print("ERROR: Faltan datos de conexion.")
        return 1

    if not port.isdigit() or not channel.isdigit():
        print("ERROR: Puerto y canal deben ser numericos.")
        return 1

    if not WORKER.is_file():
        print(f"ERROR: No se encuentra el worker: {WORKER}")
        return 1

    safe_user = quote(username, safe="")
    safe_password = quote(password, safe="")

    rtsp_url = (
        f"rtsp://{safe_user}:{safe_password}@{ip}:{port}"
        f"/Streaming/Channels/{channel}"
    )

    process = None
    diagnostic_thread = None
    reader_thread = None

    diagnostics = []
    diagnostic_queue = queue.Queue()

    frames_received = 0
    partial_frame_bytes = 0
    stream_ended = threading.Event()
    reader_error = []

    def read_diagnostics():
        for raw_line in iter(process.stderr.readline, b""):
            line = raw_line.decode(
                "utf-8",
                errors="replace"
            ).rstrip()

            diagnostics.append(line)
            diagnostic_queue.put(line)

        diagnostic_queue.put(None)

    try:
        process = subprocess.Popen(
            [str(WORKER)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )

        diagnostic_thread = threading.Thread(
            target=read_diagnostics,
            daemon=True,
        )
        diagnostic_thread.start()

        process.stdin.write(
            f"{rtsp_url}\n0\n".encode("utf-8")
        )
        process.stdin.close()

        print("\nEsperando inicializacion del stream...")

        frame_size = None

        while frame_size is None:
            try:
                line = diagnostic_queue.get(timeout=15)
            except queue.Empty:
                print("ERROR: Tiempo agotado esperando FRAME_SIZE.")
                break

            if line is None:
                break

            print(line)

            parts = line.split()

            if len(parts) == 3 and parts[0] == "FRAME_SIZE":
                width = int(parts[1])
                height = int(parts[2])
                frame_size = width * height * 3

        if frame_size is None:
            return_code = process.wait(timeout=10)
            print(f"El worker no inicio correctamente. Codigo: {return_code}")
            return 1

        print(
            f"\nResolucion: {width} x {height}"
            f"\nBytes por frame: {frame_size:,}"
        )

        def consume_stream():
            nonlocal frames_received, partial_frame_bytes

            try:
                while True:
                    consumed = read_exact(
                        process.stdout,
                        frame_size
                    )

                    if consumed == frame_size:
                        frames_received += 1

                        if frames_received % 30 == 0:
                            print(
                                f"Frames recibidos: {frames_received}"
                            )
                    else:
                        partial_frame_bytes = consumed
                        break

            except (OSError, ValueError) as error:
                reader_error.append(str(error))

            finally:
                stream_ended.set()

        reader_thread = threading.Thread(
            target=consume_stream,
            daemon=True,
        )
        reader_thread.start()

        print("\nRecibiendo frames normalmente...")

        deadline = time.monotonic() + 30

        while (
            frames_received < INITIAL_FRAMES
            and not stream_ended.is_set()
            and time.monotonic() < deadline
        ):
            time.sleep(0.2)

        if frames_received < INITIAL_FRAMES:
            print("ERROR: No se recibieron los frames iniciales.")
            return_code = process.wait(timeout=10)
            print(f"Codigo de finalizacion: {return_code}")
            return 1

        print("\n=== PREPARAR INTERRUPCION ===")
        print(
            "Desconecta ahora el cable de red del NVR "
            "(o su enlace de red)."
        )
        input("Cuando lo hayas desconectado, presiona ENTER: ")

        print(
            f"\nConexion interrumpida. "
            f"Esperando {DISCONNECT_DURATION} segundos..."
        )

        for remaining in range(DISCONNECT_DURATION, 0, -1):
            if process.poll() is not None:
                print("\nEl worker ya finalizo durante la interrupcion.")
                break

            if remaining % 5 == 0:
                print(f"Tiempo de interrupcion: {remaining} segundos")

            time.sleep(1)

        print("\n=== RESTABLECER CONECTIVIDAD ===")
        print("Reconecta ahora el cable de red del NVR.")
        input("Cuando lo hayas reconectado, presiona ENTER: ")

        print("\nEsperando la terminacion del worker...")

        forced_termination = False

        try:
            return_code = process.wait(timeout=15)

        except subprocess.TimeoutExpired:
            print(
                "ERROR: El worker no finalizo dentro del tiempo esperado."
            )

            print("Enviando SIGTERM para limpiar el proceso...")
            process.terminate()
            forced_termination = True

            try:
                return_code = process.wait(timeout=5)

            except subprocess.TimeoutExpired:
                print("SIGTERM no fue suficiente. Enviando kill().")
                process.kill()
                return_code = process.wait()
                forced_termination = True

        reader_thread.join(timeout=3)
        diagnostic_thread.join(timeout=3)

        print("\n=== DIAGNOSTICO DEL AUXILIAR ===")

        for line in diagnostics:
            print(line)

        print("\n=== RESULTADO ===")
        print(f"Frames recibidos: {frames_received}")
        print(f"Bytes de frame incompleto: {partial_frame_bytes:,}")
        print(f"Codigo de finalizacion: {return_code}")
        print(f"Stream finalizado: {'SI' if stream_ended.is_set() else 'NO'}")
        print(f"Terminacion forzada: {'SI' if forced_termination else 'NO'}")

        if reader_error:
            print(f"Error del lector: {reader_error[0]}")

        print("\n=== EVALUACION ===")

        if (
            return_code == 10
            and not forced_termination
            and stream_ended.is_set()
        ):
            print(
                "RESULTADO: Prueba superada. El worker detecto "
                "la perdida de conectividad y finalizo por si mismo."
            )
            return 0

        print(
            "RESULTADO: Prueba no superada o no concluyente. "
            "Revisar el diagnostico."
        )
        return 1

    except (BrokenPipeError, OSError, subprocess.TimeoutExpired) as error:
        print(f"\nERROR durante la prueba: {error}")
        return 1

    finally:
        if process:
            if process.poll() is None:
                process.terminate()

                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

            for pipe in (
                process.stdin,
                process.stdout,
                process.stderr,
            ):
                if pipe and not pipe.closed:
                    pipe.close()

        if reader_thread:
            reader_thread.join(timeout=2)

        if diagnostic_thread:
            diagnostic_thread.join(timeout=2)


if __name__ == "__main__":
    raise SystemExit(main())
