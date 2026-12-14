"""Llave de reducción, contra una escena de valor conocido y un caso real.

La escena: una losa de 40 × 30 abierta por abajo (como un escaneo) con la cara de arriba en z = 0 y un diente cilíndrico de radio 4 y alto 8 en (0, 5): el
objetivo. Lo tallado: la misma losa con un muñón de radio 3 y alto 6,5 en el mismo lugar (1,0 mm axial, 1,5 oclusal).
Con el eje vertical, la llave tiene la cara de adentro a la holgura del objetivo y la de afuera a holgura + pared; la
ranura (del lado vestibular, +y: el centro del escaneo queda atrás) saca el techo y la pared vestibular en el plano
x = 0, y la llave sigue siendo una pieza. Medida contra lo tallado: 1,5 mm oclusal y 1,0 axial.

El caso real: el 11 del caso 001 (banco público CC BY): el escaneo sin tallar (vuelto a su lugar) es el objetivo y la
misma arcada con la preparación de carilla de 0,5 mm es lo tallado; la llave tiene que medir 0,5 en la cara vestibular.
"""
import json
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import llave_reduccion as lr  # noqa: E402

FALLAS = []
FU = "banco de prueba (escena analítica), NO clínico"
Z = np.array([0.0, 0.0, 1.0])


def ok(cond, que, dato=""):
    print(("OK    " if cond else "FALLA ") + que + (f"  → {dato}" if dato != "" else ""))
    if not cond:
        FALLAS.append(que)


def malla(*solidos):
    import manifold3d as mf
    m = mf.Manifold.batch_boolean(list(solidos), mf.OpType.Add).to_mesh()
    t = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3].astype(float), np.asarray(m.tri_verts).astype(np.int64))
    t = t.subdivide_to_size(1.0)
    return np.asarray(t.vertices), np.asarray(t.faces)


def escena(radio, alto):
    import manifold3d as mf
    losa = mf.Manifold.cube([40, 30, 4], center=True).translate([0, 0, -2])
    Vs, Fs = malla(losa, mf.Manifold.cylinder(alto + 1, radio, radio, 96).translate([0, 5, -1]))
    t = trimesh.Trimesh(Vs, Fs, process=False)
    t.update_faces(~(t.triangles_center[:, 2] < -3.9))       # abierta por abajo, como un escaneo
    t.remove_unreferenced_vertices()
    return np.asarray(t.vertices), np.asarray(t.faces)


def cruces(m, o, d):
    loc, rayo, _ = m.ray.intersects_location(np.atleast_2d(o), np.atleast_2d(d), multiple_hits=True)
    loc = np.asarray(loc).reshape(-1, 3)
    return np.sort(loc[:, 2] if abs(d[2]) > 0.5 else loc[:, 1])


V, F = escena(4.0, 8.0)
Vt, Ft = escena(3.0, 6.5)
B = np.array([[-18, -13, 0], [18, -13, 0], [18, 13, 0], [-18, 13, 0]], float)
H, W = 0.1, 2.0
cotas = lr.CotasLlave(H, W, 1.5, 1.6, FU)
PUNTO = [0.0, 5.0, 8.0]

# ══ 1. La llave con una ranura vestibular y lo tallado ═════════════════════════════════════════════════════════════
r = lr.disenar(V, F, Z, B, cotas, ranuras=[{"punto": PUNTO, "lado": "vestibular"}], tallada=(Vt, Ft))
m = trimesh.Trimesh(r["vertices"], r["caras"])
ok(r["aprueba"] and r["estanca"] and r["cuerpos"] == 1, "aprueba: estanca y en una pieza (la mitad lingual la sostiene)",
   f"{r['avisos']}")
hol = r["medido"]["holgura"]
ok(abs(hol["mediana_mm"] - H) < 0.03, "la holgura medida es la declarada", f"{hol}")
fuera = cruces(m, [2.5, 3.0, 7.0], [0, 0, 1.0])
ok(len(fuera) == 2 and abs(fuera[0] - (8 + H)) < 0.06 and abs(fuera[1] - (8 + H + W)) < 0.06,
   "fuera de la ranura, sobre el diente: adentro a 8 + holgura, afuera a 8 + holgura + pared", f"{fuera.round(3)}")
lingual = cruces(m, [0.0, 2.0, 7.0], [0, 0, 1.0])
ok(len(lingual) == 2, "en la mitad lingual (y = 2, 3 mm del punto) el techo sigue", f"{lingual.round(3)}")
ranura = cruces(m, [0.0, 7.0, 7.0], [0, 0, 1.0])
ok(len(ranura) == 0, "en la ranura (y = 7) no hay techo", f"{ranura.round(3)}")
pared = cruces(m, [0.0, 25.0, 3.0], [0, -1.0, 0])
pared_al_lado = cruces(m, [2.5, 25.0, 3.0], [0, -1.0, 0])
# del lado vestibular del diente (y > 5): en la ranura nada; al costado, la pared (el rayo sigue y pega en la lingual)
ok((pared > 5).sum() == 0 and (pared_al_lado > 5).sum() == 2, "la pared vestibular está abierta en la ranura y sigue al costado",
   f"en x = 0: {pared.round(2)} · en x = 2,5: {pared_al_lado.round(2)}")
# el borde dibujado pasa a 2 mm del borde de la losa: la llave la envuelve, pero no baja de donde termina el escaneo
ok(m.bounds[0, 2] > -4.0 - 0.01 and r["medido"]["envuelve_el_borde_mm2"] > 0,
   "la llave envuelve el borde de la losa y no baja de donde termina el escaneo (z = −4)",
   f"z mín {m.bounds[0, 2]:.3f} · envuelve {r['medido']['envuelve_el_borde_mm2']} mm² · descartado {r['medido']['descartado_mm3']} mm³")
red = r["medido"]["ranuras"][0]["reduccion"]
ok(red["oclusal"] and abs(red["oclusal"]["min_mm"] - 1.5) < 0.05 and 1.5 - 0.05 < red["oclusal"]["mediana_mm"] < 1.7,
   "la reducción oclusal medida en la ranura es 1,5", f"{red['oclusal']}")
ok(red["axial"] and abs(red["axial"]["mediana_mm"] - 1.0) < 0.05, "la reducción axial medida en la ranura es 1,0",
   f"{red['axial']}")
ok(abs(r["medido"]["al_objetivo_min_mm"] - H) < 0.05, "lo más cerca que queda la llave del objetivo es la holgura",
   f"{r['medido']['al_objetivo_min_mm']}")

# ══ 1b. El diente en el borde del escaneo: la llave envuelve la cara vestibular ═════════════════════════════════════
def escena_borde():
    import manifold3d as mf
    losa = mf.Manifold.cube([40, 30, 4], center=True).translate([0, 0, -2])
    Vs, Fs = malla(losa, mf.Manifold.cylinder(9, 4, 4, 96).translate([0, 11, -1]))   # la cara vestibular en y = 15
    t = trimesh.Trimesh(Vs, Fs, process=False)
    t.update_faces(~(t.triangles_center[:, 2] < -3.9))
    t.remove_unreferenced_vertices()
    return np.asarray(t.vertices), np.asarray(t.faces)


Ve, Fe = escena_borde()
re_ = lr.disenar(Ve, Fe, Z, B, cotas)                       # el borde dibujado llega a y = 13, adentro de la huella
me_ = trimesh.Trimesh(re_["vertices"], re_["caras"])
vest = cruces(me_, [0.0, 25.0, 4.0], [0, -1.0, 0])
ok(re_["aprueba"] and len(vest) >= 2 and abs(vest[-1] - (15 + H + W)) < 0.06 and abs(vest[-2] - (15 + H)) < 0.06,
   "con la cara vestibular sobre el borde del escaneo, la llave la cubre igual (a 15 + holgura y 15 + holgura + pared)",
   f"cruces {vest.round(2)} · envuelve {re_['medido']['envuelve_el_borde_mm2']} mm²")
Badentro = np.array([[-12, -8, 0], [12, -8, 0], [12, 6, 0], [-12, 6, 0]], float)   # a más de 2 d del borde (8 mm)
rd = lr.disenar(Ve, Fe, Z, Badentro, cotas)
ok(rd["medido"]["envuelve_el_borde_mm2"] == 0, "contraprueba: con el borde lejos del borde del escaneo no se suma nada",
   f"{rd['medido']['envuelve_el_borde_mm2']} mm²")

# ══ 1c. La ranura horizontal, la ventana en cruz y el canal para la fresa ═══════════════════════════════════════════
# el punto sobre la cara vestibular del diente (y = 9) a z = 4. Horizontal de 1,6 × 6: saca la pared vestibular entre
# z = 3,2 y 4,8 para |x| < 3; el techo y la pared lingual quedan. Lo tallado está 1,0 mm adentro en la cara: la reducción
# axial en la banda es 1,0. La cruz suma la vertical de 1,6 de ancho entre z = 1 y 7.
ch = lr.CotasLlave(H, W, 1.5, 1.6, FU, ranura_largo_mm=6)
CARA = [0.0, 9.0, 4.0]
rh = lr.disenar(V, F, Z, B, ch, ranuras=[{"punto": CARA, "lado": "vestibular", "tipo": "horizontal"}], tallada=(Vt, Ft))
mh = trimesh.Trimesh(rh["vertices"], rh["caras"])
en_banda, fuera_banda = cruces(mh, [0.0, 25.0, 4.0], [0, -1.0, 0]), cruces(mh, [0.0, 25.0, 6.0], [0, -1.0, 0])
ok(rh["aprueba"] and rh["cuerpos"] == 1 and len(en_banda) == 2 and len(fuera_banda) == 4
   and len(cruces(mh, [0.0, 5.0, 7.0], [0, 0, 1.0])) == 2,
   "horizontal: en la banda (z = 4) sólo queda la pared lingual; arriba (z = 6) las dos; el techo sigue; una pieza",
   f"{len(en_banda)} · {len(fuera_banda)} cruces · {rh['avisos']}")
ax = rh["medido"]["ranuras"][0]["reduccion"]["axial"]
ok(ax is not None and abs(ax["mediana_mm"] - 1.0) < 0.05, "horizontal: la reducción axial medida en la banda es 1,0",
   f"{ax}")
rc = lr.disenar(V, F, Z, B, ch, ranuras=[{"punto": CARA, "lado": "vestibular", "tipo": "cruz"}])
mc = trimesh.Trimesh(rc["vertices"], rc["caras"])
ok(rc["aprueba"] and len(cruces(mc, [0.0, 25.0, 6.5], [0, -1.0, 0])) == 2 and len(cruces(mc, [2.0, 25.0, 6.5], [0, -1.0, 0])) == 4
   and len(cruces(mc, [2.0, 25.0, 4.0], [0, -1.0, 0])) == 2,
   "cruz: el brazo vertical abre x = 0 en z = 6,5 (no x = 2), y el horizontal abre x = 2 en z = 4")
# el canal en (0, 9, 5): la normal es +y. Fresa de 1 mm, 6 mm del tope a la punta, 0,5 de profundidad: el tope queda a
# 5,5 de la cara (la torre sobresale de la pared, que está a 2,1)
cf = lr.CotasLlave(H, W, 1.5, 1.6, FU, canal_fresa_mm=1.0, canal_fresa_largo_mm=6.0, canal_profundidad_mm=0.5,
                   fuente_reduccion="banco de prueba, NO clínico")
rf = lr.disenar(V, F, Z, B, cf, canales=[[0.0, 9.0, 5.0]])
mf_ = trimesh.Trimesh(rf["vertices"], rf["caras"])
cn = rf["medido"]["canales"][0]
ok(rf["aprueba"] and cn["llega"] and cn["libre"] and abs(cn["tope_medido_mm"] - 5.5) < 0.05 and abs(cn["profundidad_mm"] - 0.5) < 0.05,
   "canal: libre, el tope medido a 5,5 de la cara y la fresa entra 0,5", f"{cn} · {rf['avisos']}")
ok(not mf_.contains([[0.0, 9.0 + 3.0, 5.0]])[0] and mf_.contains([[1.35, 9.0 + 3.0, 5.0]])[0]
   and not mf_.contains([[0.0, 9.0 + 6.0, 5.0]])[0],
   "canal: el agujero vacío (r 0,6), la torre alrededor (r 2,1) y nada por encima del tope")
cf2 = lr.CotasLlave(H, W, 1.5, 1.6, FU, canal_fresa_mm=1.0, canal_fresa_largo_mm=2.4, canal_profundidad_mm=0.5,
                    fuente_reduccion="banco de prueba, NO clínico")
rf2 = lr.disenar(V, F, Z, B, cf2, canales=[[0.0, 9.0, 5.0]])
ok(not rf2["aprueba"] and not rf2["medido"]["canales"][0]["llega"] and any("no llega" in x for x in rf2["avisos"]),
   "contraprueba: una fresa de 2,4 mm (tope a 1,9, la pared a 2,1): no llega, avisa y no aprueba", f"{rf2['avisos']}")
for kw, que in ((dict(canal_fresa_mm=1.0, canal_fresa_largo_mm=6.0, canal_profundidad_mm=0.5), "un canal sin la fuente de la profundidad"),
                (dict(ranura_largo_mm=30), "una ranura de 30 mm de largo")):
    try:
        lr.disenar(V, F, Z, B, lr.CotasLlave(H, W, 1.5, 1.6, FU, **kw), canales=[[0.0, 9.0, 5.0]])
        ok(False, f"se niega {que}")
    except ValueError as e:
        ok(True, f"se niega {que}", str(e))
try:
    lr.disenar(V, F, Z, B, cotas, ranuras=[{"punto": CARA, "lado": "vestibular", "tipo": "horizontal"}])
    ok(False, "se niega una ranura horizontal sin largo")
except ValueError as e:
    ok(True, "se niega una ranura horizontal sin largo", str(e))

# ══ 1d. Las guías por etapa ══════════════════════════════════════════════════════════════════════════════════════
# el diente de radio 4 y alto 8: borde incisal en z = 8, división en z = 4, margen en z = 1 (sobre la cara, y = 9).
# Incisal 1,5: la ventana de lado a lado desde z = 6,5 (arriba nada de llave en |x| < 3, abajo las dos paredes).
# Vestibular incisal: sin pared vestibular entre 4 y 8, el techo queda. Vestibular cervical: entre 1 y 4. Margen: la
# banda de 1,6 centrada en 1. Talladas: el diente de alto 6,5 (incisal 1,5) y el de radio 3,5 (0,5 en la cara)
FR = "banco de prueba, NO clínico"
ce = lr.CotasLlave(H, W, 1.5, 1.6, FU, ranura_largo_mm=6, fuente_reduccion=FR)
PROF = {"incisal": 1.5, "vestibular_incisal": 0.5, "vestibular_cervical": 0.5, "cervical": 0.3}
V_inc, F_inc = escena(4.0, 6.5)
V_ves, F_ves = escena(3.5, 6.5)
ET = lr.disenar_etapas(V, F, Z, B, ce, [0.0, 9.0, 8.0], [0.0, 9.0, 4.0], [0.0, 9.0, 1.0], PROF,
                       talladas={"incisal": (V_inc, F_inc), "vestibular_incisal": (V_ves, F_ves),
                                 "vestibular_cervical": (V_ves, F_ves), "cervical": (V_ves, F_ves)})
g = {x["etapa"]: x for x in ET["guias"]}
M = {e: trimesh.Trimesh(x["vertices"], x["caras"]) for e, x in g.items()}
ok(ET["aprueba"] and [x["orden"] for x in ET["guias"]] == [1, 2, 3, 4] and all(x["cuerpos"] == 1 for x in ET["guias"]),
   "etapas: cuatro guías en orden, cada una en una pieza, aprueban", f"{ET['avisos']}")
hz = lambda e, z, x=0.0: len(cruces(M[e], [x, 25.0, z], [0, -1.0, 0]))  # noqa: E731
vt = lambda e, x=0.0: len(cruces(M[e], [x, 5.0, 30.0], [0, 0, -1.0]))  # noqa: E731
ok(hz("incisal", 7.0) == 0 and hz("incisal", 6.0) == 4 and vt("incisal") == 0 and vt("incisal", 4.0) == 2,
   "incisal: arriba de 6,5 nada (de lado a lado, sin techo); abajo las dos paredes; fuera de |x| < 3 el techo sigue",
   f"{hz('incisal', 7.0)} · {hz('incisal', 6.0)} · {vt('incisal')} · {vt('incisal', 4.0)}")
ok(hz("vestibular_incisal", 6.0) == 2 and hz("vestibular_incisal", 2.0) == 4 and vt("vestibular_incisal") == 2,
   "vestibular incisal: entre 4 y 8 sólo la pared lingual; abajo las dos; el techo queda",
   f"{hz('vestibular_incisal', 6.0)} · {hz('vestibular_incisal', 2.0)} · {vt('vestibular_incisal')}")
ok(hz("vestibular_cervical", 2.5) == 2 and hz("vestibular_cervical", 6.0) == 4 and hz("vestibular_cervical", 0.5) == 4,
   "vestibular cervical: entre 1 y 4 sólo la lingual; arriba y abajo, las dos")
ok(hz("cervical", 1.0) == 2 and hz("cervical", 2.2) == 4 and hz("cervical", 0.0) == 4,
   "margen: la banda de 0,2 a 1,8 abierta; a 2,2 y a 0 la pared sigue")
med = {e: x.get("reduccion_medida_mm") for e, x in g.items()}
ok(abs(med["incisal"] - 1.5) < 0.05 and abs(med["vestibular_incisal"] - 0.5) < 0.05
   and abs(med["vestibular_cervical"] - 0.5) < 0.05 and abs(med["cervical"] - 0.5) < 0.05,
   "etapas: la reducción medida en cada ventana (incisal 1,5 en las caras incisales; vestibular 0,5 en las axiales)", f"{med}")
# el número de cada guía, en hueco sobre el techo: la grilla 5 × 7 del dígito, 0,4 mm donde hay celda y nada fuera
from grabar_id import _mascara_texto  # noqa: E402
ok(all(x["numero"] and x["numero"]["texto"] == str(x["orden"]) and x["estanca"] for x in ET["guias"]),
   "etapas: cada guía lleva grabado su número de orden y sigue estanca", f"{[x['numero'] for x in ET['guias']]}")
_R = lr.ferula.marco(Z)
_tg, _ = lr._direcciones((np.array([0.0, 9.0, 8.0]) @ _R.T)[:2], (B @ _R.T)[:, :2], (V @ _R.T)[:, :2].mean(0), "vestibular")
_up, _cel = np.array([-_tg[1], _tg[0]]), lr.NUMERO_ALTO_MM / 7
sin_n = lr.disenar_etapas(V, F, Z, B, ce, [0.0, 9.0, 8.0], [0.0, 9.0, 4.0], [0.0, 9.0, 1.0], {"incisal": 1.5}, numerar=False)
m_sin, g1 = trimesh.Trimesh(sin_n["guias"][0]["vertices"], sin_n["guias"][0]["caras"]), g["incisal"]
C1, Mk = np.array(g1["numero"]["centro_planta"]), _mascara_texto("1")
hondo = []
for fy in range(7):
    for fx in range(5):
        q = np.r_[C1 + _tg * ((fx + 0.5 - 2.5) * _cel) + _up * ((3.5 - fy - 0.5) * _cel), 30.0] @ _R
        hondo.append((bool(Mk[fy, fx]), cruces(m_sin, q, [0, 0, -1.0])[-1] - cruces(M["incisal"], q, [0, 0, -1.0])[-1]))
dentro = [x for m_, x in hondo if m_]
fuera = [x for m_, x in hondo if not m_]
ok(np.abs(np.array(dentro) - lr.NUMERO_HONDO_MM).max() < 0.01 and np.abs(fuera).max() < 0.01,
   "etapas: el «1» en hueco: 0,40 en sus 10 celdas, 0 en las otras 25", f"{np.round(dentro, 3).tolist()}")
fina = lr.disenar_etapas(V, F, Z, B, lr.CotasLlave(H, W, 1.8, 1.6, FU, ranura_largo_mm=6, fuente_reduccion=FR),
                         [0.0, 9.0, 8.0], [0.0, 9.0, 4.0], [0.0, 9.0, 1.0], {"vestibular_cervical": 0.5})
ok(fina["guias"][0]["numero"] is None and any("no se grabó el número" in x for x in fina["avisos"]),
   "contraprueba: con un mínimo de 1,8 en 2 de pared (0,4 de hueco no entra) no graba y lo dice", f"{fina['avisos'][-1][:90]}")
# contraprueba: lo tallado sólo 0,2 en la cara: la etapa vestibular avisa y dice cuánto
V_poco, F_poco = escena(3.8, 8.0)
ep = lr.disenar_etapas(V, F, Z, B, ce, [0.0, 9.0, 8.0], [0.0, 9.0, 4.0], [0.0, 9.0, 1.0], {"vestibular_incisal": 0.5},
                       talladas={"vestibular_incisal": (V_poco, F_poco)})
ok(len(ep["guias"]) == 1 and any("menos que los 0,50" in x for x in ep["avisos"])
   and abs(ep["guias"][0]["reduccion_medida_mm"] - 0.2) < 0.05,
   "contraprueba: tallado 0,2 de 0,5 pedidos: la guía lo mide y avisa", f"{ep['avisos']}")
for args, kw, que in ((([0.0, 9.0, 8.0], [0.0, 9.0, 4.0], [0.0, 9.0, 1.0], PROF), {}, "sin la fuente de las profundidades"),
                      (([0.0, 9.0, 4.0], [0.0, 9.0, 8.0], [0.0, 9.0, 1.0], PROF), {}, "los puntos al revés"),
                      (([0.0, 9.0, 8.0], [0.0, 9.0, 6.0], [0.0, 9.0, 1.0], {"incisal": 2.5}), {}, "la incisal más abajo que la división"),
                      (([0.0, 9.0, 8.0], [0.0, 9.0, 4.0], [0.0, 9.0, 1.0], {"lingual": 0.5}), {}, "una etapa que no existe")):
    try:
        lr.disenar_etapas(V, F, Z, B, lr.CotasLlave(H, W, 1.5, 1.6, FU, ranura_largo_mm=6,
                                                    fuente_reduccion="" if "fuente" in que else FR), *args, **kw)
        ok(False, f"etapas: se niega {que}")
    except ValueError as e:
        ok("fuente" in str(e) if "fuente" in que else "al revés" not in que or "los puntos van" in str(e),
           f"etapas: se niega {que}", str(e)[:70])
        if "más abajo" in que:
            ok("más abajo que la división" in str(e), "etapas: la incisal de 2,5 con la división a 2 mm del borde se niega por eso",
               str(e)[:70])

# ══ 2. Contrapruebas ══════════════════════════════════════════════════════════════════════════════════════════════
r0 = lr.disenar(V, F, Z, B, cotas)
m0 = trimesh.Trimesh(r0["vertices"], r0["caras"])
ok(len(cruces(m0, [0.0, 7.0, 7.0], [0, 0, 1.0])) == 2, "contraprueba: sin ranura, ahí hay techo")
rl = lr.disenar(V, F, Z, B, cotas, ranuras=[{"punto": PUNTO, "lado": "lingual"}])
ml = trimesh.Trimesh(rl["vertices"], rl["caras"])
ok(rl["cuerpos"] == 1 and len(cruces(ml, [0.0, 3.0, 7.0], [0, 0, 1.0])) == 0 and len(cruces(ml, [0.0, 8.0, 7.0], [0, 0, 1.0])) == 2,
   "contraprueba: del lado lingual, la ranura se abre atrás (y = 3) y el techo de adelante queda (y = 8)")
rs = lr.disenar(V, F, Z, B, cotas, ranuras=[{"punto": PUNTO, "lado": "vestibular"}], tallada=(V, F))
ok(not rs["aprueba"] and rs["medido"]["ranuras"][0]["reduccion"]["puntos_tallados"] == 0
   and any("no está tallado" in a for a in rs["avisos"]),
   "contraprueba: con lo tallado igual al objetivo no mide reducción y lo dice", f"{rs['avisos']}")
cm = lr.CotasLlave(H, W, 1.5, 1.6, FU, reduccion_minima_mm=1.2, fuente_reduccion="banco de prueba")
rm = lr.disenar(V, F, Z, B, cm, ranuras=[{"punto": PUNTO, "lado": "vestibular"}], tallada=(Vt, Ft))
ok(any("axial es de 1,00" in a for a in rm["avisos"]) and not any("oclusal o incisal es de" in a for a in rm["avisos"]),
   "pidiendo 1,2 mínimo: avisa la axial (mediana 1,0) y no la oclusal (1,5)", f"{rm['avisos']}")

# ══ 3. Se niega ═══════════════════════════════════════════════════════════════════════════════════════════════════
for que, c in (("sin fuente", lr.CotasLlave(H, W, 1.5, 1.6, "")),
               ("con una fuente «supuesta»", lr.CotasLlave(H, W, 1.5, 1.6, "valores supuestos")),
               ("ranura de 5 mm", lr.CotasLlave(H, W, 1.5, 5.0, FU)),
               ("holgura de 0,8", lr.CotasLlave(0.8, W, 1.5, 1.6, FU)),
               ("pared bajo el mínimo", lr.CotasLlave(H, 1.0, 1.5, 1.6, FU)),
               ("reducción mínima sin su fuente", lr.CotasLlave(H, W, 1.5, 1.6, FU, reduccion_minima_mm=1.0))):
    try:
        lr.disenar(V, F, Z, B, c)
        ok(False, f"se niega: {que}")
    except ValueError as e:
        ok(True, f"se niega: {que}", str(e))
try:
    lr.disenar(V, F, Z, B, cotas, ranuras=[{"punto": PUNTO, "lado": "mesial"}])
    ok(False, "se niega: un lado que no es vestibular ni lingual")
except ValueError as e:
    ok(True, "se niega: un lado que no es vestibular ni lingual", str(e))

# ══ 4. Por el servidor ════════════════════════════════════════════════════════════════════════════════════════════
import tempfile  # noqa: E402

import servidor  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    est = {"salida": d, "mallas": {"obj": (V, F), "tal": (Vt, Ft)}, "margenes": {}, "rutas": {}}
    op = servidor.OPERACIONES["llave_reduccion"][0]
    args = {"malla": "obj", "eje": Z.tolist(), "borde": B.tolist(), "tallada": "tal",
            "cotas": {"holgura_mm": H, "espesor_mm": W, "espesor_minimo_mm": 1.5, "ranura_mm": 1.6, "fuente": FU},
            "ranuras": [{"punto": PUNTO, "lado": "vestibular"}]}
    s = op(est, args)
    ok(s["aprueba"] and trimesh.load(os.path.join(d, s["stl"])).is_watertight,
       "la op escribe la llave estanca", os.path.basename(s.get("stl", "")))
    json.dumps(s)
    ok(True, "la respuesta de la op se puede mandar como JSON")
    s2 = op(est, {**args, "cotas": {**args["cotas"], "fuente": ""}})
    ok(not s2["aprueba"] and any("fuente" in a for a in s2["avisos"]), "la op sin fuente lo dice", f"{s2['avisos']}")

# ══ 5. Un caso real: el 11 del caso 001 con la carilla de 0,5 mm (banco público CC BY) ═════════════════════════════
REAL = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/carillas/001_11")
if os.path.exists(REAL):
    import cubeta as cu
    import protesis_total as pt
    v = json.load(open(os.path.join(REAL, "verdad.json")))
    T = np.array(json.load(open(os.path.join(REAL, "preop.json")))["T_preop_a_tallada"])
    pre = trimesh.load(os.path.join(REAL, "preop.stl"))
    pre.apply_transform(T)
    tal = trimesh.load(os.path.join(REAL, "arcada_superior_preparada.stl"))
    diente = trimesh.load(os.path.join(REAL, "diente_original.stl"))
    eje = pt.eje_del_reborde(pre.vertices, pre.faces)
    if (diente.vertices.mean(0) - pre.vertices.mean(0)) @ eje < 0:
        eje = -eje
    punta = diente.vertices[np.argmax(diente.vertices @ eje)]
    # el sector anterior: las caras a menos de 20 mm del 11 en planta
    Rr = lr.ferula.marco(eje)
    Lc = pre.triangles_center @ Rr.T
    cerca = np.linalg.norm(Lc[:, :2] - (punta @ Rr.T)[:2], axis=1) < 20
    sector = pre.submesh([np.flatnonzero(cerca)], append=True)
    Br = cu.borde_propuesto(sector.vertices, sector.faces, eje, 1.0)
    cr = cotas
    rr = lr.disenar(pre.vertices, pre.faces, eje, Br, cr, ranuras=[{"punto": punta, "lado": "vestibular"}],
                    tallada=(tal.vertices, tal.faces))
    ok(rr["estanca"] and rr["cuerpos"] == 1, "caso real 001 (11): la llave estanca, en una pieza", f"{rr['avisos']}")
    red = rr["medido"]["ranuras"][0]["reduccion"]
    esperada = float(eval(v["parametros"])["reduccion_mm"]) if isinstance(v["parametros"], str) else v["parametros"]["reduccion_mm"]
    ok(red["axial"] and abs(red["axial"]["mediana_mm"] - esperada) < 0.06,
       f"caso real: la reducción vestibular medida en la ranura es la de la preparación ({esperada} mm)", f"{red}")
    ok(rr["aprueba"], "caso real: aprueba", f"{rr['avisos']}")
    # la ranura horizontal a 4 mm del borde incisal, sobre la cara vestibular del 11 (el punto más vestibular a esa
    # altura, junto a la línea media del diente): ahí la carilla también es de 0,5
    cara11 = [7.18, -3.94, 33.59]
    rh = lr.disenar(pre.vertices, pre.faces, eje, Br, lr.CotasLlave(H, W, 1.5, 1.6, FU, ranura_largo_mm=6),
                    ranuras=[{"punto": cara11, "lado": "vestibular", "tipo": "horizontal"}], tallada=(tal.vertices, tal.faces))
    axh = rh["medido"]["ranuras"][0]["reduccion"]["axial"]
    ok(rh["estanca"] and rh["cuerpos"] == 1 and axh and abs(axh["mediana_mm"] - esperada) < 0.06,
       f"caso real: la ranura horizontal mide la reducción vestibular de lado a lado ({esperada} mm)", f"{axh}")
    # un canal a 3 mm del borde: fresa de 1 mm, 6 del tope a la punta, 0,5 de profundidad
    rc = lr.disenar(pre.vertices, pre.faces, eje, Br,
                    lr.CotasLlave(H, W, 1.5, 1.6, FU, canal_fresa_mm=1.0, canal_fresa_largo_mm=6.0, canal_profundidad_mm=0.5,
                                  fuente_reduccion="banco de prueba, NO clínico"), canales=[[7.2, -4.97, 33.62]])
    cn = rc["medido"]["canales"][0]
    ok(rc["estanca"] and rc["cuerpos"] == 1 and cn["llega"] and cn["libre"] and abs(cn["profundidad_mm"] - 0.5) < 0.05,
       "caso real: el canal queda libre y, con la fresa apoyada en su tope, entra 0,5", f"{cn}")
    # la ventana de la carilla se afina hacia su margen: el mínimo en la ranura es el del borde de la ventana
    ok(red["axial"]["min_mm"] < 0.3 and red["axial"]["max_mm"] < esperada + 0.06,
       "caso real: el mínimo es el del borde de la ventana (se afina) y el máximo no pasa la reducción pedida",
       f"mín {red['axial']['min_mm']} · máx {red['axial']['max_mm']}")
    # la guía de la mitad incisal vestibular sobre el 11: división a 4 mm del borde (cara11), margen 3 mm más abajo
    # sobre la cara; lo tallado es la carilla de 0,5 (en ventana: sin reducción incisal)
    from distancia import mas_cercano as _mc
    marg = _mc(pre, (np.asarray(cara11) - 3.0 * eje)[None])[0][0]
    eg = lr.disenar_etapas(pre.vertices, pre.faces, eje, Br,
                           lr.CotasLlave(H, W, 1.5, 1.6, FU, ranura_largo_mm=6, fuente_reduccion="banco de prueba, NO clínico"),
                           punta, cara11, marg, {"vestibular_incisal": esperada},
                           talladas={"vestibular_incisal": (tal.vertices, tal.faces)})
    gi = eg["guias"][0]
    ok(gi["estanca"] and gi["cuerpos"] == 1 and gi["reduccion_medida_mm"] is not None
       and abs(gi["reduccion_medida_mm"] - esperada) < 0.06,
       f"caso real: la guía de la mitad incisal vestibular mide la carilla ({esperada} mm)",
       f"{gi['reduccion_medida_mm']} · {eg['avisos']}")
else:
    print("(sin el caso real 001_11: se salta)")

print("\nTODO OK" if not FALLAS else f"\n{len(FALLAS)} FALLAS")
sys.exit(1 if FALLAS else 0)
