"""Pruebas de Motor/medir_banco.py — python3 pruebas/medir_banco.py

El arnés decide si una etapa aprueba: su métrica se verifica antes que nada. La distancia entre curvas tiene que dar
0 para la misma curva (aunque esté muestreada distinto) y exactamente la separación para dos círculos concéntricos.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from medir_banco import distancia_curvas, huella  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def circulo(r, n, z=0.0, fase=0.0):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False) + fase
    return np.stack([r * np.cos(t), r * np.sin(t), np.full(n, z)], 1)


m, x = distancia_curvas(circulo(5, 240), circulo(5, 97, fase=0.3))
ok(m < 0.005 and x < 0.01, 'misma curva, otro muestreo: distancia ~0', f'media {1000 * m:.1f} µm, máx {1000 * x:.1f} µm')
m, x = distancia_curvas(circulo(5, 240), circulo(5.1, 240))
ok(abs(m - 0.1) < 0.005 and abs(x - 0.1) < 0.005, 'círculos a 0,1 mm: media y máximo 100 µm',
   f'media {1000 * m:.0f} µm, máx {1000 * x:.0f} µm')
# contraprueba: una curva con un desvío local de 0,5 mm en un tramo → el máximo lo ve, la media casi no
c = circulo(5, 240); c[100:110, :2] *= 5.5 / 5
m, x = distancia_curvas(circulo(5, 240), c)
ok(abs(x - 0.5) < 0.02 and m < 0.05, 'desvío local de 0,5 mm: lo detecta el máximo', f'media {1000 * m:.0f} µm, máx {1000 * x:.0f} µm')

# huella de un rectángulo 8 × 11 mm (uniforme): los anchos salen ~8 y ~11 (percentil 1–99 → 2 % menos)
g = np.random.default_rng(0)
p = np.c_[g.uniform(-4, 4, 20000), g.uniform(-5.5, 5.5, 20000), np.zeros(20000)]
rot = np.array([[np.cos(0.4), -np.sin(0.4), 0], [np.sin(0.4), np.cos(0.4), 0], [0, 0, 1]])
a, b = huella(p @ rot.T)
ok(abs(a - 8 * 0.98) < 0.1 and abs(b - 11 * 0.98) < 0.1, 'huella de un rectángulo girado 8 × 11', f'{a:.2f} × {b:.2f}')

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
