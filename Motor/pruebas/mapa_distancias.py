"""El mapa de distancias (`mapa_distancias`) contra formas de valor conocido.

La «corona» es una esfera de radio 2 con centro en (0, 0, 2): arriba llega a z = 4 y hacia mesial (+X) a x = 2.
El antagonista es un plano ABIERTO en z = 4,3 con las normales hacia la corona: la distancia mínima es 0,3 y positiva.
El vecino mesial es una pared abierta en x = 2,6 (normales hacia −X), de z = 1,15 a 4,5: queda a 0,6. El margen es el
círculo de la esfera en z = 0,6 (radio √(4 − 1,96)), así que la pared está fuera de su huella y por encima.
La pared empieza abajo a propósito: lo de la esfera corrida que pasa POR DEBAJO del borde de una superficie abierta
se mide hasta el borde (con la pared desde 1,95 eso daba −0,27 en z ≈ 1,75, y es la distancia verdadera).

Contraprueba: con el plano en z = 3,7 la punta se mete 0,3 → −0,3; con la corona corrida 0,8 hacia mesial se mete 0,2
en la pared → −0,2. Sin eje mesiodistal no hay vecinos y lo dice.

LA SOMBRA DEL VECINO. El vecino se mide como lo mide el ajuste: bloqueado en retenciones a lo largo de Z. Con la pared
INCLINADA x = 2,6 + 0,2·(2,5 − z) (más cerca arriba: z = 4,5 → 2,2), lo de abajo queda en la sombra de lo de arriba y la
pared bloqueada es la vertical x = 2,2: el mínimo es 0,2. Contra la pared cruda sería ~0,7 (en z = 2 está en 2,7).

Y las coronas nuevas de otras piezas (ya ajustadas): la de al lado reemplaza al vecino del escaneo, la de enfrente se suma
al antagonista; la propia (mismo FDI) no cuenta.
"""
import os
import sys
import tempfile

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import servidor  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK   " if c else "FALLA") + f" {m}" + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def grilla(u0, u1, v0, v1, n, a_punto):
    """Una grilla abierta de n×n celdas; `a_punto(u, v)` da el punto. Las caras se orientan después."""
    u, v = np.meshgrid(np.linspace(u0, u1, n + 1), np.linspace(v0, v1, n + 1), indexing="ij")
    P = np.array([a_punto(a, b) for a, b in zip(u.ravel(), v.ravel())])
    k = lambda i, j: i * (n + 1) + j  # noqa: E731
    F = []
    for i in range(n):
        for j in range(n):
            F += [[k(i, j), k(i + 1, j), k(i + 1, j + 1)], [k(i, j), k(i + 1, j + 1), k(i, j + 1)]]
    return P, np.array(F)


def hacia(P, F, d):
    """Las caras dadas vuelta si su normal no apunta hacia `d`."""
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    F = F.copy()
    F[n @ np.asarray(d, float) < 0] = F[n @ np.asarray(d, float) < 0][:, ::-1]
    return F


def plano_z(z):
    P, F = grilla(-10, 10, -10, 10, 40, lambda a, b: (a, b, z))
    return P, hacia(P, F, (0, 0, -1))


def pared_x(x, inclinacion=0.0):
    P, F = grilla(-4, 4, 1.15, 4.5, 28, lambda a, b: (x + inclinacion * (2.5 - b), a, b))
    return P, hacia(P, F, (-1, 0, 0))


esf = trimesh.creation.icosphere(subdivisions=5, radius=2.0)
Vc = esf.vertices + [0, 0, 2]
ang = np.linspace(0, 2 * np.pi, 96, endpoint=False)
r_m = np.sqrt(4 - 1.4 ** 2)
M = np.c_[r_m * np.cos(ang), r_m * np.sin(ang), np.full(96, 0.6)]
op = servidor.OPERACIONES["mapa_distancias"][0]


def estado(corona_v, ant_z, mesial=(1.0, 0.0, 0.0), inclinacion=0.0):
    return {"salida": tempfile.mkdtemp(),
            "mallas": {"arc": pared_x(2.6, inclinacion), "ant": plano_z(ant_z)},
            "coronas": {"arc": (corona_v, esf.faces)},
            "marcos_corona": {"arc": {"R": np.eye(3), "c": np.zeros(3), "margen": M, "antagonista": "ant",
                                      "mesial": None if mesial is None else np.array(mesial)}}}


r = op(estado(Vc, 4.3), {"malla": "arc"})
ok(len(r["posiciones"]) == 3 * len(Vc) and len(r["indices"]) == 3 * len(esf.faces) and len(r["antagonista_mm"]) == len(Vc),
   "devuelve los vértices de la corona, sus caras y un valor por vértice")
ok(abs(r["minimo_mm"]["antagonista"] - 0.3) < 2e-3, "antagonista a 0,3 sobre la punta: mínimo 0,3", str(r["minimo_mm"]))
i_top = int(np.argmax(Vc[:, 2]))
ok(abs(r["antagonista_mm"][i_top] - 0.3) < 2e-3, "y es el de la punta", str(r["antagonista_mm"][i_top]))
# la esfera no tiene un vértice justo en (2, 0, 2): el más cercano a la pared está a 0,6 + lo que le falta al facetado
ok(0.6 - 1e-3 <= r["minimo_mm"]["vecino"] < 0.61, "vecino mesial a 0,6", str(r["minimo_mm"]["vecino"]))
ok(not r["dudoso"], "sin signo dudoso lejos de los bordes", str(len(r["dudoso"])))

r = op(estado(Vc, 3.7), {"malla": "arc"})
ok(abs(r["minimo_mm"]["antagonista"] + 0.3) < 2e-3, "contraprueba: el plano en 3,7 → la punta se mete 0,3 (−0,3)", str(r["minimo_mm"]))
ok(abs(r["antagonista_mm"][i_top] + 0.3) < 2e-3, "y el negativo está en la punta", str(r["antagonista_mm"][i_top]))

r = op(estado(Vc + [0.8, 0, 0], 4.3), {"malla": "arc"})
ok(-0.21 < r["minimo_mm"]["vecino"] < -0.199, "contraprueba: corrida 0,8 hacia mesial se mete 0,2 en la pared (−0,2)",
   str(r["minimo_mm"]))

r = op(estado(Vc, 4.3, inclinacion=0.2), {"malla": "arc"})
ok(abs(r["minimo_mm"]["vecino"] - 0.2) < 0.01, "vecino inclinado: se mide la pared bloqueada (0,2), no la cruda (~0,7)",
   str(r["minimo_mm"]["vecino"]))

# CORONAS NUEVAS (varias a la vez): una ya ajustada al lado reemplaza al vecino del escaneo de ese lado, y una de la
# arcada de enfrente se suma al antagonista. Esferas de radio 2: la vecina con centro en x = 4,3 queda a 0,3 (la pared
# del escaneo, a 0,6, deja de contar); la de enfrente con centro en z = 6,2 queda a 0,2 de la punta (el plano, a 0,3).
e = estado(Vc, 4.3)
e["oclusiones_piezas"] = {"arc": {15: (esf.vertices + [4.3, 0, 2], esf.faces)},
                          "ant": {46: (esf.vertices + [0, 0, 6.2], esf.faces)}}
r = op(e, {"malla": "arc"})
ok(abs(r["minimo_mm"]["vecino"] - 0.3) < 0.01, "una corona nueva al lado reemplaza al vecino del escaneo (0,3, no 0,6)",
   str(r["minimo_mm"]["vecino"]))
ok(abs(r["minimo_mm"]["antagonista"] - 0.2) < 0.01, "una corona nueva enfrente cuenta como antagonista (0,2, no 0,3)",
   str(r["minimo_mm"]["antagonista"]))
e["marcos_corona"]["arc"]["fdi"] = 15
r = op(e, {"malla": "arc"})
ok(abs(r["minimo_mm"]["vecino"] - 0.6) < 0.011, "contraprueba: la propia pieza (mismo FDI) no es vecina de sí misma",
   str(r["minimo_mm"]["vecino"]))

r = op(estado(Vc, 4.3, mesial=None), {"malla": "arc"})
ok(r["vecino_mm"] is None and any("mesiodistal" in x for x in r["avisos"]) and r["antagonista_mm"] is not None,
   "sin eje mesiodistal: sin vecinos y lo dice; el antagonista sigue", r["avisos"][0][:60])

r = op(estado(Vc, 4.3), {"malla": "arc", "pieza": "oclusion"})
ok(not r["aprueba"] and "oclusión" in r["avisos"][0], "sin oclusión ajustada, «oclusion» se niega", r["avisos"][0])
try:
    op(estado(Vc, 4.3), {"malla": "arc", "pieza": "solido"})
    ok(False, "una pieza que no es corona ni oclusión se rechaza")
except ValueError as e:
    ok(True, "una pieza que no es corona ni oclusión se rechaza", str(e))

print()
print("todo bien" if not fallos else f"{fallos} fallas")
sys.exit(1 if fallos else 0)
