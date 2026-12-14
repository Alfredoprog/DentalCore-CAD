"""Pruebas de Motor/simplificar_malla.py — correr con: python3 pruebas/simplificar_malla.py"""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from skimage import measure
from simplificar_malla import (simplificar, simplificar_hasta_tolerancia, error_contra, TOLERANCIA_MM)

fallos = 0
def ok(cond, msg, extra=''):
    global fallos
    print(('OK    ' if cond else 'FALLA ') + msg + (f'  → {extra}' if extra else ''))
    if not cond: fallos += 1

ESP = (0.25, 0.25, 0.25)
def malla(m):
    v, f, _, _ = measure.marching_cubes(np.asarray(m, float), level=0.5, spacing=ESP)
    return v, f

n = 90; c = n // 2
z, y, x = np.ogrid[:n, :n, :n]
def esfera(rmm):
    return malla(((z - c) ** 2 + (y - c) ** 2 + (x - c) ** 2) < (rmm / 0.25) ** 2)

# ── El medidor, contra geometría de distancia conocida ──
v8, f8 = esfera(8.0)
v9, f9 = esfera(9.0)
mx, _, med = error_contra(v8, f8, v8, f8, 4000)
ok(mx < 1e-6, 'una malla contra sí misma da error cero', f'{mx:.5f}')
mx, _, med = error_contra(v8, f8, v9, f9, 4000)
ok(abs(med - 1.0) < 0.10, 'dos esferas separadas 1 mm miden ~1 mm', f'medio {med:.3f}, max {mx:.3f}')

# ── La búsqueda por tolerancia respeta lo que promete ──
v, f = esfera(10.0)
for tol in (1.0, 0.3, 0.1):
    r = simplificar_hasta_tolerancia(v, f, tol, muestras=4000)
    ok(r.dentro_de_tolerancia and r.error_max_mm <= tol,
       f'con tolerancia {tol} mm el error queda por debajo', f'{r.error_max_mm:.3f} mm, {r.triangulos:,} tri')
    ok(r.triangulos < len(f), f'con tolerancia {tol} mm simplifica de verdad', f'{r.reduccion*100:.1f}% menos')

# ── Tolerancia más estricta nunca da menos triángulos ──
r_flojo = simplificar_hasta_tolerancia(v, f, 1.0, muestras=4000)
r_duro = simplificar_hasta_tolerancia(v, f, 0.1, muestras=4000)
ok(r_duro.triangulos >= r_flojo.triangulos, 'más exigencia = más triángulos, nunca menos',
   f'{r_duro.triangulos:,} vs {r_flojo.triangulos:,}')

# ── EL PUNTO DE TODO: una reducción uniforme no es segura ──
zz, yy, xx = np.mgrid[:60, :60, :220]
vt, ft = malla(((zz - 30) ** 2 + (yy - (30 + 12 * np.sin(xx / 40.0))) ** 2) < (1.5 / 0.25) ** 2)
errs = {}
for nombre, (vv, ff) in (('mandibula', (v, f)), ('conducto_dentario', (vt, ft))):
    v2, f2 = simplificar(vv, ff, 0.95)
    errs[nombre] = error_contra(vv, ff, v2, f2, 4000)[0]
ok(errs['mandibula'] <= TOLERANCIA_MM['mandibula'],
   'al 95% la mandíbula entra en su tolerancia', f"{errs['mandibula']:.3f} ≤ {TOLERANCIA_MM['mandibula']}")
ok(errs['conducto_dentario'] > TOLERANCIA_MM['conducto_dentario'],
   'al 95% el conducto SE PASA de la suya — por eso el presupuesto es en mm, no en triángulos',
   f"{errs['conducto_dentario']:.3f} > {TOLERANCIA_MM['conducto_dentario']} ({errs['conducto_dentario']/TOLERANCIA_MM['conducto_dentario']:.1f}×)")

# ── La propiedad de seguridad: si dice que entró, entró ──
# (No se comprueba que con una tolerancia absurda "falle": marching cubes deja muchísimos
#  triángulos coplanares y colapsarlos tiene error CERO, así que hasta 0,0001 mm se cumple
#  legítimamente. Lo que sí no puede pasar nunca es que declare cumplida una tolerancia que
#  no cumplió.)
for tol in (0.0001, 0.05, 0.2, 1.0):
    r = simplificar_hasta_tolerancia(vt, ft, tol, muestras=2000)
    ok(not r.dentro_de_tolerancia or r.error_max_mm <= tol,
       f'si declara cumplida la tolerancia {tol} mm, la cumple de verdad',
       f'{r.error_max_mm:.4f} mm, {r.triangulos:,} tri')

# ── El almuerzo gratis: los triángulos coplanares de marching cubes se van sin error ──
r0 = simplificar_hasta_tolerancia(vt, ft, 0.0001, muestras=2000)
ok(r0.error_max_mm < 1e-9 and r0.reduccion > 0.4,
   'casi la mitad de los triángulos de marching cubes se van con error exactamente cero',
   f'{r0.reduccion*100:.1f}% menos, error {r0.error_max_mm:.3e}')

# ── Dos vías: detectar lo que DESAPARECIÓ, no solo lo que se movió ──
n2 = 70; c2 = n2 // 2
zb, yb, xb = np.mgrid[:n2, :n2, :n2]
base = ((zb - c2) ** 2 + (yb - c2) ** 2 + (xb - c2) ** 2) < 15 ** 2
espina = base | (((zb - c2) ** 2 + (yb - c2) ** 2 < 4) & (xb > c2) & (xb < c2 + 26))
vb, fb = malla(base)
ve, fe = malla(espina)
mx_borrado = error_contra(ve, fe, vb, fb, 6000)[0]
ok(mx_borrado > 1.0,
   'si la simplificación BORRA un detalle fino, la medición lo detecta',
   f'{mx_borrado:.2f} mm — de una sola vía habría dado ~0')

# TRIÁNGULOS LARGOS ENTRE TRIÁNGULOS PAREJOS (el parche por orejas de `editar_malla.puente`, las zonas ralas de un
# escaneo): con sólo los 24 baricentros más cercanos, un punto de un triángulo de 4 mm no encontraba el suyo y la placa
# medía 128 µm contra sí misma. Exacta: contra sí misma 0; con el parche subido 0,05 mm, 0,05 (contraprueba).
import trimesh as _tm
from editar_malla import puente as _puente
_xs = np.arange(-10, 10.01, 0.5); _X, _Y = np.meshgrid(_xs, _xs, indexing="ij"); _n = len(_xs)
_ix = np.arange(_n * _n).reshape(_n, _n); _c = []
for _a in range(_n - 1):
    for _b in range(_n - 1):
        if abs((_xs[_a] + _xs[_a + 1]) / 2) < 2 and (_xs[_b] + _xs[_b + 1]) / 2 > 6:
            continue
        _c += [[_ix[_a, _b], _ix[_a + 1, _b], _ix[_a + 1, _b + 1]], [_ix[_a, _b], _ix[_a + 1, _b + 1], _ix[_a, _b + 1]]]
_m = _tm.Trimesh(np.c_[_X.ravel(), _Y.ravel(), np.zeros(_n * _n)], np.array(_c), process=True)
_V, _F, _ = _puente(np.asarray(_m.vertices), np.asarray(_m.faces), [-2, 10.1, 0], [2, 9.9, 0.2])
_mismo = error_contra(_V, _F, _V, _F)[0]
_parche = np.arange(len(_m.faces), len(_F))
_V2, _F2 = _V.copy(), _F.copy()
_nuevos = np.arange(len(_V), len(_V) + 3 * len(_parche))
_V2 = np.vstack([_V, _V[_F[_parche]].reshape(-1, 3) + [0, 0, 0.05]])
_F2[_parche] = _nuevos.reshape(-1, 3)
_subido = error_contra(_V, _F, _V2, _F2)[0]
ok(_mismo < 1e-9 and abs(_subido - 0.05) < 1e-6,
   'con triángulos largos la medición es exacta: contra sí misma 0, con el parche subido 0,05 mm',
   f'{_mismo:.2e} · {_subido:.6f} mm')

print('\n' + (f'{fallos} FALLAS' if fallos else 'Todo OK'))
sys.exit(1 if fallos else 0)
