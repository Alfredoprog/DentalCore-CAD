"""El modelo con análogos de punta a punta por el protocolo del servidor: `abrir_malla` → `scanbody` → `modelo`.

No hay todavía un escaneo real con implantes (docs/general-deuda.md, B). Este es el sintético más cercano:
· el «escaneo» es la superficie de un bloque de 30 × 30 × 6 mm unido a un scanbody de Ø 4,5 con una cara plana (la
  antirrotación), abierto por abajo; la plataforma del implante está en z = 4 (2 mm dentro de la encía) y el scanbody
  sobresale 6 mm;
· el STL del scanbody es la misma pieza en su marco, plataforma en el origen y eje +z.
Se comprueba: el implante alineado queda guardado (y alinearlo otra vez no lo duplica); el modelo sale estanco y de una
pieza, sin el scanbody arriba de la encía y con el alojamiento de Ø 3,6 (3,5 + 0,05 por lado) donde estaba la
plataforma; la máscara de encía sale en un STL aparte, una pieza. Contraprueba: sin implantes alineados, se niega.
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import trimesh

MOTOR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(os.path.dirname(MOTOR), ".venv", "bin", "python")
sys.path.insert(0, MOTOR)
fallos = 0
BANCO = "medidas de banco de prueba, NO de un fabricante"


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


class Motor:
    def __init__(self, salida):
        guion = f"import sys; sys.path.insert(0, {MOTOR!r});\nimport servidor\nservidor.main()\n"
        self.p = subprocess.Popen([PY, "-c", guion, "--salida", salida], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True)
        self.n = 0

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


def scanbody_local():
    """Cilindro de Ø 4,5 y 8 de alto con una cara plana a 1,6 del eje; plataforma en el origen."""
    c = trimesh.creation.cylinder(radius=2.25, height=8.0, sections=96)
    c.apply_translation([0, 0, 4.0])
    caja = trimesh.creation.box(extents=[10, 10, 10])
    caja.apply_translation([1.6 + 5.0, 0, 4.0])
    # denso, como los STL de los fabricantes (el alineado trabaja sobre sus vértices)
    return c.difference(caja).subdivide_to_size(0.25)


sb = scanbody_local()
PLAT = np.array([2.0, -1.0, 4.0])
bloque = trimesh.creation.box(extents=[30, 30, 6])
bloque.apply_translation([0, 0, 3.0])
sb_puesto = sb.copy()
sb_puesto.apply_translation(PLAT)
esc = bloque.union(sb_puesto)
esc = esc.subdivide_to_size(0.4)
abajo = np.all(np.abs(esc.vertices[esc.faces][:, :, 2]) < 1e-6, axis=1)
esc.update_faces(~abajo)
esc.remove_unreferenced_vertices()

d = tempfile.mkdtemp(prefix="analogos_")
esc.export(os.path.join(d, "escaneo.stl"))
sb.export(os.path.join(d, "scanbody.stl"))
salida = os.path.join(d, "salida")
os.makedirs(salida)

m = Motor(salida)
try:
    me = m.pedir("abrir_malla", ruta=os.path.join(d, "escaneo.stl"))["resultado"]["malla"]
    ms = m.pedir("abrir_malla", ruta=os.path.join(d, "scanbody.stl"))["resultado"]["malla"]

    r = m.pedir("modelo", malla=me, altura_total_mm=18.0, altura_minima_base_mm=3.0, fuente=BANCO,
                analogo={"diametro_mm": 3.5, "profundidad_mm": 8.0, "holgura_mm": 0.05, "fuente": BANCO})
    ok(r["ok"] and not r["resultado"]["aprueba"] and "no hay implantes" in r["resultado"]["avisos"][0],
       "contraprueba: sin implantes alineados el modelo con análogos se niega")

    al = dict(malla=me, scanbody=ms, punto=(PLAT + [0, 0, 8.0]).tolist(),
              plataforma={"punto": [0, 0, 0], "eje": [0, 0, 1], "fuente": BANCO},
              tolerancia_mm=0.05, fuente_tolerancia=BANCO, recorte_mm=2.0)
    r = m.pedir("scanbody", **al)["resultado"]
    ok(r["aprueba"], "el scanbody se alinea", f"{r.get('coincidencia')}")
    err = float(np.linalg.norm(np.asarray(r["plataforma"]) - PLAT))
    ok(err < 0.1, "la plataforma cae donde está el implante (z = 4, 2 mm en la encía)", f"{err:.3f} mm")
    r = m.pedir("scanbody", **al)["resultado"]
    ok(r.get("implantes_en_la_malla") == 1, "alinearlo otra vez lo reemplaza, no lo duplica", f"{r.get('implantes_en_la_malla')}")

    r = m.pedir("modelo", malla=me, altura_total_mm=18.0, altura_minima_base_mm=3.0, fuente=BANCO,
                analogo={"diametro_mm": 3.5, "profundidad_mm": 8.0, "holgura_mm": 0.05, "canal_tornillo_mm": 2.0,
                         "fuente": BANCO},
                mascara={"radio_mm": 4.0, "profundidad_mm": 1.5, "holgura_mm": 0.1, "fuente": BANCO}, paso_mm=0.1)
    ok(r["ok"], "el modelo con análogos se arma", r.get("error", ""))
    res = r["resultado"]
    v = res["validacion"]
    ok(res["aprueba"] and v["aristas_borde"] == 0 and v["componentes"] == 1, "estanco y de una pieza", f"{v}")
    a = res["info"]["analogos"][0]
    ok(abs(a["diametro_mm"] - 3.6) <= 0.2, "el alojamiento mide Ø 3,6", f"{a['diametro_mm']}")
    ok(a["canal_hasta_la_base"] is True, "y el canal del tornillo llega a la base")
    # la pared más fina es el piso: el fondo del alojamiento en z = −4 contra la base del modelo en −6 (18 de alto total
    # sobre un escaneo que llega a 12), 2 mm; el hueco del scanbody, arriba, NO cuenta (contra él daba 0,15)
    ok(a["pared_min_mm"] is not None and abs(a["pared_min_mm"] - 2.0) <= 0.2, "la pared más fina es el piso (2 mm), no el hueco del scanbody",
       f"{a['pared_min_mm']}")
    ok(res["stl"] == f"modelo_analogos_{me}.stl", "se escribe aparte (el del caso no se pisa)", res["stl"])

    M = trimesh.load(os.path.join(salida, res["stl"]))
    ok(M.vertices[:, 2].max() < 6.2, "del scanbody no queda nada arriba de la encía (z máx ≈ 6)", f"{M.vertices[:, 2].max():.2f}")
    pr = trimesh.proximity.ProximityQuery(M)
    adentro = M.contains([PLAT + [0, 0, -4.0], PLAT + [3.0, 3.0, -2.0]])
    ok(not adentro[0] and adentro[1], "en el eje, 4 mm bajo la plataforma, hay agujero; a 4,2 mm del eje, modelo")
    # la pantalla manda qué implantes: uno que no vino del scanbody se niega; el alineado, sí
    rx = m.pedir("modelo", malla=me, altura_total_mm=18.0, altura_minima_base_mm=3.0, fuente=BANCO, implantes=[[9.0, 9.0, 4.0]],
                 analogo={"diametro_mm": 3.5, "profundidad_mm": 8.0, "holgura_mm": 0.05, "fuente": BANCO})["resultado"]
    ok(not rx["aprueba"] and "scanbody" in rx["avisos"][0], "contraprueba: un implante marcado que no vino del scanbody se niega")
    # sin máscara (contraprueba de las astillas): el modelo sigue de una pieza y sin nada arriba de la encía
    r0 = m.pedir("modelo", malla=me, altura_total_mm=18.0, altura_minima_base_mm=3.0, fuente=BANCO, implantes=[PLAT.tolist()],
                 analogo={"diametro_mm": 3.5, "profundidad_mm": 8.0, "holgura_mm": 0.05, "fuente": BANCO}, paso_mm=0.1)["resultado"]
    M0 = trimesh.load(os.path.join(salida, r0["stl"]))
    ok(r0["validacion"]["componentes"] == 1 and M0.vertices[:, 2].max() < 6.2,
       "sin máscara tampoco quedan astillas del scanbody (una pieza, z máx ≈ 6)",
       f"{r0['validacion']['componentes']} piezas, z máx {M0.vertices[:, 2].max():.2f}")
    mi = res["info"]["mascara"]
    ok(mi and mi["piezas"] == 1 and os.path.exists(os.path.join(salida, mi["stl"])), "la máscara sale en un STL aparte, una pieza",
       f"{mi and {k: mi[k] for k in ('piezas', 'volumen_mm3', 'alto_mm')}}")
    del pr
finally:
    m.cerrar()

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
