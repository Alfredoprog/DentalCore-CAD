"""«Arriba» de una arcada sin corona ni antagonista: las puntas de las cúspides (`caso.puntas_de_la_arcada`).

1 · Analítico: una placa ondulada con conos (las «cúspides») hacia +z y el borde abierto: las puntas cuentan hacia +z;
    la misma dada vuelta cuenta hacia −z; una placa lisa no decide (None). Con las caras dadas vuelta, lo mismo (la forma
    sola).
2 · Real (si está el banco local `figshare_cbct_ios`, 20 pares superior + inferior con su antagonista): en cada arcada el
    lado de las puntas sobre la normal del plano coincide con el del antagonista (`ferula.eje_de_la_arcada`), que es la
    verdad independiente. Sin el banco, la sección 2 se salta y se dice.
"""
import glob
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import caso  # noqa: E402

fallos = 0


def ok(c, que, det=""):
    global fallos
    print(("OK    " if c else "FALLA ") + que + (f"  → {det}" if det else ""), flush=True)
    fallos += 0 if c else 1


# ══ 1. ANALÍTICO ══
n = 160
x, y = np.meshgrid(np.linspace(0, 40, n), np.linspace(0, 20, n))
z = 0.05 * np.sin(x * 0.7) * np.cos(y * 0.5)                 # ondulado suave (encía, fondo): no son puntas
centros = [(6 + 7 * i, 6 + 8 * j) for i in range(5) for j in range(2)] + [(9.5, 10), (16.5, 10), (23.5, 10)]
zc = z.copy()
for cx, cy in centros:
    zc = np.maximum(zc, 2.0 - 1.2 * np.hypot(x - cx, y - cy))   # conos de 2 mm: las cúspides
def placa(Z):
    V = np.c_[x.ravel(), y.ravel(), Z.ravel()]
    i = np.arange(n * n).reshape(n, n)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
    return V, np.r_[np.c_[a, b, d], np.c_[a, d, c]]
V, F = placa(zc)
r = caso.puntas_de_la_arcada(V, F, [0, 0, 1])
ok(r["lado"] == 1 and r["hacia"] == len(centros), "conos hacia +z: las puntas cuentan hacia +z", str(r))
r = caso.puntas_de_la_arcada(V, F[:, ::-1], [0, 0, 1])
ok(r["lado"] == 1, "con las caras dadas vuelta, lo mismo (la forma sola)", str(r))
r = caso.puntas_de_la_arcada(V * [1, 1, -1], F, [0, 0, 1])
ok(r["lado"] == -1, "la misma dada vuelta: hacia −z", str(r))
V0, F0 = placa(z)
r = caso.puntas_de_la_arcada(V0, F0, [0, 0, 1])
ok(r["lado"] is None, "una placa sin dientes no decide", str(r))

# ══ 2. REAL ══
banco = sorted(glob.glob(os.path.expanduser("~/Desktop/datasets/figshare_cbct_ios/casos/*/*_ios")))
if not banco:
    print("(sin el banco figshare_cbct_ios: la sección 2 se salta)")
else:
    from caso import geometria_arcada
    from ferula import eje_de_la_arcada
    vistos, bien, peor = set(), 0, []
    for d in banco:
        U = trimesh.load(glob.glob(d + "/*UpperJawScan.stl")[0]); L = trimesh.load(glob.glob(d + "/*LowerJawScan.stl")[0])
        clave = (len(U.vertices), round(float(U.area), 3))
        if clave in vistos:                                    # 017 y 018 son el mismo escaneo
            continue
        vistos.add(clave)
        for nom, m, ant in (("sup", U, L), ("inf", L, U)):
            u = np.asarray(geometria_arcada(m.vertices, m.faces)["normal"], float)
            verdad = eje_de_la_arcada(m.vertices, m.faces, ant.vertices)
            r = caso.puntas_de_la_arcada(m.vertices, m.faces, u)
            esperado = 1 if u @ verdad > 0 else -1
            bien += r["lado"] == esperado
            a_favor, en_contra = (r["hacia"], r["contra"]) if esperado == 1 else (r["contra"], r["hacia"])
            peor.append((a_favor / max(en_contra, 1), os.path.basename(d)[:3] + nom, a_favor, en_contra))
    total = 2 * len(vistos)
    p = min(peor)
    ok(bien == total, f"real: el lado de las puntas es el del antagonista en {bien} de {total} arcadas",
       f"el más justo {p[1]}: {p[2]} contra {p[3]}")

print("TODO OK" if not fallos else f"{fallos} FALLAS")
