"""Pruebas de Motor/reducir_corona.py — python3 pruebas/reducir_corona.py

Contra formas de valor exacto: la «corona» es una esfera de radio 5 con centro en z = 2 y el «muñón» un cilindro de
radio 3 con el techo en z = 4 (su esquina queda a √13 = 3,606 mm del centro).
· Reducir 1,0 mm deja la esfera de radio 4: el muñón entra entero y la separación de la anatómica es 1,0.
· Reducir 1,5 mm deja radio 3,5, y la esquina del muñón (3,606) asoma: la pieza siempre cubre la preparación.
· La cofia es el muñón más el piso (cemento + espesor, 0,7): techo en 4,7 y pared a radio 3,7. Con piso, la reducida
  nunca baja de eso; sin piso (contraprueba) queda la esfera reducida.
· Todo igual con la pieza girada (el marco por el eje), y sin fuente no reduce (contraprueba).
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reducir_corona import reducir  # noqa: E402

fallos = 0
PASO = 0.05


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


esfera = trimesh.creation.icosphere(subdivisions=6, radius=5.0)
esfera.apply_translation([0, 0, 2.0])
cil = trimesh.creation.cylinder(radius=3.0, height=4.0, sections=256)
cil.apply_translation([0, 0, 2.0])                       # de z = 0 a z = 4
# el muñón como lo da el escaneo: la superficie de arriba (techo y pared), sin la base
mun = cil.copy()
mun.update_faces(mun.triangles_center[:, 2] > 0.01)
mun.remove_unreferenced_vertices()
FUENTE = "prueba: valor analítico"


def correr(T, eje, d, piso=None):
    r = reducir(trimesh.transform_points(esfera.vertices, T), esfera.faces,
                trimesh.transform_points(mun.vertices, T), mun.faces, eje, d, FUENTE, paso=PASO, piso_mm=piso)
    return trimesh.transform_points(r["V"], np.linalg.inv(T)), r["medidas"]


for nombre, T in [("de frente", np.eye(4)),
                  ("girada", trimesh.transformations.rotation_matrix(0.7, [1, 2, 0.5], [3, -1, 2]))]:
    eje = T[:3, :3] @ [0, 0, 1.0]
    V, med = correr(T, eje, 1.0)
    rad = np.linalg.norm(V - [0, 0, 2.0], axis=1)
    ok(abs(np.median(rad) - 4.0) <= 1.5 * PASO, f"{nombre}: reducir 1,0 mm deja la esfera de radio 4", f"{np.median(rad):.3f}")
    # el máximo lleva el escalón de la grilla booleana (la mediana no: 4,016); el muñón asomaría a 3,606 + nada, y
    # lo que se prueba es que no hay nada afuera de la esfera reducida más que ese escalón
    ok(rad.max() <= 4.0 + 2 * PASO, f"{nombre}: y el muñón (3,606) no asoma", f"máx {rad.max():.3f}")
    sep = med["separacion_de_la_anatomica_mm"]["mediana"]
    ok(abs(sep - 1.0) <= 1.5 * PASO, f"{nombre}: separación medida de la anatómica 1,0 mm", f"{sep:.3f}")

    V, _ = correr(T, eje, 1.5)
    rad = np.linalg.norm(V - [0, 0, 2.0], axis=1)
    ok(abs(np.median(rad) - 3.5) <= 1.5 * PASO, f"{nombre}: reducir 1,5 mm deja radio 3,5", f"{np.median(rad):.3f}")
    ok(abs(rad.max() - np.sqrt(13)) <= 2 * PASO, f"{nombre}: y ahí asoma la esquina del muñón (3,606): la pieza cubre la preparación",
       f"máx {rad.max():.3f}")

    V, med = correr(T, eje, None, piso=0.7)
    # la cofia: el muñón más 0,7 mm (cemento + espesor) por todos lados → techo en 4,7 y pared a radio 3,7
    ok(abs(V[:, 2].max() - 4.7) <= 2 * PASO, f"{nombre}: la cofia con piso 0,7: techo en z = 4,7", f"{V[:, 2].max():.3f}")
    alto = V[(V[:, 2] > 1.0) & (V[:, 2] < 3.0)]
    ok(abs(np.median(np.hypot(alto[:, 0], alto[:, 1])) - 3.7) <= 2 * PASO, f"{nombre}: y la pared a radio 3,7",
       f"{np.median(np.hypot(alto[:, 0], alto[:, 1])):.3f}")

    # reducida con piso: la esfera de 3,5 no cubre la esquina del muñón (3,606); con piso 0,7 la estructura llega ahí a
    # 3,606 + 0,7 = 4,31 del centro, y sin piso (contraprueba) a la esquina nomás (3,61 + el escalón)
    V, _ = correr(T, eje, 1.5, piso=0.7)
    rad = np.linalg.norm(V - [0, 0, 2.0], axis=1)
    ok(abs(rad.max() - (np.sqrt(13) + 0.7)) <= 2 * PASO, f"{nombre}: reducida 1,5 con piso 0,7: en la esquina del muñón llega a 4,31",
       f"máx {rad.max():.3f}")
    # (por los costados manda el piso: la pared del muñón + 0,7 queda a radio 3,7, afuera de la esfera de 3,5; por encima
    # del techo + el piso, z > 4,8, la reducción)
    arriba = rad[V[:, 2] > 4.8]
    ok(abs(np.median(arriba) - 3.5) <= 2 * PASO, f"{nombre}: y por encima del piso sigue la reducción (radio 3,5)", f"{np.median(arriba):.3f}")
    V0, _ = correr(T, eje, 1.5)
    rad0 = np.linalg.norm(V0 - [0, 0, 2.0], axis=1)
    ok(rad0.max() < np.sqrt(13) + 0.7 - 0.4, f"{nombre}: contraprueba: sin piso no llega (la esquina pelada)", f"máx {rad0.max():.3f}")
    ok(med["tipo"] == "cofia" and med["volumen_estructura_mm3"] < med["volumen_anatomica_mm3"], f"{nombre}: la cofia, de menos volumen")

# como lo llama el servidor: la arcada entera (vértices lejos, sin caras) con sólo las caras del muñón
extra = np.vstack([mun.vertices, [[0, 0, -40.0], [30, 30, 30.0]]])
r = reducir(esfera.vertices, esfera.faces, extra, mun.faces, [0, 0, 1.0], None, paso=PASO, piso_mm=0.7)
ok(abs(r["V"][:, 2].max() - 4.7) <= 2 * PASO and r["V"][:, 2].min() > -0.2,
   "con vértices sueltos de la arcada (z = −40 y 30) la cofia sigue siendo el muñón", f"z {r['V'][:, 2].min():.2f} a {r['V'][:, 2].max():.2f}")

try:
    reducir(esfera.vertices, esfera.faces, mun.vertices, mun.faces, [0, 0, 1.0], None, paso=PASO)
    ok(False, "contraprueba: la cofia sin piso se niega")
except ValueError:
    ok(True, "contraprueba: la cofia sin piso se niega")

# contrapruebas: sin fuente, o una reducción que no cabe en la grilla, no reduce
for d, f, que in [(1.0, "", "sin fuente"), (1.0, "valor supuesto", "con una fuente «supuesta»"), (0.05, FUENTE, "0,05 mm a 0,05 de grilla")]:
    try:
        reducir(esfera.vertices, esfera.faces, mun.vertices, mun.faces, [0, 0, 1.0], d, f, paso=PASO)
        ok(False, f"contraprueba: {que} se niega")
    except ValueError:
        ok(True, f"contraprueba: {que} se niega")

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
