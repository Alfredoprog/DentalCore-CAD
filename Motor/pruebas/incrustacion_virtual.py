"""Pruebas de Motor/incrustacion_virtual.py — python3 pruebas/incrustacion_virtual.py

El tallado Clase I se verifica contra un CILINDRO cuya cara oclusal tiene dos fosas en x = ±2 (z = 6 + (x² − 4)²/64,
mínimos exactos en ±2): ahí las fosas, la profundidad desde el margen, el ancho del istmo en el piso y arriba, y los
extremos redondos tienen valor exacto. Contraprueba: con divergencia 0 las paredes quedan verticales (el ancho arriba
es el del piso), y con 8° no.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from incrustacion_virtual import Cavidad, tallar_clase1  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


R, PASO = 4.5, 0.05
techo = lambda x: 6.0 + (x ** 2 - 4.0) ** 2 / 64.0  # noqa: E731
n = int(2 * (R + 0.3) / PASO)
x = (np.arange(n) - n / 2 + 0.5) * PASO
z = np.arange(int(8.0 / PASO)) * PASO
X, Y, Z = np.meshgrid(x, x, z, indexing='ij')
diente = (X ** 2 + Y ** 2 <= R ** 2) & (Z <= techo(X))
lo = np.array([x[0], x[0], z[0]])


def tallar(div):
    g = {}
    resto = tallar_clase1(Cavidad(divergencia_total_grados=div), np.array([1.0, 0, 0]), g)(diente, Z.copy(), PASO, lo, np.eye(4))
    return resto, g


def ancho_y(C, x0, z0):
    """El ancho de la cavidad en y, en el corte x = x0, a la altura z0."""
    i, k = np.argmin(np.abs(x - x0)), np.argmin(np.abs(z - z0))
    ys = x[C[i, :, k]]
    return float(ys.max() - ys.min() + PASO) if len(ys) else 0.0


resto, g = tallar(8.0)
C = g['C']
f_m, f_d = g['fosas']
ok(abs(f_m + 2) <= 2 * PASO and abs(f_d - 2) <= 2 * PASO, 'las fosas, en los mínimos del perfil oclusal (±2)', f'{f_m:.2f}, {f_d:.2f}')
ok(not (C & ~diente).any() and not (resto & C).any(), 'la cavidad es parte del diente, y lo que queda no la toca')
ok(not C[..., z < g['z_pul'] - PASO / 2].any(), 'nada tallado por debajo del piso pulpar')
t = np.tan(np.radians(4.0))
r_margen = 1.0 + 2.0 * t
xs = np.linspace(f_m, f_d, 41)
prof = np.median(techo(np.r_[xs, xs])) - g['z_pul']          # el borde corre a y = ±r_margen entre las fosas
ok(abs(prof - 2.0) <= 2 * PASO, 'profundidad desde el borde de la cavidad hasta el piso: 2,0 mm', f'{prof:.3f}')
w0 = ancho_y(C, 0.0, g['z_pul'] + PASO)
ok(abs(w0 - 2.0) <= 2 * PASO, 'istmo en el piso: 2,0 mm', f'{w0:.2f}')
w15 = ancho_y(C, 0.0, g['z_pul'] + 1.5)
esperado = 2.0 + 2 * 1.5 * t
ok(abs(w15 - esperado) <= 2 * PASO, f'a 1,5 mm del piso las paredes se abren 4° por lado: {esperado:.2f} mm', f'{w15:.2f}')
k = np.argmin(np.abs(z - (g['z_pul'] + PASO)))
xs_piso = x[C[:, np.argmin(np.abs(x)), k]]
largo = float(xs_piso.max() - xs_piso.min() + PASO)
ok(abs(largo - (f_d - f_m + 2.0)) <= 2 * PASO, 'extremos redondos: el largo en el piso es fosa a fosa más el istmo',
   f'{largo:.2f} contra {f_d - f_m + 2.0:.2f}')

# contraprueba: sin divergencia, arriba mide lo mismo que en el piso
_, g0 = tallar(0.0)
w15_0 = ancho_y(g0['C'], 0.0, g0['z_pul'] + 1.5)
ok(abs(w15_0 - 2.0) <= 2 * PASO, 'contraprueba: con divergencia 0 las paredes son verticales (2,0 mm arriba)', f'{w15_0:.2f}')
ok(w15 - w15_0 > 0.15, 'y con 8° el istmo de arriba es más ancho que sin divergencia', f'{w15:.2f} contra {w15_0:.2f}')

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
