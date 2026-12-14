"""El pilar personalizado por el protocolo del servidor: `abrir_malla` → `scanbody` (alinea y guarda el implante) →
`pilar`. La escena es la del modelo con análogos: una losa de encía con la cara de arriba en z = 6 y un scanbody en D
cuya plataforma está en (2, −1, 4), o sea la encía 2 mm sobre la plataforma, pareja.

Lo que se sabe sin el programa: el margen queda a 2 − 0,5 = 1,5 sobre la plataforma (z = 5,5) en todo el contorno; el
pilar es una sola pieza cerrada; la arcada para la corona no trae el scanbody (nada por encima de z = 6 salvo el pilar,
que llega a 5,5 + 5 = 10,5); el implante que no viene del scanbody se rechaza.
"""
import json
import math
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

d = tempfile.mkdtemp(prefix="pilar_")
esc.export(os.path.join(d, "escaneo.stl"))
sb.export(os.path.join(d, "scanbody.stl"))
salida = os.path.join(d, "salida")
os.makedirs(salida)

m = Motor(salida)
try:
    me = m.pedir("abrir_malla", ruta=os.path.join(d, "escaneo.stl"))["resultado"]["malla"]
    ms = m.pedir("abrir_malla", ruta=os.path.join(d, "scanbody.stl"))["resultado"]["malla"]
    TB = {"diametro_mm": 3.5, "alto_mm": 4.5, "holgura_mm": 0.03, "canal_tornillo_mm": 2.2, "fuente": BANCO}
    PI = {"ancho_md_mm": 7.0, "ancho_vl_mm": 6.4, "subgingival_mm": 0.5, "hombro_mm": 0.6, "alto_munon_mm": 5.0,
          "convergencia_grados": 8.0, "pared_minima_mm": 0.5, "fuente": BANCO}
    r = m.pedir("pilar", malla=me, implante=PLAT.tolist(), tibase=TB, pilar=PI)["resultado"]
    ok(not r["aprueba"] and "scanbody" in r["avisos"][0], "contraprueba: sin el scanbody alineado no hay pilar")
    al = dict(malla=me, scanbody=ms, punto=(PLAT + [0, 0, 8.0]).tolist(),
              plataforma={"punto": [0, 0, 0], "eje": [0, 0, 1], "fuente": BANCO},
              tolerancia_mm=0.05, fuente_tolerancia=BANCO, recorte_mm=2.0)
    r = m.pedir("scanbody", **al)["resultado"]
    ok(r["aprueba"], "el scanbody se alinea", f"{r.get('coincidencia')}")
    plat = r["plataforma"]
    # encía baja (2 mm sobre la plataforma): con 7 mm de ancho la emergencia es atan((3,5 − 2,28)/1,5) = 39°: avisa
    r = m.pedir("pilar", malla=me, implante=plat, tibase=TB, pilar=PI, md=[1, 0, 0])
    ok(r["ok"], "el pilar corre", r.get("error", "")[:300])
    esperado = math.degrees(math.atan2(3.5 - 2.28, 1.5))
    ok(not r["resultado"]["aprueba"] and abs(r["resultado"]["medidas"]["angulo_emergencia_max_grados"] - esperado) < 1.0
       and "emergencia" in r["resultado"]["avisos"][0],
       f"con encía baja y 7 mm de ancho la emergencia llega a {esperado:.0f}° y avisa",
       f"{r['resultado']['medidas']['angulo_emergencia_max_grados']}°")
    # más angosto (6 × 5,6), hombro 0,4, 4° y ti-base de 4: emergencia atan(0,72/1,5) = 26°, pared ≥ 0,5
    TB = {**TB, "alto_mm": 4.0}
    PI = {**PI, "ancho_md_mm": 6.0, "ancho_vl_mm": 5.6, "hombro_mm": 0.4, "convergencia_grados": 4.0}
    r = m.pedir("pilar", malla=me, implante=plat, tibase=TB, pilar=PI, md=[1, 0, 0])
    res = r["resultado"]
    med = res["medidas"]
    ok(res["aprueba"] and med["cerrada"] and med["piezas"] == 1, "aprueba: cerrado y una pieza", f"{res['avisos']}")
    Mz = np.asarray(res["margen"])[:, 2]
    ok(np.abs(Mz - 5.5).max() < 0.1, "el margen queda 0,5 bajo la encía pareja (z = 5,5)", f"{Mz.min():.2f}–{Mz.max():.2f}")
    P = trimesh.load(os.path.join(salida, res["stl"]))
    ok(abs(P.vertices[:, 2].max() - 10.5) < 0.1 and abs(P.vertices[:, 2].min() - 4.0) < 0.1,
       "el pilar va de la plataforma (z = 4) a la tapa (z = 10,5)", f"{P.vertices[:, 2].min():.2f}–{P.vertices[:, 2].max():.2f}")
    A = trimesh.load(os.path.join(salida, res["arcada"]))
    fuera = A.vertices[(A.vertices[:, 2] > 6.05)]
    rad = np.hypot(fuera[:, 0] - PLAT[0], fuera[:, 1] - PLAT[1])
    ok(res["caras_del_scanbody_sacadas"] > 0 and (rad < 3.1).all() and fuera[:, 2].max() < 10.6,
       "la arcada para la corona trae el pilar y no el scanbody", f"{res['caras_del_scanbody_sacadas']} caras sacadas; sobre la encía hasta r {rad.max():.2f}")
    r = m.pedir("pilar", malla=me, implante=plat, tibase={**TB, "fuente": ""}, pilar=PI)["resultado"]
    ok(not r["aprueba"] and "fuente" in r["avisos"][0], "contraprueba: sin la fuente de la ti-base no se arma")
finally:
    m.cerrar()

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
