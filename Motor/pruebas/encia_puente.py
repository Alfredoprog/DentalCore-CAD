"""Prueba de `encia_puente`: la encía artificial del puente.

Analítica: una losa (el reborde plano, en z = 0, abierta por abajo como un escaneo) y dos unidades cilíndricas R 3,5
con el cuello en z = 3, a 1 mm una de la otra. Con cubre 2 y separación 0,5 la encía tiene que ir de z = 0,5 a z = 5,
llenar la tronera y apoyar nada. Contrapruebas: separación 0 (apoya), unidades que no son vecinas (dos pedazos), una
unidad más cerca del reborde que la separación, negativas. Real: el maxilar desdentado con implantes 311 de
ProsthoObjects3D (CC BY 4.0), sin los scanbodies, simplificado al 25 % de las caras y con sus agujeros cerrados, con
14 dientes montados sobre la cresta.
"""
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import encia_puente as ep  # noqa: E402

FALLAS = []


def ok(cond, que, detalle=""):
    print(("OK    " if cond else "FALLA ") + que + (f"  → {detalle}" if detalle else ""))
    if not cond:
        FALLAS.append(que)


def malla(*s):
    import manifold3d as mf
    m = mf.Manifold.batch_boolean(list(s), mf.OpType.Add).to_mesh()
    t = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3].astype(float), np.asarray(m.tri_verts).astype(np.int64))
    t = t.subdivide_to_size(0.5)
    return np.asarray(t.vertices), np.asarray(t.faces)


def reborde():
    import manifold3d as mf
    Vs, Fs = malla(mf.Manifold.cube([40, 30, 4], center=True).translate([0, 0, -2]))
    t = trimesh.Trimesh(Vs, Fs, process=False)
    t.update_faces(~(t.triangles_center[:, 2] < -3.9))
    t.remove_unreferenced_vertices()
    return np.asarray(t.vertices), np.asarray(t.faces)


def unidad(x, z0=3.0):
    import manifold3d as mf
    Vu, Fu = malla(mf.Manifold.cylinder(8, 3.5, 3.5, 64).translate([x, 0, z0]))
    return {"V": Vu, "F": Fu}


def cruces(m, o, d):
    loc, _, _ = m.ray.intersects_location([o], [d], multiple_hits=True)
    return np.sort(np.asarray(loc).reshape(-1, 3)[:, 2])


V, F = reborde()
Z = np.array([0, 0, 1.0])
FU = "valores de banco de prueba, NO clínicos"
cot = ep.CotasEncia(cubre_mm=2.0, separacion_mm=0.5, fuente=FU)

# ══ 1. Analítica ══════════════════════════════════════════════════════════════════════════════════════════════════
r = ep.disenar(V, F, Z, {11: unidad(-4), 21: unidad(4)}, cot)
m = trimesh.Trimesh(r["vertices"], r["caras"])
med = r["medido"]
ok(r["aprueba"] and r["estanca"] and med["pedazos"] == 1 and med["troneras"] == [[11, 21]],
   "la encía aprueba: estanca, en una pieza, con la tronera 11-21 llena", f"{r['avisos']} · {med['troneras']}")
s = med["separacion"]
ok(abs(s["min_mm"] - 0.5) < 0.03 and abs(s["mediana_mm"] - 0.5) < 0.03,
   "la separación al reborde es la pedida (0,5): mínima y mediana", str(s))
ok(all(abs(p["encia_sobre_el_cuello_mm"] - 2.0) < 0.01 for p in med["piezas"].values()),
   "en las dos unidades la encía cubre 2,0 mm del cuello", str(med["piezas"]))
t = cruces(m, [0, 0, 20], [0, 0, -1])
ok(len(t) == 2 and abs(t[1] - 5.0) < 0.05 and abs(t[0] - 0.5) < 0.03,
   "en la tronera (x = 0) la encía va de 0,5 (el reborde más la separación) a 5 (el cuello más 2)", str(t.round(3)))
t = cruces(m, [-4, 0, 20], [0, 0, -1])
ok(len(t) == 2 and abs(t[1] - 3.0) < 0.05 and abs(t[0] - 0.5) < 0.03,
   "debajo de una unidad, la encía va de 0,5 al cuello (z = 3): el diente se le restó", str(t.round(3)))
ok(med["apoya_mm2"] == 0, "con separación 0,5 no apoya nada", f"{med['apoya_mm2']} mm²")
ok(r["entera_estanca"], "el puente entero con su encía es estanco")
mt = trimesh.Trimesh(*r["entera"])
ok(len(mt.split(only_watertight=False)) == 1, "y es una sola pieza (las unidades separadas quedan unidas por la encía)")

# ══ 1b. El festoneado: papila de 2 mm ═════════════════════════════════════════════════════════════════════════════
# la línea de la encía sobre cada unidad: en el medio (de frente, x = ±4) cubre 2 (z = 5); hacia los costados sube en
# parábola, 5 + 2·(u/3,5)²: a 45° del medio (u = 2,47) llega a 6,0; en la tronera (x = 0), la punta de la papila: z = 7
cf = ep.CotasEncia(cubre_mm=2.0, separacion_mm=0.5, fuente=FU, papila_mm=2.0)
rf = ep.disenar(V, F, Z, {11: unidad(-4), 21: unidad(4)}, cf)
mf_ = trimesh.Trimesh(rf["vertices"], rf["caras"])
pf = rf["medido"]["piezas"]
ok(rf["aprueba"] and rf["estanca"] and rf["medido"]["pedazos"] == 1, "festoneado: aprueba, estanca, en una pieza", f"{rf['avisos']}")
ok(all(abs(p["encia_sobre_el_cuello_mm"] - 2.0) < 0.1 and abs(p["sube_sobre_el_diente_mm"] - 2.0) < 0.1 for p in pf.values())
   and len(rf["medido"]["papilas"]) == 1 and abs(rf["medido"]["papilas"][0]["sube_mm"] - 2.0) < 0.1,
   "festoneado: en el medio de cada diente cubre 2,0; hacia el vecino sube 2,0 más, y la papila de la tronera también",
   f"{pf} · {rf['medido']['papilas']}")
t = cruces(mf_, [0, 0, 20], [0, 0, -1])
ok(len(t) == 2 and abs(t[1] - 7.0) < 0.1, "festoneado: en la tronera la papila llega a z = 7 (2 + 2 sobre el cuello)", str(t.round(3)))
Vu = unidad(-4)["V"]
ang = np.degrees(np.arctan2(-(Vu[:, 1]), Vu[:, 0] + 4))       # 90° = el medio de la cara (y = −3,5)
cara = np.abs(np.hypot(Vu[:, 0] + 4, Vu[:, 1]) - 3.5) < 0.01
en = trimesh.proximity.signed_distance(mf_, Vu) > -0.02
for a_, esperado in ((90, 5.0), (45, 6.0)):
    sel = cara & (np.abs(ang - a_) < 4) & en
    zmax = float(Vu[sel, 2].max()) if sel.any() else float("nan")
    ok(abs(zmax - esperado) < 0.15, f"festoneado: a {a_}° del medio de la cara la encía llega a z = {esperado}", f"{zmax:.3f}")
r_recta = ep.disenar(V, F, Z, {11: unidad(-4), 21: unidad(4)}, cot)
ok(all(p["sube_sobre_el_diente_mm"] < 0.05 for p in r_recta["medido"]["piezas"].values()) and not r_recta["medido"]["papilas"],
   "contraprueba: sin papila la línea es recta (no sube hacia los costados)", str(r_recta["medido"]["piezas"]))
try:
    ep.CotasEncia(2.0, 0.5, FU, papila_mm=8).verificar()
    ok(False, "se niega una papila de 8 mm")
except ValueError as e:
    ok(True, "se niega una papila de 8 mm", str(e))

# ══ 1c. Las eminencias de las raíces: 1 mm ═════════════════════════════════════════════════════════════════════════
# vestibular = −y. La eminencia va de la línea de la encía (z = 5) al reborde más la separación (z = 0,5); sobresale
# 1·4t(1−t) de la cara del cuello (y = −3,5): a z = 2,75 (t = ½) llega a y = −4,5; a z = 3,875 (t = ¼) a −4,25. Por
# lingual (+y) nada cambia


def con_marco(u, mesial):
    u["marco"] = np.column_stack([[0, -1.0, 0], [mesial, 0, 0], [0, 0, 1.0]])
    return u


ce = ep.CotasEncia(cubre_mm=2.0, separacion_mm=0.5, fuente=FU, eminencia_mm=1.0)
re_ = ep.disenar(V, F, Z, {11: con_marco(unidad(-4), 1.0), 21: con_marco(unidad(4), -1.0)}, ce)
me_ = trimesh.Trimesh(re_["vertices"], re_["caras"])
pe = re_["medido"]["piezas"]
ok(re_["aprueba"] and re_["estanca"] and re_["medido"]["pedazos"] == 1, "eminencias: aprueba, estanca, en una pieza", f"{re_['avisos']}")
ok(all(abs(p["eminencia_mm"] - 1.0) < 0.05 for p in pe.values()), "eminencias: cada raíz sobresale 1,0 a mitad de camino (medido)",
   str({k: p["eminencia_mm"] for k, p in pe.items()}))


def frente(m, x, z, desde=-1):
    loc, _, _ = m.ray.intersects_location([[x, 20.0 * desde, z]], [[0, -float(desde), 0]], multiple_hits=True)
    y = np.asarray(loc).reshape(-1, 3)[:, 1]
    return float(y.min() if desde < 0 else y.max()) if len(y) else float("nan")


for z_, esp in ((2.75, -4.5), (3.875, -4.25)):
    ok(abs(frente(me_, -4, z_) - esp) < 0.06, f"eminencias: frente al 11, a z = {z_} la encía está en y = {esp}", f"{frente(me_, -4, z_):.3f}")
ok(abs(frente(me_, -4, 2.75, desde=1) - 3.5) < 0.06, "eminencias: por lingual no cambia nada (y = 3,5)", f"{frente(me_, -4, 2.75, desde=1):.3f}")
ok(abs(frente(me_, 0, 2.75) - frente(trimesh.Trimesh(r["vertices"], r["caras"]), 0, 2.75)) < 0.3,
   "eminencias: en la tronera la encía queda donde estaba (la depresión entre las raíces)",
   f"{frente(me_, 0, 2.75):.3f} contra {frente(trimesh.Trimesh(r['vertices'], r['caras']), 0, 2.75):.3f}")
ok(abs(frente(m, -4, 2.75) + 3.5) < 0.06 and "eminencia_mm" not in med["piezas"][11],
   "contraprueba: sin eminencias, a z = 2,75 la encía está en la cara del cuello (y = −3,5)", f"{frente(m, -4, 2.75):.3f}")
cef = ep.CotasEncia(cubre_mm=2.0, separacion_mm=0.5, fuente=FU, papila_mm=2.0, eminencia_mm=1.0)
ref = ep.disenar(V, F, Z, {11: con_marco(unidad(-4), 1.0), 21: con_marco(unidad(4), -1.0)}, cef)
ok(ref["aprueba"] and all(abs(p["eminencia_mm"] - 1.0) < 0.05 for p in ref["medido"]["piezas"].values())
   and abs(ref["medido"]["papilas"][0]["sube_mm"] - 2.0) < 0.1,
   "eminencias con el festoneado: las dos cosas a la vez", f"{ref['avisos']}")
for mal, frase in (({}, "marco"), ):
    try:
        ep.disenar(V, F, Z, {11: unidad(-4), 21: unidad(4)}, ce)
        ok(False, "eminencias sin el marco de las piezas: se niega")
    except ValueError as e:
        ok(frase in str(e), "eminencias sin el marco de las piezas: se niega", str(e)[:60])
try:
    ep.CotasEncia(2.0, 0.5, FU, eminencia_mm=5).verificar()
    ok(False, "se niega una eminencia de 5 mm")
except ValueError as e:
    ok(True, "se niega una eminencia de 5 mm", str(e))

# ══ 1d. Las depresiones entre las raíces: 0,5 mm ══════════════════════════════════════════════════════════════════
# la tronera 11-21 en planta es (0, −3,5) (el medio de las dos caras vestibulares), radio del canal 8/4 = 2. A media
# altura (z = 2,75, t = ½) el canal se hunde 0,5: la encía en x = 0 pasa de y = −3,5 a −3,0; a z = 3,875 (t = ¼) 0,375
# (−3,125). El círculo de radio 2 con el centro 1,5 afuera de la cara: en x = 1 la encía queda en
# −3,5 + (√(4 − 1) − 1,5) = −3,268; en x = 2 (más allá de √(4 − 1,5²) = 1,32) no la toca: ahí está el costado de la
# eminencia del 21, igual que sin depresión. Las eminencias siguen
cd = ep.CotasEncia(cubre_mm=2.0, separacion_mm=0.5, fuente=FU, eminencia_mm=1.0, depresion_mm=0.5)
rd = ep.disenar(V, F, Z, {11: con_marco(unidad(-4), 1.0), 21: con_marco(unidad(4), -1.0)}, cd)
md_ = trimesh.Trimesh(rd["vertices"], rd["caras"])
ok(rd["aprueba"] and rd["estanca"] and rd["medido"]["pedazos"] == 1 and not rd["avisos"],
   "depresiones: aprueba, estanca, en una pieza, sin avisos", f"{rd['avisos']}")
ok(abs(rd["medido"]["depresiones"]["11-21"] - 0.5) < 0.03, "depresiones: la tronera 11-21 se hunde 0,5 (medido)",
   str(rd["medido"]["depresiones"]))
for x_, z_, esp in ((0, 2.75, -3.0), (0, 3.875, -3.125), (1, 2.75, -3.268), (-4, 2.75, -4.5)):
    ok(abs(frente(md_, x_, z_) - esp) < 0.06, f"depresiones: en x = {x_}, z = {z_} la encía está en y = {esp}",
       f"{frente(md_, x_, z_):.3f}")
ok(abs(frente(md_, 2, 2.75) - frente(me_, 2, 2.75)) < 0.01,
   "depresiones: en x = 2 (afuera del canal) la encía es la de las eminencias solas",
   f"{frente(md_, 2, 2.75):.3f} contra {frente(me_, 2, 2.75):.3f}")
ok(abs(frente(md_, 0, 2.75, desde=1) - 3.5) < 0.06, "depresiones: por lingual no cambia nada (y = 3,5)",
   f"{frente(md_, 0, 2.75, desde=1):.3f}")
ok(abs(frente(me_, 0, 2.75) + 3.5) < 0.06 and "depresiones" in re_["medido"] and not re_["medido"]["depresiones"],
   "contraprueba: sin depresión, la tronera queda en la cara (y = −3,5)", f"{frente(me_, 0, 2.75):.3f}")
cdf = ep.CotasEncia(cubre_mm=2.0, separacion_mm=0.5, fuente=FU, papila_mm=2.0, eminencia_mm=1.0, depresion_mm=0.5)
rdf = ep.disenar(V, F, Z, {11: con_marco(unidad(-4), 1.0), 21: con_marco(unidad(4), -1.0)}, cdf)
ok(rdf["aprueba"] and abs(rdf["medido"]["depresiones"]["11-21"] - 0.5) < 0.05
   and abs(rdf["medido"]["papilas"][0]["sube_mm"] - 2.0) < 0.1,
   "depresiones con el festoneado y las eminencias: las tres cosas a la vez", f"{rdf['avisos']}")
try:
    ep.CotasEncia(2.0, 0.5, FU, depresion_mm=3).verificar()
    ok(False, "se niega una depresión de 3 mm")
except ValueError as e:
    ok(True, "se niega una depresión de 3 mm", str(e))

# ══ 2. Contrapruebas ══════════════════════════════════════════════════════════════════════════════════════════════
r0 = ep.disenar(V, F, Z, {11: unidad(-4), 21: unidad(4)}, ep.CotasEncia(2.0, 0.0, FU))
ok(r0["medido"]["separacion"]["min_mm"] < 0.03 and r0["medido"]["apoya_mm2"] > 20,
   "contraprueba: con separación 0 apoya en el reborde", f"{r0['medido']['separacion']} · {r0['medido']['apoya_mm2']} mm²")
rs = ep.disenar(V, F, Z, {11: unidad(-8), 13: unidad(8)}, cot)
ok(not rs["aprueba"] and rs["medido"]["pedazos"] == 2 and not rs["medido"]["troneras"]
   and any("no son vecinas" in a for a in rs["avisos"]),
   "contraprueba: el 11 y el 13 no son vecinos: dos pedazos, no aprueba y lo dice", f"{rs['avisos']}")
rc = ep.disenar(V, F, Z, {11: unidad(-4, 0.3), 21: unidad(4)}, cot)
ok(not rc["aprueba"] and any("la 11 queda a 0,30" in a for a in rc["avisos"]),
   "contraprueba: una unidad a 0,3 del reborde con separación 0,5 no aprueba y lo dice", f"{rc['avisos']}")
ok(abs(rc["medido"]["piezas"][21]["encia_sobre_el_cuello_mm"] - 2.0) < 0.01, "la otra unidad sigue igual")

# ══ 3. Negativas ═════════════════════════════════════════════════════════════════════════════════════════════════
for que, f in (("sin fuente", lambda: ep.disenar(V, F, Z, {11: unidad(0)}, ep.CotasEncia(2, 0.5, ""))),
               ("fuente supuesta", lambda: ep.disenar(V, F, Z, {11: unidad(0)}, ep.CotasEncia(2, 0.5, "valor supuesto"))),
               ("cubre 0,2", lambda: ep.disenar(V, F, Z, {11: unidad(0)}, ep.CotasEncia(0.2, 0.5, FU))),
               ("separación 4", lambda: ep.disenar(V, F, Z, {11: unidad(0)}, ep.CotasEncia(2, 4, FU))),
               ("sin unidades", lambda: ep.disenar(V, F, Z, {}, cot)),
               ("pieza 19", lambda: ep.disenar(V, F, Z, {19: unidad(0)}, cot)),
               ("lejos del reborde", lambda: ep.disenar(V, F, Z, {11: unidad(60)}, cot))):
    try:
        f()
        ok(False, f"se niega: {que}")
    except ValueError as e:
        ok(True, f"se niega: {que}", str(e)[:90])

# ══ 1e. La cara de abajo convexa, sobre un reborde con cresta ══════════════════════════════════════════════════════
# El reborde: un medio cilindro R 6 a lo largo de x (la arcada), con la cresta en z = 0 (en y = ±3,5 está en z = −1,127),
# abierto por abajo. Las mismas dos unidades (cuello en z = 3, R 3,5). Convexa: en cada corte vestíbulo-lingual la
# parábola del borde de la franja (z = 3 en y = ±3,5) que baja hasta tocar la cresta a 0,5: z = 0,5 + 2,5·(y/3,5)²; en
# y = 2,5, z = 1,776.
# Copiando el reborde: en y = 2,5 el reborde está en −0,546 y la cara de abajo a 0,5 de él (cóncava).
def reborde_con_cresta():
    import manifold3d as mf
    c = mf.Manifold.cylinder(40, 6, 6, 96).translate([0, 0, -20]).rotate([0, 90, 0]).translate([0, 0, -6])
    Vc, Fc = malla(c)
    t = trimesh.Trimesh(Vc, Fc, process=False)
    t.update_faces(t.triangles_center[:, 2] > -4.0)
    t.remove_unreferenced_vertices()
    return np.asarray(t.vertices), np.asarray(t.faces)


Vh, Fh = reborde_con_cresta()
ok(abs(Vh[:, 2].max()) < 0.05, "el reborde con cresta tiene la cresta en z = 0", f"{Vh[:, 2].max():.3f}")
uh = {11: unidad(-4), 21: unidad(4)}
cv = ep.CotasEncia(cubre_mm=2.0, separacion_mm=0.5, fuente=FU, base_convexa=True)
rv = ep.disenar(Vh, Fh, Z, {f: dict(u) for f, u in uh.items()}, cv)
bv = rv["medido"]["base"]
ok(rv["aprueba"] and rv["estanca"] and rv["medido"]["pedazos"] == 1 and bv["concavidad_max_mm"] is not None
   and bv["concavidad_max_mm"] <= 0.2,
   "convexa: aprueba, estanca, en una pieza, y la cara de abajo no se aparta de su envolvente convexa (≤ 0,2)",
   f"{bv} · {rv['avisos']}")
ok(abs(rv["medido"]["separacion"]["min_mm"] - 0.5) < 0.1, "convexa: toca la cresta a la separación pedida (0,5)",
   str(rv["medido"]["separacion"]))
mv = trimesh.Trimesh(rv["vertices"], rv["caras"])
zc = cruces(mv, [-4, 2.5, 20], [0, 0, -1])
ok(len(zc) >= 1 and abs(zc[0] - 1.776) < 0.1, "convexa: en y = 2,5 la cara de abajo sube a z = 1,78 (la parábola del cuello a la cresta)",
   f"{zc}")
zc0 = cruces(mv, [-4, 0, 20], [0, 0, -1])
ok(len(zc0) >= 1 and abs(zc0[0] - 0.5) < 0.1, "convexa: sobre la cresta, a 0,5", f"{zc0}")
# contraprueba: copiando el reborde la cara de abajo es cóncava, y la medida lo ve
rc = ep.disenar(Vh, Fh, Z, {f: dict(u) for f, u in uh.items()}, ep.CotasEncia(cubre_mm=2.0, separacion_mm=0.5, fuente=FU))
mc = trimesh.Trimesh(rc["vertices"], rc["caras"])
zr = cruces(mc, [-4, 2.5, 20], [0, 0, -1])
Rz = ep.ferula.marco(Z)
conc_c = ep.concavidad(rc["vertices"], rc["caras"], Z, Rz, (np.asarray(uh[11]["V"]) @ Rz.T)[:, :2], [1.0, 0, 0], trimesh.Trimesh(Vh, Fh, process=False), 2.5)
ok(len(zr) >= 1 and abs(zr[0] - (-0.046)) < 0.15 and conc_c is not None and conc_c > 1.0,
   "contraprueba: copiando el reborde, en y = 2,5 baja a −0,05 y la cara de abajo es cóncava (la medida lo ve)",
   f"{zr} · concavidad {conc_c} mm")
try:
    ep.CotasEncia(2.0, 0.5, FU, eminencia_mm=1.0, base_convexa=True).verificar()
    ok(False, "convexa con eminencias se niega")
except ValueError as e:
    ok(True, "convexa con eminencias se niega", str(e)[:70])

# ══ 4. La operación ══════════════════════════════════════════════════════════════════════════════════════════════
import servidor  # noqa: E402

est = {"salida": tempfile.mkdtemp(), "mallas": {"reb": (V, F)}, "margenes": {}, "rutas": {},
       "encerados": {"reb": {"piezas": {11: unidad(-4), 21: unidad(4)}}}}
op = servidor.OPERACIONES["encia_puente"][0]
o = op(est, {"malla": "reb", "eje": [0, 0, 1], "cotas": {"cubre_mm": 2, "separacion_mm": 0.5, "fuente": FU}})
ok(o["aprueba"] and all(os.path.exists(os.path.join(est["salida"], o["stl"][k])) for k in ("encia", "entera")),
   "la operación escribe la encía y el puente entero", f"{o.get('avisos')} {o.get('stl')}")
import json  # noqa: E402
json.dumps(o)
ok(True, "lo que devuelve se puede mandar como JSON")
o = op(est, {"malla": "reb", "eje": [0, 0, 1], "cotas": {"cubre_mm": 2, "separacion_mm": 0.5, "papila_mm": 2, "fuente": FU}})
ok(o["aprueba"] and o["medido"]["papilas"] and abs(o["medido"]["papilas"][0]["sube_mm"] - 2.0) < 0.1,
   "la operación con papila devuelve el festoneado medido", str(o["medido"].get("papilas")))
json.dumps(o)
o = op(est, {"malla": "reb", "eje": [0, 0, 1], "cotas": {"cubre_mm": 2, "separacion_mm": 0.5}})
ok(not o["aprueba"] and "fuente" in o["avisos"][0], "sin fuente, la operación se niega", o["avisos"][0][:60])
o = op({**est, "encerados": {}}, {"malla": "reb", "eje": [0, 0, 1], "cotas": {"cubre_mm": 2, "separacion_mm": 0.5, "fuente": FU}})
ok(not o["aprueba"], "sin unidades en el encerado, la operación lo dice", o["avisos"][0][:70])
# las unidades del puente de la pantalla (sin encerado): las mismas dos, mandadas como posiciones e índices
uu = {11: unidad(-4), 21: unidad(4)}
pz = [{"fdi": f, "posiciones": np.asarray(u["V"]).ravel().tolist(), "indices": np.asarray(u["F"]).ravel().tolist()} for f, u in uu.items()]
# la casilla «cara de abajo convexa» llega al Motor: antes el servidor armaba las cotas sin ella y devolvía la encía de
# siempre (se vio en el navegador, paso 9 de la prueba del puente)
oc = op({**est, "mallas": {**est["mallas"], "cresta": (Vh, Fh)}},
        {"malla": "cresta", "eje": [0, 0, 1], "piezas": pz, "cotas": {"cubre_mm": 2, "separacion_mm": 0.5, "fuente": FU, "base_convexa": True}})
json.dumps(oc)
ok((oc["medido"].get("base") or {}).get("convexa") is True and oc["medido"]["base"]["concavidad_max_mm"] <= 0.2,
   "la operación con base_convexa devuelve la cara de abajo convexa y su medida (se puede mandar como JSON)",
   f"{oc['medido'].get('base')} · {oc['avisos']}")
o_enc = op(est, {"malla": "reb", "eje": [0, 0, 1], "cotas": {"cubre_mm": 2, "separacion_mm": 0.5, "fuente": FU}})
o_pz = op({**est, "encerados": {}}, {"malla": "reb", "eje": [0, 0, 1], "piezas": pz, "cotas": {"cubre_mm": 2, "separacion_mm": 0.5, "fuente": FU}})
ok(o_pz["aprueba"] and abs(o_pz["volumen_mm3"] - o_enc["volumen_mm3"]) < 1e-6 and o_pz["medido"]["separacion"] == o_enc["medido"]["separacion"],
   "con las piezas del puente (sin encerado) sale la misma encía que con el encerado", f"{o_pz['volumen_mm3']} vs {o_enc['volumen_mm3']} · {o_pz['avisos']}")
json.dumps(o_pz)

# ══ 5. Los 14 dientes de la biblioteca montados sobre un reborde (el analítico de la prótesis total) ═══════════════
# La herradura de `pruebas/protesis_total.py` (cresta conocida, paladar a 2 mm) con `protesis_total.montar`: dientes de
# verdad, troneras de verdad y un reborde curvo. El escaneo real de un desdentado queda para cuando estén los rebordes
# de Mendeley (CC BY): el 311 de ProsthoObjects3D es un modelo cerrado con los scanbodies y no sirve (docs/general-deuda.md)
import importlib.util  # noqa: E402

import protesis_total as pt  # noqa: E402

_esp = importlib.util.spec_from_file_location("_pt_prueba", os.path.join(os.path.dirname(os.path.abspath(__file__)), "protesis_total.py"))
_src = open(_esp.origin).read()
_ns: dict = {"__file__": _esp.origin}
exec(compile(_src[:_src.index("def borde_de")], _esp.origin, "exec"), _ns)       # sólo la herradura, sin correr sus pruebas
Vr, Fr = _ns["reborde"](True)
eje = pt.eje_del_reborde(Vr, Fr)
mo = pt.montar(Vr, Fr, eje, "superior", pt.CotasMontaje(14.0, 11.0, 2.0, FU))
piezas = {f: {"V": p["V"], "F": p["F"]} for f, p in mo["piezas"].items()}
rr = ep.disenar(Vr, Fr, eje, piezas, ep.CotasEncia(3.0, 1.0, FU))
mr = rr["medido"]
ok(rr["estanca"] and mr["pedazos"] == 1 and len(mr["troneras"]) == 13,
   "herradura: la encía de los 14 dientes, estanca y en una pieza (13 troneras)", f"{mr['pedazos']} · {len(mr['troneras'])} · {rr['avisos']}")
ok(mr["separacion"]["min_mm"] >= 1.0 - 0.1 and abs(mr["separacion"]["mediana_mm"] - 1.0) < 0.15,
   "herradura: la separación al reborde es la pedida (1,0)", str(mr["separacion"]))
cub = [p["encia_sobre_el_cuello_mm"] for p in mr["piezas"].values()]
ok(min(cub) >= 2.9, "herradura: en todos los dientes la encía cubre los 3 mm del cuello", f"{sorted(cub)}")
ok(rr["entera_estanca"], "herradura: encía + dientes, una pieza estanca")
print(f"herradura: aprueba {rr['aprueba']} · volumen {rr['volumen_mm3']} mm³ · {rr['avisos']}", file=sys.stderr)
# festoneada, con papilas de 2 mm sobre dientes de verdad (cuellos curvos, troneras en V)
rf2 = ep.disenar(Vr, Fr, eje, piezas, ep.CotasEncia(3.0, 1.0, FU, papila_mm=2.0))
mf2 = rf2["medido"]
cub2 = [p["encia_sobre_el_cuello_mm"] for p in mf2["piezas"].values()]
pap2 = [p["sube_mm"] for p in mf2["papilas"]]
esp2 = [min(2.0, p["contacto_mm"]) for p in mf2["papilas"]]
ok(rf2["estanca"] and mf2["pedazos"] == 1 and rf2["entera_estanca"] and min(cub2) >= 2.9 and len(pap2) == 13
   and all(abs(x - e) < 0.2 for x, e in zip(pap2, esp2)),
   "herradura festoneada: estanca, una pieza, el medio de cada cuello cubierto 3 mm y en las 13 troneras la papila sube "
   "los 2 mm pedidos (o hasta el contacto, si los dientes se tocan más abajo)",
   f"medio {sorted(round(x, 2) for x in cub2)} · papila {[(p['entre'], p['sube_mm'], p['contacto_mm']) for p in mf2['papilas']]} · {rf2['avisos']}")

# las mismas 14 piezas como las manda la pantalla del puente (sin marco): el Motor saca el marco de las vecinas y las
# eminencias tienen que salir igual que con el marco del montaje (por vestibular, 1 mm a mitad de camino)
ok(all(np.asarray(p["marco"]).shape == (3, 3) for p in mo["piezas"].values()), "el montaje trae el marco de cada diente")
est_h = {"salida": tempfile.mkdtemp(), "mallas": {"herr": (Vr, Fr)}, "margenes": {}, "rutas": {}, "encerados": {}}
pz_h = [{"fdi": f, "posiciones": np.asarray(p["V"]).ravel().tolist(), "indices": np.asarray(p["F"]).ravel().tolist()} for f, p in mo["piezas"].items()]
oh = op(est_h, {"malla": "herr", "eje": eje.tolist(), "piezas": pz_h, "cotas": {"cubre_mm": 3, "separacion_mm": 1, "eminencia_mm": 1, "fuente": FU}})
emi_h = {p["fdi"]: p.get("eminencia_mm") for p in oh["medido"]["piezas"]}
ok(oh["estanca"] and all(x is not None and abs(x - 1.0) < 0.05 for x in emi_h.values()) and len(emi_h) == 14,
   "herradura desde la pantalla del puente: el marco sale de las vecinas y las 14 eminencias sobresalen 1,0", f"{emi_h} · {oh['avisos']}")
# contraprueba: el vestibular de las vecinas coincide con el del montaje en los 14 (con la normal del contorno de la
# arcada, el 17 y el 27 se torcían 90°: apuntaban a distal y la eminencia igual medía 1, porque se mide en su dirección)
pm = {f: {"V": p["V"], "F": p["F"]} for f, p in mo["piezas"].items()}
ep.marcos_del_puente(pm, eje, None)
angs = {f: round(float(np.degrees(np.arccos(np.clip(pm[f]["marco"][:, 0] @ np.asarray(p["marco"], float)[:, 0], -1, 1)))), 1)
        for f, p in mo["piezas"].items()}
ok(max(angs.values()) < 15, "contraprueba: el vestibular sacado de las vecinas y el del montaje difieren menos de 15° en los 14", str(angs))
dets = {f: (round(float(np.linalg.det(pm[f]["marco"])), 3), round(float(np.linalg.det(np.asarray(p["marco"], float))), 3)) for f, p in mo["piezas"].items()}
ok(all(abs(a_ - b_) < 0.05 for a_, b_ in dets.values()), "los marcos calculados tienen la misma mano que los del montaje en cada lado", str(dets))
p3u = {16: {"V": mo["piezas"][16]["V"], "F": mo["piezas"][16]["F"]}}
try:
    ep.marcos_del_puente(p3u, eje, None)
    ok(False, "una unidad sin vecinas ni arcada se niega")
except ValueError as e:
    ok(True, "una unidad sin vecinas ni arcada se niega", str(e)[:70])

# convexa sobre la herradura: una fila de 14, con los cortes perpendiculares al mesial del montaje en cada diente
rcv = ep.disenar(Vr, Fr, eje, {f: {"V": p["V"], "F": p["F"], "marco": p["marco"]} for f, p in mo["piezas"].items()},
                 ep.CotasEncia(3.0, 1.0, FU, base_convexa=True))
bcv = rcv["medido"]["base"]
ok(rcv["estanca"] and rcv["medido"]["pedazos"] == 1 and bcv["concavidad_max_mm"] is not None and bcv["concavidad_max_mm"] <= 0.2
   and rcv["medido"]["separacion"]["min_mm"] >= 1.0 - 0.1,
   "herradura convexa: estanca, una pieza, sin concavidades debajo de ninguno de los 14 (≤ 0,2) y a la separación pedida",
   f"{bcv} · sep {rcv['medido']['separacion']} · {rcv['avisos']}")
rcc = ep.disenar(Vr, Fr, eje, piezas, ep.CotasEncia(3.0, 1.0, FU))
Rr = ep.ferula.marco(eje)
cc = {f: ep.concavidad(rcc["vertices"], rcc["caras"], eje, Rr, (np.asarray(p["V"]) @ Rr.T)[:, :2], np.asarray(p["marco"], float)[:, 1], trimesh.Trimesh(Vr, Fr, process=False), 3.0) for f, p in mo["piezas"].items()}
ok(max(x for x in cc.values() if x is not None) > 0.5,
   "contraprueba herradura: copiando el reborde la cara de abajo es cóncava debajo de los dientes",
   str({f: None if x is None else round(x, 2) for f, x in cc.items()}))

# contraprueba real: con papila de 3, entre el 17 y el 16 los dientes se tocan a 2,43 sobre la línea de la encía
rf3 = ep.disenar(Vr, Fr, eje, piezas, ep.CotasEncia(3.0, 1.0, FU, papila_mm=3.0))
p3 = {tuple(p["entre"]): p for p in rf3["medido"]["papilas"]}
ok(any("entre la 17 y la 16 los dientes se tocan a 2,43" in a for a in rf3["avisos"])
   and not any("16 y la 15" in a for a in rf3["avisos"]) and abs(p3[(16, 15)]["sube_mm"] - 3.0) < 0.1,
   "contraprueba: papila de 3 mm, el 17-16 se toca más abajo y lo dice; el 16-15 sí llega a 3",
   f"{[a for a in rf3['avisos']][:3]} · 16-15 {p3[(16, 15)]}")

print("TODO OK" if not FALLAS else f"{len(FALLAS)} FALLAS", file=sys.stderr)
print("TODO OK" if not FALLAS else f"{len(FALLAS)} FALLAS")
sys.exit(1 if FALLAS else 0)
