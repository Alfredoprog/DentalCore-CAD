"""El puente adhesivo contra una escena de valor conocido.

1 · Un diente en caja (cara lingual plana, y = −4) sobre una losa; el póntico, una esfera de radio 3,5, lejos hacia
lingual-distal para que la barra quede libre. Clic en (0, −4, 5); ala de radio 3, espesor 0,7, cemento 0,05; conector
de 6 mm². Lo que se sabe: el área de adhesión es el disco π·9; el ala mide 0,7 y queda a 0,05; nada entra al diente +
cemento; la sección más chica del conector es π r² = 6; una pieza cerrada. Contrapruebas: con 3 mm² mide 3; con espesor
1,0 mide 1,0; sin fuente no se arma.
2 · Un diente redondo (cilindro de radio 4) con el póntico en la arcada, a 1 mm: el área es ∬ 4 dφ dz sobre el
cilindro; un clic junto a la tapa no sube el ala a la tapa; el conector de 12 mm² rodea el ángulo del diente y conserva
su sección (contraprueba: la recta del ala al póntico pasa por adentro del cilindro).
3 · Un caso real (Teeth3DS OJKNS9DO, sin el 12, hueco de 5,1 mm), por las operaciones del servidor.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from maryland import SUELTOS_AVISO_MM3, Ala, Conector, disenar, eje_conector, superficie_ala  # noqa: E402

fallos = 0
BANCO = "medidas de banco de prueba, NO clínicas"


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def con_losa(diente):
    losa = trimesh.creation.box(extents=[40, 30, 4])
    losa.apply_translation([0, 0, -1.9])
    return losa.union(diente.subdivide_to_size(0.25)).subdivide_to_size(0.6)


def esfera(c, r=3.5):
    e = trimesh.creation.icosphere(subdivisions=5, radius=r)
    e.apply_translation(c)
    return (np.asarray(e.vertices), np.asarray(e.faces))


# 1 · LA FORMA DE VALOR CONOCIDO: diente en caja, cara lingual plana (y = −4); póntico lejos hacia lingual-distal para que
# la barra quede libre
caja = trimesh.creation.box(extents=[8, 8, 10])
caja.apply_translation([0, 0, 5.0])
arco = con_losa(caja)
CLIC = [0.0, -4.0, 5.0]
A = 6.0
r = disenar(arco.vertices, arco.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 0.7, 0.05, BANCO), Conector(A, BANCO))
m = r["medidas"]
ok(abs(m["area_adhesion_mm2"] - np.pi * 9) / (np.pi * 9) < 0.03, "el área de adhesión es el disco de radio 3 (π·9 = 28,27)",
   f"{m['area_adhesion_mm2']}")
ok(abs(m["espesor_ala_mm"] - 0.7) <= 0.06, "el ala mide el espesor pedido (0,7)", f"{m['espesor_ala_mm']}")
ok(abs(m["cemento_minimo_mm"] - 0.05) <= 0.03, "el ala queda al cemento del diente (0,05)", f"{m['cemento_minimo_mm']}")
ok(abs(m["conector_seccion_min_mm2"] - A) / A < 0.1, f"la sección más chica del conector es π r² = {A} mm²", f"{m['conector_seccion_min_mm2']}")
ok(r["aprueba"] and m["cerrada"] and m["piezas"] == 1, "aprueba: una pieza cerrada", f"{r['avisos']} · {m['piezas']} piezas")
M = trimesh.Trimesh(r["V"], r["F"])
junto = (np.abs(M.vertices[:, 0]) < 3.9) & (M.vertices[:, 2] > 0.2) & (M.vertices[:, 2] < 9.8)
ok(M.vertices[junto, 1].max() <= -4.05 + 0.03, "nada de la pieza entra al diente + cemento (y ≤ −4,05)", f"y máx {M.vertices[junto, 1].max():.3f}")
rp = disenar(arco.vertices, arco.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 0.7, 0.05, BANCO), Conector(3.0, BANCO))
ok(abs(rp["medidas"]["conector_seccion_min_mm2"] - 3.0) / 3.0 < 0.15, "contraprueba: con 3 mm² el conector mide 3",
   f"{rp['medidas']['conector_seccion_min_mm2']}")
r10 = disenar(arco.vertices, arco.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 1.0, 0.05, BANCO), Conector(A, BANCO))
ok(abs(r10["medidas"]["espesor_ala_mm"] - 1.0) <= 0.06, "contraprueba: con espesor 1,0 el ala mide 1,0", f"{r10['medidas']['espesor_ala_mm']}")
for f in ("", "valor supuesto"):
    try:
        disenar(arco.vertices, arco.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 0.7, 0.05, f), Conector(A, BANCO))
        ok(False, f"contraprueba: con fuente «{f}» no se arma")
    except ValueError:
        ok(True, f"contraprueba: con fuente «{f}» no se arma")

# 2 · EL DIENTE REDONDO: cilindro de radio 4 con el póntico en la arcada, a 1 mm. El área de adhesión es la del cilindro a
# menos de 3 del clic (∬ 4 dφ dz); el ala no sube a la tapa; y el conector de 12 mm² rodea el ángulo del diente: la
# recta del ala al póntico pasa por adentro del cilindro (contraprueba), el eje rodeado queda a radio + cemento
cil = trimesh.creation.cylinder(radius=4.0, height=10.0, sections=160)
cil.apply_translation([0, 0, 5.0])
arco = con_losa(cil)
phi = np.linspace(-np.pi, np.pi, 4001)
z = np.linspace(0, 10, 2001)
PH, Z = np.meshgrid(phi, z, indexing="ij")
area_analitica = (np.hypot(4 * np.cos(PH), 4 * np.sin(PH) + 4) ** 2 + (Z - 5) ** 2 <= 9).sum() * (phi[1] - phi[0]) * (z[1] - z[0]) * 4
r = disenar(arco.vertices, arco.faces, CLIC, esfera([8.5, 0.0, 5.0]), Ala(3.0, 0.7, 0.05, BANCO), Conector(12.0, BANCO))
m = r["medidas"]
ok(abs(m["area_adhesion_mm2"] - area_analitica) / area_analitica < 0.04, "cilindro: el área de adhesión es ∬ 4 dφ dz",
   f"{m['area_adhesion_mm2']} contra {area_analitica:.1f}")
ok(abs(m["conector_seccion_min_mm2"] - 12.0) / 12.0 < 0.1 and r["aprueba"],
   "cilindro: el conector rodea el ángulo del diente y conserva los 12 mm²", f"{m['conector_seccion_min_mm2']} · {r['avisos']}")
M = trimesh.Trimesh(r["V"], r["F"])
fuera_pontico = np.linalg.norm(M.vertices - [8.5, 0, 5], axis=1) > 3.6
junto = fuera_pontico & (M.vertices[:, 2] > 0.3) & (M.vertices[:, 2] < 9.7)
rad = np.hypot(M.vertices[junto, 0], M.vertices[junto, 1])
ok(rad.min() >= 4.05 - 0.03, "cilindro: nada del ala ni del conector entra al diente + cemento (radio ≥ 4,05)", f"radio mín {rad.min():.3f}")
# pW: sobre el ala, a 0,4 del cilindro, 70° hacia palatino; pP: el punto del póntico que mira al cilindro
pW, pP = np.array([4.4 * np.cos(np.radians(-70)), 4.4 * np.sin(np.radians(-70)), 5.0]), np.array([5.0, 0.0, 5.0])
recta = pW + np.linspace(0, 1, 200)[:, None] * (pP - pW)
ok(np.hypot(recta[:, 0], recta[:, 1]).min() < 4.0, "contraprueba: la recta del ala al póntico pasa por adentro del cilindro",
   f"radio mín {np.hypot(recta[:, 0], recta[:, 1]).min():.2f}")
cara = trimesh.Trimesh(arco.vertices, arco.faces, process=False)
va, fa = trimesh.sample.sample_surface(cara, 400_000, seed=3)
eje = eje_conector(pW, pP, va, cara.face_normals[fa], 1.95 + 0.05)
rad_eje = np.hypot(eje[:-1, 0], eje[:-1, 1])
ok(rad_eje.min() >= 4.0 + 2.0 - 0.06, "el eje rodeado queda a radio + cemento del cilindro (≥ 6,0)", f"radio mín {rad_eje.min():.3f}")
caras, n0 = superficie_ala(arco.vertices, arco.faces, [0.0, -4.0, 9.6], 3.0)
nz = trimesh.Trimesh(arco.vertices, arco.faces, process=False).face_normals[caras][:, 2]
ok(nz.max() < 0.5, "contraprueba: clic junto a la tapa → el ala no se sube a la tapa (gira 90°)", f"normal z máx {nz.max():.2f}")

# 3 · UN CASO REAL: Teeth3DS OJKNS9DO, maxilar superior sin el 12 (hueco de 5,1 mm entre el 11 y el 13, medido sobre las
# etiquetas por vértice). El 12 lo pone el encerado (por el servidor, como en la pantalla); el ala va a la cara palatina
# del 11. Lo que tiene que pasar: una pieza cerrada que aprueba, el conector con su sección, el ala con su espesor, el
# polvo del recorte sobre la superficie rugosa debajo del umbral, y nada del ala ni del conector dentro del 11 + cemento.
REAL = os.path.expanduser("~/Desktop/datasets/data_part_2/upper/OJKNS9DO/OJKNS9DO_upper")
if not os.path.exists(REAL + ".obj"):
    print("SALTA el caso real: no está", REAL + ".obj")
else:
    import json
    import tempfile

    from scipy.spatial import cKDTree

    import servidor
    salida = tempfile.mkdtemp(prefix="maryland_")
    crudo = trimesh.load(REAL + ".obj", process=False)
    lab = np.array(json.load(open(REAL + ".json"))["labels"])
    Vc = np.asarray(crudo.vertices)
    stl = os.path.join(salida, "OJKNS9DO_upper.stl")
    crudo.export(stl)
    A, B = Vc[lab == 11], Vc[lab == 13]
    d, j = cKDTree(A).query(B)
    k = int(np.argmin(d))
    encia = Vc[lab == 0]
    hueco = encia[cKDTree(encia).query((A[j[k]] + B[k]) / 2)[1]]
    estado = {"salida": salida, "mallas": {}, "margenes": {}, "rutas": {}}
    op = lambda n, **a: servidor.OPERACIONES[n][0](estado, a)  # noqa: E731
    malla = op("abrir_malla", ruta=stl)["malla"]
    op("encerado", malla=malla, accion="colocar", fdi=12, punto=hueco.tolist(), simetria=False, cadena=False)
    # en un hueco el clic cae en el reborde y la pieza queda hundida (va con la punta a la altura del clic): se sube con
    # «Oclusal +», como en la pantalla, hasta 0,7 mm debajo del borde del 11
    q = estado["encerados"][malla]["piezas"][12]
    sube = float(Vc[lab == 11][:, 2].max() - 0.7 - np.asarray(q["V"])[:, 2].max())
    op("encerado", malla=malla, accion="mover", fdi=12, traslado_mm=[0.0, 0.0, sube], simetria=False, cadena=False)
    ok(abs(np.asarray(q["V"])[:, 2].max() - (Vc[lab == 11][:, 2].max() - 0.7)) < 0.3, "real: el 12 sube hasta 0,7 debajo del borde del 11",
       f"subió {sube:.1f} mm")
    Va, Fa = (np.asarray(x) for x in estado["mallas"][malla])
    sold = trimesh.Trimesh(Va, Fa, process=False)
    lab_a = lab[cKDTree(Vc).query(Va)[1]]
    i11 = np.nonzero(lab_a == 11)[0]
    c11 = Va[i11].mean(0)
    hacia = Va[lab_a > 0].mean(0) - c11
    hacia[2] = 0
    hacia /= np.linalg.norm(hacia)
    clic = Va[i11[np.argmax(sold.vertex_normals[i11] @ hacia - 0.5 * np.abs(Va[i11, 2] - c11[2]))]]
    rr = op("maryland", malla=malla, pontico=12, clic=clic.tolist(),
            ala={"radio_mm": 3.0, "espesor_mm": 0.7, "cemento_mm": 0.05, "fuente": BANCO},
            conector={"area_mm2": 6.0, "fuente": BANCO})
    mr = rr.get("medidas", {})
    ok(rr["aprueba"] and mr["cerrada"] and mr["piezas"] == 1, "real: una pieza cerrada que aprueba", f"{rr['avisos']}")
    ok(abs(mr["conector_seccion_min_mm2"] - 6.0) / 6.0 < 0.1, "real: el conector conserva los 6 mm²", f"{mr['conector_seccion_min_mm2']}")
    ok(abs(mr["espesor_ala_mm"] - 0.7) <= 0.08, "real: el ala mide 0,7", f"{mr['espesor_ala_mm']}")
    ok(mr["sueltos_descartados_mm3"] < SUELTOS_AVISO_MM3, "real: lo que el recorte deja suelto es polvo", f"{mr['sueltos_descartados_mm3']} mm³")
    R = trimesh.load(os.path.join(salida, rr["stl"]))
    q = estado["encerados"][malla]["piezas"][12]
    pon = trimesh.Trimesh(q["V"], q["F"])
    lejos_pontico = np.abs(trimesh.proximity.signed_distance(pon, R.vertices[::7])) > 0.15
    P = R.vertices[::7][lejos_pontico]
    vs, fs = trimesh.sample.sample_surface(sold, 1_500_000, seed=4)
    dd, jj = cKDTree(vs).query(P)
    signo = np.einsum("ij,ij->i", P - vs[jj], sold.face_normals[fs][jj])
    cerca_11 = lab_a[cKDTree(Va).query(vs[jj])[1]] == 11
    ok(signo[cerca_11].min() >= 0.05 - 0.04, "real: nada del ala ni del conector dentro del 11 + cemento",
       f"lo más adentro: {signo[cerca_11].min():.3f} mm sobre {cerca_11.sum()} puntos")

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
