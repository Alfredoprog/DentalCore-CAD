"""Prueba de `puente.adaptar_base`: la base del póntico llevada a la separación pedida de la encía.

Analítica: un póntico elipsoide (8 × 7 × 7 mm, la base en z = 1,5) sobre un reborde plano (z = 0) y sobre uno curvo (un
cilindro de radio 8 a lo largo de la arcada, la cresta en z = 0). Con +0,5 la base tiene que quedar a 0,5 (mediana y
p10, medida con `puente.base_sobre_encia`, la misma medida del puente); con −0,5 se mete 0,5 (el ovoide). Lo que está
más de `banda_mm` por encima de la base y lo que está junto a los vecinos no se mueve. Contrapruebas: adaptada a una separación y medida contra otra, y sin adaptar.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import puente  # noqa: E402

FALLAS = []


def ok(cond, que, dato=""):
    print(("OK    " if cond else "FALLA ") + que + (f"  → {dato}" if dato != "" else ""))
    if not cond:
        FALLAS.append(que)


pon = trimesh.creation.icosphere(subdivisions=5, radius=1.0)
Vp, Fp = pon.vertices * [4.0, 3.5, 3.5] + [0, 0, 5.0], pon.faces
EJE, CEN, HUECO = np.array([0, 0, 1.0]), np.array([0, 0, 5.0]), 8.0
plano = trimesh.creation.box([30, 30, 2]).subdivide_to_size(0.5)
plano.apply_translation([0, 0, -1])
curvo = trimesh.creation.cylinder(radius=8, height=30, sections=128).subdivide_to_size(0.8)
curvo.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
curvo.apply_translation([0, 0, -8])

m0 = trimesh.Trimesh(Vp, Fp, process=False)
P = Vp - CEN
lat = np.linalg.norm(P[:, :2], axis=1)
base = (lat < HUECO / 2 - 1.5) & (m0.vertex_normals @ EJE < -0.2)
quieto = (Vp[:, 2] > Vp[base, 2].max() + 2.0) | (lat >= HUECO / 2)

for nombre, enc in (("plano", plano), ("curvo", curvo)):
    for sep in (0.5, -0.5):
        Vn = puente.adaptar_base(Vp, Fp, enc.vertices, enc.faces, EJE, CEN, HUECO, sep)
        med, av = puente.base_sobre_encia(Vn, Fp, enc.vertices, enc.faces, EJE, CEN, HUECO, sep)
        mn = trimesh.Trimesh(Vn, Fp, process=False)
        ok(abs(med["separacion_mediana_mm"] - sep) < 0.02 and abs(med["separacion_p10_mm"] - sep) < 0.05 and not av,
           f"reborde {nombre}, separación {sep:+}: la base queda a lo pedido (mediana y p10), sin avisos",
           f"{med['separacion_mediana_mm']:.3f} / p10 {med['separacion_p10_mm']:.3f} · {av}")
        if sep < 0:
            ok(abs(med["penetracion_max_mm"] - 0.5) < 0.05, f"reborde {nombre}: el ovoide se mete 0,5 y no más",
               f"{med['penetracion_max_mm']:.3f}")
        ok(np.abs(Vn[quieto] - Vp[quieto]).max() < 1e-9, f"reborde {nombre}, {sep:+}: arriba de la banda y junto a los vecinos no se mueve")
        ok(mn.is_watertight and mn.volume > 0 and (mn.face_normals * m0.face_normals).sum(1).min() > 0,
           f"reborde {nombre}, {sep:+}: sigue cerrado y ninguna cara se dio vuelta")

V5 = puente.adaptar_base(Vp, Fp, plano.vertices, plano.faces, EJE, CEN, HUECO, 0.5)
_, av = puente.base_sobre_encia(V5, Fp, plano.vertices, plano.faces, EJE, CEN, HUECO, -0.5)
ok(any("no a los" in x for x in av), "contraprueba: adaptada a +0,5 y medida contra −0,5 (el ovoide), la medida lo dice", av[:1])
_, av0 = puente.base_sobre_encia(Vp, Fp, plano.vertices, plano.faces, EJE, CEN, HUECO, 0.5)
ok(any("no apoya" in x for x in av0), "contraprueba: sin adaptar (a 1,5 mm) dice que no apoya", av0[:1])

print("TODO OK" if not FALLAS else f"{len(FALLAS)} FALLAS")
sys.exit(1 if FALLAS else 0)
