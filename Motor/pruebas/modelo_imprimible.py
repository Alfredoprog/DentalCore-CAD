"""Pruebas de Motor/modelo_imprimible.py — python3 pruebas/modelo_imprimible.py

Acá se convierte una cáscara abierta en un sólido, y las dos formas de arruinarlo no se ven:

  · **rellenar por columnas** en vez de extruir el borde: el modelo pierde todo lo que quede
    bajo un voladizo ―las caras linguales y vestibulares― y desde arriba se ve perfecto;
  · **ahuecar sin drenaje**: el modelo sale de la impresora con resina adentro, que después
    se filtra y lo deforma. En pantalla es idéntico a uno bueno.

Las dos se persiguen con números: el volumen se compara contra la integral de revolución de
la forma, que se sabe exacta.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modelo_imprimible import Base, _borde, construir  # noqa: E402
from solido_corona import a_malla  # noqa: E402
from validar_malla import validar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


BANCO = "medidas de banco de prueba, NO de una impresora real"

# ══ LA FORMA: un cuerpo de revolución CON CINTURA, o sea con voladizo ══════════════════════
#
# r(z) = 2,0 + 0,8·sen(pi·z/4) sobre z de 0 a 4: sube de 2,0 a 2,8 y vuelve a 2,0. Visto desde
# arriba, lo que está debajo de la panza queda tapado. Es la forma mínima que distingue
# extruir el BORDE de rellenar columnas — y es la que tiene un diente sobre la encía.
ALTO = 4.0
NZ, NT = 60, 72


def radio(z):
    return 2.0 + 0.8 * np.sin(np.pi * z / ALTO)


zs = np.linspace(0.0, ALTO, NZ)
ts = np.linspace(0, 2 * np.pi, NT, endpoint=False)
V = np.array([[radio(z) * np.cos(t), radio(z) * np.sin(t), z] for z in zs for t in ts])
F = []
for i in range(NZ - 1):
    for j in range(NT):
        a, b = i * NT + j, i * NT + (j + 1) % NT
        c, d = a + NT, b + NT
        F += [[a, b, c], [b, d, c]]
# Tapa de arriba, para que el ÚNICO borde abierto sea el aro de abajo.
cima = len(V)
V = np.vstack([V, [0, 0, ALTO]])
for j in range(NT):
    F.append([(NZ - 1) * NT + j, cima, (NZ - 1) * NT + (j + 1) % NT])
V, F = np.asarray(V, float), np.asarray(F)

ok(len(_borde(V, F)) == NT, "la forma de banco tiene UN borde abierto, el aro de abajo",
   f"{len(_borde(V, F))} aristas de borde, {NT} esperadas")

# ══ 1. VOLUMEN CONTRA LA INTEGRAL DE REVOLUCIÓN ════════════════════════════════════════════
H_BASE = 3.0
PASO = 0.1
b = Base(altura_total_mm=ALTO + H_BASE, altura_minima_base_mm=2.0, fuente=BANCO)
r = construir(V, F, b, np.array([0.0, 0.0, 1.0]), paso_mm=PASO)

zz = np.linspace(0, ALTO, 20001)
v_cuerpo = float(np.trapezoid(np.pi * radio(zz) ** 2, zz))
v_base = math.pi * radio(0.0) ** 2 * H_BASE
v_teorico = v_cuerpo + v_base
v_medido = r["info"]["volumen_macizo_mm3"]
err = abs(v_medido - v_teorico) / v_teorico

# EL VOLUMEN SALE ALTO, Y HAY QUE MOSTRAR POR QUÉ. La cáscara rasterizada agrega medio vóxel
# hacia afuera en toda la superficie: sobre esta forma chica ―unos 108 mm² de superficie para
# 118 mm³― eso solo ya son ~5 %. Afirmar "el volumen da" con una tolerancia holgada seria
# tapar la pregunta de si el error es discretizacion o un defecto.
#
# Se corre a la MITAD del paso y se comprueba que el error BAJE en proporcion. Un defecto no
# se achica al afinar la grilla; la discretizacion si.
r2 = construir(V, F, b, np.array([0.0, 0.0, 1.0]), paso_mm=PASO / 2)
err2 = abs(r2["info"]["volumen_macizo_mm3"] - v_teorico) / v_teorico
ok(err <= 0.08 and err2 <= err * 0.7,
   "el volumen da la integral de revolución más el cilindro de la base",
   f"{v_medido:.1f} mm³ contra {v_teorico:.1f} analítico — a {PASO} mm sobra "
   f"{err*100:.1f} %, a {PASO/2} sobra {err2*100:.1f} %: el error se achica con la grilla, "
   f"o sea que es discretización y no un defecto")

ok(abs(r["info"]["altura_base_mm"] - H_BASE) < 1e-6
   and abs(r["info"]["altura_total_mm"] - (ALTO + H_BASE)) < 1e-6,
   "la altura total se respeta y la base es el resto",
   f"total {r['info']['altura_total_mm']:.1f} = escaneo "
   f"{r['info']['alto_escaneo_mm']:.2f} + base {r['info']['altura_base_mm']:.2f}")

# ══ 2. LO QUE JUSTIFICA EXTRUIR EL BORDE: la cintura sobrevive ═════════════════════════════
#
# El relleno por columnas ―desde el plano hasta la superficie más alta de cada (x,y)― se
# calcula acá para comparar. Da la silueta convexa: pierde la cintura.
s = r["macizo"]
gx, gy, gz = [s.origen[k] + np.arange(s.grilla.shape[k]) * s.paso + s.paso / 2 for k in range(3)]
columnas = np.zeros_like(s.grilla)
tope = np.where(s.grilla.any(2), s.grilla.shape[2] - 1 - s.grilla[:, :, ::-1].argmax(2), -1)
for k in range(s.grilla.shape[2]):
    columnas[:, :, k] = (tope >= k) & (tope >= 0)
v_columnas = float(columnas.sum()) * s.paso ** 3
ok(v_columnas > v_medido * 1.08,
   "rellenar por columnas INFLA el modelo: se come la cintura",
   f"{v_columnas:.1f} mm³ contra {v_medido:.1f} del borde extruido y {v_teorico:.1f} "
   f"analítico → +{100*(v_columnas/v_teorico-1):.0f} % sobre la forma real")

# Dónde: al radio de la cintura, a media altura del cuerpo.
k = int(np.argmin(np.abs(gz - (0.15 * ALTO))))
area_real = float(s.grilla[:, :, k].sum()) * s.paso ** 2
area_col = float(columnas[:, :, k].sum()) * s.paso ** 2
ok(area_col > area_real * 1.1,
   f"y se nota en el corte: a z={gz[k]:.1f} el radio real es {radio(gz[k]):.2f} mm",
   f"área real {area_real:.1f} mm² (teórica {math.pi*radio(gz[k])**2:.1f}) contra "
   f"{area_col:.1f} por columnas")

# ══ 3. ES ESTANCO, que es lo único que un laminador pide ═══════════════════════════════════
Vm, Fm = a_malla(s)
j = validar(Vm, Fm, medir_espesor=False)
ok(j.aristas_borde == 0 and j.aristas_no_manifold == 0,
   "el modelo macizo sale estanco y manifold: el laminador lo puede leer",
   f"{len(Fm):,} caras · borde {j.aristas_borde} · no-manifold {j.aristas_no_manifold}")

# Y el fondo es PLANO: la capa de abajo es un disco lleno del radio del aro.
capa = s.grilla[:, :, int(np.argmin(np.abs(gz - (gz[s.grilla.any((0, 1))].min()))))]
area_fondo = float(capa.sum()) * s.paso ** 2
ok(abs(area_fondo - math.pi * radio(0.0) ** 2) / (math.pi * radio(0.0) ** 2) <= 0.06,
   "y el fondo es plano y lleno: el modelo se para",
   f"{area_fondo:.1f} mm² contra pi·r² = {math.pi*radio(0.0)**2:.1f}")

# ══ 4. HUECO Y DRENADO ═════════════════════════════════════════════════════════════════════
PARED = 1.0
bh = Base(altura_total_mm=ALTO + H_BASE, altura_minima_base_mm=2.0, fuente=BANCO,
          hueco=True, espesor_pared_mm=PARED, drenaje_mm=2.0)
rh = construir(V, F, bh, np.array([0.0, 0.0, 1.0]), paso_mm=PASO)
i = rh["info"]
ok(i["ahorro_pct"] > 25,
   "ahuecar ahorra material de verdad",
   f"{i['volumen_macizo_mm3']:.0f} → {i['volumen_hueco_mm3']:.0f} mm³, "
   f"{i['ahorro_pct']:.0f} % menos · {i['drenajes_perforados']} drenaje(s) en "
   f"{i['bolsas_de_cavidad']} bolsa(s)")

# LA CONTRAPRUEBA QUE IMPORTA: sin los drenajes, ese aire QUEDA ENCERRADO.
from scipy import ndimage  # noqa: E402
d = ndimage.distance_transform_edt(s.grilla, sampling=(s.paso,) * 3)
cavidad = s.grilla & (d > PARED)
sin_drenar = s.grilla & ~cavidad
aire = ~sin_drenar
et, _ = ndimage.label(aire)
atrapado = int((aire & (et != et[0, 0, 0])).sum()) * s.paso ** 3
ok(atrapado > 1.0,
   "y sin drenajes ese hueco atrapa resina — por eso la comprobación no es cosmética",
   f"{atrapado:.1f} mm³ de cavidad sin salida al exterior")

# La pared que quedó mide lo que se pidió.
from validar_malla import espesor_local  # noqa: E402
e = espesor_local(rh["solido"].grilla, (PASO,) * 3, paso_mm=PASO / 2)
v = e[rh["solido"].grilla]
# El espesor local es el DIÁMETRO de la esfera inscrita, y en una pared de espesor t la mayor
# esfera que entra tiene diámetro t. La primera versión de esta prueba esperaba 2·t, y estaba
# mal la prueba, no el módulo: `cavidad = d > pared` deja exactamente `pared` de material
# medido desde la cara externa.
ok(abs(float(np.median(v)) - PARED) <= 3 * PASO,
   "y la pared mide lo declarado",
   f"mediana {np.median(v):.2f} mm contra {PARED:.2f} pedidos")


# ══ 5. SE NIEGA ════════════════════════════════════════════════════════════════════════════
def falla(fn, texto, msg):
    try:
        fn()
    except ValueError as e:
        ok(texto in str(e).lower(), msg, str(e)[:96])
        return
    ok(False, msg, "NO se negó")


ARRIBA = np.array([0.0, 0.0, 1.0])
falla(lambda: Base(7.0, 2.0, "").verificar(ALTO), "no declara", "base sin fuente")
falla(lambda: Base(3.0, 2.0, BANCO).verificar(ALTO), "es imposible",
      "altura total menor que el propio escaneo")
falla(lambda: Base(4.5, 2.0, BANCO).verificar(ALTO), "el mínimo existe por algo",
      "base más fina que el mínimo declarado")
falla(lambda: Base(7.0, 2.0, BANCO, hueco=True, espesor_pared_mm=3.5).verificar(ALTO),
      "no cabe en una base", "pared que no deja fondo")
falla(lambda: Base(7.0, 2.0, BANCO, hueco=True, espesor_pared_mm=1.0,
                   drenaje_mm=0.2).verificar(ALTO),
      "drenajes de diámetro razonable", "drenaje inservible")

# UN DRENAJE MÁS CHICO QUE LA GRILLA. Se descubrió midiendo: con 0,02 mm sobre una grilla de
# 0,1 el canal IGUAL perfora, porque el eje pasa por centros de vóxel y marca al menos una
# columna. No queda resina atrapada —el agujero sale más grande, no más chico— pero el número
# declarado no es el que se fabrica, y eso no se deja pasar.
from modelo_imprimible import _ahuecar, _altura, _ejes  # noqa: E402

ejes = _ejes(s.origen, s.grilla.shape, s.paso)
alt = _altura(ejes, np.array([0.0, 0.0, 1.0]))
falla(lambda: _ahuecar(s.grilla.copy(), ejes, alt, float(alt.min()),
                       np.array([0.0, 0.0, 1.0]),
                       Base(ALTO + H_BASE, 2.0, BANCO, hueco=True, espesor_pared_mm=PARED,
                            drenaje_mm=0.02), PASO),
      "no se puede representar", "un drenaje más chico que la grilla se rechaza")

# Una malla YA CERRADA no es un escaneo: no hay borde que extruir.
import trimesh  # noqa: E402
esf = trimesh.creation.icosphere(subdivisions=2, radius=3.0)
falla(lambda: construir(np.asarray(esf.vertices), np.asarray(esf.faces),
                        Base(9.0, 2.0, BANCO), ARRIBA, paso_mm=0.3),
      "no tiene borde abierto", "una malla cerrada no es un escaneo")

falla(lambda: construir(V, F, Base(ALTO + H_BASE, 2.0, BANCO), np.zeros(3), paso_mm=PASO),
      "vector de 3 no nulo", "sin dirección de construcción")

falla(lambda: construir(V, F, Base(ALTO + H_BASE, 2.0, BANCO), ARRIBA, paso_mm=0.01),
      "millones de vóxeles", "una grilla que no entra en memoria")

# ══ 5b. UN AGUJERO GRANDE, TAPADO SÓLO SI SE PIDE (`tapar_agujeros(grandes=True)`, por orejas) ════════════════
#
# Una hoja plana de 40 × 40 mm (grilla de 0,2) con una RANURA en arco: 2 mm de ancho sobre un cuarto de circunferencia
# de radio 15 → un lazo de ~ 450 vértices, más que los 200 del abanico. Es la forma del agujero del 013 superior: una
# tira larga y curva. Lo que se sabe exacto: el parche tiene que quedar EN el plano (z = 0) y su área tiene que ser
# la de los triángulos que se sacaron. Contraprueba: el abanico desde el centroide ―que en un arco cae afuera de la
# ranura― tiende tela sobre la hoja y el área le sale de más.
import trimesh  # noqa: E402

from reparar_malla import _lazos_de_borde, tapar_agujeros  # noqa: E402

n_ = 201
xs = np.linspace(-20, 20, n_)
XX, YY = np.meshgrid(xs, xs, indexing="ij")
Vh = np.c_[XX.ravel(), YY.ravel(), np.zeros(n_ * n_)]
ii = np.arange(n_ - 1)
a0 = (ii[:, None] * n_ + ii[None, :]).ravel()
Fh = np.r_[np.c_[a0, a0 + n_, a0 + 1], np.c_[a0 + 1, a0 + n_, a0 + n_ + 1]]
cen = Vh[Fh].mean(1)
rr, th = np.hypot(cen[:, 0] + 5, cen[:, 1] + 5), np.arctan2(cen[:, 1] + 5, cen[:, 0] + 5)
fuera = (np.abs(rr - 15) < 1.0) & (th > 0.05) & (th < math.pi / 2 - 0.05)
area_tri = lambda V_, F_: 0.5 * np.linalg.norm(np.cross(V_[F_[:, 1]] - V_[F_[:, 0]], V_[F_[:, 2]] - V_[F_[:, 0]]), axis=1)
hueco_mm2 = float(area_tri(Vh, Fh[fuera]).sum())
hoja = trimesh.Trimesh(Vh, Fh[~fuera], process=False)
lz = sorted(len(x) for x in _lazos_de_borde(np.asarray(hoja.faces), len(Vh)))
ok(len(lz) == 2 and lz[0] > 200, "la hoja tiene el borde de afuera y la ranura, de más de 200 vértices", str(lz))

_, q0 = tapar_agujeros(hoja)
ok(q0["lazos_despues"] == 2 and q0["agujeros_grandes"] == [],
   "contraprueba: sin pedirlo, la ranura grande NO se tapa", f"{q0['lazos_antes']} → {q0['lazos_despues']}")
tap, q1 = tapar_agujeros(hoja, grandes=True)
g1 = q1["agujeros_grandes"][0] if q1["agujeros_grandes"] else {}
nuevas = np.asarray(tap.faces)[len(hoja.faces):]
ok(q1["lazos_despues"] == 1 and len(q1["agujeros_grandes"]) == 1,
   "pidiéndolo, queda un solo lazo: el de afuera", f"{q1['lazos_antes']} → {q1['lazos_despues']}")
ok(float(np.abs(np.asarray(tap.vertices)[nuevas.ravel(), 2]).max()) == 0.0 and abs(g1.get("area_mm2", 0) - hueco_mm2) < 0.01,
   "el parche queda en el plano y su área es la que se sacó", f"{g1.get('area_mm2')} contra {hueco_mm2:.2f} mm²")
ok(g1.get("arista_max_mm", 99) < 2.0 + 0.3, "el parche cose la ranura de lado a lado: ninguna arista nueva más larga que el ancho de la ranura",
   f"{g1.get('arista_max_mm')} mm (ancho 2 mm, grilla 0,2)")
Lr = min(_lazos_de_borde(np.asarray(hoja.faces), len(Vh)), key=len)
cR = Vh[Lr].mean(0)
abanico = 0.5 * np.linalg.norm(np.cross(Vh[Lr] - cR, Vh[np.roll(Lr, -1)] - cR), axis=1).sum()
ok(abanico > 1.5 * hueco_mm2, "contraprueba: el abanico desde el centroide tiende tela fuera de la ranura (área de más)",
   f"abanico {abanico:.1f} mm² contra {hueco_mm2:.1f}")

# ══ 6. CONTRA UN ESCANEO DE VERDAD ═════════════════════════════════════════════════════════
#
# Todo lo de arriba corre sobre una forma que yo mismo construí, con UN borde limpio y sin
# agujeros. Un escaneo real no se parece: el de acá abajo trae **15 lazos de borde**. Sin esta
# sección el módulo pasaría todas sus pruebas y fallaría con el primer caso.
CASO = os.path.expanduser("~/Desktop/datasets/figshare_cbct_ios/casos/001/001_ios/"
                          "001_LowerJawScan.stl")
if not os.path.exists(CASO):
    print(f"\nSIN DATOS: no está {CASO} — la prueba contra escaneo real no corre")
else:
    print()
    from reparar_malla import tapar_agujeros  # noqa: E402

    crudo = trimesh.load(CASO, process=True)
    Vc, Fc = np.asarray(crudo.vertices, float), np.asarray(crudo.faces)
    ARRIBA_R = np.array([0.0, 0.0, 1.0])
    falla(lambda: construir(Vc, Fc, Base(60.0, 8.0, BANCO), ARRIBA_R, paso_mm=0.4),
          "lazos de borde", "un escaneo CRUDO se rechaza: tiene agujeros, no un aro")

    rep, quien = tapar_agujeros(crudo)
    Vr, Fr = np.asarray(rep.vertices, float), np.asarray(rep.faces)
    ok(quien["lazos_despues"] == 1,
       "tapando los agujeros queda UN solo aro, que es el borde del escaneo",
       f"{quien['lazos_antes']} lazos → {quien['lazos_despues']}, "
       f"{quien['agujeros_tapados']} agujeros tapados")

    # La dirección sale del plano del aro, orientado hacia el cuerpo del escaneo.
    aro = Vr[np.unique(_borde(Vr, Fr))]
    cc = aro.mean(0)
    uu = np.linalg.svd(aro - cc)[2][2]
    if (Vr.mean(0) - cc) @ uu < 0:
        uu = -uu
    alto_r = float((Vr @ uu).max() - (Vr @ uu).min())

    br = Base(alto_r + 12.0, 8.0, BANCO)
    ra = construir(Vr, Fr, br, uu, paso_mm=0.4)
    rb = construir(Vr, Fr, br, uu, paso_mm=0.3)
    va = ra["info"]["volumen_macizo_mm3"] / 1000
    vb = rb["info"]["volumen_macizo_mm3"] / 1000
    ok(20 < vb < 80 and abs(va - vb) / vb < 0.08,
       "el modelo de una arcada real da un volumen de arcada, y converge",
       f"{va:.1f} cm³ a 0,4 mm y {vb:.1f} a 0,3 — {100*abs(va-vb)/vb:.1f} % de diferencia")

    Vm, Fm = a_malla(rb["solido"])
    jr = validar(Vm, Fm, medir_espesor=False)
    ok(jr.aristas_borde == 0 and jr.aristas_no_manifold == 0,
       "y sale estanco sobre datos reales, que es donde importa",
       f"{len(Fm):,} caras · borde {jr.aristas_borde} · no-manifold {jr.aristas_no_manifold}")

    rh = construir(Vr, Fr, Base(alto_r + 12.0, 8.0, BANCO, hueco=True, espesor_pared_mm=2.5,
                                drenaje_mm=4.0), uu, paso_mm=0.3)
    ih = rh["info"]
    ok(ih["ahorro_pct"] > 30 and ih["drenajes_perforados"] == ih["bolsas_de_cavidad"],
       "y hueco ahorra material con UN DRENAJE POR BOLSA, que es el punto",
       f"{ih['volumen_macizo_mm3']/1000:.1f} → {ih['volumen_hueco_mm3']/1000:.1f} cm³ "
       f"({ih['ahorro_pct']:.0f} % menos) · {ih['drenajes_perforados']} drenajes en "
       f"{ih['bolsas_de_cavidad']} bolsas — con uno solo, las otras quedaban con resina")

# ══ PIEZAS UNIDAS AL MODELO (el encerado para la llave) ═══════════════════════════════════
# Una esfera r = 1,5 con el centro en la tapa plana de arriba (z = 4, donde el radio de la forma es 2,0): la mitad de
# abajo queda adentro del modelo y se suma la de arriba, 2/3·π·1,5³ = 7,07 mm³. La cáscara rasterizada agrega medio vóxel
# hacia afuera (como en la sección 1): se corre a la mitad del paso y el error tiene que bajar.
import trimesh  # noqa: E402
esf = trimesh.creation.icosphere(subdivisions=4, radius=1.5)
v_media = 2 / 3 * math.pi * 1.5 ** 3
sumas = []
for paso_ in (PASO, PASO / 2):
    ra = construir(V, F, b, np.array([0.0, 0.0, 1.0]), paso_mm=paso_,
                   agregados={11: (np.asarray(esf.vertices) + [0, 0, ALTO], np.asarray(esf.faces))})
    sumas.append(ra["info"]["agregados_mm3"]["11"])
    if paso_ == PASO:
        ra1 = ra
e1, e2 = (abs(x - v_media) / v_media for x in sumas)
ok(e1 <= 0.15 and e2 < e1, "una pieza unida suma lo que asoma fuera del modelo (media esfera, 7,07 mm³)",
   f"{sumas[0]} mm³ a {PASO} mm ({e1 * 100:.1f} %), {sumas[1]} a {PASO / 2} ({e2 * 100:.1f} %): baja con la grilla")
Vm, Fm = a_malla(ra1["solido"])
j = validar(Vm, Fm, medir_espesor=False)
ok(j.aristas_borde == 0 and j.aristas_no_manifold == 0 and j.componentes == 1
   and abs(ra1["info"]["altura_final_mm"] - (H_BASE + ALTO + 1.5)) <= 2 * PASO,
   "el modelo con la pieza sale estanco, de una pieza y llega a la punta de la esfera (base + 4 + 1,5)",
   f"{j.aristas_borde} bordes, {j.componentes} componentes, alto {ra1['info']['altura_final_mm']}")
rd = construir(V, F, b, np.array([0.0, 0.0, 1.0]), paso_mm=PASO,
               agregados={11: (np.asarray(esf.vertices) + [0, 0, 2.0], np.asarray(esf.faces))})
ok(rd["info"]["agregados_mm3"]["11"] == 0 and abs(rd["info"]["volumen_macizo_mm3"] - r["info"]["volumen_macizo_mm3"]) < 1e-9,
   "contraprueba: una pieza entera adentro del modelo no suma nada", str(rd["info"]["agregados_mm3"]))
media = esf.submesh([np.nonzero(esf.triangles_center[:, 2] > 0)[0]], append=True)
falla(lambda: construir(V, F, b, np.array([0.0, 0.0, 1.0]), paso_mm=PASO,
                        agregados={11: (np.asarray(media.vertices) + [0, 0, ALTO], np.asarray(media.faces))}),
      "no encierra volumen", "una pieza abierta (media esfera sin tapa) no se une: dejaría una cáscara")

print()
print(f"{'TODO EN VERDE' if not fallos else str(fallos) + ' FALLAS'}")
sys.exit(1 if fallos else 0)
