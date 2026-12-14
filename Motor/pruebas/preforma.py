"""Pruebas de la preforma. Una preforma en D (cilindro R 3, alto 12, con una cara plana en x = 2,4) y un pilar
excéntrico (cilindro R 1,6 corrido 1,2 mm del eje en +x, de z = 1 a 9) sobre un implante con su eje en una dirección
cualquiera. Sin girar, el pilar pega en la cara plana (sobresale 2,8 − 2,4 = 0,4); girado más de 31° (acos 2,4/2,8), queda
contra la parte redonda y le sobran 3 − 2,8 = 0,2 mm. Contrapruebas: un pilar más grueso (R 2, llega a 3,2 en todos los giros: no entra
nunca), uno más alto que la preforma, un margen mayor que lo que sobra, y las negativas."""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import preforma as pf  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    fallos += not c
    print(f"{'OK   ' if c else 'FALLA'} {m}" + (f"  → {extra}" if extra else ""))


import manifold3d as mf  # noqa: E402

def malla(s):
    m = s.to_mesh()
    return np.asarray(m.vert_properties)[:, :3].astype(float), np.asarray(m.tri_verts).astype(np.int64)


pre = mf.Manifold.cylinder(12, 3.0, 3.0, 256) - mf.Manifold.cube([5, 10, 30]).translate([2.4, -5, -5])
Vp, Fp = malla(pre)
EJE = np.array([0.3, -0.2, 0.93])
EJE /= np.linalg.norm(EJE)
PLAT = np.array([10.0, -4.0, 2.0])
R = pf._marco(EJE)


def pilar(r, x0, z0=1.0, z1=9.0):
    Vl, Fl = malla(mf.Manifold.cylinder(z1 - z0, r, r, 256).translate([x0, 0, z0]))
    return Vl @ R + PLAT, Fl                  # del marco del implante al escaneo


FU = "valores de banco de prueba, NO clínicos"
Va, _ = pilar(1.6, 1.2)
r = pf.verificar(Va, PLAT, EJE, Vp, Fp, pf.CotasPreforma(0.15, FU))
# lo más alejado del eje (a 2,8) pega en la cara plana mientras quede a menos de acos(2,4 / 2,8) = 31° de +x: cualquier
# giro fuera de ese abanico deja los mismos 0,2 mm contra la parte redonda
ok(r["aprueba"] and abs(r["giro_grados"] - 180) <= 180 - 31 - 1 and abs(r["sobra_min_mm"] - 0.2) < 0.01,
   "el pilar excéntrico entra girado lejos de la cara plana: le sobran 0,2 mm (contra 0,15 de margen), aprueba",
   f"giro {r['giro_grados']}° · sobra {r['sobra_min_mm']}")
s0 = dict((g, x) for g, x in r["sobra_por_giro"])[0.0]
ok(abs(s0 + 0.4) < 0.02, "sin girar pega en la cara plana: sobresale 0,4", f"{s0}")
rm = pf.verificar(Va, PLAT, EJE, Vp, Fp, pf.CotasPreforma(0.3, FU))
ok(not rm["aprueba"] and any("margen de fresado" in a for a in rm["avisos"]),
   "contraprueba: con margen 0,3 (más que lo que sobra) no aprueba y dice que la fresa no pasa", rm["avisos"][0][:90])
Vg, _ = pilar(2.0, 1.2)
rg = pf.verificar(Vg, PLAT, EJE, Vp, Fp, pf.CotasPreforma(0.15, FU))
ok(not rg["aprueba"] and abs(rg["sobra_min_mm"] + 0.2) < 0.01 and any("ningún giro" in a for a in rg["avisos"]),
   "contraprueba: un pilar que llega a 3,2 del eje no entra en ningún giro (sobresale 0,2) y lo dice",
   f"{rg['sobra_min_mm']} · {rg['avisos'][0][:80]}")
Vt, _ = pilar(1.0, 0.0, 1.0, 12.5)
rt = pf.verificar(Vt, PLAT, EJE, Vp, Fp, pf.CotasPreforma(0.15, FU))
ok(not rt["aprueba"] and abs(rt["sobra_min_mm"] + 0.5) < 0.01 and abs(rt["peor_altura_mm"] - 12.5) < 0.05,
   "contraprueba: un pilar más alto que la preforma sobresale 0,5 arriba (a 12,5 mm)", f"{rt['sobra_min_mm']} a {rt['peor_altura_mm']}")


def niega(f, texto):
    try:
        f()
    except ValueError as e:
        return texto in str(e)
    return False


ok(niega(lambda: pf.verificar(Va, PLAT, EJE, Vp, Fp, pf.CotasPreforma(0.15, "")), "fuente"), "se niega: sin fuente")
ok(niega(lambda: pf.verificar(Va, PLAT, EJE, Vp, Fp, pf.CotasPreforma(0.15, "valor supuesto")), "fuente"), "se niega: fuente supuesta")
ok(niega(lambda: pf.verificar(Va, PLAT, EJE, Vp, Fp, pf.CotasPreforma(3.0, FU)), "fuera de rango"), "se niega: margen de 3 mm")
ok(niega(lambda: pf.verificar(Va, PLAT, EJE, Vp, Fp[:-10], pf.CotasPreforma(0.15, FU)), "no es cerrado"), "se niega: una preforma abierta")

# la operación: el pilar guardado por `pilar` contra el STL de la preforma que sube la pantalla
import json  # noqa: E402
import tempfile  # noqa: E402

import servidor  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    ruta = os.path.join(tmp, "preforma.stl")
    trimesh.Trimesh(Vp, Fp).export(ruta)
    est = {"salida": tmp, "mallas": {"arc": (Va, np.zeros((0, 3), int))},
           "pilares": {"arc": {"V": Va, "plataforma": PLAT, "eje": EJE}}}
    op = servidor.OPERACIONES["pilar_en_preforma"][0]
    o = op(est, {"malla": "arc", "preforma": ruta, "cotas": {"margen_mm": 0.15, "fuente": FU}})
    ok(o["aprueba"] and abs(o["sobra_min_mm"] - 0.2) < 0.01 and json.dumps(o, default=str),
       "la operación: entra, 0,2 mm, y se puede mandar como JSON", f"{o.get('sobra_min_mm')} · {o['avisos']}")
    o = op({**est, "pilares": {}}, {"malla": "arc", "preforma": ruta, "cotas": {"margen_mm": 0.15, "fuente": FU}})
    ok(not o["aprueba"] and "Armar el pilar" in o["avisos"][0], "la operación sin pilar armado lo dice", o["avisos"][0])
    o = op(est, {"malla": "arc", "preforma": os.path.join(tmp, "no.stl"), "cotas": {"margen_mm": 0.15, "fuente": FU}})
    ok(not o["aprueba"] and "no está el STL" in o["avisos"][0], "la operación sin el archivo lo dice", o["avisos"][0])
    o = op(est, {"malla": "arc", "preforma": ruta, "cotas": {"margen_mm": 0.15}})
    ok(not o["aprueba"] and "fuente" in o["avisos"][0], "la operación sin fuente se niega", o["avisos"][0][:60])

print("TODO OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
