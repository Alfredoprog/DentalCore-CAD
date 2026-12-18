"""Pruebas de `colocar_corona.relieve_cuspides` — python3 pruebas/relieve_cuspides.py

Lo que manda: que no rompa la pieza. Las puntas y el tercio cervical quedan quietos, el orden de alturas se conserva
(un mapa vertical monótono no cruza caras), y la fosa sube con «planas» y baja con «profundas».
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from colocar_corona import CUSPIDES_FRACCION, cargar, piezas_disponibles, relieve_cuspides  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


fdi = 16 if 16 in piezas_disponibles() else next(p for p in piezas_disponibles() if p % 10 >= 6)
V, F = cargar(fdi)
z = V[:, 2]
tope, base = z.max(), z.min()
ec = tope - CUSPIDES_FRACCION * (tope - base)

ok(np.array_equal(relieve_cuspides(V, 1.0), V), "con 1 la corona queda igual")

# La fosa: el punto más bajo de lo que mira hacia oclusal dentro del tercio de arriba.
n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
n /= np.linalg.norm(n, axis=1, keepdims=True)
arriba = np.zeros(len(V), bool)
arriba[F[(n[:, 2] > 0.8)].ravel()] = True
arriba &= z > tope - 0.3 * (tope - base)
fosa = np.flatnonzero(arriba)[np.argmin(z[arriba])]
prof0 = tope - z[fosa]

for k in (0.5, 0.7, 1.3, 1.5):
    W = relieve_cuspides(V, k)
    dz = W[:, 2] - z
    ok(np.allclose(W[:, :2], V[:, :2]), f"×{k}: sólo se mueve en altura")
    ok(abs(W[:, 2].max() - tope) < 1e-9, f"×{k}: las puntas quedan a la misma altura")
    ok(np.abs(dz[z <= ec]).max() < 1e-12, f"×{k}: el tercio cervical (y el margen) no se toca")
    orden = np.argsort(z, kind="stable")
    ok(np.all(np.diff(W[orden, 2]) >= -1e-12), f"×{k}: el orden de alturas se conserva (no cruza caras)")
    prof = tope - W[fosa, 2]
    ok((prof < prof0) if k < 1 else (prof > prof0), f"×{k}: la fosa {'sube' if k < 1 else 'baja'}",
       f"{prof0:.2f} → {prof:.2f} mm debajo de las puntas")
    # ninguna cara se da vuelta: la normal de cada cara conserva el signo de su componente oclusal o queda casi plana
    m = np.cross(W[F[:, 1]] - W[F[:, 0]], W[F[:, 2]] - W[F[:, 0]])
    a0 = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    ok(np.all(np.sign(m[:, 2]) * np.sign(n[:, 2] * a0) >= 0), f"×{k}: ninguna cara se da vuelta")

for malo in (0.4, 1.6):
    try:
        relieve_cuspides(V, malo)
        ok(False, f"×{malo}: se niega fuera de 0,5–1,5")
    except ValueError:
        ok(True, f"×{malo}: se niega fuera de 0,5–1,5")

print("\n" + ("todo bien" if not fallos else f"{fallos} FALLAS"))
sys.exit(1 if fallos else 0)
