"""Prueba de la cresta de `protesis_total` contra DATOS REALES: modelos de yeso de arcadas desdentadas escaneados, con
cada punto etiquetado a mano por los autores: «Dataset for CDMB-SegNet», Mendeley Data, 2023, DOI 10.17632/fpj8vbpw37.1,
licencia CC BY 4.0 (sólo se lee, en la máquina local; no se copia al repositorio ni a los videos). Etiquetas: 0 el zócalo del modelo, 1 la banda del reborde que soporta la prótesis, 2 el paladar, 3 la línea
entre el reborde y el paladar.

Cada arco son 8192 puntos con su normal, en la posición «vertical» del dataset (oclusal hacia +Z). La superficie de
arriba se triangula en planta (los puntos que miran arriba y son los más altos de su lugar). Se mide:
- que la cresta, donde la encuentra, caiga sobre el reborde y no sobre el paladar (lo que pasaba con la versión anterior,
  que se guiaba por el contorno del escaneo: en un modelo el zócalo es redondo);
- que, donde no la encuentra, se NIEGUE (no invente una);
- que el montaje y la encía del puente anden sobre un reborde real."""
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import protesis_total as pt  # noqa: E402

FALLAS = 0


def ok(c, que, detalle=""):
    global FALLAS
    print(("OK    " if c else "FALLA ") + que + (f"  → {detalle}" if detalle else ""))
    if not c:
        FALLAS += 1


DS = os.path.expanduser("~/Desktop/datasets/mendeley_cdmb_segnet/8192_Point_upright_position/TXT/Val")
ARCOS = sorted(glob.glob(os.path.join(DS, "*.txt")))[:40]
FU = "prueba: cotas de ejemplo para medir la geometría, no de un paciente"


def superficie(f):
    """La superficie de arriba del modelo como malla: Delaunay en planta sin las aristas de 3 mm o más (los huecos entre
    puntos lejanos), orientada hacia la boca, la pieza más grande."""
    import trimesh
    from scipy.spatial import Delaunay, cKDTree

    a = np.loadtxt(f)
    P, N, L = a[:, :3], a[:, 3:6], a[:, 6].astype(int)
    t = cKDTree(P[:, :2])
    alto = np.array([P[t.query_ball_point(p[:2], 1.5), 2].max() for p in P])
    sel = (N[:, 2] > -0.1) & (P[:, 2] > alto - 2.5)
    Q, Ls = P[sel], L[sel]
    tri = Delaunay(Q[:, :2]).simplices
    lado = np.max([np.linalg.norm(Q[tri[:, i]] - Q[tri[:, (i + 1) % 3]], axis=1) for i in range(3)], axis=0)
    m = trimesh.Trimesh(Q, tri[lado < 3.0], process=True)
    if (m.face_normals[:, 2] * m.area_faces).sum() < 0:
        m.invert()
    m = max(m.split(only_watertight=False, repair=False), key=lambda x: x.area)
    return np.asarray(m.vertices), np.asarray(m.faces), Q, Ls


ok(len(ARCOS) == 40, f"40 arcos de validación del dataset en {DS}", str(len(ARCOS)))
from scipy.spatial import cKDTree  # noqa: E402

bien, paladar, sin, primero = 0, [], 0, None
for f in ARCOS:
    V, F, Q, Ls = superficie(f)
    try:
        cr = pt.cresta(V, F, pt.eje_del_reborde(V, F))
    except ValueError as e:
        ok("no se encuentra el reborde" in str(e) or "despareja" in str(e),
           f"{os.path.basename(f)[:18]}: sin cresta, se niega", str(e)[:60])
        sin += 1
        continue
    lab = np.bincount(Ls[cKDTree(Q).query(cr["puntos"])[1]], minlength=4) / len(cr["puntos"])
    if lab[2] > 0.2:
        paladar.append(os.path.basename(f)[:18])
    else:
        bien += 1
        lado = cr["lado"]
        corto = min(np.linalg.norm(np.diff(cr["puntos_l"][lado == sg, :2], axis=0), axis=1).sum() for sg in (-1, 1))
        if primero is None or corto > primero[2]:              # para el montaje: el de la cresta más larga
            primero = (V, F, corto)
hallada = bien + len(paladar)
ok(hallada >= 30, "la cresta se encuentra en al menos 30 de los 40 arcos (en los otros se niega y pide marcarla)",
   f"{hallada} de 40 ({sin} se niegan)")
ok(len(paladar) <= 1, "y, donde se encuentra, sobre el reborde: a lo sumo un arco con más del 20 % en el paladar",
   f"{bien} sobre el reborde; en el paladar: {paladar}")

# el montaje y la encía del puente sobre el primer reborde real donde se encuentra la cresta
V, F, _ = primero
eje = pt.eje_del_reborde(V, F)
cm = pt.CotasMontaje(altura_anterior_mm=14.0, altura_posterior_mm=11.0, adelante_anterior_mm=2.0, fuente=FU)
r = pt.montar(V, F, eje, "superior", cm, piezas=[1, 2, 3, 4, 5, 6])
ok(len(r["piezas"]) == 12, "montaje sobre un reborde real: 12 piezas", str(sorted(r["piezas"])))
cr = pt.cresta(V, F, eje)
cen = np.array([cr["marco"] @ q["V"].mean(axis=0) for q in r["piezas"].values()])[:, :2]
dc = cKDTree(cr["puntos_l"][:, :2]).query(cen)[0]
ok(np.median(dc) < 3.0, "los dientes, sobre la cresta (mediana de sus centros en planta)", f"{np.median(dc):.2f} mm")

import encia_puente as ep  # noqa: E402
e = ep.disenar(V, F, eje, {f_: {"V": q["V"], "F": q["F"]} for f_, q in r["piezas"].items()}, ep.CotasEncia(3.0, 1.0, FU))
sep = e["medido"]["separacion"]
ok(e["estanca"] and e["medido"]["pedazos"] == 1 and sep is not None and sep["min_mm"] >= 0.9,
   "la encía del puente sobre el reborde real: una pieza cerrada, a 1 mm del reborde",
   f"separación mín {sep['min_mm'] if sep else None} mm · {e['volumen_mm3']} mm³")

print("TODO OK" if FALLAS == 0 else f"{FALLAS} FALLAS")
sys.exit(1 if FALLAS else 0)
