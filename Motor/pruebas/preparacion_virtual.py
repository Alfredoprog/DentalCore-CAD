"""Pruebas de Motor/preparacion_virtual.py — python3 pruebas/preparacion_virtual.py

El tallado se verifica contra un CILINDRO de radio y alto conocidos, con el margen plano en z = 0: ahí cada medida de
la preparación tiene valor exacto (profundidad axial, convergencia, reducción oclusal, arranque del chamfer EN el
margen, y ninguna retención). Contraprueba: con convergencia 0 las paredes quedan verticales.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import trimesh  # noqa: E402
from preparacion_virtual import (Parametros, _bordes_ordenados, coser_al_hueco, coser_lazos, restos_adentro, bajar_margen,  # noqa: E402
                                 cruces_junto_al_margen, eje_de_menor_retencion, mayor_componente, remuestrear_lazo,
                                 retencion, tallar)
from sanear_escaneo import autointersecciones  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


R, ALTO, PASO = 4.5, 7.0, 0.05
n = int(2 * (R + 0.5) / PASO)
z0 = -1.0                                    # el sólido arranca 1 mm por debajo del margen (raíz bajo la encía)
nz = int((ALTO - z0 + 0.5) / PASO)
x = (np.arange(n) - n / 2 + 0.5) * PASO
z = z0 + np.arange(nz) * PASO
X, Y, Z = np.meshgrid(x, x, z, indexing='ij')
cil = (X ** 2 + Y ** 2 <= R ** 2) & (Z <= ALTO)
h = Z.copy()                                  # margen plano en z = 0


def radio_en(p, zz):
    k = int(round((zz - z0) / PASO))
    corte = p[:, :, k]
    return np.sqrt(corte.sum() * PASO * PASO / np.pi) if corte.any() else 0.0


par = Parametros(reduccion_axial_mm=1.2, reduccion_oclusal_mm=1.8, convergencia_total_grados=10.0, paso_mm=PASO)
p = tallar(cil, h, PASO, par)

# 1. el chamfer arranca EN el margen y llega a la reducción axial a una altura = su radio
ok(abs(radio_en(p, 0.0) - R) < 2 * PASO, 'en el margen la preparación toca el diente', f'{radio_en(p, 0.0):.2f} vs {R}')
r12 = radio_en(p, 1.25)
ok(abs((R - r12) - 1.2) < 0.15, 'a la altura del chamfer, la reducción axial', f'{R - r12:.2f} mm (pedido 1,2)')

# 2. convergencia: el radio baja con la altura a ~tan(5°) por lado
r2, r4 = radio_en(p, 2.0), radio_en(p, 4.0)
pend = (r2 - r4) / 2.0
ok(abs(np.degrees(np.arctan(pend)) - 5.0) < 1.5, 'semiángulo de convergencia ~5°', f'{np.degrees(np.arctan(pend)):.1f}°')

# 3. reducción oclusal: el techo de la preparación 1,8 mm por debajo del techo del diente
techo = z[np.where(p.any(axis=(0, 1)))[0].max()]
ok(abs((ALTO - techo) - 1.8) < 2 * PASO, 'reducción oclusal', f'{ALTO - techo:.2f} mm (pedido 1,8)')

# 4. sin retenciones: cada corte contenido en el de abajo (desde el margen)
k0 = int(round((0 - z0) / PASO))
anidados = all(not (p[:, :, k] & ~p[:, :, k - 1]).any() for k in range(k0 + 1, nz))
ok(anidados, 'sin retenciones: cada corte dentro del de abajo')

# 5. contraprueba: convergencia 0 → paredes verticales (mismo radio a 2 y 4 mm)
p0 = tallar(cil, h, PASO, Parametros(1.2, 1.8, 0.0001, PASO))
ok(abs(radio_en(p0, 2.0) - radio_en(p0, 4.0)) < PASO, 'contraprueba: sin convergencia, paredes verticales',
   f'{radio_en(p0, 2.0):.2f} / {radio_en(p0, 4.0):.2f}')

# 5c. LOS RESTOS DEL CONTACTO (11/12): contorno cervical de radio 4 y margen plano en z = 0. Adentro y arriba del margen
# es de la pieza; el vecino (radio 4,5), lo que está a menos de 0,1 mm del contorno y lo que está debajo del margen, no
cen_r = np.linspace(-np.pi, np.pi, 72, endpoint=False) + np.pi / 72
pr = np.array([[2.0, 0, 1.0], [0, -3.5, 3.6], [4.5, 0, 2.0], [3.95, 0, 1.0], [2.0, 0, -0.5], [0, 2.0, 0.2]])
mr = restos_adentro(pr, cen_r, np.full(72, 4.0), lambda xy: np.zeros(len(xy)))
ok(mr.tolist() == [True, True, False, False, False, False], 'restos del contacto: sólo lo de adentro del contorno y arriba del margen',
   str(mr.tolist()))

# 5d. EL MARGEN EN LA TRONERA (11/12): diente que se ensancha hacia oclusal (radio 3 + 0,5·altura), margen a 2 mm en
# los sectores de ±20° alrededor de +X y a 0 en el resto; el margen del vecino, un punto en (4,5, 0, 2): a 0,5 mm. Pedido
# 0,8: baja sólo cerca de +X hasta llegar, nunca debajo de 0; con mínimo 0 no se mueve (contraprueba)
cen_b = np.linspace(-np.pi, np.pi, 72, endpoint=False) + np.pi / 72
alt_b = np.where(np.abs(cen_b) < np.radians(20), 2.0, 0.0)
cont_b = lambda a_: 3 + 0.5 * a_  # noqa: E731
vec_b = np.array([[4.5, 0.0, 2.0]])
alt_n, baj_n, cerv_n = bajar_margen(alt_b.copy(), cen_b, cont_b(alt_b), cont_b, vec_b, 0.8)
d_n = np.min(np.linalg.norm(np.stack([cerv_n * np.cos(cen_b), cerv_n * np.sin(cen_b), alt_n], 1) - vec_b, axis=1))
ok(d_n >= 0.8 and alt_n.min() >= 0 and (baj_n[np.abs(cen_b) > np.radians(40)] == 0).all() and baj_n.max() > 0,
   'margen en la tronera: baja cerca del vecino hasta 0,8 mm, sin tocar el resto ni bajar del margen más bajo',
   f'{d_n:.2f} mm, bajó hasta {baj_n.max():.1f} mm')
alt_0, baj_0, _ = bajar_margen(alt_b.copy(), cen_b, cont_b(alt_b), cont_b, vec_b, 0.0)
ok((baj_0 == 0).all(), 'contraprueba: con mínimo 0 el margen no se mueve')

# 5b. cortes vacíos debajo del diente (la grilla tiene aire abajo): la preparación no puede quedar vacía
aire = np.zeros((n, n, 12), bool)
cil_aire = np.concatenate([aire, cil], axis=2)
h_aire = np.concatenate([np.full((n, n, 12), -9.0), h], axis=2)
pa = tallar(cil_aire, h_aire, PASO, par)
ok(pa.sum() > 0.5 * p.sum(), 'con aire debajo del diente la preparación no se vacía', f'{pa.sum()} vs {p.sum()} vóxeles')

# 6. lazos: remuestreo equiespaciado, y la costura entre lazos de distinto largo (uno invertido y corrido) tiene
# que usar cada arista de cada lazo exactamente una vez y ninguna otra arista de borde: la tira queda cerrada
t = np.linspace(0, 2 * np.pi, 97, endpoint=False)
circ = np.stack([np.cos(t), np.sin(t), 0 * t], 1) * 3
a = remuestrear_lazo(circ, 60)
pasos = np.linalg.norm(np.diff(np.vstack([a, a[:1]]), axis=0), axis=1)
ok(pasos.std() / pasos.mean() < 0.01, 'remuestreo equiespaciado', f'cv {pasos.std() / pasos.mean():.4f}')
b = np.roll((circ * 0.8 + [0, 0, 1.0])[::-1], 23, axis=0)
f = coser_lazos(a, b)
ar = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
u, cuenta = np.unique(ar, axis=0, return_counts=True)
borde = {tuple(x) for x in u[cuenta == 1]}
esperado = {tuple(sorted((i, (i + 1) % 60))) for i in range(60)} | {tuple(sorted((60 + i, 60 + (i + 1) % 97))) for i in range(97)}
ok(len(f) == 60 + 97 and borde == esperado and (cuenta <= 2).all(),
   'costura: 60 + 97 caras, el borde son exactamente los dos lazos', f'{len(f)} caras, {len(borde)} aristas de borde')

# 7. vía de inserción: media cápsula (cilindro + cúpula, sin retenciones respecto de su eje) inclinada 11°. El eje de
# menor retención tiene que ser el de la cápsula (inclinación y acimut fuera de la grilla de búsqueda); con cono 0 se
# queda en el inicial (contraprueba)
cap = trimesh.creation.capsule(height=6.0, radius=4.0, count=[48, 48])
cap.update_faces(cap.triangles_center[:, 2] > 0.01); cap.remove_unreferenced_vertices()
giro = trimesh.transformations.rotation_matrix(np.radians(11.0), [1.0, 0.55, 0])
cap.apply_transform(giro)
eje_verdad = giro[:3, :3] @ np.array([0, 0, 1.0])
e = eje_de_menor_retencion(cap.face_normals, cap.area_faces, np.array([0, 0, 1.0]))
err = np.degrees(np.arccos(np.clip(e @ eje_verdad, -1, 1)))
ok(err < 2.5, 'vía de inserción: encuentra el eje de una cápsula inclinada 11°', f'{err:.1f}° de error')
ok(retencion(cap.face_normals, cap.area_faces, eje_verdad) < 0.02 * cap.area,
   'respecto de su eje, la cápsula casi no tiene área retentiva',
   f'{retencion(cap.face_normals, cap.area_faces, eje_verdad):.2f} mm² de {cap.area:.0f}')
e0 = eje_de_menor_retencion(cap.face_normals, cap.area_faces, np.array([0, 0, 1.0]), cono_grados=0)
ok(np.allclose(e0, [0, 0, 1]), 'contraprueba: con cono 0 el eje no se mueve')
# 8. meseta: partiendo del eje correcto (retención cero), el eje no se mueve. Es un piso, no la regresión del 25/10
# (el eje que se iba al borde del cono por mejoras de décimas de mm²): esa se ve en datos reales, 016_26 en el banco
derecha = trimesh.creation.capsule(height=6.0, radius=4.0, count=[48, 48])
derecha.update_faces(derecha.triangles_center[:, 2] > 0.01); derecha.remove_unreferenced_vertices()
ed = eje_de_menor_retencion(derecha.face_normals, derecha.area_faces, np.array([0, 0, 1.0]))
ok(np.allclose(ed, [0, 0, 1]), 'meseta: sin retenciones de partida, el eje se queda', f'{np.degrees(np.arccos(np.clip(ed[2], -1, 1))):.1f}°')


# 9. LA COSTURA SIN PLIEGUES (26/10). Un muñón tallado y de marching cubes (cilindro de r 3 con el margen INCLINADO y su
# chamfer, recortado a medio vóxel sobre el margen como en `preparar`: el chamfer arranca casi horizontal y su borde
# sale en escalones que retroceden en ángulo) y una encía
# anular cuyo hueco sigue al margen 0,35 mm por fuera y SUBE 3 mm en dos troneras (como el borde de la segmentación
# que trepa hasta el contacto). Lo pedido: la tira por ángulo + el pelado dejan 0 cruces a ≤ 1 mm del margen, la
# costura cerrada y el margen sobre la malla. Contrapruebas: la cremallera por distancia (la de antes del 26/10) se
# desfasa en las troneras y cruza; sin pelar, los escalones del borde también cruzan.
from skimage.measure import marching_cubes  # noqa: E402

PASO_C, PEND = 0.08, 0.5
zm_c = lambda x: PEND * x  # noqa: E731  (altura del margen: plano inclinado)
gx_ = np.arange(-4.0, 4.0 + 1e-9, PASO_C)
gz_ = np.arange(-3.5, 6.0 + 1e-9, PASO_C)
Xc, Yc, Zc = np.meshgrid(gx_, gx_, gz_, indexing='ij')
munon_vox = tallar((Xc ** 2 + Yc ** 2 <= 3.0 ** 2) & (Zc <= 5.0), Zc - zm_c(Xc), PASO_C, Parametros(paso_mm=PASO_C))
vv, ff, _, _ = marching_cubes(np.pad(munon_vox, 1).astype(np.float32), 0.5, spacing=(PASO_C,) * 3)
pm = trimesh.Trimesh(vv - PASO_C + [gx_[0], gx_[0], gz_[0]], ff, process=True)
pm.update_faces((pm.vertices[:, 2] - zm_c(pm.vertices[:, 0]))[pm.faces].min(1) > 0.5 * PASO_C)
pm.remove_unreferenced_vertices()
pm = mayor_componente(pm)
borde0 = pm.vertices[_bordes_ordenados(pm.faces)[0]]
th0 = np.arctan2(borde0[:, 1], borde0[:, 0])
retrocesos = int((np.diff(np.unwrap(th0)) * np.sign(np.unwrap(th0)[-1] - np.unwrap(th0)[0]) < 0).sum())


def encia(nt=160, radios=(3.35, 3.6, 4.0, 5.0, 7.0)):
    """Anillo de encía: el lazo interior sigue al margen y sube 3 mm en dos troneras (±25° alrededor de 0° y 180°); el
    exterior, corrido 1 mm en +X (como el borde del escaneo, que no está centrado en la pieza)."""
    t = np.linspace(-np.pi, np.pi, nt, endpoint=False)
    tronera = 3.0 * np.clip(1 - np.minimum(np.abs(t), np.pi - np.abs(t)) / np.radians(25), 0, None)
    V, F = [], []
    for k, r in enumerate(radios):
        sube = tronera * (1 - k / (len(radios) - 1))
        x = r * np.cos(t) + (1.0 if k == len(radios) - 1 else 0.0)
        V.append(np.stack([x, r * np.sin(t), zm_c(x) - 0.05 + sube], 1))
    V = np.vstack(V)
    for k in range(len(radios) - 1):
        for i in range(nt):
            a, b, c, d = k * nt + i, k * nt + (i + 1) % nt, (k + 1) * nt + i, (k + 1) * nt + (i + 1) % nt
            F += [[a, c, b], [b, c, d]]
    return trimesh.Trimesh(V, np.array(F), process=False)


resto = encia()
hueco_c = min(_bordes_ordenados(resto.faces), key=lambda l: np.linalg.norm(resto.vertices[l, :2].mean(0)))
ok(retrocesos > 10, 'el borde del muñón de marching cubes retrocede en ángulo (el caso que hay que coser)', f'{retrocesos}')


def cremallera_por_distancia(a, b):
    """La costura de antes del 26/10: avanza el lazo cuya próxima arista queda más corta."""
    def ccw(p):
        x, y = p[:, 0], p[:, 1]
        return p if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() > 0 else p[::-1]
    ia = np.arange(len(a)) if ccw(a) is a else np.arange(len(a))[::-1]
    ib = np.arange(len(b)) if ccw(b) is b else np.arange(len(b))[::-1]
    ib = np.roll(ib, -int(np.argmin(np.linalg.norm(b[ib] - a[ia[0]], axis=1))))
    n, m = len(ia), len(ib)
    caras, i, j = [], 0, 0
    while i < n or j < m:
        ai, ai1, bj, bj1 = a[ia[i % n]], a[ia[(i + 1) % n]], b[ib[j % m]], b[ib[(j + 1) % m]]
        if j >= m or (i < n and np.linalg.norm(ai1 - bj) <= np.linalg.norm(ai - bj1)):
            caras.append([ia[i % n], ia[(i + 1) % n], len(a) + ib[j % m]]); i += 1
        else:
            caras.append([ia[i % n], len(a) + ib[(j + 1) % m], len(a) + ib[j % m]]); j += 1
    return np.array(caras)


def cruces_tira(coser):
    """Pares cruzados de la tira (contra sí misma y contra el muñón), con los vértices compartidos."""
    lazo = _bordes_ordenados(pm.faces)[0]
    a, b = resto.vertices[hueco_c], pm.vertices[lazo]
    tf = coser(a, b)
    V = np.vstack([a, pm.vertices])
    F = np.vstack([pm.faces + len(a), np.r_[np.arange(len(a)), len(a) + lazo][tf]])
    return autointersecciones(V, F)['pares'], tf


c_dist, _ = cruces_tira(cremallera_por_distancia)
c_ang, tf_ang = cruces_tira(coser_lazos)
ok(c_dist > 0, 'contraprueba: la cremallera por distancia se desfasa en las troneras y cruza', f'{c_dist} pares')
ok(c_ang < c_dist, 'la cremallera por ángulo cruza menos', f'{c_ang} pares')
ok(c_ang > 0, 'contraprueba: sin pelar, los escalones del borde todavía cruzan', f'{c_ang} pares')
prep_c, pm_c, borde_c, hecho_c = coser_al_hueco(resto, pm, np.eye(4))
margen_c = remuestrear_lazo(borde_c, 240)
cruces_c = cruces_junto_al_margen(prep_c.vertices, prep_c.faces, margen_c)
ok(cruces_c == 0, 'costura con pelado: 0 cruces a ≤ 1 mm del margen',
   f"{cruces_c} · {hecho_c['vueltas']} vueltas, {hecho_c['vertices_pelados_muñon']} vértices del muñón pelados")
ar = np.sort(prep_c.faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
u, cuenta = np.unique(ar, axis=0, return_counts=True)
abiertas = u[cuenta == 1]
cerca_m = np.linalg.norm(prep_c.vertices[abiertas].mean(1)[:, :2], axis=1) < 4.5
ok(not cerca_m.any() and (cuenta <= 2).all(), 'la costura queda cerrada (sólo el borde exterior de la encía)',
   f'{int(cerca_m.sum())} aristas abiertas adentro')
ok(trimesh.proximity.closest_point(prep_c, margen_c)[1].max() < 1e-9, 'el margen (borde del muñón pelado) está sobre la malla')
dz = np.abs(borde_c[:, 2] - zm_c(borde_c[:, 0]))
ok(dz.max() < 3 * PASO_C, 'el pelado corre el margen a lo sumo unos vóxeles', f'máx {dz.max() * 1000:.0f} µm del margen pedido')

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
