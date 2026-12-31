from getpass import getpass
from pathlib import Path
from urllib.parse import quote
import subprocess
import threading
import queue

FRAME_LIMIT = 30
READ_CHUNK_SIZE = 1024 * 1024


def read_exact(stream, total_bytes):
    received = 0
    while received < total_bytes:
        chunk = stream.read(min(READ_CHUNK_SIZE, total_bytes - received))
        if not chunk:
            break
        received += len(chunk)
    return received


def main():
    worker = Path(__file__).resolve().parents[1] / "build" / "stream_worker"
    if not worker.is_file():
        print(f"No se encuentra el ejecutable: {worker}")
        return

    print("\n=== ONV - Prueba de límite de frames ===\n")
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

    rtsp_url = (
        f"rtsp://{quote(username, safe='')}:{quote(password, safe='')}"
        f"@{host}:{port}/Streaming/channels/{channel}"
    )
    input_data = f"{rtsp_url}\n{FRAME_LIMIT}\n".encode("utf-8")

    process = subprocess.Popen(
        [str(worker)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    diagnostics = []
    diagnostic_queue = queue.Queue()

    def read_diagnostics():
        for raw_line in process.stderr:
            line = raw_line.decode("utf-8", errors="replace").rstrip()
            diagnostics.append(line)
            diagnostic_queue.put(line)
        diagnostic_queue.put(None)

    diagnostic_thread = threading.Thread(target=read_diagnostics, daemon=True)
    diagnostic_thread.start()

    try:
        process.stdin.write(input_data)
        process.stdin.close()

        frame_size = None
        while True:
            line = diagnostic_queue.get()
            if line is None:
                break
            parts = line.split()
            if len(parts) == 3 and parts[0] == "FRAME_SIZE":
                try:
                    frame_size = (int(parts[1]), int(parts[2]))
                except ValueError:
                    pass
                break

        if frame_size is None:
            return_code = process.wait()
            diagnostic_thread.join()
            print("\nNo se recibieron dimensiones de video.")
            print("\n=== DIAGNOSTICO DEL AUXILIAR ===")
            for line in diagnostics:
                print(line)
            print(f"Codigo de finalizacion: {return_code}")
            return

        width, height = frame_size
        bytes_per_frame = width * height * 3
        received_frames = 0
        received_bytes = 0
        partial_bytes = 0

        print(f"Resolucion: {width} x {height}")
        print(f"El worker debe entregar exactamente {FRAME_LIMIT} frames.\n")

        while received_frames < FRAME_LIMIT:
            consumed = read_exact(process.stdout, bytes_per_frame)
            if consumed != bytes_per_frame:
                partial_bytes = consumed
                break
            received_frames += 1
            received_bytes += consumed
            if received_frames % 10 == 0 or received_frames == FRAME_LIMIT:
                print(f"Frames recibidos: {received_frames}")

        return_code = process.wait(timeout=15)
        diagnostic_thread.join(timeout=5)

        print("\n=== DIAGNOSTICO DEL AUXILIAR ===")
        for line in diagnostics:
            print(line)

        print("\n=== RESULTADO ===")
        print(f"Frames completos recibidos: {received_frames}")
        print(f"Bytes RGB recibidos: {received_bytes:,}")
        if partial_bytes:
            print(f"Bytes de frame incompleto: {partial_bytes:,}")
        print(f"Codigo de finalizacion: {return_code}")

        worker_frames = None
        for line in diagnostics:
            parts = line.split()
            if len(parts) == 2 and parts[0] == "DECODED_FRAMES":
                try:
                    worker_frames = int(parts[1])
                except ValueError:
                    pass

        print("\n=== EVALUACION ===")
        if received_frames == FRAME_LIMIT and worker_frames == FRAME_LIMIT and return_code == 0:
            print("RESULTADO: Prueba superada. El worker entrego exactamente 30 frames y finalizo normalmente.")
        else:
            print("RESULTADO: Prueba no superada. Revisar frames recibidos, DECODED_FRAMES y codigo de salida.")

    except subprocess.TimeoutExpired:
        print("\nERROR: El worker no finalizo dentro del tiempo esperado.")
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        for pipe in (process.stdin, process.stdout, process.stderr):
            if pipe and not pipe.closed:
                pipe.close()
        diagnostic_thread.join(timeout=2)
        rtsp_url = None
        input_data = None
        password = None


if __name__ == "__main__":
    main()
