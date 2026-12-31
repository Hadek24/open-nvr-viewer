from getpass import getpass
from pathlib import Path
from urllib.parse import quote
import os
import queue
import subprocess
import threading
import time

STARTUP_MESSAGE = "Opening RTSP connection..."
STARTUP_TIMEOUT = 10
CANCEL_DELAY = 0.25
TERMINATION_TIMEOUT = 5


def main():
    worker = (
        Path(__file__).resolve().parents[1]
        / "build"
        / "stream_worker"
    )

    if not worker.is_file():
        print("No se encuentra el ejecutable stream_worker.")
        return

    print("\n=== ONV - Prueba de interrupcion durante el arranque RTSP ===\n")
    print("IMPORTANTE: el NVR debe estar temporalmente desconectado de la red.")
    print("Desconecta el cable de red del NVR antes de continuar.\n")

    host = input("IP del NVR: ").strip()
    port = input("Puerto RTSP [554]: ").strip() or "554"
    channel = input("Canal RTSP [201]: ").strip() or "201"
    username = input("Usuario del NVR: ").strip()
    password = getpass("Contrasena del NVR: ")

    if not host or not username or not password:
        print("\nFaltan datos de conexion.")
        return

    if not port.isdigit() or not channel.isdigit():
        print("\nEl puerto y el canal deben ser numericos.")
        return

    safe_username = quote(username, safe="")
    safe_password = quote(password, safe="")

    rtsp_url = (
        f"rtsp://{safe_username}:{safe_password}"
        f"@{host}:{port}/Streaming/channels/{channel}"
    )

    # Cero significa que el auxiliar no tiene limite de frames.
    input_data = f"{rtsp_url}\n0\n".encode("utf-8")

    process = None
    diagnostics = []
    diagnostic_queue = queue.Queue()
    reader_thread = None
    signal_sent = False
    forced_kill = False
    startup_seen = False
    return_code = None

    def read_diagnostics():
        try:
            for line in process.stderr:
                decoded = line.decode(
                    "utf-8",
                    errors="replace"
                ).rstrip()

                diagnostics.append(decoded)
                diagnostic_queue.put(decoded)
        finally:
            diagnostic_queue.put(None)

    try:
        print("\nIniciando el auxiliar...")
        print("Esperando que informe el comienzo de la conexion RTSP...\n")

        process = subprocess.Popen(
            [str(worker)],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE
        )

        reader_thread = threading.Thread(
            target=read_diagnostics,
            daemon=True
        )
        reader_thread.start()

        process.stdin.write(input_data)
        process.stdin.close()

        deadline = time.monotonic() + STARTUP_TIMEOUT

        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()

            try:
                line = diagnostic_queue.get(timeout=max(0.05, remaining))
            except queue.Empty:
                break

            if line is None:
                break

            if STARTUP_MESSAGE in line:
                startup_seen = True
                print(f"Diagnostico recibido: {line}")
                break

        if startup_seen and process.poll() is None:
            print(
                f"\nEsperando {CANCEL_DELAY:.2f} segundos "
                "para que el auxiliar entre en la apertura RTSP..."
            )
            time.sleep(CANCEL_DELAY)

            if process.poll() is None:
                print("\n[CONTROL] Enviando SIGTERM al auxiliar...")
                process.terminate()
                signal_sent = True
            else:
                print(
                    "\n[CONTROL] El auxiliar termino antes de recibir SIGTERM."
                )

        elif process.poll() is None:
            print(
                "\n[CONTROL] No se recibio el mensaje de inicio RTSP "
                "dentro del tiempo esperado. Enviando SIGTERM por seguridad."
            )
            process.terminate()
            signal_sent = True

        try:
            return_code = process.wait(timeout=TERMINATION_TIMEOUT)

        except subprocess.TimeoutExpired:
            print(
                "\n[CONTROL] El auxiliar no respondio dentro de "
                f"{TERMINATION_TIMEOUT} segundos. Aplicando kill()."
            )
            process.kill()
            forced_kill = True
            return_code = process.wait()

        if reader_thread:
            reader_thread.join(timeout=2)

        print("\n=== DIAGNOSTICO DEL AUXILIAR ===")
        for line in diagnostics:
            print(line)

        print("\n=== RESULTADO ===")
        print(f"PID del auxiliar: {process.pid}")
        print(f"Se detecto el inicio de conexion RTSP: {'SI' if startup_seen else 'NO'}")
        print(f"Se envio SIGTERM: {'SI' if signal_sent else 'NO'}")
        print(f"Se necesito kill(): {'SI' if forced_kill else 'NO'}")
        print(f"Codigo de finalizacion: {return_code}")
        print(f"Proceso finalizado: {'SI' if process.poll() is not None else 'NO'}")
        print(
            "PID sigue presente en /proc: "
            f"{'SI' if os.path.exists(f'/proc/{process.pid}') else 'NO'}"
        )

        print("\n=== EVALUACION ===")

        if startup_seen and signal_sent and not forced_kill and process.poll() is not None:
            print(
                "RESULTADO: El auxiliar respondio a la cancelacion "
                "durante el intento de conexion y termino sin kill()."
            )
        elif forced_kill:
            print(
                "RESULTADO: El auxiliar no respondio a SIGTERM; "
                "fue necesaria la terminacion forzada."
            )
        elif not startup_seen:
            print(
                "RESULTADO: No se pudo confirmar que la prueba haya "
                "alcanzado la etapa de conexion RTSP."
            )
        else:
            print(
                "RESULTADO: La prueba termino, pero no se cumplieron "
                "todos los criterios esperados."
            )

    except (BrokenPipeError, OSError) as error:
        print(f"\nError durante la comunicacion con el auxiliar: {error}")

    finally:
        if process:
            if process.poll() is None:
                process.kill()
                process.wait()

            if process.stdin and not process.stdin.closed:
                process.stdin.close()

            if process.stderr and not process.stderr.closed:
                process.stderr.close()

        if reader_thread:
            reader_thread.join(timeout=2)

        # Referencias sensibles: reducir su permanencia en el script.
        password = None
        rtsp_url = None
        input_data = None


if __name__ == "__main__":
    main()
