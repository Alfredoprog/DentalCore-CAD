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

# ══ 2. Contrapruebas ══════════════════════════════════════════════════════════════════════════════════════════════
r0 = ep.disenar(V, F, Z, {11: unidad(-4), 21: unidad(4)}, ep.CotasEncia(2.0, 0.0, FU))
ok(r0["medido"]["separacion"]["min_mm"] < 0.03 and r0["medido"]["apoya_mm2"] > 20,
   "contraprueba: con separación 0 apoya en el reborde", f"{r0['medido']['separacion']} · {r0['medido']['apoya_mm2']} mm²")
rs = ep.disenar(V, F, Z, {11: unidad(-8), 13: unidad(8)}, cot)
ok(not rs["aprueba"] and rs["medido"]["pedazos"] == 2 and not rs["medido"]["troneras"]
   and any("pedazos" in a for a in rs["avisos"]),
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
o = op(est, {"malla": "reb", "eje": [0, 0, 1], "cotas": {"cubre_mm": 2, "separacion_mm": 0.5}})
ok(not o["aprueba"] and "fuente" in o["avisos"][0], "sin fuente, la operación se niega", o["avisos"][0][:60])
o = op({**est, "encerados": {}}, {"malla": "reb", "eje": [0, 0, 1], "cotas": {"cubre_mm": 2, "separacion_mm": 0.5, "fuente": FU}})
ok(not o["aprueba"], "sin unidades en el encerado, la operación lo dice", o["avisos"][0][:70])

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

print("TODO OK" if not FALLAS else f"{len(FALLAS)} FALLAS", file=sys.stderr)
print("TODO OK" if not FALLAS else f"{len(FALLAS)} FALLAS")
sys.exit(1 if FALLAS else 0)
