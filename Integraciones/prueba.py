"""Ensayo geométrico sintético. Ejecutar con las dependencias del Motor y MCP."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
import trimesh
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / "Motor"))
from caso import ESQUEMA, VERSION, procedencia


def plano(z):
    x, y = np.meshgrid(np.linspace(-4, 4, 161), np.linspace(-4, 4, 161))
    i = np.arange(x.size).reshape(x.shape)[:-1, :-1].ravel()
    caras = np.vstack([np.c_[i, i+1, i+162], np.c_[i, i+162, i+161]])
    return trimesh.Trimesh(np.c_[x.ravel(), y.ravel(), z(np.hypot(x, y)).ravel()], caras)


def generar(carpeta, tipo):
    t = np.arange(200) * np.pi / 100
    margen = np.c_[3*np.cos(t), 3*np.sin(t), t*0]
    archivo = carpeta / "arcada.stl"
    plano(lambda r: -np.sqrt(0.25 - np.clip(r-2.5, 0, 0.5)**2)).export(archivo)
    plano(lambda r: r*0).export(carpeta / "pieza.stl")
    if tipo == "corona":
        # Dos superficies de revolución en el mismo marco, sin biblioteca.
        def perfil(radios):
            perfiles = np.array(radios)
            return trimesh.creation.revolve(perfiles, sections=200)
        perfil([(0,-1),(3,-1),(3,0),(2.5,4),(2,4.5),(0,4.5)]).export(archivo)
        perfil([(0,-0.1),(3,-0.1),(4,2),(3.8,5),(3,6),(0,6)]).export(carpeta / "pieza.stl")
    doc = dict(esquema=ESQUEMA, version=VERSION, procedencia=procedencia("caso"),
               mallas={"arcada": dict(ruta=archivo.name, sha256=hashlib.sha256(archivo.read_bytes()).hexdigest())},
               piezas=[dict(fdi=11, margen=dict(malla="arcada", puntos_mm=margen.tolist()))])
    (carpeta / "caso.json").write_text(json.dumps(doc))


async def probar(carpeta, tipo):
    generar(carpeta, tipo)
    env = dict(DENTALCORE_CASO=str(carpeta), DENTALCORE_DOCUMENTO="caso.json", DENTALCORE_SIN_VENTANA="1")
    if "DENTALCORE_SOLIDOS" in os.environ:
        env["DENTALCORE_SOLIDOS"] = os.environ["DENTALCORE_SOLIDOS"]
    servidor = StdioServerParameters(command=sys.executable, args=[str(BASE/"mcp/dentalcore.py")], env=env)
    async with stdio_client(servidor) as canales, ClientSession(*canales) as cliente:
        await cliente.initialize()
        r = await cliente.call_tool("construir_solido", dict(
            tipo=tipo, fdi=11, eje=[0, 0, 1], pieza_stl="pieza.stl",
            espaciador_mm=0.045, espacio_margen_mm=0.02, rampa_mm=1, espesor_minimo_mm=0.3))
        print(r.content[0].text[:1200])
        assert not r.isError
        resultado = json.loads(r.content[0].text)
        assert resultado["aprueba_motor"] and resultado["mediciones"]["estanca"]
        stl = trimesh.load(resultado["ruta_stl"])
        assert stl.is_watertight and len(stl.faces) == resultado["mediciones"]["triangulos"]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        for tipo in ["carilla", "corona"]:
            asyncio.run(probar(Path(carpeta), tipo))
