"""Prueba de la forma «Natural» de la biblioteca (`biblioteca_coronas.construir_natural`): los 14 maestros de Dundee
(CC BY 4.0, con raíz, en su arcada) a 28 coronas en el marco de la biblioteca.

Lo que se comprueba: las 28 cerradas después de Draco; el ancho mesiodistal y el alto de la corona los de Wheeler
(antes de simplificar); el error del simplificado; el lado derecho espejo exacto del izquierdo; y la ORIENTACIÓN por
anatomía, no por parecido con otra biblioteca: en el primer premolar superior la depresión del tercio cervical está
del lado mesial y la punta de la cúspide vestibular corrida a distal (Wheeler), y en el central superior la cara
vestibular es la convexa. Sin los maestros en datasets no corre (son datos, no van al repo). Simplifica con pymeshlab:
corre con el entorno que arma la biblioteca (`datasets/biblioteca_propia/.venv312`), no con el del Motor.
"""
import json
import os
import sys
import tempfile

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import biblioteca_coronas as bc  # noqa: E402

MAESTROS = os.path.expanduser("~/Desktop/datasets/biblioteca_natural_dundee/v04/Maestros_OBJ")
FALLAS = []


def ok(cond, que, dato=""):
    print(("OK    " if cond else "FALLA ") + que + (f"  → {dato}" if dato != "" else ""))
    if not cond:
        FALLAS.append(que)


if not os.path.isdir(MAESTROS):
    print(f"(sin los maestros de Dundee en {MAESTROS}: no corre)")
    sys.exit(0)

ms = bc._maestros_dundee(MAESTROS)
centros = {f: m.vertices.mean(0) for f, m in ms.items()}
ok(len(ms) == 14 and all(m.is_watertight for m in ms.values()), "los 14 maestros son sólidos cerrados")

# medidas de Wheeler, antes de simplificar
med = {}
for f, m in ms.items():
    cr, d = bc.corona_natural(m, f, centros)
    md_w, alto_w, _ = bc.WHEELER["superior" if f < 30 else "inferior"][f % 10]
    med[f] = (cr, d, md_w, alto_w)
ok(all(abs(d["md_mm"] - mw) < 0.05 and abs(d["alto_mm"] - aw) < 0.05 for _, d, mw, aw in med.values()),
   "las 14 coronas con el ancho mesiodistal y el alto de Wheeler",
   {f: (d["md_mm"], d["alto_mm"]) for f, (_, d, _, _) in med.items()})
ok(all(cr.is_watertight and cr.volume > 0 for cr, *_ in med.values()), "las 14 coronas cortadas son sólidos cerrados")
largo = {f: round(d["maestro_largo_mm"] / d["wheeler_largo_mm"], 2) for f, (_, d, _, _) in med.items()}
ok(all(0.8 < x < 1.15 for x in largo.values()), "con esa escala el diente entero mide lo de Wheeler (±15 %)", largo)

# la orientación, por anatomía
cr24 = med[24][0]
V = cr24.vertices
from scipy.spatial import ConvexHull  # noqa: E402


def hundido(cr, frac, eje, lado):
    """Lo más hundido de la sección a `frac` del alto, respecto de su cápsula convexa, del lado `lado` del `eje` (0 = X
    mesiodistal, 1 = Y vestíbulo-lingual)."""
    V_ = cr.vertices
    z0, z1 = V_[:, 2].min(), V_[:, 2].max()
    sec = trimesh.Trimesh(V_, cr.faces, process=False).section([0, 0, 1], [0, 0, z0 + frac * (z1 - z0)])
    P = np.vstack(list(sec.discrete))[:, :2]
    h = P[ConvexHull(P).vertices]
    hh = np.r_[h, h[:1]]
    c = P.mean(0)
    sel = (P[:, eje] - c[eje]) * lado > 0.3 * np.ptp(P[:, eje]) / 2
    def cruz(a, b):
        return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
    d = np.min([np.abs(cruz(hh[i + 1] - hh[i], P[sel] - hh[i])) / np.linalg.norm(hh[i + 1] - hh[i])
                for i in range(len(h))], axis=0)
    return float(d.max())


mes, dis = hundido(cr24, 0.15, 0, 1), hundido(cr24, 0.15, 0, -1)
punta = float(V[np.argmax(V[:, 2]), 0] - (V[:, 0].max() + V[:, 0].min()) / 2)
ok(mes > 2 * dis and punta < 0, "24: la depresión cervical del lado mesial (+X) y la punta vestibular corrida a distal",
   f"mesial {mes:.3f} · distal {dis:.3f} · punta {punta:+.2f}")
cr21 = med[21][0]
lin, ves = hundido(cr21, 0.6, 1, 1), hundido(cr21, 0.6, 1, -1)
ok(lin > 2 * ves, "21: la fosa lingual cóncava del lado +Y (lingual en el cuadrante 2) y la cara vestibular convexa (−Y)",
   f"lingual {lin:.3f} · vestibular {ves:.3f}")

# la biblioteca entera
try:
    import pymeshlab  # noqa: F401
except ImportError:                        # el entorno del Motor no lo trae: lo de arriba sí se midió, esto no
    print("(sin pymeshlab: armar las 28 no corre con este entorno; correla con datasets/biblioteca_propia/.venv312)")
    print("TODO OK (sin armar la biblioteca)" if not FALLAS else f"{len(FALLAS)} FALLAS: {FALLAS}")
    sys.exit(1 if FALLAS else 0)
dest = tempfile.mkdtemp(prefix="natural_")
man = bc.construir_natural(MAESTROS, dest)
cor = {e["fdi"]: e for e in man["coronas"]}
ok(sorted(cor) == sorted([*range(11, 18), *range(21, 28), *range(31, 38), *range(41, 48)]), "28 coronas, sin terceros molares")
import DracoPy  # noqa: E402
cerr = []
for fdi in cor:
    d = DracoPy.decode(open(os.path.join(dest, f"corona_{fdi}.drc"), "rb").read())
    cerr.append(trimesh.Trimesh(np.asarray(d.points, float), np.asarray(d.faces), process=True).is_watertight)
ok(all(cerr), "las 28 siguen cerradas después de Draco")
ok(max(e["error_mm"] for e in cor.values()) <= 0.03 and max(e["agujas"] for e in cor.values()) == 0,
   "el simplificado se aparta ≤ 0,03 mm y sin agujas", max(e["error_mm"] for e in cor.values()))
d11 = DracoPy.decode(open(os.path.join(dest, "corona_11.drc"), "rb").read())
d21 = DracoPy.decode(open(os.path.join(dest, "corona_21.drc"), "rb").read())
from scipy.spatial import cKDTree  # noqa: E402
P11, P21 = np.asarray(d11.points, float), np.asarray(d21.points, float) * [1, -1, 1]
ok(cKDTree(P21).query(P11)[0].max() < 0.1, "el 11 es el espejo del 21 (−Y)", f"{cKDTree(P21).query(P11)[0].max():.3f} mm")
ok("Dundee" in man["origen"] and "CC BY" in man["origen"] and man["marco"] == bc.MARCO,
   "el manifiesto nombra la fuente y la licencia, con el marco de la biblioteca")

# negativa: falta un maestro
falta = tempfile.mkdtemp()
for a in os.listdir(MAESTROS):
    if not a.startswith("26_"):
        os.symlink(os.path.join(MAESTROS, a), os.path.join(falta, a))
try:
    bc._maestros_dundee(falta)
    ok(False, "sin el 26 se niega")
except ValueError as e:
    ok("faltan" in str(e), "sin el 26 se niega", str(e)[:60])

print("TODO OK" if not FALLAS else f"{len(FALLAS)} FALLAS: {FALLAS}")
sys.exit(1 if FALLAS else 0)
