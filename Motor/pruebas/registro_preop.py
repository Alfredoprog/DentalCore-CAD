"""Pruebas de Motor/registro_preop.py — python3 pruebas/registro_preop.py

Contra una superficie de valor conocido: un relieve z = f(x, y) sin simetrías, con una «ventana» tallada 0,5 mm (chaflán
de cuarto de círculo, como `carilla_virtual.py`). El Pre-Op es el relieve SIN tallar, en otra grilla (otros vértices) y
movido por una transformación conocida. Después, si está el banco, un caso real.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from registro_preop import aplicar, pieza_de, registrar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def relieve(x, y, otro=False):
    if otro:
        return 1.8 * np.sin(0.27 * x + 0.5) * np.cos(0.45 * y) + 0.03 * x * y + 0.5 * np.cos(0.9 * y)
    return 2 * np.sin(0.3 * x) * np.cos(0.4 * y) + 0.04 * x * x - 0.02 * x * y + 0.6 * np.sin(0.8 * y + 0.3)


C, RV, RED = np.array([5.0, 0.0]), 3.0, 0.5     # centro y radio de la ventana, reducción


def grilla(paso, desfase=0.0, tallar=False, otro=False):
    xs = np.arange(-20 + desfase, 20, paso)
    ys = np.arange(-10 + desfase, 10, paso)
    X, Y = np.meshgrid(xs, ys)
    Z = relieve(X, Y, otro)
    V = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
    nx = len(xs)
    i = np.arange(len(ys) - 1)[:, None] * nx + np.arange(nx - 1)[None]
    i = i.ravel()
    F = np.r_[np.c_[i, i + 1, i + nx], np.c_[i + 1, i + nx + 1, i + nx]]
    if tallar:
        import trimesh
        n = np.asarray(trimesh.Trimesh(V, F, process=False).vertex_normals)
        d = RV - np.linalg.norm(V[:, :2] - C, axis=1)     # distancia al margen, hacia adentro
        prof = np.where(d >= RED, RED, np.sqrt(np.clip(RED * RED - (RED - np.clip(d, 0, None)) ** 2, 0, None)))
        prof[d <= 0] = 0
        V = V - prof[:, None] * n
    return V, F


tV, tF = grilla(0.2, tallar=True)
th = np.linspace(0, 2 * np.pi, 64, endpoint=False)
mxy = C + RV * np.c_[np.cos(th), np.sin(th)]
margen = np.c_[mxy, relieve(mxy[:, 0], mxy[:, 1])]

pV, pF = grilla(0.23, desfase=0.07)
ang = np.radians(20)
k = np.array([0.3, -0.5, 0.8]); k /= np.linalg.norm(k)
K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
R = np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K
t = np.array([4.0, -3.0, 2.0])
pV_mov = pV @ R.T + t
Tv = np.eye(4); Tv[:3, :3] = R.T; Tv[:3, 3] = -R.T @ t        # la verdad: Pre-Op movido → marco de la tallada
en_ventana = np.linalg.norm(pV[:, :2] - C, axis=1) < RV + 2


def error(T):
    return float(np.linalg.norm(aplicar(T, pV_mov[en_ventana]) - pV[en_ventana], axis=1).max())


# ══ 1. RECUPERA LA TRANSFORMACIÓN, Y APRUEBA ══
r = registrar(pV_mov, pF, tV, tF, margen)
e1 = error(r["T"])
ok(r["aprueba"] and e1 < 0.005, "Pre-Op en otra grilla, girado 20° y corrido 5,4 mm: vuelve a su lugar (< 5 µm en la ventana)",
   f"{e1 * 1000:.2f} µm, mediana {r['medido']['mediana_mm'] * 1000:.1f} µm, {r['avisos']}")
ok(r["medido"]["adentro_ventana"] <= 0.01 and r["medido"]["cobertura"] > 0.99,
   "en la ventana el Pre-Op queda por fuera del tallado y cubre todo lo no tallado",
   f"adentro {r['medido']['adentro_ventana']:.3f}, cobertura {r['medido']['cobertura']:.3f}")

# ══ 2. CONTRAPRUEBA: SIN EXCLUIR LA ZONA TALLADA ══
# un «margen» lejos de todo: nada queda excluido y la ventana entra al emparejamiento
lejos = margen + np.array([0, 0, 200.0])
r2 = registrar(pV_mov, pF, tV, tF, lejos)
e2 = error(r2["T"])
# medido el 08/12: también vuelve (el recorte del ICP fino ya deja afuera la cara corrida 0,5 mm); la exclusión es resguardo
ok(e2 < 0.005, "sin excluir la ventana también vuelve: el recorte del ICP ya la deja afuera (la exclusión es resguardo)",
   f"{e2 * 1000:.2f} µm contra {e1 * 1000:.2f}")

# ══ 3. CONTRAPRUEBA: OTRA SUPERFICIE SE NIEGA ══
oV, oF = grilla(0.23, desfase=0.07, otro=True)
r3 = registrar(oV @ R.T + t, oF, tV, tF, margen)
ok(not r3["aprueba"] and r3["avisos"], "un Pre-Op de otra superficie no aprueba, y dice por qué",
   f"mediana {r3['medido']['mediana_mm'] * 1000:.0f} µm, cobertura {r3['medido']['cobertura']:.2f}")

# ══ 4. SIN MARGEN NO REGISTRA ══
try:
    registrar(pV_mov, pF, tV, tF, margen[:3])
    ok(False, "sin margen se niega")
except ValueError as ex:
    ok(True, "sin margen se niega", str(ex)[:70])

# ══ 5. LA PIEZA: LO DEL PRE-OP ALREDEDOR DEL MARGEN, EN EL MARCO DE LA TALLADA ══
V5, F5 = pieza_de(pV_mov, pF, r["T"], margen)
cm = margen.mean(0)
radio = np.linalg.norm(margen - cm, axis=1).max() + 2.5
dist = np.linalg.norm(V5 - cm, axis=1)
ok(len(F5) > 100 and dist.max() <= radio + 0.3 and np.abs(V5[:, 2] - relieve(V5[:, 0], V5[:, 1])).max() < 0.005,
   "la pieza sale recortada alrededor del margen y sobre la superficie SIN tallar",
   f"{len(F5)} caras, hasta {dist.max():.2f} mm del centro")

# ══ 6. DATOS REALES: EL BANCO DE CARILLAS (si está) ══
B = Path.home() / "Desktop/datasets/banco_preparaciones/carillas/001_11"
if (B / "preop.stl").exists():
    import trimesh
    tt = trimesh.load(B / "arcada_superior_preparada.stl", process=True)
    m = np.array(json.loads((B / "verdad.json").read_text())["margen_mm"])
    pp = trimesh.load(B / "preop.stl", process=True)
    T6 = np.array(json.loads((B / "preop.json").read_text())["T_preop_a_tallada"])
    r6 = registrar(pp.vertices, pp.faces, tt.vertices, tt.faces, m)
    cerca = np.linalg.norm(aplicar(T6, pp.vertices) - m.mean(0), axis=1) < 8
    e6 = float(np.linalg.norm(aplicar(r6["T"], pp.vertices[cerca]) - aplicar(T6, pp.vertices[cerca]), axis=1).max())
    ok(r6["aprueba"] and e6 < 0.01, "banco 001_11 (Pre-Op remallado, con ruido, movido): aprueba y vuelve a < 10 µm",
       f"{e6 * 1000:.2f} µm")
    q = trimesh.load(B.parent / "002_11" / "preop.stl", process=True)
    r7 = registrar(q.vertices, q.faces, tt.vertices, tt.faces, m)
    ok(not r7["aprueba"], "contraprueba: el Pre-Op de otro paciente (002) sobre 001_11 se niega",
       f"cobertura {r7['medido']['cobertura']:.2f}")
else:
    print("(sin el banco de carillas con Pre-Op: se salta la parte real)")

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
