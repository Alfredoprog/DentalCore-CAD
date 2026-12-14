"""Cubeta individual, contra una escena de valor conocido y un caso real.

La escena: una losa plana de 40 × 30 con la cara de arriba en z = 0 y un diente cilíndrico de radio 4 y alto 6 en el
centro. Con el eje vertical, el intradós de la cubeta sobre la losa tiene que quedar a z = espaciador y la cara de
afuera a espaciador + pared; sobre el diente, a 6 + espaciador y 6 + espaciador + pared. Otra escena con un hongo (el
diente más ancho arriba) prueba el bloqueo: la cubeta no entra debajo del ala.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import cubeta as cu  # noqa: E402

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


def escena(hongo=False):
    import manifold3d as mf
    losa = mf.Manifold.cube([40, 30, 4], center=True).translate([0, 0, -2])
    if not hongo:
        return malla(losa, mf.Manifold.cylinder(6, 4, 4, 64))
    return malla(losa, mf.Manifold.cylinder(4, 3, 3, 64), mf.Manifold.cylinder(3, 4.5, 4.5, 64).translate([0, 0, 4]))


def rayos_arriba(m, xy, z0):
    """Las alturas de cada cruce de la vertical por (x, y) desde z0 hacia arriba."""
    o = np.c_[xy, np.full(len(xy), z0)]
    loc, rayo, _ = m.ray.intersects_location(o, np.repeat([[0, 0, 1.0]], len(o), 0), multiple_hits=True)
    return [np.sort(loc[rayo == i, 2]) for i in range(len(o))]


V, F = escena()

# ══ 1. El borde propuesto ════════════════════════════════════════════════════════════════════════════════════════
B = cu.borde_propuesto(V, F, Z, 3.0)
lo, hi = B[:, :2].min(0), B[:, :2].max(0)
ok(np.abs(lo - [-17, -12]).max() < 0.5 and np.abs(hi - [17, 12]).max() < 0.5,
   "la huella de 40 × 30 achicada 3 mm da 34 × 24", f"{lo.round(2)} … {hi.round(2)}")
B0 = cu.borde_propuesto(V, F, Z, 0.0)
ok(np.abs(B0[:, :2].max(0) - [20, 15]).max() < 0.5, "contraprueba: sin retiro, el borde es la huella entera",
   f"{B0[:, :2].max(0).round(2)}")
# una arcada inferior: la U con el lugar de la lengua abierto atrás; y un agujero cerrado del escaneo se rellena
import manifold3d as mf  # noqa: E402
U = (mf.Manifold.cube([40, 30, 4], center=True) - mf.Manifold.cube([20, 22, 6], center=True).translate([0, 5, 0])
     - mf.Manifold.cube([2, 2, 6], center=True).translate([0, -12, 0])).translate([0, 0, -2])
Vu, Fu = malla(U)
Bu = cu.borde_propuesto(Vu, Fu, Z, 1.0)
from matplotlib.path import Path  # noqa: E402
camino = Path(Bu[:, :2])
ok(not camino.contains_point([0, 5]), "la U: el lugar de la lengua queda afuera del borde")
ok(camino.contains_point([0, -12]), "un agujero cerrado del escaneo (2 × 2) queda adentro: se rellena")
try:
    cu.borde_propuesto(Vu, Fu, Z, 6.0)
    ok(False, "más angosta que el retiro: se niega")
except ValueError as e:
    ok("no queda cubeta" in str(e), "con la U de brazos de 10 mm y 6 de retiro (5 + 5): se niega", str(e))

# ══ 2. La cubeta entera: espaciador, pared, tope, mango y perforaciones ═══════════════════════════════════════════
S, W = 2.0, 2.5
cotas = cu.CotasCubeta(S, W, 2.0, FU, tope_mm=2.0, mango_largo_mm=10, mango_ancho_mm=8, mango_espesor_mm=3,
                       perforacion_mm=1.5, perforacion_paso_mm=5)
r = cu.disenar(V, F, Z, B, cotas, topes=[[0, 0, 6]], mango=[0, -12, 0])
m = trimesh.Trimesh(r["vertices"], r["caras"], process=False)
ok(r["aprueba"] and r["estanca"] and r["cuerpos"] == 1, "aprueba, estanca y en una pieza", f"{r['avisos']}")
esp = r["medido"]["espaciador"]
ok(abs(esp["mediana_mm"] - S) < 0.02 and esp["min_mm"] > S - 0.05, "el espaciador medido es el declarado (2 mm)",
   f"mediana {esp['mediana_mm']:.3f} · mín {esp['min_mm']:.3f}")
xy_losa = np.array([[x, y] for x in (-14, -10, 10, 14) for y in (4, 8)])
cruces = [c for c in rayos_arriba(m, xy_losa, 0.01) if len(c) >= 2]
ok(len(cruces) >= 5 and abs(np.median([c[0] for c in cruces]) - S) < 0.1 and abs(np.median([c[-1] for c in cruces]) - S - W) < 0.1,
   "sobre la losa: intradós a z = 2 y cara de afuera a z = 4,5",
   f"{np.median([c[0] for c in cruces]):.3f} · {np.median([c[-1] for c in cruces]):.3f} ({len(cruces)} verticales)")
c_d = rayos_arriba(m, np.array([[2.6, 0.0], [-2.6, 0.0], [0.0, 2.6]]), 6.01)
c_d = [c for c in c_d if len(c) >= 2]
ok(len(c_d) >= 2 and abs(np.median([c[0] for c in c_d]) - 6 - S) < 0.1 and abs(np.median([c[-1] for c in c_d]) - 6 - S - W) < 0.1,
   "sobre el diente: intradós a z = 8 y cara de afuera a z = 10,5",
   f"{np.median([c[0] for c in c_d]):.3f} · {np.median([c[-1] for c in c_d]):.3f}")
pa = r["medido"]["pared"]
ok(abs(pa["mediana_mm"] - W) < 0.03 and pa["min_mm"] > W - 0.05, "la pared medida lejos del borde es la declarada (2,5)",
   f"mediana {pa['mediana_mm']} · mín {pa['min_mm']} · en el borde {pa['borde_min_mm']:.2f}")
t = r["medido"]["topes"][0]
ok(t["toca_la_cubeta"] and t["apoya_mm"] < 0.05 and m.contains([[0, 0, 7.0]])[0],
   "el tope llena el espaciador sobre el diente y apoya en él", f"apoya a {t['apoya_mm']} mm")
mg = r["medido"]["mango"]
ok(m.contains([[0, -18, 3.0]])[0] and mg["al_tejido_min_mm"] > S - 0.06,
   "el mango sale hacia afuera de la arcada y no baja del tejido más el espaciador", f"al tejido {mg['al_tejido_min_mm']} mm")
pf = r["medido"]["perforaciones"]
ok(pf["hechas"] >= 6 and pf["atraviesan"] == pf["hechas"], "las perforaciones atraviesan todas", f"{pf}")

# ══ 2b. El mango en L con las esquinas redondeadas y los apoyos para los dedos ═══════════════════════════════════
# el mango sale de (0, −12) hacia −y: la placa de y = −9 a −22, de z = 1,5 a 4,5 (el techo); el brazo, en su punta (y de
# −19 a −22), sube 8 mm sobre el techo: hasta z = 12,5. El apoyo de 8 mm en (12, 6), sobre la losa: el techo ahí está a
# 4,5, el apoyo llega a 7,5; el espaciador debajo (z de 0 a 2) sigue vacío. Lejos del diente: la cáscara que lo
# cubre baja en rampa hasta 8,5 mm de su eje, y ahí el techo debajo del apoyo es más alto (lo más alto es lo que vale).
cl = cu.CotasCubeta(S, W, 2.0, FU, mango_largo_mm=10, mango_ancho_mm=8, mango_espesor_mm=3, mango_alto_mm=8,
                    apoyo_mm=8, apoyo_alto_mm=3, perforacion_mm=1.5, perforacion_paso_mm=5)
rl = cu.disenar(V, F, Z, B, cl, mango=[0, -12, 0], apoyos=[[12, 6, 0], [-12, 6, 0]])
ml = trimesh.Trimesh(rl["vertices"], rl["caras"], process=False)
ok(rl["aprueba"] and rl["cuerpos"] == 1, "con el mango en L y dos apoyos: aprueba, en una pieza", f"{rl['avisos']}")
mgl = rl["medido"]["mango"]
ok(abs(mgl["sube_mm"] - 8) < 0.05 and abs(mgl["sale_mm"] - 10) < 0.05 and ml.contains([[0, -20.5, 11.5]])[0]
   and not ml.contains([[0, -15, 8.0]])[0],
   "el brazo sube 8 mm sobre el techo en la punta (y = −20,5, z = 11,5 adentro) y no antes (y = −15, z = 8 afuera)",
   f"sube {mgl['sube_mm']} · sale {mgl['sale_mm']}")
ok(not ml.contains([[3.6, -21.6, 3.0]])[0] and ml.contains([[0, -21.6, 3.0]])[0],
   "la esquina de la placa está redondeada (1,5 mm): el rincón (3,6; −21,6) queda afuera, el medio del canto adentro",
   f"radio {mgl['esquinas_mm']}")
ap = rl["medido"]["apoyos"]
ok(len(ap) == 2 and all(abs(x["sobre_el_techo_mm"] - 3) < 0.05 and x["toca_la_cubeta"] and x["entero"] for x in ap)
   and ml.contains([[12, 6, 7.2]])[0] and not ml.contains([[12, 6, 7.8]])[0] and not ml.contains([[12, 6, 1.0]])[0],
   "cada apoyo llega 3 mm sobre el techo (z = 7,5) y deja el espaciador vacío debajo",
   f"{[x['sobre_el_techo_mm'] for x in ap]} · al tejido {[x['al_tejido_min_mm'] for x in ap]}")
pfl = rl["medido"]["perforaciones"]
ok(pfl["hechas"] >= 4 and pfl["atraviesan"] == pfl["hechas"], "con los apoyos, las perforaciones siguen atravesando todas",
   f"{pfl}")
# contrapruebas: sin brazo no sube; un apoyo pegado al borde queda cortado y no aprueba
rp0 = cu.disenar(V, F, Z, B, cu.CotasCubeta(S, W, 2.0, FU, mango_largo_mm=10, mango_ancho_mm=8, mango_espesor_mm=3),
                 mango=[0, -12, 0])
mp0 = trimesh.Trimesh(rp0["vertices"], rp0["caras"], process=False)
ok(not mp0.contains([[0, -20.5, 11.5]])[0] and abs(rp0["medido"]["mango"]["sube_mm"]) < 0.05
   and not mp0.contains([[3.8, -21.8, 3.0]])[0],
   "contraprueba: sin brazo, el mango es la placa plana (no sube) y también con las esquinas redondeadas (2 mm)",
   f"sube {rp0['medido']['mango']['sube_mm']}")
rb = cu.disenar(V, F, Z, B, cu.CotasCubeta(S, W, 2.0, FU, apoyo_mm=8, apoyo_alto_mm=3), apoyos=[[15, 9, 0]])
ok(not rb["aprueba"] and not rb["medido"]["apoyos"][0]["entero"] and any("cortado" in x for x in rb["avisos"]),
   "contraprueba: un apoyo a 2 mm del borde queda cortado: avisa y no aprueba", f"{rb['avisos']}")
for kw, que in ((dict(apoyo_mm=8, apoyo_alto_mm=0.5), "un apoyo de 0,5 mm de alto"),
                (dict(mango_largo_mm=5, mango_ancho_mm=8, mango_espesor_mm=3, mango_alto_mm=8), "un brazo sobre un mango más corto que el doble de su espesor")):
    try:
        cu.disenar(V, F, Z, B, cu.CotasCubeta(S, W, 2.0, FU, **kw), mango=[0, -12, 0])
        ok(False, f"se niega {que}")
    except ValueError as e:
        ok(True, f"se niega {que}", str(e))
try:
    cu.disenar(V, F, Z, B, cu.CotasCubeta(S, W, 2.0, FU), apoyos=[[10, 5, 0]])
    ok(False, "se niega a poner apoyos sin su diámetro")
except ValueError as e:
    ok(True, "se niega a poner apoyos sin su diámetro", str(e))

# ══ 3. Contrapruebas: otro espaciador, sin tope, sin mango, sin perforar ═════════════════════════════════════════
r0 = cu.disenar(V, F, Z, B, cu.CotasCubeta(0.5, W, 2.0, FU))
m0 = trimesh.Trimesh(r0["vertices"], r0["caras"], process=False)
c0 = [c for c in rayos_arriba(m0, xy_losa, 0.01) if len(c) >= 2]
ok(abs(np.median([c[0] for c in c0]) - 0.5) < 0.1, "contraprueba: con 0,5 de espaciador, el intradós baja a z = 0,5",
   f"{np.median([c[0] for c in c0]):.3f}")
ok(not m0.contains([[0, 0, 6.3]])[0], "contraprueba: sin tope, sobre el diente queda el espaciador vacío")
ok(not m0.contains([[0, -18, 3.0]])[0], "contraprueba: sin mango, afuera no hay nada")
ok(r0["medido"]["perforaciones"]["hechas"] == 0 and len(c0) == len(xy_losa),
   "contraprueba: sin perforar, todas las verticales sobre la losa cruzan la pared", f"{len(c0)} de {len(xy_losa)}")

# ══ 3b. La cubeta abierta: una ventana de 10 mm sobre el «transferente» (el cilindro del medio) ═════════════════════
cv = cu.CotasCubeta(S, W, 2.0, FU, perforacion_mm=1.5, perforacion_paso_mm=5, ventana_mm=10.0)
rv = cu.disenar(V, F, Z, B, cv, ventanas=[[0, 0, 6]])
mv = trimesh.Trimesh(rv["vertices"], rv["caras"], process=False)
vi = rv["medido"]["ventanas"][0]
ok(rv["aprueba"] and rv["estanca"] and rv["cuerpos"] == 1 and vi["libre"] and vi["rodeada"] == 1.0,
   "con una ventana: aprueba, estanca, una pieza, la ventana abierta y rodeada de pared", f"{vi} {rv['avisos']}")
from distancia import columnas  # noqa: E402
iv_, _ = columnas(rv["vertices"], rv["caras"], np.eye(3), np.array([[0, 0], [3.5, 0], [0, -4.8]]))
ok(len(iv_) == 0, "adentro de la ventana, ninguna vertical toca la cubeta (el tornillo sale)", f"{len(iv_)} cruces")
afuera_v = [c for c in rayos_arriba(mv, np.array([[6, 0], [0, 6.5], [-7, 0]]), 0.01) if len(c) >= 2]
ok(len(afuera_v) == 3 and abs(np.median([c[0] for c in afuera_v]) - S) < 0.1,
   "a 1 mm del borde de la ventana la cubeta sigue, con el espaciador declarado", f"{len(afuera_v)} verticales")
pv = rv["medido"]["perforaciones"]
ok(pv["hechas"] >= 4 and pv["atraviesan"] == pv["hechas"], "las perforaciones siguen, lejos de la ventana", str(pv))
ok(abs(rv["medido"]["pared"]["mediana_mm"] - W) < 0.03, "la pared medida no cuenta el canto de la ventana",
   str(rv["medido"]["pared"]["mediana_mm"]))
# contraprueba: sin ventana, sobre el transferente la cubeta lo tapa (§2: intradós a 8, afuera a 10,5)
ok(len(rayos_arriba(m0, np.array([[0, 0]]), 6.01)[0]) >= 2, "contraprueba: sin ventana, la vertical del medio cruza la cubeta")
# dos ventanas vecinas (se tocan): el anillo de cada una no cuenta lo que cae en la otra, y la cubeta sigue entera
r2 = cu.disenar(V, F, Z, B, cu.CotasCubeta(S, W, 2.0, FU, ventana_mm=6.0), ventanas=[[-9, 0, 0], [-3.5, 4, 0]])
ok(r2["aprueba"] and r2["cuerpos"] == 1 and all(v["libre"] and v["rodeada"] == 1.0 for v in r2["medido"]["ventanas"]),
   "dos ventanas vecinas: las dos abiertas, sin falsa alarma de borde", f"{r2['medido']['ventanas']} {r2['avisos']}")
# una ventana que corta el borde: lo dice y no aprueba
rb_ = cu.disenar(V, F, Z, B, cv, ventanas=[[15, 0, 0]])
ok(not rb_["aprueba"] and any("corta el borde" in a for a in rb_["avisos"]), "una ventana sobre el borde: lo dice y no aprueba",
   next((a[:70] for a in rb_["avisos"] if "corta el borde" in a), str(rb_["avisos"])))
for que, kw, cot in (("ventanas sin diámetro", dict(ventanas=[[0, 0, 6]]), cu.CotasCubeta(S, W, 2.0, FU)),
                     ("una ventana fuera del escaneo", dict(ventanas=[[60, 0, 0]]), cv),
                     ("un tope adentro de la ventana", dict(ventanas=[[0, 0, 6]], topes=[[2, 0, 6]]),
                      cu.CotasCubeta(S, W, 2.0, FU, tope_mm=2.0, ventana_mm=10.0))):
    try:
        cu.disenar(V, F, Z, B, cot, **kw)
        ok(False, f"{que}: se niega")
    except ValueError as e:
        ok(True, f"{que}: se niega", str(e)[:60])
try:
    cu.CotasCubeta(S, W, 2.0, FU, ventana_mm=25.0).verificar()
    ok(False, "ventana de 25 mm: se niega")
except ValueError as e:
    ok(True, "ventana de 25 mm: se niega", str(e))

# ══ 4. El bloqueo: la cubeta no entra debajo del ala del hongo ═════════════════════════════════════════════════════
Vh, Fh = escena(hongo=True)
esc_h = trimesh.Trimesh(Vh, Fh, process=False)
debajo = rayos_arriba(esc_h, np.array([[3.8, 0.0]]), 0.01)[0]
ok(len(debajo) and abs(debajo[0] - 4.0) < 0.05, "contraprueba: el escaneo deja hueco debajo del ala (de z = 0 a 4)",
   f"primer cruce a z = {debajo[0]:.2f}" if len(debajo) else "")
rh = cu.disenar(Vh, Fh, Z, cu.borde_propuesto(Vh, Fh, Z, 3.0), cu.CotasCubeta(S, W, 2.0, FU))
mh = trimesh.Trimesh(rh["vertices"], rh["caras"], process=False)
ch = rayos_arriba(mh, np.array([[3.8, 0.0], [0.0, 3.8], [-3.8, 0.0]]), 0.01)
ok(all(len(c) and c[0] > 7 + S - 0.15 for c in ch) and rh["medido"]["retencion_entra_mm"] == 0,
   "la cubeta no entra debajo del ala: el intradós empieza arriba (z ≥ 9)", f"{[round(float(c[0]), 2) for c in ch if len(c)]}")

# ══ 4b. La separación del mango, en cualquier dirección (sobre una cara a 45°) ═════════════════════════════════════
from esqueletico import _bajo_el_tejido  # noqa: E402
import ferula  # noqa: E402
rampa = trimesh.Trimesh([[-10, -10, -10], [10, -10, 10], [10, 10, 10], [-10, 10, -10]], [[0, 1, 2], [0, 2, 3]])
caja = np.array([[-3, -3, 0], [3, -3, 0], [3, 3, 0], [-3, 3, 0.0]])
for redondo, esperado, que in ((True, 2 * np.sqrt(2), "redondo: 2 mm en cualquier dirección = 2,83 en vertical sobre 45°"),
                               (False, 2.0, "contraprueba: sólo en vertical queda a 2 · cos 45° = 1,41 de la rampa")):
    Vb, Fb = _bajo_el_tejido(rampa, ferula.marco(Z), caja, 2.0, 0.1, redondo=redondo)
    hb = trimesh.Trimesh(Vb, Fb, process=False)
    zc = rayos_arriba(hb, np.array([[0.0, 0.0]]), -50)[0]
    ok(len(zc) and abs(zc[-1] - esperado) < 0.05, que, f"techo en x = 0 a z = {zc[-1]:.3f}" if len(zc) else "")

# ══ 5. Se niega sin fuente y fuera de rango ══════════════════════════════════════════════════════════════════════
for args, que in (((2, 2.5, 2.0, ""), "sin fuente"), ((2, 2.5, 2.0, "valores supuestos"), "con una fuente «supuesta»"),
                  ((2, 1.5, 2.0, FU), "con la pared más fina que el mínimo del material"),
                  ((7, 2.5, 2.0, FU), "con 7 mm de espaciador")):
    try:
        cu.disenar(V, F, Z, B, cu.CotasCubeta(*args))
        ok(False, f"se niega {que}")
    except ValueError as e:
        ok(True, f"se niega {que}", str(e))
try:
    cu.disenar(V, F, Z, B, cu.CotasCubeta(S, W, 2.0, FU), topes=[[0, 0, 6]])
    ok(False, "se niega a poner topes sin su diámetro")
except ValueError as e:
    ok(True, "se niega a poner topes sin su diámetro", str(e))

# ══ 5b. Las operaciones ══════════════════════════════════════════════════════════════════════════════════════════
import json  # noqa: E402
import tempfile  # noqa: E402
import servidor  # noqa: E402
OP = servidor.OPERACIONES
est = {"salida": tempfile.mkdtemp(), "mallas": {"arc": (V, F)}, "margenes": {}, "rutas": {}}
pb = OP["cubeta_borde"][0](est, {"malla": "arc", "eje": [0, 0, 1], "retiro_mm": 3})
ok(pb["aprueba"] and np.abs(np.array(pb["borde"])[:, :2].max(0) - [17, 12]).max() < 0.5, "cubeta_borde: el borde propuesto")
args = {"malla": "arc", "eje": [0, 0, 1], "borde": pb["borde"], "topes": [[0, 0, 6]], "mango": None,
        "cotas": {"espaciador_mm": 2, "espesor_mm": 2.5, "espesor_minimo_mm": 2, "tope_mm": 2, "fuente": FU}}
rc = OP["cubeta"][0](est, args)
stl = os.path.join(est["salida"], rc.get("stl") or "-")
ok(rc["aprueba"] and os.path.exists(stl) and trimesh.load(stl).is_watertight and len(json.dumps(rc)) > 0,
   "cubeta: aprueba, escribe el STL estanco y la respuesta va como JSON", f"{rc.get('stl')}, avisos {rc['avisos']}")
ab = OP["cubeta"][0](est, {**args, "topes": [], "ventanas": [[0, 0, 6]], "cotas": {**args["cotas"], "ventana_mm": "10"}})
ok(ab["aprueba"] and ab["medido"]["ventanas"] == [{"libre": True, "rodeada": 1.0}], "cubeta abierta por la operación",
   str(ab["medido"]["ventanas"]))
sin = OP["cubeta"][0](est, {**args, "cotas": {**args["cotas"], "fuente": ""}})
ok(not sin["aprueba"] and "fuente" in sin["avisos"][0], "cubeta sin fuente: lo dice", sin["avisos"][0])

# ══ 6. Un caso real: la arcada inferior del 012 (banco público CC BY), con los agujeros cerrados ═══════════════════
REAL = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/puentes/012_14-15-16/arcada_inferior.stl")
if os.path.exists(REAL):
    import protesis_total as pt
    from editar_malla import cerrar_agujeros
    a = trimesh.load(REAL)
    Vr, Fr, _ = cerrar_agujeros(a.vertices, a.faces, max_diametro_mm=5.0)
    eje = pt.eje_del_reborde(Vr, Fr)
    Br = cu.borde_propuesto(Vr, Fr, eje, 2.5)
    alto = Vr @ eje
    med = np.abs(Vr[:, 0]) < 3
    pos = Vr[:, 0] > 22
    rr = cu.disenar(Vr, Fr, eje, Br, cotas, topes=[Vr[pos][np.argmax(alto[pos])]], mango=Vr[med][np.argmax(alto[med])])
    er, pr = rr["medido"]["espaciador"], rr["medido"]["pared"]
    ok(rr["aprueba"] and rr["cuerpos"] == 1 and rr["estanca"], "caso real 012: aprueba, estanca, en una pieza", f"{rr['avisos']}")
    ok(abs(er["mediana_mm"] - S) < 0.02 and er["adentro_del_diente"] == 0, "caso real: el espaciador es el declarado",
       f"mediana {er['mediana_mm']:.3f}")
    ok(abs(pr["mediana_mm"] - W) < 0.03 and pr["min_mm"] > cotas.espesor_minimo_mm, "caso real: la pared lejos del borde",
       f"mediana {pr['mediana_mm']} · mín {pr['min_mm']} · en el borde {pr['borde_min_mm']:.2f}")
    ok(sum(rr["medido"]["descartado_mm2"]) < 10, "caso real: lo que la cáscara deja aparte son astillas (< 10 mm² en total)",
       f"{rr['medido']['descartado_mm2']} mm²")
    prr = rr["medido"]["perforaciones"]
    ok(prr["hechas"] >= 10 and prr["atraviesan"] == prr["hechas"], "caso real: perforaciones que atraviesan", f"{prr}")
    ok(rr["medido"]["topes"][0]["toca_la_cubeta"] and rr["medido"]["mango"]["al_tejido_min_mm"] > S - 0.1,
       "caso real: el tope llega al techo y el mango no baja del espaciador",
       f"mango al tejido {rr['medido']['mango']['al_tejido_min_mm']} mm")
    # el mango en L y un apoyo de 5 mm en cada lado, sobre lo más alto de los premolares (16 < |x| < 21)
    cr = cu.CotasCubeta(S, W, 2.0, FU, mango_largo_mm=10, mango_ancho_mm=8, mango_espesor_mm=3, mango_alto_mm=10,
                        apoyo_mm=5, apoyo_alto_mm=3)
    ap_r = [Vr[sel][np.argmax(alto[sel])] for sel in ((Vr[:, 0] > 16) & (Vr[:, 0] < 21), (Vr[:, 0] < -16) & (Vr[:, 0] > -21))]
    rl = cu.disenar(Vr, Fr, eje, Br, cr, mango=Vr[med][np.argmax(alto[med])], apoyos=ap_r)
    apr, mgr = rl["medido"]["apoyos"], rl["medido"]["mango"]
    ok(rl["cuerpos"] == 1 and rl["estanca"] and abs(mgr["sube_mm"] - 10) < 0.1 and mgr["al_tejido_min_mm"] > S - 0.1
       and all(x["toca_la_cubeta"] and abs(x["sobre_el_techo_mm"] - 3) < 0.05 and x["al_tejido_min_mm"] > S - 0.1 for x in apr)
       and (all(x["entero"] for x in apr) or (not rl["aprueba"] and any("cortado" in x for x in rl["avisos"]))),
       "caso real: el mango en L sube 10 mm, los apoyos sobresalen 3 mm del techo, ninguno baja del espaciador, y el "
       "que el borde corta (la arcada inferior es angosta en premolares) se avisa y no aprueba",
       f"aprueba {rl['aprueba']} · {[(x['sobre_el_techo_mm'], x['al_tejido_min_mm'], x['entero']) for x in apr]} · {rl['avisos']}")
else:
    print("(sin el caso real 012: se salta)")

# ══ 8. El borde desde el fondo del surco ══════════════════════════════════════════════════════════════════════════
# un reborde de revolución: meseta de radio 10 en z = 0, pendiente de 45° hasta el fondo del surco (radio 16, z = −6) y
# piso plano. Con 2 mm, cada punto del fondo sube por la pendiente hasta z = −4: radio 14 exacto. En el piso (radio 22)
# no hay pendiente a menos de 8 mm en ninguna escala: queda. Al pie de una pared vertical (meseta de radio 10 sin
# pendiente) no se puede parar a −4: queda arriba de la pared (z = 0), y lo dice
import manifold3d as mf  # noqa: E402,F811
piso = mf.Manifold.cylinder(4, 25, 25, 256).translate([0, 0, -10])
tronco = mf.Manifold.cylinder(6, 16, 10, 256).translate([0, 0, -6])
Vr, Fr = malla(piso, tronco)
ang = np.linspace(0, 2 * np.pi, 24, endpoint=False)
fondo = np.c_[16 * np.cos(ang), 16 * np.sin(ang), np.full(24, -6.0)]
bs = cu.borde_desde_el_surco(Vr, Fr, Z, fondo, 2.0, FU)
rad = np.hypot(bs["borde"][:, 0], bs["borde"][:, 1])
ok(np.abs(rad - 14).max() < 0.03 and np.abs(bs["borde"][:, 2] + 4).max() < 0.01 and (bs["estado"] == 1).all()
   and not bs["avisos"], "surco: los 24 puntos del fondo suben 2 mm por la pendiente de 45°: radio 14, z = −4",
   f"radio {rad.min():.3f}–{rad.max():.3f} · z {bs['borde'][:, 2].min():.3f}–{bs['borde'][:, 2].max():.3f}")
ok(np.abs(bs["subio_mm"] - 2).max() < 0.01 and np.abs(bs["corrido_mm"] - 2).max() < 0.03,
   "surco: cada punto subió 2,0 y se corrió 2,0 en planta (45°)", f"{bs['subio_mm'].round(3).min()}–{bs['subio_mm'].round(3).max()}")
llano = np.c_[22 * np.cos(ang[:3]), 22 * np.sin(ang[:3]), np.full(3, -6.0)]
bl = cu.borde_desde_el_surco(Vr, Fr, Z, llano, 2.0, FU)
ok((bl["estado"] == 2).all() and np.abs(bl["borde"] - llano).max() < 1e-6 and any("no sube" in x for x in bl["avisos"]),
   "contraprueba: en el piso plano (radio 22) no hay pendiente: el punto queda donde se marcó y lo dice", bl["avisos"][0][:70])
pared = mf.Manifold.cylinder(6, 10, 10, 256).translate([0, 0, -6])
Vp, Fp = malla(piso, pared)
pie = np.c_[10.5 * np.cos(ang[:4]), 10.5 * np.sin(ang[:4]), np.full(4, -6.0)]
bp_ = cu.borde_desde_el_surco(Vp, Fp, Z, pie, 2.0, FU)
ok(np.abs(bp_["borde"][:, 2]).max() < 0.01 and np.abs(np.hypot(bp_["borde"][:, 0], bp_["borde"][:, 1]) - 10).max() < 0.05
   and any("pared vertical" in x for x in bp_["avisos"]),
   "al pie de una pared vertical no se para a −4: queda arriba de la pared (z = 0, radio 10) y lo dice",
   bp_["avisos"][0][:80] if bp_["avisos"] else "")
for mal, frase in (((2.0, "valores supuestos"), "fuente"), ((6.0, FU), "va de 0,5 a 5")):
    try:
        cu.borde_desde_el_surco(Vr, Fr, Z, fondo, *mal)
        ok(False, f"se niega: {frase}")
    except ValueError as e:
        ok(frase in str(e), f"se niega: {frase}", str(e)[:60])
# la cubeta con ese borde: su punto más bajo es el intradós sobre el borde, el espaciador perpendicular a la pendiente de
# 45° más arriba: −4 + 2·√2 = −1,17 (no el fondo, −6)
cs = cu.CotasCubeta(2.0, 2.5, 2.0, FU)
rc = cu.disenar(Vr, Fr, Z, bs["borde"], cs)
mc = trimesh.Trimesh(*rc["malla"]) if "malla" in rc else trimesh.Trimesh(rc["vertices"], rc["caras"])
zmin = float(mc.vertices[:, 2].min())
ok(rc["aprueba"] and abs(zmin - (-4.0 + 2.0 * np.sqrt(2))) < 0.15,
   "la cubeta con el borde del surco termina sobre el borde: su punto más bajo es −4 + 2·√2 = −1,17",
   f"z mín {zmin:.2f} · {rc['avisos']}")

print("\nTODO OK" if not FALLAS else f"\n{len(FALLAS)} FALLAS")
sys.exit(1 if FALLAS else 0)
