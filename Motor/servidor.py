"""El Motor como proceso vivo — una línea JSON entra, una línea JSON sale.

    ../.venv/bin/python Motor/servidor.py --salida /tmp/caso

    {"id": 1, "op": "catalogar", "args": {"carpeta": "…/001_ios"}}
    {"id": 1, "ok": true, "resultado": {…}}

═══ POR QUÉ UN PROCESO Y NO UN COMANDO POR LLAMADA ═══

Porque el estado pesa. Voxelizar una corona a 0,05 mm son millones de celdas y varios GB; si
cada cambio de parámetro arrancara un intérprete y volviera a leer el STL, el diseño dejaría
de ser interactivo. El proceso se levanta una vez con la ventana y se muere con ella.

═══ POR QUÉ NO HAY UN SERVIDOR HTTP ACÁ ═══

Un puerto abierto en la máquina de un consultorio es superficie de ataque que no hace falta.
El `Desktop/` (Tauri) lo arranca como proceso hijo y le habla por las tuberías, que mueren
con la ventana sin dejar nada colgado. En desarrollo el que lo arranca es el plugin de Vite
—`Frontend/vite/motor.ts`— y lo atiende dentro de SU puerto, que ya estaba abierto igual.

═══ EL CABLE ES stdout, ASÍ QUE NADIE MÁS PUEDE ESCRIBIR AHÍ ═══

trimesh, numpy y scipy imprimen avisos, y algunos lo hacen desde C directamente sobre el
descriptor 1, donde `sys.stdout = …` no llega. Un solo `Warning:` en el medio de la línea
rompe el `JSON.parse` del otro lado y el síntoma que se ve es «el CAD se colgó».

Se resuelve una vez, acá abajo: se duplica el descriptor 1 a uno privado —ése es el cable— y
el 1 se apunta al 2. Todo lo que cualquier módulo imprima, hoy o dentro de un año, cae en
stderr, que es donde se lee cuando algo anda mal.

═══ LO QUE NO VIAJA POR EL CABLE ═══

**Geometría.** Una grilla de 9,5 M de vóxeles convertida a lista de Python son cientos de MB
de RAM antes siquiera de empezar a serializar. Las mallas se escriben a disco —`.drc`— y por
el cable va la ruta. `_plano` se NIEGA a serializar un arreglo grande en vez de intentarlo:
el día que alguien agregue una operación que devuelva un `Solido`, el error va a decir qué
campo fue, y no va a ser la laptop clavada durante dos minutos.

═══ QUÉ DEVUELVE ═══

El diccionario del módulo, tal cual. No se reformatea, no se traduce, no se resume: los
módulos ya devuelven `aprueba`, `avisos` en castellano con la consecuencia clínica, los
números medidos y la `fuente` de cada uno. Escribir un aviso dos veces garantiza que un día
digan cosas distintas, y la que se leería sería la copia.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import traceback

import numpy as np
from distancia import mas_cercano

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Se duplica ANTES de tocar nada: después del `dup2` el descriptor 1 ya no es el cable.
_CABLE = os.fdopen(os.dup(1), "w", buffering=1, encoding="utf-8")
os.dup2(2, 1)
sys.stdout = sys.stderr

#: Cuántos números tolera una respuesta. Una línea de margen son ~300 puntos (900 números) y
#: un contorno denso ~20 mil. Un `Solido` son millones: eso es el error que este límite ataja.
LIMITE_NUMEROS = 200_000


def _plano(x, presupuesto: list[int], donde: str = "resultado"):
    """numpy → JSON, con el tamaño vigilado.

    Los no-finitos van a `null` y no a `NaN`: `NaN` no es JSON válido y hace explotar el
    `JSON.parse` del otro lado con un error que no menciona el número que lo causó.

    `donde` es la ruta del campo dentro de la respuesta, y no es adorno: sin ella el rechazo
    por tamaño decía «un arreglo de 27 M de números» sin decir cuál, y en un diccionario de
    quince claves eso es empezar a buscar de cero. Lo pidió esta misma prueba.
    """
    if isinstance(x, np.ndarray):
        if x.size > presupuesto[0]:
            raise ValueError(
                f"«{donde}»: un arreglo de {x.size} números no viaja por el cable (quedan "
                f"{presupuesto[0]}). La geometría se escribe a disco y se manda la ruta.")
        presupuesto[0] -= int(x.size)
        return _plano(x.tolist(), presupuesto, donde)
    if isinstance(x, dict):
        return {str(k): _plano(v, presupuesto, f"{donde}.{k}") for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plano(v, presupuesto, f"{donde}[{i}]") for i, v in enumerate(x)]
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        f = float(x)
        return f if math.isfinite(f) else None
    return x


OPERACIONES: dict = {}


def operacion(nombre: str, resumen: str):
    def deco(f):
        OPERACIONES[nombre] = (f, resumen)
        return f
    return deco


# ══ LAS OPERACIONES ════════════════════════════════════════════════════════════════════════

@operacion("capacidades", "qué sabe hacer este Motor, hoy")
def _capacidades(estado, a):
    """La pantalla PREGUNTA qué hay puenteado en vez de suponerlo.

    Sin esto, la lista de lo que anda vive escrita en el front y se desactualiza sola: se
    puentea un paso, nadie se acuerda de sacar el cartel, y la pantalla miente al revés.
    """
    return {
        "operaciones": {n: r for n, (_, r) in sorted(OPERACIONES.items())},
        "python": sys.version.split()[0],
        "salida": estado["salida"],
        # Qué hay cargado. Sirve para depurar —«¿por qué el paso siguiente no encuentra la
        # arcada?»— y es la única forma de comprobar desde afuera que el estado sobrevive
        # entre llamadas, que es la razón de que esto sea un proceso y no un comando.
        "mallas_en_memoria": sorted(estado["mallas"]),
        "margenes_en_memoria": sorted(estado["margenes"]),
        # para el pedido de «Enviar»: el material se elige de esta lista, no se tipea (`exportar_caso.MATERIALES`)
        "materiales_laboratorio": list(__import__("exportar_caso").MATERIALES),
    }


@operacion("ayuda", "cómo se usa una operación: qué hace, qué argumentos lee y su fila en docs/general-protocolo.md")
def _ayuda(estado, a):
    """Para quien le habla al Motor sin la pantalla (el conector del chat): la explicación sale del código y de la
    documentación, no de una copia escrita aparte que se desactualiza.

    Los argumentos son los que la operación LEE de `a` —`a["x"]` es obligatorio; `a.get("x", d)` o `"x" in a`,
    opcional con lo que vale si falta—, incluidos los que lee una función de este archivo a la que le pasa `a`. Es lo
    que el código pide, no lo que tiene sentido clínico mandar: eso lo dicen `explicacion` y `protocolo`."""
    import inspect
    op = a["op"]
    if op not in OPERACIONES:
        raise ValueError(f"«{op}» no es una operación de este Motor")
    f, resumen = OPERACIONES[op]
    return {"op": op, "resumen": resumen, "argumentos": _argumentos_de(f.__name__),
            "explicacion": inspect.getdoc(f), "protocolo": _fila_protocolo(op)}


def _fuente_propia() -> str:
    # congelado (PyInstaller), servidor.py va como dato al lado (Desktop/motor.spec)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "servidor.py"), encoding="utf-8") as fh:
        return fh.read()


def _argumentos_de(nombre: str, param: str = "a", vistos: set | None = None) -> list[dict]:
    import ast
    arbol = ast.parse(_fuente_propia())
    funciones = {n.name: n for n in arbol.body if isinstance(n, ast.FunctionDef)}
    vistos = vistos if vistos is not None else set()
    if nombre in vistos or nombre not in funciones:
        return []
    vistos.add(nombre)
    args: dict[str, dict] = {}

    def anotar(k, obligatorio, por_defecto=None):
        previo = args.get(k)
        # leído con [] en algún lado y con .get en otro: manda el .get (si falta no revienta)
        if previo is None or (previo["obligatorio"] and not obligatorio):
            args[k] = {"nombre": k, "obligatorio": obligatorio, **({} if obligatorio else {"si_falta": por_defecto})}

    for n in ast.walk(funciones[nombre]):
        if (isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id == param
                and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str)):
            anotar(n.slice.value, True)
        elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get"
              and isinstance(n.func.value, ast.Name) and n.func.value.id == param
              and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
            anotar(n.args[0].value, False, ast.unparse(n.args[1]) if len(n.args) > 1 else "None")
        elif (isinstance(n, ast.Compare) and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str)
              and len(n.comparators) == 1 and isinstance(n.comparators[0], ast.Name) and n.comparators[0].id == param):
            anotar(n.left.value, False, "None")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funciones:
            # `a` pasado a otra función de este archivo: lo que lea ella también lo pide la operación
            g = funciones[n.func.id]
            for i, x in enumerate(n.args):
                if isinstance(x, ast.Name) and x.id == param and i < len(g.args.args):
                    for d in _argumentos_de(g.name, g.args.args[i].arg, vistos):
                        anotar(d["nombre"], d["obligatorio"], d.get("si_falta"))
    return sorted(args.values(), key=lambda d: (not d["obligatorio"], d["nombre"]))


def _fila_protocolo(op: str) -> str | None:
    aqui = os.path.dirname(os.path.abspath(__file__))
    for ruta in (os.path.join(aqui, "general-protocolo.md"), os.path.join(aqui, "..", "docs", "general-protocolo.md")):
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as fh:
                for linea in fh:
                    # la primera celda puede nombrar varias: «| `ferula_propuesta` · `ferula` | …»
                    celdas = linea.split("|")
                    if len(celdas) > 3 and f"`{op}`" in [c.strip() for c in celdas[1].split("·")]:
                        return "|".join(celdas[2:-1]).strip()
            return None
    return None


@operacion("mirar", "una imagen PNG de las mallas cargadas y los archivos del caso, desde donde se pida, con los márgenes encima — mirar.pintar")
def _mirar(estado, a):
    """Para el asistente del chat, que no ve la pantalla. `capas`: [{malla | archivo, como?}] —`malla` es una cargada
    (`abrir_malla`), `archivo` uno de la carpeta de salida (lo que escribió el Motor: .drc, .stl, .ply)—; `como`
    (escaneo · pieza · antagonista) elige el color: si falta, una malla es escaneo y un archivo, pieza. `desde`: un
    vector [x, y, z] (de dónde se mira, en el marco del escaneo) o «oclusal» / «apical», que salen de la primera
    malla con `caso.oclusal_de_la_arcada` y se niegan si no es una arcada completa con su borde; con ellos, si falta
    `arriba`, arriba quedan los incisivos (`adelante` de `caso.geometria_arcada`). `arriba` (vector, opcional): qué
    queda arriba en la imagen. `margenes`: nombres de mallas cuyo margen guardado se dibuja encima;
    `lineas`: listas de puntos [x, y, z] que también. `encuadre`: el nombre de una capa para acercarse a ella (si
    falta, entran todas). `px`: el lado de la imagen (768 si falta).

    Proyección sin perspectiva: `mm_por_px` vale en toda la imagen. Es para mirar; no mide nada."""
    import mirar
    capas, puntos_de = [], {}
    for c in a["capas"]:
        if c.get("malla"):
            nombre = str(c["malla"])
            if nombre not in estado["mallas"]:
                raise ValueError(f"«{nombre}» no está cargada: abrila con abrir_malla")
            V, F = (np.asarray(x) for x in estado["mallas"][nombre][:2])
            como = c.get("como") or "escaneo"
        elif c.get("archivo"):
            nombre = os.path.basename(str(c["archivo"]))
            V, F = _leer_archivo_de_salida(estado, nombre)
            como = c.get("como") or "pieza"
        else:
            raise ValueError("cada capa lleva `malla` (una cargada) o `archivo` (uno de la carpeta de salida)")
        if como not in mirar.COLORES or como == "linea":
            raise ValueError(f"`como` es escaneo, pieza o antagonista; no «{como}»")
        capas.append((V, F, mirar.COLORES[como]))
        puntos_de[nombre] = V
    desde = a.get("desde", "oclusal")
    if isinstance(desde, str):
        if desde not in ("oclusal", "apical"):
            raise ValueError(f"`desde` es un vector [x, y, z], «oclusal» o «apical»; no «{desde}»")
        from caso import geometria_arcada, oclusal_de_la_arcada
        oc = oclusal_de_la_arcada(capas[0][0], capas[0][1])
        desde = oc if desde == "oclusal" else -oc
        if a.get("arriba") is None:  # los incisivos arriba, como se mira una arcada
            a = {**a, "arriba": geometria_arcada(capas[0][0], capas[0][1])["adelante"]}
    lineas = [(np.asarray(estado["margenes"][m], float), mirar.COLORES["linea"]) for m in a.get("margenes") or []
              if m in estado["margenes"]]
    faltan = [m for m in a.get("margenes") or [] if m not in estado["margenes"]]
    lineas += [(np.asarray(l, float), mirar.COLORES["linea"]) for l in a.get("lineas") or []]
    encuadre = a.get("encuadre")
    if encuadre is not None and encuadre not in puntos_de:
        raise ValueError(f"`encuadre` es el nombre de una de las capas ({', '.join(puntos_de)}); no «{encuadre}»")
    r = mirar.pintar(capas, desde, a.get("arriba"), lineas, puntos_de[encuadre] if encuadre else None, a.get("px", 768))
    estado["miradas"] = estado.get("miradas", 0) + 1
    archivo = f"mirar_{estado['miradas']}.png"
    with open(os.path.join(estado["salida"], archivo), "wb") as fh:
        fh.write(mirar.png(r.pop("imagen")))
    avisos = [f"«{m}» no tiene margen guardado: no se dibuja" for m in faltan]
    return {"imagen": archivo, **r, "avisos": avisos}


def _leer_archivo_de_salida(estado, nombre: str):
    ruta = os.path.join(estado["salida"], nombre)
    if not os.path.isfile(ruta):
        raise ValueError(f"«{nombre}» no está en la carpeta de salida del CAD")
    if nombre.lower().endswith(".drc"):
        import DracoPy
        with open(ruta, "rb") as fh:
            m = DracoPy.decode(fh.read())
        return np.asarray(m.points, float).reshape(-1, 3), np.asarray(m.faces, np.int64).reshape(-1, 3)
    import trimesh
    m = trimesh.load(ruta, force="mesh", process=False)
    return np.asarray(m.vertices, float), np.asarray(m.faces, np.int64)


@operacion("catalogar", "qué es cada archivo de una carpeta — piezas_caso.catalogar")
def _catalogar(estado, a):
    from dataclasses import asdict

    from piezas_caso import catalogar

    # `~` se expande acá porque del otro lado hay un navegador: no puede completar rutas ni
    # sabe cuál es el home. Escribir la ruta a mano es lo único que se puede hacer hoy, y
    # `~/Desktop/…` es lo que uno escribe.
    res = catalogar(os.path.expanduser(a["carpeta"]),
                    con_geometria=bool(a.get("con_geometria", True)))
    # `Pieza` es un dataclass sin geometría adentro —rutas, roles y medidas escalares—, así
    # que `asdict` es seguro acá. NO se hace en general: `asdict` sobre un `Solido` copiaría
    # la grilla entera antes de que el límite del cable llegue a verla.
    plano = dict(res)
    for k in ("identificadas", "sin_identificar"):
        plano[k] = [{**asdict(p), "etiqueta": p.etiqueta,
                     "archivo": os.path.basename(p.ruta)} for p in res[k]]
    # Si la carpeta trae archivos de proyecto de otro CAD: qué se hace en cada pieza, ejes y márgenes ya marcados,
    # comprobados contra sus escaneos (`caso_externo`). Un XML roto no tumba el catálogo: se dice.
    from caso_externo import leer as leer_proyecto
    try:
        plano["proyecto"] = leer_proyecto(os.path.expanduser(a["carpeta"]))
    except ValueError as e:
        plano["proyecto"] = {"piezas": [], "escaneos": [], "construidos": [], "implantes": [], "parciales": [], "color_por_defecto": "",
                             "fuentes": [], "avisos": [str(e)]}
    # Un escaneo de cuadrante cae en la banda de área de la mordida y el veto lo deja sin identificar. Si el proyecto
    # lo declara escaneo de trabajo Y un margen del proyecto está medido sobre su superficie, eso es evidencia
    # geométrica de qué es: se acepta, diciendo por qué. Sin margen medido encima, la declaración sola no alcanza.
    pro = plano["proyecto"]
    if pro:
        sobre = {}
        for q in pro["piezas"]:
            if q["margen"] and q["escaneo"]:
                sobre.setdefault(q["escaneo"], []).append(q["fdi"])
        for q in list(plano["sin_identificar"]):
            if q["archivo"] in sobre and q.get("rol") and not any(a.startswith("AMBIGUO") for a in q["avisos"]):
                q["origen"] = "proyecto"
                q["avisos"].append(f"El proyecto lo declara escaneo de trabajo y el margen de "
                                   f"{', '.join(map(str, sobre[q['archivo']]))} está medido sobre su superficie: se "
                                   f"acepta como {q['etiqueta']} (un escaneo parcial mide menos que una arcada entera).")
                plano["sin_identificar"].remove(q)
                plano["identificadas"].append(q)
    return plano


def _colores_del_escaneo(cruda, v: np.ndarray):
    """El color del escaneo, uno por vértice de la malla SOLDADA, y de dónde salió: por vértice (PLY/OBJ con color) o de la
    textura (la imagen que nombra el archivo, muestreada en las coordenadas de cada vértice). Para ver: el color no entra
    en ninguna medida. Cada vértice soldado toma el de un vértice crudo en su mismo lugar (soldar no mueve nada)."""
    vis = getattr(cruda, "visual", None)
    kind = getattr(vis, "kind", None)
    if kind == "texture":
        if getattr(getattr(vis, "material", None), "image", None) is None:
            return None, None, ["el escaneo nombra una textura que no está en la carpeta: se ve sin color."]
        crudos, de = vis.to_color().vertex_colors, "textura"
    elif kind == "vertex":
        crudos, de = vis.vertex_colors, "vértices"
    else:
        return None, None, []
    crudos = np.asarray(crudos)[:, :3].astype(np.uint8)
    if len(crudos) != len(cruda.vertices) or len(np.unique(crudos, axis=0)) < 2:
        return None, None, []          # un solo color para todo (el gris por defecto de muchos exportadores) no es color
    from scipy.spatial import cKDTree
    _, idx = cKDTree(np.asarray(cruda.vertices, float)).query(v)
    return crudos[idx], de, []


def _colores_para(estado, nombre: str, V: np.ndarray, rigido: bool = False):
    """El color de `nombre` para su malla de ahora `V`. Con `rigido` (la misma malla movida entera) es el mismo vértice a
    vértice; si no (saneada, editada), cada vértice toma el del vértice de antes más cercano. Queda guardado para V."""
    g = estado.get("colores", {}).get(nombre)
    if g is None:
        return None
    Vc, C = g
    if not (rigido and len(Vc) == len(V)):
        from scipy.spatial import cKDTree
        C = C[cKDTree(Vc).query(np.asarray(V, float))[1]]
    estado["colores"][nombre] = (np.asarray(V, float), C)
    return C


def _stl_de_trabajo(estado, nombre: str, sufijo: str = "") -> str:
    """La malla de TRABAJO (la soldada y, si se saneó, la saneada) como STL binario en la salida, para el navegador.

    El margen de Apex (`Geometria/`, en WebAssembly) necesita la malla entera y en las mismas coordenadas que la del
    Motor: la vista Draco está cuantizada y sirve para mirar, no para trazar. Se escribe cada vez que la malla en memoria
    cambia (abrir, sanear), así el navegador nunca traza sobre otra superficie que la que va a validar `fijar_margen`."""
    from exportar_stl import escribir_stl
    v, f = estado["mallas"][nombre]
    archivo = nombre + sufijo + ".trabajo.stl"
    with open(os.path.join(estado["salida"], archivo), "wb") as fh:
        fh.write(escribir_stl(v, f, nombre))
    return archivo


@operacion("abrir_malla", "carga un STL/PLY, lo deja en memoria y devuelve un .drc para ver")
def _abrir_malla(estado, a):
    """Carga la malla UNA vez y la deja en el estado; al front le manda una copia para ver.

    ═══ SE SUELDAN LOS VÉRTICES, Y NO ES COSMÉTICA ═══

    Un STL **no tiene conectividad**: guarda triángulos sueltos, cada uno con sus tres
    vértices propios. `001_UpperJawScan.stl` trae 631.512 vértices para 210.504 caras, o sea
    tres por cara y ningún vecino compartido. Sobre eso, cualquier algoritmo que camine por la
    superficie —la geodésica del margen, la primera— falla con
    *«vertices lie on disconnected components»*, porque para el grafo de la malla **cada
    triángulo es una isla**.

    Soldar no mueve nada: se verifica que el desplazamiento máximo sea 0, y se informa. Lo que
    sí cambia es la cuenta de vértices, y por eso van las dos.

    ═══ LA COPIA QUE SE VE NO ES LA MALLA DE TRABAJO ═══

    Draco cuantiza posiciones, así que llamarla «la malla» sin decir cuánto movió es
    exactamente el error que `exportar_draco` existe para no cometer. El error medido va en la
    respuesta. Para el margen no molesta —11 µm contra 1 mm de enganche— pero eso es una
    conclusión, no una excusa para no decirlo.
    """
    import trimesh

    from exportar_draco import codificar

    ruta = os.path.expanduser(a["ruta"])
    cruda = trimesh.load(ruta, process=False)
    m = trimesh.load(ruta, process=True)
    v = np.asarray(m.vertices, np.float64)
    f = np.asarray(m.faces, np.int64)

    from scipy.spatial import cKDTree
    corrido = float(cKDTree(v).query(np.asarray(cruda.vertices, float))[0].max())
    if corrido > 0.0:
        raise ValueError(
            f"soldar movió un vértice {corrido*1000:.1f} µm. Soldar tiene que ser sólo unir "
            f"vértices que ya estaban en el mismo lugar; si mueve algo, cambia la geometría "
            f"que se va a medir.")
    # Se cuentan sobre la adyacencia de caras y NO con `m.split()`: split reconstruye una
    # malla por pedazo y devolvía **más caras que la malla entera** (39.293 de 39.285), porque
    # duplica las que tocan una arista no-manifold. Un número imposible en pantalla vale menos
    # que ninguno.
    from trimesh.graph import connected_components
    trozos = sorted((len(c) for c in connected_components(
        m.face_adjacency, nodes=np.arange(len(f)))), reverse=True)

    # `nombre` opcional: dos archivos que se llaman igual (las arcadas de dos pilares) no se pisan en el estado
    nombre = str(a.get("nombre") or os.path.splitext(os.path.basename(ruta))[0])
    colores, color_de, avisos_color = _colores_del_escaneo(cruda, v)
    if colores is None:
        estado.setdefault("colores", {}).pop(nombre, None)
    else:
        estado.setdefault("colores", {})[nombre] = (v, colores)
    c = codificar(v, f, tolerancia_mm=float(a.get("tolerancia_mm", 0.02)), colores=colores)
    destino = os.path.join(estado["salida"], nombre + ".drc")
    with open(destino, "wb") as fh:
        fh.write(c.datos)

    estado["mallas"][nombre] = (v, f)
    # Volver a abrir descarta el saneado anterior: la malla en memoria vuelve a ser la del archivo.
    estado.setdefault("saneado", {}).pop(nombre, None)
    # y las ediciones a mano: la malla vuelve a ser el archivo, sin nada que deshacer
    estado.setdefault("editadas", set()).discard(nombre)
    estado.setdefault("historial", {}).pop(nombre, None)
    estado.setdefault("ediciones", {}).pop(nombre, None)
    # y las piezas diseñadas sobre la anterior con ese nombre (`piezas`): si no, «Enviar» las mandaría sin que la
    # pantalla las muestre
    estado.get("piezas", {}).pop(nombre, None)
    estado.get("oclusiones_piezas", {}).pop(nombre, None)
    # El hash se toma AL CARGAR: si el archivo cambia después, el caso tiene que describir el que está en memoria.
    from caso import sha256_archivo
    estado.setdefault("rutas", {})[nombre] = {"ruta": ruta, "sha256": sha256_archivo(ruta)}
    lo, hi = v.min(0), v.max(0)
    return {
        "malla": nombre,
        "archivo": os.path.basename(destino),
        # La malla de trabajo entera, para el margen de Apex en el navegador (`_stl_de_trabajo`).
        "stl": _stl_de_trabajo(estado, nombre),
        "vertices": int(len(v)),
        "vertices_sin_soldar": int(len(cruda.vertices)),
        "triangulos": int(len(f)),
        # CUÁNTOS PEDAZOS SUELTOS. Un escaneo real no viene de una pieza: éste tiene 13, de los
        # cuales uno tiene el 99,95 % de las caras y los otros doce son migas de 7 a 24 caras,
        # ruido del escáner. Importa porque **entre dos pedazos no hay geodésica**: un anclaje
        # que caiga en una miga rompe el margen, y hay que poder decir por qué.
        "pedazos": len(trozos),
        "caras_del_pedazo_mayor": trozos[0] if trozos else 0,
        "caja_mm": _plano(hi - lo, [64]),
        "centro_mm": _plano((hi + lo) / 2.0, [64]),
        "vista_error_max_mm": float(c.error_max_mm),
        "vista_bits": int(c.bits),
        "fuente_vista": f"Draco a {c.bits} bits, error medido decodificando",
        # el color del escaneo, si trae: de dónde salió (sólo para ver)
        "color": color_de,
        "avisos": avisos_color,
    }


def _sanear_en_memoria(estado, nombre: str, umbrales=None, con_margen: bool = True) -> dict:
    """Sanea la malla `nombre` desde su ARCHIVO crudo (el que se hasheó al cargarla) y la reemplaza en memoria.

    Desde el archivo y no desde la malla en memoria: `abrir_malla` ya soldó y trimesh quitó los no-finitos en
    silencio, y el reporte tiene que contar lo que vino. Si el archivo cambió desde que se cargó, no se sanea otra
    cosa: se niega."""
    from caso import procedencia, sha256_archivo
    from sanear_escaneo import leer, sanear

    ruta = estado["rutas"][nombre]["ruta"]
    if sha256_archivo(ruta) != estado["rutas"][nombre]["sha256"]:
        raise ValueError(f"«{nombre}» cambió en disco desde que se cargó: se vuelve a abrir antes de sanear.")
    margen = estado["margenes"].get(nombre) if con_margen else None
    rep = sanear(*leer(ruta), margen=margen, umbrales=umbrales)
    V, F = rep.pop("vertices"), rep.pop("caras")
    huella = hashlib.sha256(np.ascontiguousarray(V, np.float64).tobytes()
                            + np.ascontiguousarray(F, np.int64).tobytes()).hexdigest()
    if rep["antes"]["valida"]:
        estado["mallas"][nombre] = (V, F)
    # LO QUE VA AL CASO: con qué umbrales, qué se hizo y qué quedó, y la huella del resultado. Al reabrir se sanea de
    # nuevo con lo mismo y se compara la huella; los C se vuelven a advertir.
    estado.setdefault("saneado", {})[nombre] = {
        "procedencia": procedencia("sanear_escaneo"), "umbrales": rep["umbrales"], "con_margen": margen is not None,
        "sha256_resultado": huella, "aprueba": rep["aprueba"], "requiere_confirmacion": rep["requiere_confirmacion"],
        "hallazgos": rep["hallazgos"], "pasos": rep["pasos"]}
    rep["sha256_resultado"] = huella
    return rep


@operacion("sanear_malla", "revisa una malla cargada, la repara en pasos explícitos y la reemplaza — sanear_escaneo")
def _sanear_malla(estado, a):
    """El reporte de `sanear_escaneo.sanear`, tal cual, y la malla saneada queda en memoria (con su `.drc` nuevo).

    `antagonista` (otra malla cargada, ya saneada o no) agrega cuánto se meten una en la otra y si sus oclusales se
    miran. `umbrales`: {nombre: {"valor", "fuente"}}; sin fuente, se niega. Si ya hay margen sobre esta malla, la zona
    del margen queda protegida."""
    from exportar_draco import codificar
    from sanear_escaneo import diagnosticar, enfrentadas, entre_arcadas, umbrales_con_fuente

    nombre, ant = a["malla"], a.get("antagonista")
    for n in (nombre, ant):
        if n is not None and n not in estado["mallas"]:
            return {"aprueba": False, "avisos": [f"«{n}» no está cargada. Se carga con `abrir_malla`."]}
    try:
        u, _ = umbrales_con_fuente(a.get("umbrales"))
        rep = _sanear_en_memoria(estado, nombre, a.get("umbrales"))
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    V, F = estado["mallas"][nombre]
    c = codificar(V, F, tolerancia_mm=float(a.get("tolerancia_mm", 0.02)), colores=_colores_para(estado, nombre, V))
    destino = os.path.join(estado["salida"], nombre + ".drc")
    with open(destino, "wb") as fh:
        fh.write(c.datos)
    rep.update({"malla": nombre, "archivo": os.path.basename(destino), "vista_error_max_mm": float(c.error_max_mm),
                # La malla en memoria cambió: el STL de trabajo del navegador también (`_stl_de_trabajo`).
                "stl": _stl_de_trabajo(estado, nombre)})
    if ant is not None and rep["antes"]["valida"]:
        Va, Fa = estado["mallas"][ant]
        e = entre_arcadas(V, F, Va, Fa, u)
        e["enfrentadas"] = enfrentadas(rep["despues"]["orientacion"],
                                       diagnosticar(Va, Fa, u=u, con_autointersecciones=False)["orientacion"], V, Va)
        rep["entre_arcadas"] = e
        if e["nivel"] == "C":
            rep["requiere_confirmacion"] = True
        if e["enfrentadas"]["confirma"] is False:
            rep["requiere_confirmacion"] = True
            e["texto"] += (" Además, las oclusales NO se miran: el par está mal registrado o una arcada está "
                           "espejada.")
    return rep


def _vista_de_malla(estado, nombre: str, tolerancia_mm: float = 0.02) -> dict:
    """La copia para ver (`.drc`) y el STL de trabajo de una malla en memoria, con lo que se cuenta al abrirla.

    Con un número de versión en el nombre: la malla cambió y el navegador no puede creer que es el mismo archivo (lo
    tendría en su caché y seguiría mostrando el de antes)."""
    from exportar_draco import codificar
    from trimesh.graph import connected_components
    import trimesh

    v, f = estado["mallas"][nombre]
    k = estado.setdefault("versiones", {})[nombre] = estado.setdefault("versiones", {}).get(nombre, 0) + 1
    c = codificar(v, f, tolerancia_mm=tolerancia_mm, colores=_colores_para(estado, nombre, v))
    destino = os.path.join(estado["salida"], f"{nombre}.v{k}.drc")
    with open(destino, "wb") as fh:
        fh.write(c.datos)
    m = trimesh.Trimesh(v, f, process=False)
    trozos = sorted((len(x) for x in connected_components(m.face_adjacency, nodes=np.arange(len(f)))), reverse=True)
    lo, hi = v.min(0), v.max(0)
    return {"malla": nombre, "archivo": os.path.basename(destino), "stl": _stl_de_trabajo(estado, nombre, f".v{k}"),
            "vertices": int(len(v)), "vertices_sin_soldar": int(len(v)), "triangulos": int(len(f)),
            "pedazos": len(trozos), "caras_del_pedazo_mayor": trozos[0] if trozos else 0,
            "caja_mm": _plano(hi - lo, [64]), "centro_mm": _plano((hi + lo) / 2.0, [64]),
            "vista_error_max_mm": float(c.error_max_mm), "vista_bits": int(c.bits),
            "fuente_vista": f"Draco a {c.bits} bits, error medido decodificando"}


@operacion("editar_malla", "edita a mano una malla cargada: borrar, recortar, separar, cerrar agujeros, puente, alisar, deshacer — editar_malla")
def _editar_malla(estado, a):
    """`accion`: contar (sólo mira: cuántas caras y una muestra para pintarlas) | borrar | recortar (quedarse con lo
    marcado) | separar (lo marcado a otra malla) | cerrar_agujeros | alisar (`iteraciones` 1–100: Taubin sólo en lo marcado, el
    contorno quieto) | puente (`puntos`: el primero y el último sobre el mismo borde; cierra el
    tramo más corto entre ellos y los del medio, si hay, son la curva del borde nuevo; si no, la cuerda) | quitar_pedazos (`max_caras`: los sueltos de menos
    de N triángulos; el mayor nunca) | deshacer. La selección: `poligono` ([[x, y]] en pantalla normalizada −1..1) + `matriz` (16 números,
    `Matrix4.elements` de proyección × vista × mundo de la malla) + `solo_visible` (por defecto sí), o `punto` (un clic:
    el pedazo suelto entero). `cerrar_agujeros` sin selección pide `max_diametro_mm`.

    Editar reemplaza la malla en memoria: el margen trazado sobre ella deja de valer (la curva son vértices de otra
    superficie) y se borra, como el saneado. La respuesta es la de `abrir_malla` más lo que se hizo."""
    from editar_malla import alisar, cerrar_agujeros, puente, pedazos_chicos, quedarse, seleccionar_componente, seleccionar_poligono

    nombre, accion = a["malla"], a.get("accion")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    historial = estado.setdefault("historial", {}).setdefault(nombre, [])
    V, F = estado["mallas"][nombre]
    hecho: dict = {"accion": accion}
    try:
        if accion == "deshacer":
            if not historial:
                return {"aprueba": False, "avisos": ["no hay nada para deshacer"]}
            estado["mallas"][nombre] = historial.pop()
        else:
            if "poligono" in a:
                sel = seleccionar_poligono(V, F, a["poligono"], a["matriz"], bool(a.get("solo_visible", True)))
            elif "punto" in a:
                sel = seleccionar_componente(V, F, a["punto"])
            else:
                sel = None
            if accion == "quitar_pedazos":
                mc = a.get("max_caras")
                if not mc or int(mc) < 1:
                    return {"aprueba": False, "avisos": ["hace falta el tamaño: se quitan los pedazos de menos de N triángulos"]}
                sel = pedazos_chicos(V, F, int(mc))
                if not sel.any():
                    return {"aprueba": False, "avisos": [f"no hay pedazos sueltos de menos de {int(mc)} triángulos"]}
                accion = "borrar"
            if accion == "contar":
                # sólo mirar: cuántas caras y una muestra de sus centros (coordenadas de la malla) para pintarlas
                n = int(sel.sum()) if sel is not None else 0
                c = V[F[sel]].mean(1) if n else np.zeros((0, 3))
                paso = max(1, n // 4000)
                return {"aprueba": n > 0, "avisos": [] if n else ["la selección está vacía"], "caras_marcadas": n,
                        "puntos": c[::paso].round(3).tolist()}
            if accion in ("borrar", "recortar", "separar", "alisar"):
                if sel is None or not sel.any():
                    return {"aprueba": False, "avisos": ["la selección está vacía: no se tocó nada"]}
                hecho["caras_marcadas"] = int(sel.sum())
            if accion == "borrar":
                nueva = quedarse(V, F, ~sel)
            elif accion == "recortar":
                nueva = quedarse(V, F, sel)
            elif accion == "separar":
                parte = a.get("nombre_parte") or f"{nombre}_parte{len([k for k in estado['mallas'] if k.startswith(nombre + '_parte')]) + 1}"
                estado["mallas"][parte] = quedarse(V, F, sel)
                hecho["parte"] = _vista_de_malla(estado, parte)
                nueva = quedarse(V, F, ~sel)
            elif accion == "puente":
                pts = a.get("puntos") or []
                if len(pts) < 2:
                    return {"aprueba": False, "avisos": ["el puente necesita dos clics sobre el borde"]}
                *nueva, hecho["puente"] = puente(V, F, pts[0], pts[-1], curva=pts[1:-1] or None)
            elif accion == "alisar":
                Vn, hecho["alisado"] = alisar(V, F, sel, int(a.get("iteraciones") or 0))
                nueva = (Vn, F)
            elif accion == "cerrar_agujeros":
                if sel is not None and not sel.any():
                    return {"aprueba": False, "avisos": ["la selección está vacía: no se tocó nada"]}
                *nueva, rep = cerrar_agujeros(V, F, sel, a.get("max_diametro_mm"))
                hecho["agujeros"] = rep
                if not rep["cerrados"]:
                    resto = sorted(x["diametro_mm"] for x in rep["no_cerrados"] if "borde del escaneo" not in x["motivo"])
                    return {"aprueba": False, "agujeros": rep, "avisos": [
                        "no se cerró ningún agujero: " + (f"hay {len(resto)} además del borde del escaneo, el más chico de "
                                                           f"{resto[0]:.2f} mm" if resto else "sólo está el borde del escaneo, que no se cierra")]}
            else:
                return {"aprueba": False, "avisos": [f"acción desconocida: {accion!r}"]}
            historial.append((V, F))
            del historial[:-10]           # diez pasos: cada uno es la malla entera en memoria
            estado["mallas"][nombre] = tuple(nueva)
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    estado.setdefault("saneado", {}).pop(nombre, None)
    estado["margenes"].pop(nombre, None)
    # el caso referencia el ARCHIVO y su hash: una malla editada a mano ya no es ese archivo (ver `guardar_caso`)
    # la lista de ediciones va al caso al guardar (qué se le hizo a la malla del archivo)
    ediciones = estado.setdefault("ediciones", {}).setdefault(nombre, [])
    if accion == "deshacer":
        if ediciones:
            ediciones.pop()
    else:
        ediciones.append({k: (v["malla"] if k == "parte" else v) for k, v in hecho.items()}
                         | {"caras_antes": int(len(F)), "caras_despues": int(len(estado["mallas"][nombre][1]))})
    if accion == "deshacer" and not historial:
        estado.setdefault("editadas", set()).discard(nombre)
    else:
        estado.setdefault("editadas", set()).add(nombre)
    r = _vista_de_malla(estado, nombre)
    r.update({"aprueba": True, "avisos": [], "editado": hecho, "deshacer": len(historial),
              "caras_antes": int(len(F)), "caras_despues": r["triangulos"]})
    return r


@operacion("margen", "la línea de terminación como geodésica — linea_margen")
def _margen(estado, a):
    """La curva de terminación que pasa por los clics del profesional, sobre la superficie.

    ═══ QUÉ SE DEVUELVE Y POR QUÉ ═══

    No sólo la curva: **cuánto se movió cada clic al engancharlo** y **cuánto se despega de la
    malla**. Las dos son la diferencia entre una línea que sirve y una que a ojo se ve igual:

     · Si un clic se movió 0,8 mm, el profesional marcó una cosa y la curva pasa por otra.
     · Una curva que flota sobre el diente o se hunde adentro no recorta nada, y no se ve.

    Los umbrales son los del módulo —`TOLERANCIA_MM`, `AVISO_CORRIMIENTO_MM`—, no inventados
    acá.
    """
    from linea_margen import (AVISO_CORRIMIENTO_MM, TOLERANCIA_MM, autocruces, aviso_autocruce, enganchar,
                              linea_margen, quiebre, separacion_a_la_malla, suavizar_margen)

    nombre = a["malla"]
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [
            f"«{nombre}» no está cargada. Se carga con `abrir_malla`; el margen se traza sobre "
            f"la malla que está en memoria, no sobre el archivo."], "cotas": {}}
    v, f = estado["mallas"][nombre]

    clics = np.asarray(a["clics"], float)
    cerrada = bool(a.get("cerrada", True))
    try:
        anclajes, desplazado = enganchar(v, clics)
    except ValueError as e:
        # QUÉ CLIC FUE. El módulo se niega y explica por qué, pero un texto que dice «el clic
        # 3» obliga a contar bolitas en la pantalla. Se vuelve a medir sin tope —sólo para
        # informar; el que decide sigue siendo el guard del módulo— y se devuelve el índice,
        # que la pantalla usa para pintar ESE anclaje.
        #
        # Pasa de verdad y no es un caso raro: un escaneo recortado tiene triángulos
        # alargadísimos en el borde, y un clic que roza el contorno cae en el medio de uno.
        _, d = enganchar(v, clics, maximo_mm=float("inf"))
        return {"aprueba": False, "avisos": [str(e)], "clic_rechazado": int(np.argmax(d)),
                "distancia_mm": float(d.max()), "puntos": [], "anclajes": []}
    linea = linea_margen(v, f, anclajes, cerrada=cerrada)
    if a.get("suavizar", True):
        linea = suavizar_margen(linea, v, f)
    sep = separacion_a_la_malla(linea.puntos, v, f)
    q = quiebre(linea.puntos, cerrada=cerrada)
    cr = autocruces(linea.puntos) if cerrada else {"cruces": 0, "tramos": []}
    aprueba = bool(sep["dentro_tolerancia"]) and not cr["cruces"]
    suave = linea.procedencia.get("suavizado", {})
    # LA CURVA QUEDA EN EL ESTADO. El paso siguiente la necesita entera y recalcularla son
    # otros dos segundos; mandarla al navegador para que la devuelva sería pasear 429 puntos
    # por el cable para nada, y abriría la puerta a que vuelva una curva editada por fuera.
    # Una curva en ocho no queda: la corona no se recorta contra ella.
    if cr["cruces"]:
        estado["margenes"].pop(nombre, None)
    else:
        estado["margenes"][nombre] = linea.puntos

    avisos = [m for m in [aviso_autocruce(cr)] if m]
    if not sep["dentro_tolerancia"]:
        avisos.append(
            f"la curva se despega hasta {sep['max_mm']*1000:.0f} µm de la superficie, por "
            f"encima de los {TOLERANCIA_MM*1000:.0f} µm de tolerancia clínica. Una línea que "
            f"flota o se hunde no recorta nada, y a ojo se ve igual que una buena.")
    peor = float(desplazado.max()) if len(desplazado) else 0.0
    if peor > TOLERANCIA_MM:
        avisos.append(
            f"el clic más desviado se movió {peor*1000:.0f} µm hasta el vértice más cercano. "
            f"La curva pasa por donde está el vértice, no por donde marcaste.")
    if suave.get("aviso_corrimiento"):
        avisos.append(
            f"el suavizado corrió la curva hasta {suave['corrimiento_max_mm']*1000:.0f} µm, "
            f"por encima de {AVISO_CORRIMIENTO_MM*1000:.0f}. Eso NO es un defecto del "
            f"suavizado: está acotado por el temblor del trazo, así que mide lo tembloroso "
            f"que fue. Vale la pena mirar la curva antes de confirmarla.")

    return {
        "aprueba": aprueba,
        "avisos": avisos,
        "puntos": linea.puntos,
        "anclajes": v[linea.anclajes],
        "cerrada": cerrada,
        "largo_mm": linea.largo_mm,
        "separacion": sep,
        "quiebre": q,
        "autocruces": cr["cruces"],
        "enganche_max_mm": peor,
        "suavizado": suave,
        "procedencia": linea.procedencia,
    }


@operacion("fijar_margen", "valida y guarda un margen trazado en el navegador (código de Apex) — linea_margen")
def _fijar_margen(estado, a):
    """El margen que trazó el navegador con el código de Apex (`Geometria/`, `ControladorMargen`), VALIDADO acá.

    La curva viene de afuera, así que no se guarda sin medirla con lo mismo que la geodésica: cuánto se despega de la
    malla de trabajo (contra el triángulo más cercano, `TOLERANCIA_MM`) y cuánto dobla (`quiebre`). Los anclajes, cuánto
    quedaron de la superficie. Si no cumple, no queda en el estado: la corona no se apoya en una curva que flota.

    Medido el 05/12 en el banco (`docs/general-apex.md`, fase 1): la curva de Apex por 8 clics da menos de la mitad de
    error que la geodésica (89 contra 213 µm de media, sobre el muñón).
    """
    from linea_margen import TOLERANCIA_MM, autocruces, aviso_autocruce, quiebre, separacion_a_la_malla

    nombre = a["malla"]
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."], "puntos": [], "anclajes": []}
    v, f = estado["mallas"][nombre]
    puntos = np.asarray(a.get("puntos") or [], float).reshape(-1, 3)
    anclajes = np.asarray(a.get("anclajes") or [], float).reshape(-1, 3)
    if len(puntos) < 3 or not np.isfinite(puntos).all():
        return {"aprueba": False, "avisos": ["La curva necesita al menos tres puntos válidos."], "puntos": [], "anclajes": []}
    sep = separacion_a_la_malla(puntos, v, f)
    q = quiebre(puntos, cerrada=True)
    sep_anclas = separacion_a_la_malla(anclajes, v, f) if len(anclajes) else None
    largo = float(np.linalg.norm(np.diff(np.vstack([puntos, puntos[:1]]), axis=0), axis=1).sum())
    cr = autocruces(puntos)
    aprueba = bool(sep["dentro_tolerancia"]) and not cr["cruces"]
    avisos = [m for m in [aviso_autocruce(cr)] if m]
    if not sep["dentro_tolerancia"]:
        avisos.append(
            f"la curva se despega hasta {sep['max_mm']*1000:.0f} µm de la superficie, por encima de los "
            f"{TOLERANCIA_MM*1000:.0f} µm de tolerancia clínica. Una línea que flota o se hunde no recorta nada.")
    if aprueba:
        estado["margenes"][nombre] = puntos
    else:
        estado["margenes"].pop(nombre, None)
    return {
        "aprueba": aprueba,
        "avisos": avisos,
        "puntos": puntos,
        "anclajes": anclajes,
        "cerrada": True,
        "largo_mm": largo,
        "separacion": sep,
        "quiebre": q,
        "autocruces": cr["cruces"],
        "enganche_max_mm": float(sep_anclas["max_mm"]) if sep_anclas else 0.0,
        "procedencia": ({"metodo": "proyecto", "modulo": "caso_externo (PreparationMargin del proyecto, medido sobre "
                                                     "su escaneo)", "curva": f"{len(puntos)} puntos, tal cual"}
                        if a.get("origen") == "proyecto" else
                        {"metodo": "apex", "modulo": "Geometria/src/geometry/margin.rs (Apex DentalCraft, GPL-3.0)",
                         "curva": "Catmull-Rom periódica proyectada a la superficie, 180 puntos"}),
    }


@operacion("registrar_preop", "lleva el escaneo de antes de tallar (Pre-Op) encima de la arcada tallada; de ahí sale la pieza de la carilla — registro_preop")
def _registrar_preop(estado, a):
    """El Pre-Op registrado por lo que NO se talló (necesita el margen ya fijado sobre `malla`), medido y con su
    veredicto. Si aprueba, deja la pieza (el Pre-Op alrededor del margen, en el marco de la tallada) como STL para que
    el navegador arme la carilla con ella. Si no aprueba, no deja pieza: una carilla sobre un Pre-Op mal ubicado sale
    con el espesor equivocado y se ve bien."""
    import trimesh

    from exportar_stl import escribir_stl
    from registro_preop import pieza_de, registrar

    nombre = a["malla"]
    if nombre not in estado["mallas"]:
        raise ValueError(f"«{nombre}» no está cargada. Se carga con `abrir_malla`.")
    margen = estado["margenes"].get(nombre)
    if margen is None:
        raise ValueError("primero el margen: sin él no se sabe qué parte de la arcada se talló, y esa no entra al registro.")
    tv, tf = estado["mallas"][nombre]
    p = trimesh.load(os.path.expanduser(a["ruta"]), process=True)
    r = registrar(p.vertices, p.faces, tv, tf, margen)
    out = {"aprueba": r["aprueba"], "avisos": r["avisos"], "medido": r["medido"], "aceptacion": r["aceptacion"],
           "T": r["T"], "stl": None,
           "procedencia": {"modulo": "registro_preop", "fino": "icp_plano (copia de dentalcore-dx/ml/registro_pieza.py)"}}
    estado.setdefault("preop", {}).pop(nombre, None)
    if r["aprueba"]:
        V, F = pieza_de(p.vertices, p.faces, r["T"], margen)
        archivo = nombre + ".preop_pieza.stl"
        with open(os.path.join(estado["salida"], archivo), "wb") as fh:
            fh.write(escribir_stl(V, F, "preop_pieza"))
        estado["preop"][nombre] = {"ruta": a["ruta"], "T": r["T"]}
        out["stl"] = archivo
        out["triangulos_pieza"] = int(len(F))
    return out


@operacion("corona", "la corona de biblioteca colocada y adaptada al margen")
def _corona(estado, a):
    """La pieza de biblioteca llevada al margen del paciente y deformada para seguirlo.

    ═══ EL MARCO, QUE ES DONDE ESTÁ LA DIFICULTAD ═══

    `adaptar_corona` trabaja en el marco de la biblioteca: **+Z oclusal**, el eje del diente
    vertical. El paciente no está así —su oclusal es una dirección cualquiera— y pasarle la
    malla del paciente tal cual haría que «el radio de la pared» se midiera alrededor del eje
    equivocado. No fallaría: daría una corona deformada de otra manera.

    Así que se arma un marco local en el margen —origen en su centroide, +Z oclusal— se
    trabaja ahí, y se vuelve. Es la misma matriz en los dos sentidos.

    ═══ LAS DOS DIRECCIONES QUE EL MARGEN NO PUEDE DAR ═══

    · **La oclusal.** El plano de una curva cerrada tiene DOS normales y elegir la equivocada
      pone la corona al revés, oclusal hacia la raíz — que se ve como un diente normal, del
      lado que no es. Sale del MUÑÓN, que está siempre del lado oclusal de su margen; el
      antagonista queda como control cruzado. Con el antagonista solo, en el banco de
      preparaciones salían invertidos 29 de 31 centrales superiores (y con sobremordida
      profunda, aun mirando sólo el de enfrente).
    · **El giro alrededor del eje.** Una curva casi circular no distingue vestibular de
      lingual. Lo declara una persona, en grados, y el módulo anota que fue declarado. Sin
      eso la corona queda rotada y las cúspides caen donde no van.
    """
    from adaptar_corona import adaptar_franja_cervical, separacion_al_margen
    from colocar_corona import (CONTACTO_JUSTO, carpeta_forma, colocar_por_eje, contactos_vecinos, oclusal_desde_antagonista,
                                oclusal_desde_preparacion, plano_del_margen, relieve_cuspides)
    from exportar_draco import codificar
    from linea_margen import TOLERANCIA_MM

    nombre, ant = a["malla"], a.get("antagonista")
    if nombre not in estado["margenes"]:
        return {"aprueba": False, "avisos": [
            f"todavía no hay margen sobre «{nombre}». La corona se coloca sobre la curva de "
            f"terminación: sin ella no hay dónde ni de qué tamaño."]}
    if ant not in estado["mallas"]:
        return {"aprueba": False, "avisos": [
            f"falta el antagonista. La dirección oclusal no sale del margen —el plano de una "
            f"curva cerrada tiene dos normales— y elegir mal pone la corona al revés, que se "
            f"ve como un diente normal del lado que no es. Cargá la arcada de enfrente."]}

    M = np.asarray(estado["margenes"][nombre], float)
    try:
        ocl = oclusal_desde_preparacion(M, estado["mallas"][nombre][0])
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    try:
        cruzado = float(oclusal_desde_antagonista(M, estado["mallas"][ant][0]) @ ocl) > 0
    except ValueError:
        cruzado = None

    # El marco local: origen en el centroide del margen, +Z oclusal, +X donde diga el giro.
    c_m, _, _ = plano_del_margen(M)
    aux = np.array([1.0, 0.0, 0.0])
    if abs(float(aux @ ocl)) > 0.9:
        aux = np.array([0.0, 1.0, 0.0])
    e1 = aux - float(aux @ ocl) * ocl
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(ocl, e1)
    # EL GIRO SE DECLARA O NO SE DECLARA. Poner 0 por defecto y no decirlo sería declararlo
    # por el profesional: una curva casi circular no distingue vestibular de lingual, y con el
    # giro equivocado las cúspides caen donde no van. Si no vino, se usa 0 Y SE AVISA.
    giro_declarado = "giro_grados" in a
    # LA PROPUESTA: el vestibular del contorno de la arcada (`caso.vestibular_desde_arcada`, el del marco de la pieza:
    # la normal hacia afuera del arco frente a la pieza). Con 0 sin declarar, un central superior quedaba girado 90° —el
    # X del escáner cae en su mesiodistal— y la línea de contactos sólo corrige hasta `GIRO_MAX_GRADOS` (012_21, 08/12:
    # la corona salía volcada a vestibular y 1,06 mm adentro del antagonista). Con un cuadrante no hay contorno: no se
    # propone. Se coloca con la propuesta, pero sigue sin estar declarado: lo confirma una persona mirando.
    giro_propuesto, geo = None, None
    try:
        from caso import geometria_arcada, vestibular_desde_arcada
        geo = geometria_arcada(estado["mallas"][nombre][0], estado["mallas"][nombre][1])
        if geo["completa"]:
            xv = vestibular_desde_arcada(geo, c_m)[0]
            giro_propuesto = float(round(np.degrees(np.arctan2(float(xv @ e2), float(xv @ e1))) % 360, 1))
    except ValueError:
        pass
    g = np.radians(float(a["giro_grados"]) if giro_declarado else (giro_propuesto or 0.0))
    vest = np.cos(g) * e1 + np.sin(g) * e2
    R = np.column_stack([vest, np.cross(ocl, vest), ocl])       # local → paciente
    M_loc = (M - c_m) @ R

    # LAS NEGATIVAS DE ESTOS TRES MÓDULOS SON PARA EL PROFESIONAL, NO PARA EL PROGRAMADOR.
    # «Habría que escalarla ×0,49: fuera de 0,5–2,0 no es un ajuste, es otra pieza» dice qué
    # revisar —el margen, o la pieza elegida— y tiene que llegar al panel, no a una traza.
    # LA COLOCACIÓN MEDIDA EN EL BANCO (etapas 2, 7 y 9, 26/10): por eje —MD por los contactos de los vecinos, VL por
    # el margen, OG por el antagonista (en un central superior, por el homólogo)— y la adaptación sólo de la franja
    # cervical. Reemplaza a `colocar` + `adaptar_al_margen` (05/12/2026), que en el banco no llegaban a la pared en la
    # mitad de los sectores.
    try:
        A_loc = (np.asarray(estado["mallas"][nombre][0], float) - c_m) @ R
        F_arc = np.asarray(estado["mallas"][nombre][1])
        ant_loc = (np.asarray(estado["mallas"][ant][0], float) - c_m) @ R
        # los contactos que marca el técnico (en coordenadas del escaneo) mandan sobre los deducidos: con los dientes
        # soldados en el contacto el escaneo no tiene cara proximal y el deducido falta (012_21)
        clic = {k: None if a.get(f"contacto_{k}") is None else (np.asarray(a[f"contacto_{k}"], float) - c_m) @ R
                for k in ("mesial", "distal")}
        # SOBRE IMPLANTE los contactos no se deducen: la encía que rodea la emergencia mira a la pieza como una cara
        # proximal y la búsqueda la toma por vecino (demo 99999-099 con un ti-base de banco, 11/12: «contactos» a 0,3 mm
        # sobre el hombro y a 3 mm del eje, en una arcada sin dientes). Sólo los dos que marca el técnico.
        implante_sin_clics = bool(a.get("sobre_implante")) and (clic["mesial"] is None or clic["distal"] is None)
        try:
            if implante_sin_clics:
                raise ValueError("sobre implante, sin los dos contactos marcados")
            con = contactos_vecinos(A_loc, F_arc, M_loc, int(a["fdi"]), [0.0, 0.0, 1.0], [1.0, 0.0, 0.0],
                                    clic_mesial=clic["mesial"], clic_distal=clic["distal"])
            vest_eje = con["ejes"]["vestibular"]
        except ValueError:
            # Sin vecinos (pieza aislada o escaneo recortado) se coloca igual, sin contactos: el VL y el OG no dependen.
            con, vest_eje = None, [1.0, 0.0, 0.0]
        # la normal oclusal de la arcada (hacia oclusal de esta pieza): con ella el alto de un central superior sale del
        # borde del homólogo y no del antagonista (`colocar_corona.borde_homologo`)
        n_arc = None
        if geo is not None:
            n_arc = np.asarray(geo["normal"], float) @ R
            n_arc = n_arc if n_arc[2] > 0 else -n_arc
        # el lateral y el canino superiores: el alto sale del contralateral espejado (`caso.espejo_de_arcada`). El muñón
        # —cortado por el margen— no entra en el registro: no tiene contralateral
        esp_loc = None
        fdi = int(a["fdi"])
        if geo is not None and geo["completa"] and fdi // 10 in (1, 2) and fdi % 10 in (2, 3):
            from caso import espejo_de_arcada
            from munon import munon
            from registro_preop import aplicar
            V_arc = np.asarray(estado["mallas"][nombre][0], float)
            mu = munon(V_arc, F_arc, M, ocl)
            fuera = None
            if mu["ok"]:
                fuera = np.zeros(len(V_arc), bool)
                fuera[np.unique(F_arc[mu["caras"]])] = True
            esp_loc = (aplicar(espejo_de_arcada(V_arc, F_arc, geo, excluir=fuera), V_arc) - c_m) @ R
        col = colocar_por_eje(fdi, M_loc, [0.0, 0.0, 1.0], vest_eje, CONTACTO_JUSTO,
                              contactos=con, antagonista=ant_loc, arcada=A_loc, normal_arcada=n_arc,
                              arcada_espejada=esp_loc, sobre_implante=bool(a.get("sobre_implante")),
                              carpeta=carpeta_forma(a.get("forma")))
        # con la cáscara de Apex el borde que se fabrica es el de la cáscara, no la pared de esta corona: la
        # adaptación se hace igual (sin ella la cáscara sale peor: en el banco 14-15-16, muñón expuesto 410 µm y el
        # puente 20 µm adentro del antagonista), pero lo que juzga el cierre es «Sólido» (`cierre_al_margen`)
        apex = a.get("cascara") == "apex"
        # la profundidad de las cúspides (`colocar_corona.relieve_cuspides`): sólo premolares y molares, en el marco local
        # (+Z oclusal) y ANTES de adaptar, porque no toca el tercio cervical
        cuspides = float(a.get("cuspides", 1.0))
        if cuspides != 1.0 and fdi % 10 < 4:
            raise ValueError("la profundidad de las cúspides es para premolares y molares: un anterior no tiene "
                             "cúspides que aplanar.")
        V_col = relieve_cuspides(col.vertices, cuspides)
        ad = adaptar_franja_cervical(V_col, col.caras, M_loc)
        sep = separacion_al_margen(ad.vertices, M_loc)
        antes = separacion_al_margen(V_col, M_loc)
    except (ValueError, FileNotFoundError) as e:
        return {"aprueba": False, "avisos": [str(e)]}

    V = ad.vertices @ R.T + c_m
    destino = os.path.join(estado["salida"], f"corona_{nombre}.drc")
    # La corona ENTERA (no la vista Draco) para el paso «Sólido»: la cáscara de Apex la recibe en el navegador.
    from exportar_stl import escribir_stl
    with open(os.path.join(estado["salida"], f"corona_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(V, ad.caras, f"corona_{nombre}"))
    estado.setdefault("coronas", {})[nombre] = (V, np.asarray(ad.caras))
    # El marco local de esta corona, para el paso «Oclusión»: ajusta en el MISMO marco (Z = eje de inserción).
    estado.setdefault("marcos_corona", {})[nombre] = {
        "R": R, "c": c_m, "margen": M_loc, "antagonista": ant, "fdi": int(col.fdi),
        "mesial": None if con is None else np.asarray(con["ejes"]["mesial"], float)}
    estado.get("oclusiones", {}).pop(nombre, None)
    c = codificar(V, ad.caras, tolerancia_mm=0.01)
    with open(destino, "wb") as fh:
        fh.write(c.datos)
    estado["mallas"][f"corona_{nombre}"] = (V, np.asarray(ad.caras))

    # los avisos de la colocación (de dónde salió el alto, un contacto que falta, una escala fuera de lo medido) van al
    # panel como los de acá: dentro de `procedencia` nadie los leía
    avisos = list(col.procedencia.get("avisos", []))
    if implante_sin_clics:
        avisos.append("sobre implante los contactos no se buscan solos (la encía alrededor de la emergencia se confunde con "
                      "la cara del vecino): marcá los dos con M y D si hay vecinos.")
    if cruzado is False:
        avisos.append(
            "el antagonista de enfrente queda del lado APICAL del margen, al revés que el muñón. "
            "La corona se orientó por el muñón; revisar la mordida (sobremordida profunda, o el "
            "antagonista mal registrado) antes de ajustar la oclusión.")
    elif cruzado is None:
        avisos.append("no hay antagonista enfrente de esta pieza: la oclusión no se va a poder verificar.")
    if not giro_declarado and giro_propuesto is not None:
        avisos.append(
            f"el giro alrededor del eje NO se declaró: se colocó con {giro_propuesto:.0f}°, propuesto desde el contorno "
            f"de la arcada (vestibular hacia afuera del arco). Confirmalo mirando la corona: si la cara vestibular no "
            f"queda hacia afuera, corregilo.")
    elif not giro_declarado:
        avisos.append(
            "el giro alrededor del eje NO se declaró: la corona puede quedar rotada y las "
            "cúspides caer donde no van. Una curva de margen casi circular no distingue "
            "vestibular de lingual, y sin el contorno de la arcada (un cuadrante) no se "
            "propone — se elige.")
    if apex:
        avisos.append(
            f"la pared de la corona queda a {sep['max_mm']*1000:.0f} µm del margen: con la cáscara de Apex no se "
            f"recorta, la cáscara la lleva hasta la curva y el cierre lo mide «Sólido».")
    elif sep["max_mm"] > TOLERANCIA_MM:
        avisos.append(
            f"a la altura del margen, la pared de la corona queda a {sep['max_mm']*1000:.0f} "
            f"µm de la curva, por encima de los {TOLERANCIA_MM*1000:.0f} µm de tolerancia "
            f"clínica. El recorte posterior va a dar un borde que no cierra: corta bien una "
            f"corona que ya estaba corta.")
    desplazamiento_oclusal = ad.desplazamiento_oclusal_mm
    if apex and desplazamiento_oclusal > 0.01:
        avisos.append(
            f"la adaptación movió la cara oclusal {desplazamiento_oclusal*1000:.0f} µm; «Oclusión» la vuelve a llevar al "
            f"contacto con el antagonista y los vecinos.")
    elif desplazamiento_oclusal > 0.01:
        avisos.append(
            f"la adaptación movió la cara oclusal {desplazamiento_oclusal*1000:.0f} µm. "
            f"Tiene que ser cervical: la anatomía oclusal es la que hace que el diente se vea "
            f"natural y no tiene nada que ver con dónde termina la preparación.")

    return {
        "aprueba": bool((apex or (sep["max_mm"] <= TOLERANCIA_MM and desplazamiento_oclusal <= 0.01))
                        and giro_declarado),
        "cascara": "apex" if apex else "recorte",
        "avisos": avisos,
        "archivo": os.path.basename(destino),
        "stl": f"corona_{nombre}.stl",
        "fdi": col.fdi,
        "escala": col.escala,
        # Por eje: la media de arriba mezcla el OG, que va contra el alto de la pieza de biblioteca (más alta que una
        # corona clínica), y leída sola hacía parecer chica una corona del tamaño del diente (012_14, ×0,79).
        "escalas": col.escalas,
        "triangulos": int(len(ad.caras)),
        "giro_grados": float(a["giro_grados"]) if giro_declarado else (giro_propuesto or 0.0),
        "giro_declarado": giro_declarado,
        "giro_propuesto_grados": giro_propuesto,
        "cuspides": cuspides,
        # dónde quedó cada contacto (coordenadas del escaneo) y de dónde salió: «vecino» (deducido), «clic» o None
        "contactos": None if con is None else {
            k: {"punto": None if con[k] is None else (np.asarray(con[k], float) @ R.T + c_m).tolist(),
                "origen": con["origen"][k]} for k in ("mesial", "distal")},
        "oclusal": ocl,
        "ajuste_cervical_mm": sep["max_mm"],
        "ajuste_cervical_p95_mm": sep["p95_mm"],
        "ajuste_cervical_medio_mm": sep["media_mm"],
        "ajuste_cervical_antes_mm": antes["max_mm"],
        # De cuántos de los 72 sectores había pared a la altura del margen. Menos de 72 no es
        # un fallo —una curva que sube y baja no corta la corona en todos lados— pero dice
        # cuánto de la vuelta se midió de verdad.
        "sectores_medidos": sep["sectores"],
        "desplazamiento_max_mm": ad.desplazamiento_max_mm,
        "desplazamiento_oclusal_mm": desplazamiento_oclusal,
        "vista_error_max_mm": float(c.error_max_mm),
        "procedencia": {**col.procedencia, **ad.procedencia},
    }


# Restauraciones enfrentadas: una corona nueva de enfrente cuenta si su caja está a menos de esto de la corona (más que
# el CERCA_MM de ajustar_contactos, 3,5, para no dejar afuera una que el ajuste sí miraría). La penetración que se acepta
# en la contraprueba es la misma que las pruebas del ajuste aceptan contra el antagonista (0,02 mm: la resolución de la
# medida, no un criterio clínico).
CERCA_ENFRENTADA_MM = 4.0
PENETRACION_ENFRENTADA_MM = 0.02


@operacion("oclusion", "la corona llevada a contacto con el antagonista y los vecinos, sin perder la forma; medida")
def _oclusion(estado, a):
    """El ajuste de contactos (`ajustar_contactos.ajustar`) sobre la corona que dejó el paso «Corona».

    En el banco (26/10, 24 casos) la corona colocada penetra al antagonista 0,31 mm de mediana y el ajuste la deja en
    0 en 23; contra Apex (`smart_occlusal_contacts` / la adaptación incorporada a su cáscara) se midió el 05/12 con las
    mismas funciones (`Motor/medir_oclusion_apex.py`, docs/general-apex.md fase 3).

    Las distancias buscadas (al antagonista, al vecino, cuánto entrar antes de recortar) llevan `fuente`: sin ella
    `Objetivos.verificar` se niega. La contraprueba del antagonista es INDEPENDIENTE del ajuste: `contactos.medir`
    (número de giro) sobre la corona ajustada.

    VARIAS PIEZAS EN LA MISMA ARCADA: diente por diente. Una corona NUEVA vecina (ya ajustada antes en esta arcada, que
    el Motor guarda por pieza, o mandada en `vecinas_nuevas`: [{fdi, posiciones, indices}]) reemplaza al vecino del
    escaneo de ese lado —en el escaneo ahí hay un muñón, no el contacto— y queda FIJA: la que se está ajustando se
    adapta a ella. Así dos nuevas no se pisan, y el contacto entre ellas es el buscado.

    RESTAURACIONES ENFRENTADAS: si en la arcada de enfrente ya hay coronas nuevas ajustadas (las que el Motor guardó para
    la malla antagonista, o mandadas en `antagonistas_nuevas`: [{fdi, posiciones, indices}]), el antagonista es la UNIÓN
    del escaneo y esas coronas —el hueco es el mínimo de las distancias—, y ellas quedan FIJAS: se modifica la que se
    está ajustando. Elegir cuál de las dos se modifica es elegir sobre cuál se corre «Oclusión» última. Con
    `antagonistas_nuevas: []` se ajusta sólo contra el escaneo. `enfrentadas_modo`: «esta» (por defecto: esta se adapta
    y saca toda la interferencia), «mitad» (esta saca la mitad de la mayor: se ajusta contra la de enfrente corrida hacia
    afuera la mitad de lo que se pisan; la otra mitad la saca la de enfrente cuando se corre «Oclusión» sobre ella) o «la
    otra» (esta no se recorta contra ellas: queda para la de enfrente). La contraprueba contra cada una es independiente (la
    distancia con signo de trimesh, de los vértices a 1,5 mm de ella).
    """
    from ajustar_contactos import Objetivos, Politica, ajustar, vecinos_en_arcada
    from contactos import medir
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a["malla"]
    mc = estado.get("marcos_corona", {}).get(nombre)
    if nombre not in estado.get("coronas", {}) or mc is None:
        return {"aprueba": False, "avisos": [
            "todavía no hay corona sobre esta malla. La oclusión se ajusta sobre la corona colocada y adaptada."]}
    if mc["antagonista"] not in estado["mallas"]:
        return {"aprueba": False, "avisos": ["el antagonista ya no está abierto en el Motor: volvé a «Corona»."]}
    try:
        obj = Objetivos(float(a.get("antagonista_mm", 0.0)), float(a.get("vecino_mm", 0.0)),
                        float(a.get("entrada_vecino_mm", 0.0)), str(a.get("fuente") or ""))
        obj.verificar()
        pol = Politica(str(a.get("edicion", "laboratorio")))
        pol.verificar()
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}

    R, c, M = mc["R"], mc["c"], mc["margen"]
    V, F = estado["coronas"][nombre]
    a_loc = lambda X: (np.asarray(X, float) - c) @ R  # noqa: E731
    Vc = a_loc(V)
    A = a_loc(estado["mallas"][nombre][0]); FA = np.asarray(estado["mallas"][nombre][1])
    N = a_loc(estado["mallas"][mc["antagonista"]][0]); FN = np.asarray(estado["mallas"][mc["antagonista"]][1])
    avisos = []
    vec = {}
    if mc["mesial"] is None:
        avisos.append("no se dedujo el eje mesiodistal (sin vecinos en la colocación): los contactos proximales no se "
                      "ajustan, sólo el oclusal.")
    else:
        try:
            vec = vecinos_en_arcada(A, FA, M, mc["mesial"])
        except ValueError as e:
            avisos.append(f"no se pudieron separar los vecinos: {e}")
    from scipy.spatial import cKDTree
    fdi_actual = int(mc.get("fdi") or 0)
    nuevas_lado, usadas = _vecinas_nuevas(estado, nombre, mc, a_loc, a.get("vecinas_nuevas"))
    vec.update(nuevas_lado)
    # `sin_vecino`: los lados donde NO hay vecino que tocar aunque la arcada tenga algo enfrente —el póntico de un puente
    # (lo que hay del otro lado del hueco es el reborde o el otro pilar, y tirar la corona hacia ahí la deforma: el 16 de
    # 012_14-15-16 corría la mesial 1 mm hacia el hueco, 11/12)—. Lo declara el técnico.
    sin_v = [str(x) for x in (a.get("sin_vecino") or [])]
    if any(x not in ("mesial", "distal") for x in sin_v):
        return {"aprueba": False, "avisos": [f"`sin_vecino` acepta «mesial» y «distal»: {sin_v}."]}
    for lado in sin_v:
        if vec.pop(lado, None) is not None:
            avisos.append(f"{lado}: declarado sin vecino (póntico o hueco): ese lado no se ajusta contra nada.")
    if mc["mesial"] is not None:
        for lado in ("mesial", "distal"):
            if lado not in vec and lado not in sin_v:
                avisos.append(f"no hay vecino {lado} cerca del margen: ese contacto no se ajusta.")
    # LA IMPRONTA DINÁMICA (opcional): `dinamico` {en: «maxilar»|«mandibula» (dónde va la corona), montaje{lado_bonwill_mm,
    # angulo_balkwill_grados, fuente}, condilos{izquierdo, derecho, fuente}, recorridos{movimiento: mm}, paso_mm}. El
    # articulador mueve la mandíbula guiada por los dientes del paciente (`articulador.recorrer`) y la corona se ajusta
    # contra el antagonista en CADA paso, no sólo en céntrica: lo que interfiere en los movimientos se baja
    din, poses, din_info = a.get("dinamico"), [(N, FN)], None
    # las coronas nuevas de la arcada de enfrente (fijas): se suman al antagonista
    if a.get("antagonistas_nuevas") is not None:
        enfr = {int(x["fdi"]): (_plana(x["posiciones"]), np.asarray(x["indices"], np.int64).reshape(-1, 3))
                for x in a["antagonistas_nuevas"]}
    else:
        enfr = dict(estado.get("oclusiones_piezas", {}).get(mc["antagonista"], {}))
    modo_e = str(a.get("enfrentadas_modo") or "esta")
    if modo_e not in ("esta", "mitad", "la otra"):
        return {"aprueba": False, "avisos": [f"«{modo_e}»: con una corona nueva de enfrente se recorta «esta», la «mitad» "
                                             f"cada una o «la otra»."]}

    def mete(Q, Ve, Fe):
        """Cuánto se meten los puntos Q en la corona de enfrente (Ve, Fe, cerrada): la distancia con signo de trimesh
        de los que están a 1,5 mm de ella."""
        import trimesh
        Q = Q[cKDTree(Ve).query(Q, distance_upper_bound=1.5)[0] < 1.5]
        if not len(Q):
            return None
        from distancia import con_signo
        return float(max(0.0, con_signo(trimesh.Trimesh(Ve, Fe, process=False), Q).max()))

    lo_c, hi_c = Vc.min(0) - CERCA_ENFRENTADA_MM, Vc.max(0) + CERCA_ENFRENTADA_MM
    enfrentadas = []                             # (fdi, contra lo que se ajusta, caras, la real, cuánto se pisaban)
    for f_e, (We, Fe) in sorted(enfr.items()):
        We, Fe = np.asarray(We, float), np.asarray(Fe, np.int64)
        cerca_e = np.all((a_loc(We) >= lo_c) & (a_loc(We) <= hi_c), axis=1).any()
        if cerca_e or din:                       # en los movimientos puede acercarse aunque en céntrica esté lejos
            antes_e = mete(Vc, a_loc(We), Fe) or 0.0
            # «mitad»: la de enfrente corrida hacia afuera (+Z de la pieza) la mitad de lo que se pisan
            Wo = We + R[:, 2] * (antes_e / 2) if modo_e == "mitad" else We
            enfrentadas.append((f_e, Wo, Fe, We, antes_e))
            if modo_e != "la otra":
                poses.append((a_loc(Wo), Fe))
    # con `dinamico.registro` {texto, formato «csv»|«json», centrica?, paso_mm}: el movimiento REGISTRADO del paciente
    # (`movimiento_registrado`) en vez del articulador: las mismas poses entran a la impronta y a la contraprueba
    reg = bool(din and din.get("registro"))
    if din:
        from articulador import condilos as _condilos, montaje as _montaje, recorrer
        import movimiento_registrado as _mr
        en_d = din.get("en")
        if en_d not in ("maxilar", "mandibula"):
            return {"aprueba": False, "avisos": ["la impronta dinámica necesita saber en qué arcada va la corona: «maxilar» o «mandibula»."]}
        Aw, FAw = (np.asarray(x) for x in estado["mallas"][nombre])
        Nw, FNw = (np.asarray(x) for x in estado["mallas"][mc["antagonista"]])
        Vs_, Fs_, Vi_, Fi_ = (Aw, FAw, Nw, FNw) if en_d == "maxilar" else (Nw, FNw, Aw, FAw)
    if reg:
        try:
            rg = din["registro"]
            leido = _mr.leer(str(rg.get("texto") or ""), str(rg.get("formato") or ""), rg.get("centrica"))
            # el punto que se sigue para submuestrear: el centro de la corona (lo que importa es cuánto se mueve ahí)
            quedan = _mr.submuestrear(leido["matrices"], V.mean(0), float(rg.get("paso_mm") or 0.5))
            mats = [leido["matrices"][i] for i in quedan]
            rr_ = _mr.recorrer(Vs_, Fs_, Vi_, Fi_, mats, restauracion=(V, en_d))
        except (ValueError, TypeError, KeyError) as e:
            return {"aprueba": False, "avisos": avisos + [f"movimiento registrado: {e}"]}
        avisos += rr_["avisos"]
        ra = {"movimientos": {"registrado": {"matrices": mats}}}
        rec = {"registrado": max(float(np.linalg.norm(_mr._aplicar(T, V.mean(0)[None])[0] - V.mean(0))) for T in mats)}
        mt, cd = {"fuente": "movimiento registrado"}, {"fuente": f"{len(leido['matrices'])} cuadros, {len(mats)} usados"}
        ra_antes = {"registrado": round(float(rr_["interferencia_mm"]), 3)}
    elif din:
        try:
            mo_, co_ = din.get("montaje") or {}, din.get("condilos") or {}
            mt = _montaje(Vs_, Fs_, Vi_, Fi_, float(mo_.get("lado_bonwill_mm") or 0), float(mo_.get("angulo_balkwill_grados") or 0),
                          str(mo_.get("fuente") or ""), mesa=mo_.get("mesa"))
            cd = _condilos(co_.get("izquierdo"), co_.get("derecho"), str(co_.get("fuente") or ""))
            rec = {k: float(v) for k, v in (din.get("recorridos") or {}).items()}
            ra = recorrer(Vs_, Fs_, Vi_, Fi_, mt, cd, rec, float(din.get("paso_mm") or 0.5), restauracion=(V, en_d))
        except (ValueError, TypeError) as e:
            return {"aprueba": False, "avisos": avisos + [f"impronta dinámica: {e}"]}
    if din:
        # el antagonista recortado a lo que puede pasar cerca de la corona (su caja más el recorrido y 4 mm)
        lo_, hi_ = V.min(0) - max(rec.values() or [0]) - 4.0, V.max(0) + max(rec.values() or [0]) + 4.0
        cerca_v = np.all((Nw >= lo_) & (Nw <= hi_), axis=1)
        Fc_ = FNw[cerca_v[FNw].all(1)]
        usados_, Fc_ = np.unique(Fc_, return_inverse=True)
        Fc_ = Fc_.reshape(-1, 3)
        Nc = Nw[usados_]
        for mov, r_ in ra["movimientos"].items():
            for k_, T_ in enumerate(r_["matrices"]):
                if k_ == 0:
                    continue                          # el paso 0 es la céntrica: ya está
                # visto desde la corona: con la corona arriba se mueve la mandíbula (la pose); abajo, el maxilar (la inversa)
                Tv = T_ if en_d == "maxilar" else np.linalg.inv(T_)
                poses.append((a_loc(Nc @ Tv[:3, :3].T + Tv[:3, 3]), Fc_))
                for _f, Wo, Fe, _We, _p in enfrentadas:
                    if modo_e != "la otra":
                        poses.append((a_loc(Wo @ Tv[:3, :3].T + Tv[:3, 3]), Fe))
        din_info = {"poses": sum(len(r_["matrices"]) - 1 for r_ in ra["movimientos"].values()), "montaje": mt["fuente"], "condilos": cd["fuente"], "recorridos": rec,
                    "interferencia_antes_mm": ra_antes if reg else {k: round(float(x.get("interferencia_mm", 0.0)), 3) for k, x in ra["movimientos"].items()},
                    "registrado": reg}
    try:
        aj = ajustar(Vc, F, M, obj, antagonista=poses if len(poses) > 1 else (N, FN),
                     vecinos={k: (v if len(v) == 3 else (A, v[0], v[1])) for k, v in vec.items()}, politica=pol)
    except ValueError as e:
        return {"aprueba": False, "avisos": avisos + [str(e)]}
    if din_info is not None:
        # la contraprueba dinámica, independiente del ajuste: el articulador otra vez con la corona ajustada
        try:
            if reg:
                rd_ = _mr.recorrer(Vs_, Fs_, Vi_, Fi_, mats, restauracion=(aj.vertices @ R.T + c, en_d))
                din_info["interferencia_despues_mm"] = {"registrado": round(float(rd_["interferencia_mm"]), 3)}
            else:
                rd_ = recorrer(Vs_, Fs_, Vi_, Fi_, mt, cd, rec, float(din.get("paso_mm") or 0.5),
                               restauracion=(aj.vertices @ R.T + c, en_d))
                din_info["interferencia_despues_mm"] = {k: round(float(x.get("interferencia_mm", 0.0)), 3)
                                                        for k, x in rd_["movimientos"].items()}
        except ValueError as e:
            din_info["interferencia_despues_mm"] = None
            avisos.append(f"la contraprueba dinámica no corrió: {e}")
    try:
        cp = medir(aj.vertices, aj.caras, N, FN)
        contraprueba = {"penetracion_max_mm": round(float(cp.penetracion_max_mm), 3),
                        "contacto_mm2": round(float(cp.contacto_mm2), 2), "islas": int(cp.n_islas)}
    except ValueError as e:
        contraprueba = {"corre": False, "motivo": str(e)[:200]}

    contra_enf = []
    for f_e, _Wo, Fe, We, antes_e in enfrentadas:
        pen = mete(aj.vertices, a_loc(We), Fe)
        if pen is None:
            contra_enf.append({"fdi": f_e, "penetracion_max_mm": 0.0, "cerca": False, "modo": modo_e})
            continue
        # lo que se acepta que quede: nada con «esta»; la mitad de lo que se pisaban con «mitad»; todo con «la otra»
        deja = {"esta": 0.0, "mitad": antes_e / 2, "la otra": antes_e}[modo_e]
        contra_enf.append({"fdi": f_e, "penetracion_max_mm": round(pen, 3), "cerca": True, "modo": modo_e,
                           "antes_mm": round(antes_e, 3), "deja_mm": round(deja, 3)})
        if pen > deja + PENETRACION_ENFRENTADA_MM:
            avisos.append(f"la corona se mete {pen:.2f} mm en el {f_e} nuevo de enfrente (se aceptaba {deja:.2f}): el "
                          f"ajuste no la sacó.")
        elif pen > PENETRACION_ENFRENTADA_MM:
            avisos.append(f"quedan {pen:.2f} mm metidos en el {f_e} nuevo de enfrente, a propósito («{modo_e}»): corré "
                          f"«Oclusión» sobre el {f_e} para que se adapte él.")
    W = aj.vertices @ R.T + c
    with open(os.path.join(estado["salida"], f"oclusion_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(W, aj.caras, f"oclusion_{nombre}"))
    cod = codificar(W, aj.caras, tolerancia_mm=0.01)
    with open(os.path.join(estado["salida"], f"oclusion_{nombre}.drc"), "wb") as fh:
        fh.write(cod.datos)
    estado.setdefault("oclusiones", {})[nombre] = (W, np.asarray(aj.caras))
    if fdi_actual:
        estado.setdefault("oclusiones_piezas", {}).setdefault(nombre, {})[fdi_actual] = (W, np.asarray(aj.caras))
    return {
        "aprueba": bool(aj.aprueba) and all(x["penetracion_max_mm"] <= x.get("deja_mm", 0.0) + PENETRACION_ENFRENTADA_MM
                                            for x in contra_enf),
        "avisos": avisos + [h["mensaje"] for h in aj.hallazgos],
        "hallazgos": aj.hallazgos,
        "medidas": aj.medidas,
        "contraprueba_antagonista": contraprueba,
        "enfrentadas": contra_enf,
        "dinamico": din_info,
        "vecinos": sorted(vec),
        "vecinas_nuevas": usadas,
        "objetivos": {"antagonista_mm": obj.antagonista_mm, "vecino_mm": obj.vecino_mm,
                      "entrada_vecino_mm": obj.entrada_vecino_mm, "fuente": obj.fuente},
        "edicion": pol.edicion,
        "pendiente": aj.pendiente,
        "archivo": f"oclusion_{nombre}.drc",
        "stl": f"oclusion_{nombre}.stl",
        "procedencia": aj.procedencia,
    }


def _vecinas_nuevas(estado, nombre, mc, a_loc, mandadas=None):
    """Las coronas nuevas al lado de ésta, en el marco de la pieza: las mandadas (`vecinas_nuevas`: [{fdi, posiciones,
    indices}]) o las que el Motor ya ajustó en esta arcada (otra pieza, `oclusiones_piezas`). Una nueva cuenta si algún
    vértice cae a menos de 3 mm del margen en planta; reemplaza al vecino del escaneo de ese lado. → ({lado: (V, F,
    hacia)}, [{fdi, lado}])."""
    from scipy.spatial import cKDTree

    M = np.asarray(mc["margen"], float)
    fdi_actual = int(mc.get("fdi") or 0)
    if mandadas is not None:
        nuevas = {int(x["fdi"]): (_plana(x["posiciones"]), np.asarray(x["indices"], np.int64).reshape(-1, 3))
                  for x in mandadas}
    else:
        nuevas = {f: v for f, v in estado.get("oclusiones_piezas", {}).get(nombre, {}).items() if f != fdi_actual}
    vec, usadas = {}, []
    arbol_m = cKDTree(M[:, :2])
    for f_n, (Wn, Fn) in sorted(nuevas.items()):
        Vn = a_loc(Wn)
        cerca = arbol_m.query(Vn[:, :2], distance_upper_bound=3.0)[0] < 3.0
        if not cerca.any():
            continue                     # en la arcada pero no al lado de ésta
        dirn = Vn[cerca].mean(0) - M.mean(0)
        dirn[2] = 0.0
        if mc["mesial"] is not None:
            m_ = np.asarray(mc["mesial"], float).copy(); m_[2] = 0; m_ /= np.linalg.norm(m_)
            lado = "mesial" if dirn @ m_ > 0 else "distal"
            hacia = m_ if lado == "mesial" else -m_
        else:
            lado, hacia = f"nueva {f_n}", dirn / max(np.linalg.norm(dirn), 1e-9)
        vec[lado] = (Vn, np.asarray(Fn), hacia)
        usadas.append({"fdi": f_n, "lado": lado})
    return vec, usadas


@operacion("mapa_distancias", "la distancia con signo de cada vértice de la corona al antagonista y a los vecinos, para pintarla")
def _mapa_distancias(estado, a):
    """El mapa de distancias de la corona que se está mirando: `pieza` «corona» (la que dejó el paso «Corona») u
    «oclusion» (la ajustada). Son LAS MISMAS medidas que usa el ajuste de contactos, así que el color dice lo mismo que
    él: negativo = se mete. Antagonista: `contactos.DistanciaAbierta` (signo por número de giro sobre el escaneo
    abierto), la de la contraprueba. Vecinos: la pared BLOQUEADA (`bloquear_retenciones` + `distancia_al_muro`): lo que
    queda en la sombra del vecino respecto del eje de inserción cuenta como adentro, porque al bajar choca. Contra el
    vecino crudo no: en la tronera el bolsillo abierto del escaneo da «adentro» a ~1,4 mm (en el caso 011 pintaba
    −2,05 mm junto al margen de una corona que el ajuste dejaba en contacto).

    Devuelve los vértices y caras de esa corona (la copia para ver es Draco, que reordena vértices: el mapa no puede
    ir por índice sobre ella), y por vértice `antagonista_mm` y `vecino_mm` (el menor de los dos lados; null sin
    vecinos), redondeados al µm. `dudoso`: vértices a menos del alcance de contacto donde el número de giro no decide
    el signo (se informan del lado de afuera, como en `contactos.medir`). Más allá de `exacta_hasta_mm` la distancia
    es la cota del vértice más cercano, no la exacta: el mapa satura antes.
    """
    from ajustar_contactos import bloquear_retenciones, distancia_al_muro, vecinos_en_arcada
    from contactos import ALCANCE_MM, CONTACTO_MM, GIRO_DEBIL, DistanciaAbierta

    nombre = a["malla"]
    pieza = str(a.get("pieza", "corona"))
    if pieza not in ("corona", "oclusion"):
        raise ValueError("`pieza` es «corona» u «oclusion».")
    fuente = estado.get("coronas" if pieza == "corona" else "oclusiones", {})
    mc = estado.get("marcos_corona", {}).get(nombre)
    if nombre not in fuente or mc is None:
        return {"aprueba": False, "avisos": [f"todavía no hay {'corona' if pieza == 'corona' else 'oclusión ajustada'} "
                                             f"sobre esta malla."]}
    W, F = fuente[nombre]
    W = np.asarray(W, float); F = np.asarray(F, np.int64)
    avisos = []

    def medir_contra(V, Fo):
        r = DistanciaAbierta(V, Fo)(W)
        dud = (np.abs(r["giro"]) <= GIRO_DEBIL) & (np.abs(r["d"]) <= CONTACTO_MM)
        return r["d"], dud

    d_ant = None
    dud = np.zeros(len(W), bool)
    if mc["antagonista"] in estado["mallas"]:
        N, FN = estado["mallas"][mc["antagonista"]]
        d_ant, dd = medir_contra(np.asarray(N, float), np.asarray(FN))
        dud |= dd
    else:
        avisos.append("el antagonista ya no está abierto en el Motor: el mapa no lo incluye.")
    # las coronas nuevas de la arcada de enfrente cuentan como antagonista, como en el ajuste
    for f_e, (We, Fe) in sorted(estado.get("oclusiones_piezas", {}).get(mc["antagonista"], {}).items()):
        d, dd = medir_contra(np.asarray(We, float), np.asarray(Fe))
        d_ant = d if d_ant is None else np.minimum(d_ant, d)
        dud |= dd
    d_vec = None
    if mc["mesial"] is None:
        avisos.append("sin eje mesiodistal (no hubo vecinos en la colocación): el mapa no incluye los vecinos.")
    else:
        # en el marco de la pieza (Z = eje de inserción), como el ajuste: la sombra se mira a lo largo de Z
        R, c, M = mc["R"], mc["c"], mc["margen"]
        A, FA = estado["mallas"][nombre]
        A_loc = (np.asarray(A, float) - c) @ R
        Wl = (W - c) @ R
        try:
            vec = vecinos_en_arcada(A_loc, np.asarray(FA), M, mc["mesial"])
        except ValueError as e:
            vec = {}
            avisos.append(f"no se pudieron separar los vecinos: {e}")
        # una corona nueva al lado (otra pieza de esta arcada, ya ajustada) reemplaza al vecino del escaneo de ese lado
        nuevas, _ = _vecinas_nuevas(estado, nombre, mc, lambda X: (np.asarray(X, float) - c) @ R)
        vec.update(nuevas)
        origen = np.r_[np.asarray(M, float).mean(0)[:2], 0.0]
        for lado, v in sorted(vec.items()):
            Vv, Fv, hacia = (A_loc, *v) if len(v) == 2 else v
            h = np.asarray(hacia, float).copy(); h[2] = 0.0; h /= np.linalg.norm(h)
            xc = (Wl - origen) @ np.cross(h, [0.0, 0.0, 1.0])
            try:
                muro = bloquear_retenciones(Vv, Fv, origen, h, (float(xc.min()) - 0.5, float(xc.max()) + 0.5),
                                            (float(Wl[:, 2].min()), float(Wl[:, 2].max())))
            except ValueError as e:
                avisos.append(f"el vecino {lado} no se pudo bloquear en retenciones: {e}")
                continue
            d = distancia_al_muro(muro, Wl)(Wl)
            d_vec = d if d_vec is None else np.minimum(d_vec, d)
        if not vec:
            avisos.append("no se encontró ningún vecino al lado del margen: el mapa no incluye los vecinos.")
    redondo = lambda x: None if x is None else np.round(x, 3).tolist()  # noqa: E731
    resumen = lambda x: None if x is None else round(float(np.min(x)), 3)  # noqa: E731
    return {
        "aprueba": True,
        "avisos": avisos,
        "pieza": pieza,
        "posiciones": np.round(W, 4).ravel().tolist(),
        "indices": F.ravel().tolist(),
        "antagonista_mm": redondo(d_ant),
        "vecino_mm": redondo(d_vec),
        "dudoso": np.nonzero(dud)[0].tolist(),
        "minimo_mm": {"antagonista": resumen(d_ant), "vecino": resumen(d_vec)},
        "exacta_hasta_mm": ALCANCE_MM,
        "metodo": "las del ajuste de contactos. Antagonista: distancia exacta al escaneo con signo por número de giro "
                  "generalizado (Jacobson, Kavan y Sorkine-Hornung 2013) sobre un parche. Vecinos: a la pared del vecino "
                  "bloqueada en retenciones a lo largo del eje de inserción (la sombra cuenta como adentro)",
    }


# Lo de una pieza que vive en el estado por malla: con varias coronas en la misma arcada, la que se está diseñando ocupa
# estas claves y las otras esperan guardadas en `piezas[malla][fdi]` (`_piezas`).
CLAVES_PIEZA = ("margenes", "marcos_corona", "coronas", "oclusiones", "solidos", "aprobados", "anclajes")
VISTAS_PIEZA = ("corona", "oclusion", "solido")     # los .drc que escribe cada paso, `<vista>_<malla>.drc`


@operacion("piezas", "varias coronas en la misma arcada: guardar la que se diseña, abrir otra, borrar, listar")
def _piezas(estado, a):
    """VARIAS CORONAS A LA VEZ. Cada paso (margen, corona, oclusión, sólido) guarda lo suyo por malla, así que en una
    arcada se diseña una pieza por vez: la ACTIVA. Las demás quedan guardadas por FDI y se cambia entre ellas:

    · `guardar`: la activa (con corona colocada: el FDI sale de ahí) pasa a guardadas y la arcada queda libre para
      trazar el margen de la siguiente. Sus vistas se copian a `<vista>_<malla>_p<fdi>.drc`, porque el paso siguiente
      escribe encima de `<vista>_<malla>.drc`.
    · `abrir` (`fdi`): esa vuelve a ser la activa; si había otra activa con corona, primero se guarda.
    · `borrar` (`fdi`): se descarta la guardada, y deja de contar como vecina en el ajuste.
    · `listar`.

    Una guardada que pasó por «Oclusión» ya cuenta sola como vecina de la siguiente en el ajuste y en el mapa
    (`oclusiones_piezas`); «Enviar» manda todas las que «Sólido» aprobó. Responde `activa` (FDI o null) y `guardadas`:
    [{fdi, vistas {corona|oclusion|solido: archivo}, ver (la más avanzada), aprobada (true/false/null sin sólido)}]."""
    import shutil

    nombre = a["malla"]
    if nombre not in estado["mallas"]:
        raise ValueError(f"«{nombre}» no está cargada.")
    accion = str(a.get("accion", "listar"))
    if accion not in ("guardar", "abrir", "borrar", "listar"):
        raise ValueError("`accion` es «guardar», «abrir», «borrar» o «listar».")
    guardadas = estado.setdefault("piezas", {}).setdefault(nombre, {})
    avisos = []

    def activa():
        mc = estado.get("marcos_corona", {}).get(nombre)
        return int(mc["fdi"]) if mc and nombre in estado.get("coronas", {}) else None

    def guardar():
        f = activa()
        if f is None:
            return False
        vistas = {}
        for v in VISTAS_PIEZA:
            clave = {"corona": "coronas", "oclusion": "oclusiones", "solido": "solidos"}[v]
            origen = os.path.join(estado["salida"], f"{v}_{nombre}.drc")
            if nombre in estado.get(clave, {}) and os.path.exists(origen):
                vistas[v] = f"{v}_{nombre}_p{f}.drc"
                shutil.copyfile(origen, os.path.join(estado["salida"], vistas[v]))
        guardadas[f] = {"estado": {k: estado[k].pop(nombre) for k in CLAVES_PIEZA if nombre in estado.get(k, {})},
                        "vistas": vistas}
        return True

    if accion == "guardar":
        if activa() in guardadas:
            return {"aprueba": False, "avisos": [f"ya hay un {activa()} guardado en esta arcada: la misma pieza dos veces "
                                                 f"saldría dos veces en el caso. Abrí la guardada o borrala primero."]}
        if not guardar():
            return {"aprueba": False, "avisos": ["no hay una corona colocada en esta arcada: se guarda la pieza que ya "
                                                 "pasó por «Corona» (de ahí sale cuál es)."]}
    elif accion in ("abrir", "borrar"):
        try:
            fdi = int(a["fdi"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("falta `fdi`, la pieza guardada.")
        if fdi not in guardadas:
            return {"aprueba": False, "avisos": [f"el {fdi} no está guardado en esta arcada."]}
        if accion == "abrir":
            if activa() is not None:
                guardar()
            else:
                for k in CLAVES_PIEZA:            # lo que quedó a medias (un margen sin corona) se descarta
                    if estado.get(k, {}).pop(nombre, None) is not None and k == "margenes":
                        avisos.append("el margen trazado sin corona se descartó: no tenía pieza a la que pertenecer.")
            for k, v in guardadas.pop(fdi)["estado"].items():
                estado.setdefault(k, {})[nombre] = v
        else:
            del guardadas[fdi]
            estado.get("oclusiones_piezas", {}).get(nombre, {}).pop(fdi, None)
    lista = []
    for f, g in sorted(guardadas.items()):
        apr = g["estado"].get("aprobados")
        ver = next((g["vistas"][v] for v in ("solido", "oclusion", "corona") if v in g["vistas"]), None)
        lista.append({"fdi": f, "vistas": g["vistas"], "ver": ver,
                      "aprobada": None if apr is None else bool(apr["aprueba"]),
                      "margen": np.round(np.asarray(g["estado"]["margenes"], float), 4).tolist()
                      if "margenes" in g["estado"] else None})
    return {"aprueba": True, "avisos": avisos, "activa": activa(), "guardadas": lista}


def _plana(x, cols=3):
    return np.asarray(x, float).reshape(-1, cols)


@operacion("oclusion_pontico", "el póntico del puente llevado a contacto con el antagonista y sus dos vecinos del puente; medido")
def _oclusion_pontico(estado, a):
    """El ajuste de contactos (`ajustar_contactos.ajustar`, el mismo de «Oclusión») sobre el póntico que colocó
    `colocar_pontico` (Geometria): en el marco del póntico (Z = el eje del puente, origen en su anillo virtual, que hace
    de margen), contra el antagonista y con sus dos vecinos del puente (los sólidos de los pilares o, entre dos pónticos,
    el de al lado) como vecinos, retenciones bloqueadas.

    Medido en el banco (docs/general-apex.md, fase 5): la pieza de biblioteca se mete ~1 mm en el antagonista y un
    póntico que se solapa con un pilar deja la fusión con rendijas. Distancias con `fuente`, como en «Oclusión».
    `posiciones`/`indices` el póntico, `anillo` (x,y,z planos), `eje`, `antagonista` (nombre de la malla abierta),
    `pilares`: los dos vecinos, [{posiciones, indices}] (el nombre quedó de cuando eran siempre los dos pilares).
    """
    from ajustar_contactos import Objetivos, Politica, ajustar
    from contactos import medir

    if a.get("antagonista") not in estado["mallas"]:
        return {"aprueba": False, "avisos": ["falta el antagonista abierto en el Motor."]}
    try:
        obj = Objetivos(float(a.get("antagonista_mm", 0.0)), float(a.get("vecino_mm", 0.0)),
                        float(a.get("entrada_vecino_mm", 0.0)), str(a.get("fuente") or ""))
        obj.verificar()
        pol = Politica(str(a.get("edicion", "laboratorio")))
        pol.verificar()
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    V, F = _plana(a["posiciones"]), np.asarray(a["indices"], np.int64).reshape(-1, 3)
    anillo, z = _plana(a["anillo"]), np.asarray(a["eje"], float)
    if not len(F) or len(anillo) < 4 or not np.isfinite(V).all() or np.linalg.norm(z) < 1e-6:
        return {"aprueba": False, "avisos": ["el póntico, su anillo o el eje llegaron vacíos o inválidos."]}
    if len(a.get("pilares") or []) != 2:
        return {"aprueba": False, "avisos": ["un póntico se ajusta entre sus DOS vecinos del puente (pilares, o el póntico de al lado): faltan."]}
    z = z / np.linalg.norm(z)
    c0 = anillo.mean(0)
    x = np.cross(z, [1.0, 0, 0]) if abs(z[0]) < 0.9 else np.cross(z, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    R = np.vstack([x, np.cross(z, x), z])
    loc = lambda q: (np.asarray(q, float) - c0) @ R.T  # noqa: E731
    Na, Fa = estado["mallas"][a["antagonista"]]
    N = loc(Na)
    vecinos = {}
    for i, p in enumerate(a["pilares"]):
        Vp = loc(_plana(p["posiciones"]))
        vecinos[f"vecino_{i + 1}"] = (Vp, np.asarray(p["indices"], np.int64).reshape(-1, 3), Vp.mean(0))
    try:
        aj = ajustar(loc(V), F, loc(anillo), obj, antagonista=(N, np.asarray(Fa)), vecinos=vecinos, politica=pol)
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    try:
        cp = medir(aj.vertices, aj.caras, N, np.asarray(Fa))
        contraprueba = {"penetracion_max_mm": round(float(cp.penetracion_max_mm), 3),
                        "contacto_mm2": round(float(cp.contacto_mm2), 2), "islas": int(cp.n_islas)}
    except ValueError as e:
        contraprueba = {"corre": False, "motivo": str(e)[:200]}
    W = aj.vertices @ R + c0
    return {
        "aprueba": bool(aj.aprueba),
        "avisos": [h["mensaje"] for h in aj.hallazgos],
        "hallazgos": aj.hallazgos,
        "medidas": aj.medidas,
        "contraprueba_antagonista": contraprueba,
        "objetivos": {"antagonista_mm": obj.antagonista_mm, "vecino_mm": obj.vecino_mm,
                      "entrada_vecino_mm": obj.entrada_vecino_mm, "fuente": obj.fuente},
        "posiciones": W.ravel().tolist(),
    }


@operacion("unir_pilares", "une dos pilares contiguos que se solapan (unión booleana) sin mover su intradós; medido")
def _unir_pilares(estado, a):
    """`puente.unir_pilares`: lo que el contacto no pudo separar (el solape cae en la rampa, zona protegida) se une antes
    de fusionar los pónticos. `a`, `b`: {posiciones, indices, externos} (el sólido de cada pilar, como lo dejó Apex)."""
    from puente import unir_pilares

    def m(p):
        return _plana(p["posiciones"]), np.asarray(p["indices"], np.int64).reshape(-1, 3), np.asarray(p["externos"], bool)
    return unir_pilares(*m(a["a"]), *m(a["b"]), fresa_mm=a.get("fresa_mm"))


@operacion("contacto_pilares", "entre dos pilares contiguos del puente: el segundo llevado a contacto con el primero, sin tocar su intradós; medido")
def _contacto_pilares(estado, a):
    """Dos pilares vecinos del puente (coronas ferulizadas) se diseñaron cada uno contra el ESCANEO: su vecino era el
    muñón tallado del otro, no su corona. Las dos cáscaras se solapan, y la fusión de Apex (perfora un disco en cada
    una y cose un tubo) no puede unir dos volúmenes que se meten uno en el otro: deja rendijas (013, pilares 16-17).

    Acá el segundo (`posiciones`/`indices`/`externos`, con su `margen`) se ajusta contra el primero (`vecino`:
    {posiciones, indices}) con `ajustar_contactos.ajustar`, el mismo de «Oclusión»: marco con Z = `eje` del puente,
    origen en el centro del margen, la zona junto al margen protegida y **el intradós fijo** (`externos` = 0: su
    cemento ya lo midió «Sólido»). Sin bloquear retenciones: los dos pilares entran juntos, de una pieza. Distancias con
    `fuente` (`vecino_mm`, `entrada_vecino_mm`), como en «Oclusión». Con `antagonista` (la malla) y `antagonista_mm`, correr
    la pared no la mete en la arcada de enfrente (013 virtual, 16-17: sin él, 24 µm adentro). `zona_protegida_mm`: la
    franja junto al margen que no se toca; con la cáscara de Apex es su rampa (la `rampa_mm` declarada), no la franja
    cervical de `adaptar_corona` (que es el valor por omisión). Lo que cambia en la cara externa se vuelve a medir
    con `medir_solido` (espesor) antes de fusionar: eso lo hace quien llama.
    """
    from ajustar_contactos import Objetivos, Politica, ajustar

    try:
        obj = Objetivos(float(a.get("antagonista_mm", 0.0)), float(a.get("vecino_mm", 0.0)), float(a.get("entrada_vecino_mm", 0.0)),
                        str(a.get("fuente") or ""))
        obj.verificar()
        pol = Politica(str(a.get("edicion", "laboratorio")))
        pol.verificar()
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    V, F = _plana(a.get("posiciones") or []), np.asarray(a.get("indices") or [], np.int64).reshape(-1, 3)
    ext = np.asarray(a.get("externos") or [], bool)
    M, z = _plana(a.get("margen") or []), np.asarray(a.get("eje") or [0, 0, 0], float)
    vec = a.get("vecino") or {}
    Vn, Fn = _plana(vec.get("posiciones") or []), np.asarray(vec.get("indices") or [], np.int64).reshape(-1, 3)
    if not len(F) or len(ext) != len(V) or len(M) < 4 or not len(Fn) or np.linalg.norm(z) < 1e-6 or not np.isfinite(V).all():
        return {"aprueba": False, "avisos": ["llegaron vacíos o inválidos el pilar, su intradós marcado, su margen, el vecino o el eje."]}
    if ext.all():
        return {"aprueba": False, "avisos": ["el pilar llegó sin intradós marcado: sin eso no hay cómo no tocarlo."]}
    z = z / np.linalg.norm(z)
    c0 = M.mean(0)
    x = np.cross(z, [1.0, 0, 0]) if abs(z[0]) < 0.9 else np.cross(z, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    R = np.vstack([x, np.cross(z, x), z])
    loc = lambda q: (np.asarray(q, float) - c0) @ R.T  # noqa: E731
    Nl = loc(Vn)
    try:
        ant = None
        if a.get("antagonista") in estado["mallas"]:
            Na, Fa = estado["mallas"][a["antagonista"]]
            ant = (loc(Na), np.asarray(Fa))
        zona = {} if a.get("zona_protegida_mm") is None else {"zona_protegida_mm": float(a["zona_protegida_mm"])}
        aj = ajustar(loc(V), F, loc(M), obj, antagonista=ant, vecinos={"pilar_vecino": (Nl, Fn, Nl.mean(0))}, politica=pol,
                     bloquear=False, fijos=~ext, **zona)
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    W = aj.vertices @ R + c0
    intrados = float(np.abs(W[~ext] - V[~ext]).max())
    o = aj.medidas["obstaculos"]["pilar_vecino"]
    return {
        "aprueba": bool(aj.aprueba and intrados < 1e-6),
        "avisos": [h["mensaje"] for h in aj.hallazgos],
        "hallazgos": aj.hallazgos,
        "medidas": {**aj.medidas, "intrados_movido_max_mm": intrados},
        "solape_antes_mm": round(max(0.0, -o["hueco_min_antes_mm"]), 4),
        "solape_despues_mm": o["penetracion_max_mm"],
        "objetivos": {"vecino_mm": obj.vecino_mm, "entrada_vecino_mm": obj.entrada_vecino_mm, "fuente": obj.fuente},
        "posiciones": W.ravel().tolist(),
    }


@operacion("eje_comun_munones", "el eje de inserción del puente que menos retención deja sumando todos sus muñones — munon.eje_comun")
def _eje_comun_munones(estado, a):
    """Un candidato a eje común del puente sacado de los MUÑONES (`munon.eje_comun`), no de las cáscaras. `pilares`:
    [{malla, margen, fdi}], `eje`: desde dónde buscar (la media de los ejes de los pilares), en un cono de 20°. No decide:
    lo juzga `retencion_pilar` como a los otros candidatos."""
    from munon import eje_comun
    ps = []
    for p in a.get("pilares") or []:
        if p.get("malla") not in estado["mallas"]:
            return {"aprueba": False, "avisos": [f"Falta la malla «{p.get('malla')}» (la arcada con el pilar {p.get('fdi')})."]}
        V, F = estado["mallas"][p["malla"]]
        ps.append((V, F, _plana(p["margen"])))
    if len(ps) < 2:
        return {"aprueba": False, "avisos": ["Un puente tiene por lo menos dos pilares."]}
    r = eje_comun(ps, a["eje"])
    if not r["ok"]:
        return {"aprueba": False, "avisos": [f"No se pudo buscar el eje desde los muñones: {r['motivo']}"]}
    return {"aprueba": True, "avisos": [], "eje": r["eje"].tolist(), "giro_grados": r["giro_grados"],
            "retentiva_mm2": r["retentiva_mm2"], "retentiva_eje0_mm2": r["retentiva_eje0_mm2"]}


@operacion("retencion_pilar", "el muñón de un pilar cortado por su margen y la conicidad de cada pared contra el eje del puente — munon")
def _retencion_pilar(estado, a):
    """¿Entra este pilar por el eje común del puente? `munon` corta la arcada por el `margen` del pilar (vecinos y encía
    quedan del otro lado) y `conicidad` mide cada pared contra `eje` como un paralelizador. Una pared con ángulo negativo
    retiene contra ese eje: el puente no entra sin bloquear esa retención. El signo es geometría, no un umbral; los 5°
    por pared que se muestran al lado son la convergencia recomendada (Goodacre 2001), no un límite que decida."""
    from munon import conicidad, munon
    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"Falta la malla «{nombre}» (la arcada con el pilar)."]}
    V, F = estado["mallas"][nombre]
    M = _plana(a["margen"])
    pilar = f"el pilar {a['fdi']}" if a.get("fdi") else "el pilar"
    r = munon(V, F, M, a["eje"])
    if not r["ok"]:
        return {"aprueba": False, "medido": False, "avisos": [f"No se pudo medir {pilar}: {r['motivo']}"]}
    c = conicidad(V, F, r["caras"], M, a["eje"])
    if not c["ok"]:
        return {"aprueba": False, "medido": False, "avisos": [f"No se pudo medir {pilar}: {c['motivo']}"]}
    avisos = []
    if c["retentivos"]:
        avisos.append(f"{pilar} retiene contra el eje del puente: {c['retentivos']} de {c['sectores']} sectores de su pared "
                      f"se abren hacia oclusal (la peor, {c['min_grados']:.1f}°). El puente no entra por ese eje sin "
                      f"bloquear la retención, y donde se bloquea queda más cemento y menos retención: revisar el "
                      f"tallado de ese pilar o el eje.")
    out = {}
    if a.get("malla_munon"):
        # el muñón solo, reindexado, para pintar en la pantalla sus retenciones contra un eje que se mueve en vivo
        Fm = np.asarray(F)[r["caras"]]
        iv, inv = np.unique(Fm, return_inverse=True)
        out["munon"] = {"posiciones": np.asarray(V, float)[iv].ravel().round(4).tolist(),
                        "indices": inv.reshape(-1, 3).ravel().tolist()}
    aprueba = not avisos
    if r["salteados"]:
        avisos.append(f"en {pilar}, {len(r['salteados'])} punto(s) del margen caen en otra superficie (un vecino a décimas de "
                      f"mm, cerca de ({', '.join(f'{x:.1f}' for x in r['salteados'][0])})): el corte los saltea; revisar "
                      f"el margen ahí.")
    for sl in r["saltos"]:
        avisos.append(f"en {pilar} el margen salta un surco cerca de ({', '.join(f'{x:.1f}' for x in sl['punto'])}): "
                      f"entre dos puntos seguidos hay {sl['en_linea_recta_mm']} mm en línea recta y "
                      f"{sl['por_la_malla_mm']} mm por la malla. El corte lo rodea; revisar que el margen vaya por el "
                      f"borde del tallado ahí.")
    return {"aprueba": aprueba, "medido": True, "avisos": avisos, **out, "saltos": r["saltos"], "salteados": r["salteados"],
            "conicidad": {k: c[k] for k in ("sectores", "min_grados", "mediana_grados", "retentivos", "alto_medido_mm", "por_sector")},
            "referencia": "convergencia recomendada: 10° total, 5° por pared (Goodacre CJ, Campagni WV, Aquilino SA. "
                          "J Prosthet Dent 2001;85:363-76)"}


@operacion("encia_pontico","mide la base del póntico contra la encía: cuánto se mete y a qué distancia quedó, contra lo pedido")
def _encia_pontico(estado, a):
    """La base del póntico (después de «Adaptar a la encía», `Pontico.adaptar_a_encia` en Geometria) MEDIDA contra la
    arcada (`puente.base_sobre_encia`). `posiciones`/`indices` el póntico; `encia` la malla de la arcada; `eje` el del
    puente; `anillo` (su centro es el del póntico); `hueco_mm`; `separacion_mm` con su `fuente` (la misma que se le
    pidió a la adaptación): sin fuente no se mide contra nada."""
    from puente import base_sobre_encia
    f = str(a.get("fuente") or "").strip().lower()
    if not f or "supuest" in f:
        return {"aprueba": False, "avisos": ["Sin fuente de la separación sobre la encía no hay contra qué medir la base."]}
    if a.get("encia") not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"Falta la malla «{a.get('encia')}» (la arcada con el reborde)."]}
    V, F = _plana(a["posiciones"]), np.asarray(a["indices"], np.int64).reshape(-1, 3)
    if not len(F) or not np.isfinite(V).all():
        return {"aprueba": False, "avisos": ["el póntico llegó vacío o con coordenadas inválidas."]}
    Ne, Fe = estado["mallas"][a["encia"]]
    centro = _plana(a["anillo"]).mean(0)
    med, avisos = base_sobre_encia(V, F, np.asarray(Ne, float), np.asarray(Fe), a["eje"], centro, float(a["hueco_mm"]),
                                   float(a["separacion_mm"]))
    return {"aprueba": not avisos, "avisos": avisos, "medidas": med, "fuente": a["fuente"]}


@operacion("plan_unidades", "valida el plan de varias piezas: qué se hace en cada diente, cuáles van unidos, material y color")
def _plan_unidades(estado, a):
    """Lo que marca el odontograma, validado (`unidades.planificar`): uniones sólo entre vecinos y simétricas, puentes
    en orden de arcada, sin cantiléver, un material por puente, color de la guía VITA, material con fuente. Con
    `unir` = {a, b, unir?} aplica antes la regla de Apex (unir vuelve pilares; separar, coronas)."""
    from unidades import planificar, unir
    lista = list(a.get("unidades") or [])
    u = a.get("unir")
    if u:
        d = unir({int(x["fdi"]): dict(x) for x in lista}, int(u["a"]), int(u["b"]), bool(u.get("unir", True)))
        lista = [{**v, "fdi": f} for f, v in d.items()]
    return planificar(lista)


@operacion("medir_puente", "mide el puente fusionado: estanco, área REAL de cada conector, intradós intacto, antagonista")
def _medir_puente(estado, a):
    """El puente que fusionó Apex (`Puente.fusionar`, Geometria) MEDIDO, sin creerle a lo declarado.

    · el área de cada conector (`puente.medir_conectores`: la sección más angosta ±1,5 mm alrededor de su centro).
      Más angosta que la declarada NO aprueba.
    · el intradós de cada pilar: la fusión no lo tiene que tocar (el cemento ya lo midió «Sólido» pilar por pilar).
      Se busca cada vértice del intradós (`externos` = 0) en el puente: la distancia máxima tiene que ser ~0.
    · las rendijas junto a cada conector (`puente.rendijas_por_conector`): Apex acepta la fusión aunque queden, en vez
      de rehacerla por vóxeles (que mueve el intradós). Las que agregó la fusión no aprueban; las que ya traía la cáscara
      de un pilar se cuentan aparte (`de_pilares`) y el aviso es de su «Sólido» (`medir_solido`), no de acá.
    · estanco (si no, no se fabrica) y el antagonista, si se da su malla.
    `posiciones`/`indices` el puente; `conectores` de a 9 (fdi a, fdi b, centro xyz, eje xyz, área declarada);
    `pilares`: [{posiciones, externos, indices?}] (con `indices`, las rendijas de su cáscara no se cuentan como de la
    fusión); `espesor_minimo_mm` (+ `rampa_mm`, `oclusal`, `espesor_incremento_oclusal_mm`): el espesor medido sobre el
    fusionado, de la cara externa al intradós de cualquier pilar; `pilares_fdi` (las piezas que son pilar; el resto de las unidades de los conectores son pónticos: lo usa
    «Enviar»); `antagonista` (opcional).
    `agrandar_conectores`: el conector más angosto que lo declarado se AGRANDA (`puente.agrandar_conector`) sin mover
    el intradós (`externos` del puente, o el de los `pilares`) y, con `oclusal`, hacia gingival (el techo, del lado del
    antagonista, queda); lo que sigue se mide sobre el agrandado; si alguno no llega, se dice. Con `encia` (la malla de la
    arcada de trabajo), lo que movió el agrandado se mide contra ella: si se mete en la encía más que antes, no aprueba. Devuelve `agrandados` y, si se movió algo, las `posiciones` nuevas (mismas caras).
    """
    import trimesh
    from scipy.spatial import cKDTree

    from exportar_stl import escribir_stl
    from puente import antagonista_por_conector, medir_conectores, rendijas_por_conector

    V, F = _plana(a["posiciones"]), np.asarray(a["indices"], np.int64).reshape(-1, 3)
    if not len(F) or not np.isfinite(V).all():
        return {"aprueba": False, "avisos": ["el puente llegó vacío o con coordenadas inválidas."]}
    C = _plana(a.get("conectores") or [], 9)
    if not len(C):
        return {"aprueba": False, "avisos": ["el puente llegó sin conectores: no hay nada que lo una."]}
    agrandados, avisos_agr = [], []
    if a.get("agrandar_conectores"):
        from puente import agrandar_conector
        ext_p = np.asarray(a.get("externos") or [], bool)
        if len(ext_p) == len(V):
            fijo = ~ext_p
        else:
            fijo = np.zeros(len(V), bool)
            a0 = cKDTree(V)
            for p in a.get("pilares") or []:
                P, e_ = _plana(p["posiciones"]), np.asarray(p["externos"], bool)
                if len(e_) == len(P) and (~e_).any():
                    d_, i_ = a0.query(P[~e_])
                    fijo[i_[d_ < 1e-6]] = True
        V_antes_agr, movidos = V.copy(), []
        for c in C:
            par = [int(c[0]), int(c[1])]
            try:
                g_ = agrandar_conector(trimesh.Trimesh(V, F, process=False), c[2:5], c[5:8], float(c[8]), fijos=fijo,
                                       oclusal=a.get("oclusal"))
            except ValueError as e:
                agrandados.append({"par": par, "no_corre": str(e)})
                continue
            movidos.append(np.linalg.norm(np.asarray(g_["vertices"], float) - V, axis=1) > 0.01)
            V = np.asarray(g_["vertices"], float)
            agrandados.append({"movido": True, "par": par, "antes_mm2": g_["antes_mm2"], "despues_mm2": g_["despues_mm2"],
                               "factor": g_["factor"], "perfil": g_["perfil"], "movido_max_mm": g_["movido_max_mm"], "llega": g_["llega"],
                               "plegadas_nuevas": max(0, g_["plegadas"] - g_["plegadas_antes"])})
            if not g_["llega"]:
                avisos_agr.append(f"el conector {par[0]}-{par[1]} no se pudo agrandar hasta {float(c[8]):.1f} mm² sin tocar "
                                  f"las coronas: agrandarlo a mano (esculpir) o revisar el diseño.")
        # lo que agregó cada agrandado, contra la encía: la distancia a su superficie con el signo de la normal de la
        # cara más cercana (el escaneo es abierto: el número de giro no sirve, daba 2,7 mm «adentro» antes y después)
        if a.get("encia") in estado["mallas"]:
            Ne, Fe = (np.asarray(x) for x in estado["mallas"][a["encia"]])
            enc = trimesh.Trimesh(Ne.astype(float), Fe, process=False)

            def con_signo(P):
                cp_, d_, t_ = mas_cercano(enc, P)
                return d_ * np.sign(np.einsum("ij,ij->i", P - cp_, enc.face_normals[t_]) + 1e-12)
            for x, mov in zip([x for x in agrandados if "movido" in x], movidos):
                if not mov.any():
                    continue
                antes_ = float(max(0.0, -con_signo(V_antes_agr[mov]).min()))
                despues_ = float(max(0.0, -con_signo(V[mov]).min()))
                x["encia"] = {"antes_mm": antes_, "despues_mm": despues_}
                if despues_ > antes_ + 0.02:
                    avisos_agr.append(f"lo que agregó el agrandado del conector {x['par'][0]}-{x['par'][1]} se mete "
                                      f"{1000 * despues_:.0f} µm en la encía (antes {1000 * antes_:.0f}): no hay lugar hacia "
                                      f"gingival; agrandarlo a mano hacia vestibular o lingual, o aceptar un área menor con su fuente.")
        for x in agrandados:
            x.pop("movido", None)
    m = trimesh.Trimesh(V, F, process=True)
    estanco = bool(m.is_watertight)
    conectores, avisos = medir_conectores(m, [{"par": [int(c[0]), int(c[1])], "centro": c[2:5], "eje": c[5:8],
                                               "area_declarada_mm2": float(c[8])} for c in C])
    avisos = avisos_agr + avisos
    if not estanco:
        avisos.append("el puente NO es estanco: no se puede fabricar ni medir su volumen.")
    cascaras = [trimesh.Trimesh(_plana(p["posiciones"]), np.asarray(p["indices"], np.int64).reshape(-1, 3), process=False)
                for p in (a.get("pilares") or []) if p.get("indices")]
    for cm, r in zip(conectores, rendijas_por_conector(m, [{"centro": c[2:5]} for c in C], tuple(cascaras))):
        cm["rendijas"] = r
        if r["nuevas"]:
            avisos.append(f"la fusión dejó {r['nuevas']} rendija(s) (caras casi opuestas) junto al conector "
                          f"{cm['par'][0]}-{cm['par'][1]}: la fresa no las copia. Suavizar el conector ahí.")
    arbol = cKDTree(V)
    intrados = []
    for i, p in enumerate(a.get("pilares") or []):
        P, ext = _plana(p["posiciones"]), np.asarray(p["externos"], bool)
        Q = P[~ext] if len(ext) == len(P) else P[:0]
        if not len(Q):
            intrados.append({"pilar": i + 1, "no_corre": "el pilar llegó sin intradós marcado"})
            continue
        d = arbol.query(Q)[0]
        intrados.append({"pilar": i + 1, "movido_max_mm": float(d.max()), "conservado_pct": float(100 * (d < 1e-4).mean())})
        if d.max() > 0.005:
            avisos.append(f"la fusión movió el intradós del pilar {i + 1} hasta {1000 * d.max():.0f} µm: el cemento que "
                          f"midió «Sólido» ya no vale. No fabricar.")
    ant = None
    if a.get("antagonista") in estado["mallas"]:
        from contactos import medir
        Na, Fa = estado["mallas"][a["antagonista"]]
        try:
            ca = medir(V, F, np.asarray(Na, float), np.asarray(Fa))
            ant = {"penetracion_max_mm": float(ca.penetracion_max_mm), "contacto_mm2": float(ca.contacto_mm2)}
            por_con = antagonista_por_conector(V, ca.distancias_mm, [{"centro": c[2:5]} for c in C])
            for cm, pen in zip(conectores, por_con):
                cm["antagonista_mm"] = pen
                if pen > 0.02:
                    avisos.append(f"el conector {cm['par'][0]}-{cm['par'][1]} se mete {1000 * pen:.0f} µm en el "
                                  f"antagonista: bajarlo {pen + 0.05:.2f} mm hacia gingival y volver a fusionar.")
            if ca.penetracion_max_mm > 0.02 and max(por_con, default=0.0) < ca.penetracion_max_mm - 0.005:
                avisos.append(f"el puente se mete {1000 * ca.penetracion_max_mm:.0f} µm en el antagonista fuera de los "
                              f"conectores: volver a «Oclusión» en esa unidad.")
        except ValueError as e:
            ant = {"no_corre": str(e)[:200]}
    # el espesor del puente FUSIONADO (`puente.espesor_del_puente`): lo que la fusión dejó adentro ya no es pared
    espesor = None
    esp_min = float(a.get("espesor_minimo_mm") or 0.0)
    if esp_min > 0 and a.get("pilares"):
        from puente import espesor_del_puente
        espesor, av_esp = espesor_del_puente(
            V, [(_plana(p["posiciones"]), np.asarray(p["externos"], bool), np.asarray(p.get("indices") or [], np.int64))
                for p in a["pilares"]], esp_min, float(a.get("rampa_mm") or 0.0), oclusal=a.get("oclusal"),
            incremento_oclusal_mm=float(a.get("espesor_incremento_oclusal_mm") or 0.0),
            nombres=[int(x) for x in (a.get("pilares_fdi") or [])])
        avisos += av_esp
    with open(os.path.join(estado["salida"], "puente.stl"), "wb") as fh:
        fh.write(escribir_stl(V, F, "puente"))
    # para «Enviar»: sale ESTE puente, el medido, con sus pilares y lo que se midió de cada conector
    estado["puente"] = {"V": V, "F": F, "aprueba": bool(estanco and not avisos), "avisos": list(avisos),
                        "conectores": conectores, "pilares_fdi": [int(x) for x in (a.get("pilares_fdi") or [])],
                        "antagonista_malla": a.get("antagonista") if a.get("antagonista") in estado["mallas"] else None,
                        "volumen_mm3": float(m.volume) if estanco else None, "antagonista": ant,
                        "eje": a.get("oclusal"),  # el eje común de inserción con que se fusionó
                        "parametros": {k: a[k] for k in _PARAMETROS_CAM if a.get(k) not in (None, "")}}
    return {
        "aprueba": bool(estanco and not avisos),
        "avisos": avisos,
        "estanco": estanco,
        "volumen_mm3": float(m.volume) if estanco else None,
        "triangulos": int(len(F)),
        "conectores": conectores,
        "intrados": intrados,
        "antagonista": ant,
        "espesor": espesor,
        "stl": "puente.stl",
        **({"agrandados": agrandados} if a.get("agrandar_conectores") else {}),
        **({"posiciones": V.ravel().tolist()} if any(x.get("movido_max_mm", 0) > 0 for x in agrandados) else {}),
    }


def cierre_al_margen(V: np.ndarray, F: np.ndarray, margen: np.ndarray, paso_mm: float = 0.1) -> dict:
    """La distancia de la curva del margen (cerrada, remuestreada cada `paso_mm`) a la superficie del sólido. Bien
    puesta sobre la cáscara de Apex, cuyo borde ES el margen: `pared_al_margen` tira un rayo horizontal a la altura
    exacta del margen, que roza ese borde (en el 16 del puente virtual, 60 % de los ángulos sin pared y 4,9 mm de
    máximo por un rayo que pegó en la pared de enfrente)."""
    import trimesh

    M = np.asarray(margen, float)
    seg = np.roll(M, -1, axis=0) - M
    largo = np.linalg.norm(seg, axis=1)
    pts = np.vstack([M[i] + seg[i] * np.linspace(0, 1, max(1, int(np.ceil(largo[i] / paso_mm))), endpoint=False)[:, None]
                     for i in range(len(M))])
    d = mas_cercano(trimesh.Trimesh(V, F, process=False), pts)[1]
    return {"max_mm": float(d.max()), "p95_mm": float(np.percentile(d, 95)), "media_mm": float(d.mean()), "puntos": int(len(pts))}


#: Los parámetros de diseño que viajan al caso (`exportar_caso`), tal como se usaron para armar y medir, con su fuente.
_PARAMETROS_CAM = ("espaciador_mm", "rampa_mm", "espesor_minimo_mm", "espesor_incremento_oclusal_mm", "fuente")


@operacion("reducir_corona", "la estructura para estratificar: la corona achicada lo que ocupa la cerámica, o la cofia")
def _reducir_corona(estado, a):
    """`malla` (la arcada), `oclusal` (el eje de «Corona») y `reduccion_mm` + `fuente` (la reducción del fabricante de la
    cerámica de recubrimiento) o `cofia: true`, más `espaciador_mm` y `espesor_minimo_mm` del material (el piso que la
    estructura no pasa). Parte de la corona ajustada (`oclusiones`) y del muñón cortado por el
    margen; devuelve `reducida_<malla>.stl` para armar la cáscara encima (`reducir_corona.py`)."""
    from exportar_stl import escribir_stl
    from munon import munon as _munon
    from reducir_corona import reducir

    nombre = a["malla"]
    if nombre not in estado.get("oclusiones", {}):
        return {"aprueba": False, "avisos": ["Falta ajustar la oclusión: la estructura sale de la corona ya en contacto."]}
    if nombre not in estado["margenes"]:
        return {"aprueba": False, "avisos": ["Falta el margen."]}
    W, F = estado["oclusiones"][nombre]
    A, FA = estado["mallas"][nombre]
    oc = np.asarray(a["oclusal"], float)
    rm = _munon(A, FA, np.asarray(estado["margenes"][nombre], float), oc)
    if not rm["ok"]:
        return {"aprueba": False, "avisos": [f"el muñón no se pudo cortar por el margen: {rm['motivo']}"]}
    mf = np.asarray(FA)[rm["caras"]]
    try:
        # el piso: cemento + espesor mínimo del material (los de «Sólido», con su fuente) + un vóxel, para que el
        # redondeo de la grilla no lo deje por debajo
        piso = float(a["espaciador_mm"]) + float(a["espesor_minimo_mm"]) + 0.05
        r = reducir(W, F, np.asarray(A, float), mf, oc, None if a.get("cofia") else float(a["reduccion_mm"]),
                    a.get("fuente", ""), piso_mm=piso)
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    with open(os.path.join(estado["salida"], f"reducida_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(r["V"], r["F"], f"reducida_{nombre}"))
    return {"aprueba": True, "avisos": [], "medidas": r["medidas"], "stl": f"reducida_{nombre}.stl"}


@operacion("tallado_virtual", "el diente sin tallar, tallado en la computadora: el muñón del provisorio cáscara — preparacion_virtual.preparar")
def _tallado_virtual(estado, a):
    """EL PROVISORIO CÁSCARA (eggshell): se hace ANTES de tallar, sobre el escaneo del diente sano. Su cara de afuera es
    la corona diseñada; la de adentro, la preparación que se va a hacer, tallada acá en la computadora con las
    reducciones que se declaran (axial, oclusal, convergencia; con fuente). En el sillón se rebasa sobre el diente ya
    tallado.

    Recibe `malla` (con su margen: la línea de la encía del diente sano), `fdi`, `oclusal` (el eje de inserción de la
    corona), `reduccion_axial_mm`, `reduccion_oclusal_mm`, `convergencia_grados` y `fuente`. Talla las caras de adentro
    del margen (`munon`) con `preparacion_virtual.preparar`, deja la arcada tallada cargada como otra malla (`malla`
    de la respuesta) y escribe su STL. Devuelve el margen del muñón tallado (sobre esa malla) y lo medido: la reducción
    real en el tercio medio, el margen sobre la malla y si la costura quedó cerrada y sin cruces."""
    import trimesh

    from munon import munon as _munon
    from preparacion_virtual import Parametros, preparar
    nombre = a.get("malla")
    if nombre not in estado["mallas"] or nombre not in estado["margenes"]:
        return {"aprueba": False, "avisos": [f"Falta la malla «{nombre}» o su margen: primero «Margen»."]}
    f = str(a.get("fuente") or "").strip()
    if not f or "supuest" in f.lower():
        return {"aprueba": False, "avisos": ["las reducciones de la preparación van con su fuente (protocolo, literatura, "
                                             "fabricante del material): sin ella no se talla."]}
    try:
        ax, oc_mm, conv = float(a["reduccion_axial_mm"]), float(a["reduccion_oclusal_mm"]), float(a["convergencia_grados"])
        fdi = int(a["fdi"])
        eje = np.asarray(a["oclusal"], float)
    except (KeyError, TypeError, ValueError) as e:
        return {"aprueba": False, "avisos": [f"faltan las reducciones, la pieza o el eje: {e}"]}
    if not (0.3 <= ax <= 2.5 and 0.5 <= oc_mm <= 3.0 and 2.0 <= conv <= 30.0):
        return {"aprueba": False, "avisos": ["fuera de rango: axial 0,3–2,5 mm, oclusal 0,5–3 mm, convergencia 2–30°."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    margen = np.asarray(estado["margenes"][nombre], float)
    rm = _munon(V, F, margen, eje)
    if not rm.get("ok"):
        return {"aprueba": False, "avisos": [f"no se pudo cortar el diente por el margen: {rm.get('motivo')}"]}
    et = np.zeros(len(F), int)
    et[rm["caras"]] = fdi
    try:
        res = preparar(trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=False), et, fdi,
                       Parametros(reduccion_axial_mm=ax, reduccion_oclusal_mm=oc_mm, convergencia_total_grados=conv,
                                  fuente=f), eje=eje)
    except ValueError as e:
        return {"aprueba": False, "avisos": [f"el tallado no salió: {e}"]}
    pr = res["preparada"]
    nuevo = f"{nombre}_tallada"
    estado["mallas"][nuevo] = (np.asarray(pr.vertices, float), np.asarray(pr.faces))
    from exportar_stl import escribir_stl
    with open(os.path.join(estado["salida"], f"tallada_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(np.asarray(pr.vertices, float), np.asarray(pr.faces), f"tallada_{nombre}"))
    # el diente sano por arriba del margen: la cara de afuera del provisorio cuando se copia el diente (Apex tira rayos
    # desde adentro contra la pieza colocada; abierta por el margen le sirve igual)
    ci = res["corona_ideal"]
    with open(os.path.join(estado["salida"], f"diente_sano_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(np.asarray(ci.vertices, float), np.asarray(ci.faces), f"diente_sano_{nombre}"))
    m = res["medidas"]
    avisos = []
    if m["aristas_de_borde_en_el_margen"] or m["autointersecciones_en_el_margen"]:
        avisos.append(f"la costura del muñón tallado no quedó limpia ({m['aristas_de_borde_en_el_margen']} rendijas, "
                      f"{m['autointersecciones_en_el_margen']} cruces junto al margen): el intradós ahí no es confiable.")
    if m["margen_a_malla_max_mm"] > 0.05:
        avisos.append(f"el margen del muñón tallado queda hasta {m['margen_a_malla_max_mm']:.2f} mm despegado de la malla.")
    paso = max(1, len(res["margen"]) // 48)
    return {"aprueba": not avisos, "avisos": avisos, "malla": nuevo, "stl": f"tallada_{nombre}.stl",
            "diente_stl": f"diente_sano_{nombre}.stl",
            "margen": np.round(res["margen"][::paso], 4).tolist(),
            "medidas": {"reduccion_mediana_mm": round(m["reduccion_mediana_mm"], 3),
                        "reduccion_p10_mm": round(m["reduccion_p10_mm"], 3), "reduccion_p90_mm": round(m["reduccion_p90_mm"], 3),
                        "pedida": {"axial_mm": ax, "oclusal_mm": oc_mm, "convergencia_grados": conv, "fuente": f},
                        "margen_a_malla_max_mm": round(m["margen_a_malla_max_mm"], 4)},
            "procedencia": {"modulo": "Motor/preparacion_virtual.py preparar"}}


@operacion("medir_solido", "mide el sólido que armó la cáscara de Apex: cemento REAL, penetración, estanca, cierre al margen")
def _medir_solido(estado, a):
    """El sólido de la corona (la cáscara de Apex, armada en el navegador) MEDIDO acá, contra el muñón y el margen.

    Medido en el banco (`docs/general-apex.md`, fase 2), la cáscara de Apex deja más cemento que el declarado (~40 µm
    de más sin compensación de fresa; ~70 con ella). Por eso lo que se muestra es el cemento MEDIDO: la distancia de
    los puntos del muñón (adentro del margen, por encima de la rampa + 0,5 mm) a la corona. Un punto del muñón ADENTRO
    del material es penetración: la corona no asienta. Más el cierre: la curva del margen a la superficie (`cierre_al_margen`)
    y si el sólido es estanco (si no, no se puede fabricar ni medir el volumen).

    `posiciones` (x,y,z planos) e `indices` (de a tres), en las coordenadas de la malla `malla` (la arcada); `oclusal`
    la dirección del paso «Corona»; `espaciador_mm` y `rampa_mm` los declarados; `auditoria` la de Apex, tal cual.
    `tipo: "carilla"`: `oclusal` es el eje de inserción de la carilla (vestibular, `Solido.eje`) y el muñón es la
    ventana tallada (adentro del margen a más de la rampa, mirando al eje), no lo que sube por encima del margen.

    EL ESPESOR (fase 3): con `externos` (1 por vértice de la superficie externa, 0 del intradós) y `espesor_minimo_mm`
    (más `espesor_incremento_oclusal_mm` en el tercio oclusal o incisal, si el fabricante pide más ahí),
    la distancia de lo externo a la superficie del intradós, LEJOS del margen (a más de rampa + 0,5 mm de la curva: en
    el margen el espesor es ~0 por construcción). Con `franja_margen` {minimo_mm, transicion_mm, fuente} se mide desde
    la rampa: junto a la curva rige ese mínimo y sube en línea recta hasta el general a `transicion_mm`. Por debajo del mínimo del material no aprueba: se rompe o no se fresa.
    EL ANTAGONISTA DESPUÉS DE LA CÁSCARA: la cáscara de Apex trae su propio piso de espesor y empuja la superficie
    afuera, hacia el antagonista que «Oclusión» dejó en contacto justo; se mide de nuevo (`contactos.medir`) y se dice.
    """
    import trimesh

    from exportar_draco import codificar
    from linea_margen import TOLERANCIA_MM
    from exportar_stl import escribir_stl

    nombre = a["malla"]
    # `margen` explícito: en un puente los dos pilares están en la MISMA arcada y el Motor guarda un margen por malla
    if nombre not in estado["mallas"] or (nombre not in estado["margenes"] and not a.get("margen")):
        return {"aprueba": False, "avisos": [f"Falta la malla «{nombre}» o su margen: primero «Margen» y «Corona»."]}
    V = np.asarray(a["posiciones"], float).reshape(-1, 3)
    F = np.asarray(a["indices"], np.int64).reshape(-1, 3)
    if not len(F) or not np.isfinite(V).all():
        return {"aprueba": False, "avisos": ["El sólido llegó vacío o con coordenadas inválidas."]}
    oc = np.asarray(a["oclusal"], float)
    oc = oc / np.linalg.norm(oc)
    # CORONA SOBRE IMPLANTE: el canal del tornillo que abrió la chimenea (`Solido.chimenea` en el navegador). Su diámetro
    # es del fabricante del implante: sin fuente no se mide (y no se aprueba).
    canal = a.get("canal")
    en_canal = np.zeros(len(V), bool)
    if canal:
        if not str(canal.get("fuente", "")).strip():
            return {"aprueba": False, "avisos": ["el diámetro del canal del tornillo va con su fuente (el fabricante del "
                                                 "implante): sin ella no se mide."]}
        o_c, w_c = np.asarray(canal["origen"], float), np.asarray(canal["eje"], float)
        w_c = w_c / np.linalg.norm(w_c)
        from canal_tornillo import en_canal as _en_canal
        en_canal = _en_canal(V, o_c, w_c, float(canal["diametro_mm"]))
    margen = _plana(a["margen"]) if a.get("margen") else np.asarray(estado["margenes"][nombre], float)
    c0 = margen.mean(0)
    x = np.cross(oc, [1.0, 0, 0]) if abs(oc[0]) < 0.9 else np.cross(oc, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    R = np.vstack([x, np.cross(oc, x), oc])          # mundo → local (filas)
    loc = lambda p: (np.asarray(p, float) - c0) @ R.T   # noqa: E731
    Vl, Ml = loc(V), loc(margen)
    solido = trimesh.Trimesh(Vl, F, process=False)
    estanca = bool(solido.is_watertight)

    # el muñón: vértices de la arcada adentro del margen (por ángulo) y por encima de la rampa + 0,5 mm
    # `munon_de`: la malla de donde sale el muñón, si no es la del caso (el provisorio cáscara: la arcada tallada en la
    # computadora; el sólido, el margen y la aprobación siguen siendo de la del caso)
    de = a.get("munon_de") or nombre
    if de not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{de}» (el muñón) no está cargada: primero «Tallar en la computadora»."]}
    Al = loc(estado["mallas"][de][0])
    th_m = np.arctan2(Ml[:, 1], Ml[:, 0]); o = np.argsort(th_m)
    th = np.arctan2(Al[:, 1], Al[:, 0])
    r_m = np.interp(th, th_m[o], np.hypot(Ml[o, 0], Ml[o, 1]), period=2 * np.pi)
    z_m = np.interp(th, th_m[o], Ml[o, 2], period=2 * np.pi)
    rampa = float(a.get("rampa_mm", 1.0))
    carilla = a.get("tipo") == "carilla"
    if carilla:
        # la ventana de la carilla, vista por su eje (vestibular): adentro del margen a más de la rampa, de frente al eje
        # (sin mirar el signo de la normal: el bobinado del escaneo no siempre viene bien) y del lado de afuera (la
        # cara palatina también cae adentro del margen visto así: queda ~5 mm más abajo)
        nv = trimesh.Trimesh(Al, estado["mallas"][de][1], process=False).vertex_normals
        sel = (np.hypot(Al[:, 0], Al[:, 1]) < r_m - rampa) & (np.abs(nv[:, 2]) > 0.3) & (Al[:, 2] > Ml[:, 2].min() - 1.0)
    else:
        sel = (np.hypot(Al[:, 0], Al[:, 1]) < r_m - 0.1) & (Al[:, 2] - z_m > rampa + 0.5)
    cotas, avisos = {}, []
    if not carilla:
        # el muñón CORTADO por el margen (`munon`), no proyectado: el cilindro del margen a lo largo del eje agarraba
        # superficie sin tallar entre dos pilares contiguos (015 26-27, 11/12: puntos a 2,7 mm del margen y 0,19 mm del
        # antagonista que el «lugar para la corona» leía como falta de reducción, con el muñón a 1,76 mm). Si el corte no
        # sale, queda la proyección y se dice
        from munon import munon as _munon
        rm_ = _munon(estado["mallas"][de][0], estado["mallas"][de][1], margen, oc)
        if rm_["ok"]:
            en_m = np.zeros(len(Al), bool)
            en_m[np.unique(np.asarray(estado["mallas"][de][1])[rm_["caras"]])] = True
            sel &= en_m
            cotas["munon_por"] = "corte por el margen"
        else:
            cotas["munon_por"] = f"proyección del margen (el corte no salió: {rm_['motivo'][:120]})"
    mu = Al[sel][:: max(1, int(sel.sum()) // 4000)]
    if len(mu):
        d = mas_cercano(solido, mu)[1]
        # adentro por el número de giro (`contactos.numero_de_giro`), no por `contains`: los rayos de trimesh sin embree
        # llegaron a 2,6 GB con 200 puntos sobre un puente del banco (021, fase 5) y el proceso murió
        from contactos import numero_de_giro
        adentro = numero_de_giro(mu, Vl, F) > 0.5 if estanca else np.zeros(len(mu), bool)
        real = np.where(adentro, -d, d)
        cotas["cemento"] = {"declarado_mm": float(a.get("espaciador_mm", 0.0)), "mediana_mm": float(np.median(real)),
                            "p10_mm": float(np.percentile(real, 10)), "p90_mm": float(np.percentile(real, 90)),
                            "puntos": int(len(mu))}
        cotas["penetracion_pct"] = float(100 * adentro.mean())
        if adentro.any():
            # DÓNDE: para marcarlos en la pantalla y saber si es la pared, la punta o junto a la rampa (hasta 50, en
            # coordenadas del escaneo, con su alto sobre el margen y cuánto penetra)
            zl = np.interp(np.arctan2(mu[:, 1], mu[:, 0]), th_m[o], Ml[o, 2], period=2 * np.pi)
            ia = np.nonzero(adentro)[0][:: max(1, int(adentro.sum()) // 50)]
            cotas["penetra_donde"] = {"puntos": np.round(mu[ia] @ R + c0, 3).tolist(),
                                      "alto_sobre_margen_mm": np.round(mu[ia, 2] - zl[ia], 2).tolist(),
                                      "alto_munon_mm": round(float((mu[:, 2] - zl).max()), 2),
                                      "penetra_mm": np.round(d[ia], 3).tolist()}
        if adentro.mean() > 0.005:
            avisos.append(f"el muñón penetra la corona en el {100 * adentro.mean():.1f} % de los puntos medidos: la corona "
                          f"no asienta. Revisar el eje de inserción o el espaciador.")
    else:
        avisos.append("no quedaron puntos del muñón adentro del margen para medir el cemento.")
    # el cierre: cada punto del margen (cada 0,1 mm por la curva) a la superficie del sólido. La tolerancia es la del
    # margen (`linea_margen.TOLERANCIA_MM`, con su fuente); antes la juzgaba «Corona» sobre la pared de la corona de
    # biblioteca, que con la cáscara de Apex no es el borde que se fabrica
    cierre = cotas["cierre_margen"] = cierre_al_margen(Vl, F, Ml)
    if cierre["max_mm"] > TOLERANCIA_MM:
        avisos.append(f"el borde del sólido queda a {1000 * cierre['max_mm']:.0f} µm del margen en su peor punto (p95 "
                      f"{1000 * cierre['p95_mm']:.0f} µm), por encima de los {1000 * TOLERANCIA_MM:.0f} µm de tolerancia "
                      f"clínica: ahí la corona no cierra.")
    if not estanca:
        avisos.append("el sólido NO es estanco: no se puede fabricar ni medir su volumen.")
    # las rendijas de la cáscara (no frenan: la auditoría de Apex admite hasta 16 en el puente; se muestran)
    from puente import plegadas
    # se dice dónde caen: las de la rampa del margen (la franja declarada, `rampa_mm`) son el borde en filo, donde la
    # pared entre el diente y el intradós se cierra (en la carilla, un margen puesto sobre diente sin tallar)
    from scipy.spatial import cKDTree
    pl = plegadas(trimesh.Trimesh(Vl, F, process=True))
    en_margen = int((cKDTree(Ml).query(pl)[0] <= rampa).sum()) if len(pl) else 0
    cotas["rendijas"] = int(len(pl))
    cotas["rendijas_en_margen"] = en_margen
    if en_margen:
        avisos.append(f"{en_margen} rendija(s) (caras casi opuestas) a menos de {rampa:.1f} mm del margen: el borde "
                      f"termina en filo, y la fresa no lo copia. " + (
                          "En la carilla es el margen puesto sobre diente sin tallar: llevarlo al borde del tallado."
                          if carilla else "Revisar el asiento antes de fabricar."))
    if len(pl) - en_margen:
        # dónde caen las de lejos: en el intradós, en el tercio oclusal de la cara externa o en sus paredes axiales
        lejos_pl = pl[cKDTree(Ml).query(pl)[0] > rampa]
        ext_v = np.asarray(a.get("externos") or [], bool)
        donde = {}
        if len(ext_v) == len(V):
            de_afuera = ext_v[cKDTree(Vl).query(lejos_pl)[1]]
            # (en la carilla el eje es vestibular: no hay tercio oclusal, toda la cara externa va junta en «axial»)
            z0, z1 = float(Ml[:, 2].mean()), float(Vl[:, 2].max())
            oclusal = (lejos_pl[:, 2] > z0 + 2 * (z1 - z0) / 3) & (not carilla)
            donde = {"intrados": int((~de_afuera).sum()), "oclusal": int((de_afuera & oclusal).sum()),
                     "axial": int((de_afuera & ~oclusal).sum())}
            cotas["rendijas_donde"] = donde
        texto = ("" if not donde else f" ({donde['intrados']} en el intradós, {donde['axial']} en la cara externa)" if carilla
                 else f" ({donde['intrados']} en el intradós, {donde['oclusal']} en el tercio oclusal, {donde['axial']} en las paredes)")
        avisos.append(f"la cáscara trae {len(pl) - en_margen} rendija(s) (caras casi opuestas) lejos del margen{texto}: "
                      f"la fresa no las copia.")
    # el espesor, lejos del margen
    esp_min = float(a.get("espesor_minimo_mm") or 0.0)
    inc = float(a.get("espesor_incremento_oclusal_mm") or 0.0)
    if not 0.0 <= inc < 1.5:
        return {"aprueba": False, "avisos": [f"Incremento oclusal de {inc} mm: fuera de rango (0 a 1,5 mm)."]}
    # LA FRANJA JUNTO AL MARGEN (opcional): sin ella se mide a más de rampa + 0,5 mm, porque en el borde el espesor es ~0
    # por construcción. Declarada —un mínimo junto al margen que sube en línea recta hasta el general a `transicion_mm`
    # de la curva, como los CAD de laboratorio (doc 18)— se mide desde la rampa. Ninguna IFU leída da ese mínimo: sin
    # fuente no se usa.
    fr_d = a.get("franja_margen")
    if fr_d is not None:
        try:
            fr_min, fr_t, fr_f = float(fr_d["minimo_mm"]), float(fr_d["transicion_mm"]), str(fr_d.get("fuente") or "").strip()
        except (KeyError, TypeError, ValueError):
            return {"aprueba": False, "avisos": ["la franja junto al margen necesita `minimo_mm`, `transicion_mm` y `fuente`."]}
        if not fr_f:
            return {"aprueba": False, "avisos": ["el mínimo junto al margen no trae fuente: ninguna IFU leída lo da, así que "
                                                 "tiene que decir de dónde sale."]}
        if not (0 < fr_min < 3 and 0 < fr_t < 10):
            return {"aprueba": False, "avisos": [f"franja junto al margen fuera de rango: mínimo {fr_min} mm (0 a 3), "
                                                 f"transición {fr_t} mm (0 a 10)."]}
    # LA CARILLA POR ZONA: su eje de inserción es vestibular y no corta la pieza en tercios. El tercio incisal se corta por
    # el EJE LARGO: el mandado (`eje_largo`) o la dirección oclusal de la arcada (`caso.oclusal_de_la_arcada`, sin el
    # antagonista). En un anterior el eje largo va inclinado unos grados respecto de esa normal: el corte del tercio se
    # corre otro tanto, y queda dicho en la respuesta de dónde salió el eje.
    eje_largo, eje_largo_origen = None, None
    if carilla and inc > 0:
        try:
            if a.get("eje_largo") is not None:
                eje_largo, eje_largo_origen = np.asarray(a["eje_largo"], float), "mandado"
            else:
                from caso import oclusal_de_la_arcada
                eje_largo, eje_largo_origen = oclusal_de_la_arcada(*estado["mallas"][nombre]), "la arcada (sin antagonista)"
            eje_largo = eje_largo / np.linalg.norm(eje_largo)
            if abs(float(eje_largo @ oc)) > np.cos(np.radians(30)):
                raise ValueError("el eje largo casi coincide con el de inserción (vestibular): así no corta tercios.")
        except ValueError as e:
            return {"aprueba": False, "avisos": [f"el incremento incisal de la carilla necesita el eje largo del diente: {e} "
                                                 f"Se manda el eje largo, o se mide con un solo mínimo (incremento 0)."]}
    ext = np.asarray(a.get("externos") or [], bool)
    bajo = 0
    if len(ext) == len(V) and esp_min > 0 and (~ext).any():
        from scipy.spatial import cKDTree
        from canal_tornillo import caras_de_intrados
        Fi = caras_de_intrados(F, ext, en_canal if canal else None)
        dm = cKDTree(Ml).query(Vl)[0]
        lejos = dm > (rampa if fr_d is not None else rampa + 0.5)
        # la pared del canal del tornillo no es espesor contra el intradós: la mide `canal_tornillo` hacia la cara axial
        q = np.nonzero(ext & lejos & ~en_canal)[0]
        if len(Fi) and len(q):
            intra = trimesh.Trimesh(Vl, Fi, process=False)
            d = mas_cercano(intra, Vl[q])[1]
            # POR ZONA: el tercio oclusal (incisal en un anterior: el mismo corte por el eje) pide `inc` más que las
            # paredes cuando el fabricante lo dice (e.max CAD anterior: 1,5 incisal, 1,2 circular). Mismo corte que las
            # rendijas. La carilla no tiene tercio oclusal: todo con el mínimo general.
            if eje_largo is not None:
                # la carilla: desde lo más cervical del margen hasta lo más incisal de la cáscara, por el eje largo
                hl = (np.asarray(V, float) - c0) @ eje_largo
                z0, z1 = float(((margen - c0) @ eje_largo).min()), float(hl.max())
                ocl = hl[q] > z0 + 2 * (z1 - z0) / 3
            else:
                z0, z1 = float(Ml[:, 2].mean()), float(Vl[:, 2].max())
                ocl = (Vl[q, 2] > z0 + 2 * (z1 - z0) / 3) & (not carilla)
            req = esp_min + inc * ocl
            fr = np.zeros(len(q), bool)
            if fr_d is not None:
                fr = dm[q] < fr_t
                req = np.where(fr, fr_min + (esp_min - fr_min) * dm[q] / fr_t, req)
            debajo = d < req - 0.01
            bajo = int(debajo.sum())
            cotas["espesor"] = {"declarado_mm": esp_min, "incremento_oclusal_mm": inc, "min_mm": float(d.min()),
                                "p1_mm": float(np.percentile(d, 1)), "bajo_minimo": bajo, "puntos": int(len(q))}
            if eje_largo is not None:
                cotas["espesor"]["eje_largo"] = {"eje": eje_largo.round(4).tolist(), "origen": eje_largo_origen}
            if fr_d is not None:
                cotas["espesor"]["franja_margen"] = {
                    "minimo_mm": fr_min, "transicion_mm": fr_t, "fuente": fr_f, "puntos": int(fr.sum()),
                    "min_mm": float(d[fr].min()) if fr.any() else None, "bajo_minimo": int(debajo[fr].sum())}
                if debajo[fr].any():
                    k = np.argmin(d[fr] - req[fr])
                    avisos.append(f"junto al margen el espesor baja a {1000 * d[fr][k]:.0f} µm donde se piden "
                                  f"{1000 * req[fr][k]:.0f} (a {dm[q][fr][k]:.2f} mm de la curva; {int(debajo[fr].sum())} "
                                  f"puntos debajo del mínimo declarado de la franja): el borde se astilla o no se fresa.")
            for zona, sel, minimo in (("oclusal", ocl & ~fr, esp_min + inc), ("axial", ~ocl & ~fr, esp_min)):
                if sel.any():
                    cotas["espesor"][zona] = {"minimo_mm": minimo, "min_mm": float(d[sel].min()),
                                              "bajo_minimo": int(debajo[sel].sum()), "puntos": int(sel.sum())}
                    if inc > 0 and debajo[sel].any():
                        avisos.append(f"el espesor baja a {1000 * d[sel].min():.0f} µm en {int(debajo[sel].sum())} puntos "
                                      f"{'del tercio oclusal o incisal' if zona == 'oclusal' else 'de las paredes'}, por debajo "
                                      f"de los {1000 * minimo:.0f} µm que pide ahí el material: se rompe o no se puede fresar.")
            bajo_gen = int(debajo[~fr].sum())
            if inc == 0 and bajo_gen:
                avisos.append(f"el espesor baja a {1000 * d[~fr].min():.0f} µm en {bajo_gen} puntos, por debajo de los "
                              f"{1000 * esp_min:.0f} µm del material: se rompe o no se puede fresar ahí.")
    if canal:
        from canal_tornillo import medir as medir_canal
        cotas["canal"] = medir_canal(V, F, canal["origen"], canal["eje"], float(canal["diametro_mm"]),
                                     espesor_minimo_mm=esp_min or None, oclusal=oc, externos=a.get("externos"))
        cotas["canal"]["fuente"] = str(canal["fuente"])
        avisos += cotas["canal"]["avisos"]
    # el antagonista, después de la cáscara
    mc = estado.get("marcos_corona", {}).get(nombre)
    # adentro del antagonista NO se aprueba (el mismo umbral que `medir_puente`): el piso de espesor empuja la cara
    # oclusal y lo que «Oclusión» dejó en contacto justo puede volver a entrar
    adentro = False
    if mc and mc["antagonista"] in estado["mallas"]:
        from contactos import medir
        try:
            Na, Fa = estado["mallas"][mc["antagonista"]]
            ca = medir(V, F, np.asarray(Na, float), np.asarray(Fa))
            cotas["antagonista"] = {"penetracion_max_mm": float(ca.penetracion_max_mm), "contacto_mm2": float(ca.contacto_mm2)}
            adentro = ca.penetracion_max_mm > 0.02
            if adentro:
                # dónde: el punto más hundido, su altura sobre el margen y si cae sobre el muñón (como `penetra_donde`)
                kp = int(np.argmin(ca.distancias_mm))
                zl_p = float(np.interp(np.arctan2(Vl[kp, 1], Vl[kp, 0]), th_m[o], Ml[o, 2], period=2 * np.pi))
                cotas["antagonista"]["donde"] = {"punto": np.round(V[kp], 3).tolist(),
                                                 "alto_sobre_margen_mm": round(float(Vl[kp, 2]) - zl_p, 2),
                                                 "radio_mm": round(float(np.hypot(Vl[kp, 0], Vl[kp, 1])), 2),
                                                 "radio_margen_mm": round(float(np.interp(np.arctan2(Vl[kp, 1], Vl[kp, 0]), th_m[o], np.hypot(Ml[o, 0], Ml[o, 1]), period=2 * np.pi)), 2)}
            if adentro:
                avisos.append(f"la cáscara se mete {1000 * ca.penetracion_max_mm:.0f} µm en el antagonista: su piso de "
                              f"espesor empujó la superficie de vuelta hacia arriba. Falta reducción oclusal en la "
                              f"preparación, o un material que admita menos espesor.")
        except ValueError as e:
            cotas["antagonista"] = {"no_corre": str(e)[:200]}
    # EL LUGAR PARA LA CORONA: del muñón al antagonista tiene que caber el cemento más el espesor del material (el de su
    # zona). Si no cabe, la falta es de la PREPARACIÓN: la cáscara sale más fina o se mete en el antagonista, y eso ya lo
    # frenan el espesor y el antagonista de arriba; esto dice la causa y dónde. No frena por sí mismo. La distancia es
    # al punto más cercano del antagonista (no por la normal): nunca es mayor que el lugar real. En un anterior con
    # sobremordida profunda el inferior apoya en el cíngulo, a la altura del margen (012_21: 0,74 mm), y lo que falta se
    # reduce en la palatina del muñón; engrosar la corona por palatino la mete en el antagonista.
    if mc and mc["antagonista"] in estado["mallas"] and len(mu) and esp_min > 0 and not carilla:
        Na, Fa = estado["mallas"][mc["antagonista"]]
        ant = trimesh.Trimesh(loc(Na), np.asarray(Fa), process=False)
        hueco = mas_cercano(ant, mu)[1]
        z0, z1 = float(Ml[:, 2].mean()), float(Vl[:, 2].max())
        # la zona de un punto del muñón es la del material que lo cubre (la cara externa más cercana): la cara oclusal
        # del muñón queda por debajo de los 2/3 de la corona, y por altura caía en «paredes» (Telio en 001_16: 1,50 mm
        # contra 0,86 de pared, cuando arriba pide 1,56; la cáscara reforzada se metía 26 µm en el antagonista)
        ext_v = np.asarray(a.get("externos") or [], bool)
        if len(ext_v) == len(V) and ext_v.any():
            from scipy.spatial import cKDTree
            arriba = Vl[ext_v, 2] > z0 + 2 * (z1 - z0) / 3
            mu_ocl = arriba[cKDTree(Vl[ext_v]).query(mu)[1]]
        else:
            mu_ocl = mu[:, 2] > z0 + 2 * (z1 - z0) / 3
        pide = float(a.get("espaciador_mm", 0.0)) + esp_min + inc * mu_ocl
        falta = pide - hueco
        corto = falta > 0.01
        k = int(np.argmax(falta))                     # el punto más justo: el de menos lugar sobre lo que pide
        cotas["lugar_corona"] = {"min_mm": float(hueco[k]), "pide_mm": float(pide[k]),
                                 "falta_max_mm": float(max(falta[k], 0.0)), "puntos_cortos": int(corto.sum()),
                                 "puntos": int(len(mu)), "punto": np.round(mu[k] @ R + c0, 3).tolist()}
        if corto.any():
            zona = "del tercio oclusal o incisal" if mu_ocl[k] else "de las paredes (en un anterior, casi siempre la palatina)"
            n_ = int(corto.sum())
            avisos.append(f"falta reducción en la preparación: en {n_} punto{'s' if n_ > 1 else ''} {zona} entre el muñón y el "
                          f"antagonista quedan {hueco[k]:.2f} mm y el material pide {pide[k]:.2f} (cemento más espesor "
                          f"mínimo). Reducir el muñón ahí; engrosar la corona hacia el antagonista no la arregla.")
        # Y JUNTO AL MARGEN, si la franja está declarada: de la curva a rampa + 0,5 mm (donde arriba no se mira), contra su
        # mínimo —que sube hasta el general a `transicion_mm`— más el cemento, que sube de 0 en la rampa (sin el espacio
        # del margen declarado: se queda corto antes que inventar un aviso). Es donde apoya el inferior en un anterior
        # con sobremordida profunda (012_21: a 0,06 mm del margen)
        if fr_d is not None:
            h_m = Al[:, 2] - z_m
            sel_f = (np.hypot(Al[:, 0], Al[:, 1]) < r_m - 0.1) & (h_m > 0.0) & (h_m <= rampa + 0.5)
            mf = Al[sel_f][:: max(1, int(sel_f.sum()) // 2000)]
            if len(mf):
                from scipy.spatial import cKDTree
                dmf = cKDTree(Ml).query(mf)[0]
                hf = mas_cercano(ant, mf)[1]
                pf = (float(a.get("espaciador_mm", 0.0)) * np.minimum(dmf / max(rampa, 1e-6), 1.0)
                      + fr_min + (esp_min - fr_min) * np.minimum(dmf / fr_t, 1.0))
                ff = pf - hf
                cf = ff > 0.01
                kf = int(np.argmax(ff))
                cotas["lugar_corona"]["franja"] = {"min_mm": float(hf[kf]), "pide_mm": float(pf[kf]),
                                                   "a_mm_del_margen": float(dmf[kf]), "puntos_cortos": int(cf.sum()),
                                                   "puntos": int(len(mf))}
                if cf.any():
                    avisos.append(f"falta reducción junto al margen: en {int(cf.sum())} puntos a menos de {rampa + 0.5:.1f} mm "
                                  f"de la curva quedan {hf[kf]:.2f} mm hasta el antagonista y la franja declarada pide "
                                  f"{pf[kf]:.2f} (a {dmf[kf]:.2f} mm del margen). En un anterior es el cíngulo: reducir la "
                                  f"palatina del muñón; engrosar la corona por palatino la mete en el antagonista.")
    # LA ESTRUCTURA (`reducir_corona`): el lugar que le queda a la cerámica de recubrimiento, de la anatómica (la de
    # «Oclusión») a la cara de afuera del sólido, lejos del margen. Es lo que el técnico va a estratificar; con
    # `capa_maxima` {mm, fuente} (el máximo sin apoyo que da el fabricante de la cerámica) se avisa donde lo pasa
    if a.get("estructura") and nombre in estado.get("oclusiones", {}):
        Wa = loc(estado["oclusiones"][nombre][0])
        za = np.interp(np.arctan2(Wa[:, 1], Wa[:, 0]), th_m[o], Ml[o, 2], period=2 * np.pi)
        ar = Wa[Wa[:, 2] - za > rampa + 0.5]
        ar = ar[:: max(1, len(ar) // 4000)]
        if len(ar):
            dc = mas_cercano(solido, ar)[1]
            cotas["capa_ceramica"] = {"estructura": a["estructura"], "mediana_mm": round(float(np.median(dc)), 3),
                                      "p5_mm": round(float(np.percentile(dc, 5)), 3),
                                      "p95_mm": round(float(np.percentile(dc, 95)), 3),
                                      "max_mm": round(float(dc.max()), 3), "puntos": int(len(ar))}
            cm = a.get("capa_maxima") or {}
            if cm.get("mm") and str(cm.get("fuente", "")).strip():
                lejos = dc > float(cm["mm"])
                cotas["capa_ceramica"]["capa_maxima"] = {"mm": float(cm["mm"]), "fuente": cm["fuente"],
                                                         "puntos_que_la_pasan": int(lejos.sum())}
                if lejos.any():
                    avisos.append(f"en {100 * lejos.mean():.0f} % de la corona la cerámica de recubrimiento quedaría más "
                                  f"gruesa que {float(cm['mm']):.1f} mm (hasta {dc.max():.2f}): sin apoyo de la estructura "
                                  f"se astilla. Reducir menos o subir la estructura ahí.")
    aud = a.get("auditoria") or {}
    if aud and not aud.get("valida_para_produccion", True):
        avisos.append(f"la auditoría de Apex no lo da por apto: {aud.get('aviso') or 'sin detalle'}")
    estado.setdefault("solidos", {})[nombre] = (V, F)
    destino = os.path.join(estado["salida"], f"solido_{nombre}.drc")
    c = codificar(V, F, tolerancia_mm=0.01)
    with open(destino, "wb") as fh:
        fh.write(c.datos)
    with open(os.path.join(estado["salida"], f"solido_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(V, F, f"solido_{nombre}"))
    aprueba = bool(estanca and cotas.get("penetracion_pct", 100) <= 0.5 and not bajo and not adentro
                   and (not canal or cotas["canal"]["aprueba"])
                   and cierre["max_mm"] <= TOLERANCIA_MM and (not aud or aud.get("valida_para_produccion", True)))
    # lo que se midió y su veredicto, para «Enviar»: sale ESTA malla, no la que mande la pantalla después
    # el eje de inserción de la cáscara (`eje_insercion`; en la carilla `oclusal` ya es ése) y los parámetros con que
    # se armó: los dos van al caso para el CAM (`exportar_caso.datos_cam`)
    eje_ins = a.get("eje_insercion") or (a["oclusal"] if carilla else None)
    estado.setdefault("aprobados", {})[nombre] = {"aprueba": aprueba, "avisos": list(avisos), "cotas": cotas,
                                                  "material": a.get("fuente", ""), "eje": eje_ins,
                                                  "parametros": {k: a[k] for k in _PARAMETROS_CAM if a.get(k) not in (None, "")},
                                                  "volumen_mm3": float(solido.volume) if estanca else None}
    return {
        "aprueba": aprueba,
        "avisos": avisos,
        "archivo": os.path.basename(destino),
        "stl": f"solido_{nombre}.stl",
        "estanca": estanca,
        "volumen_mm3": float(solido.volume) if estanca else None,
        "triangulos": int(len(F)),
        **cotas,
        "auditoria_apex": aud,
        "fuente_parametros": a.get("fuente", ""),
        "procedencia": {"modulo": "Geometria/src/carilla.rs generar (DentalCore CAD, GPL-3.0)" if carilla else
                        "Geometria/src/geometry/crown.rs generate_crown_from_positioned_tooth (Apex DentalCraft, GPL-3.0)",
                        "medido": "Motor/servidor.py medir_solido"},
    }


@operacion("enviar", "el caso para el laboratorio: la corona o el puente que el Motor midió y aprobó, las arcadas, el modelo y el pedido — exportar_caso")
def _enviar(estado, a):
    """«Enviar» es el portón: sale la malla que midió el Motor y SÓLO si la aprobó. Nada de lo que mande la pantalla
    reemplaza a esa malla: si se esculpió después sin volver a medir, sale lo medido, y se dice cuántos triángulos y qué
    volumen tiene para que se pueda comparar.

    · corona/carilla: la de `medir_solido` («Sólido»).
    · `puente`: el de `medir_puente`, con sus unidades en el orden de los conectores; pilares los `pilares_fdi` que se
      declararon al medirlo, pónticos el resto. Cada conector va con el área MEDIDA.
    · el modelo de la arcada, si se armó y aprobó («Modelo»): con troquel aprobado sale el alojamiento + el troquel.

    Se escribe con `exportar_caso.escribir_caso` (carpeta + `caso.json`) y el pedido en texto (`pedido.txt`,
    `formulario`). Las arcadas van como llegaron (el archivo original, si no cambió desde que se abrió). El material se
    elige de `exportar_caso.MATERIALES`; sin él no sale (un caso con el material adivinado se fabrica igual).
    `malla`, `fdi`, `tipo` (corona|carilla), `puente` (bool), `material`, `detalle_material`, `color`, `destino`."""
    from caso import sha256_archivo
    from exportar_caso import MATERIALES, Puente, Restauracion, datos_cam, escribir_caso, formulario
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    material = a.get("material") or ""
    if material not in MATERIALES:
        return {"aprueba": False, "avisos": [f"falta elegir el material del pedido (uno de: {', '.join(MATERIALES)}): "
                                             f"el laboratorio fabrica lo que dice el archivo."]}
    detalle = {"detalle_material": a.get("detalle_material", ""), "color": a.get("color", "")}
    avisos = []

    def para_cam(V, medido):
        """El marco de fresado y los parámetros de lo medido; sin eje se dice y la pieza sale sin alto."""
        extra = {"parametros": medido.get("parametros") or None}
        if medido.get("eje") is None:
            avisos.append("se midió sin el eje de inserción: el caso sale sin el alto ni el marco para el CAM. Volver a medir.")
        else:
            extra["cam"] = datos_cam(V, medido["eje"])
        return extra
    if a.get("puente"):
        pu = estado.get("puente")
        if not pu:
            return {"aprueba": False, "avisos": ["no hay un puente medido: el Motor sólo envía el que midió «medir_puente»."]}
        if not pu["aprueba"]:
            return {"aprueba": False, "avisos": ["el puente medido no aprobó, así que no sale:"] + pu["avisos"]}
        pares = [[int(x) for x in c["par"]] for c in pu["conectores"]]
        if any(p[1] != q[0] for p, q in zip(pares, pares[1:])):
            return {"aprueba": False, "avisos": [f"los conectores {pares} no forman una cadena: no se sabe el orden de las unidades."]}
        unidades = [pares[0][0]] + [q for _, q in pares]
        pil = pu["pilares_fdi"]
        if not pil or set(pil) - set(unidades):
            return {"aprueba": False, "avisos": [f"el puente se midió sin decir cuáles de {unidades} son pilares: sin eso el "
                                                 f"laboratorio no sabe dónde va el muñón. Volver a armarlo."]}
        V, F = pu["V"], pu["F"]
        val = {"estanco": "sí"}
        if (pu.get("antagonista") or {}).get("penetracion_max_mm") is not None:
            val["antagonista"] = f"{1000 * pu['antagonista']['penetracion_max_mm']:.0f} µm adentro como máximo"
        fdi_ref, antagonista, volumen = unidades[0], pu.get("antagonista_malla"), pu["volumen_mm3"]
        try:
            rest = Puente([(f, "pilar" if f in pil else "póntico") for f in unidades],
                          [{"entre": c["par"], "area_mm2": round(float(c["minima_mm2"]), 2),
                            "declarada_mm2": float(c["declarada_mm2"])} for c in pu["conectores"]],
                          material, escribir_stl(np.asarray(V, float), np.asarray(F), "puente"), validaciones=val, **detalle,
                          **para_cam(V, pu))
        except ValueError as e:
            return {"aprueba": False, "avisos": [str(e)]}
        archivo = "puente_" + "_".join(map(str, unidades)) + ".stl"
        rests, salen = [rest], [(archivo, V, F, volumen)]
    else:
        try:
            fdi_ref = int(a.get("fdi"))
        except (TypeError, ValueError):
            return {"aprueba": False, "avisos": ["falta la pieza (FDI)."]}
        # la activa y las guardadas de la arcada (varias coronas a la vez, `piezas`): sale cada una que «Sólido» aprobó
        candidatas = [(fdi_ref, {k: estado.get(k, {}).get(nombre) for k in CLAVES_PIEZA})]
        candidatas += [(f, g["estado"]) for f, g in sorted(estado.get("piezas", {}).get(nombre, {}).items()) if f != fdi_ref]
        rests, salen = [], []
        for f, ep in candidatas:
            apr, sol = ep.get("aprobados"), ep.get("solidos")
            if f == fdi_ref and (not apr or sol is None):
                return {"aprueba": False, "avisos": [f"no hay un sólido medido de «{nombre}»: el Motor sólo envía lo que midió en «Sólido»."]}
            if f == fdi_ref and not apr["aprueba"]:
                return {"aprueba": False, "avisos": ["«Sólido» no lo aprobó, así que no sale el STL:"] + apr["avisos"]}
            if not apr or sol is None or not apr["aprueba"]:
                avisos.append(f"el {f} está guardado pero «Sólido» no lo " + ("aprobó" if apr else "midió") + ": no va en el caso.")
                continue
            V, F = sol
            c = apr["cotas"]
            val = {"estanca": "sí", "cierre al margen": f"{1000 * c['cierre_margen']['max_mm']:.0f} µm (peor punto)"}
            if "cemento" in c:
                val["cemento medido"] = f"{1000 * c['cemento']['mediana_mm']:.0f} µm (mediana; declarado {1000 * c['cemento']['declarado_mm']:.0f})"
            if "espesor" in c:
                val["espesor mínimo"] = f"{1000 * c['espesor']['min_mm']:.0f} µm (material {1000 * c['espesor']['declarado_mm']:.0f})"
            if "canal" in c:
                k_ = c["canal"]
                val["canal del tornillo"] = (f"⌀ {2 * k_.get('radio_min_mm', 0):.2f} mm, pared {k_.get('pared_min_mm', float('nan')):.2f} mm "
                                             f"({k_['fuente']})")
            if "penetracion_max_mm" in c.get("antagonista", {}):
                val["antagonista"] = f"{1000 * c['antagonista']['penetracion_max_mm']:.0f} µm adentro como máximo"
            try:
                rests.append(Restauracion(f, a.get("tipo", "corona"), material,
                                          escribir_stl(np.asarray(V, float), np.asarray(F), f"restauracion_{f}"), validaciones=val,
                                          **detalle, **para_cam(V, apr)))
            except ValueError as e:
                return {"aprueba": False, "avisos": [str(e)]}
            salen.append((f"restauracion_{f}.stl", V, F, apr["volumen_mm3"]))
        mc = estado.get("marcos_corona", {}).get(nombre)
        antagonista = mc["antagonista"] if mc else None

    arcadas = {}
    sup = fdi_ref // 10 in (1, 2, 5, 6)
    arc = "superior" if sup else "inferior"
    for malla, es_sup in ((nombre, sup), (antagonista, not sup)):
        r = estado.get("rutas", {}).get(malla) if malla else None
        if not r:
            if malla:
                avisos.append(f"«{malla}» no se abrió desde un archivo: no va en el caso.")
            continue
        if sha256_archivo(r["ruta"]) != r["sha256"]:
            avisos.append(f"el archivo de «{malla}» cambió en el disco desde que se abrió: no se manda uno distinto del que se usó.")
            continue
        with open(r["ruta"], "rb") as fh:
            datos = fh.read()
        if not r["ruta"].lower().endswith(".stl"):
            avisos.append(f"«{malla}» no es STL ({os.path.basename(r['ruta'])}): no va en el caso.")
            continue
        arcadas["superior" if es_sup else "inferior"] = datos
    # EL MODELO: sólo el que aprobó «Modelo», y el troquel sólo si aprobó; si no, el modelo entero y se dice
    modelos, troqueles = {}, {}
    mod, tq = estado.get("modelos", {}).get(nombre), estado.get("troqueles", {}).get(nombre)
    if mod and mod.get("aprueba"):
        if tq and tq["aprueba"] and "alojamiento" in tq:
            modelos[arc] = open(tq["alojamiento"], "rb").read()
            troqueles[arc] = ({f: open(x, "rb").read() for f, x in tq["troquel"].items()} if isinstance(tq["troquel"], dict)
                              else open(tq["troquel"], "rb").read())
        else:
            modelos[arc] = open(mod["stl"], "rb").read()
            if tq:
                avisos.append("el troquel no aprobó (ver «Modelo»): va el modelo entero, sin troquel.")
    elif mod:
        avisos.append("el modelo de la arcada no aprobó (ver «Modelo»): no va en el caso.")
    # la carpeta lleva lo que sale: «caso_<arcada>_16» para una corona, «caso_<arcada>_puente_16_15_14» para un puente
    destino = a.get("destino") or os.path.join(
        estado["salida"], f"caso_{nombre}_{salen[0][0][:-4] if a.get('puente') else '_'.join(str(r.fdi) for r in rests)}")
    try:
        man = escribir_caso(destino, rests, arcadas=arcadas, modelos=modelos, troqueles=troqueles,
                            procedencia={"medido": "Motor/servidor.py " + ("medir_puente" if a.get("puente") else "medir_solido")})
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    # EL PRESUPUESTO: lo entregado contra lo diseñado, leyendo de vuelta el STL que se escribió (binario: por cara, 12 bytes
    # de normal, 3 vértices float32 y 2 de atributo). Con la cáscara de Apex no hay vóxeles en el medio: sólo el redondeo
    presupuesto = 0.0
    for archivo, V, F, _vol in salen:
        with open(os.path.join(destino, archivo), "rb") as fh:
            crudo = fh.read()
        leidos = np.frombuffer(crudo[84:], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"]
        Vd = np.asarray(V, float)[np.asarray(F)]
        p_ = float(np.abs(leidos.astype(float) - Vd).max()) if leidos.shape == Vd.shape else None
        if p_ is None or p_ > 0.001:
            return {"aprueba": False, "avisos": [f"{archivo}: el STL escrito no coincide con la malla medida (presupuesto {p_}): no se entrega."]}
        presupuesto = max(presupuesto, p_)
    pedido = formulario(man)
    with open(os.path.join(destino, "pedido.txt"), "w", encoding="utf-8") as fh:
        fh.write(pedido)
    return {"aprueba": True, "avisos": avisos, "destino": destino, "archivos": man["archivos"] + ["pedido.txt"],
            "pedido": pedido, "triangulos": int(sum(len(x[2]) for x in salen)), "volumen_mm3": round(sum(x[3] for x in salen), 3),
            "piezas": [r.fdi for r in rests] if not a.get("puente") else None, "presupuesto_mm": presupuesto,
            "procedencia": {"modulo": "Motor/exportar_caso.py", "malla": "la que midió " + ("medir_puente" if a.get("puente") else "medir_solido")}}


@operacion("modelo", "el modelo imprimible de la arcada: base plana, hueco con drenajes; medido — modelo_imprimible")
def _modelo(estado, a):
    """`modelo_imprimible.construir` sobre una malla cargada, con la `Base` declarada (fuente obligatoria).

    LOS AGUJEROS CHICOS SE TAPAN ACÁ, Y SE DICE: `construir` se niega con más de un lazo de borde y no tapa solo (reparar
    callado una malla rota es la forma de que nadie se entere). Lo que se tapa es lo de `reparar_malla.tapar_agujeros`
    (abanico, hasta 200 aristas; el aro exterior no se toca) y vuelve en la respuesta. Un agujero más grande no se
    inventa: se niega y lo dice.

    «ARRIBA» (de la base a los dientes) sale del plano del aro del escaneo, hacia donde está el cuerpo de la malla. No
    se adivina sin control: si hay una corona colocada sobre esta malla, su oclusal tiene que coincidir en el signo; si no
    coincide, se niega. Sin corona, con `antagonista` (una malla cargada) se contrasta con el lado donde está la otra
    arcada, y también se niega si no coincide. Sin ninguno de los dos se usa el aro y se dice que no hubo con qué
    confirmarlo."""
    import trimesh

    from exportar_draco import codificar
    from exportar_stl import escribir_stl
    from modelo_imprimible import PASO_MM, Base, _borde, construir
    from reparar_malla import tapar_agujeros
    from solido_corona import a_malla
    from validar_malla import validar

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    try:
        base = Base(altura_total_mm=float(a["altura_total_mm"]), altura_minima_base_mm=float(a["altura_minima_base_mm"]),
                    fuente=str(a.get("fuente", "")), hueco=bool(a.get("hueco", False)),
                    espesor_pared_mm=float(a.get("espesor_pared_mm", 3.0)), drenaje_mm=float(a.get("drenaje_mm", 3.0)))
    except (KeyError, TypeError, ValueError) as e:
        return {"aprueba": False, "avisos": [f"faltan las medidas de la base (altura total y base mínima): {e}"]}
    V0, F0 = estado["mallas"][nombre]
    # `tapar_grandes` lo pide el técnico (una casilla), nunca por defecto: es superficie que el escáner no midió
    rep, tapado = tapar_agujeros(trimesh.Trimesh(np.asarray(V0, float), np.asarray(F0), process=False),
                                 grandes=bool(a.get("tapar_grandes", False)))
    V, F = np.asarray(rep.vertices, float), np.asarray(rep.faces)
    aro = V[np.unique(_borde(V, F))]
    if not len(aro):
        return {"aprueba": False, "avisos": ["la malla no tiene borde abierto: ya es un sólido, no un escaneo."]}
    cc = aro.mean(0)
    u = np.linalg.svd(aro - cc)[2][2]
    if (V.mean(0) - cc) @ u < 0:
        u = -u
    mc = estado.get("marcos_corona", {}).get(nombre)
    if mc is not None:
        ocl = np.asarray(mc["R"], float)[:, 2]
        if float(ocl @ u) <= 0:
            return {"aprueba": False, "avisos": [
                "el plano del borde del escaneo dice que los dientes están del lado contrario al que dice la oclusal de "
                "la corona: no se elige uno. Revisar el escaneo (¿está recortado de más?) o la corona."]}
        arriba = f"plano del aro del escaneo, confirmado por la oclusal de la corona {mc['fdi']} ({float(ocl @ u):.2f})"
    elif a.get("antagonista"):
        # SIN CORONA, EL ANTAGONISTA: el plano de la arcada con el signo hacia donde está la otra arcada
        # (`ferula.eje_de_la_arcada`). Es independiente del aro: no mira el borde abierto, mira la otra malla.
        # (`caso.oclusal_de_la_arcada` no sirve de control acá: también saca el signo del borde abierto.)
        an = a["antagonista"]
        if an not in estado["mallas"]:
            return {"aprueba": False, "avisos": [f"el antagonista «{an}» no está cargado: se carga con `abrir_malla`."]}
        from ferula import eje_de_la_arcada
        try:
            ocl = eje_de_la_arcada(V0, F0, estado["mallas"][an][0])
        except ValueError as e:
            ocl, por_que = None, str(e)
        if ocl is None:
            arriba = f"plano del aro del escaneo, hacia el cuerpo de la malla (el antagonista no lo confirma: {por_que})"
        elif float(ocl @ u) <= 0:
            return {"aprueba": False, "avisos": [
                f"el plano del borde del escaneo dice que los dientes están del lado contrario a donde está el antagonista "
                f"«{an}»: no se elige uno. Revisar el escaneo (¿está recortado de más?) o si es su antagonista."]}
        else:
            arriba = f"plano del aro del escaneo, confirmado por el antagonista «{an}» ({float(ocl @ u):.2f})"
    else:
        # SIN CORONA NI ANTAGONISTA, LA FORMA: de qué lado están las puntas de las cúspides (`caso.puntas_de_la_arcada`).
        # No mira el borde ni la orientación de las caras: es un control independiente del aro.
        from caso import puntas_de_la_arcada
        pu = puntas_de_la_arcada(V0, F0, u)
        if pu["lado"] == 1:
            arriba = (f"plano del aro del escaneo, confirmado por las puntas de las cúspides ({pu['hacia']} de ese lado, "
                      f"{pu['contra']} del otro)")
        elif pu["lado"] == -1:
            return {"aprueba": False, "avisos": [
                f"el plano del borde del escaneo dice que los dientes están del lado contrario al de las puntas de las "
                f"cúspides ({pu['contra']} contra {pu['hacia']}): no se elige uno. Revisar el escaneo (¿está recortado de "
                "más?) o cargar el antagonista para decidirlo."]}
        else:
            arriba = (f"plano del aro del escaneo, hacia el cuerpo de la malla (las puntas no deciden: {pu['hacia']} de "
                      f"ese lado, {pu['contra']} del otro; sin corona ni antagonista no hay otra cosa con qué confirmarlo)")
    alto = float((V @ u).max() - (V @ u).min())
    # `encerado`: las piezas del encerado de esta arcada se unen al modelo (para imprimir la llave del mock-up). Ese
    # modelo se escribe aparte y NO reemplaza al del caso: el troquel y el articulador trabajan sobre la boca, no sobre
    # el encerado.
    agregados = None
    if a.get("encerado"):
        pz = estado.get("encerados", {}).get(nombre, {}).get("piezas", {})
        if not pz:
            return {"aprueba": False, "avisos": [f"no hay encerado sobre «{nombre}»: se colocan las piezas en «Encerado»."]}
        agregados = {f: (q["V"], q["F"]) for f, q in pz.items()}
    sufijo = "encerado_" if agregados else ""
    # `analogo`: el alojamiento del análogo del fabricante en cada implante alineado de esta malla (los del scanbody), y
    # el scanbody restado; `mascara`: la encía alrededor como pieza aparte. Ese modelo se escribe aparte, como el del
    # encerado: el troquel sigue trabajando sobre el de la boca
    analogos, quitados, mascara = None, None, None
    if a.get("analogo"):
        from modelo_imprimible import Analogo, MascaraEncia
        imps = estado.get("implantes", {}).get(nombre, [])
        # `implantes` (las plataformas que la pantalla tiene marcadas): sólo esos. Los que se deshicieron en la pantalla
        # siguen guardados acá y no tienen que salir en el modelo
        if a.get("implantes") is not None:
            pedidas = [np.asarray(q, float) for q in a["implantes"]]
            imps = [i for i in imps if any(np.linalg.norm(np.asarray(i["plataforma"]) - q) < 0.5 for q in pedidas)]
            if len(imps) != len(pedidas):
                return {"aprueba": False, "avisos": [f"de los {len(pedidas)} implantes marcados, {len(imps)} vienen del "
                                                     f"scanbody alineado: el modelo con análogos necesita todos alineados "
                                                     f"con el scanbody (un clic sin scanbody no da el eje medido)."]}
        if not imps:
            return {"aprueba": False, "avisos": [f"no hay implantes alineados sobre «{nombre}»: se alinea el scanbody "
                                                 f"en «Barra» (cada clic sobre un scanbody, un implante)."]}
        if agregados:
            return {"aprueba": False, "avisos": ["el modelo con análogos y el del encerado van por separado."]}
        d = a["analogo"]
        try:
            analogos = [Analogo(plataforma=tuple(i["plataforma"]), eje=tuple(i["eje"]),
                                diametro_mm=float(d["diametro_mm"]), profundidad_mm=float(d["profundidad_mm"]),
                                holgura_mm=float(d.get("holgura_mm", 0.0)), fuente=str(d.get("fuente", "")),
                                canal_tornillo_mm=float(d.get("canal_tornillo_mm") or 0.0)) for i in imps]
            for an in analogos:
                an.verificar()
            quitados = {f"scanbody_{k + 1}": i["scanbody"] for k, i in enumerate(imps)}
            if a.get("mascara"):
                m = a["mascara"]
                mascara = MascaraEncia(radio_mm=float(m["radio_mm"]), profundidad_mm=float(m["profundidad_mm"]),
                                       holgura_mm=float(m.get("holgura_mm", 0.0)), fuente=str(m.get("fuente", "")))
                mascara.verificar()
        except (KeyError, TypeError, ValueError) as e:
            return {"aprueba": False, "avisos": [f"el análogo o la máscara: {e}"]}
        sufijo = "analogos_"
    try:
        base.verificar(alto)
        r = construir(V, F, base, u, paso_mm=float(a.get("paso_mm", PASO_MM)), agregados=agregados,
                      quitados=quitados, analogos=analogos, mascara=mascara)
    except ValueError as e:
        dice = str(e)
        if "lazos de borde" in dice and not a.get("tapar_grandes"):
            dice += (" Quedan agujeros de más de 200 aristas: se pueden tapar pidiéndolo (`tapar_grandes`), y vuelven "
                     "informados uno por uno como superficie inventada.")
        return {"aprueba": False, "avisos": [dice], "alto_escaneo_mm": alto, "agujeros_tapados": tapado.get("agujeros_tapados", 0)}
    Vm, Fm = a_malla(r["solido"])
    j = validar(Vm, Fm, medir_espesor=False)
    avisos = []
    if j.aristas_borde or j.aristas_no_manifold:
        avisos.append(f"el modelo no sale estanco ({j.aristas_borde} aristas de borde, {j.aristas_no_manifold} no-manifold): "
                      f"un laminador no lo puede leer.")
    if j.componentes != 1:
        avisos.append(f"el modelo sale en {j.componentes} pedazos: se imprime uno solo.")
    if tapado.get("agujeros_tapados"):
        avisos.append(f"se taparon {tapado['agujeros_tapados']} agujeros chicos del escaneo (abanico plano, hasta 200 "
                      f"aristas): ahí el modelo no es lo que midió el escáner.")
    grandes = tapado.get("agujeros_grandes", [])
    for g in grandes:
        avisos.append(f"se tapó un agujero GRANDE del escaneo porque se pidió: {g['vertices']} vértices, {g['perimetro_mm']} mm "
                      f"de perímetro, {g['area_mm2']} mm² de superficie inventada (arista más larga del parche {g['arista_max_mm']} mm), centro en "
                      f"{g['centro']}. Ahí el modelo no es la boca: un contacto con el antagonista sobre ese parche no vale, y "
                      f"el troquel no se corta encima.")
    # Las coronas ya ajustadas que tocan un parche de ESTE modelo: las de esta arcada (vecinos) y las que lo tienen de
    # antagonista. En el escaneo ahí no había nada contra qué medir; en el modelo impreso hay superficie inventada.
    sobre_parche = []
    if grandes:
        from contactos import CONTACTO_MM, contacto_con_parche
        tri = [t for g in grandes for t in g["triangulos"]]
        for k, (Wc, Fc) in estado.get("oclusiones", {}).items():
            mk = estado.get("marcos_corona", {}).get(k, {})
            if k != nombre and mk.get("antagonista") != nombre:
                continue
            cp = contacto_con_parche(Wc, Fc, tri)
            if cp["vertices"]:
                sobre_parche.append({"corona": mk.get("fdi"), "contacto_mm2": round(cp["contacto_mm2"], 2),
                                     "distancia_min_mm": round(cp["distancia_min_mm"], 3)})
                avisos.append(f"la corona {mk.get('fdi')} queda a menos de {CONTACTO_MM} mm del parche inventado en "
                              f"{cp['contacto_mm2']:.2f} mm² (lo más cerca, {cp['distancia_min_mm'] * 1000:.0f} µm): en el "
                              f"modelo impreso va a tocar superficie que no es la boca. Ese contacto no se juzga en el "
                              f"articulador; vale el de «Oclusión», medido contra el escaneo.")
    for k, m in enumerate(r["info"].get("analogos") or []):
        if m["lleno_antes_pct"] < 90:
            avisos.append(f"el alojamiento del análogo {k + 1} quedó afuera del modelo en parte (sólo el "
                          f"{m['lleno_antes_pct']} % caía en el modelo): ¿la plataforma está por encima de la encía, o el "
                          f"modelo es más bajo que el análogo?")
        if m["canal_hasta_la_base"] is False:
            avisos.append(f"el canal del tornillo del análogo {k + 1} no llega a la base: el tornillo no entra por abajo.")
    mi = r["info"].get("mascara")
    if mi and mi["piezas"] > len(analogos or []):
        avisos.append(f"la máscara de encía sale en {mi['piezas']} pedazos para {len(analogos)} implante(s): el radio "
                      f"toma algo más que la encía alrededor (¿un diente vecino?). Achicar el radio.")
    if r.get("mascara") is not None and r["mascara"].grilla.any():
        Vk, Fk = a_malla(r["mascara"])
        with open(os.path.join(estado["salida"], f"mascara_encia_{nombre}.stl"), "wb") as fh:
            fh.write(escribir_stl(Vk, Fk, f"mascara_encia_{nombre}"))
        with open(os.path.join(estado["salida"], f"mascara_encia_{nombre}.drc"), "wb") as fh:
            fh.write(codificar(Vk, Fk, tolerancia_mm=0.02).datos)
        mi["stl"], mi["archivo"] = f"mascara_encia_{nombre}.stl", f"mascara_encia_{nombre}.drc"
    # para el troquel: se corta sobre ESTA grilla, con ESTE «arriba» como dirección de extracción; y nunca sobre un parche
    if not agregados and not analogos:
        estado.setdefault("modelos", {})[nombre] = {"solido": r["solido"], "arriba": u,
                                                    "postizo": np.array([q for g in grandes for q in g["puntos"]]).reshape(-1, 3),
                                                    "aprueba": bool(not j.aristas_borde and not j.aristas_no_manifold and j.componentes == 1),
                                                    "stl": os.path.join(estado["salida"], f"modelo_{nombre}.stl")}
        estado.get("troqueles", {}).pop(nombre, None)  # el troquel de otro modelo ya no calza en éste
    destino = os.path.join(estado["salida"], f"modelo_{sufijo}{nombre}.drc")
    c = codificar(Vm, Fm, tolerancia_mm=0.02)
    with open(destino, "wb") as fh:
        fh.write(c.datos)
    with open(os.path.join(estado["salida"], f"modelo_{sufijo}{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(Vm, Fm, f"modelo_{sufijo}{nombre}"))
    return {
        "aprueba": bool(not j.aristas_borde and not j.aristas_no_manifold and j.componentes == 1),
        "avisos": avisos,
        "archivo": os.path.basename(destino),
        "stl": f"modelo_{sufijo}{nombre}.stl",
        "info": r["info"],
        "validacion": {"aristas_borde": j.aristas_borde, "aristas_no_manifold": j.aristas_no_manifold,
                       "componentes": j.componentes, "volumen_mm3": j.volumen_mm3, "triangulos": j.triangulos},
        "agujeros_tapados": int(tapado.get("agujeros_tapados", 0)),
        "agujeros_grandes": [{k: v for k, v in g.items() if k not in ("puntos", "triangulos")} for g in grandes],
        "contactos_sobre_parche": sobre_parche,
        "arriba": {"vector": np.round(u, 4).tolist(), "de_donde": arriba},
        "procedencia": {"modulo": "Motor/modelo_imprimible.py construir", "validado": "Motor/validar_malla.py"},
    }


@operacion("troquel", "parte el modelo en troquel y alojamiento por el contorno que marcó el técnico; pines si se deja base — troquel · pines")
def _troquel(estado, a):
    """`troquel.cortar` sobre la grilla del último `modelo` de esa malla, extrayendo por su «arriba».

    EL CONTORNO NO SE DEDUCE: son los clics del técnico sobre el modelo (`contorno`, puntos 3D en coordenadas de la
    malla), proyectados al plano perpendicular a la extracción. Un contorno automático que agarra media vecina no da
    ningún error. `holgura_mm` y `fuente` obligatorias (dependen de la impresora); `dejar_base_mm` > 0 deja una plancha
    debajo y entonces van pines (`pin`: diametro_mm, holgura_mm, fuente, cantidad), que es lo que lo sostiene.
    Con la misma fuente: `conicidad_grados` / `conicidad_alto_mm` (el eje se angosta desde el cuello), `holgura_dinamica`
    {mm, desde_mm, hasta_mm} (más hueco con la profundidad), `zanja` {ancho_mm, profundidad_mm} por fuera del margen,
    `holgura_vertical_mm` (bajo el piso, con base), `repisa` {ancho_mm, bajo_cuello_mm} (el hombro donde asienta), `friccion` {barras, ancho_mm, holgura_mm, desde_mm,
    hasta_mm} (franjas del alojamiento que se acercan al troquel) y en el
    pin `ranuras` {cantidad, profundidad_mm, alto_mm}."""
    from exportar_draco import codificar
    from exportar_stl import escribir_stl
    from pines import Pin, colocar
    from solido_corona import a_malla
    from troquel import Troquel, _marco, cortar_varios
    from validar_malla import validar

    nombre = a.get("malla")
    mod = estado.get("modelos", {}).get(nombre)
    if not mod:
        return {"aprueba": False, "avisos": [f"no hay modelo de «{nombre}»: el troquel se corta sobre el modelo, primero «Armar modelo»."]}
    # uno (`contorno`) o varios (`contornos`: los pilares de un puente), todos en el mismo plano
    Cs = [_plana(c) for c in (a.get("contornos") or [a.get("contorno") or []])]
    if any(len(C) < 3 for C in Cs):
        return {"aprueba": False, "avisos": ["el contorno de cada troquel son al menos 3 clics alrededor del diente preparado."]}
    # con varios, el técnico dice de qué pieza es cada uno: el archivo lleva ese número y el caso se relee sin adivinar
    fdis = [int(f) for f in (a.get("fdis") or [])]
    if len(Cs) > 1 and (len(fdis) != len(Cs) or len(set(fdis)) != len(fdis)
                        or any(not (11 <= f <= 48 and 1 <= f % 10 <= 8) for f in fdis)):
        return {"aprueba": False, "avisos": [
            f"con {len(Cs)} troqueles hace falta de qué pieza es cada uno (`fdis`, uno por contorno, sin repetir): sin eso "
            f"los archivos del caso no se distinguen y el laboratorio no sabe qué troquel va en qué lugar."]}
    from matplotlib.path import Path
    u = np.asarray(mod["arriba"], float)
    e1, e2 = _marco(u)
    o = np.concatenate(Cs).mean(0)
    P2s = [np.c_[(C - o) @ e1, (C - o) @ e2] for C in Cs]
    postizo = mod.get("postizo", np.zeros((0, 3)))
    for k, P2 in enumerate(P2s):
        if len(postizo):
            Q = postizo - o
            dentro = int(Path(P2).contains_points(np.c_[Q @ e1, Q @ e2]).sum())
            if dentro:
                cual = f"el contorno {k + 1}" if len(P2s) > 1 else "el contorno"
                return {"aprueba": False, "avisos": [
                    f"{cual} encierra {dentro} triángulos del parche que tapó un agujero grande del escaneo: el troquel "
                    f"saldría sobre superficie inventada. Volver a armar el modelo sin tapar ese agujero, o marcar otro diente."]}
    # la zanja va por fuera del margen marcado en «Margen» para esta malla: es del troquel cuyo contorno lo encierra
    M = estado["margenes"].get(nombre)
    margenes = [None] * len(P2s)
    if M is not None and len(np.asarray(M)):
        Mc = np.asarray(M, float).mean(0) - o
        for k, P2 in enumerate(P2s):
            if Path(P2).contains_point((Mc @ e1, Mc @ e2)):
                margenes[k] = M
                break
    try:
        hd = a.get("holgura_dinamica") or {}
        t = Troquel(holgura_mm=float(a.get("holgura_mm") or 0), fuente=a.get("fuente", ""),
                    dejar_base_mm=float(a.get("dejar_base_mm") or 0),
                    conicidad_grados=float(a.get("conicidad_grados") or 0), conicidad_alto_mm=float(a.get("conicidad_alto_mm") or 0),
                    holgura_dinamica_mm=float(hd.get("mm") or 0), holgura_dinamica_desde_mm=float(hd.get("desde_mm") or 0),
                    holgura_dinamica_hasta_mm=float(hd.get("hasta_mm") or 10),
                    holgura_vertical_mm=float(a.get("holgura_vertical_mm") or 0),
                    repisa_ancho_mm=float((a.get("repisa") or {}).get("ancho_mm") or 0),
                    repisa_bajo_cuello_mm=float((a.get("repisa") or {}).get("bajo_cuello_mm") or 0),
                    friccion_barras=int((a.get("friccion") or {}).get("barras") or 0),
                    friccion_ancho_mm=float((a.get("friccion") or {}).get("ancho_mm") or 0),
                    friccion_holgura_mm=float((a.get("friccion") or {}).get("holgura_mm") or 0),
                    friccion_desde_mm=float((a.get("friccion") or {}).get("desde_mm") or 0),
                    friccion_hasta_mm=float((a.get("friccion") or {}).get("hasta_mm") or 0))
        if len(P2s) == 1 and a.get("zanja") and margenes[0] is None:
            margenes[0] = M  # un solo troquel: la zanja usa el margen de la malla (cortar dice si falta)
        r = cortar_varios(mod["solido"], P2s, u, t, origen_plano=o, margenes=margenes, zanja=a.get("zanja") or None)
        info, avisos = r["infos"][0], list(r["avisos"])
        tqs, al, pines_info = list(r["troqueles"]), r["alojamiento"], None
        if t.dejar_base_mm > 0:
            pa = a.get("pin") or {}
            pin = Pin(diametro_mm=float(pa.get("diametro_mm") or 0), holgura_mm=float(pa.get("holgura_mm") or 0),
                      fuente=pa.get("fuente", ""), cantidad=int(pa.get("cantidad") or 2),
                      ranuras=int((pa.get("ranuras") or {}).get("cantidad") or 0),
                      ranura_profundidad_mm=float((pa.get("ranuras") or {}).get("profundidad_mm") or 0),
                      ranura_alto_mm=float((pa.get("ranuras") or {}).get("alto_mm") or 0))
            pines_todos = []
            for k in range(len(tqs)):
                rp = colocar(tqs[k], al, u, pin, t.dejar_base_mm)
                tqs[k], al = rp["troquel"], rp["alojamiento"]
                pines_todos.append(rp["info"])
                pre = f"troquel {k + 1}: " if len(tqs) > 1 else ""
                avisos += [pre + x for x in rp["info"].get("avisos", [])]
            pines_info = pines_todos[0]
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    salida, piezas = {}, {}
    varios = len(tqs) > 1
    claves = [(f"troquel_{fdis[k]}" if varios else "troquel", sol) for k, sol in enumerate(tqs)] + [("alojamiento", al)]
    for clave, sol in claves:
        V, F = a_malla(sol)
        j = validar(V, F, medir_espesor=False)
        piezas[clave] = {"aristas_borde": j.aristas_borde, "aristas_no_manifold": j.aristas_no_manifold,
                         "componentes": j.componentes, "volumen_mm3": j.volumen_mm3}
        if j.aristas_borde or j.aristas_no_manifold:
            avisos.append(f"el {clave} no sale estanco: un laminador no lo puede leer.")
        if j.componentes != 1 and clave.startswith("troquel"):
            cual = f"el troquel del {clave.split('_')[1]}" if varios else "el troquel"
            avisos.append(f"{cual} sale en {j.componentes} pedazos: el contorno agarró más de un diente o un pedazo suelto.")
        archivo = f"{clave}_{nombre}.drc"
        with open(os.path.join(estado["salida"], archivo), "wb") as fh:
            fh.write(codificar(V, F, tolerancia_mm=0.02).datos)
        with open(os.path.join(estado["salida"], f"{clave}_{nombre}.stl"), "wb") as fh:
            fh.write(escribir_stl(V, F, f"{clave}_{nombre}"))
        salida[clave] = archivo
    if varios:
        # para la vista, todos los troqueles en un archivo (para imprimir van de a uno, con el número de su pieza)
        Vs, Fs, n0 = [], [], 0
        for _, sol in claves[:-1]:
            V, F = a_malla(sol)
            Vs.append(V)
            Fs.append(F + n0)
            n0 += len(V)
        V, F = np.concatenate(Vs), np.concatenate(Fs)
        with open(os.path.join(estado["salida"], f"troqueles_{nombre}.drc"), "wb") as fh:
            fh.write(codificar(V, F, tolerancia_mm=0.02).datos)
    aprueba = bool(r["aprueba"] and not avisos and (pines_info is None or all(p.get("aprueba", True) for p in pines_todos)))
    rutas = {k: os.path.join(estado["salida"], f"{k}_{nombre}.stl") for k in salida}
    estado.setdefault("troqueles", {})[nombre] = {
        "aprueba": aprueba, "alojamiento": rutas["alojamiento"],
        "troquel": {fdis[k]: rutas[c] for k, (c, _) in enumerate(claves[:-1])} if varios else rutas["troquel"]}
    return {
        "aprueba": aprueba,
        "avisos": avisos, "info": {k: v for k, v in info.items() if k != "avisos"}, "pines": pines_info,
        "piezas": piezas, "archivos": salida, **({"vista_troqueles": f"troqueles_{nombre}.drc"} if varios else {}),
        **({"troqueles": [{"fdi": fdis[k], **{c: v for c, v in i.items() if c != "avisos"}} for k, i in enumerate(r["infos"])],
            "separaciones": r["separaciones"]} if varios else {}),
        "procedencia": {"modulo": "Motor/troquel.py cortar · Motor/pines.py colocar", "contorno": "clics del técnico, proyectados"},
    }


@operacion("asentar_mordida", "mide la mordida entre dos arcadas y apoya el antagonista: por el eje o hasta tres contactos — mordida.asentar")
def _asentar_mordida(estado, a):
    """`mordida.asentar` con la arcada (`malla`) quieta y el `antagonista` móvil. El eje, el confirmado (`eje`) o la
    propuesta de `ferula.eje_de_la_arcada`. Con `aplicar` el antagonista queda movido EN EL ESTADO (todo lo que venga
    después, férula u oclusión, lo usa así), se escribe su vista nueva y la pose va al caso: es rígida, así que al
    reabrir se rehace."""
    from exportar_draco import codificar
    from mordida import asentar

    nombre, ant = a.get("malla"), a.get("antagonista")
    for n in (nombre, ant):
        if n not in estado["mallas"]:
            return {"aprueba": False, "avisos": [f"«{n}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    Va, Fa = (np.asarray(x) for x in estado["mallas"][ant])
    try:
        if a.get("eje") is not None:
            eje = np.asarray(a["eje"], float)
            eje, de_donde = eje / np.linalg.norm(eje), "el que se mandó"
        else:
            from ferula import eje_de_la_arcada
            eje, de_donde = eje_de_la_arcada(V, F, Va), f"normal del plano de «{nombre}», hacia «{ant}» (propuesta)"
        lateral = None
        from caso import geometria_arcada
        g = geometria_arcada(V, F)
        if g["completa"]:
            lateral = np.cross(eje, g["adelante"])
        r = asentar(V, F, Va, Fa, eje, modo=str(a.get("modo", "bajar")), objetivo_mm=float(a.get("objetivo_mm", 0.0)),
                    lateral=lateral)
    except (ValueError, KeyError) as e:
        return {"aprueba": False, "avisos": [str(e)]}
    if "matriz" not in r:
        return r
    r["eje"], r["eje_de_donde"] = eje, de_donde
    if lateral is None:
        r["avisos"].append(f"«{nombre}» no es una arcada completa: los contactos no se separan por lado.")
    if a.get("aplicar"):
        T = np.asarray(r["matriz"], float)
        Vn = Va @ T[:3, :3].T + T[:3, 3]
        estado["mallas"][ant] = (Vn, Fa)
        poses = estado.setdefault("poses", {})
        poses[ant] = T @ np.asarray(poses.get(ant, np.eye(4)), float)
        c = codificar(Vn, Fa, tolerancia_mm=0.02, colores=_colores_para(estado, ant, Vn, rigido=True))
        # un nombre nuevo por vez: la vista no puede servir la copia vieja desde la caché
        estado["vistas_mordida"] = estado.get("vistas_mordida", 0) + 1
        destino = os.path.join(estado["salida"], f"{ant}_apoyado_{estado['vistas_mordida']}.drc")
        with open(destino, "wb") as fh:
            fh.write(c.datos)
        r["archivo"], r["stl"], r["aplicada"] = os.path.basename(destino), _stl_de_trabajo(estado, ant), True
    return r


@operacion("articulador", "la mandíbula en protrusión y lateralidad guiada por los dientes; contactos e interferencias de la restauración — articulador.recorrer")
def _articulador(estado, a):
    """Monta las dos arcadas por valores medios (`montaje`: lado del triángulo de Bonwill, ángulo de Balkwill, fuente) y
    recorre los movimientos pedidos con los valores de cada cóndilo (`condilos`, con fuente). `malla_es`: si la `malla`
    es el «maxilar» o la «mandibula» (por defecto, por el cuadrante de `fdi`). `restauracion.posiciones`: la pieza
    diseñada, sobre la `malla`; se mide en cada pose pero no guía. Devuelve las matrices de la mandíbula por paso (para
    animarla), los contactos por lado y, por vértice de la restauración, su holgura mínima en el recorrido."""
    from articulador import condilos, montaje, recorrer
    from caso import procedencia

    nombre, ant = a.get("malla"), a.get("antagonista")
    for n in (nombre, ant):
        if n not in estado["mallas"]:
            return {"aprueba": False, "avisos": [f"«{n}» no está cargada. Se carga con `abrir_malla`."]}
    es = a.get("malla_es")
    if es is None and a.get("fdi") is not None:
        es = "maxilar" if int(a["fdi"]) // 10 in (1, 2, 5, 6) else "mandibula"
    if es not in ("maxilar", "mandibula"):
        return {"aprueba": False, "avisos": ["falta decir si la malla es el «maxilar» o la «mandibula» (o el `fdi`)."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    Va, Fa = (np.asarray(x) for x in estado["mallas"][ant])
    (Vs, Fs), (Vi, Fi) = ((V, F), (Va, Fa)) if es == "maxilar" else ((Va, Fa), (V, F))
    mo, co = a.get("montaje") or {}, a.get("condilos") or {}
    try:
        m = montaje(Vs, Fs, Vi, Fi, mo.get("lado_bonwill_mm"), mo.get("angulo_balkwill_grados"), mo.get("fuente"),
                    mesa=mo.get("mesa"))
        c = condilos(co.get("izquierdo"), co.get("derecho"), co.get("fuente"))
        rest = None
        if a.get("restauracion") is not None:
            P = np.asarray(a["restauracion"]["posiciones"], float).reshape(-1, 3)
            rest = (P, es)
        r = recorrer(Vs, Fs, Vi, Fi, m, c, a.get("recorridos") or {}, paso_mm=float(a.get("paso_mm", 0.25)),
                     restauracion=rest)
    except (ValueError, TypeError) as e:
        return {"aprueba": False, "avisos": [str(e)]}
    r["movil"] = ant if es == "maxilar" else nombre
    r["procedencia"] = procedencia("articulador")
    return r


def _piezas_del_encerado(estado, nombre, enc_a):
    """Las piezas del encerado de `nombre` para la sonrisa removible: `enc_a` true = todas, o la lista FDI. Las del Motor
    o, si no hay, el `encerado_dentalcore.json` guardado al lado del archivo (la operación `encerado` lo abre y comprueba
    que sea de este mismo archivo). Devuelve (lista de (V, F), None) o (None, avisos)."""
    piezas = (estado.get("encerados", {}).get(nombre) or {}).get("piezas") or {}
    ref_ = estado.get("rutas", {}).get(nombre)
    guardado = ref_ and os.path.join(os.path.dirname(ref_["ruta"]), "encerado_dentalcore.json")
    if not piezas and guardado and os.path.isfile(guardado):
        ab = OPERACIONES["encerado"][0](estado, {"malla": nombre, "accion": "abrir", "ruta": guardado})
        if not ab.get("aprueba", True) and ab.get("avisos"):
            return None, ab["avisos"]
        piezas = (estado.get("encerados", {}).get(nombre) or {}).get("piezas") or {}
    if not piezas:
        return None, [f"«{nombre}» no tiene encerado: armalo en «Encerado» sobre esta misma arcada y volvé (la sonrisa "
                      f"removible toma de ahí su cara de afuera)."]
    elegidas = sorted(piezas) if enc_a is True else [int(x) for x in enc_a]
    faltan = [f for f in elegidas if f not in piezas]
    if faltan:
        return None, [f"el encerado no tiene la(s) pieza(s) {faltan}."]
    return [(np.asarray(piezas[f]["V"], float), np.asarray(piezas[f]["F"])) for f in elegidas], None


@operacion("ferula_propuesta", "eje de inserción y borde PROPUESTOS para una férula, para confirmar — ferula.eje_de_la_arcada · borde_propuesto")
def _ferula_propuesta(estado, a):
    """Lo que el técnico confirma o corrige antes de diseñar: el eje (la normal del plano de la arcada, hacia el
    antagonista) y el borde (la franja de los dientes hasta `profundidad_mm` bajo las cúspides). Con un eje ya
    confirmado (`eje`) sólo propone el borde. Sin antagonista el eje no se deduce: se pide. Con `encerado` (la sonrisa
    removible), cerca del encerado el borde baja hasta su borde cervical (`borde_propuesto`)."""
    from ferula import borde_propuesto, eje_de_la_arcada

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        if a.get("eje") is not None:
            eje, de_donde = np.asarray(a["eje"], float), "el que se mandó"
            eje = eje / np.linalg.norm(eje)
        else:
            ant = a.get("antagonista")
            if ant not in estado["mallas"]:
                return {"aprueba": False, "avisos": ["sin el antagonista cargado el lado oclusal no se deduce: se carga, o se "
                                                     "manda el eje."]}
            eje = eje_de_la_arcada(V, F, np.asarray(estado["mallas"][ant][0], float))
            de_donde = f"normal del plano de la arcada, hacia «{ant}»"
        piezas_e = None
        if a.get("encerado"):
            piezas_e, av_ = _piezas_del_encerado(estado, nombre, a["encerado"])
            if av_:
                return {"aprueba": False, "avisos": av_}
        bp = borde_propuesto(V, F, eje, float(a.get("profundidad_mm", 3.0)),
                             encerado=[v for v, _ in piezas_e] if piezas_e else None)
    except (ValueError, KeyError) as e:
        return {"aprueba": False, "avisos": [str(e)]}
    av = ["es una PROPUESTA: el eje y el borde se confirman o se corrigen antes de diseñar."]
    if piezas_e:
        av.append(f"con el encerado: {bp['bajados_por_el_encerado']} puntos del borde bajan hasta su borde cervical "
                  f"(lejos del encerado sigue {bp['profundidad_mm']:g} mm bajo las cúspides).")
    return {"aprueba": True, "avisos": av,
            "eje": eje, "eje_de_donde": de_donde, "borde": bp["borde"], "largo_mm": bp["largo_mm"],
            "profundidad_mm": bp["profundidad_mm"], "bajados_por_el_encerado": bp["bajados_por_el_encerado"],
            "procedencia": {"modulo": "Motor/ferula.py eje_de_la_arcada · borde_propuesto"}}


@operacion("rampa_propuesta", "por dónde va la rampa canina: el camino del canino antagonista sobre la última férula en la lateralidad — ferula.rampa_propuesta")
def _rampa_propuesta(estado, a):
    """Sobre la última férula diseñada para `malla` (con `ferula`), con el `antagonista`, `en` («mandibula»|«maxilar»),
    `punto` (donde apoya el canino), `articulador` {montaje{lado_bonwill_mm, angulo_balkwill_grados, fuente},
    condilos{izquierdo, derecho, fuente}}, `movimiento`, `recorrido_mm`, `angulo_grados` (el de la rampa), `sobra_mm` y
    `fuente`: los dos puntos de la rampa
    (para `ferula` con `rampa`), el camino y su largo. Con `ancho_mm` (y `fuente_rampa`, la de la inclinación), además
    la COMPRUEBA: vuelve a diseñar la férula con esa rampa, mueve el articulador y, si con la sobra declarada lo de
    atrás no se separa (los vecinos del canino también la montan), busca la menor que sí (`ferula.sobra_que_separa`)."""
    from articulador import condilos as _condilos, montaje as _montaje
    from ferula import rampa_propuesta

    nombre, ant = a.get("malla"), a.get("antagonista")
    fe = (estado.get("ferulas") or {}).get(nombre)
    if not fe or "malla" not in fe:
        return {"aprueba": False, "avisos": [f"no hay férula diseñada sobre «{nombre}»: primero `ferula`."]}
    if ant not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"el antagonista «{ant}» no está cargado."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    Va, Fa = (np.asarray(x) for x in estado["mallas"][ant])
    en = a.get("en")
    Vs_, Fs_, Vi_, Fi_ = (Va, Fa, V, F) if en == "mandibula" else (V, F, Va, Fa)
    art = a.get("articulador") or {}
    try:
        mo = art.get("montaje") or {}
        mt = _montaje(Vs_, Fs_, Vi_, Fi_, float(mo.get("lado_bonwill_mm") or 0), float(mo.get("angulo_balkwill_grados") or 0),
                      str(mo.get("fuente") or ""), mesa=mo.get("mesa"))
        co = art.get("condilos") or {}
        cd = _condilos(co.get("izquierdo"), co.get("derecho"), str(co.get("fuente") or ""))
        r = rampa_propuesta(Vs_, Fs_, Vi_, Fi_, fe["malla"][0], fe["malla"][1], en, a.get("punto"), mt, cd,
                            str(a.get("movimiento") or ""), float(a.get("recorrido_mm") or 0),
                            float(a.get("angulo_grados") or 0), float(a.get("sobra_mm") or 0),
                            str(a.get("fuente") or ""))
    except (ValueError, TypeError) as e:
        return {"aprueba": False, "avisos": [str(e)]}
    avisos = []
    pe = fe.get("pedido")
    if a.get("ancho_mm") and pe and pe.get("antagonista") == ant:
        from ferula import desoclusion, disenar, sobra_que_separa
        p1_, d_ = np.asarray(r["puntos"][0], float), np.subtract(r["puntos"][1], r["puntos"][0])
        d_ = d_ / np.linalg.norm(d_)
        ram_ = {"angulo_grados": float(a.get("angulo_grados") or 0), "ancho_mm": float(a["ancho_mm"]),
                "fuente": str(a.get("fuente_rampa") or "")}
        mov_ = str(a.get("movimiento"))

        def separa(sb):
            pts = [p1_.tolist(), (p1_ + (r["largo_camino_mm"] + sb) * d_).tolist()]
            f_ = disenar(V, F, pe["eje"], pe["borde"], pe["cotas"], antagonista=(Va, Fa), paso_mm=pe["paso_mm"],
                         aplanar=pe["aplanar"], rampa={**ram_, "puntos": pts}, arco=pe["arco"])
            if "vertices" not in f_:
                raise ValueError("; ".join(f_.get("avisos") or ["no se pudo diseñar la férula con la rampa"]))
            Vf_, Ff_ = np.asarray(f_["vertices"], float), np.asarray(f_["caras"])
            x = desoclusion(Vs_, Fs_, Vi_, Fi_, Vf_, Ff_, en, {"puntos": pts, "ancho_mm": ram_["ancho_mm"]}, mt, cd,
                            {mov_: float(a.get("recorrido_mm") or 0)})["movimientos"][mov_]
            al_final = x["pasos"][-1]["contactos_fuera_de_rampa"]
            return (al_final == 0 and x["resto_separado_desde_mm"] is not None,
                    {"contactos_fuera_de_rampa_al_final": al_final, "resto_separado_desde_mm": x["resto_separado_desde_mm"]})
        try:
            cmp_ = sobra_que_separa(separa, r["sobra_mm"])
            r["comprobacion"] = cmp_
            if not cmp_["declarada"]["separa"]:
                sq = cmp_["sobra_que_separa_mm"]
                avisos.append(f"con {r['sobra_mm']:g} mm de sobra la rampa no alcanza: al final de la "
                              f"{mov_.replace('_', ' ')} quedan {cmp_['declarada']['contactos_fuera_de_rampa_al_final']} "
                              f"contactos fuera de ella (los dientes vecinos del canino también la montan). "
                              + (f"Con {sq:g} mm sí separa: alargarla o revisar el protocolo." if sq is not None
                                 else "Ni con 6 mm separa: revisar el ángulo o el punto de apoyo."))
        except ValueError as e:
            avisos.append(f"no se pudo comprobar la rampa: {e}")
    return {"aprueba": True, "avisos": avisos, **r, "procedencia": {"modulo": "Motor/ferula.py rampa_propuesta",
                                                                "movimiento": "Motor/articulador.py (posicion_condilos, pose, _cerrar)"}}


@operacion("ferula", "la férula: bloqueo, separador, espesores, borde e impronta del antagonista; con `encerado`, la sonrisa removible (el encerado por fuera); medida — ferula.disenar")
def _ferula(estado, a):
    """`ferula.disenar` sobre una malla cargada, con el eje y el borde CONFIRMADOS y las cotas declaradas (fuente
    obligatoria: sin ella `CotasFerula.verificar` se niega). El antagonista es opcional; sin él no hay impronta ni
    apertura. Escribe el STL (para el laminador o la fresadora) y el Draco (para la vista).
    `encerado` (true, o la lista de piezas FDI): la cara de afuera pasa a ser el encerado de esta arcada, el que está en el
    Motor o, si no, el `encerado_dentalcore.json` guardado al lado del archivo; devuelve `encerado` con lo medido."""
    from exportar_draco import codificar
    from exportar_stl import escribir_stl
    from ferula import CotasFerula, disenar
    from validar_malla import validar

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    ant = a.get("antagonista")
    if ant and ant not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"el antagonista «{ant}» no está cargado."]}
    try:
        c = a["cotas"]
        cotas = CotasFerula(separador_mm=float(c["separador_mm"]), retencion_mm=float(c["retencion_mm"]),
                            espesor_oclusal_mm=float(c["espesor_oclusal_mm"]),
                            espesor_periferico_mm=float(c["espesor_periferico_mm"]),
                            impronta_mm=float(c.get("impronta_mm", 0.0)), espesor_minimo_mm=float(c["espesor_minimo_mm"]),
                            fuente=str(c.get("fuente", "")), angulo_bloqueo_grados=float(c.get("angulo_bloqueo_grados", 0.0)),
                            suavizado_base_mm=float(c.get("suavizado_base_mm", 0.0)),
                            suavizado_superior_mm=float(c.get("suavizado_superior_mm", 0.0)),
                            fresa_mm=float(c.get("fresa_mm", 0.0)))
        borde = np.asarray(a["borde"], float).reshape(-1, 3)
        aplanar = a.get("aplanar")
        if aplanar is not None and aplanar.get("hacia") is None:
            # hacia dónde está el posterior: lo contrario de «adelante» de la arcada (`caso.geometria_arcada`)
            from caso import geometria_arcada
            g = geometria_arcada(V, F)
            if not g["completa"]:
                return {"aprueba": False, "avisos": ["para aplanar sobre algo que no es una arcada completa hay que decir "
                                                     "hacia qué lado está el posterior (`aplanar.hacia`)."]}
            aplanar = {**aplanar, "hacia": -np.asarray(g["adelante"], float)}
        # EL CIERRE POR EL ARCO (opcional): `cierre` {en, montaje{lado_bonwill_mm, angulo_balkwill_grados, fuente},
        # apertura_incisal_mm?}: el antagonista gira sobre el eje de los cóndilos en vez de bajar recto
        arco, ci = None, a.get("cierre")
        if ci:
            if not ant:
                return {"aprueba": False, "avisos": ["cerrar por el arco necesita el antagonista."]}
            from articulador import montaje as _montaje
            Va_, Fa_ = (np.asarray(x) for x in estado["mallas"][ant])
            en_c = ci.get("en")
            Vs_, Fs_, Vi_, Fi_ = (Va_, Fa_, V, F) if en_c == "mandibula" else (V, F, Va_, Fa_)
            mo_ = ci.get("montaje") or {}
            arco = {"montaje": _montaje(Vs_, Fs_, Vi_, Fi_, float(mo_.get("lado_bonwill_mm") or 0),
                                        float(mo_.get("angulo_balkwill_grados") or 0), str(mo_.get("fuente") or ""), mesa=mo_.get("mesa")),
                    "en": en_c, "apertura_incisal_mm": ci.get("apertura_incisal_mm")}
        # LA SONRISA REMOVIBLE: `encerado` true (o la lista de piezas FDI) pone por fuera las piezas del encerado de esta
        # arcada (las que armó la operación `encerado`, que viven en el Motor)
        exterior, enc_a = None, a.get("encerado")
        if enc_a:
            exterior, av_ = _piezas_del_encerado(estado, nombre, enc_a)
            if av_:
                return {"aprueba": False, "avisos": av_}
        r = disenar(V, F, np.asarray(a["eje"], float), borde, cotas,
                    antagonista=tuple(np.asarray(x) for x in estado["mallas"][ant]) if ant else None,
                    paso_mm=float(a.get("paso_mm", 0.2)), aplanar=aplanar, rampa=a.get("rampa"), arco=arco,
                    exterior=exterior, contra_antagonista=str(a.get("contra_antagonista") or "abrir"))
    except (KeyError, TypeError) as e:
        return {"aprueba": False, "avisos": [f"faltan datos de la férula (eje, borde y cotas): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    if "vertices" not in r:
        return r
    Vm, Fm = np.asarray(r.pop("vertices"), float), np.asarray(r.pop("caras"))
    j = validar(Vm, Fm, medir_espesor=False)
    if j.aristas_borde or j.aristas_no_manifold:
        r["aprueba"] = False
        r["avisos"].append(f"{j.aristas_borde} aristas de borde y {j.aristas_no_manifold} no-manifold: un laminador no la lee.")
    destino = os.path.join(estado["salida"], f"ferula_{nombre}.drc")
    with open(destino, "wb") as fh:
        fh.write(codificar(Vm, Fm, tolerancia_mm=0.02).datos)
    with open(os.path.join(estado["salida"], f"ferula_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(Vm, Fm, f"ferula_{nombre}"))
    # el pedido se guarda para que `rampa_propuesta` pueda volver a diseñarla con la rampa y comprobarla
    estado.setdefault("ferulas", {})[nombre] = {"stl": f"ferula_{nombre}.stl", "aprueba": r["aprueba"], "malla": (Vm, Fm),
                                                "pedido": {"eje": np.asarray(a["eje"], float), "borde": borde, "cotas": cotas,
                                                           "antagonista": ant, "paso_mm": float(a.get("paso_mm", 0.2)),
                                                           "aplanar": aplanar, "arco": arco}}
    # LA RAMPA CONTRA EL MOVIMIENTO: con `articulador` {en, montaje{lado_bonwill_mm, angulo_balkwill_grados, fuente},
    # condilos{izquierdo, derecho, fuente}, recorrido_mm} y el antagonista, se mueve la mandíbula con la férula puesta
    # (`ferula.desoclusion`) y se informa lo medido; no cambia el `aprueba` de la férula (es un dato para decidir)
    art = a.get("articulador")
    if art and ant:
        from articulador import condilos as _condilos, montaje as _montaje
        from ferula import desoclusion
        try:
            en = art.get("en")
            Va, Fa = (np.asarray(x) for x in estado["mallas"][ant])
            Vs_, Fs_, Vi_, Fi_ = (Va, Fa, V, F) if en == "mandibula" else (V, F, Va, Fa)
            mo = art.get("montaje") or {}
            mt = _montaje(Vs_, Fs_, Vi_, Fi_, float(mo.get("lado_bonwill_mm") or 0), float(mo.get("angulo_balkwill_grados") or 0),
                          str(mo.get("fuente") or ""), mesa=mo.get("mesa"))
            co = art.get("condilos") or {}
            cd = _condilos(co.get("izquierdo"), co.get("derecho"), str(co.get("fuente") or ""))
            mm = float(art.get("recorrido_mm") or 3.0)
            ram = r.get("rampa")
            ramp = {"puntos": a["rampa"]["puntos"], "ancho_mm": ram["ancho_mm"]} if ram else None
            ds = desoclusion(Vs_, Fs_, Vi_, Fi_, Vm, Fm, en, ramp, mt, cd, {"lateral_izquierda": mm, "lateral_derecha": mm})
            r["desoclusion"] = {k: {"resto_separado_desde_mm": x["resto_separado_desde_mm"],
                                    "separacion_al_final_mm": None if x["separacion_al_final_mm"] is None else round(x["separacion_al_final_mm"], 3),
                                    "contactos_fuera_de_rampa_al_final": x["pasos"][-1]["contactos_fuera_de_rampa"]}
                                for k, x in ds["movimientos"].items()}
            r["desoclusion"]["fuentes"] = {"montaje": ds["montaje"], "condilos": ds["condilos"]}
        except (ValueError, KeyError, TypeError) as e:
            r["avisos"].append(f"no se pudo comprobar la rampa con el articulador: {e}")
    return {**r, "archivo": os.path.basename(destino), "stl": f"ferula_{nombre}.stl",
            "validacion": {"aristas_borde": j.aristas_borde, "aristas_no_manifold": j.aristas_no_manifold,
                           "componentes": j.componentes, "volumen_mm3": j.volumen_mm3, "triangulos": j.triangulos},
            "procedencia": {"modulo": "Motor/ferula.py disenar", "validado": "Motor/validar_malla.py"}}



@operacion("anidar", "las piezas de uno o varios casos exportados acomodadas en el disco de fresado; medido — anidado.anidar")
def _anidar(estado, a):
    """`carpetas`: las carpetas que escribió «Enviar» (cada una con su `caso.json`). Cada restauración con datos de CAM
    se lleva a su marco de fresado (`matriz_al_marco_cam`: el eje de inserción en +Z) y `anidado.anidar` la ubica en el
    disco declarado (`disco` {diametro_mm, alto_mm, fuente}, `separacion_mm`). Con `conectores` {cantidad, diametro_mm,
    largo_mm, fuente} agrega los conectores de sostén (`anidado.conectores`). Escribe el disco con las piezas puestas
    (STL y Draco, sólo para ver) y `anidado.json` con la matriz de cada pieza: del escaneo al disco."""
    import trimesh

    from anidado import anidar
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    piezas, origen = [], {}
    for carpeta in a.get("carpetas") or []:
        try:
            with open(os.path.join(carpeta, "caso.json"), encoding="utf-8") as fh:
                man = json.load(fh)
        except (OSError, ValueError):
            return {"aprueba": False, "avisos": [f"«{carpeta}» no es una carpeta de caso (falta o no se lee su caso.json)."]}
        for it in man.get("restauraciones", []):
            if not it.get("cam"):
                return {"aprueba": False, "avisos": [f"{it['archivo']} (en {carpeta}) no trae su marco de fresado: se "
                                                     "exportó sin eje de inserción y no se sabe desde dónde fresarla."]}
            m = trimesh.load(os.path.join(carpeta, it["archivo"]), process=False)
            T = np.asarray(it["cam"]["matriz_al_marco_cam"], float)
            nombre = f"{os.path.basename(os.path.normpath(carpeta))}/{it['archivo']}"
            piezas.append({"nombre": nombre, "V": np.asarray(m.vertices) @ T[:3, :3].T + T[:3, 3], "F": np.asarray(m.faces)})
            origen[nombre] = T
    if not piezas:
        return {"aprueba": False, "avisos": ["no hay casos que anidar: se anida lo que salió por «Enviar» (`carpetas`)."]}
    d = a.get("disco") or {}
    try:
        r = anidar(piezas, float(d.get("diametro_mm") or 0), float(d.get("alto_mm") or 0), float(a.get("separacion_mm") or 0),
                   str(d.get("fuente") or ""), giros=int(a.get("giros", 12)))
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    Vs, Fs, k = [], [], 0
    por = {p["nombre"]: p for p in piezas}
    for q in r["puestas"]:
        Td = np.asarray(q["matriz_al_disco"])
        # del escaneo al disco: primero al marco de fresado, después el giro y el corrimiento en el disco
        q["matriz_escaneo_al_disco"] = (Td @ origen[q["nombre"]]).tolist()
        p = por[q["nombre"]]
        Vs.append(p["V"] @ Td[:3, :3].T + Td[:3, 3]); Fs.append(p["F"] + k); k += len(p["V"])
    # los conectores de sostén (opcional): `conectores` {cantidad, diametro_mm, largo_mm, fuente}
    co = a.get("conectores")
    if co and r["puestas"]:
        from anidado import conectores
        en_disco = []
        for q in r["puestas"]:
            Td = np.asarray(q["matriz_al_disco"])
            en_disco.append({"nombre": q["nombre"], "V": por[q["nombre"]]["V"] @ Td[:3, :3].T + Td[:3, 3], "F": por[q["nombre"]]["F"]})
        try:
            rc = conectores(en_disco, r["disco"]["diametro_mm"], int(co.get("cantidad") or 0), float(co.get("diametro_mm") or 0),
                            float(co.get("largo_mm") or 0), str(co.get("fuente") or ""))
        except ValueError as e:
            return {"aprueba": False, "avisos": [str(e)]}
        Vc, Fc = rc.pop("vertices"), rc.pop("caras")
        if len(Vc):
            Vs.append(Vc); Fs.append(Fc + k); k += len(Vc)
        r["conectores"] = rc
        r["avisos"] = r["avisos"] + rc["avisos"]
        r["aprueba"] = r["aprueba"] and rc["aprueba"]
    if Vs:
        V, F = np.vstack(Vs), np.vstack(Fs)
        # el contorno del disco, para verlo: un aro fino en z = 0 (no es geometría para fabricar)
        aro = trimesh.creation.annulus(r_min=r["disco"]["diametro_mm"] / 2 - 0.3, r_max=r["disco"]["diametro_mm"] / 2,
                                       height=0.2, sections=128)
        V, F = np.vstack([V, aro.vertices]), np.vstack([F, aro.faces + len(V)])
        with open(os.path.join(estado["salida"], "disco_anidado.drc"), "wb") as fh:
            fh.write(codificar(V, F, tolerancia_mm=0.02).datos)
        with open(os.path.join(estado["salida"], "disco_anidado.stl"), "wb") as fh:
            fh.write(escribir_stl(V, F, "disco_anidado"))
    with open(os.path.join(estado["salida"], "anidado.json"), "w", encoding="utf-8") as fh:
        json.dump({k_: v for k_, v in r.items()}, fh, ensure_ascii=False, indent=2)
    return {**r, "archivo": "disco_anidado.drc" if Vs else None, "stl": "disco_anidado.stl" if Vs else None,
            "json": "anidado.json", "procedencia": {"modulo": "Motor/anidado.py anidar",
                                                    "marco": "exportar_caso.datos_cam (matriz_al_marco_cam de cada pieza)"}}


@operacion("scanbody", "el implante desde el scanbody: el STL del scanbody (del laboratorio) alineado sobre el escaneo; plataforma, eje y giro — scanbody.alinear")
def _scanbody(estado, a):
    """`scanbody.alinear`: `malla` (el escaneo con el scanbody puesto) y `scanbody` (el STL del scanbody, cargado con
    `abrir_malla`; el CAD no trae ninguno: los fabricantes no dejan redistribuirlos), `punto` (clic en la punta),
    `plataforma` {punto, eje, fuente} en el marco del STL, `tolerancia_mm` + `fuente_tolerancia` y `recorte_mm`.
    Devuelve `plataforma` y `eje` en el escaneo (lo que pide `barra` por implante), el giro, la coincidencia y
    `aprueba` (sin coincidencia, no)."""
    from scanbody import alinear
    for clave in ("malla", "scanbody"):
        if a.get(clave) not in estado["mallas"]:
            return {"aprueba": False, "avisos": [f"«{a.get(clave)}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][a["malla"]])
    Vs, Fs = (np.asarray(x) for x in estado["mallas"][a["scanbody"]])
    try:
        r = alinear(V, F, Vs, Fs, a["punto"], a["plataforma"], float(a["tolerancia_mm"]),
                    str(a.get("fuente_tolerancia") or ""), recorte_mm=float(a.get("recorte_mm") or 0.0))
        # el implante alineado queda en la malla: el modelo con análogos lo usa (y resta el scanbody en su lugar). Uno
        # nuevo a menos de 2 mm de otro lo reemplaza (es el mismo, realineado)
        if r.get("aprueba"):
            M = np.asarray(r["matriz"], float)
            Vt = Vs @ M[:3, :3].T + M[:3, 3]
            lista = estado.setdefault("implantes", {}).setdefault(a["malla"], [])
            p = np.asarray(r["plataforma"], float)
            lista[:] = [x for x in lista if np.linalg.norm(np.asarray(x["plataforma"]) - p) >= 2.0]
            lista.append({"plataforma": r["plataforma"], "eje": r["eje"], "scanbody": (Vt, Fs)})
            r["implantes_en_la_malla"] = len(lista)
        return r
    except (KeyError, TypeError) as e:
        return {"aprueba": False, "avisos": [f"faltan datos del scanbody: {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}


@operacion("pilar", "el pilar personalizado sobre ti-base en un implante alineado: emergencia, muñón, alojamiento; medido — pilar_personalizado.disenar")
def _pilar(estado, a):
    """El pilar a medida de un implante alineado con el scanbody (`estado["implantes"]`). Recibe `malla`, `implante` (el
    centro de la plataforma que marcó la pantalla), `tibase` {diametro_mm, alto_mm, holgura_mm, canal_tornillo_mm,
    fuente}, `pilar` {ancho_md_mm, ancho_vl_mm, subgingival_mm, hombro_mm, alto_munon_mm, convergencia_grados,
    pared_minima_mm, fuente, curvatura_emergencia_mm (opcional: − cóncava, + convexa; 0 recta)} y opcional `md` (la dirección mesiodistal; sin ella, la de la arcada alrededor).

    Escribe el pilar (`pilar_<malla>.stl` y `.drc`) y la arcada para la corona de encima: el escaneo sin el scanbody y
    con el pilar en su lugar (`arcada_con_pilar_<malla>.stl`); se abre en «Corona» y el margen se marca en el pilar.
    Devuelve el margen del pilar, lo medido y los avisos."""
    import trimesh

    from exportar_draco import codificar
    from exportar_stl import escribir_stl
    from pilar_personalizado import Pilar, TiBase, disenar
    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada."]}
    try:
        q = np.asarray(a["implante"], float)
    except (KeyError, TypeError, ValueError):
        return {"aprueba": False, "avisos": ["falta el implante (el centro de su plataforma)."]}
    imps = [i for i in estado.get("implantes", {}).get(nombre, []) if np.linalg.norm(np.asarray(i["plataforma"]) - q) < 0.5]
    if not imps:
        return {"aprueba": False, "avisos": ["ese implante no viene del scanbody alineado: el pilar necesita el eje medido "
                                             "y el scanbody para ver la encía alrededor."]}
    imp = imps[0]
    try:
        t, p = a["tibase"], a["pilar"]
        tb = TiBase(float(t["diametro_mm"]), float(t["alto_mm"]), float(t["holgura_mm"]), float(t["canal_tornillo_mm"]),
                    str(t.get("fuente", "")))
        pi = Pilar(float(p["ancho_md_mm"]), float(p["ancho_vl_mm"]), float(p["subgingival_mm"]), float(p["hombro_mm"]),
                   float(p["alto_munon_mm"]), float(p["convergencia_grados"]), float(p["pared_minima_mm"]),
                   str(p.get("fuente", "")), float(p.get("curvatura_emergencia_mm") or 0.0))
        V, F = (np.asarray(x) for x in estado["mallas"][nombre])
        r = disenar(V, imp["plataforma"], imp["eje"], tb, pi, md=a.get("md"), scanbody=imp["scanbody"])
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"falta {e} en las medidas de la ti-base o del pilar."]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    sal = estado["salida"]
    # para verificarlo después contra una preforma (`pilar_en_preforma`)
    estado.setdefault("pilares", {})[nombre] = {"V": np.asarray(r["V"]), "plataforma": np.asarray(imp["plataforma"], float),
                                                "eje": np.asarray(imp["eje"], float)}
    with open(os.path.join(sal, f"pilar_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(r["V"], r["F"], f"pilar_{nombre}"))
    with open(os.path.join(sal, f"pilar_{nombre}.drc"), "wb") as fh:
        fh.write(codificar(r["V"], r["F"], tolerancia_mm=0.01).datos)
    # la arcada para la corona: sin las caras del scanbody (las que tienen sus tres vértices pegados a él) y con el pilar
    from pilar_personalizado import distancia_al_scanbody
    d = distancia_al_scanbody(*imp["scanbody"], V)
    queda = ~(d[F] < 0.15).all(axis=1)
    arc = trimesh.util.concatenate([trimesh.Trimesh(V, F[queda], process=False), trimesh.Trimesh(r["V"], r["F"], process=False)])
    arc.remove_unreferenced_vertices()
    with open(os.path.join(sal, f"arcada_con_pilar_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(np.asarray(arc.vertices), np.asarray(arc.faces), f"arcada_con_pilar_{nombre}"))
    return {"aprueba": r["aprueba"], "avisos": r["avisos"], "stl": f"pilar_{nombre}.stl", "archivo": f"pilar_{nombre}.drc",
            "arcada": f"arcada_con_pilar_{nombre}.stl", "margen": np.round(r["margen"], 4).tolist(),
            "caras_del_scanbody_sacadas": int((~queda).sum()), "medidas": r["medidas"],
            "procedencia": {"modulo": "Motor/pilar_personalizado.py disenar"}}


@operacion("pilar_en_preforma", "¿el último pilar de esta malla sale de la preforma del fabricante? El mejor giro y lo que sobra, contra el margen de fresado — preforma.verificar")
def _pilar_en_preforma(estado, a):
    """`malla` (la del pilar recién armado), `preforma` (la ruta del STL del fabricante: la conexión sobre z y la
    plataforma en z = 0), `cotas` {margen_mm, fuente}."""
    import trimesh

    import preforma as pf
    nombre = a.get("malla")
    pz = estado.get("pilares", {}).get(nombre)
    if pz is None:
        return {"aprueba": False, "avisos": ["primero «Armar el pilar»: se verifica el pilar que se diseñó."]}
    ruta = str(a.get("preforma") or "")
    if not os.path.isfile(ruta):
        return {"aprueba": False, "avisos": [f"no está el STL de la preforma ({os.path.basename(ruta) or 'sin archivo'})."]}
    try:
        m = trimesh.load(ruta, process=False, force="mesh")
        c = a["cotas"]
        r = pf.verificar(pz["V"], pz["plataforma"], pz["eje"], np.asarray(m.vertices), np.asarray(m.faces),
                         pf.CotasPreforma(float(c["margen_mm"]), str(c.get("fuente", ""))))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"falta {e} (el margen de fresado y su fuente)."]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    return {**{k: v for k, v in r.items() if k != "cotas"}, "preforma": os.path.basename(ruta),
            "procedencia": {"modulo": "Motor/preforma.py verificar", "fuente": r["cotas"].fuente}}


@operacion("barra", "la barra sobre implantes: pilares por el eje común y segmento de sección declarada sobre la encía; medida — barra.disenar")
def _barra(estado, a):
    """`barra.disenar` sobre la encía cargada (`malla`) con los `implantes` en orden de la arcada ([{punto, eje}]: el
    centro de la plataforma y del implante hacia la prótesis) y las cotas declaradas (fuente obligatoria: sin ella
    `CotasBarra.verificar` se niega; `perfil` y `alma_mm` en las cotas: la forma de la sección). Con `secundaria`
    {holgura_mm, espesor_mm, fuente} arma también la estructura que calza encima (sin retenciones por el eje común) y la
    escribe aparte. Con `encerado` {malla (cargada), espacio_mm, fuente} el techo se recorta a lo más alto del encerado
    menos el espacio donde pasa por encima (la reducción desde el encerado). Escribe el STL y el Draco."""
    from barra import CotasBarra, disenar
    from exportar_draco import codificar
    from exportar_stl import escribir_stl
    from validar_malla import validar

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        c = a["cotas"]
        cotas = CotasBarra(alto_mm=float(c["alto_mm"]), ancho_mm=float(c["ancho_mm"]),
                           radio_esquina_mm=float(c.get("radio_esquina_mm", 0.0)),
                           separacion_encia_mm=float(c["separacion_encia_mm"]),
                           area_conector_mm2=float(c["area_conector_mm2"]),
                           diametro_pilar_mm=float(c["diametro_pilar_mm"]), fuente=str(c.get("fuente", "")),
                           perfil=str(c.get("perfil") or "rectangular"), alma_mm=float(c.get("alma_mm") or 0.0),
                           puntos=c.get("puntos"))
        implantes = []
        for i in a["implantes"]:
            punto = np.asarray(i["punto"], float)
            if i.get("eje") is not None:
                eje = np.asarray(i["eje"], float)
            else:
                # sin eje: la normal media (por área) de la superficie a 1,5 mm del punto, la cara de la plataforma
                T = V[np.asarray(F, np.int64)]
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                cerca = np.linalg.norm(T.mean(1) - punto, axis=1) <= 1.5
                if not cerca.any():
                    raise ValueError(f"no hay superficie a 1,5 mm del implante en {np.round(punto, 2).tolist()}: el clic no cayó en el escaneo.")
                eje = n[cerca].sum(0)
            implantes.append({"punto": punto, "eje": eje})
        enc = a.get("encerado")
        if enc is not None:
            if enc.get("malla") not in estado["mallas"]:
                return {"aprueba": False, "avisos": [f"el encerado «{enc.get('malla')}» no está cargado."]}
            Ve, Fe = (np.asarray(x) for x in estado["mallas"][enc["malla"]])
            enc = {**enc, "V": Ve, "F": Fe}
        r = disenar(V, F, implantes, cotas, paso_mm=float(a.get("paso_mm", 0.15)), secundaria=a.get("secundaria"),
                    encerado=enc)
    except (KeyError, TypeError) as e:
        return {"aprueba": False, "avisos": [f"faltan datos de la barra (implantes y cotas): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    Vm, Fm = np.asarray(r.pop("vertices"), float), np.asarray(r.pop("caras"))
    j = validar(Vm, Fm, medir_espesor=False)
    if j.aristas_borde or j.aristas_no_manifold:
        r["aprueba"] = False
        r["avisos"].append(f"{j.aristas_borde} aristas de borde y {j.aristas_no_manifold} no-manifold: un laminador no la lee.")
    destino = os.path.join(estado["salida"], f"barra_{nombre}.drc")
    with open(destino, "wb") as fh:
        fh.write(codificar(Vm, Fm, tolerancia_mm=0.02).datos)
    with open(os.path.join(estado["salida"], f"barra_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(Vm, Fm, f"barra_{nombre}"))
    estado.setdefault("barras", {})[nombre] = {"stl": f"barra_{nombre}.stl", "aprueba": r["aprueba"]}
    sec = r.get("secundaria")
    if sec and sec.get("vertices") is not None:
        Vs, Fs = np.asarray(sec.pop("vertices"), float), np.asarray(sec.pop("caras"))
        js = validar(Vs, Fs, medir_espesor=False)
        if js.aristas_borde or js.aristas_no_manifold:
            r["aprueba"] = sec["aprueba"] = False
            r["avisos"].append(f"secundaria: {js.aristas_borde} aristas de borde y {js.aristas_no_manifold} no-manifold.")
        with open(os.path.join(estado["salida"], f"secundaria_{nombre}.drc"), "wb") as fh:
            fh.write(codificar(Vs, Fs, tolerancia_mm=0.02).datos)
        with open(os.path.join(estado["salida"], f"secundaria_{nombre}.stl"), "wb") as fh:
            fh.write(escribir_stl(Vs, Fs, f"secundaria_{nombre}"))
        sec["archivo"], sec["stl"] = f"secundaria_{nombre}.drc", f"secundaria_{nombre}.stl"
    elif sec:
        sec.pop("vertices", None); sec.pop("caras", None)
    return {**r, "archivo": os.path.basename(destino), "stl": f"barra_{nombre}.stl",
            "validacion": {"aristas_borde": j.aristas_borde, "aristas_no_manifold": j.aristas_no_manifold,
                           "componentes": j.componentes, "volumen_mm3": j.volumen_mm3, "triangulos": j.triangulos},
            "procedencia": {"modulo": "Motor/barra.py disenar", "validado": "Motor/validar_malla.py"}}

@operacion("perno_munon", "el perno muñón: el conducto menos el cemento y el muñón arriba, dentro del margen; con la férula medida — perno_munon.disenar")
def _perno_munon(estado, a):
    """`malla` (el escaneo con el conducto abierto, con su margen fijado), `perno` {cemento_mm, fuente}, `munon`
    {alto_mm, convergencia_grados, retiro_mm, fuente}, `criterios` {ferula_min_mm, sellado_apical_min_mm, fuente};
    opcionales `raiz_mm` (del margen al ápice, en la radiografía) y `eje` (si no, la normal del plano del margen).
    Escribe `perno_<malla>.stl` y `.drc` y devuelve lo medido: largo y diámetro del perno, alto y convergencia del muñón,
    cemento real, la férula por sector y el sellado apical que queda."""
    from exportar_draco import codificar
    from exportar_stl import escribir_stl
    from perno_munon import Criterios, Munon, Perno, disenar
    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada."]}
    if nombre not in estado["margenes"]:
        return {"aprueba": False, "avisos": ["falta el margen: el perno muñón se arma adentro de la línea de terminación."]}
    try:
        pe, mu, cr = a["perno"], a["munon"], a["criterios"]
        V, F = (np.asarray(x) for x in estado["mallas"][nombre])
        r = disenar(V, F, np.asarray(estado["margenes"][nombre], float),
                    Perno(float(pe["cemento_mm"]), str(pe.get("fuente", ""))),
                    Munon(float(mu["alto_mm"]), float(mu["convergencia_grados"]), float(mu["retiro_mm"]), str(mu.get("fuente", ""))),
                    Criterios(float(cr["ferula_min_mm"]), float(cr["sellado_apical_min_mm"]), str(cr.get("fuente", ""))),
                    raiz_mm=None if a.get("raiz_mm") in (None, "") else float(a["raiz_mm"]), eje=a.get("eje"))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"falta {e}: el perno, el muñón y los criterios van con sus medidas y su fuente."]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    base = f"perno_{nombre}"
    with open(os.path.join(estado["salida"], base + ".stl"), "wb") as fh:
        fh.write(escribir_stl(r["V"], r["F"], base))
    with open(os.path.join(estado["salida"], base + ".drc"), "wb") as fh:
        fh.write(codificar(r["V"], r["F"], tolerancia_mm=0.01).datos)
    return {"aprueba": r["aprueba"], "avisos": r["avisos"], "stl": base + ".stl", "archivo": base + ".drc",
            "medidas": r["medidas"], "procedencia": {"modulo": "Motor/perno_munon.py disenar"}}


@operacion("telescopica", "la corona telescópica: primaria (collar + pared fresada con conicidad) y secundaria encima, con sus espacios; medidas — telescopica.disenar")
def _telescopica(estado, a):
    """`malla` (el escaneo con el muñón, con su margen fijado), `primaria` {cemento_mm, alto_mm, conicidad_grados,
    collar_mm, hombro_mm, fuente}, `secundaria` {espacio_radial_mm, espacio_oclusal_mm, espesor_mm, fuente},
    `criterios` {espesor_primaria_min_mm, alto_retentivo_min_mm, conicidad_min_grados, conicidad_max_grados, fuente};
    opcional `eje` (el de inserción; con varios pilares, el común). Escribe `primaria_<malla>` y `secundaria_<malla>`
    (.stl y .drc) y devuelve lo medido: conicidad, alto de la pared, espesores, cemento, espacios y el escalón."""
    from exportar_draco import codificar
    from exportar_stl import escribir_stl
    from telescopica import Criterios, Primaria, Secundaria, disenar
    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada."]}
    if nombre not in estado["margenes"]:
        return {"aprueba": False, "avisos": ["falta el margen: la primaria arranca en la línea de terminación."]}
    try:
        pr, se, cr = a["primaria"], a["secundaria"], a["criterios"]
        V, F = (np.asarray(x) for x in estado["mallas"][nombre])
        r = disenar(V, F, np.asarray(estado["margenes"][nombre], float),
                    Primaria(float(pr["cemento_mm"]), float(pr["alto_mm"]), float(pr["conicidad_grados"]),
                             float(pr["collar_mm"]), float(pr["hombro_mm"]), str(pr.get("fuente", ""))),
                    Secundaria(float(se["espacio_radial_mm"]), float(se["espacio_oclusal_mm"]), float(se["espesor_mm"]),
                               str(se.get("fuente", ""))),
                    Criterios(float(cr["espesor_primaria_min_mm"]), float(cr["alto_retentivo_min_mm"]),
                              float(cr["conicidad_min_grados"]), float(cr["conicidad_max_grados"]), str(cr.get("fuente", ""))),
                    eje=a.get("eje"))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"falta {e}: las dos coronas y los criterios van con sus medidas y su fuente."]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    salida = {}
    for parte in ("primaria", "secundaria"):
        Vp, Fp = r[parte]
        base = f"{parte}_{nombre}"
        with open(os.path.join(estado["salida"], base + ".stl"), "wb") as fh:
            fh.write(escribir_stl(Vp, Fp, base))
        with open(os.path.join(estado["salida"], base + ".drc"), "wb") as fh:
            fh.write(codificar(Vp, Fp, tolerancia_mm=0.01).datos)
        salida[parte] = {"stl": base + ".stl", "archivo": base + ".drc"}
    return {"aprueba": r["aprueba"], "avisos": r["avisos"], **salida, "medidas": r["medidas"],
            "procedencia": {"modulo": "Motor/telescopica.py disenar"}}


@operacion("maryland", "el puente adhesivo: el póntico del encerado con un ala pegada a la cara lingual del vecino y su conector; medido — maryland.disenar")
def _maryland(estado, a):
    """`malla` (la arcada del encerado), `pontico` (el FDI de una pieza del encerado: ésa es el póntico), `clic` (un punto
    sobre la cara lingual o palatina del vecino, o una lista de dos: una ala en cada vecino), `ala` {radio_mm, espesor_mm,
    cemento_mm, fuente} y `conector` {area_mm2, fuente} o {alto_mm, ancho_mm, fuente} (sección elíptica); `base_encia`
    {separacion_mm, fuente} opcional: antes de armar, la base del póntico se lleva a esa distancia del reborde (negativa =
    lo comprime: el póntico ovoide), con `puente.adaptar_base`, y se mide con `puente.base_sobre_encia`; `contornos`
opcional: uno por clic (o null), el borde del ala dibujado a mano sobre el diente. Escribe `maryland_<malla>_<fdi>.stl` y `.drc` y devuelve lo medido: área de adhesión, espesor
    del ala, cemento real, la sección más chica del conector, si es una pieza cerrada."""
    from exportar_draco import codificar
    from exportar_stl import escribir_stl
    from maryland import Ala, Conector, disenar
    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada."]}
    piezas = estado.get("encerados", {}).get(nombre, {}).get("piezas", {})
    try:
        fdi = int(a["pontico"])
        q = piezas[fdi]
        al, co = a["ala"], a["conector"]
        V, F = (np.asarray(x) for x in estado["mallas"][nombre])
        Vq, Fq = np.asarray(q["V"], float), np.asarray(q["F"])
        base_med, base_av = None, []
        if a.get("base_encia"):
            from puente import adaptar_base, base_sobre_encia
            be = a["base_encia"]
            fb = str(be.get("fuente") or "").strip()
            if not fb or "supuest" in fb.lower():
                return {"aprueba": False, "avisos": ["falta la fuente de la separación de la base sobre la encía (sin ella no se adapta)."]}
            sep = float(be["separacion_mm"])
            if not -1.5 <= sep <= 1.5:
                return {"aprueba": False, "avisos": ["la separación de la base va de −1,5 (comprime: ovoide) a 1,5 mm."]}
            if q.get("marco") is None:
                return {"aprueba": False, "avisos": ["el póntico no tiene marco (vestibular, mesial, oclusal): volver a colocarlo."]}
            Mq = np.asarray(q["marco"], float)
            ejeq, cq = Mq[:, 2] / np.linalg.norm(Mq[:, 2]), Vq.mean(0)
            hueco = float(np.ptp(Vq @ (Mq[:, 1] / np.linalg.norm(Mq[:, 1]))))
            Vq = adaptar_base(Vq, Fq, V, F, ejeq, cq, hueco, sep)
            base_med, base_av = base_sobre_encia(Vq, Fq, V, F, ejeq, cq, hueco, sep)
        r = disenar(V, F, a["clic"], (Vq, Fq),
                    Ala(float(al["radio_mm"]), float(al["espesor_mm"]), float(al["cemento_mm"]), str(al.get("fuente", ""))),
                    Conector(None if co.get("area_mm2") is None else float(co["area_mm2"]), str(co.get("fuente", "")),
                             alto_mm=None if co.get("alto_mm") is None else float(co["alto_mm"]),
                             ancho_mm=None if co.get("ancho_mm") is None else float(co["ancho_mm"])),
                    oclusal=None if q.get("marco") is None else np.asarray(q["marco"], float)[:, 2],
                    contornos=a.get("contornos"))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"falta {e}: el póntico es una pieza del encerado (colocala primero) y el ala "
                                             f"y el conector van con sus medidas."]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    base = f"maryland_{nombre}_{fdi}"
    with open(os.path.join(estado["salida"], base + ".stl"), "wb") as fh:
        fh.write(escribir_stl(r["V"], r["F"], base))
    with open(os.path.join(estado["salida"], base + ".drc"), "wb") as fh:
        fh.write(codificar(r["V"], r["F"], tolerancia_mm=0.01).datos)
    if base_med is not None:
        r["medidas"]["base_encia"] = base_med
    return {"aprueba": r["aprueba"] and not base_av, "avisos": r["avisos"] + base_av, "stl": base + ".stl",
            "archivo": base + ".drc", "medidas": r["medidas"],
            "procedencia": {"modulo": "Motor/maryland.py disenar" + (" + puente.adaptar_base" if base_med is not None else "")}}


@operacion("encerado", "el encerado diagnóstico: dientes de biblioteca en un clic, movidos a mano, con simetría bilateral y en cadena; medido — encerado")
def _encerado(estado, a):
    """`accion`: «colocar» (`fdi`, `punto` sobre la cara incisal u oclusal; con `simetria` pone también el contralateral
    por el espejo registrado de la arcada si no está), «esculpir» (`fdi`, `punto`, `modo` agregar/quitar/alisar,
    `radio_mm`, `fuerza_mm`; con `simetria` el mismo toque reflejado en el contralateral), «mover» (`fdi`, `traslado_mm` [vestibular, mesial, oclusal],
    `giro_grados`, `escala`; con `simetria` el contralateral con el movimiento reflejado, con `cadena` todas), «quitar»
    (`fdi`) y «medir» (y escribe los STL). Las piezas viven en el Motor; la vista recibe un solo Draco con todas."""
    import encerado as enc
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    e = estado.setdefault("encerados", {}).setdefault(nombre, {"piezas": {}, "S": None, "geo": None})
    acc, avisos = a.get("accion"), []
    from colocar_corona import carpeta_forma

    def geo():
        if e["geo"] is None:
            from caso import geometria_arcada
            e["geo"] = geometria_arcada(V, F)
        return e["geo"]

    def espejo():
        if e["S"] is None:
            if not geo()["completa"]:
                raise ValueError("la simetría bilateral necesita la arcada completa: con un cuadrante no hay de dónde "
                                 "sacar el plano. Apagala y colocá cada pieza a mano.")
            from caso import espejo_de_arcada
            e["S"] = espejo_de_arcada(V, F, geo())
            if e.get("linea_media") is not None:
                e["S"] = enc.espejo_por_punto(e["S"], e["linea_media"])
        return e["S"]

    try:
        fdi = int(a["fdi"]) if a.get("fdi") is not None else None
        if acc == "colocar":
            import trimesh
            p = np.asarray(a["punto"], float)
            _, _, tri = mas_cercano(trimesh.Trimesh(V, F, process=False), [p])
            n = trimesh.Trimesh(V, F, process=False).face_normals[tri[0]]
            # la forma es del encerado entero: la primera pieza la fija y las demás la siguen (guardar y abrir la necesitan)
            if a.get("forma") is not None and e["piezas"] and a.get("forma") != e.get("forma"):
                return {"aprueba": False, "avisos": [f"el encerado ya tiene piezas de la forma «{e.get('forma') or 'de siempre'}»: "
                                                     f"para cambiarla, quitalas primero (cada pieza guarda su diente de biblioteca)."]}
            if not e["piezas"]:
                e["forma"] = a.get("forma")
            e["piezas"][fdi] = enc.colocar(fdi, p, n, geo(), carpeta_forma(e.get("forma")))
            # una pieza que no asoma en ningún punto quedó entera adentro: el clic cayó en el paladar o la encía
            if enc.medir({fdi: e["piezas"][fdi]}, V, F)["piezas"][fdi]["agrega_max_mm"] <= 0:
                avisos.append(f"la {fdi} quedó entera adentro del escaneo (no asoma en ningún punto): el clic cayó en el "
                              f"paladar o en la encía, no en el borde del diente. Quitala y volvé a marcar sobre el "
                              f"borde incisal o la cúspide.")
            c = enc.contralateral(fdi)
            if a.get("simetria") and c is not None and c not in e["piezas"]:
                e["piezas"][c] = enc.espejar(e["piezas"][fdi], espejo(), fdi)
        elif acc == "mover":
            if fdi not in e["piezas"]:
                return {"aprueba": False, "avisos": [f"la pieza {fdi} no está en el encerado."]}
            pz = e["piezas"][fdi]
            A = enc.movimiento(pz["marco"], pz["V"].mean(0), a.get("traslado_mm", (0, 0, 0)),
                               float(a.get("giro_grados", 0.0)), float(a.get("escala", 1.0)))
            cad = bool(a.get("cadena"))
            if cad:
                # en cadena se gira y se escala alrededor del centro del grupo, no de cada pieza
                todo = np.vstack([q["V"] for q in e["piezas"].values()])
                A = enc.movimiento(pz["marco"], todo.mean(0), a.get("traslado_mm", (0, 0, 0)),
                                   float(a.get("giro_grados", 0.0)), float(a.get("escala", 1.0)))
            enc.mover(e["piezas"], fdi, A, S=espejo() if a.get("simetria") and not cad else None, cadena=cad)
        elif acc == "esculpir":
            if fdi not in e["piezas"]:
                return {"aprueba": False, "avisos": [f"la pieza {fdi} no está en el encerado."]}
            p = np.asarray(a["punto"], float)
            args = (str(a["modo"]), float(a["radio_mm"]), float(a["fuerza_mm"]))
            n = enc.esculpir(e["piezas"][fdi], fdi, p, *args)
            if n == 0:
                avisos.append(f"el toque no alcanzó a la {fdi}: está a más del radio de la pieza.")
            c = enc.contralateral(fdi)
            # el contralateral recibe el mismo toque en el punto reflejado: si era el espejo, sigue siéndolo
            if a.get("simetria") and c in e["piezas"] and n:
                S = espejo()
                enc.esculpir(e["piezas"][c], c, S[:3, :3] @ p + S[:3, 3], *args)
        elif acc == "quitar":
            e["piezas"].pop(fdi, None)
        elif acc == "linea_media":
            # la línea media dentaria: el espejo pasa por ahí y las piezas espejadas se rehacen con él
            e["linea_media"] = np.asarray(a["punto"], float)
            e["S"] = None
            S = espejo()
            for f, q in list(e["piezas"].items()):
                de = q.get("procedencia", {}).get("de")
                if str(q.get("origen", "")).startswith("espejo") and de in e["piezas"]:
                    e["piezas"][f] = enc.espejar(e["piezas"][de], S, de)
        elif acc == "guardar":
            if not e["piezas"]:
                return {"aprueba": False, "avisos": ["no hay piezas que guardar."]}
            ref = estado.get("rutas", {}).get(nombre)
            if ref is None:
                return {"aprueba": False, "avisos": [f"«{nombre}» no vino de un archivo: no hay a qué atar el encerado."]}
            doc = enc.documento(e["piezas"], {"ruta": ref["ruta"], "sha256": ref["sha256"]},
                                carpeta_forma(e.get("forma")), linea_media=e.get("linea_media"))
            doc["forma"] = e.get("forma")
            ruta = os.path.expanduser(a.get("ruta") or os.path.join(os.path.dirname(ref["ruta"]), "encerado_dentalcore.json"))
            with open(ruta, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, ensure_ascii=False, indent=1)
            avisos.append(f"encerado guardado en {os.path.abspath(ruta)} ({len(doc['piezas'])} piezas).")
        elif acc == "abrir":
            with open(os.path.expanduser(a["ruta"]), encoding="utf-8") as fh:
                doc = json.load(fh)
            ref = estado.get("rutas", {}).get(nombre, {})
            if doc.get("arcada", {}).get("sha256") != ref.get("sha256"):
                return {"aprueba": False, "avisos": [
                    f"el encerado se hizo sobre otra arcada (otro archivo o el mismo cambiado): «{nombre}» no es "
                    f"{doc.get('arcada', {}).get('ruta')}. Las piezas se apoyan en esa superficie; no se abren sobre otra."]}
            e["piezas"] = enc.restaurar(doc, carpeta_forma(doc.get("forma")))
            e["forma"] = doc.get("forma")
            e["linea_media"] = None if doc.get("linea_media") is None else np.asarray(doc["linea_media"], float)
            e["S"] = None
        elif acc != "medir":
            return {"aprueba": False, "avisos": [f"acción «{acc}» desconocida: colocar, mover, esculpir, quitar, linea_media, medir, guardar o abrir."]}
    except (KeyError, TypeError) as x:
        return {"aprueba": False, "avisos": [f"faltan datos del encerado: {x}"]}
    except (ValueError, FileNotFoundError) as x:
        return {"aprueba": False, "avisos": [str(x)]}

    piezas = e["piezas"]
    out = {"aprueba": True, "avisos": avisos, "archivo": None,
           "piezas": [{"fdi": f, "origen": q["origen"], "centro": q["V"].mean(0).tolist(),
                       "marco": q["marco"].T.tolist()} for f, q in sorted(piezas.items())],
           "forma": e.get("forma"),
           "procedencia": {"modulo": "Motor/encerado.py", "biblioteca": "Motor/colocar_corona.BIBLIOTECA",
                           "forma": e.get("forma") or "la de siempre"}}
    if not piezas:
        return out
    Vt = np.vstack([q["V"] for q in piezas.values()])
    off = np.cumsum([0] + [len(q["V"]) for q in piezas.values()])[:-1]
    Ft = np.vstack([np.asarray(q["F"]) + o for q, o in zip(piezas.values(), off)])
    # un nombre por versión: la vista recarga la pieza cuando cambia la URL
    e["version"] = e.get("version", 0) + 1
    destino = os.path.join(estado["salida"], f"encerado_{nombre}_{e['version']}.drc")
    with open(destino, "wb") as fh:
        fh.write(codificar(Vt, Ft, tolerancia_mm=0.01).datos)
    out["archivo"] = os.path.basename(destino)
    if acc == "medir":
        ant = a.get("antagonista")
        m = enc.medir(piezas, V, F, antagonista=tuple(np.asarray(x) for x in estado["mallas"][ant])
                      if ant in estado["mallas"] else None)
        out["medidas"] = m["piezas"]
        out["contactos"] = m["contactos"]
        out["avisos"] += m["avisos"]
        out["aprueba"] = not m["avisos"]
        out["stl"] = {}
        for f, q in piezas.items():
            nom = f"encerado_{nombre}_{f}.stl"
            with open(os.path.join(estado["salida"], nom), "wb") as fh:
                fh.write(escribir_stl(q["V"], q["F"], f"encerado_{f}"))
            out["stl"][f] = nom
        nom = f"encerado_{nombre}_todas.stl"
        with open(os.path.join(estado["salida"], nom), "wb") as fh:
            fh.write(escribir_stl(Vt, Ft, "encerado"))
        out["stl"]["todas"] = nom
        out["avisos"].append("las piezas van sueltas (una malla cerrada por diente), sin unir al modelo: para "
                             "imprimir el modelo con el encerado hay que unirlas en el programa de la impresora.")
    return out


@operacion("anclaje", "el anclaje extracoronal de bola pegado a la corona sólida, en su cara mesial o distal; medido — anclaje.disenar")
def _anclaje(estado, a):
    """Sobre el sólido que midió `medir_solido` (`malla`): `lado` «mesial» o «distal» (por el marco de la corona: su eje
    mesial, perpendicular al de inserción), `altura_sobre_margen_mm` (el centro de la bola, medido desde el punto más
    bajo del margen por el eje de inserción) y `cotas` (las de `anclaje.CotasAnclaje`, con fuente). O, en lugar de lado y
    altura, `punto`: un clic sobre la cara de la corona; el anclaje sale de ahí hacia afuera (la normal de la cara, sin la
    parte del eje de inserción) y se dice si quedó del lado mesial o distal. Mide contra la
    arcada (el reborde) y, si viene, el `antagonista`. Escribe `anclaje_<malla>.stl` y `.drc`, y deja la corona con el
    anclaje como el sólido para enviar; si se vuelve a poner, se arma sobre la corona sin anclaje."""
    import trimesh
    from anclaje import CotasAnclaje, disenar
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    sol = estado.get("solidos", {}).get(nombre)
    if sol is None:
        return {"aprueba": False, "avisos": ["todavía no hay corona sólida medida: el anclaje va sobre la del paso «Sólido»."]}
    mc = estado.get("marcos_corona", {}).get(nombre)
    if mc is None or mc.get("mesial") is None:
        return {"aprueba": False, "avisos": ["la corona no tiene su eje mesial (sin vecinos en la arcada no se sabe dónde es "
                                             "mesial): no se puede elegir el lado."]}
    previo = estado.setdefault("anclajes", {}).get(nombre)
    Vc, Fc = previo["base"] if previo and previo["resultado"] is sol else sol
    lado = a.get("lado")
    if a.get("punto") is None and lado not in ("mesial", "distal"):
        return {"aprueba": False, "avisos": ["`lado`: «mesial» o «distal» (o un `punto` marcado sobre la corona)."]}
    try:
        cot = CotasAnclaje(**{k: (a.get("cotas") or {}).get(k) for k in ("diametro_bola_mm", "diametro_cuello_mm",
                                                                         "largo_cuello_mm", "separacion_reborde_mm", "fuente")})
        # el marco es local: mundo = local · Rᵀ + c (como en `oclusion`); Z local = el eje de inserción
        R = np.asarray(mc["R"], float)
        e = R[:, 2] / np.linalg.norm(R[:, 2])
        mes = np.asarray(mc["mesial"], float) @ R.T
        corona = trimesh.Trimesh(np.asarray(Vc, float), np.asarray(Fc), process=False)
        M = np.asarray(mc["margen"], float) @ R.T + np.asarray(mc["c"], float)
        base = M[np.argmin(M @ e)]
        if a.get("punto") is not None:
            # EL PUNTO MARCADO: sale hacia afuera por la normal de la cara (sin la parte del eje de inserción: la removible
            # entra por ahí); una cara que mira hacia oclusal o gingival no tiene hacia dónde sacarlo de costado
            from distancia import mas_cercano
            q, dq, t = mas_cercano(corona, np.asarray(a["punto"], float).reshape(1, 3))
            if dq[0] > 0.5:
                raise ValueError(f"el punto está a {dq[0]:.2f} mm de la corona: se marca sobre su cara.")
            nrm = corona.face_normals[int(t[0])]
            d = nrm - (nrm @ e) * e
            if np.linalg.norm(d) < 0.5:
                raise ValueError("ahí la cara mira hacia oclusal o hacia la encía (más de 60° del costado): el anclaje sale "
                                 "de costado, se marca en una cara proximal o axial.")
            d = d / np.linalg.norm(d)
            lado = "mesial" if d @ mes > 0 else "distal"
            punto = q[0]
            h = float((punto - base) @ e)
            if not h > 0:
                raise ValueError("el punto marcado está por debajo del margen.")
        else:
            d = mes * (1 if lado == "mesial" else -1)
            d = d - (d @ e) * e
            d = d / np.linalg.norm(d)
            h = float(a["altura_sobre_margen_mm"])
            if not h > 0:
                raise ValueError("la altura del centro de la bola sobre el margen tiene que ser mayor que cero.")
            centro = np.asarray(Vc, float).mean(0)
            o = centro + ((base @ e + h) - centro @ e) * e
            hits, _, _ = corona.ray.intersects_location([o], [d])
            if not len(hits):
                raise ValueError(f"a {h:g} mm sobre el margen la corona no tiene cara {lado}: bajar la altura.")
            punto = hits[np.argmax((hits - o) @ d)]
        ant = a.get("antagonista")
        r = disenar(Vc, Fc, punto, d, e, cot, reborde=estado["mallas"].get(nombre),
                    antagonista=estado["mallas"].get(ant) if ant else None)
    except (TypeError, KeyError) as ex:
        return {"aprueba": False, "avisos": [f"faltan datos del anclaje (lado, altura y cotas): {ex}"]}
    except ValueError as ex:
        return {"aprueba": False, "avisos": [str(ex)]}
    V, F = r.pop("vertices"), r.pop("caras")
    estado["anclajes"][nombre] = {"base": (Vc, Fc), "resultado": (V, F)}
    estado["solidos"][nombre] = estado["anclajes"][nombre]["resultado"]
    with open(os.path.join(estado["salida"], f"anclaje_{nombre}.stl"), "wb") as fh:
        fh.write(escribir_stl(V, F, f"anclaje_{nombre}"))
    with open(os.path.join(estado["salida"], f"anclaje_{nombre}.drc"), "wb") as fh:
        fh.write(codificar(V, F, tolerancia_mm=0.01).datos)
    r.update({"archivo": f"anclaje_{nombre}.drc", "stl": f"anclaje_{nombre}.stl", "lado": lado,
              "altura_sobre_margen_mm": round(h, 3), "direccion": [float(x) for x in d],
              "procedencia": {"modulo": "Motor/anclaje.py · disenar", "union": "manifold3d (Apache-2.0)"}})
    return r


@operacion("protesis_propuesta", "prótesis total: eje del reborde, cresta y borde de la base PROPUESTOS, para confirmar — protesis_total.borde_propuesto")
def _protesis_propuesta(estado, a):
    """Sobre la arcada desdentada `malla`: el eje (la normal de su plano, hacia donde miran las caras del escaneo; o el
    `eje` que se mande), la cresta del reborde y el borde de la base: `vestibular_mm` por fuera de la cresta y, en la
    `arcada` «inferior», `lingual_mm` por dentro; en la superior cierra detrás, cruzando el paladar. `cresta_marcada`:
    los puntos marcados sobre la cresta (de un extremo al otro), si la automática no la encuentra."""
    import protesis_total as pt

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        eje = np.asarray(a["eje"], float) if a.get("eje") is not None else pt.eje_del_reborde(V, F)
        eje = eje / np.linalg.norm(eje)
        cm = a.get("cresta_marcada") or None                  # la cresta marcada a mano, si la automática no la encuentra
        bp = pt.borde_propuesto(V, F, eje, a.get("arcada"), float(a.get("vestibular_mm", 6.0)),
                                None if a.get("lingual_mm") is None else float(a["lingual_mm"]), cresta_marcada=cm)
        cr = pt.cresta(V, F, eje, cm)
    except (ValueError, KeyError) as e:
        return {"aprueba": False, "avisos": [str(e)]}
    return {"aprueba": True, "avisos": ["es una PROPUESTA: el eje y el borde se confirman o se corrigen antes de armar la "
                                        "base (el borde de verdad es el fondo del vestíbulo y, arriba, el post-dam)."],
            "eje": eje, "borde": bp["borde"], "largo_mm": bp["largo_mm"], "cresta": cr["puntos"][::10],
            "linea_media": {k: v.tolist() for k, v in cr["linea_media"].items()},
            "procedencia": {"modulo": "Motor/protesis_total.py eje_del_reborde · cresta · borde_propuesto"}}


@operacion("protesis_montaje", "prótesis total: los dientes de biblioteca sobre la cresta, en contacto, con las puntas en el plano oclusal — protesis_total.montar")
def _protesis_montaje(estado, a):
    """`malla` (la arcada desdentada), `arcada` «superior»|«inferior», `eje` (el confirmado), `cotas` {altura_anterior_mm,
    altura_posterior_mm, adelante_anterior_mm, fuente, opcional contacto_antagonista_mm}, `piezas` (por lado, 1…7) y
    `forma` (de la biblioteca); `antagonista` opcional: la otra malla, ya montada (los dientes van contra los suyos). Las piezas
    quedan como el ENCERADO de esa arcada: se ajustan con sus herramientas (mover, esculpir, guardar)."""
    import protesis_total as pt
    from colocar_corona import carpeta_forma

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        eje = np.asarray(a["eje"], float) if a.get("eje") is not None else pt.eje_del_reborde(V, F)
        eje = eje / np.linalg.norm(eje)
        c = a["cotas"]
        cotas = pt.CotasMontaje(float(c["altura_anterior_mm"]), float(c["altura_posterior_mm"]),
                                float(c["adelante_anterior_mm"]), str(c.get("fuente", "")),
                                None if c.get("radio_compensacion_mm") in (None, "") else float(c["radio_compensacion_mm"]),
                                None if c.get("contacto_antagonista_mm") in (None, "") else float(c["contacto_antagonista_mm"]))
        antag = None
        if a.get("antagonista"):
            # los dientes YA MONTADOS de la otra arcada (su encerado), en el marco de los escaneos cargados en relación
            otra = a["antagonista"]
            pz = (estado.get("encerados", {}).get(otra) or {}).get("piezas") or {}
            if not pz:
                return {"aprueba": False, "avisos": [f"la otra arcada («{otra}») no tiene dientes montados: montala primero."]}
            if (estado.get("protesis", {}).get(otra) or {}).get("arcada") == a.get("arcada"):
                return {"aprueba": False, "avisos": ["los dientes de enfrente son de la misma arcada: van los de la otra."]}
            Va_ = [np.asarray(q["V"], float) for q in pz.values()]
            of_ = np.cumsum([0] + [len(x) for x in Va_])[:-1]
            antag = (np.vstack(Va_), np.vstack([np.asarray(q["F"]) + o for q, o in zip(pz.values(), of_)]))
        r = pt.montar(V, F, eje, a.get("arcada"), cotas, piezas=a.get("piezas") or pt.PIEZAS_POR_LADO,
                      biblioteca=carpeta_forma(a.get("forma")), cresta_marcada=a.get("cresta_marcada") or None,
                      antagonista=antag)
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"faltan datos del montaje (arcada y cotas): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    antes = (estado.setdefault("encerados", {}).get(nombre) or {}).get("version", 0)
    estado["encerados"][nombre] = {"piezas": r["piezas"], "S": None, "geo": None, "forma": a.get("forma"),
                                   "version": antes}
    estado.setdefault("protesis", {})[nombre] = {"arcada": a.get("arcada"), "eje": eje,
                                                  "plano_normal": np.asarray(r["plano"]["normal"]),
                                                  "plano_punto": np.asarray(r["plano"]["punto"]),
                                                  "cresta_marcada": a.get("cresta_marcada") or None}
    nom = _encerado_a_vista(estado, nombre)
    return {"aprueba": not r["avisos"], "avisos": r["avisos"], "archivo": nom, "plano": r["plano"], "esfera": r["esfera"],
            "piezas": [{"fdi": f, **m} for f, m in sorted(r["medido"].items())], "vecinas": r["vecinas"],
            "procedencia": {"modulo": "Motor/protesis_total.py montar", "fuente": cotas.fuente}}


def _encerado_a_vista(estado, nombre):
    """Las piezas del encerado de `nombre` en un solo Draco nuevo (otra versión: la vista no se queda con la vieja)."""
    from exportar_draco import codificar
    e = estado["encerados"][nombre]
    e["version"] = e.get("version", 0) + 1
    P = e["piezas"]
    Vt = np.vstack([q["V"] for q in P.values()])
    off = np.cumsum([0] + [len(q["V"]) for q in P.values()])[:-1]
    Ft = np.vstack([np.asarray(q["F"]) + o for q, o in zip(P.values(), off)])
    nom = f"encerado_{nombre}_{e['version']}.drc"
    with open(os.path.join(estado["salida"], nom), "wb") as fh:
        fh.write(codificar(Vt, Ft, tolerancia_mm=0.01).datos)
    return nom


def _par_de_protesis(estado, a):
    """Las dos arcadas de la prótesis (`inferior`, `superior`: nombres de malla), la inferior ya montada (de ella sale el
    plano). Devuelve (inferior, superior, plano normal hacia arriba, punto del plano) o un aviso."""
    inf, sup = a.get("inferior"), a.get("superior")
    pr = estado.get("protesis", {})
    if inf not in estado["mallas"] or sup not in estado["mallas"]:
        return "faltan las dos arcadas cargadas (`inferior` y `superior`)."
    if (pr.get(inf) or {}).get("arcada") != "inferior" or "plano_punto" not in pr[inf]:
        return f"«{inf}» no tiene montaje de inferior: el plano oclusal sale de ahí. Montá los dientes de abajo primero."
    n = np.asarray(pr[inf]["plano_normal"], float)
    P0 = np.asarray(pr[inf]["plano_punto"], float)
    Vi = np.asarray(estado["mallas"][inf][0], float)
    if np.median((P0 - Vi) @ n) < 0:                       # hacia arriba = del reborde de abajo hacia el plano
        n = -n
    return inf, sup, n, P0


def _carpeta_juegos(estado):
    return os.path.join(estado["salida"], "juegos")


@operacion("protesis_juegos", "prótesis total: los juegos posteriores guardados (arriba y abajo engranados) — protesis_total.leer_juego")
def _protesis_juegos(estado, a):
    """Los juegos de `<salida>/juegos`, con su autor y qué dientes tiene cada lado."""
    import protesis_total as pt
    c = _carpeta_juegos(estado)
    out = []
    for f in sorted(os.listdir(c)) if os.path.isdir(c) else []:
        if f.endswith(".juego.npz"):
            j = pt.leer_juego(os.path.join(c, f))
            out.append({"nombre": j["nombre"], "autor": j["autor"], "archivo": f,
                        "dientes": {l: sorted(d) for l, d in j["lados"].items()}})
    return {"aprueba": True, "avisos": [], "juegos": out}


@operacion("protesis_juego_guardar", "prótesis total: los posteriores de los dos encerados, engranados, como juego — protesis_total.juego_desde_piezas")
def _protesis_juego_guardar(estado, a):
    """`inferior`, `superior` (con sus encerados: del 4 al 6, el 7 opcional, en los cuatro cuadrantes), `nombre` y `autor`
    (quién lo engranó y con qué criterio). Se guarda en `<salida>/juegos`."""
    import protesis_total as pt
    par = _par_de_protesis(estado, a)
    if isinstance(par, str):
        return {"aprueba": False, "avisos": [par]}
    inf, sup, n, P0 = par
    enc = estado.get("encerados", {})
    try:
        j = pt.juego_desde_piezas((enc.get(sup) or {}).get("piezas") or {}, (enc.get(inf) or {}).get("piezas") or {},
                                  n, P0, a.get("nombre") or "", a.get("autor") or "",
                                  formas=((enc.get(sup) or {}).get("forma"), (enc.get(inf) or {}).get("forma")))
        ruta = pt.guardar_juego(j, _carpeta_juegos(estado))
    except ValueError as x:
        return {"aprueba": False, "avisos": [str(x)]}
    return {"aprueba": True, "avisos": [], "archivo": os.path.basename(ruta),
            "dientes": {l: sorted(d) for l, d in j["lados"].items()},
            "procedencia": {"modulo": "Motor/protesis_total.py juego_desde_piezas", "autor": j["autor"]}}


@operacion("protesis_juego_montar", "prótesis total: el juego posterior en bloque por lado, donde lo pone la estática del inferior — protesis_total.montar_juego")
def _protesis_juego_montar(estado, a):
    """`inferior`, `superior`, `juego` (el archivo de `protesis_juegos`) y `clics` {derecho|izquierdo: {premolar,
    retromolar, borde_retromolar}} sobre el reborde de abajo. Los posteriores de esos lados se reemplazan en los dos
    encerados; los anteriores quedan (se mide el paso del 3 al 4)."""
    import protesis_total as pt
    from colocar_corona import carpeta_forma
    par = _par_de_protesis(estado, a)
    if isinstance(par, str):
        return {"aprueba": False, "avisos": [par]}
    inf, sup, n, P0 = par
    ruta = os.path.join(_carpeta_juegos(estado), os.path.basename(str(a.get("juego") or "")))
    if not os.path.isfile(ruta):
        return {"aprueba": False, "avisos": [f"no está el juego «{a.get('juego')}»: los guardados salen de `protesis_juegos`."]}
    if not a.get("clics"):
        return {"aprueba": False, "avisos": ["faltan los clics de cada lado: el 4, el centro del cojinete retromolar y su "
                                             "borde mesial."]}
    pr = estado["protesis"][inf]
    Vi, Fi = (np.asarray(x) for x in estado["mallas"][inf])
    enc = estado.setdefault("encerados", {})
    for m in (inf, sup):
        enc.setdefault(m, {"piezas": {}, "S": None, "geo": None, "version": 0})
    try:
        j = pt.leer_juego(ruta)
        cr = pt.cresta_a_la_malla(pt.cresta(Vi, Fi, pr["eje"], marcada=pr.get("cresta_marcada"))["puntos"], Vi, n)
        ant = {f: q for m in (inf, sup) for f, q in enc[m]["piezas"].items() if f % 10 == 3}
        clics = {l: {k: np.asarray(v, float) for k, v in c.items()} for l, c in a["clics"].items()}
        r = pt.montar_juego(j, cr, n, P0, clics, anteriores=ant)
    except KeyError as x:
        return {"aprueba": False, "avisos": [f"faltan datos del juego: {x}"]}
    except ValueError as x:
        return {"aprueba": False, "avisos": [str(x)]}
    formas = j.get("formas") or {}
    for lado in clics:
        qs, qi = pt.LADOS_JUEGO[lado]
        for m, q, arc in ((sup, qs, "superior"), (inf, qi, "inferior")):
            for p in pt.POSTERIORES:
                enc[m]["piezas"].pop(10 * q + p, None)
                if 10 * q + p in r["piezas"]:
                    enc[m]["piezas"][10 * q + p] = {**r["piezas"][10 * q + p],
                                                     "biblioteca": carpeta_forma(formas.get(arc))}
            enc[m]["S"] = None
    for m in (inf, sup):
        pr_m = estado["protesis"].setdefault(m, {"arcada": "superior" if m == sup else "inferior"})
        pr_m["juego"] = {"nombre": j["nombre"], "autor": j["autor"], "lados": sorted(clics), "estatica": r["estatica"]}
    return {"aprueba": not r["avisos"], "avisos": r["avisos"],
            "archivos": {"inferior": _encerado_a_vista(estado, inf), "superior": _encerado_a_vista(estado, sup)},
            "estatica": r["estatica"], "pasos_3_4": r["pasos_3_4"],
            "procedencia": {"modulo": "Motor/protesis_total.py montar_juego", "juego": j["nombre"], "autor": j["autor"],
                            "fuente": pt.FUENTE_ESTATICA}}


@operacion("protesis_juego_mover", "prótesis total: el bloque posterior de un lado (arriba y abajo juntos) corrido o girado — protesis_total.mover_bloque")
def _protesis_juego_mover(estado, a):
    """`inferior`, `superior`, `lado` (derecho|izquierdo), `mesial_mm`, `vestibular_mm` y `giro_grados` (sobre la normal
    del plano, por el centro del 6 de abajo). Los de arriba y los de abajo se mueven juntos: el engranaje no cambia."""
    import protesis_total as pt
    par = _par_de_protesis(estado, a)
    if isinstance(par, str):
        return {"aprueba": False, "avisos": [par]}
    inf, sup, n, _ = par
    lado = a.get("lado")
    if lado not in pt.LADOS_JUEGO:
        return {"aprueba": False, "avisos": ["el lado es «derecho» o «izquierdo»."]}
    qs, qi = pt.LADOS_JUEGO[lado]
    enc = estado.get("encerados", {})
    pi, ps = (enc.get(inf) or {}).get("piezas") or {}, (enc.get(sup) or {}).get("piezas") or {}
    if 10 * qi + 6 not in pi or 10 * qi + 4 not in pi:
        return {"aprueba": False, "avisos": [f"el lado {lado} no tiene el bloque posterior montado (falta el "
                                             f"{10 * qi + 6} o el {10 * qi + 4})."]}
    llaves = [(pi, 10 * qi + p) for p in pt.POSTERIORES if 10 * qi + p in pi] + \
             [(ps, 10 * qs + p) for p in pt.POSTERIORES if 10 * qs + p in ps]
    c6, c4 = pi[10 * qi + 6]["V"].mean(0), pi[10 * qi + 4]["V"].mean(0)
    # vestibular: del centro del reborde de abajo hacia afuera, en el plano
    hacia = c6 - np.asarray(estado["mallas"][inf][0], float).mean(0)
    try:
        nuevas = pt.mover_bloque([d[f] for d, f in llaves], centro=c6, arriba=n, mesial=c4 - c6,
                                 mesial_mm=float(a.get("mesial_mm") or 0), vestibular_mm=float(a.get("vestibular_mm") or 0),
                                 giro_grados=float(a.get("giro_grados") or 0), vestibular=hacia)
    except (TypeError, ValueError) as x:
        return {"aprueba": False, "avisos": [f"el movimiento no se entiende: {x}"]}
    for (d, f), q in zip(llaves, nuevas):
        d[f] = q
    return {"aprueba": True, "avisos": [],
            "archivos": {"inferior": _encerado_a_vista(estado, inf), "superior": _encerado_a_vista(estado, sup)},
            "procedencia": {"modulo": "Motor/protesis_total.py mover_bloque"}}


@operacion("protesis_base", "prótesis total: la base con la encía debajo de los dientes del encerado, con sus alvéolos — protesis_total.disenar_base")
def _protesis_base(estado, a):
    """`malla`, `eje`, `borde` (el confirmado), `cotas` {espesor_mm, espesor_minimo_mm, alivio_mm, encia_cervical_mm,
    papila_mm? (el festoneado), fuente}, `paso_mm` (0,3), opcional `post_dam` {linea: puntos, profundidad_mm, ancho_mm, fuente} (superior) y `alivios`
    [{contorno: puntos, alivio_mm, rampa_mm, fuente}]. Los dientes son los del encerado de esa arcada (el montaje, con lo que se haya ajustado).
    Escribe la base con los alvéolos, los dientes juntos y la prótesis entera (base + dientes) en STL."""
    import protesis_total as pt
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    piezas = (estado.get("encerados", {}).get(nombre) or {}).get("piezas") or {}
    if not piezas:
        return {"aprueba": False, "avisos": ["no hay dientes montados en esta arcada: primero «Montar los dientes»."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        eje = np.asarray(a["eje"], float)
        eje = eje / np.linalg.norm(eje)
        c = a["cotas"]
        cotas = pt.CotasBase(float(c["espesor_mm"]), float(c["espesor_minimo_mm"]), float(c["alivio_mm"]),
                             float(c["encia_cervical_mm"]), str(c.get("fuente", "")),
                             papila_mm=float(c.get("papila_mm") or 0.0), eminencia_mm=float(c.get("eminencia_mm") or 0.0),
                             depresion_mm=float(c.get("depresion_mm") or 0.0))
        normal = (estado.get("protesis", {}).get(nombre) or {}).get("plano_normal")
        pd = a.get("post_dam")
        if pd:
            pd = {"linea": np.asarray(pd["linea"], float),
                  "cotas": pt.CotasPostDam(float(pd["profundidad_mm"]), float(pd["ancho_mm"]), str(pd.get("fuente", "")))}
        al = [{"contorno": np.asarray(z["contorno"], float),
               "cotas": pt.CotasAlivio(float(z["alivio_mm"]), float(z["rampa_mm"]), str(z.get("fuente", "")))}
              for z in a.get("alivios") or []]
        r = pt.disenar_base(V, F, eje, np.asarray(a["borde"], float), cotas, piezas,
                            eje if normal is None else normal, paso_mm=float(a.get("paso_mm", 0.3)), post_dam=pd or None,
                            alivios=al)
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"faltan datos de la base (eje, borde y cotas): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    if "vertices" not in r:
        return {"aprueba": False, "avisos": r["avisos"]}
    Vt = np.vstack([q["V"] for q in piezas.values()])
    off = np.cumsum([0] + [len(q["V"]) for q in piezas.values()])[:-1]
    Ft = np.vstack([np.asarray(q["F"]) + o for q, o in zip(piezas.values(), off)])
    toda = (pt._solido(r["vertices"], r["caras"], "la base") + pt._solido(Vt, Ft, "los dientes")).to_mesh()
    Vtoda, Ftoda = np.asarray(toda.vert_properties)[:, :3], np.asarray(toda.tri_verts)
    archivos = {}
    for clave, (Vx, Fx) in {"base": (r["vertices"], r["caras"]), "dientes": (Vt, Ft), "entera": (Vtoda, Ftoda)}.items():
        nom = f"protesis_{clave}_{nombre}"
        with open(os.path.join(estado["salida"], nom + ".stl"), "wb") as fh:
            fh.write(escribir_stl(Vx, Fx, nom))
        archivos[clave] = nom + ".stl"
    with open(os.path.join(estado["salida"], f"protesis_base_{nombre}.drc"), "wb") as fh:
        fh.write(codificar(r["vertices"], r["caras"], tolerancia_mm=0.01).datos)
    return {"aprueba": r["aprueba"], "avisos": r["avisos"], "archivo": f"protesis_base_{nombre}.drc", "stl": archivos,
            "estanca": r["estanca"], "volumen_mm3": r["volumen_mm3"], "espesor": r["espesor"],
            "piezas": [{"fdi": f, **m} for f, m in sorted(r["medido"].items())], "post_dam": r["post_dam"],
            "alivios": r["alivios"], "papilas": r["papilas"], "depresiones": r["depresiones"],
            "procedencia": {"modulo": "Motor/protesis_total.py disenar_base (ferula.disenar con la encía por fuera)",
                            "fuente": cotas.fuente}}


@operacion("esqueletico_paralelizar", "esquelético: la vía de inserción y, en un pilar, su ecuador y la línea de socavado — esqueletico.Paralelizado")
def _esqueletico_paralelizar(estado, a):
    """`malla`, `eje` (opcional: si falta se propone la perpendicular al plano de la arcada), `centro` (un punto en la
    cara de arriba del pilar; sin él sólo se propone el eje), `profundidad_mm` (la línea de socavado; 0 = sólo el ecuador)."""
    import esqueletico as eq
    import protesis_total as pt

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    eje = a.get("eje")
    eje = pt.eje_del_reborde(V, F) if eje is None else np.asarray(eje, float) / np.linalg.norm(eje)
    if a.get("centro") is None:
        return {"eje": [float(x) for x in eje], "ecuador": [], "socavado": []}
    try:
        par = eq.Paralelizado(V, F, eje, np.asarray(a["centro"], float))
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    d = float(a.get("profundidad_mm") or 0)
    ecu, soc = par.linea(0.0), (par.linea(d) if d > 0 else np.zeros((0, 3)))
    cerrar = lambda L: (np.vstack([L, L[:1]]) if len(L) > 2 else L).round(4).tolist()  # noqa: E731
    return {"eje": [float(x) for x in eje], "ecuador": cerrar(ecu), "socavado": cerrar(soc)}


@operacion("esqueletico_armazon", "esquelético: brazos, apoyos, conectores y malla en una pieza — esqueletico.armazon")
def _esqueletico_armazon(estado, a):
    """`malla`, `eje`, `pilares` [{centro, apoyo, retentivo, reciproco?, tipo?, origen?}] (puntos sobre el escaneo;
    `tipo`: «circunferencial» (por defecto), «anular» (la vuelta larga) o «barra» (la barra en I, que entra desde
    `origen`, un punto sobre la encía), `placa` (opcional: un punto arriba de la cara proximal, la placa del RPI, con
    `placa_cotas` {ancho_mm, alto_mm, espesor_mm, fuente}), `brazo` {profundidad_socavado_mm, ancho_base_mm, ancho_punta_mm, espesor_base_mm,
    fuente}, `barra` {profundidad_socavado_mm, ancho_mm, espesor_mm, contacto_mm, alivio_mm, fuente} (si hay barras), `apoyo` {largo_mm, ancho_mm,
    espesor_mm, fuente}, `conector` {espesor_mm, espesor_minimo_mm, ancho_menor_mm, fuente}, `conector_borde` (puntos),
    `sillas` [{borde}], `silla` {alivio_mm, espesor_mm, agujero_mm, barra_mm, fuente}, `paso_mm` (0,2). Escribe el
    esquelético en STL y Draco."""
    import esqueletico as eq
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        eje = np.asarray(a["eje"], float)
        eje = eje / np.linalg.norm(eje)
        ap, c = a["apoyo"], a["conector"]
        tipos = [p.get("tipo") or "circunferencial" for p in a["pilares"]]
        if any(t not in ("circunferencial", "anular", "barra") for t in tipos):
            return {"aprueba": False, "avisos": [f"tipo de retenedor desconocido: {tipos}"]}
        cb = cbar = None
        if any(t != "barra" for t in tipos) or any(p.get("reciproco") is not None for p in a["pilares"]):
            b = a["brazo"]
            cb = eq.CotasBrazo(float(b["profundidad_socavado_mm"]), float(b["ancho_base_mm"]), float(b["ancho_punta_mm"]),
                               float(b["espesor_base_mm"]), str(b.get("fuente", "")))
        if "barra" in tipos:
            bb = a["barra"]
            cbar = eq.CotasBarra(float(bb["profundidad_socavado_mm"]), float(bb["ancho_mm"]), float(bb["espesor_mm"]),
                                 float(bb["contacto_mm"]), float(bb["alivio_mm"]), str(bb.get("fuente", "")))
        ca = eq.CotasApoyo(float(ap["largo_mm"]), float(ap["ancho_mm"]), float(ap["espesor_mm"]), str(ap.get("fuente", "")))
        cc = eq.CotasConector(float(c["espesor_mm"]), float(c["espesor_minimo_mm"]), str(c.get("fuente", "")))
        sillas = []
        if a.get("sillas"):
            s = a["silla"]
            cs = eq.CotasSilla(float(s["alivio_mm"]), float(s["espesor_mm"]), float(s["agujero_mm"]), float(s["barra_mm"]),
                               str(s.get("fuente", "")))
            sillas = [(np.asarray(x["borde"], float), cs) for x in a["sillas"]]
        piezas, menores, medidos, avisos_p = [], [], [], []
        for i, p in enumerate(a["pilares"], 1):
            par = eq.Paralelizado(V, F, eje, np.asarray(p["centro"], float))
            sa = eq.apoyo(par, p["apoyo"], ca)
            tipo = p.get("tipo") or "circunferencial"
            if tipo == "barra":
                if p.get("origen") is None:
                    return {"aprueba": False, "avisos": [f"la barra del pilar {i} no tiene origen: un clic sobre la encía "
                                                         f"donde se une a la silla o al conector."]}
                sr = eq.barra(par, p["retentivo"], p["origen"], cbar, V, F)
            else:
                sr = eq.brazo(par, p["apoyo"], p["retentivo"], cb, retentivo=True, anular=tipo == "anular")
            piezas += [(f"el apoyo del pilar {i}", sa["vertices"], sa["caras"]),
                       (f"el retentivo del pilar {i}", sr["vertices"], sr["caras"])]
            m = {"tipo": tipo, "apoyo": sa["medido"], "retentivo": sr["medido"], "reciproco": None}
            if p.get("placa") is not None:
                pc_ = a["placa_cotas"]
                sp = eq.placa_proximal(par, p["placa"], eq.CotasPlaca(float(pc_["ancho_mm"]), float(pc_["alto_mm"]),
                                                                   float(pc_["espesor_mm"]), str(pc_.get("fuente", ""))))
                piezas.append((f"la placa proximal del pilar {i}", sp["vertices"], sp["caras"]))
                m["placa"] = sp["medido"]
                if sp["medido"]["apoya_fraccion"] == 0:
                    avisos_p.append(f"la placa proximal del pilar {i} no apoya en el diente: no hay plano guía donde va.")
                elif sp["medido"]["separada_max_mm"] > 0.05:
                    avisos_p.append(f"la placa proximal del pilar {i} apoya {sp['medido']['apoya_alto_mm']:.1f} mm y debajo "
                                    f"queda separada hasta {sp['medido']['separada_max_mm']:.2f} mm (lo bloqueado bajo el "
                                    f"ecuador): ahí falta el plano guía.".replace(".", ",", 1).replace(".", ",", 1))
            if p.get("reciproco") is not None:
                sc = eq.brazo(par, p["apoyo"], p["reciproco"], cb, retentivo=False)
                piezas.append((f"el recíproco del pilar {i}", sc["vertices"], sc["caras"]))
                m["reciproco"] = sc["medido"]
            menores.append(eq.borde_conector_menor(par, p["apoyo"], float(c["ancho_menor_mm"])))
            medidos.append(m)
        r = eq.armazon(V, F, eje, np.asarray(a["conector_borde"], float), cc, sillas, menores, piezas,
                       paso_mm=float(a.get("paso_mm", 0.2)))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"faltan datos del esquelético (eje, pilares, medidas y bordes): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    nom = f"esqueletico_{nombre}"
    with open(os.path.join(estado["salida"], nom + ".stl"), "wb") as fh:
        fh.write(escribir_stl(r["vertices"], r["caras"], nom))
    with open(os.path.join(estado["salida"], nom + ".drc"), "wb") as fh:
        fh.write(codificar(r["vertices"], r["caras"], tolerancia_mm=0.01).datos)
    sillas_m = [v for k, v in sorted(r["medido"].items(), key=lambda kv: int(kv[0][6:]) if kv[0].startswith("silla_") else 0)
                if k.startswith("silla_")]
    return {"aprueba": r["aprueba"], "avisos": r["avisos"] + avisos_p, "archivo": nom + ".drc", "stl": nom + ".stl",
            "estanca": r["estanca"], "volumen_mm3": r["volumen_mm3"], "cuerpos": r["cuerpos"], "sueltas": r["sueltas"],
            "medido": {"conector": r["medido"]["conector"], "pilares": medidos,
                       "sillas": [{"agujeros": x["agujeros"], "espesor_min_mm": x["espesor_min_mm"]} for x in sillas_m]},
            "procedencia": {"modulo": "Motor/esqueletico.py (paralelizado por cortes, brazos y apoyos exactos, cáscaras "
                                      "de ferula.disenar en planta)",
                            "fuente": {"brazo": cb.fuente if cb else None, "barra": cbar.fuente if cbar else None,
                                       "apoyo": ca.fuente, "conector": cc.fuente}}}


@operacion("cubeta_borde", "cubeta individual: la vía de salida y el borde PROPUESTOS (la huella del escaneo achicada lo declarado) — cubeta.borde_propuesto")
def _cubeta_borde(estado, a):
    """`malla`, `retiro_mm` (cuánto adentro de la huella del escaneo), `eje` (opcional: si falta se propone la
    perpendicular al plano de la arcada)."""
    import cubeta as cu
    import protesis_total as pt

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        eje = np.asarray(a["eje"], float) if a.get("eje") is not None else pt.eje_del_reborde(V, F)
        eje = eje / np.linalg.norm(eje)
        borde = cu.borde_propuesto(V, F, eje, float(a["retiro_mm"]))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"falta {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    return {"aprueba": True, "avisos": ["es una PROPUESTA: la vía de salida y el borde se confirman o se corrigen (el borde "
                                        "de verdad lo pide la técnica de impresión)."],
            "eje": [float(x) for x in eje], "borde": np.vstack([borde, borde[:1]]).round(4).tolist(),
            "procedencia": {"modulo": "Motor/cubeta.py borde_propuesto · protesis_total.eje_del_reborde"}}


@operacion("cubeta_borde_surco", "cubeta individual: el borde desde el FONDO DEL SURCO marcado sobre el escaneo, lo declarado más arriba por la pendiente — cubeta.borde_desde_el_surco")
def _cubeta_borde_surco(estado, a):
    """`malla`, `surco` (puntos sobre el escaneo, en orden, en el fondo del surco), `corto_mm` y `fuente`, `eje`
    (opcional: si falta se propone la perpendicular al plano de la arcada)."""
    import cubeta as cu
    import protesis_total as pt

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        eje = np.asarray(a["eje"], float) if a.get("eje") is not None else pt.eje_del_reborde(V, F)
        eje = eje / np.linalg.norm(eje)
        r = cu.borde_desde_el_surco(V, F, eje, np.asarray(a["surco"], float), float(a["corto_mm"]), str(a.get("fuente", "")))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"falta {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    sube = r["subio_mm"][r["estado"] == 1]
    return {"aprueba": True, "avisos": r["avisos"], "eje": [float(x) for x in eje],
            "borde": np.asarray(r["borde"]).round(4).tolist(),
            "medido": {"llegaron": int((r["estado"] == 1).sum()), "puntos": int(len(r["estado"])),
                       "subio_mm": {"min": round(float(sube.min()), 3), "mediana": round(float(np.median(sube)), 3),
                                    "max": round(float(sube.max()), 3)} if len(sube) else None,
                       "corrido_max_mm": round(float(r["corrido_mm"].max()), 2)},
            "procedencia": {"modulo": "Motor/cubeta.py borde_desde_el_surco", **r["procedencia"]}}


@operacion("cubeta", "cubeta individual: cáscara con espaciador, topes, mango (plano o en L), apoyos para los dedos, perforaciones y ventanas — cubeta.disenar")
def _cubeta(estado, a):
    """`malla`, `eje`, `borde` (puntos), `cotas` {espaciador_mm, espesor_mm, espesor_minimo_mm, tope_mm, mango_largo_mm,
    mango_ancho_mm, mango_espesor_mm, mango_alto_mm, apoyo_mm, apoyo_alto_mm, perforacion_mm, perforacion_paso_mm,
    ventana_mm, fuente}, `topes` (puntos), `mango` (un punto o null), `ventanas` (un punto sobre cada transferente),
    `apoyos` (un punto por apoyo para los dedos), `paso_mm` (0,3). Escribe la cubeta en STL y Draco."""
    import cubeta as cu
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    try:
        eje = np.asarray(a["eje"], float)
        eje = eje / np.linalg.norm(eje)
        c = a["cotas"]
        num = lambda k: float(c.get(k) or 0)  # noqa: E731
        cotas = cu.CotasCubeta(num("espaciador_mm"), num("espesor_mm"), num("espesor_minimo_mm"), str(c.get("fuente", "")),
                               tope_mm=num("tope_mm"), mango_largo_mm=num("mango_largo_mm"),
                               mango_ancho_mm=num("mango_ancho_mm"), mango_espesor_mm=num("mango_espesor_mm"),
                               mango_alto_mm=num("mango_alto_mm"), apoyo_mm=num("apoyo_mm"),
                               apoyo_alto_mm=num("apoyo_alto_mm"), perforacion_mm=num("perforacion_mm"), perforacion_paso_mm=num("perforacion_paso_mm"),
                               ventana_mm=num("ventana_mm"))
        r = cu.disenar(V, F, eje, np.asarray(a["borde"], float), cotas, topes=a.get("topes") or [],
                       mango=a.get("mango"), ventanas=a.get("ventanas") or [], apoyos=a.get("apoyos") or [], paso_mm=float(a.get("paso_mm", 0.3)))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"faltan datos de la cubeta (eje, borde y medidas): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    nom = f"cubeta_{nombre}"
    with open(os.path.join(estado["salida"], nom + ".stl"), "wb") as fh:
        fh.write(escribir_stl(r["vertices"], r["caras"], nom))
    with open(os.path.join(estado["salida"], nom + ".drc"), "wb") as fh:
        fh.write(codificar(r["vertices"], r["caras"], tolerancia_mm=0.01).datos)
    return {"aprueba": r["aprueba"], "avisos": r["avisos"], "archivo": nom + ".drc", "stl": nom + ".stl",
            "estanca": r["estanca"], "volumen_mm3": r["volumen_mm3"], "cuerpos": r["cuerpos"], "medido": r["medido"],
            "procedencia": {"modulo": "Motor/cubeta.py (cáscara de ferula.disenar en planta con el espaciador; topes, "
                                      "mango, apoyos, perforaciones y ventanas exactos)", "fuente": cotas.fuente}}


@operacion("llave_reduccion", "llave de reducción: cáscara sobre el objetivo con ranuras; mide lo tallado — llave_reduccion.disenar")
def _llave_reduccion(estado, a):
    """`malla` (el objetivo: el encerado sobre la arcada, o el diente sano), `eje`, `borde` (puntos), `cotas`
    {holgura_mm, espesor_mm, espesor_minimo_mm, ranura_mm, fuente, reduccion_minima_mm?, fuente_reduccion?,
    ranura_largo_mm?, canal_fresa_mm?, canal_fresa_largo_mm?, canal_profundidad_mm?}, `ranuras` [{punto, lado,
    tipo: vertical|horizontal|cruz}], `canales` (un punto sobre la cara por canal para la fresa), `tallada` (opcional: la
    malla con los dientes ya tallados, en el mismo lugar), `paso_mm` (0,2). Escribe la llave en STL y Draco."""
    import llave_reduccion as lr
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    tallada = a.get("tallada")
    if tallada and tallada not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{tallada}» (lo tallado) no está cargada."]}
    try:
        eje = np.asarray(a["eje"], float)
        eje = eje / np.linalg.norm(eje)
        c = a["cotas"]
        num = lambda k: float(c.get(k) or 0)  # noqa: E731
        cotas = lr.CotasLlave(num("holgura_mm"), num("espesor_mm"), num("espesor_minimo_mm"), num("ranura_mm"),
                              str(c.get("fuente", "")), reduccion_minima_mm=num("reduccion_minima_mm"),
                              fuente_reduccion=str(c.get("fuente_reduccion", "")),
                              ranura_largo_mm=num("ranura_largo_mm"), canal_fresa_mm=num("canal_fresa_mm"),
                              canal_fresa_largo_mm=num("canal_fresa_largo_mm"),
                              canal_profundidad_mm=num("canal_profundidad_mm"))
        r = lr.disenar(V, F, eje, np.asarray(a["borde"], float), cotas, ranuras=a.get("ranuras") or [],
                       tallada=tuple(np.asarray(x) for x in estado["mallas"][tallada]) if tallada else None,
                       canales=a.get("canales") or [], paso_mm=float(a.get("paso_mm", 0.2)))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"faltan datos de la llave (eje, borde, medidas y ranuras): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    nom = f"llave_{nombre}"
    with open(os.path.join(estado["salida"], nom + ".stl"), "wb") as fh:
        fh.write(escribir_stl(r["vertices"], r["caras"], nom))
    with open(os.path.join(estado["salida"], nom + ".drc"), "wb") as fh:
        fh.write(codificar(r["vertices"], r["caras"], tolerancia_mm=0.01).datos)
    return {"aprueba": r["aprueba"], "avisos": r["avisos"], "archivo": nom + ".drc", "stl": nom + ".stl",
            "estanca": r["estanca"], "volumen_mm3": r["volumen_mm3"], "cuerpos": r["cuerpos"], "medido": r["medido"],
            "procedencia": {"modulo": "Motor/llave_reduccion.py (cáscara de ferula.disenar en planta con la holgura; "
                                      "ranuras vertical, horizontal o en cruz; canales con tope; reducción y profundidad medidas)", "fuente": cotas.fuente}}


@operacion("llave_etapas", "guías por etapa de una carilla: una llave por paso (incisal, vestibular en dos planos, margen), cada una con su ventana; mide lo tallado en cada una — llave_reduccion.disenar_etapas")
def _llave_etapas(estado, a):
    """`malla` (el objetivo sin tallar), `eje`, `borde`, `cotas` (las de `llave_reduccion`; `ranura_largo_mm` es el ancho
    de cada ventana a lo largo de la arcada y `fuente_reduccion` la de las profundidades), `incisal`, `division`,
    `margen` (puntos del diente), `profundidades` {incisal?, vestibular_incisal?, vestibular_cervical?, cervical?},
    `canales` {etapa: [puntos]} y `talladas` {etapa: malla cargada} (opcionales). Escribe una llave por etapa."""
    import llave_reduccion as lr
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    talladas = {}
    for e, m in (a.get("talladas") or {}).items():
        if m not in estado["mallas"]:
            return {"aprueba": False, "avisos": [f"«{m}» (lo tallado en la etapa {e}) no está cargada."]}
        talladas[e] = tuple(np.asarray(x) for x in estado["mallas"][m])
    try:
        eje = np.asarray(a["eje"], float)
        eje = eje / np.linalg.norm(eje)
        c = a["cotas"]
        num = lambda k: float(c.get(k) or 0)  # noqa: E731
        cotas = lr.CotasLlave(num("holgura_mm"), num("espesor_mm"), num("espesor_minimo_mm"), num("ranura_mm"),
                              str(c.get("fuente", "")), fuente_reduccion=str(c.get("fuente_reduccion", "")),
                              ranura_largo_mm=num("ranura_largo_mm"), canal_fresa_mm=num("canal_fresa_mm"),
                              canal_fresa_largo_mm=num("canal_fresa_largo_mm"))
        r = lr.disenar_etapas(V, F, eje, np.asarray(a["borde"], float), cotas, a["incisal"], a["division"], a["margen"],
                              {k: float(v) for k, v in a["profundidades"].items()}, talladas=talladas,
                              canales=a.get("canales") or {}, paso_mm=float(a.get("paso_mm", 0.2)))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"faltan datos de las guías (eje, borde, medidas, puntos y profundidades): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    guias = []
    for g in r["guias"]:
        nom = f"guia_{g['orden']}_{g['etapa']}_{nombre}"
        with open(os.path.join(estado["salida"], nom + ".stl"), "wb") as fh:
            fh.write(escribir_stl(g["vertices"], g["caras"], nom))
        with open(os.path.join(estado["salida"], nom + ".drc"), "wb") as fh:
            fh.write(codificar(g["vertices"], g["caras"], tolerancia_mm=0.01).datos)
        guias.append({"etapa": g["etapa"], "orden": g["orden"], "nombre": g["nombre"], "profundidad_mm": g["profundidad_mm"],
                      "aprueba": g["aprueba"], "estanca": g["estanca"], "cuerpos": g["cuerpos"],
                      "volumen_mm3": g["volumen_mm3"], "reduccion_medida_mm": g.get("reduccion_medida_mm"),
                      "numero": g.get("numero"),
                      "canales": g["medido"]["canales"], "archivo": nom + ".drc", "stl": nom + ".stl"})
    return {"aprueba": r["aprueba"], "avisos": r["avisos"], "guias": guias, "procedencia": r["procedencia"]}


@operacion("encia_puente", "la encía artificial del puente (fijo, sobre implantes) debajo de los dientes del encerado, con las troneras llenas y la separación al reborde medida — encia_puente.disenar")
def _encia_puente(estado, a):
    """`malla` (el reborde), `eje` (del reborde hacia la boca), `cotas` {cubre_mm, separacion_mm, papila_mm?, fuente},
    `paso_mm` (0,2). Con `papila_mm`, la línea de la encía festoneada: sube esa altura hasta la punta de cada papila. Las unidades son las del encerado de esa arcada (el montaje de la prótesis o el encerado diagnóstico), o
    `piezas` [{fdi, posiciones, indices}]: las unidades del puente armado en la pantalla del puente; su marco (vestibular,
    mesial, oclusal) sale de las vecinas del puente (`encia_puente.marcos_del_puente`), sólo si se piden eminencias o
    depresiones (lo único que lo usa). Escribe la encía sola, los dientes y el puente entero con su encía en STL."""
    import encia_puente as ep
    from exportar_draco import codificar
    from exportar_stl import escribir_stl

    nombre = a.get("malla")
    if nombre not in estado["mallas"]:
        return {"aprueba": False, "avisos": [f"«{nombre}» no está cargada. Se carga con `abrir_malla`."]}
    V, F = (np.asarray(x) for x in estado["mallas"][nombre])
    if a.get("piezas"):
        piezas = {int(q["fdi"]): {"V": np.asarray(q["posiciones"], float).reshape(-1, 3),
                                  "F": np.asarray(q["indices"], np.int64).reshape(-1, 3)} for q in a["piezas"]}
        c = a.get("cotas") or {}
        if float(c.get("eminencia_mm") or 0) > 0 or float(c.get("depresion_mm") or 0) > 0 or c.get("base_convexa"):
            from caso import geometria_arcada
            e = estado.setdefault("encerados", {}).setdefault(nombre, {"piezas": {}, "S": None, "geo": None})
            if e.get("geo") is None and len(piezas) == 1:
                e["geo"] = geometria_arcada(V, F)
            try:
                ep.marcos_del_puente(piezas, a["eje"], e.get("geo"))
            except ValueError as err:
                return {"aprueba": False, "avisos": [str(err)]}
    else:
        piezas = (estado.get("encerados", {}).get(nombre) or {}).get("piezas") or {}
    if not piezas:
        return {"aprueba": False, "avisos": ["no hay dientes en esta arcada: primero «Montar los dientes» (o el encerado)."]}
    try:
        eje = np.asarray(a["eje"], float)
        c = a["cotas"]
        cotas = ep.CotasEncia(float(c["cubre_mm"]), float(c["separacion_mm"]), str(c.get("fuente", "")),
                              papila_mm=float(c.get("papila_mm") or 0.0), eminencia_mm=float(c.get("eminencia_mm") or 0.0),
                              depresion_mm=float(c.get("depresion_mm") or 0.0), base_convexa=bool(c.get("base_convexa")))
        r = ep.disenar(V, F, eje / np.linalg.norm(eje), piezas, cotas, paso_mm=float(a.get("paso_mm", 0.2)))
    except KeyError as e:
        return {"aprueba": False, "avisos": [f"faltan datos de la encía (eje y cotas): {e}"]}
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    Vt = np.vstack([np.asarray(q["V"]) for q in piezas.values()])
    off = np.cumsum([0] + [len(q["V"]) for q in piezas.values()])[:-1]
    Ft = np.vstack([np.asarray(q["F"]) + o for q, o in zip(piezas.values(), off)])
    archivos = {}
    for clave, (Vx, Fx) in {"encia": (r["vertices"], r["caras"]), "dientes": (Vt, Ft), "entera": r["entera"]}.items():
        nom = f"encia_{clave}_{nombre}"
        with open(os.path.join(estado["salida"], nom + ".stl"), "wb") as fh:
            fh.write(escribir_stl(Vx, Fx, nom))
        archivos[clave] = nom + ".stl"
    with open(os.path.join(estado["salida"], f"encia_puente_{nombre}.drc"), "wb") as fh:
        fh.write(codificar(r["vertices"], r["caras"], tolerancia_mm=0.01).datos)
    m = r["medido"]
    return {"aprueba": r["aprueba"], "avisos": r["avisos"], "archivo": f"encia_puente_{nombre}.drc", "stl": archivos,
            "estanca": r["estanca"], "entera_estanca": r["entera_estanca"], "volumen_mm3": r["volumen_mm3"],
            "medido": {**m, "piezas": [{"fdi": f, **x} for f, x in sorted(m["piezas"].items())]},
            "procedencia": {"modulo": "Motor/encia_puente.py disenar (cápsulas cervicales o, con base_convexa, barrido por cortes; "
                                      "troneras, festoneado, reborde + separación)",
                            "fuente": cotas.fuente}}


@operacion("guardar_caso", "escribe el documento del caso: mallas con hash y, por pieza, marco y margen — caso")
def _guardar_caso(estado, a):
    """El documento del caso, con el marco de cada pieza armado sobre lo que está en memoria.

    `piezas`: [{"fdi", "malla", "antagonista"?, "vestibular"?, "parametros"?}]. El margen es el que dejó `margen`
    sobre esa malla. `ruta` es opcional: por defecto, `caso_dentalcore.json` en la carpeta de la primera malla, porque
    el documento va al lado de sus mallas (referencia rutas relativas, nunca la carpeta del paciente).
    """
    from caso import guardar, malla, marco_pieza, pieza, procedencia

    rutas = estado.setdefault("rutas", {})
    entradas, piezas, avisos, marcos = {}, [], [], []
    # se pide recién con la primera malla con margen (antes, la negativa que dice qué falta)
    donde = lambda: os.path.expanduser(a.get("ruta") or os.path.join(
        os.path.dirname(rutas[a["piezas"][0]["malla"]]["ruta"]), "caso_dentalcore.json"))
    # UNA EDICIÓN A MANO NO SE REHACE: la malla se escribe como quedó, al lado del documento, con el hash en el nombre
    # (otra edición es otro archivo: un caso viejo no queda apuntando a una malla cambiada). Y se RELEE como la abre
    # `abrir_malla` antes de medir el marco: el STL guarda float32 y la malla editada en memoria es float64; sin esto
    # el marco guardado no es el que da reabrir el caso.
    escritas = {}
    for p in a["piezas"]:
        if p["malla"] not in estado["margenes"]:
            continue
        for n in (p["malla"], p.get("antagonista")):
            if n is None or n in escritas or n not in estado.get("editadas", set()) or n not in estado["mallas"]:
                continue
            import hashlib
            import trimesh
            from exportar_stl import escribir_stl
            vv, ff = estado["mallas"][n]
            datos = escribir_stl(vv, ff, f"{n}_editada")
            huella = hashlib.sha256(datos).hexdigest()
            destino = os.path.join(os.path.dirname(os.path.abspath(donde())), f"{n}_editada_{huella[:8]}.stl")
            with open(destino, "wb") as fh:
                fh.write(datos)
            r_ = trimesh.load(destino, process=True)
            estado["mallas"][n] = (np.asarray(r_.vertices, np.float64), np.asarray(r_.faces, np.int64))
            incluye = [x for x, hay in (("saneado", n in estado.get("saneado", {})),
                                        ("mordida", estado.get("poses", {}).get(n) is not None)) if hay]
            escritas[n] = (destino, huella, incluye)
    for p in a["piezas"]:
        nombre, ant = p["malla"], p.get("antagonista")
        if nombre not in estado["margenes"]:
            return {"aprueba": False, "avisos": [
                f"todavía no hay margen sobre «{nombre}»: el marco de la pieza sale del margen y del muñón que rodea."]}
        if ant is not None and ant not in estado["mallas"]:
            return {"aprueba": False, "avisos": [f"«{ant}» no está cargada. Se carga con `abrir_malla`."]}
        v, f = estado["mallas"][nombre]
        M = np.asarray(estado["margenes"][nombre], float)
        try:
            marco = marco_pieza(int(p["fdi"]), M, v, f, estado["mallas"][ant][0] if ant else None,
                                vestibular=p.get("vestibular"))
            piezas.append(pieza(int(p["fdi"]), marco, M, nombre, p.get("parametros"),
                                procedencia_margen=procedencia("linea_margen", via="servidor.margen")))
        except ValueError as e:
            return {"aprueba": False, "avisos": [str(e)]}
        avisos += marco["avisos"]
        marcos.append({"fdi": int(p["fdi"]), "aprueba": marco["aprueba"], "mundo_a_pieza": marco["mundo_a_pieza"],
                       "ejes": marco["ejes"], "mesial_en_y": marco["mesial_en_y"],
                       "comprobaciones": marco["comprobaciones"]})
        for n, rol in ((nombre, "arcada_preparada"), (ant, "antagonista")):
            if n is None or n in entradas:
                continue
            vv, ff = estado["mallas"][n]
            pose = estado.get("poses", {}).get(n)
            if n in escritas:
                destino, huella, incluye = escritas[n]
                entradas[n] = malla(destino, len(vv), len(ff), rol, sha256=huella, editada={
                    "de": {"archivo": os.path.basename(rutas[n]["ruta"]), "sha256": rutas[n]["sha256"]},
                    "ediciones": estado.get("ediciones", {}).get(n, []), "incluye": incluye})
                continue
            entradas[n] = malla(rutas[n]["ruta"], len(vv), len(ff), rol, sha256=rutas[n]["sha256"],
                                saneado=estado.get("saneado", {}).get(n),
                                pose=None if pose is None else np.asarray(pose).tolist())
    ruta = donde()
    try:
        guardar(ruta, entradas, piezas)
    except ValueError as e:
        return {"aprueba": False, "avisos": [str(e)]}
    return {"aprueba": all(x["aprueba"] for x in marcos), "avisos": avisos, "ruta": os.path.abspath(ruta),
            "piezas": marcos}


@operacion("abrir_caso", "lee un documento de caso, verifica el hash de cada malla y las carga — caso")
def _abrir_caso(estado, a):
    """Si una malla cambió o falta, NO carga nada y dice cuál: el margen y el marco describen la malla que había.
    Si están todas, las abre como `abrir_malla` y deja cada margen en el estado, listo para `corona`."""
    from caso import abrir

    r = abrir(os.path.expanduser(a["ruta"]))
    if not r["aprueba"]:
        return {"aprueba": False, "avisos": r["avisos"], "mallas": r["mallas"]}
    doc = r["documento"]
    # la malla editada se abre con el nombre que tenía (su archivo se llama «…_editada_<hash>»)
    abiertas = {n: _abrir_malla(estado, {"ruta": m["ruta"], **({"nombre": n} if doc["mallas"][n].get("editada") else {})})
                for n, m in r["mallas"].items()}
    for p in doc["piezas"]:
        estado["margenes"][abiertas[p["margen"]["malla"]]["malla"]] = np.asarray(p["margen"]["puntos_mm"], float)
    # LO QUE SE SANEÓ SE VUELVE A SANEAR IGUAL, y lo que pidió confirmación se vuelve a advertir: el caso guarda lo
    # que se desvió (política de aprobación) y reabrirlo no lo borra.
    avisos = list(r["avisos"])
    for n, m in doc["mallas"].items():
        s = m.get("saneado")
        if not s:
            continue
        nombre = abiertas[n]["malla"]
        rep = _sanear_en_memoria(estado, nombre, s["umbrales"], con_margen=s["con_margen"])
        abiertas[n]["saneado"] = {"reproduce": rep["sha256_resultado"] == s["sha256_resultado"],
                                  "hallazgos": rep["hallazgos"]}
        if rep["sha256_resultado"] != s["sha256_resultado"]:
            avisos.append(f"«{n}»: el saneado de hoy NO da la misma malla que el guardado (otro código o umbrales): "
                          f"el margen y el marco se trazaron sobre la otra.")
        avisos += [f"«{n}»: {h['texto']}" for h in rep["hallazgos"] if h["nivel"] in "ABC"]
    # LA MORDIDA APOYADA SE REHACE: es rígida, la matriz alcanza (después del saneado, que parte del archivo crudo)
    for n, m in doc["mallas"].items():
        if m.get("pose"):
            from exportar_draco import codificar
            nombre = abiertas[n]["malla"]
            T = np.asarray(m["pose"]["matriz"], float)
            v, f = estado["mallas"][nombre]
            _colores_para(estado, nombre, np.asarray(v, float))   # el color, primero sobre la malla saneada sin mover
            v = np.asarray(v, float) @ T[:3, :3].T + T[:3, 3]
            estado["mallas"][nombre] = (v, f)
            estado.setdefault("poses", {})[nombre] = T
            destino = os.path.join(estado["salida"], f"{nombre}_apoyado.drc")
            with open(destino, "wb") as fh:
                fh.write(codificar(v, np.asarray(f), tolerancia_mm=0.02,
                                   colores=_colores_para(estado, nombre, v, rigido=True)).datos)
            abiertas[n]["archivo"], abiertas[n]["stl"] = os.path.basename(destino), _stl_de_trabajo(estado, nombre)
    return {"aprueba": True, "avisos": avisos, "mallas": abiertas, "piezas": doc["piezas"]}


# ══ EL BUCLE ═══════════════════════════════════════════════════════════════════════════════

def atender(linea: str, estado: dict) -> dict:
    """Una petición. **Ninguna excepción de un módulo mata el proceso.**

    Un `KeyError` mientras se prueba un caso raro no puede dejar la ventana sin motor y
    obligar a reabrir el caso: el error vuelve por el cable, con su traza, y el proceso sigue
    en pie con el estado que ya tenía. Lo que sí lo mata es quedarse sin memoria, y eso no se
    puede atajar desde adentro — el que lo tiene que notar es quien lee la tubería.
    """
    try:
        pet = json.loads(linea)
    except json.JSONDecodeError as e:
        return {"id": None, "ok": False, "error": f"petición ilegible: {e}"}

    ident, op = pet.get("id"), pet.get("op")
    if op not in OPERACIONES:
        return {"id": ident, "ok": False,
                "error": f"«{op}» no es una operación de este Motor",
                "conocidas": sorted(OPERACIONES)}
    try:
        res = OPERACIONES[op][0](estado, pet.get("args") or {})
        return {"id": ident, "ok": True, "resultado": _plano(res, [LIMITE_NUMEROS])}
    except Exception as e:  # noqa: BLE001 — el proceso tiene que sobrevivir a cualquier cosa
        traceback.print_exc()
        return {"id": ident, "ok": False, "error": f"{type(e).__name__}: {e}",
                "traza": traceback.format_exc()}


def main() -> None:
    salida = os.path.abspath(sys.argv[sys.argv.index("--salida") + 1]) \
        if "--salida" in sys.argv else os.path.join(os.path.dirname(__file__), "salida")
    os.makedirs(salida, exist_ok=True)
    estado = {"salida": salida, "mallas": {}, "margenes": {}, "rutas": {}}
    print(f"motor listo · salida en {salida}", file=sys.stderr)

    for linea in sys.stdin:
        if not linea.strip():
            continue
        r = atender(linea, estado)
        # `allow_nan=False` para que un no-finito que se le haya escapado a `_plano` haga
        # ruido acá y no del otro lado, donde el mensaje no diría de qué campo salió.
        _CABLE.write(json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
