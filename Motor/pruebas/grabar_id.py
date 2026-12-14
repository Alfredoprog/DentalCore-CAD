"""Pruebas de Motor/grabar_id.py — python3 pruebas/grabar_id.py

Un grabado mal hecho tiene dos formas de fallar y las dos son silenciosas:

  · queda en la cara EXTERNA y se ve en la boca ―o se pierde al pulir―;
  · se come la pared y la corona se fractura a los meses.

Las dos se ven bien en pantalla. Así que se miden sobre una cáscara de espesor conocido.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ahuecar_corona import Material, ahuecar  # noqa: E402
from grabar_id import PROFUNDIDAD_MM, grabar, verificar_pared  # noqa: E402
from solido_corona import voxelizar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


import trimesh  # noqa: E402

PASO = 0.10
MAT = Material("banco", PASO * 2, 0.60, "valores de banco, NO clínicos")

# Una cáscara de espesor conocido: esferas concéntricas de 6 y 4,5 → pared 1,5 mm.
ext = trimesh.creation.icosphere(subdivisions=4, radius=6.0)
s = voxelizar(np.asarray(ext.vertices, float), np.asarray(ext.faces), paso=PASO)
gx, gy, gz = [s.origen[k] + np.arange(s.grilla.shape[k]) * PASO + PASO / 2 for k in range(3)]
cen = np.asarray(ext.vertices).mean(0)
r2 = ((gx - cen[0])[:, None, None] ** 2 + (gy - cen[1])[None, :, None] ** 2
      + (gz - cen[2])[None, None, :] ** 2)
cas = ahuecar(s, r2 <= 4.5 ** 2, MAT)

OCL = np.array([0.0, 0.0, 1.0])
g = grabar(cas, "AB-1234", OCL)

# ══ 1. GRABA, Y GRABA ADENTRO ═════════════════════════════════════════════════════════════
quitados = int(cas.grilla.sum() - g.grilla.sum())
ok(quitados > 0, "graba: quita material", f"{quitados:,} vóxeles")

ok(g.procedencia["grabado"]["cara"] == "intradós",
   "y lo hace en el INTRADÓS, no en la cara externa",
   "la externa se ve en la boca y se pierde al pulir")

# El material quitado tiene que estar del lado de ADENTRO. Se comprueba con el radio: los
# vóxeles que desaparecieron están cerca de la superficie interna (4,5), no de la externa (6).
quit_mask = cas.grilla & ~g.grilla
iq = np.nonzero(quit_mask)
rq = np.sqrt(r2[iq])
ok(rq.mean() < 5.0,
   "el material sale de la cara interna: los vóxeles quitados están cerca del intradós",
   f"radio medio {rq.mean():.2f} — intradós a 4,5 · extradós a 6,0")

# ══ 2. NO SE COME LA PARED ════════════════════════════════════════════════════════════════
antes = verificar_pared(cas, MAT)
desp = verificar_pared(g, MAT)
ok(desp["aprueba"],
   "y la pared sigue cumpliendo el mínimo del material después de grabar",
   f"p1 {antes['p1_mm']:.2f} → {desp['p1_mm']:.2f} mm ≥ {MAT.espesor_minimo_mm}")

ok(desp["p1_mm"] >= antes["p1_mm"] - PROFUNDIDAD_MM * 2,
   "no se lleva más pared que la profundidad que declaró",
   f"perdió {(antes['p1_mm']-desp['p1_mm'])*1000:.0f} µm con "
   f"{PROFUNDIDAD_MM*1000:.0f} declarados")

# ══ 3. LA PROCEDENCIA VIAJA ═══════════════════════════════════════════════════════════════
ok(g.procedencia["grabado"]["identificador"] == "AB-1234",
   "el identificador queda registrado en la procedencia, tal cual se grabó")

# ══ 4. SE NIEGA EN VEZ DE INVENTAR ════════════════════════════════════════════════════════
try:
    grabar(cas, "AB#1234", OCL)
    ok(False, "un carácter que no se puede grabar tendría que rechazarse")
except ValueError as e:
    ok("NO se sustituyen" in str(e),
       "un carácter fuera del juego se RECHAZA en vez de sustituirse",
       "un identificador con un carácter cambiado señala a otro paciente")

try:
    grabar(cas, "", OCL)
    ok(False, "un identificador vacío tendría que rechazarse")
except ValueError as e:
    ok("vacío" in str(e), "un identificador vacío se rechaza")

try:
    grabar(cas, "ESTE-IDENTIFICADOR-ES-DEMASIADO-LARGO-PARA-ENTRAR", OCL)
    ok(False, "un identificador que no entra tendría que rechazarse")
except ValueError as e:
    ok("NO se abrevia" in str(e),
       "y uno que no entra se rechaza en vez de abreviarse",
       "abreviado señala a otro caso")

try:
    grabar(s, "AB-1234", OCL)          # el macizo, sin ahuecar
    ok(False, "un sólido sin cavidad tendría que rechazarse")
except ValueError as e:
    ok("no está ahuecado" in str(e),
       "y un sólido sin ahuecar también: no hay intradós donde grabar",
       "grabar por fuera se vería en la boca")

# ══ 5. TEXTOS DISTINTOS, GRABADOS DISTINTOS ═══════════════════════════════════════════════
# Si dos identificadores distintos dieran el mismo grabado, no serviría para nada.
g2 = grabar(cas, "CD-5678", OCL)
dif = int((g.grilla != g2.grilla).sum())
ok(dif > 0, "dos identificadores distintos dejan grabados distintos",
   f"{dif:,} vóxeles de diferencia")

# ══ 6. ¿SOBREVIVE A LA CADENA? ════════════════════════════════════════════════════════════
#
# ES LA PRUEBA QUE IMPORTA. Un hueco de 150 µm es exactamente el tamaño de lo que el suavizado
# está para sacar: si Taubin lo borra, el grabado existe en la grilla y NO existe en el STL,
# y eso no se ve hasta que salen doce piezas iguales de la impresora.
from solido_corona import a_malla  # noqa: E402
from suavizar_malla import taubin  # noqa: E402
from simplificar_malla import simplificar_hasta_tolerancia  # noqa: E402


def profundidad_del_grabado(Vg, Fg, Vs, Fs):
    """Cuánto se separan las dos mallas ahí donde se grabó. Si el grabado se borró, ~0.

    SE MIDE EL MÁXIMO, no un percentil. Un grabado son 212 vóxeles sobre una malla de más de
    200.000 caras: cualquier percentil, incluso el 99,5, lo ve como cero. Se probó y daba
    0 µm sobre un grabado que estaba perfectamente ahí ―huella de 5,3 × 0,9 mm, exactamente
    el tamaño del texto―.

    Es el caso opuesto al del espesor de pared, donde el mínimo absoluto engaña y hay que
    tomar un percentil. Acá la señal ES el extremo: qué estadístico sirve depende de si lo
    que se busca es lo típico o lo excepcional.
    """
    d = np.abs(trimesh.proximity.signed_distance(
        trimesh.Trimesh(Vs, Fs, process=False), Vg))
    return float(d.max())


Vsin, Fsin = a_malla(cas)
Vcon, Fcon = a_malla(g)
cruda = profundidad_del_grabado(Vcon, Fcon, Vsin, Fsin)
ok(cruda > PROFUNDIDAD_MM * 0.5,
   "el grabado se ve en la malla recién extraída",
   f"{cruda*1000:.0f} µm de hueco contra {PROFUNDIDAD_MM*1000:.0f} grabados")

Vsu = taubin(Vcon, Fcon, iteraciones=8)
tras_suav = profundidad_del_grabado(Vsu, Fcon, Vsin, Fsin)
ok(tras_suav > cruda * 0.5,
   "y SOBREVIVE al suavizado: Taubin no se lo lleva",
   f"{cruda*1000:.0f} → {tras_suav*1000:.0f} µm")

sm = simplificar_hasta_tolerancia(Vsu, Fcon, 0.030)
tras_simp = profundidad_del_grabado(sm.vertices, sm.caras, Vsin, Fsin)
ok(tras_simp > cruda * 0.4,
   "y a la simplificación: sigue estando en el STL que se manda a imprimir",
   f"{tras_suav*1000:.0f} → {tras_simp*1000:.0f} µm con {len(sm.caras):,} caras")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
