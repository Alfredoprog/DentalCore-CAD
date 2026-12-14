"""Pruebas de Motor/suavizar_malla.py — python3 pruebas/suavizar_malla.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from skimage import measure
from suavizar_malla import taubin, volumen_encerrado, superficie_desde_grises

fallos = 0
def ok(c, m, e=''):
    global fallos
    print(('OK    ' if c else 'FALLA ') + m + (f'  → {e}' if e else ''))
    if not c: fallos += 1

# Esfera de radio 10 mm: volumen conocido = 4/3·pi·r³ = 4188,8 mm³
R, ESP = 10.0, 0.5
n = 60; c = n // 2
z, y, x = np.mgrid[:n, :n, :n]
d = np.sqrt((z - c) ** 2 + (y - c) ** 2 + (x - c) ** 2) * ESP
masc = d < R

v0, f0, _, _ = measure.marching_cubes(masc.astype(np.float32), 0.5, spacing=(ESP,) * 3)
vol0 = volumen_encerrado(v0, f0)
teorico = 4 / 3 * np.pi * R ** 3
ok(abs(vol0 - teorico) / teorico < 0.05, 'el volumen de la malla coincide con el teorico',
   f'{vol0:.0f} vs {teorico:.0f} mm3')

# ── Taubin suaviza SIN encoger ──
v1 = taubin(v0, f0, iteraciones=20)
vol1 = volumen_encerrado(v1, f0)
ok(abs(vol1 - vol0) / vol0 < 0.02, 'Taubin conserva el volumen', f'{vol1:.0f} vs {vol0:.0f} mm3')

# ── El laplaciano puro SI encoge: es la razon de usar Taubin ──
v2 = taubin(v0, f0, iteraciones=20, lam=0.5, mu=0.5)   # mu del mismo signo = laplaciano puro
vol2 = volumen_encerrado(v2, f0)
# Se compara CONTRA Taubin, no contra un porcentaje inventado: lo que importa es que uno
# encoge mucho mas que el otro con las mismas iteraciones.
encoge_lap = abs(vol2 - vol0) / vol0
encoge_tau = abs(vol1 - vol0) / vol0
ok(encoge_lap > encoge_tau * 10, 'el laplaciano puro encoge mucho mas que Taubin',
   f'{encoge_lap*100:.2f}% vs {encoge_tau*100:.2f}%')

# ── Y suaviza de verdad: la dispersion del radio baja ──
def dispersion(v):
    r = np.linalg.norm(v - c * ESP, axis=1)
    return float(r.std())
ok(dispersion(v1) < dispersion(v0) * 0.7, 'la superficie queda mas pareja',
   f'desvio del radio {dispersion(v0):.4f} → {dispersion(v1):.4f} mm')

# ── Isosuperficie sobre GRISES vs sobre mascara binaria ──
grises = (np.clip(R - d, -5, 5) * 200).astype(np.float32)      # cruza 0 justo en r=R
vg, fg = superficie_desde_grises(grises, 0.0, (ESP,) * 3)
rg = np.linalg.norm(vg - c * ESP, axis=1)
rb = np.linalg.norm(v0 - c * ESP, axis=1)
ok(rg.std() < rb.std(), 'la isosuperficie sobre grises es mas fiel que sobre la mascara',
   f'desvio {rb.std():.4f} mm (mascara) vs {rg.std():.4f} mm (grises)')
ok(abs(rg.mean() - R) < abs(rb.mean() - R) + 1e-9, 'y queda mejor centrada en el radio real',
   f'{rb.mean():.4f} vs {rg.mean():.4f} (radio real {R})')

print('\n' + (f'{fallos} FALLAS' if fallos else 'Todo OK'))
sys.exit(1 if fallos else 0)
