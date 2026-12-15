"""Construir las extensiones de escritorio en macOS o Windows desde un checkout."""
import json
import platform
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from prueba import BASE, generar


def empaquetar(destino):
    if sys.platform not in {"win32", "darwin"}:
        raise SystemExit("Se requiere macOS o Windows.")
    destino.mkdir(exist_ok=True, parents=True)
    windows = sys.platform == "win32"
    sufijo_exe = ".exe" if windows else ""
    binario = "dentalcore" + sufijo_exe
    sistema = "Windows" if windows else "macOS"
    arch = platform.machine()
    nombre = f"DentalCore-CAD-{sistema}-{arch}"
    with TemporaryDirectory() as tmp:
        trabajo = Path(tmp)
        demo = trabajo / "demo"
        demo.mkdir()
        generar(demo, "corona")
        subprocess.run(["cargo", "build", "--manifest-path", str(BASE / "solidos/Cargo.toml"),
                        "--release", "--locked"], check=True)
        solidos = Path(os.getenv("CARGO_TARGET_DIR", BASE / "solidos/target")).resolve() / ("release/dentalcore-solidos" + sufijo_exe)
        firma = []
        if os.getenv("DENTALCORE_FIRMA_MAC") and not windows:
            identidad = os.environ["DENTALCORE_FIRMA_MAC"]
            firma = ["--codesign-identity", identidad]
        subprocess.run([sys.executable, "-m", "PyInstaller", "--onefile", *firma,
                        "--name", "dentalcore", "--distpath", tmp, "--specpath", tmp,
                        "--workpath", str(trabajo / "build"), "--copy-metadata", "mcp",
                        "--exclude-module", "numpy", "--exclude-module", "matplotlib",
                        "--add-binary", f"{solidos}:.", "--add-data", f"{demo}:demo",
                        str(BASE / "mcp/dentalcore.py")], check=True)
        if firma:
            subprocess.run(["codesign", "--verify", "--strict", "--verbose", str(trabajo / binario)], check=True)
        comun = dict(name="dentalcore-cad", version="0.3.0",
                     description="DentalCore CAD · Diseñá desde el chat con el CAD instalado en este equipo: coronas, "
                                 "carillas, puentes, férulas y más, y lo ves en su ventana.")
        extension = dict(**comun, manifest_version="0.3", display_name="DentalCore CAD",
                         author={"name": "DentalCore CAD"}, compatibility={"platforms": [sys.platform]},
                         server={"type": "binary", "entry_point": "server/" + binario,
                                 "mcp_config": {"command": "${__dirname}/server/" + binario, "args": []}})
        plugin = {"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
                  **comun, "extensions": {"com.openai": {"requires_local_executor": True}}}
        mcp = {"$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
               "mcpServers": {"dentalcore-cad": {"type": "stdio",
                              "command": "${PLUGIN_ROOT}/server/" + binario, "args": []}}}
        for sufijo, archivos in [(".mcpb", {"manifest.json": extension}),
                                  (".zip", {"plugin.json": plugin, "mcp.json": mcp})]:
            with ZipFile(destino / (nombre+sufijo), "w", ZIP_DEFLATED) as z:
                z.write(trabajo / binario, "server/" + binario)
                for ruta, datos in archivos.items():
                    z.writestr(ruta, json.dumps(datos, indent=2))


if __name__ == "__main__":
    empaquetar(Path(sys.argv[1]).resolve())
