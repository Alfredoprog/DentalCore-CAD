"""El puente adhesivo contra una escena de valor conocido.

1 · Un diente en caja (cara lingual plana, y = −4) sobre una losa; el póntico, una esfera de radio 3,5, lejos hacia
lingual-distal para que la barra quede libre. Clic en (0, −4, 5); ala de radio 3, espesor 0,7, cemento 0,05; conector
de 6 mm². Lo que se sabe: el área de adhesión es el disco π·9; el ala mide 0,7 y queda a 0,05; nada entra al diente +
cemento; la sección más chica del conector es π r² = 6; una pieza cerrada. Contrapruebas: con 3 mm² mide 3; con espesor
1,0 mide 1,0; sin fuente no se arma.
2 · Un diente redondo (cilindro de radio 4) con el póntico en la arcada, a 1 mm: el área es ∬ 4 dφ dz sobre el
cilindro; un clic junto a la tapa no sube el ala a la tapa; el conector de 12 mm² rodea el ángulo del diente y conserva
su sección (contraprueba: la recta del ala al póntico pasa por adentro del cilindro).
1e · Lo tallado: el diente en caja con un surco de 1 × 2 × 0,6 mm en la cara lingual, dentro del ala. El ala lo copia:
el área suma las paredes del surco (π·9 + 2·(1 + 2)·0,6 = 31,87) y la pieza entra en el surco hasta el fondo − cemento
(y = −3,45), sin tocar sus paredes + cemento. Contraprueba: sin incluir lo tallado, el área es π·9 − 2 (el surco queda
afuera) y la pieza no entra.
1f · El contorno del ala dibujado a mano: un surco que sale del radio entra entero (44,64 mm²); clic afuera, se niega.
3 · Un caso real (Teeth3DS OJKNS9DO, sin el 12, hueco de 5,1 mm), por las operaciones del servidor."""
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

# 1b · EL CONECTOR POR ALTO × ANCHO (como lo dan los fabricantes: 3 × 2): la sección es la elipse de esos ejes (π·3·2/4 =
# 4,71 mm²), con el alto ocluso-gingival (z en esta escena) y el ancho vestíbulo-lingual; contraprueba: 2 × 3 da el alto de
# 2. Y las negativas: alto sin ancho, fuera de rango
re = disenar(arco.vertices, arco.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 0.7, 0.05, BANCO),
             Conector(None, BANCO, alto_mm=3.0, ancho_mm=2.0))
me = re["medidas"]["alas"][0]
ok(abs(re["medidas"]["conector_seccion_min_mm2"] - np.pi * 1.5) / (np.pi * 1.5) < 0.1 and re["aprueba"],
   "conector 3 × 2: la sección más chica es la elipse (π·3·2/4 = 4,71 mm²)", f"{re['medidas']['conector_seccion_min_mm2']} · {re['avisos']}")
ok(abs(me["conector_alto_mm"] - 3.0) <= 0.15 and abs(me["conector_ancho_mm"] - 2.0) <= 0.15,
   "conector 3 × 2: mide 3 de alto y 2 de ancho", f"{me['conector_alto_mm']} × {me['conector_ancho_mm']}")
Me = trimesh.Trimesh(re["V"], re["F"])
tramo = Me.vertices[(Me.vertices[:, 1] < -6.5) & (Me.vertices[:, 1] > -8.5) & (np.linalg.norm(Me.vertices - [3, -13, 5], axis=1) > 3.6)]
ok(len(tramo) and np.ptp(tramo[:, 2]) > np.ptp(tramo[:, 0]) * 1.2,
   "conector 3 × 2: el alto va en z (ocluso-gingival), no de costado", f"z {np.ptp(tramo[:, 2]):.2f} · x {np.ptp(tramo[:, 0]):.2f}" if len(tramo) else "sin tramo")
rv = disenar(arco.vertices, arco.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 0.7, 0.05, BANCO),
             Conector(None, BANCO, alto_mm=2.0, ancho_mm=3.0))
mv = rv["medidas"]["alas"][0]
ok(abs(mv["conector_alto_mm"] - 2.0) <= 0.15 and abs(mv["conector_ancho_mm"] - 3.0) <= 0.15,
   "contraprueba: 2 × 3 mide 2 de alto y 3 de ancho", f"{mv['conector_alto_mm']} × {mv['conector_ancho_mm']}")
for co, que in ((Conector(None, BANCO, alto_mm=3.0), "alto sin ancho"), (Conector(None, BANCO, alto_mm=9.0, ancho_mm=2.0), "alto de 9 mm")):
    try:
        disenar(arco.vertices, arco.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 0.7, 0.05, BANCO), co)
        ok(False, f"se niega con {que}")
    except ValueError as e:
        ok(True, f"se niega con {que}", str(e))

# 1c · DOS ALAS: el póntico entre dos dientes en caja (x = ±9,5), un clic en la cara lingual de cada uno. Cada ala es el
# disco de radio 3 (π·9), cada conector conserva su sección, una sola pieza cerrada, nada entra en ninguno de los dos
# dientes. Contraprueba: los dos clics sobre el mismo diente se niegan
d1 = trimesh.creation.box(extents=[8, 8, 10]); d1.apply_translation([-9.5, 0, 5.0])
d2 = trimesh.creation.box(extents=[8, 8, 10]); d2.apply_translation([9.5, 0, 5.0])
arco2 = con_losa(d1.union(d2))
r2 = disenar(arco2.vertices, arco2.faces, [[-9.5, -4.0, 5.0], [9.5, -4.0, 5.0]], esfera([0.0, -3.0, 5.5], 3.2),
             Ala(3.0, 0.7, 0.05, BANCO), Conector(A, BANCO))
m2 = r2["medidas"]
ok(len(m2["alas"]) == 2 and all(abs(x["area_adhesion_mm2"] - np.pi * 9) / (np.pi * 9) < 0.03 for x in m2["alas"]),
   "dos alas: cada una es el disco de radio 3 (π·9)", f"{[x['area_adhesion_mm2'] for x in m2['alas']]}")
ok(all(abs(x["conector_seccion_min_mm2"] - A) / A < 0.1 for x in m2["alas"]), "dos alas: cada conector conserva sus 6 mm²",
   f"{[x['conector_seccion_min_mm2'] for x in m2['alas']]}")
ok(r2["aprueba"] and m2["cerrada"] and m2["piezas"] == 1, "dos alas: aprueba, una pieza cerrada", f"{r2['avisos']} · {m2['piezas']} piezas")
M2 = trimesh.Trimesh(r2["V"], r2["F"])
for cx in (-9.5, 9.5):
    j = (np.abs(M2.vertices[:, 0] - cx) < 3.9) & (M2.vertices[:, 2] > 0.2) & (M2.vertices[:, 2] < 9.8)
    ok(M2.vertices[j, 1].max() <= -4.05 + 0.03, f"dos alas: nada entra al diente de x = {cx} + cemento", f"y máx {M2.vertices[j, 1].max():.3f}")
try:
    disenar(arco2.vertices, arco2.faces, [[-9.5, -4.0, 5.0], [-9.0, -4.0, 4.0]], esfera([0.0, -3.0, 5.5], 3.2),
            Ala(3.0, 0.7, 0.05, BANCO), Conector(A, BANCO))
    ok(False, "contraprueba: los dos clics en el mismo diente se niegan")
except ValueError as e:
    ok(True, "contraprueba: los dos clics en el mismo diente se niegan", str(e))

# 1d · EL BORDE FINO: diente en cuña (sección (y, z): (−4, 0), (4, 0), (1,5, 10); la cara lingual sube inclinada y se junta
# con la vestibular en un filo, como la punta de un canino). Con el clic a 6,3 mm del filo el ala no llega: no se ve de
# frente. Con el clic a 1,7 mm el ala llega al filo sin girar 55° y el espesor sobresale: mirando en horizontal desde
# vestibular se ve la banda que pasa el filo. Analítico: el ancho del ala en el filo, 2·√(3² − 1,7²) = 4,94, por lo que
# sube sobre el filo, (0,05 + 0,7)·0,482 − 0,075·0,876 = 0,30 (los vóxeles junto al borde del ala no se llenan): 1,48 mm²
cuna = trimesh.convex.convex_hull(np.array([[x, y, z] for x in (-4.0, 4.0) for y, z in ((-4.0, 0.0), (4.0, 0.0), (1.5, 10.0))]))
arco_c = con_losa(cuna)
nz, ny = 5.5 / np.hypot(10.0, 5.5), 10.0 / np.hypot(10.0, 5.5)
esperado = 2 * np.sqrt(9 - 1.7 ** 2) * (0.75 * nz - 0.075 * ny)
for t, llega in ((0.45, False), (0.85, True)):
    rc = disenar(arco_c.vertices, arco_c.faces, [0.0, -4.0 + 5.5 * t, 10.0 * t], esfera([3.0, -13.0, 5.0]),
                 Ala(3.0, 0.7, 0.05, BANCO), Conector(A, BANCO), oclusal=[0, 0, 1])
    ve = rc["medidas"]["alas"][0]["se_ve_de_frente_mm2"]
    if llega:
        ok(abs(ve - esperado) / esperado < 0.25 and not rc["aprueba"] and any("se ve desde vestibular" in x for x in rc["avisos"]),
           f"cuña, clic a 1,7 mm del filo: se ve de frente la banda que pasa el filo ({esperado:.2f} mm²), avisa y no aprueba",
           f"{ve} · {rc['avisos']}")
    else:
        ok(ve == 0 and rc["aprueba"], "cuña, clic a 6,3 mm del filo: no se ve de frente, aprueba", f"{ve} · {rc['avisos']}")
rs = disenar(arco_c.vertices, arco_c.faces, [0.0, -4.0 + 5.5 * 0.85, 8.5], esfera([3.0, -13.0, 5.0]),
             Ala(3.0, 0.7, 0.05, BANCO), Conector(A, BANCO))
ok(rs["medidas"]["alas"][0]["se_ve_de_frente_mm2"] == 0,
   "contraprueba: sin la oclusal se mira por la normal del ala (desde arriba del filo) y la cuña la tapa: la horizontal importa",
   f"{rs['medidas']['se_ve_de_frente_mm2']}")
ok(m["alas"][0]["se_ve_de_frente_mm2"] == 0 and all(x["se_ve_de_frente_mm2"] == 0 for x in m2["alas"]),
   "caja (un ala y dos): no se ve de frente", f"{m['alas'][0]['se_ve_de_frente_mm2']} · {[x['se_ve_de_frente_mm2'] for x in m2['alas']]}")

# 1e · LO TALLADO: un surco de 1 (x: 0,8–1,8) × 2 (z: 4–6) × 0,6 mm (y: −4 a −3,4) en la cara lingual, dentro del ala
surco = trimesh.creation.box(extents=[1.0, 1.2, 2.0])
surco.apply_translation([1.3, -4.0, 5.0])  # y de −4,6 a −3,4: atraviesa la cara y entra 0,6
tallado = con_losa(caja.difference(surco))
ct, _ = superficie_ala(tallado.vertices, tallado.faces, CLIC, 3.0)
cs, _ = superficie_ala(tallado.vertices, tallado.faces, CLIC, 3.0, incluir_tallado=False)
at, asin = float(tallado.area_faces[ct].sum()), float(tallado.area_faces[cs].sum())
ok(abs(at - (np.pi * 9 + 3.6)) / (np.pi * 9 + 3.6) < 0.03, "lo tallado: el área suma las paredes del surco (π·9 + 3,6 = 31,87)", f"{at:.2f}")
ok(abs(asin - (np.pi * 9 - 2)) / (np.pi * 9 - 2) < 0.03, "contraprueba: sin incluir lo tallado, el surco queda afuera (π·9 − 2 = 26,27)", f"{asin:.2f}")
rt = disenar(tallado.vertices, tallado.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 0.7, 0.05, BANCO), Conector(A, BANCO))
Mt = trimesh.Trimesh(rt["V"], rt["F"])
en_surco = (np.abs(Mt.vertices[:, 0] - 1.3) < 0.5) & (np.abs(Mt.vertices[:, 2] - 5.0) < 1.0) & (Mt.vertices[:, 1] > -3.9)
ymax = float(Mt.vertices[en_surco, 1].max()) if en_surco.any() else -9.0
ok(abs(ymax - (-3.45)) <= 0.04, "la pieza entra en el surco hasta el fondo − cemento (y = −3,45)", f"y máx {ymax:.3f}")
fuera_surco = (Mt.vertices[:, 1] > -4.02) & (np.abs(Mt.vertices[:, 2] - 5.0) < 4.8) & (np.abs(Mt.vertices[:, 0]) < 3.9)
pared = np.max(np.abs(Mt.vertices[fuera_surco, 0] - 1.3)) if fuera_surco.any() else 9.0
pz = np.max(np.abs(Mt.vertices[fuera_surco, 2] - 5.0)) if fuera_surco.any() else 9.0
ok(pared <= 0.45 + 0.03 and pz <= 0.95 + 0.03, "y no toca las paredes del surco + cemento (|x − 1,3| ≤ 0,45, |z − 5| ≤ 0,95)", f"{pared:.3f} · {pz:.3f}")
ok(rt["aprueba"] and rt["medidas"]["piezas"] == 1, "aprueba: una pieza cerrada", f"{rt['avisos']}")
ok(abs(rt["medidas"]["cemento_minimo_mm"] - 0.05) <= 0.03, "el cemento se respeta también en el surco (0,05)", f"{rt['medidas']['cemento_minimo_mm']}")


# 1f · EL CONTORNO A MANO: un surco (x: 2,2–3,4, z: 4–6, 0,6 hondo) que SALE del radio 3: con el radio no queda encerrado
# y el ala no lo copia (π·9 menos lo que el surco le saca al disco). Con un contorno dibujado (el rectángulo x: −3 a 3,8,
# z: 2 a 8 sobre la cara) el ala es ese rectángulo con el surco entero: 6,8·6 − 1,2·2 + (1,2·2 + 2·0,6·2 + 2·1,2·0,6) =
# 44,64. Contraprueba: el clic afuera del contorno se niega
surco2 = trimesh.creation.box(extents=[1.2, 1.2, 2.0])
surco2.apply_translation([2.8, -4.0, 5.0])
tallado2 = con_losa(caja.difference(surco2))
cr_, _ = superficie_ala(tallado2.vertices, tallado2.faces, CLIC, 3.0)
K2 = [[-3.0, -4.0, 2.0], [3.8, -4.0, 2.0], [3.8, -4.0, 8.0], [-3.0, -4.0, 8.0]]
cc_, _ = superficie_ala(tallado2.vertices, tallado2.faces, CLIC, 3.0, contorno=K2)
ar_, ac_ = float(tallado2.area_faces[cr_].sum()), float(tallado2.area_faces[cc_].sum())
cen2 = tallado2.triangles_center
ok(not np.any((cen2[cr_, 1] > -3.95)), "con el radio, el surco que sale del disco no se copia (ninguna cara del fondo)",
   f"área {ar_:.2f}")
ok(abs(ac_ - 44.64) / 44.64 < 0.03 and np.any(cen2[cc_, 1] > -3.45), "con el contorno a mano: el rectángulo con el surco entero (44,64)",
   f"{ac_:.2f}")
rk = disenar(tallado2.vertices, tallado2.faces, CLIC, esfera([3.0, -13.0, 5.0]), Ala(3.0, 0.7, 0.05, BANCO), Conector(A, BANCO),
             contornos=[K2])
Mk = trimesh.Trimesh(rk["V"], rk["F"])
en2 = (np.abs(Mk.vertices[:, 0] - 2.8) < 0.5) & (np.abs(Mk.vertices[:, 2] - 5.0) < 1.0) & (Mk.vertices[:, 1] > -3.9)
ok(abs(rk["medidas"]["alas"][0]["area_adhesion_mm2"] - 44.64) / 44.64 < 0.03 and en2.any()
   and abs(float(Mk.vertices[en2, 1].max()) - (-3.45)) <= 0.04 and rk["medidas"]["cerrada"],
   "y la pieza entra en ese surco hasta el fondo − cemento, cerrada",
   f"área {rk['medidas']['alas'][0]['area_adhesion_mm2']} · y máx {float(Mk.vertices[en2, 1].max()) if en2.any() else None}")
try:
    superficie_ala(tallado2.vertices, tallado2.faces, CLIC, 3.0, contorno=[[1.0, -4.0, 2.0], [3.8, -4.0, 2.0], [3.8, -4.0, 8.0], [1.0, -4.0, 8.0]])
    ok(False, "contraprueba: el clic afuera del contorno se niega")
except ValueError as e:
    ok(True, "contraprueba: el clic afuera del contorno se niega", str(e))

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
    ok(mr["se_ve_de_frente_mm2"] == 0, "real: el ala del 11 no se ve de frente", f"{mr['se_ve_de_frente_mm2']}")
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

    # dos alas por la operación (como la pantalla): la segunda en la cara palatina del 13, con el conector por alto ×
    # ancho (3 × 2). Cada ala con su conector entero, una pieza, y nada dentro del 11 ni del 13 + cemento
    i13 = np.nonzero(lab_a == 13)[0]
    c13 = Va[i13].mean(0)
    h13 = Va[lab_a > 0].mean(0) - c13
    h13[2] = 0
    h13 /= np.linalg.norm(h13)
    clic13 = Va[i13[np.argmax(sold.vertex_normals[i13] @ h13 - 0.5 * np.abs(Va[i13, 2] - c13[2]))]]
    r2 = op("maryland", malla=malla, pontico=12, clic=[clic.tolist(), clic13.tolist()],
            ala={"radio_mm": 3.0, "espesor_mm": 0.7, "cemento_mm": 0.05, "fuente": BANCO},
            conector={"alto_mm": 3.0, "ancho_mm": 2.0, "fuente": BANCO})
    m2 = r2.get("medidas", {})
    ok(m2["cerrada"] and m2["piezas"] == 1 and len(m2["alas"]) == 2,
       "real, dos alas (11 y 13) por la operación: una pieza cerrada", f"{r2['avisos']}")
    zo = np.asarray(q["marco"], float)[:, 2]
    ok(m2["alas"][1]["se_ve_de_frente_mm2"] > 1.0 and m2["alas"][0]["se_ve_de_frente_mm2"] == 0
       and any("la segunda ala se ve desde vestibular" in x for x in r2["avisos"]) and not r2["aprueba"],
       "real, dos alas: con el clic a 2 mm de la cúspide el ala del 13 se ve de frente (la del 11 no) y no aprueba",
       f"{[x['se_ve_de_frente_mm2'] for x in m2['alas']]}")
    # el mismo caso con el clic del 13 más hacia la encía (la punta a 4,5 mm o más) y hacia el póntico (en la línea ángulo
    # distal asomaban 0,2 mm²): no se ve ninguna y aprueba
    lejos = i13[(Va[i13] @ zo) <= (Va[i13] @ zo).max() - 4.5]
    clic13b = Va[lejos[np.argmax(sold.vertex_normals[lejos] @ h13 - 0.5 * np.abs(Va[lejos] @ zo - (Va[lejos] @ zo).max() + 5.0)
                             - 0.3 * np.linalg.norm(Va[lejos] - hueco, axis=1))]]
    r3 = op("maryland", malla=malla, pontico=12, clic=[clic.tolist(), clic13b.tolist()],
            ala={"radio_mm": 3.0, "espesor_mm": 0.7, "cemento_mm": 0.05, "fuente": BANCO},
            conector={"alto_mm": 3.0, "ancho_mm": 2.0, "fuente": BANCO})
    ok(r3["aprueba"] and r3["medidas"]["se_ve_de_frente_mm2"] == 0 and r3["medidas"]["piezas"] == 1,
       "real, dos alas con el clic del 13 hacia la encía y el póntico: no se ve ninguna, una pieza, aprueba",
       f"{[x['se_ve_de_frente_mm2'] for x in r3['medidas']['alas']]} · {r3['avisos']}")
    ok(all(abs(x["conector_seccion_min_mm2"] - np.pi * 1.5) / (np.pi * 1.5) < 0.1 for x in m2["alas"]),
       "real, dos alas: cada conector 3 × 2 conserva su sección (4,71 mm²)", f"{[x['conector_seccion_min_mm2'] for x in m2['alas']]}")
    R2 = trimesh.load(os.path.join(salida, r2["stl"]))
    P2 = R2.vertices[::7][np.abs(trimesh.proximity.signed_distance(pon, R2.vertices[::7])) > 0.15]
    dd, jj = cKDTree(vs).query(P2)
    signo = np.einsum("ij,ij->i", P2 - vs[jj], sold.face_normals[fs][jj])
    cerca = np.isin(lab_a[cKDTree(Va).query(vs[jj])[1]], (11, 13))
    ok(signo[cerca].min() >= 0.05 - 0.04, "real, dos alas: nada dentro del 11 ni del 13 + cemento",
       f"lo más adentro: {signo[cerca].min():.3f} mm sobre {cerca.sum()} puntos")

    # el póntico ovoide: la misma pieza con la base llevada 0,3 mm adentro del reborde antes de armar (y la contraprueba a
    # +0,5, separada). Medida con la misma medida del puente; y lo de arriba del póntico (el borde incisal) no se mueve
    z_borde = float((np.asarray(q["V"]) @ zo).max())
    for sep in (-0.3, 0.5):
        r4 = op("maryland", malla=malla, pontico=12, clic=[clic.tolist(), clic13b.tolist()],
                ala={"radio_mm": 3.0, "espesor_mm": 0.7, "cemento_mm": 0.05, "fuente": BANCO},
                conector={"alto_mm": 3.0, "ancho_mm": 2.0, "fuente": BANCO},
                base_encia={"separacion_mm": sep, "fuente": BANCO})
        be = r4.get("medidas", {}).get("base_encia", {})
        R4 = trimesh.load(os.path.join(salida, r4["stl"]))
        ok(be and abs(be["separacion_mediana_mm"] - sep) < 0.06 and r4["aprueba"] and r4["medidas"]["piezas"] == 1
           and abs(float((R4.vertices @ zo).max()) - z_borde) < 0.05,
           f"real, base a {sep:+} mm del reborde: mediana como lo pedido, una pieza, el borde incisal no se movió",
           f"{ {k: round(v, 3) for k, v in be.items() if isinstance(v, float)} } · {r4['avisos']}")
    rx = op("maryland", malla=malla, pontico=12, clic=clic.tolist(),
            ala={"radio_mm": 3.0, "espesor_mm": 0.7, "cemento_mm": 0.05, "fuente": BANCO},
            conector={"area_mm2": 6.0, "fuente": BANCO}, base_encia={"separacion_mm": -0.3, "fuente": "supuesto"})
    ok(not rx["aprueba"] and "fuente" in rx["avisos"][0], "real: la base sin fuente publicada no se adapta", rx["avisos"][0][:60])

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
