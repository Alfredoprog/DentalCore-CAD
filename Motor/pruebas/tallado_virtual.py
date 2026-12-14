"""El muñón del provisorio cáscara: `tallado_virtual` por el protocolo del servidor (`abrir_malla` → `fijar_margen` →
`tallado_virtual` → `medir_solido` con `munon_de`).

La forma de valor conocido: una «encía» (losa de 30 × 30 × 6 mm, abierta por abajo) con un «diente» encima, un cilindro
de radio 4 y 6 mm de alto con la tapa redondeada; el margen es el círculo donde el cilindro sale de la encía (z = 6).
Tallado con 1,0 mm axial, 1,5 oclusal y 2° de convergencia (la mínima: con más, la pared se angosta al subir):
· la reducción real en el tercio medio es la axial (± un vóxel de tallado y medio de la superficie);
· el margen del muñón tallado queda sobre la malla tallada, y la costura cerrada y sin cruces;
· el muñón tallado está ADENTRO del diente: ningún vértice tallado por fuera del cilindro original.
Contrapruebas: pedir 0,6 axial da menos reducción; sin fuente, o con una «supuesta», no se talla.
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
fallos = 0
BANCO = "medidas de banco de prueba, NO clínicas"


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


R, ALTO, ENCIA = 4.0, 6.0, 6.0
cil = trimesh.creation.cylinder(radius=R, height=ALTO + 2.0, sections=128)
cil.apply_translation([0, 0, ENCIA - 1.0 + (ALTO + 2.0) / 2 - 1.0])           # de z = 4 a 12
tapa = trimesh.creation.icosphere(subdivisions=4, radius=R)
tapa.apply_scale([1, 1, 0.5])
tapa.apply_translation([0, 0, ENCIA + ALTO])                                   # cúpula de 2 mm sobre z = 12
diente = cil.union(tapa)
losa = trimesh.creation.box(extents=[30, 30, ENCIA])
losa.apply_translation([0, 0, ENCIA / 2])
arco = losa.union(diente).subdivide_to_size(0.3)
abajo = np.all(np.abs(arco.vertices[arco.faces][:, :, 2]) < 1e-6, axis=1)
arco.update_faces(~abajo)
arco.remove_unreferenced_vertices()
t = np.linspace(0, 2 * np.pi, 64, endpoint=False)
margen = np.c_[R * np.cos(t), R * np.sin(t), np.full(len(t), ENCIA)]

d = tempfile.mkdtemp(prefix="tallado_")
arco.export(os.path.join(d, "arcada.stl"))
salida = os.path.join(d, "salida")
os.makedirs(salida)
m = Motor(salida)
try:
    me = m.pedir("abrir_malla", ruta=os.path.join(d, "arcada.stl"))["resultado"]["malla"]
    r = m.pedir("fijar_margen", malla=me, puntos=margen.tolist())
    ok(r["ok"] and r["resultado"]["aprueba"], "el margen (el círculo donde el diente sale de la encía) se fija", str(r.get("resultado", r))[:200])
    pedido = dict(malla=me, fdi=16, oclusal=[0, 0, 1], reduccion_axial_mm=1.0, reduccion_oclusal_mm=1.5,
                  convergencia_grados=2.0, fuente=BANCO)
    r = m.pedir("tallado_virtual", **pedido)
    ok(r["ok"], "el tallado corre", r.get("error", "")[:300])
    res = r["resultado"]
    med = res.get("medidas", {})
    ok(res["aprueba"], "costura cerrada, sin cruces, margen sobre la malla", f"{res['avisos']} · {med.get('margen_a_malla_max_mm')}")
    ok(abs(med["reduccion_mediana_mm"] - 1.0) <= 0.12, "la reducción real en el tercio medio es la axial pedida (1,0)",
       f"{med['reduccion_mediana_mm']} (p10 {med['reduccion_p10_mm']}, p90 {med['reduccion_p90_mm']})")
    T = trimesh.load(os.path.join(salida, res["stl"]))
    sobre = T.vertices[T.vertices[:, 2] > ENCIA + 0.5]
    rad = np.hypot(sobre[:, 0], sobre[:, 1])
    cerca = rad < R + 1.0
    ok(rad[cerca].max() <= R + 0.05, "el muñón tallado queda adentro del diente original (radio ≤ 4)", f"máx {rad[cerca].max():.3f}")
    ok(res["malla"] == f"{me}_tallada" and len(res["margen"]) >= 24, "la arcada tallada queda cargada y vuelve su margen",
       f"{res['malla']}, {len(res['margen'])} puntos")
    D = trimesh.load(os.path.join(salida, res["diente_stl"]))
    rd = np.hypot(D.vertices[:, 0], D.vertices[:, 1])
    lado = D.vertices[:, 2] < 11
    ok(D.vertices[:, 2].min() >= ENCIA - 0.35 and np.abs(rd[lado] - R).max() < 0.05,
       "el diente sano que vuelve es el de afuera: radio 4 desde el margen para arriba",
       f"z mín {D.vertices[:, 2].min():.2f}, |r−4| máx {np.abs(rd[lado] - R).max():.3f}")
    z_m = np.asarray(res["margen"])[:, 2]
    ok(abs(np.median(z_m) - ENCIA) <= 0.3, "el margen tallado sigue en la línea de la encía (z = 6)", f"{np.median(z_m):.3f}")

    # la convergencia: con 10° (5° por lado) la pared se angosta al subir y la reducción del tercio medio crece unos
    # h·tan 5° (a 3–4 mm del margen, +0,3); con 2° casi nada
    r10 = m.pedir("tallado_virtual", **{**pedido, "convergencia_grados": 10.0})["resultado"]
    ok(r10["medidas"]["reduccion_mediana_mm"] > med["reduccion_mediana_mm"] + 0.1,
       "con 10° de convergencia la reducción del tercio medio crece (la pared se angosta al subir)",
       f"{r10['medidas']['reduccion_mediana_mm']} contra {med['reduccion_mediana_mm']}")
    r2 = m.pedir("tallado_virtual", **{**pedido, "reduccion_axial_mm": 0.6})["resultado"]
    ok(r2["medidas"]["reduccion_mediana_mm"] < med["reduccion_mediana_mm"] - 0.25,
       "contraprueba: con 0,6 axial la reducción es menor", f"{r2['medidas']['reduccion_mediana_mm']}")
    for f in ("", "valor supuesto"):
        rx = m.pedir("tallado_virtual", **{**pedido, "fuente": f})["resultado"]
        ok(not rx["aprueba"] and "fuente" in rx["avisos"][0], f"contraprueba: con fuente «{f}» no se talla")
finally:
    m.cerrar()

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
