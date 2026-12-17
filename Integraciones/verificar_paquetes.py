"""Verifica los dos archivos producidos en una carpeta por empaquetar.py."""
import asyncio
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def verificar(destino, recursos):
    nombre = "dentalcore.exe" if os.name == "nt" else "dentalcore"
    ruta = "server/" + nombre
    with TemporaryDirectory() as tmp:
        exe = Path(tmp) / nombre
        for sufijo in ("mcpb", "zip"):
            archivo, = destino.glob(f"DentalCore-CAD-*.{sufijo}")
            with ZipFile(archivo) as z:
                if sufijo == "mcpb":
                    servidor = json.loads(z.read("manifest.json"))["server"]
                    assert servidor["entry_point"] == ruta
                    assert servidor["mcp_config"]["command"] == "${__dirname}/" + ruta
                    exe.write_bytes(z.read(ruta))
                else:
                    assert json.loads(z.read("plugin.json"))["name"] == "dentalcore-cad"
                    mcp = json.loads(z.read("mcp.json"))["mcpServers"]["dentalcore-cad"]
                    assert mcp["command"] == "${PLUGIN_ROOT}/" + ruta
                    assert exe.read_bytes() == z.read(ruta)
        exe.chmod(0o755)
        config = StdioServerParameters(command=str(exe), args=[],
                                      env={"DENTALCORE_RECURSOS": str(recursos.resolve()), "DENTALCORE_SIN_VENTANA": "1"})
        async with stdio_client(config) as canales, ClientSession(*canales) as cliente:
            await cliente.initialize()
            herramientas = {h.name for h in (await cliente.list_tools()).tools}
            requeridas = {"ayuda", "operar", "mirar", "elegir_caso", "probar_conexion"}
            faltantes = requeridas - herramientas
            assert not faltantes, f"Herramientas MCP ausentes: {sorted(faltantes)}"
            respuesta = await cliente.call_tool("probar_conexion", {})
            assert not respuesta.isError, respuesta.content
            datos = json.loads(respuesta.content[0].text)
            assert datos["aprueba_motor"] and datos["mediciones"]["estanca"]
            assert Path(datos["ruta_stl"]).stat().st_size > 84
            print("DentalCore CAD", datos["mediciones"]["triangulos"], datos["avisos"])


if __name__ == "__main__":
    asyncio.run(verificar(Path(sys.argv[1]), Path(sys.argv[2])))
