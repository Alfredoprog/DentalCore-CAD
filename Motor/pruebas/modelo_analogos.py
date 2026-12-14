"""Pruebas del alojamiento de análogos y de las piezas restadas en Motor/modelo_imprimible.py

El «escaneo» es un bloque de 20 × 20 × 5 mm abierto por abajo (un solo lazo de borde), y el modelo se cierra a 10 mm de
alto total (base en z = −5). Valores exactos:
· análogo de Ø 4 con 0,05 de holgura y 6 mm de profundidad en el centro: agujero de Ø 4,1, 6 mm, π·2,05²·6 mm³;
· canal del tornillo de Ø 2 hasta la base;
· pared: en el centro manda el piso (4 mm del fondo a la base; al costado hay 7,95); corrido a x = 7, 0,95 mm;
· el scanbody (cilindro de radio 2 que entra 2 mm en el bloque) se resta: π·4·2 mm³ (más hasta un paso de holgura);
· la máscara de encía de radio 4 y 2 mm: el anillo de r 2,05 a 4, una pieza, y el bolsillo del modelo con 0,1 de holgura;
· sin fuente no se agujerea, y sin análogos no hay agujero ni máscara (contrapruebas).
"""
import math
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modelo_imprimible import Analogo, Base, MascaraEncia, construir  # noqa: E402

fallos = 0
PASO = 0.1
BANCO = "medidas de banco de prueba, NO de un fabricante"


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


bloque = trimesh.creation.box(extents=[20, 20, 5])
bloque.apply_translation([0, 0, 2.5])                       # de z = 0 a z = 5
bloque = trimesh.Trimesh(bloque.vertices, bloque.faces)
bloque = bloque.subdivide().subdivide().subdivide()
abajo = np.all(np.isclose(bloque.vertices[bloque.faces][:, :, 2], 0.0), axis=1)
bloque.update_faces(~abajo)
bloque.remove_unreferenced_vertices()
V, F = bloque.vertices, bloque.faces
base = Base(altura_total_mm=10.0, altura_minima_base_mm=2.0, fuente=BANCO)
arriba = np.array([0, 0, 1.0])


def modelo(analogos=None, quitados=None, mascara=None):
    return construir(V, F, base, arriba, paso_mm=PASO, analogos=analogos, quitados=quitados, mascara=mascara)


def analogo(x=0.0, canal=2.0, fuente=BANCO):
    return Analogo(plataforma=(x, 0.0, 5.0), eje=(0, 0, 1.0), diametro_mm=4.0, profundidad_mm=6.0, holgura_mm=0.05,
                   fuente=fuente, canal_tornillo_mm=canal)


r0 = modelo()
r = modelo([analogo()])
a = r["info"]["analogos"][0]
ok(abs(a["diametro_mm"] - 4.1) <= 2 * PASO, "el agujero mide Ø 4,1 (análogo de 4 + 0,05 de holgura por lado)", f"{a['diametro_mm']}")
ok(abs(a["profundidad_mm"] - 6.0) <= PASO, "y 6 mm de profundidad desde la plataforma", f"{a['profundidad_mm']}")
esperado = math.pi * 2.05 ** 2 * 6.0
ok(abs(a["vol_quitado_mm3"] / esperado - 1) < 0.05, "el volumen sacado es el del cilindro (π·2,05²·6)",
   f"{a['vol_quitado_mm3']} contra {esperado:.1f}")
ok(a["canal_hasta_la_base"] is True, "el canal del tornillo llega a la base")
ok(abs(a["pared_min_mm"] - 4.0) <= 2 * PASO, "en el centro la pared más fina es el piso: 4 mm del fondo (z = −1) a la base (−5)",
   f"{a['pared_min_mm']}")
dv = r0["info"]["volumen_macizo_mm3"] - r["info"]["volumen_macizo_mm3"]
canal = math.pi * 1.0 ** 2 * 4.0                            # de z = −1 a la base en −5
ok(abs(dv / (esperado + canal) - 1) < 0.06, "el modelo pierde el alojamiento más el canal, nada más",
   f"{dv:.1f} contra {esperado + canal:.1f}")

r = modelo([analogo(x=7.0, canal=0.0)])
a = r["info"]["analogos"][0]
ok(abs(a["pared_min_mm"] - 0.95) <= 2 * PASO, "corrido a x = 7 la pared al costado es 0,95 mm", f"{a['pared_min_mm']}")
ok(a["canal_hasta_la_base"] is None, "sin canal pedido, no hay canal")

sb = trimesh.creation.cylinder(radius=2.0, height=5.0, sections=128)
sb.apply_translation([5.0, 5.0, 5.5])                      # de z = 3 a z = 8: entra 2 mm en el bloque
r = modelo(quitados={"scanbody": (sb.vertices, sb.faces)})
q = r["info"]["quitados_mm3"]["scanbody"]
# (la superficie rasterizada marca los vóxeles que toca, y se resta crecida un vóxel más para no dejar astillas del
# escaneo, con los 26 vecinos: se saca hasta (1 + √3) pasos de más alrededor, que en un modelo es holgura)
g = (1 + math.sqrt(3)) * PASO          # un vóxel de la superficie + la diagonal del vecino crecido
exacto, crecido = math.pi * 4 * 2, math.pi * (2 + g) ** 2 * (2 + g)
ok(exacto * 0.98 <= q <= crecido, "el scanbody se resta: entre π·2²·2 y el crecido (1 + √3) pasos", f"{q} entre {exacto:.1f} y {crecido:.1f}")

# la máscara de encía: radio 4, 2 mm bajo la plataforma, 0,1 de holgura → anillo de r 2,05 a 4 y 2 mm de alto
rA = modelo([analogo()])
rM = modelo([analogo()], mascara=MascaraEncia(radio_mm=4.0, profundidad_mm=2.0, holgura_mm=0.1, fuente=BANCO))
m = rM["info"]["mascara"]
anillo = math.pi * (4.0 ** 2 - 2.05 ** 2) * 2.0
ok(abs(m["volumen_mm3"] / anillo - 1) < 0.05, "la máscara es el anillo de r 2,05 a 4 por 2 mm", f"{m['volumen_mm3']} contra {anillo:.1f}")
ok(m["piezas"] == 1, "en una sola pieza", f"{m['piezas']}")
ok(abs(m["alto_mm"] - 2.0) <= 2 * PASO, "de 2 mm de alto", f"{m['alto_mm']}")
bolsillo = math.pi * (4.1 ** 2 - 2.05 ** 2) * 2.1
dv = rA["info"]["volumen_macizo_mm3"] - rM["info"]["volumen_macizo_mm3"]
ok(abs(dv / bolsillo - 1) < 0.06, "y el modelo pierde el bolsillo con la holgura (r 4,1 y 2,1 de hondo)", f"{dv:.1f} contra {bolsillo:.1f}")
G2, o2 = rM["mascara"].grilla, rM["mascara"].origen
k = np.round((np.array([3.0, 0.0, 4.0]) - o2) / PASO).astype(int)
ok(bool(G2[tuple(k)]) and not bool(rM["solido"].grilla[tuple(k)]), "en (3, 0, 4) hay máscara y no modelo")
for etiqueta, kw in (("sin análogos", dict(mascara=MascaraEncia(4.0, 2.0, 0.1, BANCO))),
                     ("sin fuente", dict(analogos=[analogo()], mascara=MascaraEncia(4.0, 2.0, 0.1, "")))):
    try:
        modelo(**kw)
        ok(False, f"contraprueba: la máscara {etiqueta} se niega")
    except ValueError:
        ok(True, f"contraprueba: la máscara {etiqueta} se niega")

# contrapruebas
try:
    modelo([analogo(fuente="")])
    ok(False, "contraprueba: sin fuente no se agujerea")
except ValueError:
    ok(True, "contraprueba: sin fuente no se agujerea")
G = r0["solido"].grilla
o, p = r0["solido"].origen, r0["solido"].paso
ix = np.round((np.array([0.0, 0.0, 2.0]) - o) / p).astype(int)
ok(bool(G[tuple(ix)]), "contraprueba: sin análogos el centro del bloque está lleno")

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
