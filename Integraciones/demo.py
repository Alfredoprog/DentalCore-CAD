"""Inicia DentalCore CAD con geometría sintética aislada y sin exponer puertos."""
import os
from pathlib import Path
import sys
import tempfile

from prueba import BASE, generar


def main():
    tipo = sys.argv[1] if len(sys.argv) > 1 else "corona"
    if tipo not in {"carilla", "corona"}:
        raise SystemExit("Elegir corona o carilla")
    carpeta = Path(tempfile.mkdtemp(prefix="dentalcore-demo-"))
    generar(carpeta, tipo)
    os.environ.update(DENTALCORE_DEMO=tipo, DENTALCORE_CASO=str(carpeta), DENTALCORE_DOCUMENTO="caso.json",
                      DENTALCORE_PYTHON=sys.executable)
    os.environ["DENTALCORE_SIN_VENTANA"] = "1"  # aislada: no le carga nada a una ventana abierta
    os.execv(sys.executable, [sys.executable, str(BASE / "mcp/dentalcore.py")])


if __name__ == "__main__":
    main()
