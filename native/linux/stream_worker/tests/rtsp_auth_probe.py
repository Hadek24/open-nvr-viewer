from getpass import getpass
from pathlib import Path
import subprocess
import threading
import time

STARTUP_TIMEOUT = 15
EXIT_TIMEOUT = 15
READ_INTERVAL = 0.05


def main():
    worker = (
        Path(__file__).resolve().parents[1]
        / "build"
        / "stream_worker"
    )

    if not worker.is_file():
        print("No se encuentra el ejecutable stream_worker.")
        return

    print("\n=== ONV - Prueba de credenciales RTSP incorrectas ===\n")
    print("Usa la IP real del NVR y un usuario existente.")
    print("Ingresa deliberadamente una contraseña incorrecta.")
    print("No se modificara el NVR ni se guardaran las credenciales.\n")

    host = input("IP del NVR: ").strip()
    port = input("Puerto RTSP [554]: ").strip() or "554"
    channel = input("Canal RTSP [201]: ").strip() or "201"
    username = input("Usuario del NVR: ").strip()
    password = getpass("Contrasena INCORRECTA del NVR: ")

    if not host or not username or not password:
        print("\nFaltan datos de conexion.")
        return

    if not port.isdigit() or not channel.isdigit():
        print("\nEl puerto y el canal deben ser numericos.")
        return

    # El porcentaje se codifica para que caracteres especiales no alteren la URL.
    from urllib.parse import quote
    safe_username = quote(username, safe="")
    safe_password = quote(password, safe="")
    rtsp_url = (
        f"rtsp://{safe_username}:{safe_password}"
        f"@{host}:{port}/Streaming/channels/{channel}"
    )
    input_data = f"{rtsp_url}\n0\n".encode("utf-8")

    process = None
    diagnostics = []
    stderr_done = threading.Event()

    def read_stderr(pipe):
        try:
            for raw_line in iter(pipe.readline, b""):
                line = raw_line.decode("utf-8", errors="replace").rstrip()
                diagnostics.append(line)
        finally:
            stderr_done.set()

    try:
        print("\nIniciando el auxiliar con las credenciales ingresadas...\n")
        process = subprocess.Popen(
            [str(worker)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        stderr_thread = threading.Thread(
            target=read_stderr,
            args=(process.stderr,),
            daemon=True
        )
        stderr_thread.start()

        process.stdin.write(input_data)
        process.stdin.close()

        # Esperar a que el worker termine por rechazo o que arranque el stream.
        deadline = time.monotonic() + STARTUP_TIMEOUT
        frame_size_seen = False

        while time.monotonic() < deadline:
            if process.poll() is not None:
                break

            if any(
                line.startswith("FRAME_SIZE ")
                for line in diagnostics
            ):
                frame_size_seen = True
                break

            time.sleep(READ_INTERVAL)

        if frame_size_seen:
            print(
                "El auxiliar llego a iniciar el video. "
                "La autenticacion no fue rechazada."
            )
            print("Se solicitara detener el stream para cerrar la prueba.")
            process.terminate()

        elif process.poll() is None:
            print(
                "El auxiliar sigue activo despues del tiempo de espera. "
                "Se enviara SIGTERM para evitar dejarlo ejecutandose."
            )
            process.terminate()

        try:
            return_code = process.wait(timeout=EXIT_TIMEOUT)
            forced_kill = False
        except subprocess.TimeoutExpired:
            process.kill()
            return_code = process.wait()
            forced_kill = True

        stderr_thread.join(timeout=2)

        # Leer stdout restante para evitar dejar el descriptor abierto.
        if process.stdout and not process.stdout.closed:
            process.stdout.close()

        print("=== DIAGNOSTICO DEL AUXILIAR ===")
        for line in diagnostics:
            print(line)

        print("\n=== RESULTADO ===")
        print(f"Codigo de finalizacion: {return_code}")
        print(f"Necesito kill(): {'SI' if forced_kill else 'NO'}")
        print(f"Proceso finalizado: {'SI' if process.poll() is not None else 'NO'}")

        auth_rejected = any(
            token in line.lower()
            for line in diagnostics
            for token in (
                "401",
                "unauthorized",
                "authentication failed",
                "unauthorized",
                "unauthorised",
                "auth failed",
                "error -13",
            )
        )
        frame_started = any(
            line.startswith("FRAME_SIZE ")
            for line in diagnostics
        )

        # Comprobar que la contraseña literal no aparece en los diagnósticos.
        password_leaked = bool(password) and any(
            password in line for line in diagnostics
        )

        print("\n=== EVALUACION ===")
        if frame_started:
            print(
                "RESULTADO: El auxiliar inicio el stream; "
                "la contraseña ingresada no fue rechazada."
            )
        elif auth_rejected and return_code != 0 and not forced_kill:
            print(
                "RESULTADO: El auxiliar informo un rechazo de autenticacion "
                "y termino sin kill()."
            )
        elif return_code != 0 and not forced_kill:
            print(
                "RESULTADO: El auxiliar termino por error sin kill(), "
                "pero los diagnosticos no permiten confirmar que haya sido "
                "un rechazo de autenticacion."
            )
        else:
            print(
                "RESULTADO: No se pudo confirmar un rechazo de autenticacion "
                "con terminacion controlada."
            )

        print(
            "Contraseña visible en diagnosticos: "
            f"{'SI' if password_leaked else 'NO'}"
        )

    except (BrokenPipeError, OSError) as error:
        print(f"\nError durante la comunicacion: {error}")

    finally:
        if process:
            if process.poll() is None:
                process.kill()
                process.wait()

            for pipe in (process.stdin, process.stdout, process.stderr):
                if pipe and not pipe.closed:
                    pipe.close()

        # Reducir la permanencia de referencias a los datos sensibles.
        password = None
        rtsp_url = None
        input_data = None


if __name__ == "__main__":
    main()
