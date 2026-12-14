"""Pruebas de Motor/exportar_stl.py — python3 pruebas/exportar_stl.py

Lo que se comprueba acá no es cosmético. Un STL con los ejes mal sale ESPEJADO, y una
arcada espejada se ve como una arcada perfectamente normal: nadie lo nota mirando. Se nota
cuando el laboratorio fresa la pieza 36 con la forma de la 46.
"""
import sys, pathlib, struct, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from exportar_stl import mascara_a_stl

fallos = 0
def ok(cond, msg, extra=''):
    global fallos
    print(('OK    ' if cond else 'FALLA ') + msg + (f'  → {extra}' if extra else ''))
    if not cond: fallos += 1

def leer(b: bytes):
    n = struct.unpack('<I', b[80:84])[0]
    d = np.frombuffer(b[84:84 + n * 50], dtype=np.uint8).reshape(n, 50)[:, :48].copy()
    d = d.view('<f4').reshape(n, 12)
    return d[:, 0:3], d[:, 3:].reshape(n, 3, 3)

# ── Los ejes: un marcador asimétrico tiene que caer donde corresponde ──
# Índices k=5..9 (z), j=20..24 (y), i=60..64 (x); espaciado (dz,dy,dx) = (1,2,4).
m = np.zeros((40, 40, 80), bool)
m[5:10, 20:25, 60:65] = True
_, tri = leer(mascara_a_stl(m, espaciado=(1.0, 2.0, 4.0), suavizado=0))
p = tri.reshape(-1, 3)
ok(abs(p[:, 0].mean() - 248) < 3, 'el eje X del STL trae la dimensión i × dx', f'{p[:,0].mean():.0f} ≈ 248')
ok(abs(p[:, 1].mean() - 44) < 3, 'el eje Y del STL trae la dimensión j × dy', f'{p[:,1].mean():.0f} ≈ 44')
ok(abs(p[:, 2].mean() - 7) < 3, 'el eje Z del STL trae la dimensión k × dz', f'{p[:,2].mean():.0f} ≈ 7')

# ── Sin espejo: un objeto quiral tiene que conservar su mano ──
# Tres brazos de largos distintos sobre cada eje. Si hubiera reflexión, el producto mixto
# de los tres brazos cambiaría de signo.
q = np.zeros((60, 60, 60), bool)
q[28:32, 28:32, 28:32] = True      # centro
q[28:32, 28:32, 32:50] = True      # brazo largo en i (x)
q[28:32, 32:44, 28:32] = True      # brazo medio en j (y)
q[32:40, 28:32, 28:32] = True      # brazo corto en k (z)
_, tq = leer(mascara_a_stl(q, espaciado=(1.0, 1.0, 1.0), suavizado=0))
pq = tq.reshape(-1, 3)
largo = [pq[:, e].max() - pq[:, e].min() for e in range(3)]
ok(largo[0] > largo[1] > largo[2],
   'el brazo más largo queda en X y el más corto en Z, sin espejo',
   ' > '.join(f'{l:.0f}' for l in largo))

# ── Normales hacia afuera ──
n = 60; c = n // 2
z, y, x = np.ogrid[:n, :n, :n]
nor, tri = leer(mascara_a_stl(((z - c) ** 2 + (y - c) ** 2 + (x - c) ** 2) < 20 ** 2,
                              espaciado=(1.0, 1.0, 1.0), suavizado=0))
rad = tri.mean(axis=1) - np.array([c, c, c], float)
rad /= np.linalg.norm(rad, axis=1, keepdims=True)
frac = ((nor * rad).sum(axis=1) > 0).mean()
ok(frac > 0.99, 'las normales de una esfera apuntan hacia afuera', f'{frac*100:.1f}%')

# ── La escala llega a los milímetros ──
_, t2 = leer(mascara_a_stl(((z - c) ** 2 + (y - c) ** 2 + (x - c) ** 2) < 20 ** 2,
                           espaciado=(0.5, 0.5, 0.5), suavizado=0))
d = t2.reshape(-1, 3)[:, 0].max() - t2.reshape(-1, 3)[:, 0].min()
ok(abs(d - 20) < 1.5, 'con espaciado 0,5 mm una esfera de radio 20 vóxeles mide 20 mm', f'{d:.1f} mm')

print('\n' + (f'{fallos} FALLAS' if fallos else 'Todo OK'))
sys.exit(1 if fallos else 0)
