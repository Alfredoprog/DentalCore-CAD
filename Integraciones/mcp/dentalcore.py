"""Servidor local de DentalCore CAD por stdio."""
import asyncio
import json
import os
import sys
import tempfile
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

EMPAQUETADO = getattr(sys, "frozen", False)
RAIZ = Path(sys._MEIPASS) if EMPAQUETADO else Path(__file__).resolve().parents[2]
if EMPAQUETADO:
    os.environ["DENTALCORE_CASO"] = str(RAIZ / "demo")
    os.environ["DENTALCORE_DOCUMENTO"] = "caso.json"
    os.environ["DENTALCORE_SOLIDOS"] = str(RAIZ / ("dentalcore-solidos.exe" if os.name == "nt" else "dentalcore-solidos"))
    os.environ.pop("DENTALCORE_PUERTO_CAD", None)
CASO = Path(os.environ["DENTALCORE_CASO"]).expanduser().resolve(strict=True)
if not CASO.is_dir():
    raise ValueError("DENTALCORE_CASO debe ser una carpeta")


def localizar_motor():
    if os.getenv("DENTALCORE_RECURSOS"):
        candidatos = [Path(os.environ["DENTALCORE_RECURSOS"])]
    elif os.name == "nt":
        candidatos = [Path(os.environ[k]) / nombre
                      for k in ("ProgramFiles", "LOCALAPPDATA", "ProgramFiles(x86)") if k in os.environ
                      for nombre in ("DentalCore CAD", "Programs/DentalCore CAD")]
    else:
        candidatos = [base / "DentalCore CAD.app/Contents/Resources"
                      for base in (Path("/Applications"), Path.home() / "Applications")]
    for recursos in candidatos:
        programa = recursos / "motor" / ("motor.exe" if os.name == "nt" else "motor")
        if programa.is_file():
            return recursos, programa
    raise RuntimeError("Instalá DentalCore CAD o indicá DENTALCORE_RECURSOS.")


async def iniciar(salida):
    entorno = os.environ.copy()
    if EMPAQUETADO:
        recursos, programa = localizar_motor()
        comando = [str(programa)]
        entorno["DENTALCORE_BIBLIOTECA"] = str(recursos / "coronas")
        entorno["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    else:
        comando = [os.getenv("DENTALCORE_PYTHON", sys.executable), "-u",
                   str(RAIZ / "Motor" / "servidor.py")]
    return await asyncio.create_subprocess_exec(
        *comando, "--salida", salida, cwd=RAIZ, env=entorno,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        limit=16 * 1024 * 1024,
    )


@asynccontextmanager
async def sesion(app):
    salida = tempfile.mkdtemp(prefix="dentalcore-")
    estado = {"proceso": None, "salida": salida}
    try:
        yield estado
    finally:
        proceso = estado["proceso"]
        if proceso is not None:
            proceso.stdin.close()
            try:
                await asyncio.wait_for(proceso.wait(), 5)
            except asyncio.TimeoutError:
                if proceso.returncode is None:
                    proceso.kill()
                await proceso.wait()


app = FastMCP("DentalCore CAD", lifespan=sesion)
turno = asyncio.Lock()
contador = 0


async def consultar(*args, **kwargs):
    async with turno:
        return await motor(*args, **kwargs)


async def motor(op, **args):
    global contador
    estado = app.get_context().request_context.lifespan_context
    if estado["proceso"] is None:
        estado["proceso"] = await iniciar(estado["salida"])
    proceso = estado["proceso"]
    if proceso.returncode is not None:
        raise RuntimeError("Reiniciá DentalCore CAD")
    contador += 1
    peticion = {"id": contador, "op": op, "args": args}
    try:
        proceso.stdin.write((json.dumps(peticion) + "\n").encode())
        await proceso.stdin.drain()
        linea = await asyncio.wait_for(proceso.stdout.readline(), 180)
        if not linea:
            raise RuntimeError("Motor desconectado. Reiniciá DentalCore CAD.")
        respuesta = json.loads(linea)
        if respuesta["id"] != contador:
            raise RuntimeError("Respuesta fuera de secuencia")
    except BaseException:
        # No reutilizar la tubería si quedó una respuesta pendiente.
        if proceso.returncode is None:
            proceso.kill()
        raise
    if not respuesta["ok"]:
        raise ValueError(respuesta["error"])
    return respuesta["resultado"]


@app.tool()
async def consultar_sesion_web() -> dict:
    """Consulta las mallas y márgenes en memoria del CAD web local, sin modificarlo.
    El Motor del chat trabaja por separado sobre el documento guardado."""
    if not os.getenv("DENTALCORE_PUERTO_CAD"):
        raise ValueError("Configurá DENTALCORE_PUERTO_CAD con el puerto del CAD web local.")
    puerto = int(os.environ["DENTALCORE_PUERTO_CAD"])
    async with httpx.AsyncClient(trust_env=False, timeout=15) as cliente:
        r = await cliente.post(f"http://localhost:{puerto}/motor",
                               json={"op": "capacidades", "args": {}})
        r.raise_for_status()
        respuesta = r.json()
    if not respuesta["ok"]:
        raise ValueError(respuesta["error"])
    datos = respuesta["resultado"]
    return {k: datos[k] for k in ("mallas_en_memoria", "margenes_en_memoria")}


@app.tool()
async def capacidades() -> dict:
    """Lista las operaciones del Motor y las mallas de esta sesión."""
    return await consultar("capacidades")


@app.tool()
async def catalogar(con_geometria: bool = False) -> dict:
    """Identifica las piezas de la carpeta configurada en DENTALCORE_CASO."""
    return {"piezas": await consultar("catalogar", carpeta=str(CASO),
                                      con_geometria=con_geometria)}


@app.tool()
async def abrir_malla(ruta: str) -> dict:
    """Carga un STL o PLY del caso y devuelve medidas y la ruta STL para Blender."""
    archivo = (CASO / ruta).resolve(strict=True)
    if not archivo.is_relative_to(CASO) or not archivo.is_file():
        raise ValueError("Archivo fuera del caso")
    if archivo.suffix.lower() not in {".stl", ".ply"}:
        raise ValueError("Se requiere STL o PLY")
    datos = await consultar("abrir_malla", ruta=str(archivo))
    return {**datos, "ruta_stl": str(Path(app.get_context().request_context.lifespan_context["salida"]) / datos["stl"])}


def verificar_documento(ruta, carpeta):
    if not ruta.is_relative_to(carpeta) or not ruta.is_file():
        raise ValueError("Documento fuera de la carpeta elegida")
    doc = json.loads(ruta.read_text(encoding="utf-8"))
    for nombre, malla in doc["mallas"].items():
        archivo = (ruta.parent / malla["ruta"]).resolve(strict=True)
        if (not archivo.is_relative_to(carpeta) or not archivo.is_file()
                or Path(nombre).name != nombre or nombre in ("", ".", "..")):
            raise ValueError("Todas las mallas deben estar dentro de la carpeta del caso.")


if EMPAQUETADO or os.getenv("DENTALCORE_DEMO") in ("corona", "carilla"):
    @app.tool()
    async def probar_conexion() -> dict:
        """Comprueba el Motor y construye el ejemplo sintético sin datos del usuario."""
        tipo = "corona" if EMPAQUETADO else os.environ["DENTALCORE_DEMO"]
        return await _construir(
            fdi=11, tipo=tipo, eje=[0, 0, 1], pieza_stl="pieza.stl",
            espaciador_mm=0.045, espacio_margen_mm=0.02, rampa_mm=1, espesor_minimo_mm=0.3,
            demo=True)


if EMPAQUETADO:
    @app.tool()
    async def elegir_caso() -> dict:
        """Abre el selector de archivos. Elegí un documento en una carpeta dedicada.
        La sesión tendrá acceso a la carpeta del caso. Solo datos sintéticos."""
        global CASO
        async with turno:
            titulo = "DentalCore CAD: compartir la carpeta del caso de prueba con el asistente"
            if os.name == "nt":
                from tkinter import filedialog
                seleccion = filedialog.askopenfilename(title=titulo)
            else:
                dialogo = await asyncio.create_subprocess_exec(
                    "/usr/bin/osascript", "-e",
                    f'POSIX path of (choose file with prompt "{titulo}")',
                    stdout=asyncio.subprocess.PIPE)
                respuesta, _ = await dialogo.communicate()
                seleccion = respuesta.decode().rstrip("\n") if not dialogo.returncode else ""
            if not seleccion:
                return {"seleccion": "Cancelada"}
            ruta = Path(seleccion).resolve(strict=True)
            verificar_documento(ruta, ruta.parent)
            estado = app.get_context().request_context.lifespan_context
            anterior = estado["proceso"]
            if anterior is not None and anterior.returncode is None:
                anterior.kill()
                await anterior.wait()
            estado.update(proceso=None, salida=tempfile.mkdtemp(prefix="dentalcore-"))
            CASO = ruta.parent
            os.environ["DENTALCORE_DOCUMENTO"] = ruta.name
            return {"seleccion": "Caso de prueba seleccionado"}


async def cargar_documento():
    documento = os.getenv("DENTALCORE_DOCUMENTO")
    if not documento:
        raise ValueError("Configurá DENTALCORE_DOCUMENTO con el caso guardado con margen.")
    ruta = (CASO / documento).resolve(strict=True)
    if not ruta.is_relative_to(CASO):
        raise ValueError("Documento fuera del caso")
    verificar_documento(ruta, CASO)
    caso = await motor("abrir_caso", ruta=str(ruta))
    if not caso["aprueba"]:
        raise ValueError(str(caso["avisos"]))
    return caso


@app.tool()
async def consultar_caso() -> dict:
    """Lee el caso guardado y enumera mallas y piezas con margen antes de diseñar."""
    async with turno:
        caso = await cargar_documento()
        return {"mallas": [m["malla"] for m in caso["mallas"].values()],
                "piezas": [{"fdi": p["fdi"], "malla": caso["mallas"][p["margen"]["malla"]]["malla"]}
                           for p in caso["piezas"]], "avisos": caso["avisos"]}


async def preparar(fdi):
    caso = await cargar_documento()
    piezas = [p for p in caso["piezas"] if int(p["fdi"]) == fdi]
    if len(piezas) != 1:
        raise ValueError("Se necesita una pieza única con ese FDI y margen guardado.")
    margen = piezas[0]["margen"]
    nombre = caso["mallas"][margen["malla"]]["malla"]
    # El Motor conserva solo el último margen de cada arcada.
    validacion = await motor("fijar_margen", malla=nombre, origen="proyecto",
                             puntos=margen["puntos_mm"])
    if not validacion["aprueba"]:
        raise ValueError(str(validacion["avisos"]))
    return nombre, caso, caso["avisos"] + validacion.get("avisos", [])


def propuesta(datos, avisos, etapa):
    resultado = {"etapa": etapa, "requiere_revision": True,
                 "aprueba_motor": datos["aprueba"],
                 "avisos": avisos + datos.get("avisos", [])}
    if datos.get("stl") and datos["aprueba"]:
        archivo = Path(app.get_context().request_context.lifespan_context["salida"]) / datos["stl"]
        if not archivo.is_file():
            raise RuntimeError("Falta el STL anunciado por el Motor")
        copia = archivo.with_name(f"{contador}_{archivo.name}")
        shutil.copyfile(archivo, copia)
        resultado["ruta_stl"] = str(copia)
    return resultado


@app.tool()
async def proponer_corona(fdi: int, antagonista: str) -> dict:
    """Propone la superficie externa de una corona del caso guardado. Usar el nombre
    del antagonista confirmado por el usuario. No es un sólido para fabricación."""
    async with turno:
        nombre, caso, avisos = await preparar(fdi)
        if antagonista == nombre or antagonista not in {
            m["malla"] for m in caso["mallas"].values()
        }:
            raise ValueError("Confirmá la arcada antagonista del caso.")
        datos = await motor("corona", malla=nombre, antagonista=antagonista,
                            fdi=fdi, cascara="apex")
        return propuesta(datos, avisos, "Superficie externa de corona")


@app.tool()
async def preparar_carilla(fdi: int, preoperatorio: str) -> dict:
    """Registra el escaneo previo y extrae la referencia para una carilla.
    La construcción de la carilla queda pendiente en DentalCore CAD."""
    ruta = (CASO / preoperatorio).resolve(strict=True)
    if not ruta.is_relative_to(CASO) or ruta.suffix.lower() not in {".stl", ".ply"}:
        raise ValueError("Se requiere STL o PLY del caso")
    async with turno:
        nombre, _, avisos = await preparar(fdi)
        datos = await motor("registrar_preop", malla=nombre, ruta=str(ruta))
        return propuesta(datos, avisos, "Referencia preoperatoria para carilla")


@app.tool()
async def construir_solido(
    fdi: int, tipo: str, eje: list[float], espaciador_mm: float,
    espacio_margen_mm: float, rampa_mm: float, espesor_minimo_mm: float,
    pieza_stl: str = "", antagonista: str = "", preoperatorio: str = "",
) -> dict:
    """Construye y mide un borrador de corona o carilla. Exigir eje y parámetros
    confirmados por el usuario. Usar una pieza STL ya posicionada en el caso,
    o indicar antagonista para corona o preoperatorio para carilla. Sin ajuste
    de oclusión ni compensación de fresa. No autoriza fabricación."""
    return await _construir(fdi, tipo, eje, espaciador_mm, espacio_margen_mm, rampa_mm,
                            espesor_minimo_mm, pieza_stl, antagonista, preoperatorio)


async def _construir(fdi, tipo, eje, espaciador_mm, espacio_margen_mm, rampa_mm,
                     espesor_minimo_mm, pieza_stl, antagonista="", preoperatorio="", demo=False):
    if tipo not in {"carilla", "corona"} or len(eje) != 3:
        raise ValueError("Indicar corona o carilla y un eje XYZ.")
    exe = Path(os.getenv("DENTALCORE_SOLIDOS", RAIZ / "Integraciones/solidos/target/release" / ("dentalcore-solidos.exe" if os.name == "nt" else "dentalcore-solidos")))
    if not exe.is_file():
        raise ValueError("Compilá Integraciones/solidos antes de construir.")
    async with turno:
        if demo and EMPAQUETADO and CASO != (RAIZ / "demo").resolve():
            raise ValueError("Reiniciá la demostración.")
        nombre, caso, avisos = await preparar(fdi)
        margen = next(p["margen"] for p in caso["piezas"] if int(p["fdi"]) == fdi)
        base = Path(app.get_context().request_context.lifespan_context["salida"])
        arcada = base / caso["mallas"][margen["malla"]]["stl"]
        if pieza_stl:
            pieza = (CASO / pieza_stl).resolve(strict=True)
            if not pieza.is_relative_to(CASO) or pieza.suffix.lower() != ".stl":
                raise ValueError("Usar un STL posicionado del caso.")
        else:
            if tipo == "corona":
                if antagonista == nombre or antagonista not in {m["malla"] for m in caso["mallas"].values()}:
                    raise ValueError("Confirmá el antagonista.")
                ref = await motor("corona", malla=nombre, antagonista=antagonista,
                                  fdi=fdi, cascara="apex")
            else:
                previo = (CASO / preoperatorio).resolve(strict=True)
                if not previo.is_relative_to(CASO) or previo.suffix.lower() not in {".stl", ".ply"}:
                    raise ValueError("Falta el escaneo previo del caso.")
                ref = await motor("registrar_preop", malla=nombre, ruta=str(previo))
            avisos.extend(ref.get("avisos", []))
            if not ref["aprueba"] or not ref.get("stl"):
                return {"etapa": "Referencia rechazada", "avisos": avisos, "aprueba_motor": False}
            pieza = base / ref["stl"]
        params = dict(tipo=tipo, espaciador_mm=espaciador_mm, espacio_margen_mm=espacio_margen_mm,
                      rampa_mm=rampa_mm, espesor_minimo_mm=espesor_minimo_mm)
        pedido = json.dumps(dict(**params, eje=eje, margen=margen["puntos_mm"],
                                 arcada=str(arcada), pieza=str(pieza)), allow_nan=False)
        cli = await asyncio.create_subprocess_exec(
            str(exe), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE)
        try:
            out, err = await asyncio.wait_for(cli.communicate(pedido.encode()), 180)
        finally:
            if cli.returncode is None:
                cli.kill()
                await cli.wait()
        if cli.returncode:
            raise ValueError(err.decode(errors="replace")[-1000:])
        datos = await motor("medir_solido", malla=nombre, **params, **json.loads(out))
        resultado = propuesta(datos, avisos, "Borrador sin ajuste oclusal")
        resultado["mediciones"] = {k: v for k, v in datos.items()
                                    if k not in {"archivo", "stl", "procedencia"}}
        return resultado


if __name__ == "__main__":
    if EMPAQUETADO:
        # El SDK envuelve y cierra el búfer de salida. El lanzador lo vuelve a
        # vaciar al salir, así que le reservamos su descriptor original.
        original = sys.stdout
        try:
            sys.stdout = os.fdopen(os.dup(original.fileno()), "w", encoding="utf-8")
            app.run(transport="stdio")
        finally:
            sys.stdout = original
    else:
        app.run(transport="streamable-http" if "--http" in sys.argv else "stdio")
