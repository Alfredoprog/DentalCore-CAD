"""Pruebas de Motor/servidor.py — python3 pruebas/servidor.py

El servidor no calcula nada: **es el cable**. Así que lo que se prueba no son cotas, es que
el cable aguante lo que le va a pasar de verdad en un día de trabajo.

Las cuatro formas en que un puente así se rompe, y ninguna da un error legible del otro lado:

  1. Una librería imprime en stdout y parte la línea al medio. Síntoma: «el CAD se colgó».
  2. Un módulo tira una excepción y se lleva puesto el proceso. Síntoma: se pierde el caso.
  3. Se devuelve la grilla entera y la máquina se clava minutos antes de mandar nada.
  4. Sale un `NaN`, que no es JSON, y el `JSON.parse` explota sin decir qué campo fue.

Se habla con el servidor de verdad, por tuberías, como lo va a hacer la ventana. Probarlo
importando el módulo no probaría lo único que hay que probar: que la línea que sale del
PROCESO esté limpia.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MOTOR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(os.path.dirname(MOTOR), ".venv", "bin", "python")
CASOS = os.path.expanduser("~/Desktop/datasets/figshare_cbct_ios/casos")

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


class Motor:
    """El servidor como lo ve la ventana: se le escribe una línea y se le lee una."""

    def __init__(self, salida, extra=""):
        # El ruido y el arreglo gigante se INYECTAN desde acá y no viven en el servidor: una
        # operación que sólo existe para una prueba es código de producción que nadie usa.
        guion = (f"import sys; sys.path.insert(0, {MOTOR!r});\n"
                 "import numpy as np, servidor\n" + extra + "\nservidor.main()\n")
        self.p = subprocess.Popen(
            [PY, "-c", guion, "--salida", salida],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.n = 0
        self.salida = salida

    def pedir(self, op, **args):
        self.n += 1
        self.p.stdin.write(json.dumps({"id": self.n, "op": op, "args": args}) + "\n")
        self.p.stdin.flush()
        linea = self.p.stdout.readline()
        if not linea:
            self.p.terminate()
            err = self.p.stderr.read()                 # el stack del faulthandler, no sólo la lista de módulos del final
            i = err.find("Fatal Python error")
            raise RuntimeError("el motor se murió: " + (err[i:i + 6000] if i >= 0 else err[-800:]))
        return json.loads(linea)

    def cerrar(self):
        self.p.stdin.close()
        self.p.wait(timeout=20)


SALIDA = tempfile.mkdtemp(prefix="motor_prueba_")

# ══ 1. RUIDO EN stdout ═════════════════════════════════════════════════════════════════════
#
# Las DOS formas: `print`, que pasa por `sys.stdout`, y una escritura directa al descriptor 1,
# que es lo que hacen las librerías compiladas y donde reasignar `sys.stdout` no llega.
RUIDO = """
@servidor.operacion("ruido", "prueba: ensucia stdout de las dos maneras")
def _ruido(estado, a):
    print("AVISO de una libreria por sys.stdout")
    import os as _os
    _os.write(1, b"AVISO de una libreria compilada, directo al descriptor 1\\n")
    return {"limpio": True}
"""
m = Motor(SALIDA, RUIDO)
r = m.pedir("ruido")
ok(r.get("ok") and r["resultado"]["limpio"] is True,
   "una librería que imprime en stdout no parte la línea del protocolo",
   f"respuesta: {r}")

# CONTRAPRUEBA. Que la respuesta esté limpia no dice nada si el ruido no se emitió: la prueba
# pasaría igual con la operación vacía. El ruido tiene que estar, y tiene que estar en stderr.
r2 = m.pedir("capacidades")
ok(r2.get("ok"), "el proceso sigue vivo después del ruido")
m.cerrar()
err = m.p.stderr.read()
ok("descriptor 1" in err and "sys.stdout" in err,
   "el ruido se emitió de verdad, y salió por stderr",
   "no apareció en stderr: la prueba anterior no probó nada")

# ══ 2. UNA EXCEPCIÓN NO SE LLEVA EL PROCESO ════════════════════════════════════════════════
REVIENTA = """
@servidor.operacion("reventar", "prueba: tira una excepción")
def _reventar(estado, a):
    raise KeyError("el caso raro que nadie previó")
"""
m = Motor(SALIDA, REVIENTA)
m.pedir("catalogar", carpeta=SALIDA)          # deja estado antes de reventar
r = m.pedir("reventar")
ok(not r["ok"] and "KeyError" in r["error"], "una excepción vuelve por el cable", r.get("error"))
ok("traza" in r and "el caso raro" in r["traza"], "y vuelve con la traza, para poder buscarla")
r = m.pedir("capacidades")
ok(r.get("ok"), "y el proceso sigue en pie después de reventar")

r = m.pedir("no_existe_esta_operacion")
ok(not r["ok"] and "conocidas" in r,
   "una operación desconocida dice cuáles hay, en vez de «error»")

# ══ 3. LA GEOMETRÍA NO VIAJA POR EL CABLE ══════════════════════════════════════════════════
#
# Se niega ANTES de convertir. Si lo intentara, 9,5 M de vóxeles a lista de Python son
# cientos de MB de RAM y la máquina se clava antes de que nadie vea un mensaje.
m.cerrar()
GRANDE = """
@servidor.operacion("grilla", "prueba: devuelve una grilla entera")
def _grilla(estado, a):
    return {"aprueba": True, "ocupado": np.zeros((300, 300, 300), bool)}
"""
m = Motor(SALIDA, GRANDE)
import time
t0 = time.time()
r = m.pedir("grilla")
tarda = time.time() - t0
ok(not r["ok"] and "no viaja por el cable" in r["error"],
   "un arreglo de 27 M de números se rechaza, no se serializa", r.get("error"))
ok(tarda < 5.0, f"y se rechaza rápido: {tarda:.1f} s",
   "si tarda, es que lo convirtió antes de mirar el tamaño")
ok("resultado.ocupado" in r["error"], "y el error nombra el campo culpable",
   r.get("error"))
r = m.pedir("capacidades")
ok(r.get("ok"), "y el proceso sigue en pie")

# ══ 4. LOS NO-FINITOS ══════════════════════════════════════════════════════════════════════
m.cerrar()
NOFIN = """
@servidor.operacion("nofinito", "prueba: devuelve NaN e infinito")
def _nofinito(estado, a):
    return {"a": float("nan"), "b": np.float32("inf"), "c": np.array([1.0, np.nan])}
"""
m = Motor(SALIDA, NOFIN)
r = m.pedir("nofinito")
ok(r.get("ok") and r["resultado"]["a"] is None and r["resultado"]["b"] is None,
   "un NaN sale como null y no como `NaN`, que no es JSON", str(r.get("resultado")))
ok(r.get("ok") and r["resultado"]["c"] == [1.0, None],
   "y también adentro de un arreglo")

# ══ 5. EL ESTADO VIVE ENTRE LLAMADAS ═══════════════════════════════════════════════════════
#
# Es la razón de que esto sea un proceso y no un comando. Si no sobreviviera, cada cambio de
# parámetro volvería a leer el STL y a voxelizar.
caso = os.path.join(CASOS, "001", "001_ios")
if not os.path.isdir(caso):
    print(f"\nSIN DATOS: no está {caso} — no corren las pruebas con mallas reales")
else:
    m.cerrar()
    m = Motor(SALIDA)
    r = m.pedir("abrir_malla", ruta=os.path.join(caso, "001_os1.stl"))
    ok(r.get("ok"), "abre un STL real", str(r.get("error"))[:200])
    if r.get("ok"):
        d = r["resultado"]
        ruta_drc = os.path.join(SALIDA, d["archivo"])
        ok(os.path.exists(ruta_drc) and os.path.getsize(ruta_drc) > 0,
           f"y escribe el .drc a disco: {d['archivo']}, "
           f"{os.path.getsize(ruta_drc)/1024:.0f} kB contra "
           f"{os.path.getsize(os.path.join(caso, '001_os1.stl'))/1024:.0f} del STL")
        ok(d["vista_error_max_mm"] < 0.02,
           f"y dice cuánto movió la compresión: {d['vista_error_max_mm']*1000:.0f} µm a "
           f"{d['vista_bits']} bits")
        ok(d["triangulos"] > 10000, f"con {d['triangulos']} triángulos", str(d))

        # ══ SOLDAR LOS VÉRTICES ════════════════════════════════════════════════════════
        #
        # Un STL guarda triángulos sueltos: tres vértices por cara y ningún vecino
        # compartido. La cuenta cruda tiene que ser exactamente 3×caras, y la soldada
        # bastante menor.
        ok(d["vertices_sin_soldar"] == 3 * d["triangulos"],
           f"el STL crudo trae 3 vértices por cara: {d['vertices_sin_soldar']} para "
           f"{d['triangulos']} caras")
        ok(d["vertices"] < d["vertices_sin_soldar"] * 0.5,
           f"y soldados quedan {d['vertices']}, un {100*d['vertices']/d['vertices_sin_soldar']:.0f} %")
        # El mayor NO puede tener más caras que la malla. Parece obvio y no lo era:
        # `trimesh.split` devolvía 39.293 de 39.285 porque duplica las caras que tocan una
        # arista no-manifold.
        ok(d["pedazos"] >= 1 and 0 < d["caras_del_pedazo_mayor"] <= d["triangulos"],
           f"y se cuentan los pedazos sueltos: {d['pedazos']}, el mayor con "
           f"{d['caras_del_pedazo_mayor']} de {d['triangulos']} caras")

        # LA MALLA QUEDÓ EN MEMORIA, y eso es la razón de que esto sea un proceso. Se
        # comprueba con el archivo FUERA DE ALCANCE: si el servidor lo estuviera releyendo,
        # acá ya no lo encontraría. Sin ese paso, la prueba pasaría con un servidor que
        # vuelve a abrir el STL en cada llamada, que es justo lo que no puede hacer.
        copia = os.path.join(SALIDA, "prestada.stl")
        shutil.copy(os.path.join(caso, "001_os1.stl"), copia)
        r3 = m.pedir("abrir_malla", ruta=copia)
        os.remove(copia)
        cap = m.pedir("capacidades")["resultado"]
        ok("prestada" in cap["mallas_en_memoria"],
           "y la malla sigue cargada con el archivo ya borrado del disco",
           str(cap["mallas_en_memoria"]))
        ok(r3["ok"] and not m.pedir("abrir_malla", ruta=copia)["ok"],
           "contraprueba: leerla de nuevo del disco ahora falla, o sea que no la releyó")

    # ══ 6. CONTRA EL MÓDULO, NO CONTRA SÍ MISMO ════════════════════════════════════════════
    #
    # El servidor no puede inventar una respuesta distinta de la que da el módulo llamado a
    # mano. Es lo único que garantiza que la pantalla vea lo que el Motor midió.
    from piezas_caso import catalogar  # noqa: E402
    directo = catalogar(caso)
    r = m.pedir("catalogar", carpeta=caso)
    ok(r.get("ok"), "cataloga una carpeta real", str(r.get("error"))[:300])
    if r.get("ok"):
        res = r["resultado"]
        ok(len(res["identificadas"]) == len(directo["identificadas"])
           and len(res["sin_identificar"]) == len(directo["sin_identificar"]),
           f"y coincide con llamar al módulo a mano: {len(res['identificadas'])} "
           f"identificadas, {len(res['sin_identificar'])} sin identificar")
        etiquetas = sorted(p["etiqueta"] for p in res["identificadas"])
        ok(etiquetas == sorted(p.etiqueta for p in directo["identificadas"]),
           f"con las mismas etiquetas: {', '.join(etiquetas)}")
        prop = [p for p in res["identificadas"] if p["origen"] == "propuesta"]
        ok(len(prop) == 2 and all(p["avisos"] for p in prop),
           f"y las 2 mordidas propuestas por geometría llegan marcadas y con su aviso",
           f"{len(prop)} propuestas")

    # ══ 7. EL MARGEN ═══════════════════════════════════════════════════════════════════════
    import numpy as np  # noqa: E402
    import trimesh  # noqa: E402
    from scipy.spatial import cKDTree  # noqa: E402

    from linea_margen import TOLERANCIA_MM, linea_margen  # noqa: E402

    arcada = os.path.join(caso, "001_UpperJawScan.stl")
    ra = m.pedir("abrir_malla", ruta=arcada)
    ok(ra.get("ok"), "abre la arcada completa", str(ra.get("error"))[:200])
    ok(ra["ok"] and ra["resultado"]["pedazos"] > 1,
       f"que viene en {ra['ok'] and ra['resultado']['pedazos']} pedazos: uno con el "
       f"{ra['ok'] and 100*ra['resultado']['caras_del_pedazo_mayor']/ra['resultado']['triangulos']:.2f} % "
       f"de las caras y el resto, migas del escáner")
    soldada = trimesh.load(arcada, process=True)
    V = np.asarray(soldada.vertices, float)

    # CONTRAPRUEBA DE SOLDAR, Y ES LA QUE JUSTIFICA TODO. Sobre la malla CRUDA la geodésica
    # no puede existir: para el grafo, cada triángulo es una isla. Sin esta prueba, soldar
    # parecería una optimización de memoria que alguien podría sacar.
    cr = trimesh.load(arcada, process=False)
    Vc = np.asarray(cr.vertices, float)
    tres = [int(cKDTree(Vc).query(V[np.argmax(V[:, 2])])[1]),
            int(cKDTree(Vc).query(V[np.argmax(V[:, 0])])[1]),
            int(cKDTree(Vc).query(V[np.argmin(V[:, 0])])[1])]
    try:
        linea_margen(Vc, np.asarray(cr.faces), tres)
        ok(False, "sobre la malla SIN soldar la geodésica tendría que fallar",
           "no falló: soldar dejó de ser necesario, o la prueba no está midiendo lo que dice")
    except Exception as e:  # noqa: BLE001
        ok("disconnected" in str(e) or "componentes" in str(e),
           "contraprueba: sobre la malla SIN soldar la geodésica no existe",
           str(e)[:110])

    # Ocho clics sobre vértices REALES de la malla, en anillo alrededor de la cúspide más
    # alta. Se toman vértices y no puntos al aire para que el enganche no sea lo que se
    # está midiendo acá: eso tiene su propia prueba más abajo.
    arb = cKDTree(V)
    alto = V[np.argmax(V[:, 2])]
    ang = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    objetivo = np.column_stack([alto[0] + 3.5 * np.cos(ang), alto[1] + 3.5 * np.sin(ang),
                                np.full(8, alto[2] - 2.0)])
    clics = V[arb.query(objetivo)[1]].tolist()

    r = m.pedir("margen", malla="001_UpperJawScan", clics=clics)
    ok(r.get("ok"), "traza un margen sobre una arcada real", str(r.get("error"))[:250])
    if r.get("ok"):
        g = r["resultado"]
        ok(g["separacion"]["max_mm"] <= TOLERANCIA_MM,
           f"y la curva NO se despega de la superficie: {g['separacion']['max_mm']*1e6:.1f} nm "
           f"contra {TOLERANCIA_MM*1000:.0f} µm de tolerancia")
        ok(g["aprueba"] and len(g["puntos"]) > 50,
           f"con {len(g['puntos'])} puntos y {g['largo_mm']:.1f} mm de largo")
        ok(len(g["anclajes"]) == 8 and g["enganche_max_mm"] == 0.0,
           "y los 8 anclajes cayeron sobre vértices, sin mover nada",
           f"enganche máximo {g['enganche_max_mm']:.3f} mm")

        # DETERMINISTA. El solver de volteo de aristas no garantiza la geodésica globalmente
        # más corta, así que la curva depende del camino inicial. Mismos anclajes, misma
        # curva: si no, el profesional confirma una y se fabrica otra.
        r2 = m.pedir("margen", malla="001_UpperJawScan", clics=clics)
        ok(r2["ok"] and r2["resultado"]["puntos"] == g["puntos"],
           "y dos corridas con los mismos anclajes dan la MISMA curva")

    # UN CLIC QUE NO CAYÓ SOBRE LA MALLA NO SE ENGANCHA A CIEGAS, Y SE DICE CUÁL FUE.
    #
    # Decir «el clic 3» obliga a contar bolitas en la pantalla; con el índice, la pantalla
    # pinta ESE anclaje. No es un caso raro: un escaneo recortado tiene triángulos
    # alargadísimos en el borde y un clic que roza el contorno cae en el medio de uno.
    lejos = [*clics[:-1], (np.asarray(clics[-1]) + [0, 0, 5.0]).tolist()]
    r = m.pedir("margen", malla="001_UpperJawScan", clics=lejos)
    g = r.get("resultado", {})
    ok(r["ok"] and not g.get("aprueba") and "engancha a ciegas" in g.get("avisos", [""])[0],
       "un clic a 5 mm de la malla se rechaza, no se arrastra al vértice más cercano",
       str(g.get("avisos"))[:140])
    ok(g.get("clic_rechazado") == len(lejos) - 1 and g.get("distancia_mm", 0) > 1.0,
       f"y dice CUÁL fue: el anclaje {g.get('clic_rechazado')}, a "
       f"{g.get('distancia_mm', 0):.2f} mm del vértice más cercano")
    ok(g.get("puntos") == [] and g.get("anclajes") == [],
       "y no devuelve ninguna curva: media curva dibujada se lee como una curva")

    # ══ 7b. EL MARGEN DE APEX (fase 1 de docs/general-apex.md): fijar_margen ══════════════════════════════════
    #
    # La curva la traza el navegador con el código de Apex; el Motor la valida con lo mismo que la geodésica y recién
    # ahí la guarda. Para el navegador, `abrir_malla` deja la malla de trabajo entera como STL.
    ok(bool(ra["resultado"].get("stl")) and os.path.exists(os.path.join(m.salida, ra["resultado"]["stl"])),
       "abrir_malla deja la malla de trabajo como STL para el navegador", str(ra["resultado"].get("stl")))
    curva = (r2.get("resultado") or {}).get("puntos") if r2.get("ok") else None
    if curva:
        rf = m.pedir("fijar_margen", malla="001_UpperJawScan", puntos=curva, anclajes=clics)
        gf = rf.get("resultado", {})
        ok(rf["ok"] and gf.get("aprueba") and gf["procedencia"]["metodo"] == "apex",
           "fijar_margen acepta una curva apoyada en la superficie y dice de dónde vino", str(gf.get("avisos"))[:140])
        ok(gf.get("separacion", {}).get("max_mm", 1) <= TOLERANCIA_MM and gf.get("largo_mm", 0) > 5,
           f"y la mide como a la geodésica: se despega {gf.get('separacion', {}).get('max_mm', 0)*1000:.1f} µm, "
           f"{gf.get('largo_mm', 0):.1f} mm de largo")
        flotando = (np.asarray(curva) + [0, 0, 1.0]).tolist()
        rf2 = m.pedir("fijar_margen", malla="001_UpperJawScan", puntos=flotando, anclajes=clics)
        gf2 = rf2.get("resultado", {})
        ok(rf2["ok"] and not gf2.get("aprueba") and "despega" in (gf2.get("avisos") or [""])[0],
           "y rechaza la misma curva levantada 1 mm: una línea que flota no recorta nada")
        rf3 = m.pedir("fijar_margen", malla="001_UpperJawScan", puntos=curva[:2])
        ok(rf3["ok"] and not rf3["resultado"]["aprueba"], "y con menos de tres puntos se niega")
        # Los MISMOS puntos, apoyados en la malla, con un tercio recorrido al revés: la curva va, vuelve y se cruza. La
        # separación da 0 µm y antes aprobaba; el error salía recién en «Sólido».
        n3 = len(curva) // 3
        ocho = curva[:n3] + curva[n3:2 * n3][::-1] + curva[2 * n3:]
        rf4 = m.pedir("fijar_margen", malla="001_UpperJawScan", puntos=ocho, anclajes=clics)
        gf4 = rf4.get("resultado", {})
        ok(rf4["ok"] and not gf4.get("aprueba") and gf4.get("autocruces", 0) > 0 and "cruza" in (gf4.get("avisos") or [""])[0],
           "y rechaza la misma curva con un tercio al revés: apoyada en la malla, pero cruzada",
           f"{gf4.get('autocruces')} cruces, se despega {gf4.get('separacion', {}).get('max_mm', 0)*1000:.1f} µm")
        # Que la corona encuentre un margen: se vuelve a fijar la buena.
        m.pedir("fijar_margen", malla="001_UpperJawScan", puntos=curva, anclajes=clics)

    # UNA MALLA QUE NO ESTÁ CARGADA LO DICE, Y DICE CÓMO CARGARLA.
    r = m.pedir("margen", malla="no_cargada", clics=clics)
    ok(r["ok"] and not r["resultado"]["aprueba"]
       and "abrir_malla" in r["resultado"]["avisos"][0],
       "y una malla no cargada devuelve una negativa que dice qué hacer, no una excepción")

    # ══ 8. LA CORONA, sobre una PREPARACIÓN REAL del banco ═══════════════════════════════════════════════════
    #
    # Hasta el 05/12 esto corría sobre un anillo inventado en la cara oclusal de un escaneo sano. La colocación
    # medida en el banco (`colocar_por_eje`: contactos de los vecinos, antagonista) se NIEGA ahí —no hay preparación, y
    # habría que escalar la pieza ×0,45—, que es lo correcto. Se prueba sobre lo que la corona es: el muñón 011_16 del
    # banco, con su margen verdadero cargado por `fijar_margen` (el camino del margen de Apex).
    BCOR = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos/011_16")
    if not os.path.isdir(BCOR):
        print(f"\nSIN DATOS: no está {BCOR} — no corren las pruebas de la corona ni del sólido")
    else:
        m.pedir("abrir_malla", ruta=os.path.join(BCOR, "arcada_preparada.stl"))
        m.pedir("abrir_malla", ruta=os.path.join(BCOR, "antagonista.stl"))
        M8 = np.asarray(json.load(open(os.path.join(BCOR, "verdad.json")))["margen_mm"], float)
        rf8 = m.pedir("fijar_margen", malla="arcada_preparada", puntos=M8.tolist())
        ok(rf8["ok"] and rf8["resultado"]["aprueba"], "el margen verdadero del banco se fija sobre la arcada preparada")

        r = m.pedir("corona", malla="arcada_preparada", antagonista="antagonista", fdi=16, giro_grados=0)
        c = r.get("resultado", {})
        ok(r.get("ok") and "escala" in c, "coloca y adapta la corona 16 sobre el muñón del banco", str(c.get("avisos"))[:250])
        if "escala" in c:
            centro_ant = np.asarray(trimesh.load(os.path.join(BCOR, "antagonista.stl"), process=True).vertices, float).mean(0)
            hacia = centro_ant - M8.mean(0)
            ok(float(np.dot(c["oclusal"], hacia / np.linalg.norm(hacia))) > 0,
               "y la dirección oclusal apunta al antagonista, no al azar", f"oclusal {np.round(c['oclusal'], 2)}")
            es = c.get("escalas") or {}
            ok(set(es) == {"md", "vl", "og"} and abs(np.prod(list(es.values())) ** (1 / 3) - c["escala"]) < 1e-3,
               "y devuelve la escala POR EJE (la media sola hacía parecer chica una corona del tamaño del diente)", str(es))
            ok(c["desplazamiento_oclusal_mm"] <= 0.01, "y la adaptación NO toca la cara oclusal",
               f"{c['desplazamiento_oclusal_mm']*1000:.1f} µm")
            ok(c["ajuste_cervical_mm"] <= c["ajuste_cervical_antes_mm"],
               f"y no aleja la pared del margen: máx {c['ajuste_cervical_mm']*1000:.0f} µm contra "
               f"{c['ajuste_cervical_antes_mm']*1000:.0f} sin adaptar ({c['sectores_medidos']}/72 sectores)")
            ok(os.path.exists(os.path.join(SALIDA, c["archivo"])), f"y escribe la corona para ver: {c['archivo']}")

            # CONTRAPRUEBA DEL MARCO LOCAL: la misma colocación en el marco del paciente (sin llevar el margen a +Z
            # oclusal) no falla en silencio: da peor o se niega.
            from adaptar_corona import adaptar_franja_cervical, separacion_al_margen  # noqa: E402
            from colocar_corona import CONTACTO_JUSTO, colocar_por_eje  # noqa: E402
            try:
                cp = colocar_por_eje(16, M8, c["oclusal"], [1.0, 0.0, 0.0], CONTACTO_JUSTO)
                ap = adaptar_franja_cervical(cp.vertices, cp.caras, M8)
                sp = separacion_al_margen(ap.vertices, M8)
                peor = sp["max_mm"] > c["ajuste_cervical_mm"]
                detalle = f"{sp['max_mm']*1000:.0f} µm contra {c['ajuste_cervical_mm']*1000:.0f}"
            except ValueError as e:
                peor, detalle = True, f"ni siquiera corre: {e}"[:120]
            ok(peor, "contraprueba: sin el marco local el ajuste empeora", detalle)

        # ══ 8b. EL SÓLIDO (fase 2 de docs/general-apex.md): medir_solido ═══════════════════════════════════
        #
        # La cáscara la arma Apex en el navegador; acá se prueba que el Motor la MIDA. Como sólido de prueba va la
        # corona misma (cerrada, sin hueco): el muñón queda adentro del material, así que tiene que informarse
        # PENETRACIÓN y no aprobar. Lo que la pantalla muestra es lo medido acá, nunca el espaciador declarado.
        if "stl" in c and os.path.exists(os.path.join(m.salida, c["stl"])):
            ok(True, "la corona deja su STL entero para la cáscara de Apex", c["stl"])
            cm = trimesh.load(os.path.join(m.salida, c["stl"]), process=True)
            rs = m.pedir("medir_solido", malla="arcada_preparada", posiciones=cm.vertices.ravel().tolist(),
                         indices=cm.faces.ravel().tolist(), oclusal=c["oclusal"], espaciador_mm=0.06, rampa_mm=1.0,
                         auditoria={"valida_para_produccion": True}, fuente="prueba")
            gs = rs.get("resultado", {})
            ok(rs.get("ok") and "cierre_margen" in gs and gs.get("archivo", "").endswith(".drc")
               and os.path.exists(os.path.join(m.salida, gs.get("stl", "-"))),
               "medir_solido mide el cierre al margen y deja la vista y el STL del sólido", str(gs.get("avisos"))[:160])
            ok("cemento" in gs and gs.get("penetracion_pct", 0) > 50 and not gs.get("aprueba"),
               f"un sólido sin hueco no se aprueba: el muñón queda adentro del material "
               f"({gs.get('penetracion_pct', 0):.0f} % de los puntos)")
            # y DÓNDE: hasta 50 puntos sobre la arcada, adentro del muñón (alto sobre el margen entre 0 y el del muñón)
            pd_ = gs.get("penetra_donde", {})
            _pp = np.asarray(pd_.get("puntos", []), float).reshape(-1, 3)
            _al = np.asarray(pd_.get("alto_sobre_margen_mm", []), float)
            _arc_prep = trimesh.load(os.path.join(BCOR, "arcada_preparada.stl"), process=True)
            _dd = trimesh.proximity.closest_point(_arc_prep, _pp)[1] if len(_pp) else np.array([1.0])
            ok(0 < len(_pp) <= 51 and len(_al) == len(_pp) and float(_dd.max()) < 1e-3
               and (_al > 0).all() and (_al <= pd_.get("alto_munon_mm", 0) + 1e-6).all(),
               "y dice dónde: puntos sobre el muñón de la arcada, con su alto sobre el margen",
               f"{len(_pp)} puntos, alto {_al.min() if len(_al) else 0:.2f}–{_al.max() if len(_al) else 0:.2f} de {pd_.get('alto_munon_mm')} mm")
            # el muñón que se mide es el CORTADO por el margen (`munon`), no el cilindro del margen proyectado: entre dos pilares
            # contiguos la proyección agarraba superficie sin tallar (015 26-27, 11/12)
            ok(gs.get("munon_por") == "corte por el margen", "el muñón medido sale del corte por el margen", str(gs.get("munon_por")))
            # EL ESPESOR, CONTRA UN VALOR CONOCIDO: una esfera de 4 mm (externa) y otra de 3,7 concéntrica (intradós, caras
            # dadas vuelta), 5 mm por encima del margen sobre la oclusal. El espesor vale 0,3 mm EN TODOS LADOS (con una
            # corona corrida por su normal no: en las fisuras la superficie corrida se cruza y queda más fina).
            # Con mínimo 0,6 no aprueba y lo dice; con 0,2 no hay puntos por debajo.
            ce = M8.mean(0) + 5.0 * np.asarray(c["oclusal"], float)
            ex, it = trimesh.creation.icosphere(4, 4.0), trimesh.creation.icosphere(4, 3.7)
            Vs = np.vstack([ex.vertices, it.vertices]) + ce
            Fs = np.vstack([ex.faces, it.faces[:, ::-1] + len(ex.vertices)])
            ext = [1] * len(ex.vertices) + [0] * len(it.vertices)
            base = dict(malla="arcada_preparada", posiciones=Vs.ravel().tolist(), indices=Fs.ravel().tolist(),
                        oclusal=c["oclusal"], espaciador_mm=0.06, rampa_mm=1.0, externos=ext, fuente="prueba")
            g6 = m.pedir("medir_solido", espesor_minimo_mm=0.6, **base).get("resultado", {})
            e6 = g6.get("espesor", {})
            ok(abs(e6.get("min_mm", 0) - 0.3) < 0.01 and abs(e6.get("p1_mm", 0) - 0.3) < 0.01 and e6.get("bajo_minimo", 0) > 0 and not g6.get("aprueba")
               and any("espesor baja" in x for x in g6.get("avisos", [])),
               f"espesor de valor conocido: mide {e6.get('min_mm', 0)*1000:.1f} µm (mínimo) sobre 300, y contra 600 no aprueba "
               f"({e6.get('bajo_minimo')} puntos debajo)")
            g2 = m.pedir("medir_solido", espesor_minimo_mm=0.2, **base).get("resultado", {})
            ok(g2.get("espesor", {}).get("bajo_minimo") == 0, "contraprueba: contra 200 µm no queda ningún punto debajo")
            # POR ZONA: 250 µm en las paredes + 100 de incremento en el tercio oclusal (desde los 6 mm sobre el margen;
            # la esfera llega a 9). La misma cáscara de 300: abajo del mínimo SÓLO en el tercio oclusal
            gz = m.pedir("medir_solido", espesor_minimo_mm=0.25, espesor_incremento_oclusal_mm=0.1, **base).get("resultado", {})
            ez = gz.get("espesor", {})
            ok(ez.get("oclusal", {}).get("bajo_minimo", 0) > 0 and ez.get("axial", {}).get("bajo_minimo") == 0
               and abs(ez.get("oclusal", {}).get("minimo_mm", 0) - 0.35) < 1e-6 and not gz.get("aprueba")
               and any("del tercio oclusal o incisal" in x for x in gz.get("avisos", []))
               and not any("de las paredes" in x for x in gz.get("avisos", [])),
               "espesor por zona: el tercio oclusal pide 350 µm y no llega; las paredes con 250 sí, y el aviso dice dónde",
               f"oclusal {ez.get('oclusal')} · axial {ez.get('axial')}")
            # EL LUGAR PARA LA CORONA (falta de reducción): en 011_16 el muñón queda a ~1,52 mm del antagonista donde
            # rige el mínimo. Con 60 µm de cemento + 1,5 de espesor (1,56) falta lugar y lo dice; con 1,4 (1,46) no
            lu = m.pedir("medir_solido", espesor_minimo_mm=1.5, **base).get("resultado", {})
            ln = m.pedir("medir_solido", espesor_minimo_mm=1.4, **base).get("resultado", {})
            hl = lu.get("lugar_corona", {})
            ok(hl.get("puntos_cortos", 0) > 0 and 1.46 < hl.get("min_mm", 0) < 1.56
               and any("falta reducción en la preparación" in x for x in lu.get("avisos", [])),
               f"falta de reducción: el muñón queda a {hl.get('min_mm', 0):.2f} mm del antagonista y el material pide 1,56; lo dice")
            ok(ln.get("lugar_corona", {}).get("puntos_cortos") == 0 and not any("falta reducción" in x for x in ln.get("avisos", [])),
               "contraprueba: con 1,46 mm pedidos cabe y no hay aviso")
            # junto al margen, con la franja declarada: lo que arriba no se mira (de la curva a rampa + 0,5 mm). En este
            # molar ahí hay de 1,78 mm para arriba hasta el antagonista: con 2,5 en la curva (baja a 1,4 a 3 mm) falta;
            # con 0,05, no. El 2,5 no es clínico: es el valor que tiene que hacer saltar el aviso con este lugar medido
            fl = m.pedir("medir_solido", espesor_minimo_mm=1.4, franja_margen={"minimo_mm": 2.5, "transicion_mm": 3.0, "fuente": "prueba"}, **base).get("resultado", {})
            fc = m.pedir("medir_solido", espesor_minimo_mm=1.4, franja_margen={"minimo_mm": 0.05, "transicion_mm": 3.0, "fuente": "prueba"}, **base).get("resultado", {})
            hf_ = fl.get("lugar_corona", {}).get("franja", {})
            ok(hf_.get("puntos", 0) > 0 and hf_.get("puntos_cortos", 0) > 0 and hf_["min_mm"] < hf_["pide_mm"]
               and any("falta reducción junto al margen" in x for x in fl.get("avisos", []))
               and fl["lugar_corona"]["puntos_cortos"] == 0,
               "falta de reducción JUNTO AL MARGEN: con la franja declarada se mira de la curva a rampa + 0,5 mm y lo dice "
               "aparte (arriba, con 1,4, sigue cabiendo)", f"{hf_}")
            ok(fc.get("lugar_corona", {}).get("franja", {}).get("puntos_cortos") == 0
               and not any("falta reducción junto al margen" in x for x in fc.get("avisos", [])) and "franja" not in ln.get("lugar_corona", {}),
               "contraprueba: con 0,05 en la curva cabe; y sin franja declarada no se mira ahí",
               f"{fc.get('lugar_corona', {}).get('franja')}")
            gz0 = m.pedir("medir_solido", espesor_minimo_mm=0.25, **base).get("resultado", {})
            ok(gz0.get("espesor", {}).get("bajo_minimo") == 0, "contraprueba: sin incremento, el mismo mínimo de 250 no deja puntos debajo")
            # LA FRANJA JUNTO AL MARGEN, contra el mismo espesor conocido: una cáscara de 0,3 mm cuyo radio es el del margen y
            # que pasa por él (centro 0,5 mm sobre su centroide): tiene puntos externos desde la curva hacia arriba. Sin
            # franja declarada se saltean los de menos de rampa + 0,5 mm; declarada, se miden desde la rampa con el mínimo
            # que sube en línea recta hasta el general
            _oc = np.asarray(c["oclusal"], float); _c0 = M8.mean(0)
            _rr = float(np.linalg.norm((M8 - _c0) - np.outer((M8 - _c0) @ _oc, _oc), axis=1).mean())
            exf, itf = trimesh.creation.icosphere(5, _rr), trimesh.creation.icosphere(5, _rr - 0.3)
            Vf = np.vstack([exf.vertices, itf.vertices]) + _c0 + 0.5 * _oc
            basef = dict(base, posiciones=Vf.ravel().tolist(),
                         indices=np.vstack([exf.faces, itf.faces[:, ::-1] + len(exf.vertices)]).ravel().tolist(),
                         externos=[1] * len(exf.vertices) + [0] * len(itf.vertices), espesor_minimo_mm=0.25)
            f0 = m.pedir("medir_solido", **basef).get("resultado", {})
            f5 = m.pedir("medir_solido", franja_margen={"minimo_mm": 0.5, "transicion_mm": 3.0, "fuente": "prueba"}, **basef).get("resultado", {})
            fm = f5.get("espesor", {}).get("franja_margen", {})
            ok("franja_margen" not in f0.get("espesor", {}) and f0.get("espesor", {}).get("bajo_minimo") == 0
               and fm.get("puntos", 0) > 0 and f5["espesor"]["puntos"] > f0["espesor"]["puntos"]
               and fm.get("bajo_minimo", 0) > 0 and abs((fm.get("min_mm") or 0) - 0.3) < 0.01 and not f5.get("aprueba")
               and any("junto al margen el espesor baja" in x for x in f5.get("avisos", [])),
               "franja junto al margen: declarada, se miden los puntos que antes se salteaban, y con 500 µm junto a la curva "
               "la cáscara de 300 no llega (sin declararla, nada debajo)",
               f"puntos {f0.get('espesor', {}).get('puntos')} → {f5.get('espesor', {}).get('puntos')} · {fm}")
            f28 = m.pedir("medir_solido", franja_margen={"minimo_mm": 0.28, "transicion_mm": 3.0, "fuente": "prueba"}, **basef).get("resultado", {})
            ok(f28.get("espesor", {}).get("franja_margen", {}).get("bajo_minimo") == 0
               and not any("junto al margen" in x for x in f28.get("avisos", [])),
               "contraprueba: con 280 µm junto a la curva (sube hasta 250) la cáscara de 300 entra entera")
            fsf = m.pedir("medir_solido", franja_margen={"minimo_mm": 0.5, "transicion_mm": 3.0}, **basef).get("resultado", {})
            ok(not fsf.get("aprueba") and "fuente" in fsf.get("avisos", [""])[0],
               "y sin fuente el mínimo junto al margen no se usa: se niega")
            gzr = m.pedir("medir_solido", espesor_minimo_mm=0.25, espesor_incremento_oclusal_mm=-0.1, **base).get("resultado", {})
            ok(not gzr.get("aprueba") and "fuera de rango" in gzr.get("avisos", [""])[0], "un incremento negativo se niega")
            # DÓNDE CAE UNA RENDIJA: el vértice más alto de la esfera externa (9 mm sobre el margen, tercio oclusal desde
            # los 6) y uno del ecuador (5 mm: pared) corridos 0,6 mm sobre la superficie (las aristas miden ~0,25) dan
            # vuelta su abanico; cada una se tiene que decir en su lugar
            oc_ = np.asarray(c["oclusal"], float) / np.linalg.norm(c["oclusal"])
            tg = np.cross(oc_, [1.0, 0, 0]) if abs(oc_[0]) < 0.9 else np.cross(oc_, [0, 1.0, 0])
            tg /= np.linalg.norm(tg)
            # (en el ecuador lo tangente es el eje: corrido hacia apical, queda a 4,4 mm)
            for nombre_, idx, hacia, clave in (("del tercio oclusal", int(np.argmax(ex.vertices @ oc_)), tg, "oclusal"),
                                               ("de la pared", int(np.argmin(np.abs(ex.vertices @ oc_))), -oc_, "axial")):
                Vr = Vs.copy()
                Vr[idx] += 0.6 * hacia
                gr = m.pedir("medir_solido", espesor_minimo_mm=0.2, **{**base, "posiciones": Vr.ravel().tolist()}).get("resultado", {})
                dd = gr.get("rendijas_donde", {})
                ok(gr.get("rendijas", 0) > 0 and dd.get(clave) == gr.get("rendijas") and gr.get("rendijas_en_margen") == 0,
                   f"una rendija plegada {nombre_} de la cara externa se dice en su lugar", f"{gr.get('rendijas')} rendijas · {dd}")
            ok("penetracion_max_mm" in g6.get("antagonista", {}),
               f"y mide el antagonista DESPUÉS de la cáscara: se mete {g6.get('antagonista', {}).get('penetracion_max_mm', 0)*1000:.0f} µm")
            # ADENTRO DEL ANTAGONISTA NO APRUEBA: la misma esfera centrada sobre la superficie del antagonista (se mete
            # ~4 mm) y, de contraprueba, corrida 10 mm hacia apical (no lo toca: sin aviso)
            Va = np.asarray(trimesh.load(os.path.join(BCOR, "antagonista.stl"), process=True).vertices, float)
            sobre = Va[np.argmin(np.linalg.norm(Va - ce, axis=1))]
            lejos = M8.mean(0) - 10.0 * np.asarray(c["oclusal"], float)
            ga, gl = ({**base, "posiciones": (Vs - ce + q).ravel().tolist()} for q in (sobre, lejos))
            ra = m.pedir("medir_solido", espesor_minimo_mm=0.2, **ga).get("resultado", {})
            rl = m.pedir("medir_solido", espesor_minimo_mm=0.2, **gl).get("resultado", {})
            pa = ra.get("antagonista", {}).get("penetracion_max_mm", 0)
            ok(pa > 1.0 and not ra.get("aprueba") and any("en el antagonista" in x for x in ra.get("avisos", [])),
               f"la cáscara adentro del antagonista no aprueba y lo dice: se mete {pa:.2f} mm")
            ok(rl.get("antagonista", {}).get("penetracion_max_mm", 1) <= 0.02 and not any("en el antagonista" in x for x in rl.get("avisos", [])),
               f"contraprueba: lejos del antagonista no hay aviso ({rl.get('antagonista')})")
        else:
            ok(False, "la corona deja su STL entero para la cáscara de Apex", str(c.get("stl")))
        # ══ 8c. LA OCLUSIÓN (fase 3 de docs/general-apex.md): ajustar contra antagonista y vecinos ═══════════
        #
        # Sobre la corona de 8. La contraprueba es INDEPENDIENTE del ajuste: `contactos.medir` sobre la corona antes y
        # después. Antes penetra al antagonista (la colocación deja hasta PENETRACION_OCLUSAL por encima, a propósito);
        # después tiene que quedar a la distancia buscada (0: contacto justo) y no más lejos de lo que estaba el contacto.
        # `sin_vecino` (el lado del póntico en un pilar de puente): ese lado no se ajusta y lo dice. Va ANTES del ajuste
        # de abajo, que es el que queda para el sólido. Contraprueba: el de abajo, sin declarar, encuentra los dos
        rsv = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05,
                      sin_vecino=["mesial"], fuente="prueba del servidor: contacto justo (los del arnés del banco)").get("resultado", {})
        ok(rsv.get("vecinos") == ["distal"] and any("declarado sin vecino" in x for x in rsv.get("avisos", []))
           and not any("no hay vecino mesial" in x for x in rsv.get("avisos", [])),
           "sin vecino declarado por mesial (póntico): sólo se ajusta el distal y lo dice", str(rsv.get("vecinos")))
        rsx = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05,
                      sin_vecino=["vestibular"], fuente="prueba").get("resultado", {})
        ok(not rsx.get("aprueba") and "sin_vecino" in str(rsx.get("avisos")), "y un lado que no es mesial ni distal se niega")
        ro = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05,
                     fuente="prueba del servidor: contacto justo (los del arnés del banco)")
        go = ro.get("resultado", {})
        ok(ro.get("ok") and "medidas" in go and os.path.exists(os.path.join(m.salida, go.get("stl", "-"))),
           "oclusion ajusta la corona y deja su STL para el sólido", str(go.get("avisos"))[:200])
        if "medidas" in go:
            from contactos import medir as medir_contacto  # noqa: E402
            V8 = trimesh.load(os.path.join(BCOR, "antagonista.stl"), process=True)
            antes = medir_contacto(*(lambda q: (q.vertices, q.faces))(trimesh.load(os.path.join(m.salida, c["stl"]), process=True)),
                                   V8.vertices, V8.faces)
            despues = medir_contacto(*(lambda q: (q.vertices, q.faces))(trimesh.load(os.path.join(m.salida, go["stl"]), process=True)),
                                     V8.vertices, V8.faces)
            ok(antes.penetracion_max_mm > 0.05 and despues.penetracion_max_mm <= 0.02,
               f"contraprueba independiente: penetraba {antes.penetracion_max_mm:.3f} mm al antagonista, queda "
               f"{despues.penetracion_max_mm:.3f}")
            ok(despues.contacto_mm2 > 0, f"y sigue en contacto ({despues.contacto_mm2:.1f} mm²): no se recortó de más")
            ok(go.get("vecinos") == ["distal", "mesial"], "encuentra los dos vecinos en la arcada real, sin el banco",
               str(go.get("vecinos")))
            ok(go["contraprueba_antagonista"].get("penetracion_max_mm", 1) <= 0.02,
               "y la contraprueba que devuelve el Motor dice lo mismo", str(go["contraprueba_antagonista"]))
            # VARIAS PIEZAS: una corona nueva en el 15 (la misma del 16 corrida hacia mesial hasta pisarla ~0,3 mm). El
            # 16 se ajusta contra ella, no contra el muñón del escaneo, y deja de pisarla; ella no se toca
            pm, pd = (np.asarray(c["contactos"][k]["punto"], float) for k in ("mesial", "distal"))
            d_md = pm - pd
            q16 = trimesh.load(os.path.join(m.salida, go["stl"]), process=True)
            # corrida hasta que su cara distal pase 0,3 mm la mesial del 16 EN LA ZONA DE CONTACTO (pisa 0,16 medido): los extremos se
            # miden a menos de 2 mm de cada punto de contacto. Con la distancia entre contactos (la biblioteca modelada los
            # tiene en los extremos, como el diente) no la pisaba nada; con el ancho de toda la corona, la pisaba en el
            # cuello, que es la zona protegida junto al margen y no se toca (12/12)
            u_md = d_md / np.linalg.norm(d_md)
            Q16 = np.asarray(q16.vertices)
            junto = lambda p: Q16[np.linalg.norm(Q16 - p, axis=1) < 2.0] @ u_md  # noqa: E731
            V15 = Q16 + u_md * (float(junto(pm).max() - junto(pd).min()) - 0.3)
            # cuánto se mete en el 15: distancia con signo (positiva adentro) de los vértices que están cerca de él (el número
            # de giro de `contactos.medir` sobre dos mallas cerradas enteras pide gigas)
            m15 = trimesh.Trimesh(V15, q16.faces, process=False)
            from scipy.spatial import cKDTree as _Arbol  # noqa: E402

            def mete(Q):
                cerca = _Arbol(V15).query(Q, distance_upper_bound=1.5)[0] < 1.5
                return float(max(0.0, trimesh.proximity.signed_distance(m15, Q[cerca]).max())) if cerca.any() else 0.0
            pisa = mete(np.asarray(q16.vertices))
            rv = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05,
                         fuente="prueba del servidor: contacto justo",
                         vecinas_nuevas=[{"fdi": 15, "posiciones": V15.ravel().tolist(), "indices": np.asarray(q16.faces).ravel().tolist()}])
            gv = rv.get("resultado", {})
            if "stl" in gv:
                q2 = trimesh.load(os.path.join(m.salida, gv["stl"]), process=True)
                queda = mete(np.asarray(q2.vertices))
                ok(gv.get("vecinas_nuevas") == [{"fdi": 15, "lado": "mesial"}] and pisa > 0.1 and queda <= 0.03,
                   f"varias piezas: con un 15 nuevo que pisaba {pisa:.2f} mm, el 16 se ajusta contra él (mesial) y queda en {queda:.3f}",
                   str(gv.get("vecinas_nuevas")) + " " + str(gv.get("avisos"))[:160])
            else:
                ok(False, "varias piezas: la oclusión con un 15 nuevo", str(gv.get("avisos"))[:200])
            # RESTAURACIONES ENFRENTADAS: una «corona nueva de enfrente» (una esfera de radio 2) que se mete 0,3 mm en la
            # cúspide más cercana al antagonista. El 16 se ajusta contra la unión escaneo + esfera y deja de pisarla; la
            # contraprueba (distancia con signo, independiente) dice lo mismo que el Motor
            _ar = _Arbol(V8.vertices)
            p_c = np.asarray(q16.vertices)[int(np.argmin(_ar.query(np.asarray(q16.vertices))[0]))]
            u_ = p_c - np.asarray(q16.vertices).mean(0); u_ /= np.linalg.norm(u_)
            esf = trimesh.creation.icosphere(subdivisions=4, radius=2.0); esf.apply_translation(p_c + u_ * 1.7)
            def mete_esf(Q):
                Q = np.asarray(Q)[_Arbol(esf.vertices).query(np.asarray(Q), distance_upper_bound=1.5)[0] < 1.5]
                return float(max(0.0, trimesh.proximity.signed_distance(esf, Q).max())) if len(Q) else 0.0
            pisa_e = mete_esf(q16.vertices)
            re_ = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05,
                          fuente="prueba del servidor: contacto justo", vecinas_nuevas=[],
                          antagonistas_nuevas=[{"fdi": 46, "posiciones": np.asarray(esf.vertices).ravel().tolist(),
                                                "indices": np.asarray(esf.faces).ravel().tolist()}])
            ge_ = re_.get("resultado", {})
            if "stl" in ge_:
                queda_e = mete_esf(trimesh.load(os.path.join(m.salida, ge_["stl"]), process=True).vertices)
                ce_ = (ge_.get("enfrentadas") or [{}])[0]
                # y no se recortó de más: sigue tocando la unión (la esfera o el escaneo)
                toca_e = ((ge_.get("medidas") or {}).get("obstaculos") or {}).get("antagonista", {}).get("contacto_mm2", 0)
                ok(pisa_e > 0.2 and queda_e <= 0.03 and ce_.get("fdi") == 46 and abs(ce_.get("penetracion_max_mm", 9) - queda_e) <= 0.01
                   and toca_e > 0,
                   f"restauraciones enfrentadas: un 46 nuevo que la corona pisaba {pisa_e:.2f} mm queda en {queda_e:.3f} "
                   f"(el Motor mide {ce_.get('penetracion_max_mm')}) y sigue en contacto ({toca_e} mm²)", str(ge_.get("avisos"))[:200])
            else:
                ok(False, "restauraciones enfrentadas: la oclusión con un 46 nuevo", str(ge_.get("avisos"))[:200])
            # ELEGIR QUIÉN SE RECORTA: «mitad» deja la mitad de lo que se pisaban (la saca el 46 después); «la otra» no
            # recorta esta contra el 46 (se sigue metiendo, aprueba igual y lo dice)
            _an = [{"fdi": 46, "posiciones": np.asarray(esf.vertices).ravel().tolist(), "indices": np.asarray(esf.faces).ravel().tolist()}]
            _base = dict(malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05,
                         fuente="prueba del servidor: contacto justo", vecinas_nuevas=[], antagonistas_nuevas=_an)
            gm_ = m.pedir("oclusion", enfrentadas_modo="mitad", **_base).get("resultado", {})
            # se lee ya: la corrida siguiente escribe el mismo archivo
            qm_ = mete_esf(trimesh.load(os.path.join(m.salida, gm_["stl"]), process=True).vertices) if "stl" in gm_ else -1
            go_ = m.pedir("oclusion", enfrentadas_modo="la otra", **_base).get("resultado", {})
            gx_ = m.pedir("oclusion", enfrentadas_modo="las dos", **_base).get("resultado", {})
            em_, eo_ = (gm_.get("enfrentadas") or [{}])[0], (go_.get("enfrentadas") or [{}])[0]
            ok(qm_ <= em_.get("deja_mm", 0) + 0.03 and qm_ >= em_.get("deja_mm", 0) - 0.15 and abs(qm_ - em_.get("penetracion_max_mm", 9)) <= 0.01
               and em_.get("deja_mm", 0) > 0.1 and gm_.get("aprueba")
               and any("a propósito" in x for x in gm_.get("avisos", [])),
               f"«mitad»: se pisaban {em_.get('antes_mm')} mm y quedan {qm_:.3f} (la mitad: {em_.get('deja_mm')}); aprueba y avisa que falta el 46",
               str(gm_.get("avisos"))[:160])
            ok(eo_.get("penetracion_max_mm", 0) > 0.5 * eo_.get("antes_mm", 9) and go_.get("aprueba") is not None
               and abs(eo_.get("deja_mm", 0) - eo_.get("antes_mm", 1)) < 1e-6 and not gx_.get("aprueba") and "«las dos»" in gx_.get("avisos", [""])[0],
               f"«la otra»: esta no se recorta contra el 46 (sigue metida {eo_.get('penetracion_max_mm')} de {eo_.get('antes_mm')}); un modo inventado se niega",
               str(go_.get("avisos"))[:160])
        # LA IMPRONTA DINÁMICA por el cable, sobre 011 (las dos arcadas completas): el antagonista en cada paso de la
        # lateralidad derecha y la protrusión; después, el articulador otra vez con la corona ajustada (la contraprueba
        # que devuelve el Motor) no encuentra interferencia
        rdn = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05, fuente="prueba",
                      dinamico={"en": "maxilar", "montaje": {"lado_bonwill_mm": 101.6, "angulo_balkwill_grados": 26.0, "fuente": "x"},
                                "condilos": {"izquierdo": {"guia_grados": 30, "bennett_grados": 15},
                                             "derecho": {"guia_grados": 30, "bennett_grados": 15}, "fuente": "x"},
                                "recorridos": {"lateral_derecha": 2.0, "protrusion": 2.0}, "paso_mm": 1.0})
        dn_ = (rdn.get("resultado") or {}).get("dinamico") or {}
        ok(rdn.get("ok") and dn_.get("poses") == 4 and dn_.get("interferencia_despues_mm") is not None
           and max(dn_["interferencia_despues_mm"].values()) <= 0.02,
           "oclusión con impronta dinámica en 011: 4 poses del movimiento y, después, sin interferencia",
           f"{str(rdn.get('error'))[:200] if not rdn.get('ok') else dn_} · {str((rdn.get('resultado') or {}).get('avisos'))[:120]}")
        # EL MOVIMIENTO REGISTRADO por el cable: la protrusión del articulador de recién, escrita como el CSV de un
        # registrador (tiempo y matriz 3×4 por fila), entra por `dinamico.registro` en vez del articulador
        from articulador import condilos as _co_, montaje as _mo_, recorrer as _rec_
        _A_ = trimesh.load(os.path.join(BCOR, "arcada_preparada.stl"), process=True)
        _N_ = trimesh.load(os.path.join(BCOR, "antagonista.stl"), process=True)
        _mt_ = _mo_(np.asarray(_A_.vertices), np.asarray(_A_.faces), np.asarray(_N_.vertices), np.asarray(_N_.faces), 101.6, 26.0, "x")
        _pc_ = {"guia_grados": 30, "bennett_grados": 15}
        _mats_ = _rec_(np.asarray(_A_.vertices), np.asarray(_A_.faces), np.asarray(_N_.vertices), np.asarray(_N_.faces), _mt_,
                       _co_(_pc_, dict(_pc_), "x"), {"protrusion": 2.0}, paso_mm=0.25)["movimientos"]["protrusion"]["matrices"]
        _csv_ = "t,m11,m12,m13,m14,m21,m22,m23,m24,m31,m32,m33,m34\n" + "\n".join(
            ",".join(f"{v:.6f}" for v in [0.01 * k, *T[:3].ravel()]) for k, T in enumerate(_mats_))
        rrg = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05, fuente="prueba",
                      dinamico={"en": "maxilar", "registro": {"texto": _csv_, "formato": "csv", "paso_mm": 0.5}})
        dg_ = (rrg.get("resultado") or {}).get("dinamico") or {}
        ok(rrg.get("ok") and dg_.get("registrado") and dg_.get("poses", 0) >= 2 and dg_.get("interferencia_despues_mm") is not None
           and max(dg_["interferencia_despues_mm"].values()) <= 0.02,
           f"oclusión con el movimiento registrado (protrusión de 2 mm en {len(_mats_)} cuadros): {dg_.get('poses')} poses y, después, sin interferencia",
           f"{str(rrg.get('error'))[:200] if not rrg.get('ok') else dg_} · {str((rrg.get('resultado') or {}).get('avisos'))[:120]}")
        rgx = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05, fuente="prueba",
                      dinamico={"en": "maxilar", "registro": {"texto": _csv_.replace("1.000000", "1.020000", 1), "formato": "csv"}})
        ok(rgx.get("ok") and not rgx["resultado"]["aprueba"] and "no es un movimiento rígido" in rgx["resultado"]["avisos"][-1],
           "un registro con escala se niega y lo dice", str((rgx.get("resultado") or {}).get("avisos"))[-120:])
        rn = m.pedir("oclusion", malla="arcada_preparada", antagonista_mm=0.0, vecino_mm=0.0, entrada_vecino_mm=0.05)
        ok(rn["ok"] and not rn["resultado"]["aprueba"] and "no declaran de dónde salen" in rn["resultado"]["avisos"][0],
           "sin fuente de las distancias se niega: deciden si se puede morder")
        rn = m.pedir("oclusion", malla="antagonista", fuente="prueba")
        ok(rn["ok"] and not rn["resultado"]["aprueba"] and "no hay corona" in rn["resultado"]["avisos"][0],
           "y sin corona dice qué falta")

        # LOS CONTACTOS MARCADOS A MANO (botones M y D del paso «Corona»): en coordenadas del escaneo, vuelven en
        # `contactos` con su origen. Marcados donde el Motor los dedujo, la corona sale igual; cambiados de botón no se usan.
        cc = c.get("contactos") or {}
        if cc.get("mesial", {}).get("punto") and cc.get("distal", {}).get("punto"):
            rk = m.pedir("corona", malla="arcada_preparada", antagonista="antagonista", fdi=16, giro_grados=0,
                         contacto_mesial=cc["mesial"]["punto"], contacto_distal=cc["distal"]["punto"]).get("resultado", {})
            ok({k: (rk.get("contactos") or {}).get(k, {}).get("origen") for k in ("mesial", "distal")} == {"mesial": "clic", "distal": "clic"}
               and abs(rk.get("escalas", {}).get("md", 0) - c["escalas"]["md"]) < 1e-3,
               "los contactos marcados donde estaban los deducidos vuelven como «clic» y dan el mismo ancho MD",
               f"{rk.get('escalas')} contra {c.get('escalas')}")
            rx = m.pedir("corona", malla="arcada_preparada", antagonista="antagonista", fdi=16, giro_grados=0,
                         contacto_mesial=cc["distal"]["punto"], contacto_distal=cc["mesial"]["punto"]).get("resultado", {})
            ok({k: (rx.get("contactos") or {}).get(k, {}).get("origen") for k in ("mesial", "distal")} == {"mesial": "vecino", "distal": "vecino"}
               and any("no cae del lado" in a for a in rx.get("avisos", [])),
               "contraprueba: cambiados de botón no se usan y la corona lo dice", str(rx.get("avisos"))[:200])
        else:
            ok(False, "la corona devuelve los dos contactos deducidos en coordenadas del escaneo", str(cc))

        rs = m.pedir("medir_solido", malla="no_cargada", posiciones=[0, 0, 0], indices=[0, 0, 0], oclusal=[0, 0, 1])
        ok(rs["ok"] and not rs["resultado"]["aprueba"], "medir_solido sin malla o sin margen se niega y dice qué falta")

        # ══ 8b'. LA CARILLA EN «SÓLIDO»: medir_solido con tipo «carilla» ═══════════════════════════════════════
        # La preparación: el plano z = 0 con una ventana de radio 3 hundida 0,5 mm (chaflán de cuarto de círculo de radio
        # 0,5 desde el borde), la de `Geometria/examples/carilla_analitica.rs`. La carilla de valor conocido: afuera el
        # plano z = 0, adentro la ventana más el cemento (0,020 en el margen → 0,045 a la rampa de 1 mm), cerrando en el
        # anillo del margen. El muñón de una carilla es la ventana: con el criterio de la corona (lo que sube por encima del
        # margen) no queda ningún punto que medir.
        def hondura(r):
            d = 3.0 - r
            return np.where(d <= 0, 0.0, np.where(d >= 0.5, 0.5, np.sqrt(np.clip(0.25 - (0.5 - d) ** 2, 0, None))))
        g = np.linspace(-8, 8, 161)
        X, Y = np.meshgrid(g, g)
        Vp = np.c_[X.ravel(), Y.ravel(), -hondura(np.hypot(X, Y)).ravel()]
        idp = np.arange(161 * 161).reshape(161, 161)
        Fp = np.vstack([np.c_[idp[:-1, :-1].ravel(), idp[1:, :-1].ravel(), idp[1:, 1:].ravel()],
                        np.c_[idp[:-1, :-1].ravel(), idp[1:, 1:].ravel(), idp[:-1, 1:].ravel()]])
        dprep = tempfile.mkdtemp()
        trimesh.Trimesh(Vp, Fp, process=False).export(os.path.join(dprep, "prep_carilla.stl"))
        m.pedir("abrir_malla", ruta=os.path.join(dprep, "prep_carilla.stl"))
        nt, nr = 144, 40
        ang = 2 * np.pi * np.arange(nt) / nt

        def cascara(Rm):
            """La carilla con el margen en el círculo de radio `Rm`; afuera de r = 3 no hay tallado: ahí el intradós queda
            a 2 µm del diente (la pared mínima de `carilla.rs`), el borde en filo."""
            radios = Rm * (1 - (1 - np.arange(1, nr) / nr) ** 1.5)
            def capa(z_de_r, hondo):
                pts = [[0.0, 0.0, z_de_r(0.0, hondo)]]
                for r in radios:
                    pts += [[r * np.cos(t), r * np.sin(t), z_de_r(r, hondo)] for t in ang]
                return np.array(pts)
            def gap(r):
                w = np.clip((Rm - r) / 1.0, 0, 1)
                return 0.020 + 0.025 * w * w * (3 - 2 * w)
            afuera = capa(lambda r, h: 0.0, 0)
            adentro = capa(lambda r, h: min(float(-hondura(r) + h * gap(r)), -0.002), 1)
            anillo = np.c_[Rm * np.cos(ang), Rm * np.sin(ang), np.zeros(nt)]
            nc = len(afuera)
            def ix(c, i, j):
                j %= nt
                return 2 * nc + j if i == nr else (c * nc if i == 0 else c * nc + 1 + (i - 1) * nt + j)
            Fc = []
            for c_ in (0, 1):
                tri = (lambda a, b, d: Fc.append([a, b, d])) if c_ == 0 else (lambda a, b, d: Fc.append([a, d, b]))
                for j in range(nt):
                    tri(ix(c_, 0, 0), ix(c_, 1, j), ix(c_, 1, j + 1))
                for i in range(1, nr):
                    for j in range(nt):
                        tri(ix(c_, i, j), ix(c_, i + 1, j), ix(c_, i + 1, j + 1))
                        tri(ix(c_, i, j), ix(c_, i + 1, j + 1), ix(c_, i, j + 1))
            Vc = np.vstack([afuera, adentro, anillo])
            Fc = np.array(Fc)
            if trimesh.Trimesh(Vc, Fc, process=False).volume < 0:
                Fc = Fc[:, ::-1]
            return Vc, Fc, [1] * nc + [0] * (nc + nt), anillo, nc

        Vc, Fc, extc, anillo, nc = cascara(3.0)
        bc = dict(malla="prep_carilla", posiciones=Vc.ravel().tolist(), indices=Fc.ravel().tolist(), oclusal=[0, 0, 1],
                  margen=anillo.tolist(), espaciador_mm=0.045, rampa_mm=1.0, externos=extc, espesor_minimo_mm=0.3,
                  auditoria={"valida_para_produccion": True}, fuente="prueba: carilla analítica")
        gc = m.pedir("medir_solido", tipo="carilla", **bc).get("resultado", {})
        cem = gc.get("cemento", {})
        ok(gc.get("aprueba") and gc.get("estanca") and abs(cem.get("mediana_mm", 0) - 0.045) < 0.003 and gc.get("penetracion_pct", 1) == 0 and "penetra_donde" not in gc
           and abs(gc.get("espesor", {}).get("min_mm", 0) - 0.455) < 0.01 and gc.get("cierre_margen", {}).get("max_mm", 1) < 0.005
           and "carilla.rs" in gc.get("procedencia", {}).get("modulo", "") and gc.get("rendijas") == 0,
           "carilla de valor conocido: cemento 45 µm medido en la ventana, espesor 455 µm, cierra en el margen, sin rendijas y aprueba",
           f"cemento {cem.get('mediana_mm', 0)*1000:.1f} µm en {cem.get('puntos')} puntos · espesor {gc.get('espesor', {}).get('min_mm', 0)*1000:.0f} µm"
           f" · cierre {gc.get('cierre_margen', {}).get('max_mm', 0)*1000:.1f} µm · {gc.get('avisos')}")
        # POR ZONA, por el eje largo (+Y): el tercio incisal es y > 1 (del margen en y = −3 a la cáscara en y = 3). El
        # espesor es 455 µm en toda la ventana: con 0,3 + 0,2 incisal (500) falla SÓLO en el incisal; con 0,3 + 0,1 (400)
        # aprueba. Sin el eje largo y sobre una preparación que no es una arcada, se niega y lo dice
        gz = m.pedir("medir_solido", tipo="carilla", **{**bc, "espesor_incremento_oclusal_mm": 0.2, "eje_largo": [0, 1, 0]}).get("resultado", {})
        gz1 = m.pedir("medir_solido", tipo="carilla", **{**bc, "espesor_incremento_oclusal_mm": 0.1, "eje_largo": [0, 1, 0]}).get("resultado", {})
        gz0 = m.pedir("medir_solido", tipo="carilla", **{**bc, "espesor_incremento_oclusal_mm": 0.1}).get("resultado", {})
        ez, ez1 = gz.get("espesor", {}), gz1.get("espesor", {})
        ok(not gz.get("aprueba") and ez.get("oclusal", {}).get("bajo_minimo", 0) > 0 and ez.get("axial", {}).get("bajo_minimo", 1) == 0
           and gz1.get("aprueba") and ez1.get("oclusal", {}).get("puntos", 0) > 0 and ez1.get("oclusal", {}).get("bajo_minimo", 1) == 0
           and ez.get("eje_largo", {}).get("origen") == "mandado",
           "carilla por zona: con 0,5 en el incisal (455 medido) falla sólo el tercio incisal; con 0,4 aprueba",
           f"{ez.get('oclusal')} {ez.get('axial')} · {ez1.get('oclusal')}")
        ok(not gz0.get("aprueba") and any("eje largo" in x for x in gz0.get("avisos", [])),
           "contraprueba: sin eje largo y sin arcada, el incremento incisal no se mide a ciegas: se niega", str(gz0.get("avisos"))[:120])
        gcc = m.pedir("medir_solido", **bc).get("resultado", {})
        ok(not gcc.get("aprueba") and any("no quedaron puntos del muñón" in x for x in gcc.get("avisos", [])),
           "contraprueba: medida como corona no encuentra muñón (nada sube por encima del margen) y no aprueba")
        hundida = Vc.copy()
        hundida[nc:2 * nc, 2] -= 0.1
        gh = m.pedir("medir_solido", tipo="carilla", **{**bc, "posiciones": hundida.ravel().tolist()}).get("resultado", {})
        ok(not gh.get("aprueba") and gh.get("penetracion_pct", 0) > 50,
           f"contraprueba: la carilla metida 0,1 mm en la preparación no asienta ({gh.get('penetracion_pct', 0):.0f} % adentro)")
        # el margen 0,3 mm afuera del tallado, sobre diente sin tallar (lo que hace la curva de 8 anclajes en el banco):
        # entre r = 3 y 3,3 el intradós queda a 2 µm del diente y el borde termina en filo. Esas rendijas son del margen.
        Vf, Ff, extf, anf, _ = cascara(3.3)
        gf = m.pedir("medir_solido", tipo="carilla", **{**bc, "posiciones": Vf.ravel().tolist(), "indices": Ff.ravel().tolist(),
                                                         "externos": extf, "margen": anf.tolist()}).get("resultado", {})
        ok(gf.get("rendijas", 0) >= nt and gf.get("rendijas_en_margen") == gf.get("rendijas")
           and any("diente sin tallar" in x for x in gf.get("avisos", [])) and not any("lejos del margen" in x for x in gf.get("avisos", [])),
           "contraprueba: con el margen 0,3 mm afuera del tallado el borde queda en filo y sus rendijas se dicen del margen",
           f"{gf.get('rendijas')} rendijas, {gf.get('rendijas_en_margen')} en el margen · {gf.get('avisos')}")
        # una rendija lejos del margen y dónde cae: el centro de la cara externa corrido 0,3 mm de costado (el primer
        # anillo está a 0,11 mm) da vuelta los triángulos de su abanico; corrido el del intradós, la rendija es del intradós
        for capa_, idx, clave in (("externa", 0, "axial"), ("intradós", nc, "intrados")):
            Vr = Vc.copy()
            Vr[idx, 0] += 0.3
            gr = m.pedir("medir_solido", tipo="carilla", **{**bc, "posiciones": Vr.ravel().tolist()}).get("resultado", {})
            dd = gr.get("rendijas_donde", {})
            ok(gr.get("rendijas", 0) > 0 and gr.get("rendijas_en_margen") == 0 and dd.get(clave) == gr.get("rendijas")
               and sum(dd.values()) == gr.get("rendijas") and any("lejos del margen" in x for x in gr.get("avisos", [])),
               f"una rendija plegada en el centro de la cara {capa_} se dice lejos del margen y en su cara",
               f"{gr.get('rendijas')} rendijas · {dd} · {gr.get('avisos')}")
        shutil.rmtree(dprep, ignore_errors=True)

        # ══ 8d. EL MODELO (paso «Modelo»): modelo_imprimible sobre una arcada cargada ══════════════════════
        # La SUPERIOR del banco viene en herradura (sin paladar) pero con un agujero de 360 vértices detrás del último
        # molar: por defecto no se tapa —es superficie que nadie midió— y se niega diciendo cuántos lazos hay. Con
        # `tapar_grandes` (lo pide el técnico) se tapa por orejas y vuelve informado agujero por agujero. La INFERIOR (el antagonista)
        # sale en UNA pieza estanca; sin corona sobre ella, «arriba» sale del aro y se dice que no hubo con qué
        # confirmarlo. Sin fuente se niega; un total más bajo que el escaneo es imposible y se dice.
        BASE_M = dict(altura_minima_base_mm=5.0, paso_mm=0.4)
        rs_ = m.pedir("modelo", malla="arcada_preparada", altura_total_mm=80.0, fuente="prueba", **BASE_M).get("resultado", {})
        ok(not rs_.get("aprueba") and any("lazos de borde" in x for x in rs_.get("avisos", [])),
           "el modelo de una arcada con un agujero grande se niega y dice por qué", str(rs_.get("avisos"))[:120])
        rsg = m.pedir("modelo", malla="arcada_preparada", altura_total_mm=80.0, fuente="prueba", tapar_grandes=True,
                      **BASE_M).get("resultado", {})
        gg = rsg.get("agujeros_grandes", [])
        ok(rsg.get("aprueba") and len(gg) == 1 and gg[0]["vertices"] == 360
           and any("agujero GRANDE" in x and "inventada" in x for x in rsg.get("avisos", []))
           and "confirmado por la oclusal" in rsg.get("arriba", {}).get("de_donde", ""),
           "pidiéndolo, el agujero se tapa, el modelo aprueba y lo dice (vértices, perímetro, área inventada)",
           f"{[{k: g[k] for k in ('vertices', 'perimetro_mm', 'area_mm2', 'arista_max_mm')} for g in gg]} · {rsg.get('validacion')}")
        # La corona 16 ya ajustada (paso 8) está en esta arcada; el agujero está detrás del último molar. No lo toca, y la
        # respuesta trae el campo vacío y no los triángulos del parche (son para el Motor). El caso que sí toca lo cubre
        # la analítica de `pruebas/contactos.py` (esfera contra parche, área 2πRh).
        ok(rsg.get("contactos_sobre_parche") == [] and all("triangulos" not in g for g in gg)
           and not any("parche inventado" in x for x in rsg.get("avisos", [])),
           "la corona 16, lejos del agujero tapado: ningún contacto sobre el parche", str(rsg.get("contactos_sobre_parche")))
        rm0 = m.pedir("modelo", malla="antagonista", altura_total_mm=80.0, fuente="", **BASE_M).get("resultado", {})
        ok(not rm0.get("aprueba") and any("no declara" in x for x in rm0.get("avisos", [])),
           "el modelo sin fuente se niega", str(rm0.get("avisos"))[:120])
        rm = m.pedir("modelo", malla="antagonista", altura_total_mm=80.0, fuente="prueba", **BASE_M).get("resultado", {})
        vm = rm.get("validacion", {})
        ok(rm.get("aprueba") and vm.get("aristas_borde") == 0 and vm.get("aristas_no_manifold") == 0 and vm.get("componentes") == 1
           and "confirmado por las puntas de las cúspides" in rm.get("arriba", {}).get("de_donde", "")
           and os.path.exists(os.path.join(m.salida, rm.get("stl", "-"))),
           "el modelo de la inferior sale en una pieza estanca y, sin corona ni antagonista, «arriba» lo confirman las puntas",
           f"{vm} · tapados {rm.get('agujeros_tapados')} · {str(rm.get('avisos'))[:160]}")
        # sin corona, con el antagonista: lo confirma el lado donde está la superior. Contraprueba: la superior corrida 60 mm
        # al otro lado de la inferior (copia en un temporal) dice lo contrario que el aro y se niega
        rma = m.pedir("modelo", malla="antagonista", antagonista="arcada_preparada", altura_total_mm=80.0, fuente="prueba",
                      **BASE_M).get("resultado", {})
        ok(rma.get("aprueba") and "confirmado por el antagonista «arcada_preparada»" in rma.get("arriba", {}).get("de_donde", "")
           and np.allclose(rma["arriba"]["vector"], rm["arriba"]["vector"]),
           "sin corona, el antagonista confirma «arriba» (el mismo vector que el aro)", rma.get("arriba", {}).get("de_donde", ""))
        import trimesh as _tm
        _sup = _tm.load(os.path.join(BCOR, "arcada_preparada.stl"))
        _sup.apply_translation(-60.0 * np.asarray(rm["arriba"]["vector"], float))
        _dv = tempfile.mkdtemp(); _sup.export(os.path.join(_dv, "superior_corrida.stl"))
        m.pedir("abrir_malla", ruta=os.path.join(_dv, "superior_corrida.stl"))
        rmx = m.pedir("modelo", malla="antagonista", antagonista="superior_corrida", altura_total_mm=80.0, fuente="prueba",
                      **BASE_M).get("resultado", {})
        ok(not rmx.get("aprueba") and any("lado contrario a donde está el antagonista" in x for x in rmx.get("avisos", [])),
           "contraprueba: con la superior corrida al otro lado, el antagonista contradice al aro y se niega", str(rmx.get("avisos"))[:160])
        shutil.rmtree(_dv, ignore_errors=True)
        alto_m = rm.get("info", {}).get("alto_escaneo_mm", 30.0)
        rm1 = m.pedir("modelo", malla="antagonista", altura_total_mm=alto_m - 1.0, fuente="prueba", **BASE_M).get("resultado", {})
        ok(not rm1.get("aprueba") and any("imposible" in x for x in rm1.get("avisos", [])),
           "contraprueba: un total más bajo que el escaneo se niega", str(rm1.get("avisos"))[:120])

        # ══ 8e. EL TROQUEL sobre ese modelo (a 0,3 mm: con 0,4 la holgura del pin no entra en su rango y en la grilla) ═══
        # El contorno son «clics del técnico»: 7 × 9 mm con una esquina ochavada (un rectángulo entra dado vuelta a 180° y
        # `troquel` lo rechaza) alrededor de la cúspide más alta, proyectado al
        # plano perpendicular a «arriba». Un corte pasante (sin base debajo) que cruza la herradura de lado a lado parte el
        # alojamiento: se tiene que decir. Con 3 mm de base debajo y dos pines, el alojamiento queda entero y aprueba.
        rm3 = m.pedir("modelo", malla="antagonista", altura_total_mm=alto_m + 8.0, fuente="prueba", altura_minima_base_mm=5.0,
                      paso_mm=0.3).get("resultado", {})
        if rm3.get("aprueba"):
            from troquel import _marco  # noqa: E402
            u3 = np.asarray(rm3["arriba"]["vector"], float)
            Va3 = np.asarray(trimesh.load(os.path.join(BCOR, "antagonista.stl"), process=True).vertices, float)
            cus = Va3[np.argmax(Va3 @ u3)]
            e1, e2 = _marco(u3)
            cont = [(cus + a_ * e1 + b_ * e2).tolist() for a_, b_ in ((-3.5, -4.5), (3.5, -4.5), (3.5, 2.5), (1.5, 4.5), (-3.5, 4.5))]
            T0 = dict(malla="antagonista", contorno=cont, holgura_mm=0.5)
            r0 = m.pedir("troquel", fuente="", **T0).get("resultado", {})
            ok(not r0.get("aprueba") and "no declara" in r0.get("avisos", [""])[0], "el troquel sin fuente de la holgura se niega")
            r0 = m.pedir("troquel", malla="antagonista", contorno=cont[:2], holgura_mm=0.5, fuente="prueba").get("resultado", {})
            ok(not r0.get("aprueba") and "al menos 3" in r0.get("avisos", [""])[0], "con menos de 3 clics no hay contorno")
            # el pasante, de lado a lado: 30 mm en la dirección radial (del centro de la arcada a la cúspide), 5 de ancho
            rad = cus - Va3.mean(0)
            rad -= (rad @ u3) * u3
            rad /= np.linalg.norm(rad)
            tng = np.cross(u3, rad)
            cruz = [(cus + a_ * rad + b_ * tng).tolist() for a_, b_ in ((-15, -2.5), (15, -2.5), (15, 1.5), (13, 2.5), (-15, 2.5))]
            rp = m.pedir("troquel", fuente="prueba", **{**T0, "contorno": cruz}).get("resultado", {})
            ip = rp.get("info", {})
            ok(not rp.get("aprueba") and ip.get("conserva") and ip.get("llega_al_fondo") and not ip.get("alojamiento_entero")
               and any("partió el alojamiento" in x for x in rp.get("avisos", [])),
               "contraprueba: pasante, cruza la herradura y el alojamiento se parte — no aprueba y lo dice",
               f"suelto {ip.get('fraccion_suelta')} · {str(rp.get('avisos'))[:100]}")
            rb = m.pedir("troquel", fuente="prueba", dejar_base_mm=3.0,
                         pin=dict(diametro_mm=2.0, holgura_mm=0.45, fuente="prueba", cantidad=2), **T0).get("resultado", {})
            ib, pz = rb.get("info", {}), rb.get("piezas", {})
            ok(rb.get("aprueba") and ib.get("alojamiento_entero") and rb.get("pines", {}).get("cantidad") == 2
               and pz.get("troquel", {}).get("componentes") == 1 and pz.get("alojamiento", {}).get("componentes") == 1
               and all(pz[k]["aristas_borde"] == 0 for k in pz)
               and all(os.path.exists(os.path.join(m.salida, f)) for f in rb.get("archivos", {}).values()),
               "con 3 mm de base y dos pines: alojamiento entero, troquel y alojamiento en una pieza estancos, y aprueba",
               f"{pz} · pines {rb.get('pines', {}).get('diametros_mm')} · {str(rb.get('avisos'))[:120]}")
            # el mismo con repisa (1,2 a 3 mm bajo el cuello), 0,9 de holgura bajo el piso y una ranura en cada pin: sigue
            # todo de una pieza, el asiento es 1,2 − 0,5 y lo de abajo queda en 0,9
            rr = m.pedir("troquel", fuente="prueba", dejar_base_mm=3.0, holgura_vertical_mm=0.9,
                         repisa=dict(ancho_mm=1.2, bajo_cuello_mm=3.0),
                         pin=dict(diametro_mm=2.6, holgura_mm=0.45, fuente="prueba", cantidad=2,
                                  ranuras=dict(cantidad=1, profundidad_mm=0.33, alto_mm=0.8)), **T0)
            ir, pzr = rr.get("resultado", {}).get("info", {}), rr.get("resultado", {}).get("piezas", {})
            rep = ir.get("repisa") or {}
            ok(rr.get("ok") and rr["resultado"].get("aprueba") and pzr.get("troquel", {}).get("componentes") == 1
               and pzr.get("alojamiento", {}).get("componentes") == 1 and abs(rep.get("asiento_mm", 0) - 0.7) < 1e-9
               and rep.get("hombro_mm2", 0) > 5 and ir.get("holgura_vertical_mm") == 0.9
               and (rr["resultado"].get("pines") or {}).get("ranuras", {}).get("volumen_mm3", 0) > 0,
               "en el 16 real con repisa, holgura vertical y pines ranurados: todo de una pieza y aprueba",
               f"{str(rr.get('error'))[:200] if not rr.get('ok') else ''}{rep} · {pzr} · {str(rr.get('resultado', {}).get('avisos'))[:120]}")
            # con 4 barras de fricción (1 mm, hueco 0,2 entre 1 y 6 mm bajo el cuello): las cuatro con material, el
            # alojamiento sigue de una pieza
            rf_ = m.pedir("troquel", fuente="prueba", friccion=dict(barras=4, ancho_mm=1.0, holgura_mm=0.2, desde_mm=1.0, hasta_mm=6.0), **T0)
            fr_ = rf_.get("resultado", {}).get("info", {}).get("friccion") or {}
            # (medido 10/12: una de las cuatro cae donde, a esa profundidad, el modelo no rodea al troquel —se avisa—)
            vac_ = fr_.get("vacias") or []
            ok(rf_.get("ok") and fr_.get("barras_con_material", 0) + len(vac_) == 4 and fr_.get("volumen_mm3", 0) > 0
               and rf_["resultado"].get("piezas", {}).get("alojamiento", {}).get("componentes") == 1
               and (not vac_ or any("no tienen pared" in x for x in rf_["resultado"].get("avisos", []))),
               "en el 16 real con 4 barras de fricción: alojamiento de una pieza, y la barra que no tiene pared se avisa",
               f"{str(rf_.get('error'))[:200] if not rf_.get('ok') else ''}{fr_}")
            # DOS TROQUELES en el mismo modelo: el de arriba y otro igual 18 mm más allá sobre la arcada (la cúspide más
            # alta a menos de 4 mm de ahí; cortado solo sale de una pieza). Cada uno en una pieza, con sus pines, y la
            # separación medida; sin decir de qué pieza es cada uno, se niega
            c18 = cus + 18 * tng
            cerca_ = np.linalg.norm((Va3 - c18) - np.outer((Va3 - c18) @ u3, u3), axis=1) < 4
            cus2 = Va3[cerca_][np.argmax(Va3[cerca_] @ u3)]
            cont2 = [(cus2 + a_ * e1 + b_ * e2).tolist() for a_, b_ in ((-3.5, -4.5), (3.5, -4.5), (3.5, 2.5), (1.5, 4.5), (-3.5, 4.5))]
            TD = dict(malla="antagonista", contornos=[cont, cont2], holgura_mm=0.5, fuente="prueba", dejar_base_mm=3.0,
                      pin=dict(diametro_mm=2.0, holgura_mm=0.45, fuente="prueba", cantidad=2))
            rd0 = m.pedir("troquel", **TD).get("resultado", {})
            ok(not rd0.get("aprueba") and "de qué pieza" in rd0.get("avisos", [""])[0],
               "contraprueba: dos troqueles sin decir de qué pieza es cada uno se niegan")
            rd = m.pedir("troquel", fdis=[36, 46], **TD).get("resultado", {})
            pzd, sepd = rd.get("piezas", {}), (rd.get("separaciones") or [{}])[0]
            ok(rd.get("aprueba") and all(pzd.get(k, {}).get("componentes") == 1 for k in ("troquel_36", "troquel_46", "alojamiento"))
               and all(pzd[k]["aristas_borde"] == 0 for k in pzd) and sepd.get("separacion_mm", 0) > 5
               and [t_["fdi"] for t_ in rd.get("troqueles", [])] == [36, 46]
               and all(os.path.exists(os.path.join(m.salida, f)) for f in rd.get("archivos", {}).values()),
               "dos troqueles en el mismo modelo: cada uno en una pieza con sus pines, alojamiento entero, la separación medida",
               f"{ {k: v.get('componentes') for k, v in pzd.items()} } · sep {sepd} · {str(rd.get('avisos'))[:120]}")
        else:
            ok(False, "el modelo a 0,3 mm para el troquel", str(rm3.get("avisos"))[:160])

        # ══ 8f. EL TROQUEL DE UNA PREPARACIÓN DE VERDAD: el 16 del 011, sobre el modelo con su agujero tapado ════════
        # El contorno: el margen real (verdad.json) abierto 1 mm hacia afuera en el plano de la base, 16 clics. Tiene que
        # salir el muñón entero en un troquel. Contraprueba: un contorno alrededor del parche se niega (troquel inventado).
        rm4 = m.pedir("modelo", malla="arcada_preparada", altura_total_mm=80.0, fuente="prueba", altura_minima_base_mm=5.0,
                      paso_mm=0.3, tapar_grandes=True).get("resultado", {})
        if rm4.get("aprueba"):
            from troquel import _marco  # noqa: E402
            u4 = np.asarray(rm4["arriba"]["vector"], float)
            e1, e2 = _marco(u4)
            M4 = np.asarray(json.load(open(os.path.join(BCOR, "verdad.json")))["margen_mm"], float)
            c4 = M4.mean(0)
            Ra = M4 - c4 - np.outer((M4 - c4) @ u4, u4)
            M4o = M4 + Ra / np.linalg.norm(Ra, axis=1, keepdims=True) * 1.0
            cont4 = M4o[:: max(1, len(M4o) // 16)].tolist()
            T4 = dict(malla="arcada_preparada", holgura_mm=0.45, fuente="prueba", dejar_base_mm=3.0,
                      pin=dict(diametro_mm=2.0, holgura_mm=0.45, fuente="prueba", cantidad=2))
            r4 = m.pedir("troquel", contorno=cont4, **T4).get("resultado", {})
            pz4 = r4.get("piezas", {})
            ok(r4.get("aprueba") and pz4.get("troquel", {}).get("componentes") == 1 and r4.get("info", {}).get("alojamiento_entero"),
               "el troquel del 16 real (margen + 1 mm): una pieza, alojamiento entero, pines pegados, y aprueba",
               f"troquel {pz4.get('troquel')} · {str(r4.get('avisos'))[:160]}")
            # con eje cónico y zanja por fuera del margen marcado: sigue en una pieza y la zanja saca algo, sin tocar el muñón
            r6 = m.pedir("troquel", contorno=cont4, conicidad_grados=2.0, conicidad_alto_mm=6.0,
                         zanja={"ancho_mm": 0.6, "profundidad_mm": 0.6}, **T4).get("resultado", {})
            i6, pz6 = r6.get("info", {}), r6.get("piezas", {})
            ok(r6.get("aprueba") and pz6.get("troquel", {}).get("componentes") == 1 and (i6.get("zanja") or {}).get("volumen_mm3", 0) > 0
               and i6.get("conserva") and pz6["troquel"]["volumen_mm3"] < pz4["troquel"]["volumen_mm3"],
               "el 16 real con 2° de conicidad y zanja de 0,6: una pieza, saca material por fuera del margen, y menos troquel que sin ellas",
               f"zanja {i6.get('zanja')} · cuello {i6.get('cuello_mm')} · troquel {pz6.get('troquel', {}).get('volumen_mm3')} vs "
               f"{pz4.get('troquel', {}).get('volumen_mm3')} · {str(r6.get('avisos'))[:140]}")
            cg = np.asarray(rm4["agujeros_grandes"][0]["centro"], float)
            cont5 = [(cg + a_ * e1 + b_ * e2).tolist() for a_, b_ in ((-4, -4), (4, -4), (4, 2), (2, 4), (-4, 4))]
            r5 = m.pedir("troquel", contorno=cont5, **T4).get("resultado", {})
            ok(not r5.get("aprueba") and "parche" in r5.get("avisos", [""])[0],
               "contraprueba: un contorno sobre el agujero tapado se niega — el troquel sería superficie inventada",
               str(r5.get("avisos"))[:140])
        else:
            ok(False, "el modelo superior tapado a 0,3 mm para el troquel", str(rm4.get("avisos"))[:160])

        # ══ LAS NEGATIVAS, QUE SON PARA EL PROFESIONAL Y NO PARA EL PROGRAMADOR ════════════════════════════
        # UN INCISIVO EN EL SITIO DE UN MOLAR SE RECHAZA, y el texto dice qué revisar (cuál de los módulos lo agarra
        # depende de cuánto se pase; lo que importa es que ninguno lo deje pasar).
        r = m.pedir("corona", malla="arcada_preparada", antagonista="antagonista", fdi=11, giro_grados=0)
        g = r.get("resultado", {})
        dice = " ".join(g.get("avisos", [""]))
        ok(r["ok"] and not g.get("aprueba") and any(k in dice for k in ("otra pieza", "misma pieza", "mal colocada", "escalar", "pared de la corona queda")),
           "un incisivo en el sitio de un molar se rechaza, y el texto dice qué revisar", dice[:120])
        # Y POR EL CAMINO DE APEX TAMBIÉN, que no mira la pared al margen: lo frena la escala contra la que pidió la pieza
        # correcta en el banco (`REFERENCIA_ESCALA`). La contraprueba (el 16 en su sitio aprueba) está más abajo.
        r = m.pedir("corona", malla="arcada_preparada", antagonista="antagonista", fdi=11, giro_grados=0, cascara="apex")
        g = r.get("resultado", {})
        dice = " ".join(g.get("avisos", [""]))
        ok(r["ok"] and not g.get("aprueba") and "no es la misma pieza" in dice,
           "con la cáscara de Apex, un incisivo en el sitio de un molar también se rechaza", dice[:160])

        # CON LA CÁSCARA DE APEX (`cascara: "apex"`) la corona se adapta igual, pero el borde que se fabrica es el de la
        # cáscara: la pared al margen y lo que la adaptación tocó la oclusal se informan sin frenar (el cierre lo juzga
        # «Sólido», `cierre_al_margen`). Contraprueba: la MISMA corona sin la marca no aprueba si la pared queda lejos.
        r = m.pedir("corona", malla="arcada_preparada", antagonista="antagonista", fdi=16, giro_grados=0, cascara="apex")
        g = r.get("resultado", {})
        r0 = m.pedir("corona", malla="arcada_preparada", antagonista="antagonista", fdi=16, giro_grados=0)
        g0 = r0.get("resultado", {})
        ok(r["ok"] and g.get("cascara") == "apex" and g.get("aprueba")
           and any("cierre lo mide «Sólido»" in x for x in g.get("avisos", []))
           and abs(g.get("ajuste_cervical_mm", 0) - g0.get("ajuste_cervical_mm", 1)) < 1e-6,
           "con la cáscara de Apex la pared al margen se informa (la misma corona) y no frena",
           f"pared {1000 * g.get('ajuste_cervical_mm', 0):.0f} µm · aprueba {g.get('aprueba')}")
        ok(g0.get("ajuste_cervical_mm", 0) <= 0.2 or not g0.get("aprueba"),
           "contraprueba: sin la marca, la pared lejos del margen sigue frenando",
           f"pared {1000 * g0.get('ajuste_cervical_mm', 0):.0f} µm · aprueba {g0.get('aprueba')}")

        r = m.pedir("corona", malla="arcada_preparada", antagonista="antagonista", fdi=16)
        g = r.get("resultado", {})
        ok(r["ok"] and not g.get("aprueba") and not g.get("giro_declarado")
           and any("NO se declaró" in x for x in g.get("avisos", [])),
           "y sin declarar el giro no aprueba: un 0 por defecto sería declararlo por el otro",
           " | ".join(x[:60] for x in g.get("avisos", [])))
        # la propuesta: el vestibular del contorno de la arcada, hacia AFUERA del arco (con 0 fijo un central quedaba
        # girado 90° y los posteriores del banco, hacia adentro: coseno −0,92 a −0,98 contra «afuera del centro»)
        gp = g.get("giro_propuesto_grados")
        _ar = trimesh.load(os.path.join(BCOR, "arcada_preparada.stl"), process=True)
        _oc = np.asarray(g.get("oclusal", [0, 0, 1]), float)
        _e1 = np.array([1.0, 0, 0]) - _oc[0] * _oc; _e1 /= np.linalg.norm(_e1); _e2 = np.cross(_oc, _e1)
        _xv = np.cos(np.radians(gp or 0)) * _e1 + np.sin(np.radians(gp or 0)) * _e2
        _mg = json.load(open(os.path.join(BCOR, "verdad.json")))["margen_mm"]
        _r = np.mean(_mg, axis=0) - _ar.vertices.mean(0); _r -= (_r @ _oc) * _oc; _r /= np.linalg.norm(_r)
        ok(gp is not None and float(_xv @ _r) > 0.7 and any("propuesto desde el contorno" in x for x in g.get("avisos", [])),
           "sin declarar, se coloca con el giro que propone el contorno de la arcada: vestibular hacia afuera del arco",
           f"propuesto {gp}° · coseno contra «afuera del centro» {float(_xv @ _r):+.2f}")

        r = m.pedir("corona", malla="arcada_preparada", antagonista="no_cargada", fdi=16, giro_grados=0)
        g = r.get("resultado", {})
        ok(r["ok"] and not g.get("aprueba") and "al revés" in g["avisos"][0],
           "y sin antagonista no se adivina la oclusal", str(g.get("avisos"))[:130])

        r = m.pedir("corona", malla="antagonista", antagonista="arcada_preparada", fdi=16, giro_grados=0)
        g = r.get("resultado", {})
        ok(r["ok"] and not g.get("aprueba") and "no hay margen" in g["avisos"][0],
           "y sin margen tampoco", str(g.get("avisos"))[:130])

# ══ 8d. EL PUENTE ══════════════════════════════════════════════════════════════════════════════════════════════════
# `medir_puente` contra un cilindro de área conocida (el conector: el 96-gono de radio 1,7 = 9,07 mm²), con un «pilar»
# cuyo intradós son vértices del propio cilindro (conservado: 0 µm) y la contraprueba con ese intradós corrido 0,1 mm.
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

cil = trimesh.creation.cylinder(radius=1.7, height=12.0, sections=96)
cil.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
Vc, Fc = np.asarray(cil.vertices), np.asarray(cil.faces)
ext = (np.arange(len(Vc)) % 2).tolist()
base = dict(posiciones=Vc.ravel().tolist(), indices=Fc.ravel().tolist(),
            pilares=[{"posiciones": Vc.ravel().tolist(), "externos": ext}])
con = lambda area: [14, 15, 0, 0, 0, 1, 0, 0, area]  # noqa: E731
r = m.pedir("medir_puente", conectores=con(9.0), **base)
g = r.get("resultado", {})
ok(r["ok"] and g.get("aprueba") and g["estanco"] and abs(g["conectores"][0]["minima_mm2"] - 9.0727) < 1e-3
   and g["intrados"][0]["movido_max_mm"] < 1e-9,
   "medir_puente: cilindro estanco, conector 9,07 mm² contra 9 declarados, intradós intacto: aprueba",
   f"{g.get('conectores', [{}])[0].get('minima_mm2')}")
r = m.pedir("medir_puente", conectores=con(12.0), **base)
g = r.get("resultado", {})
ok(r["ok"] and not g.get("aprueba") and any("menos que" in x for x in g["avisos"]),
   "y contra 12 mm² declarados no aprueba: el conector es más angosto", g.get("avisos", [""])[0][:90])
corrido = (Vc + [0, 0, 0.1]).ravel().tolist()
r = m.pedir("medir_puente", conectores=con(9.0), posiciones=base["posiciones"], indices=base["indices"],
            pilares=[{"posiciones": corrido, "externos": ext}])
g = r.get("resultado", {})
ok(r["ok"] and not g.get("aprueba") and any("intradós" in x for x in g["avisos"]),
   "y si la fusión movió el intradós 100 µm, no aprueba: el cemento medido ya no vale", g.get("avisos", [""])[0][:90])
r = m.pedir("medir_puente", conectores=[], **base)
ok(r["ok"] and not r["resultado"]["aprueba"], "sin conectores se niega")
# AGRANDAR el conector: dos cuerpos de radio 3 unidos por una barra de radio 0,9 (2,54 mm²), declarado 4 mm². El
# intradós (los vértices de las puntas, |x| > 4) no se mueve; el área que vuelve es la MEDIDA sobre el agrandado.
# Contraprueba: el mismo pedido sin agrandar no aprueba
_xs = np.r_[np.linspace(-5.5, -2.0, 36), np.linspace(-2.0, 2.0, 81), np.linspace(2.0, 5.5, 36)]
_r = np.where(np.abs(_xs) > 2.0 - 1e-9, 3.0, 0.9)
_r[35], _r[36], _r[116], _r[117] = 3.0, 0.9, 0.9, 3.0
_cb = trimesh.creation.revolve(np.r_[[[0, -5.5]], np.c_[_r, _xs], [[0, 5.5]]], sections=96)  # cerrado (tapas en el eje)
Vb, Fb = np.asarray(_cb.vertices)[:, [2, 0, 1]], np.asarray(_cb.faces)
ext_b = (np.abs(Vb[:, 0]) <= 4.0).astype(int).tolist()
bb = dict(posiciones=Vb.ravel().tolist(), indices=Fb.ravel().tolist(), pilares=[{"posiciones": Vb.ravel().tolist(), "externos": ext_b}])
r0 = m.pedir("medir_puente", conectores=[14, 15, 0, 0, 0, 1, 0, 0, 4.0], **bb)["resultado"]
r1 = m.pedir("medir_puente", conectores=[14, 15, 0, 0, 0, 1, 0, 0, 4.0], agrandar_conectores=True, **bb)["resultado"]
ag_ = (r1.get("agrandados") or [{}])[0]
ok(not r0["aprueba"] and r1["aprueba"] and ag_.get("llega") and r1["conectores"][0]["minima_mm2"] >= 4.0
   and r1["intrados"][0]["movido_max_mm"] < 1e-9 and len(r1.get("posiciones", [])) == len(Vb) * 3,
   "medir_puente con agrandar: la barra de 2,54 mm² sube a ≥ 4 declarados, el intradós quieto, vuelven las posiciones; sin agrandar no aprueba",
   f"{ag_} · medido {r1['conectores'][0].get('minima_mm2')}")
# LA ENCÍA debajo del conector: una caja con el techo a z = −1,1 (la barra va de −0,9 a 0,9). Hacia gingival
# (`oclusal` +z) el piso baja a ~−1,37 y se mete ~0,27: no aprueba y lo dice. Contraprueba: con la caja a −2,0, aprueba
import tempfile as _tf  # noqa: E402
from exportar_stl import escribir_stl as _stl  # noqa: E402
for _techo, _debe in ((-1.1, False), (-2.0, True)):
    _caja = trimesh.creation.box([12, 12, 4]); _caja.apply_translation([0, 0, _techo - 2.0])
    _ruta = os.path.join(_tf.mkdtemp(), "encia.stl")
    open(_ruta, "wb").write(_stl(np.asarray(_caja.vertices), np.asarray(_caja.faces), "encia"))
    m.pedir("abrir_malla", ruta=_ruta, nombre=f"encia_{-_techo:.1f}")
    rg = m.pedir("medir_puente", conectores=[14, 15, 0, 0, 0, 1, 0, 0, 4.0], agrandar_conectores=True, oclusal=[0, 0, 1],
                 encia=f"encia_{-_techo:.1f}", **bb)["resultado"]
    en_ = ((rg.get("agrandados") or [{}])[0]).get("encia") or {}
    if not _debe:
        ok(not rg["aprueba"] and any("en la encía" in x for x in rg["avisos"]) and 0.15 < en_.get("despues_mm", 0) < 0.4,
           "conector agrandado hacia gingival con la encía 0,2 mm debajo: se mete y no aprueba", f"{en_} · {str(rg['avisos'])[:120]}")
    else:
        ok(rg["aprueba"] and en_.get("despues_mm", 1) == 0.0, "y con la encía lejos, aprueba", f"{en_} · {str(rg['avisos'])[:120]}")
# `contacto_pilares`: el pilar B es una cáscara cerrada (esfera r5 hacia afuera + intradós r4 dado vuelta) y el vecino A
# una esfera r5 corrida 9,4 mm: se meten 0,6 mm. B tiene que quedar en contacto (0 mm), sin mover el intradós un µm, y
# sin tocar el lado de atrás. Contraprueba: sin la máscara del intradós (todo externo) el ajuste lo arrastra.
afuera, adentro = trimesh.creation.icosphere(4, 5.0), trimesh.creation.icosphere(4, 4.0)
Vb = np.vstack([afuera.vertices, adentro.vertices])
Fb = np.vstack([afuera.faces, adentro.faces[:, ::-1] + len(afuera.vertices)])
extb = [1] * len(afuera.vertices) + [0] * len(adentro.vertices)
Va_ = trimesh.creation.icosphere(4, 5.0).vertices + [9.4, 0, 0]
anillo_b = [[5.5 * np.cos(t), 5.5 * np.sin(t), -7.0] for t in np.linspace(0, 2 * np.pi, 24, endpoint=False)]
cp = dict(posiciones=Vb.ravel().tolist(), indices=Fb.ravel().tolist(), margen=anillo_b, eje=[0, 0, 1],
          vecino={"posiciones": Va_.ravel().tolist(), "indices": afuera.faces.ravel().tolist()},
          vecino_mm=0.0, entrada_vecino_mm=0.05, fuente="arnés: contacto justo, NO clínico (prueba)")
r = m.pedir("contacto_pilares", externos=extb, **cp)
g = r.get("resultado", {})
if g.get("posiciones"):
    W = np.asarray(g["posiciones"]).reshape(-1, 3)
    d_in = np.abs(W[len(afuera.vertices):] - Vb[len(afuera.vertices):]).max()
    atras = np.abs(W[:len(afuera.vertices)][afuera.vertices[:, 0] < 0] - afuera.vertices[afuera.vertices[:, 0] < 0]).max()
    dA = np.linalg.norm(W[:len(afuera.vertices)] - [9.4, 0, 0], axis=1).min() - 5.0
else:
    d_in = atras = dA = None
ok(r["ok"] and g.get("aprueba") and abs(g["solape_antes_mm"] - 0.6) < 0.02 and g["solape_despues_mm"] <= 0.01
   and d_in < 1e-9 and atras < 1e-9,   # ~1e-15: la ida y vuelta al marco local, no un movimiento
   "contacto_pilares: dos cáscaras que se meten 0,6 mm quedan en contacto; el intradós no se mueve ni un µm, el lado de atrás tampoco",
   f"solape {g.get('solape_antes_mm')} → {g.get('solape_despues_mm')} mm · intradós {d_in} · atrás {atras} · distancia a A {dA}")
r = m.pedir("contacto_pilares", externos=[1] * len(Vb), **cp)
g2 = r.get("resultado", {})
ok(r["ok"] and not g2.get("aprueba") and "sin intradós marcado" in g2["avisos"][0],
   "y un pilar sin intradós marcado se niega: sin eso no hay cómo no tocarlo")
# con el antagonista: una losa cuya cara de abajo está a z = 4,8 sobre B (que llega a 5,0). El ajuste también lo respeta;
# contraprueba: sin el antagonista, la cima de B queda donde estaba
losa = trimesh.creation.box(extents=[30, 30, 2]); losa.apply_translation([0, 0, 5.8])
ruta_losa = os.path.join(SALIDA, "losa_antagonista.stl"); losa.export(ruta_losa)
nom_losa = m.pedir("abrir_malla", ruta=ruta_losa)["resultado"]["malla"]
cima = lambda g: float(np.asarray(g["posiciones"]).reshape(-1, 3)[:len(afuera.vertices), 2].max())  # noqa: E731
ga = m.pedir("contacto_pilares", externos=extb, antagonista=nom_losa, antagonista_mm=0.0, **cp)["resultado"]
gs = m.pedir("contacto_pilares", externos=extb, **cp)["resultado"]
quieto = lambda g: float(np.abs(np.asarray(g["posiciones"]).reshape(-1, 3)[len(afuera.vertices):] - Vb[len(afuera.vertices):]).max())  # noqa: E731
ok(ga.get("posiciones") and ga.get("aprueba") and quieto(ga) < 1e-9,
   "contacto_pilares con el antagonista: bajar la cara oclusal NO arrastra el intradós (la columna respeta los fijos)",
   f"intradós movido {quieto(ga) if ga.get('posiciones') else '?'} · {'; '.join(ga.get('avisos', []))[:160]}")
ok(ga.get("posiciones") and cima(ga) <= 4.81 and abs(cima(gs) - 5.0) < 1e-6,
   "contacto_pilares con el antagonista: la cima baja a la losa (4,8); sin él queda en 5,0",
   f"con {cima(ga) if ga.get('posiciones') else ga.get('avisos')} · sin {cima(gs)}")
g3 = m.pedir("contacto_pilares", externos=extb, **{**cp, "fuente": ""})["resultado"]
ok(not g3["aprueba"], "sin fuente de las distancias se niega", g3["avisos"][0][:80])
r = m.pedir("oclusion_pontico", antagonista="no_cargada", posiciones=[0, 0, 0], indices=[0, 0, 0], anillo=[], eje=[0, 0, 1])
ok(r["ok"] and not r["resultado"]["aprueba"] and "antagonista" in r["resultado"]["avisos"][0],
   "oclusion_pontico sin antagonista dice qué falta")
cap = m.pedir("capacidades")["resultado"]
if "antagonista" in cap["mallas_en_memoria"]:
    r = m.pedir("oclusion_pontico", antagonista="antagonista", posiciones=Vc.ravel().tolist(), indices=Fc.ravel().tolist(),
                anillo=Vc[:8].ravel().tolist(), eje=[0, 0, 1], pilares=[])
    ok(r["ok"] and not r["resultado"]["aprueba"] and "no declaran de dónde salen" in r["resultado"]["avisos"][0],
       "y sin fuente de las distancias se niega, como «Oclusión»")

r = m.pedir("encia_pontico", encia="antagonista", posiciones=Vc.ravel().tolist(), indices=Fc.ravel().tolist(),
            anillo=Vc[:8].ravel().tolist(), eje=[0, 0, 1], hueco_mm=10.0, separacion_mm=0.0)
ok(r["ok"] and not r["resultado"]["aprueba"] and "Sin fuente" in r["resultado"]["avisos"][0],
   "encia_pontico sin fuente de la separación se niega")
r = m.pedir("encia_pontico", encia="no_cargada", posiciones=[0, 0, 0], indices=[0, 0, 0], anillo=[0, 0, 0],
            eje=[0, 0, 1], hueco_mm=10.0, separacion_mm=0.0, fuente="prueba")
ok(r["ok"] and not r["resultado"]["aprueba"] and "no_cargada" in r["resultado"]["avisos"][0],
   "y sin la arcada dice cuál falta")

r = m.pedir("plan_unidades", unidades=[{"fdi": 14, "tipo": "corona"}, {"fdi": 16, "tipo": "corona"}],
            unir={"a": 14, "b": 15})
ok(r["ok"] and
   [(u["fdi"], u["tipo"]) for u in r["resultado"]["unidades"]] == [(16, "corona"), (15, "pilar"), (14, "pilar")],
   "plan_unidades: unir 14-15 vuelve pilares a los dos; el 16 sigue corona", str(r["resultado"]["unidades"]))
r = m.pedir("plan_unidades", unidades=[{"fdi": 14, "tipo": "pilar", "conectado_a": [15]},
                                       {"fdi": 15, "tipo": "pontico", "conectado_a": [14]}])
ok(r["ok"] and not r["resultado"]["aprueba"] and any("cantiléver" in x for x in r["resultado"]["avisos"]),
   "y un cantiléver no aprueba")

# ══ 9. EL DOCUMENTO DE CASO ════════════════════════════════════════════════════════════════
#
# Guardar y reabrir por el cable tiene que dar el MISMO marco: es la aceptación de la etapa 2. Sobre 001_16 del banco,
# enlazado a una carpeta temporal (el documento va al lado de sus mallas, y en el banco no se escribe).
BANCO = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos/001_16")
if not os.path.isdir(BANCO):
    print(f"\nSIN DATOS: no está {BANCO} — no corre la prueba del documento de caso")
else:
    import numpy as np  # noqa: E402
    carpeta = os.path.join(SALIDA, "caso_001_16")
    os.makedirs(carpeta)
    for n in ("arcada_preparada.stl", "antagonista.stl"):
        os.symlink(os.path.join(BANCO, n), os.path.join(carpeta, n))
    margen_v = np.array(json.load(open(os.path.join(BANCO, "verdad.json")))["margen_mm"])
    for n in ("arcada_preparada", "antagonista"):
        m.pedir("abrir_malla", ruta=os.path.join(carpeta, n + ".stl"))
    # el margen verdadero está sobre vértices de la arcada: 8 anclajes de él
    m.pedir("margen", malla="arcada_preparada", clics=margen_v[::30].tolist())
    r = m.pedir("guardar_caso", piezas=[{"fdi": 16, "malla": "arcada_preparada", "antagonista": "antagonista"}])
    g = r.get("resultado", {})
    ok(r.get("ok") and g.get("aprueba") and os.path.exists(g.get("ruta", "")),
       "guarda el caso de la 16, al lado de sus mallas, y el marco aprueba", str(r.get("error") or g.get("avisos"))[:200])
    if g.get("aprueba"):
        T = np.array(g["piezas"][0]["mundo_a_pieza"])
        ok(abs(np.linalg.det(T[:3, :3]) - 1) < 1e-12 and g["piezas"][0]["mesial_en_y"] == -1,
           "con una rotación (det +1) y mesial = −Y, que es lo que da Z × X en el cuadrante 1")
        m.cerrar()
        m = Motor(SALIDA)                              # un proceso NUEVO: lo único que trae es el documento
        r = m.pedir("abrir_caso", ruta=g["ruta"])
        a = r.get("resultado", {})
        ok(r.get("ok") and a.get("aprueba") and sorted(a["mallas"]) == ["antagonista", "arcada_preparada"],
           "un motor nuevo lo reabre: verifica los dos hashes y carga las mallas", str(r.get("error"))[:200])
        r2 = m.pedir("guardar_caso", ruta=os.path.join(carpeta, "otra_vez.json"),
                     piezas=[{"fdi": 16, "malla": "arcada_preparada", "antagonista": "antagonista"}])
        ok(r2.get("ok") and np.array_equal(np.array(r2["resultado"]["piezas"][0]["mundo_a_pieza"]), T),
           "y recalculado sobre lo reabierto, el marco da IDÉNTICO, bit a bit")
        # CONTRAPRUEBA: un documento cuya malla no es la que dice (otro hash) no carga nada
        doc = json.load(open(g["ruta"]))
        doc["mallas"]["arcada_preparada"]["sha256"] = "0" * 64
        json.dump(doc, open(os.path.join(carpeta, "cambiado.json"), "w"))
        m.cerrar()
        m = Motor(SALIDA)
        r = m.pedir("abrir_caso", ruta=os.path.join(carpeta, "cambiado.json"))
        a = r.get("resultado", {})
        cap = m.pedir("capacidades")["resultado"]
        ok(r.get("ok") and not a.get("aprueba") and a["mallas"]["arcada_preparada"]["estado"] == "cambio"
           and cap["mallas_en_memoria"] == [] and cap["margenes_en_memoria"] == [],
           "contraprueba: con una malla que cambió, abrir_caso dice cuál y NO carga nada", a.get("avisos", [""])[0][:90])
        r = m.pedir("guardar_caso", piezas=[{"fdi": 16, "malla": "no_cargada"}])
        ok(r.get("ok") and not r["resultado"]["aprueba"] and "margen" in r["resultado"]["avisos"][0],
           "y guardar sin margen es una negativa que dice qué falta, no una excepción")

        # UNA MALLA EDITADA A MANO: se escribe al lado del caso con su hash y sus ediciones, y reabrirla da el mismo marco
        m.cerrar()
        m = Motor(SALIDA)
        for n in ("arcada_preparada", "antagonista"):
            m.pedir("abrir_malla", ruta=os.path.join(carpeta, n + ".stl"))
        _arc = trimesh.load(os.path.join(carpeta, "arcada_preparada.stl"), process=True)
        _lejos = np.asarray(_arc.vertices)[np.argmax(np.linalg.norm(np.asarray(_arc.vertices)[:, :2] - margen_v[:, :2].mean(0), axis=1))]
        _cx, _cy = _lejos[0] - 2.5 * np.sign(_lejos[0] - margen_v[:, 0].mean()), _lejos[1] - 2.5 * np.sign(_lejos[1] - margen_v[:, 1].mean())
        _cuadro = [[_cx - 1.5, _cy - 1.5], [_cx + 1.5, _cy - 1.5], [_cx + 1.5, _cy + 1.5], [_cx - 1.5, _cy + 1.5]]
        r = m.pedir("editar_malla", malla="arcada_preparada", accion="alisar", iteraciones=6,
                    poligono=_cuadro, matriz=np.eye(4).T.ravel().tolist(), solo_visible=False)
        ok(r.get("ok") and r["resultado"]["aprueba"], "se alisa una zona de la arcada lejos del margen",
           str(r.get("error") or r["resultado"].get("editado") or r["resultado"].get("avisos"))[:160])
        m.pedir("margen", malla="arcada_preparada", clics=margen_v[::30].tolist())
        r = m.pedir("guardar_caso", ruta=os.path.join(carpeta, "editado.json"),
                    piezas=[{"fdi": 16, "malla": "arcada_preparada", "antagonista": "antagonista"}])
        ge = r.get("resultado", {})
        de = json.load(open(ge["ruta"])) if ge.get("ruta") else {"mallas": {}}
        ent = de["mallas"].get("arcada_preparada", {})
        ok(r.get("ok") and ge.get("aprueba") and ent.get("ruta", "").startswith("arcada_preparada_editada_")
           and ent.get("editada", {}).get("de", {}).get("archivo") == "arcada_preparada.stl"
           and [e["accion"] for e in ent.get("editada", {}).get("ediciones", [])] == ["alisar"]
           and "editada" not in de["mallas"].get("antagonista", {"editada": 1}),
           "el caso con la arcada editada se guarda: la malla va al lado, con el archivo de origen y la edición",
           str(r.get("error") or ge.get("avisos") or ent.get("ruta"))[:160])
        if ge.get("aprueba"):
            Te = np.array(ge["piezas"][0]["mundo_a_pieza"])
            m.cerrar()
            m = Motor(SALIDA)
            r = m.pedir("abrir_caso", ruta=ge["ruta"])
            a = r.get("resultado", {})
            ok(r.get("ok") and a.get("aprueba") and sorted(a["mallas"]) == ["antagonista", "arcada_preparada"]
               and a["mallas"]["arcada_preparada"]["malla"] == "arcada_preparada",
               "un motor nuevo lo reabre con la malla editada, con su nombre de siempre", str(r.get("error") or a.get("avisos"))[:160])
            r2 = m.pedir("guardar_caso", ruta=os.path.join(carpeta, "editado_otra_vez.json"),
                         piezas=[{"fdi": 16, "malla": "arcada_preparada", "antagonista": "antagonista"}])
            ok(r2.get("ok") and np.array_equal(np.array(r2["resultado"]["piezas"][0]["mundo_a_pieza"]), Te),
               "y el marco recalculado sobre la editada reabierta da IDÉNTICO, bit a bit")
            # contraprueba: la malla editada tocada después de guardar no abre
            with open(os.path.join(carpeta, ent["ruta"]), "ab") as fh:
                fh.write(b"\0")
            m.cerrar()
            m = Motor(SALIDA)
            r = m.pedir("abrir_caso", ruta=ge["ruta"])
            ok(r.get("ok") and not r["resultado"]["aprueba"] and r["resultado"]["mallas"]["arcada_preparada"]["estado"] == "cambio",
               "contraprueba: si la malla editada cambia después de guardar, el caso no abre y dice cuál")

# ══ 9b. ENVIAR: el portón ══════════════════════════════════════════════════════════════════════════════════════════
#
# Lo que sale es la malla que midió `medir_solido` y sólo si la aprobó. Aprobar lo prueba «Sólido» (8b); acá se le
# INYECTA al proceso un sólido aprobado (un cubo de 4 mm) para probar el portón y lo que escribe, sobre las mallas de
# 001_16 copiadas a una carpeta temporal (para poder cambiar una en el disco sin tocar el banco).
if os.path.isdir(BANCO):
    import trimesh  # noqa: E402
    from piezas_caso import catalogar  # noqa: E402
    iny = """
def _aprobar(estado, a):
    import trimesh
    c = trimesh.creation.box((4, 4, 4))
    estado.setdefault("solidos", {})[a["malla"]] = (np.asarray(c.vertices), np.asarray(c.faces))
    estado.setdefault("aprobados", {})[a["malla"]] = {"aprueba": a.get("aprueba", True), "avisos": a.get("avisos", []),
        "material": "prueba", "volumen_mm3": 64.0, "eje": a.get("eje"),
        "parametros": {"espaciador_mm": 0.045, "fuente": "banco de prueba"},
        "cotas": {"cierre_margen": {"max_mm": 0.04}, "cemento": {"mediana_mm": 0.07, "declarado_mm": 0.045}}}
    if a.get("antagonista"):
        estado.setdefault("marcos_corona", {})[a["malla"]] = {"antagonista": a["antagonista"]}
    return {"aprueba": True}
servidor.OPERACIONES["_prueba_aprobar"] = (_aprobar, "sólo en la prueba")
def _modelo_prueba(estado, a):
    import os, trimesh
    from exportar_stl import escribir_stl
    rutas = {}
    for k, lado in (("modelo", 30.0), ("alojamiento", 29.0), ("troquel", 8.0)):
        c = trimesh.creation.box((lado, lado, lado))
        rutas[k] = os.path.join(estado["salida"], f"{k}_{a['malla']}.stl")
        open(rutas[k], "wb").write(escribir_stl(np.asarray(c.vertices, float), np.asarray(c.faces), k))
    estado.setdefault("modelos", {})[a["malla"]] = {"aprueba": a.get("modelo", True), "stl": rutas["modelo"]}
    if "troquel" in a:
        estado.setdefault("troqueles", {})[a["malla"]] = {"aprueba": a["troquel"], "troquel": rutas["troquel"],
                                                          "alojamiento": rutas["alojamiento"]}
    else:
        estado.get("troqueles", {}).pop(a["malla"], None)
    return {"aprueba": True}
servidor.OPERACIONES["_prueba_modelo"] = (_modelo_prueba, "sólo en la prueba")
"""
    me = Motor(SALIDA, iny)
    ce = os.path.join(SALIDA, "enviar_copias")
    os.makedirs(ce)
    for n in ("arcada_preparada.stl", "antagonista.stl"):
        shutil.copy(os.path.join(BANCO, n), os.path.join(ce, n))
        me.pedir("abrir_malla", ruta=os.path.join(ce, n))
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia")["resultado"]
    ok(not r["aprueba"] and "sólo envía lo que midió" in r["avisos"][0], "sin «Sólido» medido no sale nada", r["avisos"][0][:90])
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia", puente=True)["resultado"]
    ok(not r["aprueba"] and "no hay un puente medido" in r["avisos"][0], "sin puente medido no sale ningún puente", r["avisos"][0][:90])
    me.pedir("_prueba_aprobar", malla="arcada_preparada", aprueba=False, avisos=["el borde queda a 400 µm"])
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia")["resultado"]
    ok(not r["aprueba"] and "no lo aprobó" in r["avisos"][0] and "400 µm" in r["avisos"][1],
       "con «Sólido» sin aprobar no sale el STL y repite por qué", str(r["avisos"])[:120])
    me.pedir("_prueba_aprobar", malla="arcada_preparada", antagonista="antagonista")
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia", destino=os.path.join(SALIDA, "enviar_sin_eje"))["resultado"]
    ok(r["aprueba"] and any("sin el eje de inserción" in x for x in r["avisos"]),
       "medido sin eje: sale, pero sin marco para el CAM, y lo dice", str(r["avisos"])[:120])
    # el eje inclinado 30° en el plano XZ: el cubo de 4 visto desde ahí mide 4·(cos30 + sin30) = 5,464 de alto
    me.pedir("_prueba_aprobar", malla="arcada_preparada", antagonista="antagonista", eje=[0.5, 0, 0.8660254])
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16)["resultado"]
    ok(not r["aprueba"] and "material" in r["avisos"][0], "sin material elegido no sale", r["avisos"][0][:90])
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia", color="A2")["resultado"]
    d = r.get("destino", "-")
    ok(r["aprueba"] and sorted(os.listdir(d)) == ["arcada_inferior.stl", "arcada_superior.stl", "caso.json", "pedido.txt",
                                                    "restauracion_16.stl"],
       "aprobado: la restauración, las dos arcadas (la 16 es superior: el antagonista va de inferior), el manifiesto y el pedido",
       str(os.listdir(d) if os.path.isdir(d) else r["avisos"]))
    if r["aprueba"]:
        sal = trimesh.load(os.path.join(d, "restauracion_16.stl"), process=True)
        ok(abs(sal.volume - 64.0) < 1e-6 and sal.is_watertight, f"sale la malla que midió el Motor (el cubo, {sal.volume:.3f} mm³), no otra")
        ok(r.get("presupuesto_mm") is not None and r["presupuesto_mm"] < 1e-6,
           f"y el presupuesto (lo escrito contra lo medido, leído de vuelta) es el redondeo: {r.get('presupuesto_mm')} mm")
        same = open(os.path.join(d, "arcada_superior.stl"), "rb").read() == open(os.path.join(BANCO, "arcada_preparada.stl"), "rb").read()
        ok(same, "las arcadas van como llegaron, byte a byte")
        man = json.load(open(os.path.join(d, "caso.json")))
        it = man["restauraciones"][0]
        ok(it["material"] == "Zirconia" and it["color"] == "A2" and "cierre al margen" in it["validaciones"]
           and set(it) == {"archivo", "fdi", "tipo", "material", "detalle_material", "color", "validaciones", "sha256", "cam",
                           "parametros", "parametros_sha256"},
           "el manifiesto lleva material, color y lo que midió «Sólido», sin códigos de otro programa")
        ok(abs(it["cam"]["alto_mm"] - 4 * (np.cos(np.pi / 6) + 0.5)) < 1e-3 and it["parametros"]["fuente"] == "banco de prueba"
           and "5,46 mm a lo largo del eje" in r["pedido"],
           f"el CAM recibe el alto a lo largo del eje medido (cubo de 4 a 30°: 5,464 calculado, {it['cam']['alto_mm']} escrito) y los parámetros")
        cat = catalogar(d)
        roles = sorted((p.rol, p.arcada or "", p.fdi or 0) for p in cat["identificadas"])
        ok(("restauracion", "superior", 16) in roles and ("arcada", "superior", 0) in roles and ("arcada", "inferior", 0) in roles
           and not cat["sin_identificar"] and not cat["ambiguedades"], "y el mismo CAD lo vuelve a leer: restauración 16 (superior, por el FDI), las dos arcadas, el manifiesto y el pedido; nada sin identificar",
           str([os.path.basename(p.ruta) for p in cat["sin_identificar"]] + cat["ambiguedades"]))
    # CONTRAPRUEBA: si el archivo del antagonista cambió en el disco desde que se abrió, no va (no se manda otro)
    with open(os.path.join(ce, "antagonista.stl"), "ab") as fh:
        fh.write(b"\0" * 84)
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia", destino=os.path.join(SALIDA, "enviar_2"))["resultado"]
    ok(r["aprueba"] and "arcada_inferior.stl" not in r["archivos"] and any("cambió en el disco" in x for x in r["avisos"]),
       "contraprueba: el antagonista cambió en el disco → no va, y lo dice", str(r["avisos"])[:140])

    # EL MODELO VA SI APROBÓ; con troquel aprobado, el alojamiento + el troquel; con troquel sin aprobar, el modelo entero
    me.pedir("_prueba_modelo", malla="arcada_preparada", troquel=True)
    d = os.path.join(SALIDA, "enviar_3")
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia", destino=d)["resultado"]
    aloj = trimesh.load(os.path.join(d, "modelo_superior.stl")) if r["aprueba"] else None
    ok(r["aprueba"] and {"modelo_superior.stl", "troquel_superior.stl"} <= set(r["archivos"]) and abs(aloj.volume - 29 ** 3) < 1e-3
       and "troquel_superior.stl" in r["pedido"],
       "con modelo y troquel aprobados van el alojamiento (como modelo) y el troquel, y el pedido los nombra", str(r.get("archivos")))
    me.pedir("_prueba_modelo", malla="arcada_preparada", troquel=False)
    d = os.path.join(SALIDA, "enviar_4")
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia", destino=d)["resultado"]
    ok(r["aprueba"] and "troquel_superior.stl" not in r["archivos"]
       and abs(trimesh.load(os.path.join(d, "modelo_superior.stl")).volume - 30 ** 3) < 1e-3
       and any("troquel no aprobó" in x for x in r["avisos"]),
       "con el troquel sin aprobar va el modelo entero, sin troquel, y lo dice", str(r["avisos"])[:120])
    me.pedir("_prueba_modelo", malla="arcada_preparada", modelo=False)
    r = me.pedir("enviar", malla="arcada_preparada", fdi=16, material="Zirconia", destino=os.path.join(SALIDA, "enviar_5"))["resultado"]
    ok(r["aprueba"] and not any(x.startswith(("modelo", "troquel")) for x in r["archivos"])
       and any("modelo de la arcada no aprobó" in x for x in r["avisos"]),
       "contraprueba: un modelo que no aprobó no va, y lo dice")

    # EL ANIDADO: las tres coronas-cubo que salieron (enviar_2, 3 y 4) en un disco Ø98 × 12, separación 2. Cada pieza va
    # por su marco de fresado: con la matriz del escaneo al disco, su z va de 0 al alto a lo largo del eje (5,464)
    cs = [os.path.join(SALIDA, f"enviar_{i}") for i in (2, 3, 4)]
    r = me.pedir("anidar", carpetas=cs, disco={"diametro_mm": 98.0, "alto_mm": 12.0, "fuente": "prueba"}, separacion_mm=2.0)["resultado"]
    zs = []
    for q in r.get("puestas", []):
        Tq = np.asarray(q["matriz_escaneo_al_disco"])
        Vq = np.asarray(trimesh.load(os.path.join(SALIDA, q["nombre"]), process=False).vertices) @ Tq[:3, :3].T + Tq[:3, 3]
        zs.append((Vq[:, 2].min(), Vq[:, 2].max(), np.hypot(Vq[:, 0], Vq[:, 1]).max()))
    ok(r.get("aprueba") and len(zs) == 3 and all(abs(a_) < 1e-6 and abs(b_ - 4 * (np.cos(np.pi / 6) + 0.5)) < 1e-3 and c_ <= 47.0
                                                 for a_, b_, c_ in zs)
       and r["medido"]["separacion_min_mm"] >= 2.0 - 0.25 and os.path.exists(os.path.join(me.salida, r["archivo"])),
       "anidar: las tres coronas en el disco, cada una por su eje (z de 0 a 5,464), separadas 2 y adentro; escribe el disco",
       f"{[tuple(round(float(x), 3) for x in z) for z in zs]} · {r.get('medido')} · {r.get('avisos')}")
    r = me.pedir("anidar", carpetas=cs, disco={"diametro_mm": 98.0, "alto_mm": 5.0, "fuente": "prueba"}, separacion_mm=2.0)["resultado"]
    ok(not r["aprueba"] and len(r["no_entran"]) == 3 and "alto" in r["no_entran"][0]["motivo"],
       "contraprueba: en un disco de 5 de alto no entra ninguna (miden 5,464 por el eje)", str(r["avisos"])[:120])
    r = me.pedir("anidar", carpetas=[os.path.join(SALIDA, "no_existe")], disco={"diametro_mm": 98.0, "alto_mm": 12.0, "fuente": "x"},
                 separacion_mm=2.0)["resultado"]
    ok(not r["aprueba"] and "no es una carpeta de caso" in r["avisos"][0], "una carpeta que no es de un caso se dice")
    r = me.pedir("anidar", carpetas=cs, disco={"diametro_mm": 98.0, "alto_mm": 12.0, "fuente": "prueba"}, separacion_mm=2.0,
                 conectores={"cantidad": 2, "diametro_mm": 1.5, "largo_mm": 1.0, "fuente": "prueba"})["resultado"]
    rc = r.get("conectores") or {}
    ok(r["aprueba"] and "vertices" not in rc and len(rc.get("piezas", [])) == 3
       and all(len(x["conectores"]) == 2 for x in rc["piezas"]) and rc["medido"]["libre_min_mm"] > 0,
       "anidar con conectores: dos por corona, sin tocar otra pieza; van en el disco escrito",
       f"{rc.get('medido')} · {str(r.get('avisos'))[:100]}")

    # EL PUENTE: el cilindro de 8d con dos conectores (14-15 y 15-16), medido con sus pilares
    cil = trimesh.creation.cylinder(radius=1.7, height=12.0, sections=96)
    cil.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    Vc, Fc = np.asarray(cil.vertices), np.asarray(cil.faces)
    bp = dict(posiciones=Vc.ravel().tolist(), indices=Fc.ravel().tolist(),
              pilares=[{"posiciones": Vc.ravel().tolist(), "externos": (np.arange(len(Vc)) % 2).tolist()}])
    cons = lambda area: [14, 15, -3, 0, 0, 1, 0, 0, area, 15, 16, 3, 0, 0, 1, 0, 0, area]  # noqa: E731
    g = me.pedir("medir_puente", conectores=cons(9.0), **bp)["resultado"]
    r = me.pedir("enviar", malla="arcada_preparada", material="Zirconia", puente=True)["resultado"]
    ok(g["aprueba"] and not r["aprueba"] and "cuáles de [14, 15, 16] son pilares" in r["avisos"][0],
       "un puente medido sin decir sus pilares no sale: el laboratorio no sabría dónde va el muñón", r["avisos"][0][:100])
    g = me.pedir("medir_puente", conectores=cons(12.0), pilares_fdi=[14, 16], **bp)["resultado"]
    r = me.pedir("enviar", malla="arcada_preparada", material="Zirconia", puente=True)["resultado"]
    ok(not g["aprueba"] and not r["aprueba"] and "no aprobó" in r["avisos"][0],
       "un puente que no aprobó «medir_puente» no sale, y repite por qué", str(r["avisos"])[:120])
    g = me.pedir("medir_puente", conectores=cons(9.0), pilares_fdi=[14, 16], oclusal=[0, 0, 1], **bp)["resultado"]
    d = os.path.join(SALIDA, "enviar_puente")
    r = me.pedir("enviar", malla="arcada_preparada", material="Zirconia multicapa", color="A3", puente=True, destino=d)["resultado"]
    ok(g["aprueba"] and r["aprueba"] and "puente_14_15_16.stl" in r["archivos"] and r["presupuesto_mm"] < 1e-6,
       "el puente aprobado sale: una malla, la que midió «medir_puente», leída de vuelta al redondeo", str(r.get("archivos") or r["avisos"]))
    if r["aprueba"]:
        it = json.load(open(os.path.join(d, "caso.json")))["restauraciones"][0]
        ok([(x["fdi"], x["rol"]) for x in it["piezas"]] == [(14, "pilar"), (15, "póntico"), (16, "pilar")]
           and all(abs(c["area_mm2"] - 9.07) < 0.01 and c["declarada_mm2"] == 9.0 for c in it["conectores"]),
           "y el caso dice pilares 14 y 16, póntico 15, y los dos conectores con el área MEDIDA (9,07) y la pedida (9)",
           json.dumps(it["conectores"]))
        ok(abs(it["cam"]["alto_mm"] - 3.4) < 0.01 and abs(it["cam"]["caja_mm"][0] - 12) < 0.01,
           f"y el CAM recibe el puente en el marco de su eje común: 12 de largo y 3,4 de alto (el cilindro), {it['cam']['caja_mm']}")
        cat = catalogar(d)
        ok(not cat["sin_identificar"] and not cat["ambiguedades"]
           and [p.tramo for p in cat["identificadas"] if p.rol == "puente"] == [(14, 15, 16)],
           "y el mismo CAD lo vuelve a leer: puente superior 14-15-16, nada sin identificar")
        ok("pónticos        : 15" in r["pedido"] and "conector 14-15" in r["pedido"], "y el pedido en texto los nombra")
    me.cerrar()

# ══ 10. SANEAR AL IMPORTAR ═════════════════════════════════════════════════════════════════════════════════════════
#
# El servidor no sanea distinto que el módulo: mismo reporte, y la malla saneada QUEDA en memoria. Primero una forma
# analítica con dos defectos de cuenta conocida (un agujero de 4 aristas y una miga de 2 caras), en PLY.
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

from sanear_escaneo import leer, sanear  # noqa: E402

m.cerrar()
m = Motor(SALIDA)
n_, h_ = 41, 0.25
x_ = (np.arange(n_) - (n_ - 1) / 2) * h_
X_, Y_ = np.meshgrid(x_, x_, indexing="ij")
Vd = np.c_[X_.ravel(), Y_.ravel(), (3 - 0.04 * (X_ ** 2 + Y_ ** 2)).ravel()]
i_, j_ = np.meshgrid(np.arange(n_ - 1), np.arange(n_ - 1), indexing="ij")
a_ = (i_ * n_ + j_).ravel()
Fd = np.vstack([np.c_[a_, a_ + n_, a_ + n_ + 1], np.c_[a_, a_ + n_ + 1, a_ + 1]])
hueco = 20 * (n_ - 1) + 20                       # el cuadrado (20, 20): sus dos triángulos
Fd = np.delete(Fd, [hueco, hueco + (n_ - 1) ** 2], axis=0)
Vd = np.vstack([Vd, [[20, 20, 0], [20.5, 20, 0], [20.5, 20.5, 0]]])
Fd = np.vstack([Fd, [[len(Vd) - 3, len(Vd) - 2, len(Vd) - 1]]])
ply = os.path.join(SALIDA, "cupula_defectos.ply")
trimesh.Trimesh(Vd, Fd, process=False).export(ply)
r = m.pedir("abrir_malla", ruta=ply)
ok(r.get("ok") and r["resultado"]["pedazos"] == 2, "abre la cúpula con defectos: 2 pedazos", str(r.get("error")))
r = m.pedir("sanear_malla", malla="cupula_defectos")
g = r.get("resultado", {})
cod = {x["codigo"]: x for x in g.get("hallazgos", [])}
ok(r.get("ok") and g.get("aprueba") and cod.get("migas", {}).get("cantidad") == 1
   and cod.get("agujeros_tapados", {}).get("cantidad") == 1,
   "sanear_malla quita la miga y tapa el agujero, y lo dice", str(r.get("error") or sorted(cod))[:200])
ok(g.get("desplazamiento_max_mm") == 0.0 and os.path.exists(os.path.join(SALIDA, g.get("archivo", "-"))),
   "sin mover un vértice, y escribe el .drc nuevo para ver")
ok("vertices" not in g and "caras" not in g, "la geometría no viaja por el cable")
directo = sanear(*leer(ply))
ok([(x["codigo"], x["cantidad"]) for x in g["hallazgos"]] == [(x["codigo"], x["cantidad"]) for x in
                                                               directo["hallazgos"]],
   "y el reporte es el del módulo llamado a mano")
cap = m.pedir("capacidades")["resultado"]
ok("sanear_malla" in cap["operaciones"], "y figura en las capacidades")
# la malla en memoria es la saneada: sanear de nuevo ya no encuentra migas en ELLA... pero sanea desde el archivo,
# así que el reporte se repite igual (es el del archivo), y la huella del resultado también
r2 = m.pedir("sanear_malla", malla="cupula_defectos")
ok(r2["ok"] and r2["resultado"]["sha256_resultado"] == g["sha256_resultado"],
   "sanear dos veces da la MISMA malla (se parte del archivo, no de lo ya saneado)")
r = m.pedir("sanear_malla", malla="cupula_defectos", umbrales={"agujero_max_mm": {"valor": 1.0}})
ok(r["ok"] and not r["resultado"]["aprueba"] and "fuente" in r["resultado"]["avisos"][0],
   "un umbral sin fuente es una negativa que lo dice, no una excepción")
r = m.pedir("sanear_malla", malla="no_cargada")
ok(r["ok"] and not r["resultado"]["aprueba"] and "abrir_malla" in r["resultado"]["avisos"][0],
   "y una malla no cargada, también")

# ══ EDITAR A MANO (editar_malla): la miga de un clic, deshacer, cerrar el agujero, y la selección vacía ══════════════
r = m.pedir("abrir_malla", ruta=ply)
caras0 = r["resultado"]["triangulos"]
r = m.pedir("editar_malla", malla="cupula_defectos", accion="borrar", punto=[20.2, 20.1, 0])
g = r.get("resultado", {})
ok(r.get("ok") and g.get("aprueba") and g["triangulos"] == caras0 - 1 and g["pedazos"] == 1 and g["deshacer"] == 1,
   "un clic sobre la miga y «borrar» saca ese triángulo y nada más", f"{caras0} → {g.get('triangulos')} caras")
r = m.pedir("editar_malla", malla="cupula_defectos", accion="deshacer")
ok(r.get("ok") and r["resultado"]["triangulos"] == caras0 and r["resultado"]["pedazos"] == 2,
   "deshacer la devuelve como estaba")
m.pedir("editar_malla", malla="cupula_defectos", accion="borrar", punto=[20.2, 20.1, 0])
r = m.pedir("editar_malla", malla="cupula_defectos", accion="cerrar_agujeros", max_diametro_mm=1.0)
g = r.get("resultado", {})
ok(r.get("ok") and g.get("aprueba") and len(g["editado"]["agujeros"]["cerrados"]) == 1 and g["triangulos"] == caras0 - 1 + 2,
   "cerrar agujeros de hasta 1 mm tapa el cuadrado que falta (dos triángulos por orejas)",
   str(g.get("editado", {}).get("agujeros", {}).get("cerrados")))
r = m.pedir("editar_malla", malla="cupula_defectos", accion="cerrar_agujeros", max_diametro_mm=1.0)
ok(r.get("ok") and not r["resultado"]["aprueba"], "contraprueba: otra vez ya no hay agujero que cerrar, y lo dice")
r = m.pedir("editar_malla", malla="cupula_defectos", accion="contar", punto=[0, 0, 3])
ok(r.get("ok") and r["resultado"]["caras_marcadas"] == r["resultado"].get("caras_marcadas", -1) > 0
   and m.pedir("editar_malla", malla="cupula_defectos", accion="deshacer")["resultado"]["triangulos"] == caras0 - 1,
   "«contar» marca sin tocar: deshacer vuelve un paso, no dos", f"{r['resultado'].get('caras_marcadas')} caras")
m.pedir("editar_malla", malla="cupula_defectos", accion="cerrar_agujeros", max_diametro_mm=1.0)
r = m.pedir("editar_malla", malla="cupula_defectos", accion="deshacer")
r = m.pedir("editar_malla", malla="cupula_defectos", accion="deshacer")    # vuelve la miga
r = m.pedir("editar_malla", malla="cupula_defectos", accion="quitar_pedazos", max_caras=5)
ok(r.get("ok") and r["resultado"]["aprueba"] and r["resultado"]["pedazos"] == 1 and r["resultado"]["triangulos"] == caras0 - 1,
   "«quitar pedazos» de menos de 5 triángulos saca la miga y deja la cúpula", f"{r['resultado'].get('pedazos')} pedazo")
r = m.pedir("editar_malla", malla="cupula_defectos", accion="quitar_pedazos", max_caras=5)
ok(r.get("ok") and not r["resultado"]["aprueba"], "contraprueba: otra vez ya no hay migas, y lo dice")
m.pedir("editar_malla", malla="cupula_defectos", accion="cerrar_agujeros", max_diametro_mm=1.0)
# un polígono que no toca la malla: selección vacía, no se toca nada
_ident = np.eye(4).T.ravel().tolist()
r = m.pedir("editar_malla", malla="cupula_defectos", accion="borrar", poligono=[[5, 5], [6, 5], [6, 6]], matriz=_ident)
ok(r.get("ok") and not r["resultado"]["aprueba"] and "vacía" in r["resultado"]["avisos"][0],
   "un polígono que no toca la malla no borra nada y lo dice")
r = m.pedir("guardar_caso", piezas=[{"fdi": 16, "malla": "cupula_defectos"}])
ok(r.get("ok") and not r["resultado"]["aprueba"], "el caso no se guarda sobre una malla sin margen o editada")

if os.path.isdir(caso):
    sup, inf = (os.path.join(caso, f"001_{x}JawScan.stl") for x in ("Upper", "Lower"))
    m.pedir("abrir_malla", ruta=inf)
    m.pedir("abrir_malla", ruta=sup)
    m.pedir("sanear_malla", malla="001_LowerJawScan")
    r = m.pedir("sanear_malla", malla="001_UpperJawScan", antagonista="001_LowerJawScan")
    g = r.get("resultado", {})
    d = sanear(*leer(sup))
    ok(r.get("ok") and [(x["codigo"], x["cantidad"]) for x in g["hallazgos"]]
       == [(x["codigo"], x["cantidad"]) for x in d["hallazgos"]],
       "sobre la arcada real, el mismo reporte que el módulo: "
       + ", ".join(f"{x['codigo']}={x['cantidad']}" for x in d["hallazgos"]), str(r.get("error"))[:200])
    e = g.get("entre_arcadas", {})
    ok(e.get("enfrentadas", {}).get("confirma") is True and 0 <= e.get("penetracion_max_mm", -1) < 0.3,
       f"y con el antagonista: las oclusales se miran y se meten {e.get('penetracion_max_mm', 0) * 1000:.0f} µm")

if os.path.isdir(BANCO):
    # EL CASO GUARDA EL SANEADO y al reabrirlo se sanea igual (misma huella) y da el mismo marco.
    m.cerrar()
    m = Motor(SALIDA)
    carpeta = os.path.join(SALIDA, "caso_001_16")
    for n in ("arcada_preparada", "antagonista"):
        m.pedir("abrir_malla", ruta=os.path.join(carpeta, n + ".stl"))
    margen_v = np.array(json.load(open(os.path.join(BANCO, "verdad.json")))["margen_mm"])
    m.pedir("margen", malla="arcada_preparada", clics=margen_v[::30].tolist())
    r = m.pedir("sanear_malla", malla="arcada_preparada")
    g = r.get("resultado", {})
    ok(r.get("ok") and g.get("aprueba") and g["margen"]["desplazamiento_max_mm"] == 0.0,
       f"la arcada preparada se sanea con el margen protegido: {g.get('margen', {}).get('vertices_en_zona')} "
       f"vértices a ≤ 1 mm, ninguno movido", str(r.get("error"))[:200])
    pz = [{"fdi": 16, "malla": "arcada_preparada", "antagonista": "antagonista"}]
    r = m.pedir("guardar_caso", ruta=os.path.join(carpeta, "saneado.json"), piezas=pz)
    doc = json.load(open(os.path.join(carpeta, "saneado.json")))
    s_ = doc["mallas"]["arcada_preparada"].get("saneado", {})
    ok(r["ok"] and s_.get("sha256_resultado") == g["sha256_resultado"] and s_.get("con_margen") is True
       and "saneado" not in doc["mallas"]["antagonista"],
       "el documento guarda el saneado de la arcada (umbrales, pasos, huella) y no inventa uno para el antagonista")
    T1 = np.array(r["resultado"]["piezas"][0]["mundo_a_pieza"])
    m.cerrar()
    m = Motor(SALIDA)
    r = m.pedir("abrir_caso", ruta=os.path.join(carpeta, "saneado.json"))
    a_ = r.get("resultado", {})
    ok(r.get("ok") and a_.get("aprueba") and a_["mallas"]["arcada_preparada"]["saneado"]["reproduce"] is True,
       "al reabrir se sanea de nuevo y da la MISMA malla (misma huella)", str(r.get("error"))[:200])
    r2 = m.pedir("guardar_caso", ruta=os.path.join(carpeta, "saneado2.json"), piezas=pz)
    ok(r2.get("ok") and np.array_equal(np.array(r2["resultado"]["piezas"][0]["mundo_a_pieza"]), T1),
       "y el marco recalculado sobre lo reabierto y saneado da idéntico, bit a bit")

m.cerrar()
shutil.rmtree(SALIDA, ignore_errors=True)

# ══ RETENCIÓN DEL PILAR CONTRA EL EJE DEL PUENTE (por el proceso, sobre el banco) ═══════════════════════════════════
# El pilar 14 de 012 se talló a ≥ 5° por pared contra el eje común: no retiene y aprueba. Con el eje inclinado más que
# su pared más paralela, hacia el lado de esa pared, sí retiene, no aprueba y el aviso lo dice. Con medio margen no se
# puede cortar el muñón: no aprueba y dice que no se midió (no inventa una conicidad).
_P = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/puentes/012_14-15-16")
if os.path.exists(_P):
    from munon import conicidad as _conicidad, munon as _munon  # noqa: E402
    _v = json.load(open(os.path.join(_P, "verdad.json")))
    _eje = np.asarray(_v["eje_comun"]["vector"], float)
    _M = np.asarray(_v["pilares"]["14"]["margen_mm"], float)
    SALIDA = tempfile.mkdtemp(prefix="motor_prueba_")
    m = Motor(SALIDA)
    m.pedir("abrir_malla", ruta=os.path.join(_P, "arcada_superior_preparada.stl"), nombre="arcada012")
    r = m.pedir("retencion_pilar", malla="arcada012", margen=_M.tolist(), eje=_eje.tolist(), fdi=14)
    g = r.get("resultado", {})
    ok(r.get("ok") and g.get("aprueba") is True and g["conicidad"]["retentivos"] == 0,
       "retencion_pilar: el 14 de 012 no retiene contra el eje común", f"mín {g.get('conicidad', {}).get('min_grados')}°")
    # el eje inclinado hacia donde peor queda (lo busca la función directa sobre la malla que cargó el Motor: la soldada)
    _m = trimesh.load(os.path.join(_P, "arcada_superior_preparada.stl"), process=True)
    _c = _munon(_m.vertices, _m.faces, _M, _eje)["caras"]
    _x = np.cross(_eje, [1.0, 0, 0]); _x /= np.linalg.norm(_x)
    _b = np.radians(g["conicidad"]["min_grados"] + 3.0)
    _ejes = [trimesh.transformations.rotation_matrix(sg * _b, ax)[:3, :3] @ _eje for ax in (_x, np.cross(_eje, _x)) for sg in (1, -1)]
    _peor = min(_ejes, key=lambda e: _conicidad(_m.vertices, _m.faces, _c, _M, e)["min_grados"])
    r = m.pedir("retencion_pilar", malla="arcada012", margen=_M.tolist(), eje=_peor.tolist(), fdi=14)
    g = r.get("resultado", {})
    ok(r.get("ok") and g.get("aprueba") is False and g["conicidad"]["retentivos"] > 0 and "retiene" in g["avisos"][0],
       "y con el eje inclinado más que su pared más paralela, retiene y no aprueba", (g.get("avisos") or [""])[0][:140])
    r = m.pedir("retencion_pilar", malla="arcada012", margen=_M.tolist(), eje=_eje.tolist(), fdi=14, malla_munon=True)
    _mu = r.get("resultado", {}).get("munon", {})
    _P3 = np.asarray(_mu.get("posiciones", []), float).reshape(-1, 3)
    _I3 = np.asarray(_mu.get("indices", []), int).reshape(-1, 3)
    _d = trimesh.proximity.closest_point(_m, _P3[:: max(1, len(_P3) // 300)])[1] if len(_P3) else np.array([1.0])
    ok(len(_I3) == len(_c) and _I3.max() < len(_P3) and float(_d.max()) < 1e-3,
       "con malla_munon devuelve el muñón solo: las mismas caras que mide, sobre la arcada", f"{len(_I3)} caras vs {len(_c)}")
    r = m.pedir("retencion_pilar", malla="arcada012", margen=_M[: len(_M) // 2].tolist(), eje=_eje.tolist(), fdi=14)
    g = r.get("resultado", {})
    ok(r.get("ok") and g.get("aprueba") is False and g.get("medido") is False and "No se pudo medir" in g["avisos"][0],
       "con medio margen no se mide: no aprueba y lo dice", (g.get("avisos") or [""])[0][:140])
    # el eje común desde los muñones: arrancando 8° corrido del eje con que se tallaron los dos pilares, vuelve a él
    _M16 = np.asarray(_v["pilares"]["16"]["margen_mm"], float)
    _e8 = trimesh.transformations.rotation_matrix(np.radians(8), _x)[:3, :3] @ _eje
    r = m.pedir("eje_comun_munones", eje=_e8.tolist(), pilares=[{"malla": "arcada012", "margen": _M.tolist(), "fdi": 14},
                                                               {"malla": "arcada012", "margen": _M16.tolist(), "fdi": 16}])
    g = r.get("resultado", {})
    _a = float(np.degrees(np.arccos(np.clip(np.asarray(g.get("eje", [0, 0, 0])) @ _eje, -1, 1)))) if g.get("eje") else 99
    ok(r.get("ok") and g.get("aprueba") and _a < 1.0 and g["retentiva_mm2"] < g["retentiva_eje0_mm2"],
       "eje_comun_munones: desde 8° corrido vuelve al eje del tallado de 012 (14 y 16)",
       f"a {_a:.2f}° del tallado, retentiva {g.get('retentiva_eje0_mm2', 0):.2f} → {g.get('retentiva_mm2', 0):.2f} mm²")
    r = m.pedir("eje_comun_munones", eje=_eje.tolist(), pilares=[{"malla": "arcada012", "margen": _M.tolist(), "fdi": 14}])
    ok(r.get("ok") and r["resultado"]["aprueba"] is False, "contraprueba: con un solo pilar no hay eje de puente")
    m.cerrar()
    shutil.rmtree(SALIDA, ignore_errors=True)

# ══ UN CASO CON EL PROYECTO DE OTRO CAD ═════════════════════════════════════════════════════════════════════════════
# Una esfera de radio 10 llamada «upperjaw»: mide 1257 mm², en la banda de la mordida, así que el veto por área la deja
# sin identificar (es lo que le pasa a un escaneo de cuadrante). Con un .scanInfo cuyo margen (el ecuador) está sobre
# ella, el catálogo la acepta diciendo por qué; con el margen a 1 mm, no (el lector no lo ofrece y la declaración sola
# no alcanza).
def _scaninfo(radio_margen):
    t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    pts = "".join(f"<Vec3><x>{radio_margen * np.cos(a)}</x><y>{radio_margen * np.sin(a)}</y><z>0</z></Vec3>" for a in t)
    return (f'<?xml version="1.0"?><ScanInfo><Teeth><ScanTooth><Number>16</Number><ReconstructionType>AnatomicCrown'
            f'</ReconstructionType><ToothScanFileName>caso-upperjaw.stl</ToothScanFileName><PreparationMargin>{pts}'
            f'</PreparationMargin></ScanTooth></Teeth></ScanInfo>')
for _radio, _acepta in ((10.0, True), (11.0, False)):
    _c = tempfile.mkdtemp(prefix="motor_proyecto_")
    trimesh.creation.icosphere(subdivisions=5, radius=10.0).export(os.path.join(_c, "caso-upperjaw.stl"))
    open(os.path.join(_c, "caso.scanInfo"), "w").write(_scaninfo(_radio))
    m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
    g = m.pedir("catalogar", carpeta=_c)["resultado"]
    _arc = [p for p in g["identificadas"] if p["archivo"] == "caso-upperjaw.stl"]
    _pro = g.get("proyecto") or {}
    if _acepta:
        ok(_arc and _arc[0]["origen"] == "proyecto" and any("medido sobre su superficie" in a for a in _arc[0]["avisos"])
           and _pro.get("piezas") and _pro["piezas"][0]["margen"] and any(p["rol"] == "proyecto" for p in g["identificadas"]),
           "catalogar con proyecto: el margen medido sobre la esfera la acepta como arcada (y el .scanInfo es del caso)",
           f"{[p['etiqueta'] + '/' + str(p['origen']) for p in g['identificadas']]}")
    else:
        ok(not _arc and not _pro["piezas"][0]["margen"],
           "contraprueba: con el margen a 1 mm la esfera sigue sin identificar (la declaración sola no alcanza)",
           f"{[p['archivo'] for p in g['sin_identificar']]}")
    m.cerrar()
    shutil.rmtree(_c, ignore_errors=True)

# ══ EL COLOR DEL ESCANEO ═════════════════════════════════════════════════════════════════════════════════════════════
# Una esfera roja arriba y azul abajo, como PLY con color por vértice y como OBJ con textura (una imagen de dos franjas,
# la v de cada vértice según su altura). Decodificando la vista, cada vértice tiene que traer el color de SU lado:
# Draco reordena los puntos y el color tiene que viajar con ellos. Contrapruebas: un STL no trae color, y una textura
# que no está en la carpeta se dice.
import trimesh  # noqa: E402
import DracoPy  # noqa: E402
from PIL import Image  # noqa: E402
import numpy as np  # noqa: E402

_c = tempfile.mkdtemp(prefix="motor_color_")
_esf = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
_arriba = _esf.vertices[:, 2] > 0
_col = np.where(_arriba[:, None], [220, 30, 30, 255], [30, 30, 220, 255]).astype(np.uint8)
trimesh.Trimesh(_esf.vertices, _esf.faces, vertex_colors=_col, process=False).export(os.path.join(_c, "color.ply"))
_img = Image.new("RGB", (8, 8))
_img.paste((220, 30, 30), (0, 0, 8, 4))           # la mitad de ARRIBA de la imagen (v alto) es roja
_img.paste((30, 30, 220), (0, 4, 8, 8))
_uv = np.c_[np.full(len(_esf.vertices), 0.5), np.where(_arriba, 0.8, 0.2)]
_tex = trimesh.Trimesh(_esf.vertices, _esf.faces, process=False,
                       visual=trimesh.visual.TextureVisuals(uv=_uv, image=_img))
_tex.export(os.path.join(_c, "textura.obj"))
trimesh.Trimesh(_esf.vertices, _esf.faces).export(os.path.join(_c, "gris.stl"))
m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
for _n, _de in (("color.ply", "vértices"), ("textura.obj", "textura")):
    r = m.pedir("abrir_malla", ruta=os.path.join(_c, _n))["resultado"]
    _d = DracoPy.decode(open(os.path.join(m.salida, r["archivo"]), "rb").read())
    _p, _k = np.asarray(_d.points), None if _d.colors is None else np.asarray(_d.colors)
    _bien = 0 if _k is None else np.mean(np.where(_p[:, 2] > 0.1, _k[:, 0] > 150, _k[:, 2] > 150)[np.abs(_p[:, 2]) > 0.1])
    ok(r["color"] == _de and _bien == 1.0, f"el color de {_n} ({_de}) viaja en la vista, cada vértice el de su lado",
       f"{r['color']} · {_bien:.3f}")
r = m.pedir("abrir_malla", ruta=os.path.join(_c, "gris.stl"))["resultado"]
_d = DracoPy.decode(open(os.path.join(m.salida, r["archivo"]), "rb").read())
ok(r["color"] is None and _d.colors is None, "contraprueba: un STL no trae color, y la vista tampoco")
os.remove(os.path.join(_c, [x for x in os.listdir(_c) if x.endswith(".png")][0]))
r = m.pedir("abrir_malla", ruta=os.path.join(_c, "textura.obj"))["resultado"]
ok(r["color"] is None and any("textura" in x for x in r["avisos"]), "y sin la imagen de la textura se dice", str(r["avisos"]))
m.cerrar()
shutil.rmtree(_c, ignore_errors=True)

# ══ LA MORDIDA POR EL CABLE: APOYAR, GUARDAR Y REABRIR ════════════════════════════════════════════════════════════════
# 001 viene con las arcadas metidas 34 µm. Apoyada y aplicada, la penetración queda en 0; guardado el caso, un motor
# NUEVO lo reabre con la pose (la penetración sigue en 0). Contraprueba: el antagonista abierto del archivo, sin la pose,
# sigue metido.
if os.path.isdir(BANCO):
    import numpy as np  # noqa: E402
    carpeta = os.path.join(SALIDA, "mordida_001")
    os.makedirs(carpeta)
    for n in ("arcada_preparada.stl", "antagonista.stl"):
        os.symlink(os.path.join(BANCO, n), os.path.join(carpeta, n))
    m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
    for n in ("arcada_preparada", "antagonista"):
        m.pedir("abrir_malla", ruta=os.path.join(carpeta, n + ".stl"))
    r = m.pedir("asentar_mordida", malla="antagonista", antagonista="arcada_preparada", modo="apoyar", aplicar=True)
    g = r.get("resultado", {})
    ok(r.get("ok") and g.get("aplicada") and g["antes"]["penetracion_max_mm"] > 0.02 and g["despues"]["penetracion_max_mm"] < 0.005
       and g.get("archivo", "").endswith(".drc"),
       "asentar_mordida: 001 metida se apoya y se aplica (vista nueva)", f"{str(r.get('error'))[:200]} {g.get('antes')} → {g.get('despues')}")
    r = m.pedir("asentar_mordida", malla="antagonista", antagonista="arcada_preparada")
    ok(r.get("ok") and r["resultado"]["antes"]["penetracion_max_mm"] < 0.005,
       "y lo que viene después ve el antagonista apoyado", str(r["resultado"]["antes"]))
    margen_v = np.array(json.load(open(os.path.join(BANCO, "verdad.json")))["margen_mm"])
    m.pedir("margen", malla="arcada_preparada", clics=margen_v[::30].tolist())
    # la 16 es la preparada: la arcada movida es la preparada, y el caso guarda su pose
    r = m.pedir("guardar_caso", piezas=[{"fdi": 16, "malla": "arcada_preparada", "antagonista": "antagonista"}])
    g = r.get("resultado", {})
    doc = json.load(open(g["ruta"])) if g.get("ruta") else {}
    ok(r.get("ok") and "pose" in doc.get("mallas", {}).get("arcada_preparada", {}) and "pose" not in doc["mallas"]["antagonista"],
       "el caso guarda la pose de la arcada movida (y sólo de ella)", str(r.get("error") or g.get("avisos"))[:200])
    m.cerrar()
    m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
    r = m.pedir("abrir_caso", ruta=g["ruta"])
    r2 = m.pedir("asentar_mordida", malla="antagonista", antagonista="arcada_preparada")
    ok(r.get("ok") and r["resultado"]["aprueba"] and r2["resultado"]["antes"]["penetracion_max_mm"] < 0.005,
       "un motor nuevo reabre el caso con la mordida apoyada", str(r2["resultado"]["antes"]))
    m.cerrar()
    m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
    for n in ("arcada_preparada", "antagonista"):
        m.pedir("abrir_malla", ruta=os.path.join(carpeta, n + ".stl"))
    r = m.pedir("asentar_mordida", malla="antagonista", antagonista="arcada_preparada")
    ok(r["resultado"]["antes"]["penetracion_max_mm"] > 0.02,
       "contraprueba: abiertas del archivo, sin la pose, siguen metidas", str(r["resultado"]["antes"]))
    r = m.pedir("asentar_mordida", malla="antagonista", antagonista="no_esta")
    ok(not r["resultado"]["aprueba"] and "no está cargada" in r["resultado"]["avisos"][0], "y sin el antagonista cargado se niega")
    m.cerrar()

# ══ LA FÉRULA POR EL PROCESO: PROPUESTA, DISEÑO Y ARCHIVOS ═══════════════════════════════════════════════════════════
# El diente de revolución de pruebas/ferula.py (ecuador r 4 en z 3, cúspide en z 8) más una losa arriba de antagonista.
# Sin antagonista ni eje la propuesta se niega (el lado oclusal no se adivina); con la losa, el eje sale +Z. El diseño
# escribe STL y Draco estancos; sin fuente se niega por el cable igual que en el módulo.
_src = open(os.path.join(MOTOR, "pruebas", "ferula.py")).read()
_ns = {"__file__": os.path.join(MOTOR, "pruebas", "ferula.py")}
exec(_src[:_src.index("def cotas(")], _ns)
SALIDA = tempfile.mkdtemp(prefix="motor_prueba_")
m = Motor(SALIDA)
_rd = os.path.join(SALIDA, "diente_ferula.stl"); trimesh.Trimesh(_ns["V"], _ns["F"], process=False).export(_rd)
_rl = os.path.join(SALIDA, "losa_ferula.stl")
_losa = trimesh.creation.box(extents=[30, 30, 2]); _losa.apply_translation([0, 0, 13.0]); _losa.export(_rl)
m.pedir("abrir_malla", ruta=_rd, nombre="diente_f"); m.pedir("abrir_malla", ruta=_rl, nombre="losa_f")
g = m.pedir("ferula_propuesta", malla="diente_f")["resultado"]
ok(not g["aprueba"] and "antagonista" in g["avisos"][0], "ferula_propuesta sin antagonista ni eje se niega", g["avisos"][0][:80])
g = m.pedir("ferula_propuesta", malla="diente_f", antagonista="losa_f", profundidad_mm=3.0)["resultado"]
ok(not g["aprueba"] and "arcada completa" in g["avisos"][0],
   "un diente solo no es una arcada: su plano no da el eje y la propuesta lo dice", g["avisos"][0][:90])
g = m.pedir("ferula_propuesta", malla="diente_f", eje=[0, 0, 2], profundidad_mm=3.0)["resultado"]
_b = np.asarray(g.get("borde", [[0, 0, 0]]), float)
ok(g.get("aprueba") and abs(np.hypot(_b[:, 0], _b[:, 1]).mean() - 3.5) < 0.1 and abs(_b[:, 2].mean() - 5.0) < 0.2,
   "con el eje mandado propone el borde: 3 mm bajo la cúspide (z = 5), donde el diente mide r = 3 + sen(5π/6) = 3,5",
   f"r medio {np.hypot(_b[:, 0], _b[:, 1]).mean():.2f}, z {(_b[:, 2].min(), _b[:, 2].max()) if len(_b) else ''}")
_cot = {"separador_mm": 0.1, "retencion_mm": 0.0, "espesor_oclusal_mm": 2.0, "espesor_periferico_mm": 1.5,
        "impronta_mm": 0.0, "espesor_minimo_mm": 1.0, "fuente": "arnés: valores de prueba, NO clínicos"}
r = m.pedir("ferula", malla="diente_f", eje=[0, 0, 1], borde=_ns["borde"].tolist(), cotas=_cot)
g = r.get("resultado", {})
ok(r.get("ok") and g.get("aprueba") and g["validacion"]["aristas_borde"] == 0 and os.path.exists(os.path.join(SALIDA, g["stl"]))
   and os.path.exists(os.path.join(SALIDA, g["archivo"])),
   "ferula: estanca, aprueba y escribe el STL y el Draco", f"{g.get('validacion')} · {'; '.join(g.get('avisos', []))[:120]}")
ok(g.get("espesor") and abs(g["espesor"]["oclusal_mediana_mm"] - 2.0) < 0.1 and abs(g["separador"]["mediana_mm"] - 0.1) < 0.05,
   "y devuelve lo medido sobre la malla (oclusal ≈ 2,0, separador ≈ 0,1), no la cota", f"{g.get('espesor')}")
_ap = {"puntos": [[0, -10, 0], [0, 10, 0]]}
g = m.pedir("ferula", malla="diente_f", eje=[0, 0, 1], borde=_ns["borde"].tolist(), cotas=_cot, aplanar=_ap)["resultado"]
ok(not g["aprueba"] and "hacia" in g["avisos"][0], "aplanar sobre un diente solo sin decir hacia dónde está el posterior se niega",
   g["avisos"][0][:90])
g = m.pedir("ferula", malla="diente_f", eje=[0, 0, 1], borde=_ns["borde"].tolist(),
            cotas={**_cot, "angulo_bloqueo_grados": 10.0}, aplanar={**_ap, "hacia": [1, 0, 0]})["resultado"]
ok(g.get("aprueba") and g.get("aplanado") and abs(g["aplanado"]["plano_mm"] - 10.1) < 0.06,
   "con «hacia» aplana (plano a 10,1) y acepta el ángulo de bloqueo por el cable", f"{g.get('aplanado')} · {g.get('avisos')}")
g = m.pedir("ferula", malla="diente_f", eje=[0, 0, 1], borde=_ns["borde"].tolist(),
            cotas={**_cot, "suavizado_base_mm": 9.0})["resultado"]
ok(not g["aprueba"] and "alisado de la base" in g["avisos"][0], "el alisado llega por el cable (9 mm de base, fuera de rango, se niega)",
   g["avisos"][0][:90])
g = m.pedir("ferula", malla="diente_f", eje=[0, 0, 1], borde=_ns["borde"].tolist(), cotas={**_cot, "impronta_mm": 0.2}, antagonista="losa_f",
            articulador={"en": "mandibula", "montaje": {"lado_bonwill_mm": 101.6, "angulo_balkwill_grados": 26.0, "fuente": "x"},
                         "condilos": {"izquierdo": {"guia_grados": 30, "bennett_grados": 15}, "derecho": {"guia_grados": 30, "bennett_grados": 15}, "fuente": "x"}})["resultado"]
gc_ = m.pedir("ferula", malla="diente_f", eje=[0, 0, 1], borde=_ns["borde"].tolist(), cotas={**_cot, "impronta_mm": 0.2}, antagonista="losa_f",
              cierre={"en": "mandibula", "montaje": {"lado_bonwill_mm": 101.6, "angulo_balkwill_grados": 26.0, "fuente": "x"}})["resultado"]
rpp_ = m.pedir("rampa_propuesta", malla="no_hay", antagonista="losa_f")["resultado"]
ok(not rpp_["aprueba"] and "primero `ferula`" in rpp_["avisos"][0], "la rampa propuesta sin férula diseñada se niega y dice qué falta",
   rpp_["avisos"][0][:80])
ok(not gc_["aprueba"] and "arcada completa" in gc_["avisos"][0],
   "el cierre por el arco llega por el cable; sobre un diente solo no hay montaje y se niega con el motivo", str(gc_["avisos"])[:120])
ok("vertices" not in g and "desoclusion" not in g and any("articulador" in x and "arcada completa" in x for x in g.get("avisos", [])),
   "la comprobación con el articulador llega por el cable; sobre un diente solo no hay montaje y lo dice (la férula igual sale)",
   str(g.get("avisos"))[:160])
g = m.pedir("ferula", malla="diente_f", eje=[0, 0, 1], borde=_ns["borde"].tolist(), cotas={**_cot, "fuente": ""})["resultado"]
ok(not g["aprueba"] and "fuente" in g["avisos"][0].lower(), "sin fuente se niega también por el cable", g["avisos"][0][:80])
g = m.pedir("ferula", malla="diente_f", eje=[0, 0, 1], borde=_ns["borde"].tolist(), cotas=_cot, antagonista="no_cargada")["resultado"]
ok(not g["aprueba"] and "no está cargado" in g["avisos"][0], "un antagonista que no está cargado se dice")
m.cerrar()
shutil.rmtree(SALIDA, ignore_errors=True)

# ══ LA BARRA SOBRE IMPLANTES POR EL CABLE ════════════════════════════════════════════════════════════════════════════
# La encía plana de pruebas/barra.py y dos implantes a x = ±10: estanca, sección 8 y separación 0,5 medidas, STL y Draco
# escritos; sin fuente se niega igual que en el módulo.
_src = open(os.path.join(MOTOR, "pruebas", "barra.py")).read()
_ns = {"__file__": os.path.join(MOTOR, "pruebas", "barra.py")}
exec(_src[:_src.index("# 1. la curva")], _ns)
SALIDA = tempfile.mkdtemp(prefix="motor_prueba_")
m = Motor(SALIDA)
_re = os.path.join(SALIDA, "encia_barra.stl"); trimesh.Trimesh(_ns["V0"], _ns["F0"], process=False).export(_re)
m.pedir("abrir_malla", ruta=_re, nombre="encia_b")
g = m.pedir("barra", malla="encia_b", implantes=[{"punto": [-10, 0, 0]}, {"punto": [10, 0, 0]}],
            cotas={"alto_mm": 4.0, "ancho_mm": 2.0, "separacion_encia_mm": 0.5, "area_conector_mm2": 6.0,
                   "diametro_pilar_mm": 4.0, "fuente": "arnés: valores de prueba, NO clínicos"})["resultado"]
ok(g.get("eje_comun") and np.allclose(g["eje_comun"], [0, 0, 1], atol=1e-6) and g["divergencia_grados"] == [0.0, 0.0],
   "sin eje, el Motor lo mide de la superficie del clic (encía plana → +Z)", f"{g.get('eje_comun')} · {g.get('avisos')}")
_cb = {"alto_mm": 4.0, "ancho_mm": 2.0, "separacion_encia_mm": 0.5, "area_conector_mm2": 6.0, "diametro_pilar_mm": 4.0,
       "fuente": "arnés: valores de prueba, NO clínicos"}
_imp = [{"punto": [-10, 0, -1], "eje": [0, 0, 1]}, {"punto": [10, 0, -1], "eje": [0, 0, 1]}]
r = m.pedir("barra", malla="encia_b", implantes=_imp, cotas=_cb)
g = r.get("resultado", {})
ok(r.get("ok") and g.get("aprueba") and g["validacion"]["aristas_borde"] == 0 and os.path.exists(os.path.join(SALIDA, g["stl"]))
   and os.path.exists(os.path.join(SALIDA, g["archivo"])), "barra: estanca, aprueba y escribe el STL y el Draco",
   f"{g.get('validacion')} · {g.get('avisos')}")
ok(abs(g["seccion"]["area_mediana_mm2"] - 8) < 0.16 and abs(g["separacion"]["min_mm"] - 0.5) < 0.03,
   "y devuelve lo medido (sección ≈ 8, separación ≈ 0,5)", f"{g.get('seccion')} {g.get('separacion')}")
g = m.pedir("barra", malla="encia_b", implantes=_imp, cotas={**_cb, "perfil": "hader", "ancho_mm": 3.0, "alto_mm": 4.5, "alma_mm": 1.2},
            secundaria={"holgura_mm": 0.3, "espesor_mm": 1.0, "fuente": "arnés"})["resultado"]
q_ = g.get("secundaria") or {}
ok(g.get("aprueba") and abs(g["seccion"]["area_mediana_mm2"] - g["area_analitica_mm2"]) / g["area_analitica_mm2"] < 0.025
   and q_.get("aprueba") and os.path.exists(os.path.join(SALIDA, q_.get("stl", "-"))) and "vertices" not in q_,
   "perfil Hader y secundaria por el cable: la sección es la analítica y la secundaria se escribe aparte (STL y Draco)",
   f"{g.get('seccion')} · {g.get('area_analitica_mm2')} · {q_.get('holgura')} {q_.get('espesor')} · {g.get('avisos')}")
g = m.pedir("barra", malla="encia_b", implantes=_imp, cotas={**_cb, "fuente": ""})["resultado"]
ok(not g["aprueba"] and "fuente" in g["avisos"][0].lower(), "barra sin fuente se niega también por el cable", g["avisos"][0][:80])
g = m.pedir("barra", malla="encia_b", implantes=_imp[:1], cotas=_cb)["resultado"]
ok(not g["aprueba"] and "dos implantes" in g["avisos"][0], "un implante solo no es una barra", g["avisos"][0][:80])
# el encerado por el cable: una caja con el techo en 9 sobre el centro, 5,5 de espacio → la sección baja a 6
_cj = trimesh.creation.box([12, 6, 3]); _cj.apply_translation([0, 0, 7.5]); _cj = _cj.subdivide_to_size(0.4)
_rc = os.path.join(SALIDA, "encerado_barra.stl"); _cj.export(_rc)
m.pedir("abrir_malla", ruta=_rc, nombre="encerado_b")
g = m.pedir("barra", malla="encia_b", implantes=_imp, cotas=_cb, encerado={"malla": "encerado_b", "espacio_mm": 5.5, "fuente": "arnés"})["resultado"]
g2 = m.pedir("barra", malla="encia_b", implantes=_imp, cotas=_cb, encerado={"malla": "no_esta", "espacio_mm": 5.5, "fuente": "arnés"})["resultado"]
ok(abs((g.get("seccion") or {}).get("area_min_mm2", 0) - 6) < 0.2 and (g.get("encerado") or {}).get("reducido_mm", 0) > 10
   and not g2["aprueba"] and "no está cargado" in g2["avisos"][0],
   "el encerado por el cable: la sección baja a 6 donde pasa por encima; uno que no está cargado se dice",
   f"{g.get('seccion')} · {g.get('encerado')}")
m.cerrar()
shutil.rmtree(SALIDA, ignore_errors=True)

# ══ EL CIERRE AL MARGEN, CONTRA UN VALOR CONOCIDO ═══════════════════════════════════════════════════════════════════
# Un cilindro de r 4 mm cerrado (de z = h a z = 6) y el margen = la circunferencia r 4 en z = 0. Con h = 0 el borde
# del sólido ES el margen: cierre ~0. Con h = 0,5 (un sólido que no llega) el cierre vale 0,5 en toda la vuelta.
from servidor import cierre_al_margen  # noqa: E402

_t = np.linspace(0, 2 * np.pi, 180, endpoint=False)
_margen = np.c_[4 * np.cos(_t), 4 * np.sin(_t), np.zeros_like(_t)]
for _h, _esperado in ((0.0, 0.0), (0.5, 0.5)):
    _cil = trimesh.creation.cylinder(radius=4.0, height=6.0 - _h, sections=360)
    _cil.apply_translation([0, 0, _h + (6.0 - _h) / 2])
    _c = cierre_al_margen(_cil.vertices, _cil.faces, _margen)
    ok(abs(_c["max_mm"] - _esperado) < 0.01 and abs(_c["media_mm"] - _esperado) < 0.01,
       f"cierre de un cilindro que {'llega al' if _h == 0 else 'queda 0,5 mm por encima del'} margen: {_esperado} mm",
       f"máx {_c['max_mm']:.4f} · media {_c['media_mm']:.4f} · {_c['puntos']} puntos")

# ══ EL ARTICULADOR POR EL CABLE ══════════════════════════════════════════════════════════════════════════════════════
# 001_16 del banco: el maxilar preparado y su antagonista. Sin fuente no corre; con todo, devuelve una matriz por paso
# (la de la mandíbula, que es el antagonista) y la holgura de cada vértice de la restauración en el recorrido.
_c16 = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos/001_16")
if os.path.isdir(_c16):
    import trimesh  # noqa: E402
    m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
    m.pedir("abrir_malla", ruta=os.path.join(_c16, "arcada_preparada.stl"))
    m.pedir("abrir_malla", ruta=os.path.join(_c16, "antagonista.stl"))
    _mo = {"lado_bonwill_mm": 101.6, "angulo_balkwill_grados": 26.0, "fuente": "prueba"}
    _co = {"izquierdo": {"guia_grados": 30, "bennett_grados": 15}, "derecho": {"guia_grados": 30, "bennett_grados": 15}}
    r = m.pedir("articulador", malla="arcada_preparada", antagonista="antagonista", fdi=16, montaje=_mo, condilos=_co,
                recorridos={"protrusion": 2.0})
    ok(r.get("ok") and not r["resultado"]["aprueba"] and "fuente" in " ".join(r["resultado"]["avisos"]),
       "articulador: sin la fuente de los cóndilos no corre", str(r.get("resultado", {}).get("avisos"))[:120])
    _ideal = trimesh.load(os.path.join(_c16, "corona_ideal.stl"), force="mesh")
    r = m.pedir("articulador", malla="arcada_preparada", antagonista="antagonista", fdi=16, montaje=_mo,
                condilos={**_co, "fuente": "prueba (no clínicos)"}, recorridos={"protrusion": 2.0, "lateral_derecha": 2.0},
                paso_mm=0.5, restauracion={"posiciones": _ideal.vertices.ravel().tolist()})
    g = r.get("resultado", {})
    _mv = g.get("movimientos", {})
    ok(r.get("ok") and g.get("movil") == "antagonista" and len(_mv.get("protrusion", {}).get("matrices", [])) == 5
       and len(g.get("restauracion", {}).get("holgura_dinamica_min", [])) == len(_ideal.vertices),
       "articulador por el cable: 5 matrices de la mandíbula en 2 mm a 0,5 y la holgura por vértice de la restauración",
       f"{str(r.get('error') or g.get('avisos'))[:160]}")
    m.cerrar()

# ══ EL ENCERADO POR EL CABLE ═════════════════════════════════════════════════════════════════════════════════════════
# La arcada 003 del banco segmentado (sus piezas unidas en un STL). Un clic en el borde incisal del 11 con simetría pone
# el 11 y el 21 espejado; el 21 cae cerca del 21 segmentado. Mover el 11 a mesial con simetría corre el 21 a SU mesial.
_seg = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/seg/003_UpperJawScan")
if os.path.isdir(_seg):
    import numpy as np  # noqa: E402
    import trimesh  # noqa: E402
    _sal = tempfile.mkdtemp(prefix="motor_prueba_")
    _a = trimesh.util.concatenate([trimesh.load(q, force="mesh") for q in sorted(glob.glob(os.path.join(_seg, "*.stl")))])
    _a.export(os.path.join(_sal, "arcada_003.stl"))
    _t11, _t21 = (trimesh.load(os.path.join(_seg, f"{f}.stl"), force="mesh") for f in (11, 21))
    _enc = trimesh.load(os.path.join(_seg, "encia.stl"), force="mesh").vertices.mean(0)
    _n = np.linalg.eigh(np.cov((_a.vertices - _a.vertices.mean(0)).T))[1][:, 0]
    _n = _n if (_t11.vertices.mean(0) - _enc) @ _n > 0 else -_n
    _clic = _t11.vertices[np.argmax(_t11.vertices @ _n)]
    m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
    m.pedir("abrir_malla", ruta=os.path.join(_sal, "arcada_003.stl"))
    r = m.pedir("encerado", malla="arcada_003", accion="colocar", fdi=11, punto=_clic.tolist(), simetria=True)
    g = r.get("resultado", {})
    _p = {q["fdi"]: q for q in g.get("piezas", [])}
    # la pieza de biblioteca no tiene el centro del diente segmentado (es más alta): lo que se compara es que el 21
    # quede respecto del 21 del paciente como el 11 respecto del suyo (003 es simétrica: 0,16 mm en pruebas/encerado.py)
    _d = {f: np.linalg.norm(np.asarray(_p[f]["centro"]) - t.vertices.mean(0)) if f in _p else 1e9
          for f, t in ((11, _t11), (21, _t21))}
    ok(r.get("ok") and g.get("aprueba") and sorted(_p) == [11, 21] and _p[21]["origen"] == "espejo de 11"
       and abs(_d[21] - _d[11]) < 0.5 and g.get("archivo", "").endswith(".drc"),
       "encerado: un clic en el 11 con simetría pone el 11 y el 21 espejado, respecto del 21 del paciente como el 11 del suyo",
       f"{str(r.get('error') or g.get('avisos'))[:160]} · 11 a {_d[11]:.2f} mm, 21 a {_d[21]:.2f} mm de los segmentados")
    _m21 = np.asarray(_p[21]["marco"][1]) if 21 in _p else np.zeros(3)
    _c21 = np.asarray(_p[21]["centro"]) if 21 in _p else np.zeros(3)
    r = m.pedir("encerado", malla="arcada_003", accion="mover", fdi=11, traslado_mm=[0, 0.5, 0], simetria=True)
    _q = {q["fdi"]: q for q in r.get("resultado", {}).get("piezas", [])}
    _dm = (np.asarray(_q[21]["centro"]) - _c21) @ _m21 if 21 in _q else 0
    ok(r.get("ok") and abs(_dm - 0.5) < 0.05, "mover el 11 a mesial con simetría corre el 21 a su mesial", f"{_dm:.3f} mm")
    r = m.pedir("encerado", malla="arcada_003", accion="medir")
    g = r.get("resultado", {})
    ok(r.get("ok") and all(v["estanca"] for v in g.get("medidas", {}).values()) and len(g.get("medidas", {})) == 2
       and os.path.exists(os.path.join(m.salida, g["stl"]["todas"])) if r.get("ok") else False,
       "medir: las dos estancas, un STL por pieza y uno con todas", str(g.get("medidas"))[:200])
    # la línea media marcada en el contacto 11-21: el 21 se rehace por el espejo corrido (en 003, simétrica, se corre
    # poco: 0,12 mm el plano, ~0,24 el 21) y sigue siendo el espejo del 11
    from scipy.spatial import cKDTree  # noqa: E402
    _dd, _ii = cKDTree(_t21.vertices).query(_t11.vertices)
    _k = int(np.argmin(_dd))
    _c21a = np.asarray({q["fdi"]: q for q in g["piezas"]}[21]["centro"])
    g = m.pedir("encerado", malla="arcada_003", accion="linea_media",
                punto=((_t11.vertices[_k] + _t21.vertices[_ii[_k]]) / 2).tolist())["resultado"]
    _q = {q["fdi"]: q for q in g.get("piezas", [])}
    _mv = float(np.linalg.norm(np.asarray(_q[21]["centro"]) - _c21a)) if 21 in _q else 0.0
    ok(g.get("aprueba") and _q[21]["origen"] == "espejo de 11" and 0.05 < _mv < 1.0,
       "línea media marcada: el 21 se rehace por el espejo corrido", f"se movió {_mv:.3f} mm")
    # esculpir con simetría: un toque en la vestibular del 11 y el 21 recibe el reflejado → los dos ganan el mismo
    # volumen y su centro se corre lo mismo; sin simetría, sólo el 11
    def _vols():
        g_ = m.pedir("encerado", malla="arcada_003", accion="medir")["resultado"]
        ms = {f: trimesh.load(os.path.join(m.salida, g_["stl"][str(f)] if str(f) in g_["stl"] else g_["stl"][f]), force="mesh")
              for f in (11, 21)}
        return {f: (x.volume, x.vertices.mean(0)) for f, x in ms.items()}, g_
    _v0, _g0 = _vols()
    _P11 = trimesh.load(os.path.join(m.salida, _g0["stl"].get("11", _g0["stl"].get(11))), force="mesh").vertices
    _ves = np.asarray({q["fdi"]: q for q in _g0["piezas"]}[11]["marco"][0])
    _pv = _P11[np.argmax((_P11 - _P11.mean(0)) @ _ves)]
    r = m.pedir("encerado", malla="arcada_003", accion="esculpir", fdi=11, punto=_pv.tolist(), modo="agregar",
                radio_mm=2.0, fuerza_mm=0.3, simetria=True)
    _v1, _ = _vols()
    _dv = {f: _v1[f][0] - _v0[f][0] for f in (11, 21)}
    _dc = {f: float(np.linalg.norm(_v1[f][1] - _v0[f][1])) for f in (11, 21)}
    ok(r.get("ok") and r["resultado"]["aprueba"] and _dv[11] > 0.3 and abs(_dv[21] - _dv[11]) < 0.02 * _dv[11]
       and abs(_dc[21] - _dc[11]) < 1e-4,
       "esculpir con simetría sobre 003: el 11 y el 21 ganan el mismo volumen y se corren lo mismo",
       f"{_dv[11]:.2f} / {_dv[21]:.2f} mm³ · {_dc[11]:.4f} / {_dc[21]:.4f} mm")
    r = m.pedir("encerado", malla="arcada_003", accion="esculpir", fdi=11, punto=_pv.tolist(), modo="agregar",
                radio_mm=2.0, fuerza_mm=0.3, simetria=False)
    _v2, _ = _vols()
    ok(r.get("ok") and _v2[11][0] > _v1[11][0] + 0.3 and abs(_v2[21][0] - _v1[21][0]) < 1e-3,
       "contraprueba: sin simetría sólo cambia el 11", f"21: {_v1[21][0]:.2f} → {_v2[21][0]:.2f} mm³")
    _cent = {q["fdi"]: q["centro"] for q in m.pedir("encerado", malla="arcada_003", accion="medir")["resultado"]["piezas"]}
    _doc = os.path.join(_sal, "encerado_prueba.json")
    r = m.pedir("encerado", malla="arcada_003", accion="guardar", ruta=_doc)
    m.cerrar()
    ok(r.get("ok") and os.path.exists(_doc), "encerado: se guarda en un documento", str(r.get("resultado", {}).get("avisos"))[:120])
    m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
    m.pedir("abrir_malla", ruta=os.path.join(_sal, "arcada_003.stl"))
    g = m.pedir("encerado", malla="arcada_003", accion="abrir", ruta=_doc)["resultado"]
    _c2 = {q["fdi"]: q["centro"] for q in g.get("piezas", [])}
    ok(g.get("aprueba") and sorted(_c2) == [11, 21] and all(np.allclose(_c2[f], _cent[f], atol=1e-6) for f in _c2),
       "y se abre en un Motor nuevo con las piezas donde estaban (el 11 movido y el 21 con él)", str(g.get("avisos"))[:120])
    _otra = os.path.join(_sal, "arcada_003_b.stl")
    trimesh.Trimesh(_a.vertices + [0, 0, 0.001], _a.faces, process=False).export(_otra)
    m.pedir("abrir_malla", ruta=_otra)
    g = m.pedir("encerado", malla="arcada_003_b", accion="abrir", ruta=_doc)["resultado"]
    ok(not g["aprueba"] and "otra arcada" in g["avisos"][0], "contraprueba: sobre otra arcada (1 µm corrida) no se abre",
       g["avisos"][0][:80])
    m.cerrar()

# ══ EL ENCERADO UNIDO AL MODELO, SOBRE UN ESCANEO REAL ═════════════════════════════════════
# El preop de 003 (un escaneo entero, un aro): el 11 y el 21 del encerado se unen al modelo. Lo que crece el volumen es
# exactamente lo que el Motor dice que sumó cada pieza; el modelo con el encerado va a otro archivo y el del caso queda;
# sin encerado colocado, pedirlo se niega.
_pre = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/carillas/003_11/preop.stl")
if os.path.exists(_pre):
    import numpy as np  # noqa: E402
    import trimesh  # noqa: E402
    from caso import geometria_arcada  # noqa: E402
    from modelo_imprimible import _borde  # noqa: E402
    m = Motor(tempfile.mkdtemp(prefix="motor_prueba_"))
    m.pedir("abrir_malla", ruta=_pre, nombre="pre003")
    _cot = dict(altura_total_mm=40.0, altura_minima_base_mm=3.0, fuente="arnés: valores de prueba, NO clínicos")
    g = m.pedir("modelo", malla="pre003", encerado=True, **_cot)["resultado"]
    ok(not g["aprueba"] and "no hay encerado" in g["avisos"][0], "modelo con encerado sin encerado colocado se niega", g["avisos"][0][:70])
    _A = trimesh.load(_pre, force="mesh")
    _g = geometria_arcada(_A.vertices, _A.faces)
    _n = np.asarray(_g["normal"], float)
    _aro = _A.vertices[np.unique(_borde(_A.vertices, _A.faces))]
    _n = _n if (_A.vertices.mean(0) - _aro.mean(0)) @ _n > 0 else -_n
    _bien = (np.linalg.norm(_A.triangles_center - np.asarray(_g["punto_anterior"], float), axis=1) < 6) & ((_A.face_normals @ _n) > 0.8)
    _c = _A.triangles_center[_bien]
    m.pedir("encerado", malla="pre003", accion="colocar", fdi=11, punto=_c[np.argmax(_c @ _n)].tolist(), simetria=True)
    g0 = m.pedir("modelo", malla="pre003", **_cot)["resultado"]
    g1 = m.pedir("modelo", malla="pre003", encerado=True, **_cot)["resultado"]
    _s = sum(g1.get("info", {}).get("agregados_mm3", {}).values())
    ok(g1.get("stl") == "modelo_encerado_pre003.stl" and g0.get("stl") == "modelo_pre003.stl"
       and sorted(g1["info"]["agregados_mm3"]) == ["11", "21"] and _s > 0
       and abs(g1["info"]["volumen_macizo_mm3"] - g0["info"]["volumen_macizo_mm3"] - _s) < 0.05
       and g1["validacion"]["aristas_borde"] == 0 and os.path.exists(os.path.join(m.salida, "modelo_pre003.stl")),
       "modelo con el encerado: crece justo lo que suman las piezas, sin bordes, en su propio archivo",
       f"{g1.get('info', {}).get('agregados_mm3')} · {g0.get('info', {}).get('volumen_macizo_mm3')} → "
       f"{g1.get('info', {}).get('volumen_macizo_mm3')}")
    m.cerrar()

# ══ EL SCANBODY POR EL CABLE ═══════════════════════════════════════════════════════════════════════════════════════
# El scanbody en D de pruebas/scanbody.py sobre la encía plana, los dos como STL cargados: la plataforma y el eje que
# devuelve son los de la pose conocida (lo que `barra` pide por implante); sin el STL cargado, se dice
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
_src = open(os.path.join(MOTOR, "pruebas", "scanbody.py")).read()
_ns = {"__file__": os.path.join(MOTOR, "pruebas", "scanbody.py")}
exec(_src[:_src.index("Vsb, Fsb = scanbody_d()")], _ns)
_Vsb, _Fsb = _ns["scanbody_d"]()
_R = _ns["rot"]([1, 0.3, 0], 10) @ _ns["rot"]([0, 0, 1], 37); _t = np.array([5.0, -3.0, 0.5])
_V, _F = _ns["escaneo"](_Vsb, _Fsb, _R, _t, ruido=0.01)
SALIDA = tempfile.mkdtemp(prefix="motor_prueba_")
m = Motor(SALIDA)
for _nom, (_a, _b) in (("esc_sb", (_V, _F)), ("sb", (_Vsb, _Fsb))):
    trimesh.Trimesh(_a, _b, process=False).export(os.path.join(SALIDA, _nom + ".stl"))
    m.pedir("abrir_malla", ruta=os.path.join(SALIDA, _nom + ".stl"), nombre=_nom)
_pl = {"punto": [0, 0, 0], "eje": [0, 0, 1], "fuente": "prueba: plataforma en el origen, eje +Z"}
g = m.pedir("scanbody", malla="esc_sb", scanbody="sb", punto=(_R @ [0.4, 0.3, 10] + _t).tolist(), plataforma=_pl,
            tolerancia_mm=0.05, fuente_tolerancia="prueba (no clínica)", recorte_mm=2.0)["resultado"]
ok(g["aprueba"] and np.linalg.norm(np.array(g["plataforma"]) - _t) < 0.01
   and np.degrees(np.arccos(np.clip(np.array(g["eje"]) @ (_R @ [0, 0, 1]), -1, 1))) < 0.1,
   "scanbody por el cable: la plataforma y el eje de la pose conocida", f"{g.get('coincidencia')}")
g = m.pedir("scanbody", malla="esc_sb", scanbody="otro", punto=[0, 0, 0], plataforma=_pl, tolerancia_mm=0.05,
            fuente_tolerancia="prueba")["resultado"]
ok(not g["aprueba"] and "no está cargada" in g["avisos"][0], "un scanbody que no está cargado se dice")
m.cerrar()
shutil.rmtree(SALIDA, ignore_errors=True)

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
