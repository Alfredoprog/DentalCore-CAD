"""El scanbody alineado contra formas de valor conocido: un scanbody en D (cilindro con la cara plana de antirrotación)
puesto con una pose conocida sobre una encía plana, con ruido de escaneo. Se recupera la pose; el scanbody equivocado
no coincide; uno de revolución da plataforma y eje pero avisa que el giro no está determinado."""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scanbody import alinear  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


rng = np.random.default_rng(3)
def prisma(xy, alto):
    """El prisma de la planta convexa `xy` (en orden antihorario) de z 0 a alto, cerrado, con caras de ≤ 0,3 mm."""
    n = len(xy)
    V = np.r_[np.c_[xy, np.zeros(n)], np.c_[xy, np.full(n, alto)], [[*xy.mean(0), 0], [*xy.mean(0), alto]]]
    F = []
    for i in range(n):
        j = (i + 1) % n
        F += [[i, j, n + j], [i, n + j, n + i], [2 * n, j, i], [2 * n + 1, n + i, n + j]]
    return trimesh.remesh.subdivide_to_size(V, np.array(F), max_edge=0.3)
def scanbody_d(r=2.5, alto=10.0, plano_x=1.9, n=96):
    """Cilindro r con la cara plana en x = plano_x (antirrotación), de z 0 (plataforma) a alto, cerrado."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    xy = np.c_[np.minimum(r * np.cos(a), plano_x), r * np.sin(a)]
    return prisma(xy, alto)
def escaneo(Vsb, Fsb, R, t, ruido=0.0):
    """La encía plana (z = 2 en el marco del escaneo, tapa lo de abajo del scanbody) + la parte del scanbody por encima."""
    m = trimesh.Trimesh(Vsb @ R.T + t, Fsb, process=True)
    arriba = m.vertices[m.faces].min(1)[:, 2] > 2.0
    sb = trimesh.Trimesh(m.vertices, m.faces[arriba], process=True)
    xs = np.arange(-12, 12.01, 0.3); X, Y = np.meshgrid(xs + t[0], xs + t[1], indexing="ij")
    Vg = np.c_[X.ravel(), Y.ravel(), np.full(X.size, 2.0)]
    k = len(xs); idx = np.arange(k * k).reshape(k, k)
    Fg = np.r_[np.c_[idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()],
               np.c_[idx[:-1, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()]]
    g = trimesh.Trimesh(Vg, Fg, process=False)
    V = np.vstack([sb.vertices, g.vertices]); F = np.vstack([sb.faces, g.faces + len(sb.vertices)])
    V = V + rng.normal(0, ruido, V.shape) if ruido else V
    return V, F
def rot(eje, ang):
    e = np.asarray(eje, float); e /= np.linalg.norm(e)
    return trimesh.transformations.rotation_matrix(np.radians(ang), e)[:3, :3]
Vsb, Fsb = scanbody_d()
R = rot([1, 0.3, 0], 10) @ rot([0, 0, 1], 37)
t = np.array([5.0, -3.0, 0.5])
V, F = escaneo(Vsb, Fsb, R, t, ruido=0.01)
plat = {"punto": [0, 0, 0], "eje": [0, 0, 1], "fuente": "prueba: el STL tiene la plataforma en el origen y el eje en +Z"}
clic = R @ [0, 0, 10] + t + R @ [0.4, 0.3, 0]          # en la punta, corrido del centro
r = alinear(V, F, Vsb, Fsb, clic, plat, 0.05, "prueba (no clínica)", recorte_mm=2.0)
e_p = float(np.linalg.norm(np.array(r["plataforma"]) - t))
e_e = float(np.degrees(np.arccos(np.clip(np.array(r["eje"]) @ (R @ [0, 0, 1]), -1, 1))))
Rr = np.array(r["matriz"])[:3, :3]
e_g = float(np.degrees(np.arccos(np.clip((Rr @ [1, 0, 0]) @ (R @ [1, 0, 0]), -1, 1))))
ok(r["aprueba"] and r["giro_determinado"] and e_p < 0.01 and e_e < 0.1 and e_g < 1.0 and r["coincidencia"]["p95_mm"] < 0.03,
   "scanbody en D inclinado 10° y girado 37°, ruido 10 µm: plataforma, eje y giro recuperados",
   f"plataforma {1000 * e_p:.1f} µm · eje {e_e:.3f}° · giro {e_g:.2f}° · p95 {r['coincidencia']['p95_mm']} mm")
Vw, Fw = scanbody_d(r=3.0, plano_x=2.3)
rw = alinear(V, F, Vw, Fw, clic, plat, 0.05, "prueba (no clínica)", recorte_mm=2.0)
ok(not rw["aprueba"] and rw["coincidencia"]["p95_mm"] > 0.2 and any("no coincide" in x for x in rw["avisos"]),
   "contraprueba: el scanbody equivocado (r 3 en vez de 2,5) no coincide y no aprueba", f"p95 {rw['coincidencia']['p95_mm']} mm")
Vc, Fc = scanbody_d(plano_x=9.0)
V2, F2 = escaneo(Vc, Fc, R, t, ruido=0.01)
rc = alinear(V2, F2, Vc, Fc, clic, plat, 0.05, "prueba (no clínica)", recorte_mm=2.0)
ok(not rc["giro_determinado"] and np.linalg.norm(np.array(rc["plataforma"]) - t) < 0.01
   and any("giro" in x for x in rc["avisos"]),
   "de revolución: plataforma y eje sí, y avisa que el giro no está determinado",
   f"plataforma {1000 * np.linalg.norm(np.array(rc['plataforma']) - t):.1f} µm")


def falla(**k):
    try:
        k = {"punto": clic, "plataforma": plat, "tolerancia_mm": 0.05, "fuente_tolerancia": "prueba", **k}
        alinear(V, F, Vsb, Fsb, k.pop("punto"), **k)
    except ValueError as e:
        return str(e)
    return ""


_costado = R @ [2.5 * np.cos(2.0), 2.5 * np.sin(2.0), 6.0] + t       # en la pared del cilindro, no en la punta
ok("costado" in falla(punto=_costado), "un clic en el costado del scanbody se rechaza (el arranque saldría acostado)")
ok("fuente" in falla(plataforma={"punto": [0, 0, 0], "eje": [0, 0, 1]}) and "fuente" in falla(fuente_tolerancia="")
   and "recorte" in falla(recorte_mm=9.5),
   "se niega sin la fuente de la plataforma o de la tolerancia, o con un recorte que no deja scanbody")

sys.exit(1 if fallos else 0)
