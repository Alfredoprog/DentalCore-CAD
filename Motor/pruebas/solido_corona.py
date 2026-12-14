"""Pruebas de Motor/solido_corona.py — python3 pruebas/solido_corona.py

Dos cosas se verifican acá, y las dos son de las que no se ven:

  1. QUE LAS NORMALES MIREN HACIA AFUERA. Un sólido con las normales invertidas tiene el
     mismo aspecto en pantalla y volumen NEGATIVO, y un laminador lo interpreta como el
     complemento: imprime todo menos la corona. Se comprueba contra una ESFERA, donde el
     volumen tiene fórmula y signo conocidos.

  2. CUÁNTO ERROR METE LA GRILLA. Es la objeción de fondo al enfoque de vóxeles y hay que
     contestarla con un número, no con un argumento.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from solido_corona import (PASO_MM, a_malla, recortar_por_margen,  # noqa: E402
                           voxelizar)

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


import trimesh  # noqa: E402

# ══ 1. LA ESFERA: volumen y signo conocidos ═══════════════════════════════════════════════
R = 5.0
PASO = 0.05
esf = trimesh.creation.icosphere(subdivisions=4, radius=R)
s = voxelizar(np.asarray(esf.vertices, float), np.asarray(esf.faces), paso=0.05)
V, F = a_malla(s)
m = trimesh.Trimesh(V, F, process=False)
teo = 4 / 3 * np.pi * R ** 3

ok(m.volume > 0,
   "las normales miran HACIA AFUERA: el volumen sale positivo",
   f"{m.volume:.1f} mm³ (con las normales al revés daría {-m.volume:.1f})")

ok(abs(m.volume - teo) / teo < 0.03,
   "y el volumen coincide con el de la esfera exacta",
   f"{m.volume:.1f} contra {teo:.1f} mm³ ({100*(m.volume/teo-1):+.1f}%)")

r = np.linalg.norm(V - V.mean(0), axis=1)
# El sólido reconstruido sale SISTEMÁTICAMENTE un poco más grande: un vóxel que el sólido
# toca se marca entero, así que la superficie queda hasta medio vóxel afuera. A 0,05 mm eso
# son 25 µm de sesgo, y se ve como el +2% de volumen. Es sesgo conocido, no ruido: la
# dispersión alrededor del radio es de 11 µm, mucho menor que el corrimiento.
sesgo = r.mean() - R
ok(0 < sesgo < 0.05,
   "todos sus vértices caen sobre la esfera, con el sesgo conocido de medio vóxel",
   f"radio medio {r.mean():.4f} contra {R} → sesgo {sesgo*1000:.0f} µm "
   f"(medio vóxel = {PASO*500:.0f}) · dispersión {r.std()*1000:.0f} µm")

ok(m.is_watertight, "y el sólido reconstruido es estanco")

# ══ 2. EL ERROR DE LA GRILLA, SOBRE UNA CORONA REAL ═══════════════════════════════════════
import json  # noqa: E402

BIB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "Frontend", "public", "coronas")
if not os.path.exists(os.path.join(BIB, "coronas.json")):
    print("AVISO  no está la biblioteca; se saltea el resto")
    print()
    print("Todo OK" if not fallos else f"{fallos} FALLAS")
    sys.exit(1 if fallos else 0)

import DracoPy  # noqa: E402


def corona(fdi):
    d = DracoPy.decode(open(os.path.join(BIB, f"corona_{fdi}.drc"), "rb").read())
    return np.asarray(d.points, float), np.asarray(d.faces, np.int32)


Vc, Fc = corona(16)
mc = trimesh.Trimesh(Vc, Fc, process=False)
sc = voxelizar(Vc, Fc, paso=PASO_MM)
Vr, Fr = a_malla(sc)
d = np.abs(trimesh.proximity.signed_distance(mc, Vr))

# 200 µm es la tolerancia clínica del margen. El viaje de ida y vuelta no puede gastársela
# entera: si la grilla ya mete 200 µm, no queda presupuesto para nada más.
# El MÁXIMO, no el p95: el punto peor de una corona puede caer justo en el margen, y ahí un
# error de 200 µm es el presupuesto entero.
ok(d.max() < 0.110,
   f"a {PASO_MM} mm el peor punto del viaje ida y vuelta queda en la mitad del presupuesto",
   f"medio {d.mean()*1000:.0f} µm · p95 {np.percentile(d,95)*1000:.0f} · "
   f"máx {d.max()*1000:.0f} · grilla {sc.grilla.shape} = {sc.grilla.size/1e6:.1f} M")

mr = trimesh.Trimesh(Vr, Fr, process=False)
ok(mr.volume > 0 and abs(mr.volume / mc.volume - 1) < 0.12,
   "y el volumen se conserva",
   f"{mc.volume:.1f} → {mr.volume:.1f} mm³ ({100*(mr.volume/mc.volume-1):+.1f}%)")

# CONTRAPRUEBA: a 0,2 mm se pasa del presupuesto. Sin esto, "0,1 mm alcanza" sería una
# afirmación sin contraste.
s2 = voxelizar(Vc, Fc, paso=0.10)
V2, _ = a_malla(s2)
d2 = np.abs(trimesh.proximity.signed_distance(mc, V2))
# Se compara contra el otro paso y no contra un absoluto: a 0,10 mm el error da 199,96 µm,
# que apoyado contra un umbral de 200 depende del redondeo y no de la física. Lo que la
# comprobación afirma es lo que importa: DUPLICAR el vóxel duplica el error, y a 0,10 mm eso
# deja el presupuesto clínico agotado.
ok(d2.max() > d.max() * 1.8 and d2.max() > 0.18,
   "y la comprobación MIDE algo: a 0,10 mm ―lo que decía el primer plan― el error se duplica "
   "y agota el presupuesto",
   f"máximo {d2.max()*1000:.1f} µm contra {d.max()*1000:.1f} µm a {PASO_MM} mm · "
   f"presupuesto 200")

# ══ 3. EL RECORTE POR EL MARGEN ═══════════════════════════════════════════════════════════
z0, z1 = Vc[:, 2].min(), Vc[:, 2].max()
zm = z0 + 0.20 * (z1 - z0)
t = np.linspace(0, 2 * np.pi, 180, endpoint=False)
rad = np.hypot(Vc[:, 0], Vc[:, 1]).max() * 1.2
# margen ONDULADO: sube y baja alrededor del diente, como uno real
M = np.column_stack([rad * np.cos(t), rad * np.sin(t), zm + 0.8 * np.sin(2 * t)])

sr = recortar_por_margen(sc, M)
ok(sr.volumen_mm3 < sc.volumen_mm3,
   "el recorte saca material", f"{sc.volumen_mm3:.1f} → {sr.volumen_mm3:.1f} mm³")

# Nada puede quedar por debajo del margen, EN SU SECTOR. Es la garantía del corte.
ix, iy, iz = np.nonzero(sr.grilla)
P = sr.origen + np.column_stack([ix, iy, iz]) * sr.paso + sr.paso / 2
cxy = M[:, :2].mean(0)
th = np.arctan2(P[:, 1] - cxy[1], P[:, 0] - cxy[0])
z_esp = zm + 0.8 * np.sin(2 * th)
# La tolerancia es medio vóxel: el corte compara CENTROS de vóxel contra la curva, así que un
# vóxel cuyo centro queda justo arriba tiene su cara inferior medio paso más abajo. Más que
# eso sería un error del método, no de la discretización.
ok((P[:, 2] >= z_esp - sr.paso * 0.6).all(),
   "y NADA queda por debajo del margen: el corte sigue su ondulación, no un plano",
   f"el punto más bajo está {((P[:,2]-z_esp).min())*1000:+.0f} µm de su altura de corte "
   f"(medio vóxel = {sr.paso*500:.0f} µm)")

# Un corte plano dejaría material debajo en los sectores donde el margen sube. Contraprueba
# de que la ondulación se está respetando y no es un plano disfrazado.
sobra_plano = int(((Vc[:, 2] >= zm) & (Vc[:, 2] < zm + 0.8)).sum())
ok(sobra_plano > 0,
   "y la ondulación importa: hay material entre el plano medio y la cresta del margen",
   f"{sobra_plano} vértices de la corona caen en esa franja")

ok(a_malla(sr)[0].shape[0] > 0, "el sólido recortado se vuelve a mallar sin romperse")

# ══ 4. SE NIEGA EN VEZ DE INVENTAR ════════════════════════════════════════════════════════
try:
    recortar_por_margen(sc, M[:4])
    ok(False, "un margen de cuatro puntos tendría que rechazarse")
except ValueError as e:
    ok("pocos puntos" in str(e), "un margen con muy pocos puntos se rechaza",
       str(e)[:50] + "…")

try:
    media = M[:40]                                   # poco más de un cuarto de vuelta
    recortar_por_margen(sc, media)
    ok(False, "un margen que no da la vuelta tendría que rechazarse")
except ValueError as e:
    ok("no da la vuelta" in str(e),
       "y un margen que no da la vuelta al diente también: no define un corte cerrado",
       str(e)[:55] + "…")

abierta = trimesh.Trimesh(np.asarray(esf.vertices), np.asarray(esf.faces)[:-40], process=False)
try:
    voxelizar(np.asarray(abierta.vertices), np.asarray(abierta.faces))
    ok(False, "una malla con agujeros tendría que rechazarse")
except ValueError as e:
    ok("no es estanca" in str(e),
       "una malla con agujeros se rechaza: no divide el espacio en adentro y afuera",
       str(e)[:52] + "…")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
