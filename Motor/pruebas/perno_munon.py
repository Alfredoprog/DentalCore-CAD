"""El perno muñón contra una raíz de valor conocido.

La raíz es un cilindro de radio 3,5 (eje z) con el margen en z = 0 (un círculo de radio 3,5), sobre una losa de encía en
z = −2, con un conducto cónico de radio 0,8 en z = 0 a 0,6 en z = −9. Muñón de alto 5, convergencia total 6°, retiro 1,2;
cemento 0,05.

1 · Raíz cortada al ras (sin férula). Lo que se sabe: el perno mide 9 desde el margen (menos el cemento del fondo); el
diámetro a 1 mm del margen es 2·(0,778 − 0,05) = 1,456; el muñón mide 5 de alto con radio 3,5 − 1,2 = 2,3 en la base y
6° de convergencia; nada entra en la raíz + cemento; la férula es 0 y lo avisa (contraprueba de la 2).
2 · La misma raíz con una pared de 1,5 mm de alto y 1 mm de espesor arriba del margen (la férula): mide 1,5 en todos
los sectores y no avisa; el muñón no entra en la pared.
3 · Contrapruebas: raíz de 12 mm → quedan 3 de sellado y avisa; de 15 → 6 y no avisa; un conducto de 3 mm con muñón de
5 avisa perno corto; con cemento 0 el cemento medido baja a menos de un vóxel; sin fuente no se diseña.
4 · Caso real (ProsthoObjects3D, escaneo 18, CC BY 4.0): una preparación para endocorona en el 16, con la cámara pulpar
abierta. No es un conducto (el escáner intraoral no llega a un conducto desobturado): la «raíz» es la cámara, y lo que
se prueba es que con un escaneo real la pieza sale cerrada, de una pieza y sin entrar al diente.
"""
import os
import sys

import time

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from perno_munon import Criterios, Munon, Perno, disenar  # noqa: E402

fallos = 0
BANCO = "medidas de banco de prueba, NO clínicas"
PASO = 0.05


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""), flush=True)
    if not c:
        fallos += 1


def raiz(ferula=0.0, hondo=9.0):
    r = trimesh.creation.cylinder(radius=3.5, height=15 + ferula, sections=256)
    r.apply_translation([0, 0, (ferula - 15) / 2])
    losa = trimesh.creation.box(extents=[30, 30, 4])
    losa.apply_translation([0, 0, -4.0])
    r = losa.union(r)                 # la encía primero: unida después, rellenaba el conducto entre z = −6 y −2
    if ferula > 0:
        hueco = trimesh.creation.cylinder(radius=2.5, height=ferula + 1, sections=256)
        hueco.apply_translation([0, 0, ferula / 2 + 0.5])
        r = r.difference(hueco)
    # el conducto: un cono truncado de radio 0,8 (z = 0) a 0,6 (z = −hondo), y apenas por arriba para que abra
    a = np.linspace(0, 2 * np.pi, 128, endpoint=False)
    arriba = np.c_[0.8 * np.cos(a), 0.8 * np.sin(a), np.full(128, 0.3)]
    abajo = np.c_[0.6 * np.cos(a), 0.6 * np.sin(a), np.full(128, -hondo)]
    return r.difference(trimesh.convex.convex_hull(np.vstack([arriba, abajo]))).subdivide_to_size(0.3)


ang = np.linspace(0, 2 * np.pi, 120, endpoint=False)
MARGEN = np.c_[3.5 * np.cos(ang), 3.5 * np.sin(ang), np.zeros(120)]
EJE = [0, 0, 1.0]
CRIT = Criterios(1.5, 4.0, BANCO)


def correr(malla, perno=0.05, raiz_mm=None, fuente=BANCO):
    t = time.time()
    try:
        return disenar(malla.vertices, malla.faces, MARGEN, Perno(perno, fuente), Munon(5.0, 6.0, 1.2, fuente), CRIT,
                       raiz_mm=raiz_mm, eje=EJE, paso=PASO)
    finally:
        print(f"  (diseño en {time.time() - t:.0f} s)", flush=True)


def holgura(r, ferula=0.0, hondo=9.0):
    """La distancia más chica de la pieza a la raíz, ANALÍTICA (sin la malla de la raíz): en el conducto, el radio del
    cono menos el del punto; en el fondo, la altura sobre −hondo; sobre la cara de la raíz (fuera del conducto), la altura
    sobre z = 0; junto a la pared de la férula, 2,5 menos el radio. Negativa = adentro de la raíz."""
    P = np.asarray(trimesh.Trimesh(r["V"], r["F"]).sample(40000))
    rho, z = np.linalg.norm(P[:, :2], axis=1), P[:, 2]
    rc = 0.6 + 0.2 * (z + hondo) / (0.3 + hondo)
    h = np.full(len(P), np.inf)
    en = z < 0
    h[en] = np.minimum(rc[en] - rho[en], z[en] + hondo)
    cara = (z >= 0) & (rho > 0.8)
    h[cara] = np.minimum(h[cara], z[cara])
    if ferula > 0:
        pared = (z >= 0) & (z < ferula)
        h[pared] = np.minimum(h[pared], 2.5 - rho[pared])
    return float(h.min())


# 1 · SIN FÉRULA
R0 = raiz(0.0)
r = correr(R0, raiz_mm=15.0)
m = r["medidas"]
print(m, flush=True)
ok(abs(m["largo_perno_mm"] - (9 - 0.05)) <= PASO + 0.02, "el perno mide 9 − 0,05 desde el margen", f"{m['largo_perno_mm']}")
ok(abs(m["diametro_entrada_mm"] - 1.456) <= 2 * PASO, "el diámetro a 1 mm del margen es 2·(0,778 − 0,05) = 1,456",
   f"{m['diametro_entrada_mm']}")
ok(abs(m["diametro_fondo_mm"] - 2 * (0.6 + 0.2 / 9 * 1 - 0.05)) <= 2 * PASO, "el diámetro a 1 mm del fondo es 2·(0,622 − 0,05)",
   f"{m['diametro_fondo_mm']}")
ok(abs(m["alto_munon_mm"] - 5.0) <= PASO, "el muñón mide 5 de alto", f"{m['alto_munon_mm']}")
ok(abs(m["convergencia_grados"] - 6.0) <= 1.0, "la convergencia total medida es 6°", f"{m['convergencia_grados']}")
ok(abs(m["cemento_minimo_mm"] - 0.05) <= 0.03, "el cemento real es 0,05", f"{m['cemento_minimo_mm']}")
h = holgura(r)
ok(abs(h - 0.05) <= 0.03, "la holgura analítica a la raíz es el cemento (0,05): nada entra", f"{h:.3f}")
ok(m["ferula_min_mm"] <= PASO and any("férula" in a for a in r["avisos"]), "sin férula: mide 0 y avisa",
   f"{m['ferula_min_mm']} · {r['avisos']}")
ok(m["cerrada"] and m["piezas"] == 1, "una pieza cerrada", f"{m['piezas']} piezas")
ok(abs(m["sellado_apical_mm"] - (15 - 8.95)) <= PASO and not any("sellado" in a for a in r["avisos"]),
   "raíz de 15: quedan 15 − 8,95 = 6,05 de sellado y no avisa", f"{m['sellado_apical_mm']}")
P = trimesh.Trimesh(r["V"], r["F"]).vertices
base = P[(P[:, 2] > 0.5) & (P[:, 2] < 0.6)]
rb = float(np.linalg.norm(base[:, :2], axis=1).max())
ok(abs(rb - (2.3 - 0.55 * np.tan(np.radians(3)))) <= 2 * PASO, "el muñón arranca 1,2 adentro del margen (radio 2,3)",
   f"{rb:.3f}")

# 2 · CON FÉRULA DE 1,5
R1 = raiz(1.5)
r = correr(R1)
m = r["medidas"]
ok(abs(m["ferula_min_mm"] - 1.5) <= PASO and abs(m["ferula_mediana_mm"] - 1.5) <= PASO,
   "con la pared de 1,5: la férula mide 1,5 en todos los sectores", f"{m['ferula_min_mm']} / {m['ferula_mediana_mm']}")
ok(r["aprueba"], "con férula, perno largo y sin raíz declarada: aprueba", f"{r['avisos']}")
h = holgura(r, ferula=1.5)
ok(abs(h - 0.05) <= 0.03, "con la férula, la holgura analítica es el cemento: el muñón no entra en la pared", f"{h:.3f}")

# 3 · CONTRAPRUEBAS
r = correr(R1, raiz_mm=12.0)
ok(abs(r["medidas"]["sellado_apical_mm"] - (12 - 8.95)) <= PASO and any("sellado" in a for a in r["avisos"]),
   "raíz de 12: quedan 3,05 de sellado y avisa", f"{r['medidas']['sellado_apical_mm']} · {r['avisos']}")
r = correr(raiz(1.5, hondo=3.0))
ok(any("más corto" in a for a in r["avisos"]), "conducto de 3 con muñón de 5: avisa perno corto",
   f"{r['medidas']['largo_perno_mm']} · {r['avisos']}")
r = correr(R1, perno=0.0)
ok(r["medidas"]["cemento_minimo_mm"] < PASO / 2 + 0.01, "con cemento 0 el cemento medido baja a menos de medio vóxel",
   f"{r['medidas']['cemento_minimo_mm']}")
for f in ("", "valor supuesto"):
    try:
        correr(R1, fuente=f)
        ok(False, f"sin fuente ({f!r}) no se diseña")
    except ValueError:
        ok(True, f"sin fuente ({f!r}) no se diseña")

# 4 · CASO REAL
CASO = os.path.expanduser("~/Desktop/datasets/zenodo_prostho3d/1-50/18.stl")
PUNTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", "perno_18.npz")
if os.path.exists(CASO) and os.path.exists(PUNTOS):
    d = np.load(PUNTOS)
    real = trimesh.load(CASO)
    r = disenar(real.vertices, real.faces, d["margen"], Perno(0.05, BANCO), Munon(5.0, 8.0, 1.0, BANCO), CRIT,
                eje=d["eje"], paso=PASO)
    m = r["medidas"]
    print(m, flush=True)
    ok(m["cerrada"] and m["piezas"] == 1, "caso real: una pieza cerrada", f"{m['piezas']} piezas · {r['avisos']}")
    ok(m["largo_perno_mm"] > 1.0, "caso real: entra en la cámara", f"{m['largo_perno_mm']}")
    ok(abs(m["cemento_minimo_mm"] - 0.05) <= 0.03, "caso real: el cemento real es 0,05", f"{m['cemento_minimo_mm']}")
    # independiente del módulo: contra los VÉRTICES del escaneo y la normal de cada uno (no la muestra densa)
    from scipy.spatial import cKDTree
    P = np.asarray(trimesh.Trimesh(r["V"], r["F"]).sample(20000))
    dd, j = cKDTree(real.vertices).query(P)
    sospecha = (((P - real.vertices[j]) * real.vertex_normals[j]).sum(1) < 0) & (dd > 0.03)
    # la normal de un vértice miente en los bordes del escaneo (la entrada del conducto, 13/12): los sospechosos se
    # confirman contra la superficie exacta, en un recorte de 10 mm (entera, la búsqueda pedía demasiada memoria)
    c = d["margen"].mean(0)
    cerca = real.submesh([np.nonzero(np.linalg.norm(real.triangles_center - c, axis=1) < 10)[0]], append=True)
    hondo = trimesh.proximity.ProximityQuery(cerca).signed_distance(P[sospecha]) if sospecha.any() else np.zeros(0)
    ok(int((hondo > -0.02).sum()) == 0, "caso real: nada de la pieza dentro del diente (ni a menos de 0,02)",
       f"{int(sospecha.sum())} sospechosos por la normal; {int((hondo > -0.02).sum())} confirmados"
       + (f", el peor a {hondo.max():+.3f}" if len(hondo) else ""))
else:
    print("(sin el caso real: se salta la parte 4)")

print(f"\n{'TODO OK' if fallos == 0 else f'{fallos} FALLAS'}")
sys.exit(1 if fallos else 0)
