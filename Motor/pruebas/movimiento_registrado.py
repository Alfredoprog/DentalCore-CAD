"""Pruebas del movimiento registrado. La escena del articulador: maxilar plano en z = 0, mandíbula con un «incisivo» que
llega a z = 0 y una cúspide que llega a −2 en y = −24, y una «corona» en el maxilar (esfera de radio 2 con el polo de
abajo en z = −2,9, en y = −20). Un registro de protrusión pura de 4 mm (la mandíbula se traslada en +y) pone la cúspide
debajo de la corona en el último cuadro: se mete 0,9 mm. Es la misma respuesta que da el articulador con guía plana; acá
las poses vienen de un archivo. Contrapruebas: lateralidad (no pasa por la corona), un registro corrido 0,5 mm hacia
el maxilar (los dientes se meten y lo dice), y los archivos que no se pueden usar."""
import json
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import movimiento_registrado as mr  # noqa: E402
from articulador import condilos, recorrer  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    fallos += not c
    print(f"{'OK   ' if c else 'FALLA'} {m}" + (f"  → {extra}" if extra else ""))


def grilla(fz, x=(-30, 30), y=(-60, 12), paso=0.25):
    xs, ys = np.arange(x[0], x[1] + 1e-9, paso), np.arange(y[0], y[1] + 1e-9, paso)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    V = np.c_[X.ravel(), Y.ravel(), fz(X, Y).ravel()]
    ny = len(ys)
    i, j = np.meshgrid(np.arange(len(xs) - 1), np.arange(ny - 1), indexing="ij")
    a = (i * ny + j).ravel()
    return V, np.r_[np.c_[a, a + ny, a + 1], np.c_[a + 1, a + ny, a + ny + 1]]


def z_mand(X, Y):
    r0, r1 = X ** 2 + Y ** 2, X ** 2 + (Y + 24) ** 2
    return np.maximum.reduce([np.full_like(X, -10.0), np.where(r0 < 1, -1 + np.sqrt(np.clip(1 - r0, 0, 1)), -9),
                              np.where(r1 < 1, -3 + np.sqrt(np.clip(1 - r1, 0, 1)), -9)])


Vs, Fs = grilla(lambda X, Y: np.zeros_like(X), y=(-60, 6.5))
Vi, Fi = grilla(z_mand, y=(-60, 2), paso=0.1)
corona = trimesh.creation.uv_sphere(radius=2.0, count=[64, 64])
corona.apply_translation([0, -20.0, -0.9])


def tras(x, y, z):
    T = np.eye(4)
    T[:3, 3] = [x, y, z]
    return T


def csv(mats, t0=0.0):
    filas = ["t,m11,m12,m13,m14,m21,m22,m23,m24,m31,m32,m33,m34"]
    for k, T in enumerate(mats):
        filas.append(",".join(f"{v:.6f}" for v in [t0 + 0.01 * k, *T[:3].ravel()]))
    return "\n".join(filas)


S = np.arange(0, 4.0001, 0.25)
PROT = [tras(0, s, 0) for s in S]

# 1. leer y medir: la protrusión registrada se mete 0,9 mm en el último cuadro
reg = mr.leer(csv(PROT), "csv")
ok(len(reg["matrices"]) == 17 and np.allclose(reg["matrices"][-1], PROT[-1]), "lee los 17 cuadros del CSV, tal cual")
r = mr.recorrer(Vs, Fs, Vi, Fi, reg["matrices"], restauracion=(corona.vertices, "maxilar"))
ok(abs(r["interferencia_mm"] - 0.9) < 0.03 and r["interferencia_cuadro"] == 16 and not r["aprueba"]
   and any("cuadro 16" in a for a in r["avisos"]),
   "la corona se mete 0,9 mm en el cuadro 16 (4 mm de protrusión), no aprueba y lo dice",
   f"{r['interferencia_mm']:.3f} mm en el cuadro {r['interferencia_cuadro']}")
ok(np.allclose(r["arriba"], [0, 0, 1]), "el eje de cierre sale de las arcadas (+z, de la mandíbula al maxilar)", str(np.round(r["arriba"], 4)))
ok(all(c["dientes_metidos_mm"] <= 0.01 for c in r["cuadros"]), "los dientes del paciente no se meten en ningún cuadro")

# 2. la misma respuesta que el articulador con guía plana (las mismas poses, de otra fuente)
M = {"incisal": np.zeros(3), "condilo_izquierdo": np.array([-50.0, -88.0, 30.0]), "condilo_derecho": np.array([50.0, -88.0, 30.0]),
     "arriba": np.array([0, 0, 1.0]), "adelante": np.array([0, 1.0, 0]), "izquierda": np.array([-1.0, 0, 0]),
     "lado_bonwill_mm": 100.0, "angulo_balkwill_grados": 20.0, "fuente": "prueba"}
p0 = {"guia_grados": 0.0, "bennett_grados": 15.0, "desplazamiento_inmediato_mm": 0.0}
ra = recorrer(Vs, Fs, Vi, Fi, M, condilos(p0, dict(p0), "prueba"), {"protrusion": 4.0}, paso_mm=0.25,
              restauracion=(corona.vertices, "maxilar"))
ok(abs(ra["movimientos"]["protrusion"]["interferencia_mm"] - r["interferencia_mm"]) < 0.01,
   "es lo mismo que mide el articulador con guía plana", f"articulador {ra['movimientos']['protrusion']['interferencia_mm']:.3f}")

# 3. contrapruebas
rl = mr.recorrer(Vs, Fs, Vi, Fi, [tras(s, 0, 0) for s in S], restauracion=(corona.vertices, "maxilar"))
ok(rl["interferencia_mm"] <= 0.01 and rl["aprueba"], "contraprueba: una lateralidad de 4 mm no pasa por la corona: aprueba",
   f"{rl['interferencia_mm']:.3f}")
rc = mr.recorrer(Vs, Fs, Vi, Fi, [tras(0, s, 0.5 * (s > 0)) for s in S])
ok(not rc["aprueba"] and any("no coincide con los escaneos" in a for a in rc["avisos"])
   and max(c["dientes_metidos_mm"] for c in rc["cuadros"]) > 0.45,
   "contraprueba: un registro corrido 0,5 mm hacia el maxilar mete los dientes y lo dice", str(rc["avisos"])[:120])
T0 = tras(3, 1, 2) @ np.r_[np.c_[trimesh.transformations.rotation_matrix(0.2, [0, 0, 1])[:3, :3], [0, 0, 0]], [[0, 0, 0, 1]]]
rcen = mr.leer(csv([T @ T0 for T in PROT]), "csv", centrica=0)
ok(all(np.allclose(a, b, atol=1e-5) for a, b in zip(rcen["matrices"], PROT)),
   "un registro que no empieza en la mordida escaneada: con su cuadro de céntrica vuelve a las mismas poses")
js = json.dumps({"cuadros": [{"t": 0.01 * k, "matriz": T.tolist()} for k, T in enumerate(PROT)], "centrica": 0})
ok(all(np.allclose(a, b) for a, b in zip(mr.leer(js, "json")["matrices"], PROT)), "el mismo registro en JSON da lo mismo")
q = mr.submuestrear(reg["matrices"], [0, -20, -2.9], 1.0)
ok(q == [0, 4, 8, 12, 16], "submuestrear cada 1 mm del punto deja los cuadros 0, 4, 8, 12 y 16", str(q))

# 4. archivos que no se usan
escala = [T.copy() for T in PROT]
escala[3][:3, :3] *= 1.01


def niega(f, texto):
    try:
        f()
    except ValueError as e:
        return texto in str(e)
    return False


ok(niega(lambda: mr.leer(csv(escala), "csv"), "no es un movimiento rígido"), "se niega: un cuadro con escala 1,01")
ok(niega(lambda: mr.leer(csv([tras(0, 1000 * s, 0) for s in S]), "csv"), "metros o pulgadas"), "se niega: en metros (4000 de traslación)")
ok(niega(lambda: mr.leer("\n".join(csv(PROT).splitlines()[::-1]), "csv"), "no crece"), "se niega: el tiempo para atrás")
ok(niega(lambda: mr.leer(csv(PROT[:1]), "csv"), "menos de dos cuadros"), "se niega: un solo cuadro")
ok(niega(lambda: mr.leer("t,a\n0,1,2,3", "csv"), "12 o 16"), "se niega: filas con otra cantidad de números")
ok(niega(lambda: mr.leer(csv(PROT), "xml"), "«csv» o «json»"), "se niega: un formato que no lee")
ok(niega(lambda: mr.leer(csv(PROT), "csv", centrica=40), "la céntrica es el cuadro 40"), "se niega: una céntrica que no existe")

print("TODO OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
