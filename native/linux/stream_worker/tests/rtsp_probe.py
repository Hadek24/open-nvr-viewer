from getpass import getpass
from pathlib import Path
from urllib.parse import quote
import subprocess
import threading
import queue
import time

READ_CHUNK_SIZE = 1024 * 1024
CLOSE_AFTER_FRAMES = 120


def consume_frame(stream, total_bytes):
    """
    Consume un frame completo sin acumularlo en memoria.

    Devuelve la cantidad de bytes recibidos.
    Si devuelve menos de total_bytes, hubo EOF.
    """

    consumed = 0

    while consumed < total_bytes:

        remaining = total_bytes - consumed

        chunk = stream.read(
            min(READ_CHUNK_SIZE, remaining)
        )

        if not chunk:
            break

        consumed += len(chunk)

    return consumed


def read_process_rss_kib(pid):
    """
    Obtiene el RSS del proceso desde /proc.
    El resultado se expresa en KiB.
    """

    try:
        with open(f"/proc/{pid}/status", "r") as status_file:

            for line in status_file:

                if line.startswith("VmRSS:"):
                    return int(line.split()[1])

    except (FileNotFoundError, ProcessLookupError, PermissionError):
        return None

    return None


def monitor_memory(pid, stop_event, samples):
    """
    Registra el RSS del auxiliar cada 5 segundos.
    """

    start_time = time.monotonic()

    while not stop_event.is_set():

        elapsed = time.monotonic() - start_time
        rss = read_process_rss_kib(pid)

        if rss is not None:
            samples.append((elapsed, rss))

        if stop_event.wait(5):
            break


def main():

    worker = (
        Path(__file__).resolve().parents[1]
        / "build"
        / "stream_worker"
    )

    if not worker.is_file():
        print("No se encuentra el ejecutable stream_worker.")
        return

    print("\n=== ONV - Prueba de cierre del consumidor stdout ===\n")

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
    memory_thread = None
    diagnostic_thread = None

    memory_stop = threading.Event()
    memory_samples = []

    diagnostics = []
    diagnostic_queue = queue.Queue()

    consumer_closed = False
    received_frames = 0
    received_bytes = 0
    partial_frame_bytes = 0
    return_code = None

    def read_diagnostics():

        for line in process.stderr:

            decoded = line.decode(
                "utf-8",
                errors="replace"
            ).rstrip()

            diagnostics.append(decoded)
            diagnostic_queue.put(decoded)

        diagnostic_queue.put(None)

    try:

        print(
            "\nIniciando stream. "
            f"Python cerrara stdout despues de {CLOSE_AFTER_FRAMES} frames...\n"
        )

        process = subprocess.Popen(
            [str(worker)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        memory_thread = threading.Thread(
            target=monitor_memory,
            args=(
                process.pid,
                memory_stop,
                memory_samples
            ),
            daemon=True
        )

        memory_thread.start()

        diagnostic_thread = threading.Thread(
            target=read_diagnostics,
            daemon=True
        )

        diagnostic_thread.start()

        process.stdin.write(input_data)
        process.stdin.close()

        # Esperar las dimensiones iniciales.
        frame_size = None

        while True:

            try:
                line = diagnostic_queue.get(timeout=15)
            except queue.Empty:
                print("No se recibio informacion del auxiliar.")
                break

            if line is None:
                break

            parts = line.split()

            if len(parts) == 3 and parts[0] == "FRAME_SIZE":

                frame_size = (
                    int(parts[1]),
                    int(parts[2])
                )

                break

        if frame_size is None:

            if process.poll() is None:
                process.terminate()

            try:
                return_code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                return_code = process.wait()

            diagnostic_thread.join(timeout=2)

            print("\n=== DIAGNOSTICO ===")

            for line in diagnostics:
                print(line)

            print(f"\nEl auxiliar no pudo iniciar el stream. Codigo: {return_code}")
            return

        width, height = frame_size
        bytes_per_frame = width * height * 3

        print(f"Resolucion: {width} x {height}")
        print("Stream activo. Recibiendo frames...\n")

        while True:

            consumed = consume_frame(
                process.stdout,
                bytes_per_frame
            )

            if consumed == bytes_per_frame:

                received_frames += 1
                received_bytes += consumed

                if received_frames % 30 == 0:
                    print(f"Frames recibidos: {received_frames}")

                if received_frames == CLOSE_AFTER_FRAMES:

                    print(
                        "\n=== CIERRE DEL CONSUMIDOR ==="
                    )
                    print(
                        "Python cerrara stdout de forma deliberada."
                    )
                    print(
                        "El worker ya no tendra un consumidor "
                        "para los frames."
                    )

                    process.stdout.close()
                    consumer_closed = True

                    print(
                        "Extremo de lectura cerrado. "
                        "Esperando la terminacion del worker..."
                    )

                    break

                continue

            if consumed > 0:
                partial_frame_bytes = consumed

            print(
                "\nEl stream finalizo antes de alcanzar "
                f"{CLOSE_AFTER_FRAMES} frames."
            )
            break

        try:
            return_code = process.wait(timeout=10)

        except subprocess.TimeoutExpired:

            print(
                "\n[CONTROL] El worker no termino dentro de "
                "10 segundos. Aplicando terminacion forzada."
            )

            process.kill()
            return_code = process.wait()

        diagnostic_thread.join(timeout=2)

        memory_stop.set()

        if memory_thread:
            memory_thread.join(timeout=2)

        print("\n=== DIAGNOSTICO DEL AUXILIAR ===")

        for line in diagnostics:
            print(line)

        print("\n=== RESULTADO ===")
        print(f"Resolucion: {width} x {height}")
        print(f"Frames completos recibidos: {received_frames}")
        print(f"Bytes RGB recibidos: {received_bytes:,}")

        if partial_frame_bytes:
            print(
                "Bytes del ultimo frame incompleto: "
                f"{partial_frame_bytes:,}"
            )

        print(f"Codigo de finalizacion: {return_code}")

        print("\n=== MEMORIA DEL AUXILIAR ===")

        if memory_samples:

            rss_values = [rss for _, rss in memory_samples]

            initial_rss = rss_values[0]
            final_rss = rss_values[-1]
            maximum_rss = max(rss_values)
            minimum_rss = min(rss_values)

            print(f"Muestras tomadas: {len(memory_samples)}")
            print(f"RSS inicial: {initial_rss / 1024:.2f} MiB")
            print(f"RSS final: {final_rss / 1024:.2f} MiB")
            print(f"RSS minimo: {minimum_rss / 1024:.2f} MiB")
            print(f"RSS maximo: {maximum_rss / 1024:.2f} MiB")
            print(
                f"Diferencia inicial/final: "
                f"{(final_rss - initial_rss) / 1024:+.2f} MiB"
            )
            print("\nEvolucion del RSS durante la prueba:")

            for index in range(0, len(memory_samples), 6):
                elapsed, rss = memory_samples[index]
                print(f"Segundo {elapsed:6.1f}: {rss / 1024:8.2f} MiB")

            if (len(memory_samples) - 1) % 6 != 0:
                elapsed, rss = memory_samples[-1]
                print(f"Segundo {elapsed:6.1f}: {rss / 1024:8.2f} MiB")

        else:
            print("No se pudieron obtener muestras de memoria.")

        print("\n=== EVALUACION ===")

        if consumer_closed and return_code == 16:
            print(
                "RESULTADO: El worker detecto el cierre de stdout "
                "y termino mediante su rutina de limpieza."
            )
        elif consumer_closed and return_code == 0:
            print(
                "RESULTADO: El worker termino normalmente, "
                "pero no devolvio el codigo de error esperado (16)."
            )
        elif consumer_closed:
            print(
                "RESULTADO: El consumidor se cerro, pero el worker "
                "no finalizo con el codigo esperado."
            )
        else:
            print(
                "RESULTADO: No se completo la prueba de cierre "
                "del consumidor."
            )

    except (BrokenPipeError, OSError) as error:

        print(f"\nError durante la comunicacion: {error}")

    finally:

        memory_stop.set()

        if process:

            if process.poll() is None:
                process.kill()

            process.wait()

            for pipe in (
                process.stdin,
                process.stdout,
                process.stderr
            ):
                if pipe and not pipe.closed:
                    pipe.close()

        if memory_thread:
            memory_thread.join(timeout=2)

        if diagnostic_thread:
            diagnostic_thread.join(timeout=2)

        rtsp_url = None
        password = None
        input_data = None


if __name__ == "__main__":
    main()
