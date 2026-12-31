#!/usr/bin/env python3

import subprocess
from pathlib import Path

WORKER = (
    Path(__file__).resolve().parent.parent
    / "build"
    / "stream_worker"
)

tests = [
    ("Entrada vacía", "\n"),
    ("URL ausente", "\n30\n"),
    ("Límite ausente", "rtsp://127.0.0.1/test\n"),
    ("Límite vacío", "rtsp://127.0.0.1/test\n\n"),
    ("Límite válido", "rtsp://127.0.0.1/test\n30\n"),
    ("Límite cero", "rtsp://127.0.0.1/test\n0\n"),
    ("Límite máximo", "rtsp://127.0.0.1/test\n300\n"),
    ("Límite excedido", "rtsp://127.0.0.1/test\n301\n"),
    ("Límite negativo", "rtsp://127.0.0.1/test\n-1\n"),
    ("Texto inválido", "rtsp://127.0.0.1/test\nabc\n"),
    ("Texto parcialmente válido", "rtsp://127.0.0.1/test\n30abc\n"),
    ("Entrada demasiado larga", "rtsp://127.0.0.1/test\n" + "1" * 100 + "\n"),
    ("URL demasiado larga", "rtsp://" + "a" * 5000 + "\n30\n"),
]

print("========== VALIDACIÓN DE ENTRADAS ==========\n")

for name, input_data in tests:

    result = subprocess.run(
        [str(WORKER)],
        input=input_data,
        text=True,
        capture_output=True,
        timeout=5
    )

    print(f"PRUEBA: {name}")
    print(f"Codigo de salida: {result.returncode}")
    print(f"Diagnostico: {result.stderr.strip() or '(sin mensaje)'}")
    print("-" * 55)

print("\n========== FIN DE PRUEBAS ==========")
