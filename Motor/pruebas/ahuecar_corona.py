"""Pruebas de Motor/ahuecar_corona.py — python3 pruebas/ahuecar_corona.py

Ahuecar es donde una corona deja de ser un dibujo y pasa a ser una pieza que se cementa. Dos
números deciden si sirve, y los dos son invisibles en pantalla:

    · el ESPACIADOR: si falta, la corona no asienta y queda alta; si sobra, se descementa;
    · el ESPESOR de pared: si queda fino, la corona se fractura en boca a los meses.

Los dos se miden acá contra ESFERAS CONCÉNTRICAS, donde el espesor de la cáscara y el hueco
del espaciador tienen valor conocido de antemano. Sobre un diente, una pared 0,3 mm más fina
de lo que se pidió se ve idéntica.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ahuecar_corona import (BANDA_CERVICAL_MM, Material, ahuecar,  # noqa: E402
                            verificar_espesor)
from solido_corona import Solido, voxelizar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


# Un material de banco de prueba. Los valores NO son clínicos y la fuente lo dice: sirven
# para verificar la geometría, no para fabricar nada.
BANCO = Material(nombre="banco de prueba", espaciador_mm=0.08, espesor_minimo_mm=0.60,
                 fuente="valores de banco de prueba, NO clínicos — sólo verifican geometría")

# El banco de esferas va a 0,10 mm y con radios chicos A PROPÓSITO. Acá no se está midiendo la
# cota de la grilla ―eso es `pruebas/solido_corona.py`, que sí corre a 0,05― sino que la
# geometría del ahuecado sea la correcta, y para eso la resolución fina no aporta nada y
# cuesta mucho: `espesor_local` hace una transformada de distancia POR NIVEL de radio, así
# que el costo crece con el volumen de la grilla por el número de niveles. Con R=6 a 0,05 mm
# esta prueba tardaba 146 s; con R=3 a 0,10 mm mide lo mismo en una fracción.
# 0,05 y NO 0,10: el espaciador de 80 µm no cabe en una grilla de 100 µm y la dilatación
# agregaría cero vóxeles. Se había puesto 0,10 para que la prueba corriera rápido y así dejó
# de probar lo que decía —el módulo ahora se niega, pero la lección es que adelgazar una
# prueba puede vaciarla—.
PASO = 0.05

# ══ ESFERAS CONCÉNTRICAS: el espesor tiene valor conocido ═════════════════════════════════
import trimesh  # noqa: E402

R_EXT, R_INT = 3.0, 1.9          # cáscara teórica de 1,1 mm antes del espaciador
ext = trimesh.creation.icosphere(subdivisions=4, radius=R_EXT)
s_ext = voxelizar(np.asarray(ext.vertices, float), np.asarray(ext.faces), paso=PASO)

ix, iy, iz = np.indices(s_ext.grilla.shape)
C = s_ext.origen + np.stack([ix, iy, iz], -1) * PASO + PASO / 2
r = np.linalg.norm(C - np.asarray(ext.vertices).mean(0), axis=-1)
prep = r <= R_INT                 # el "muñón": una esfera interior

cas = ahuecar(s_ext, prep, BANCO)

# El espesor esperado es (R_EXT − R_INT) − espaciador: el espaciador se come pared.
esperado = (R_EXT - R_INT) - BANCO.espaciador_mm
med = verificar_espesor(cas, BANCO)
ok(abs(med["mediana_mm"] - esperado) < 0.20,
   "el espesor de la cáscara es el que dice la geometría, no el que uno cree",
   f"mediana {med['mediana_mm']:.3f} mm contra {esperado:.3f} esperado")

# EL ESPACIADOR TIENE QUE ESTAR. Se mide dónde empieza la cáscara respecto del muñón.
dentro = r[cas.grilla]
ok(abs(dentro.min() - (R_INT + BANCO.espaciador_mm)) < 2 * PASO,
   f"y el espaciador de {BANCO.espaciador_mm*1000:.0f} µm está: la cáscara no toca el muñón",
   f"empieza a {dentro.min():.3f} mm del centro, muñón a {R_INT}")

ok(med["aprueba"],
   "con pared de sobra, aprueba", f"p1 {med['p1_mm']:.3f} ≥ {BANCO.espesor_minimo_mm} mm")

# ══ EL ESPACIADOR CAMBIA LA PARED, Y SE NOTA ══════════════════════════════════════════════
GRUESO = Material("espaciador grueso", 0.35, 0.60, "banco de prueba")
cas2 = ahuecar(s_ext, prep, GRUESO)
med2 = verificar_espesor(cas2, GRUESO)
ok(med2["mediana_mm"] < med["mediana_mm"] - 0.15,
   "un espaciador más grueso adelgaza la pared: los dos números están acoplados",
   f"{med['mediana_mm']:.3f} mm con {BANCO.espaciador_mm*1000:.0f} µm → "
   f"{med2['mediana_mm']:.3f} mm con {GRUESO.espaciador_mm*1000:.0f} µm")

# ══ UNA PARED FINA SE DETECTA ═════════════════════════════════════════════════════════════
EXIGENTE = Material("exigente", 0.08, 1.50, "banco de prueba")
med3 = verificar_espesor(cas, EXIGENTE)
ok(not med3["aprueba"],
   "y si el material exige más de lo que hay, NO aprueba en vez de dejarlo pasar",
   f"p1 {med3['p1_mm']:.3f} contra {EXIGENTE.espesor_minimo_mm} exigidos · "
   f"{med3['fraccion_bajo_minimo']*100:.0f}% de la pared por debajo")

# ══ SE NIEGA EN VEZ DE INVENTAR ═══════════════════════════════════════════════════════════
for fuente, etiqueta in [("", "sin fuente"), ("supuesta", "fuente «supuesta»"), ("?", "«?»")]:
    try:
        ahuecar(s_ext, prep, Material("x", 0.08, 0.6, fuente))
        ok(False, f"un material con {etiqueta} tendría que rechazarse")
    except ValueError as e:
        ok("no declara de dónde" in str(e),
           f"un material con {etiqueta} se rechaza: esos números no se suponen",
           str(e)[:52] + "…")

try:
    ahuecar(s_ext, prep, Material("absurdo", 5.0, 0.6, "banco de prueba"))
    ok(False, "un espaciador de 5 mm tendría que rechazarse")
except ValueError as e:
    ok("fuera de todo rango" in str(e), "un espaciador absurdo se rechaza", str(e)[:45] + "…")

try:
    ahuecar(s_ext, prep[:-4], BANCO)
    ok(False, "una preparación en otra grilla tendría que rechazarse")
except ValueError as e:
    ok("misma grilla" in str(e),
       "y una preparación en otra grilla también: no se remuestrea a ciegas",
       str(e)[:48] + "…")

try:
    ahuecar(s_ext, r <= R_EXT + 1.0, BANCO)      # muñón más grande que la corona
    ok(False, "un muñón más grande que la corona tendría que rechazarse")
except ValueError as e:
    ok("se come toda la corona" in str(e),
       "si la preparación se come toda la corona, se niega en vez de devolver nada",
       str(e)[:50] + "…")

# ══ SOBRE UNA CORONA REAL ═════════════════════════════════════════════════════════════════
BIB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "Frontend", "public", "coronas")
if os.path.exists(os.path.join(BIB, "coronas.json")):
    import DracoPy  # noqa: E402
    d = DracoPy.decode(open(os.path.join(BIB, "corona_16.drc"), "rb").read())
    Vc, Fc = np.asarray(d.points, float), np.asarray(d.faces, np.int32)
    # Grueso a propósito ―acá se prueba la FORMA, no la cota―, y por eso el espaciador va
    # declarado acorde: 80 µm no caben en una grilla de 160 y el módulo se niega, con razón.
    PASO_FORMA = 0.16
    BANCO_GRUESO = Material("banco grueso", PASO_FORMA * 2, 0.60,
                            "banco de prueba de FORMA, no clínico")
    sc = voxelizar(Vc, Fc, paso=PASO_FORMA)
    ix, iy, iz = np.indices(sc.grilla.shape)
    Cc = sc.origen + np.stack([ix, iy, iz], -1) * sc.paso + sc.paso / 2
    # Un muñón de juguete: la corona encogida al 70% sobre su propio eje.
    cen = Vc.mean(0)
    munon = np.linalg.norm((Cc - cen) / 0.70 + cen - cen, axis=-1) <= \
        np.linalg.norm(Vc - cen, axis=1).mean() * 0.70
    try:
        cr = ahuecar(sc, munon, BANCO_GRUESO)
        mr = verificar_espesor(cr, BANCO_GRUESO)
        ok(cr.grilla.sum() < sc.grilla.sum() and mr["mediana_mm"] > 0,
           "sobre una corona real, ahuecar deja cáscara y la mide",
           f"{sc.volumen_mm3:.0f} → {cr.volumen_mm3:.0f} mm³ · pared mediana "
           f"{mr['mediana_mm']:.2f} mm · p1 {mr['p1_mm']:.2f}")
    except ValueError as e:
        ok(False, "sobre una corona real tendría que ahuecar", str(e)[:60])

# ══ LA BANDA CERVICAL: el espacio de cemento NO puede llegar al margen ════════════════════
#
# Es el defecto que este módulo tenía y que ninguna de las 52 pruebas detectaba. Una corona
# ASIENTA sobre la línea de terminación: es su tope. Con cemento ahí no hay tope, la corona
# flota, el ajuste marginal se pierde y la brecha queda expuesta.
#
# Se mide sobre las esferas concéntricas con un margen a una altura conocida: por debajo de
# la banda el hueco tiene que ser CERO, y bien arriba, el espaciador completo.
zc = 0.0                                    # el margen, en el ecuador de la esfera
t = np.linspace(0, 2 * np.pi, 180, endpoint=False)
MARGEN = np.column_stack([R_EXT * np.cos(t), R_EXT * np.sin(t), np.full(180, zc)])

con_banda = ahuecar(s_ext, prep, BANCO, margen=MARGEN)

# Radio del intradós a distintas alturas sobre el margen. Con el muñón en R_INT, el hueco es
# (radio del intradós − R_INT).
ix, iy, iz = np.nonzero(con_banda.grilla)
Pv = con_banda.origen + np.column_stack([ix, iy, iz]) * PASO + PASO / 2
cen_e = np.asarray(ext.vertices).mean(0)
rad = np.linalg.norm(Pv - cen_e, axis=1)
alt = Pv[:, 2] - zc


def hueco_a(altura, tol=0.25):
    """El hueco entre el muñón y la cáscara, a esa altura sobre el margen."""
    sel = np.abs(alt - altura) < tol
    return (rad[sel].min() - R_INT) if sel.sum() > 20 else np.nan


h_margen = hueco_a(0.15)
h_banda = hueco_a(BANCO.banda_cervical_mm * 0.6)
h_lejos = hueco_a(BANCO.banda_cervical_mm + BANCO.rampa_mm + 0.8)

ok(h_margen < PASO,
   "PEGADO AL MARGEN el espacio de cemento es CERO: la corona apoya y tiene tope",
   f"hueco {h_margen*1000:.0f} µm a 0,15 mm del margen")

ok(h_lejos > BANCO.espaciador_mm * 0.7,
   "y lejos del margen está el espaciador completo",
   f"{h_lejos*1000:.0f} µm contra {BANCO.espaciador_mm*1000:.0f} declarados")

ok(h_margen < h_banda < h_lejos or (h_margen <= h_banda <= h_lejos),
   "con RAMPA en el medio: no hay escalón, que una fresa no podría reproducir",
   f"{h_margen*1000:.0f} → {h_banda*1000:.0f} → {h_lejos*1000:.0f} µm")

# CONTRAPRUEBA: sin margen sale uniforme, que es el defecto. Y avisa.
sin_banda = ahuecar(s_ext, prep, BANCO, margen=None)
ix2, iy2, iz2 = np.nonzero(sin_banda.grilla)
Pv2 = sin_banda.origen + np.column_stack([ix2, iy2, iz2]) * PASO + PASO / 2
rad2 = np.linalg.norm(Pv2 - cen_e, axis=1)
alt2 = Pv2[:, 2] - zc
sel2 = np.abs(alt2 - 0.15) < 0.25
h_sin = (rad2[sel2].min() - R_INT) if sel2.sum() > 20 else np.nan
ok(h_sin > h_margen + PASO * 0.5,
   "y la comprobación MIDE algo: sin margen, el cemento SÍ llega hasta la terminación",
   f"sin margen {h_sin*1000:.0f} µm contra {h_margen*1000:.0f} con banda")

ok(sin_banda.procedencia["ahuecado"]["aviso"] is not None
   and con_banda.procedencia["ahuecado"]["aviso"] is None,
   "y avisa cuando trabaja sin margen, en vez de callarse")

try:
    Material("x", 0.08, 0.6, "banco", banda_cervical_mm=0.0).verificar()
    ok(False, "una banda de 0 mm tendría que rechazarse")
except ValueError as e:
    ok("no tendría dónde asentar" in str(e),
       "una banda cervical de 0 se rechaza: es pedir que no haya tope",
       str(e)[:52] + "…")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
