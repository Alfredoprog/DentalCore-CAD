"""Pruebas de Motor/troquel.py — python3 pruebas/troquel.py

El troquel tiene una propiedad que decide todo y que **no se ve en pantalla**: que se pueda
sacar y volver a poner en la MISMA posición. Un troquel que gira en su alojamiento se ve
idéntico a uno bueno, y la corona que se pruebe encima queda rotada respecto de las vecinas.

Se persiguen cuatro formas de arruinarlo:

  · que gire —contorno simétrico de revolución—;
  · que no llegue al fondo, y haya que sacarlo haciendo palanca contra el margen;
  · que el corte pase tan cerca del borde que la pared del alojamiento se rompa;
  · que troquel y alojamiento no sumen el modelo, o sea que algo se cortó dos veces.

Todo sobre bloques y prismas, donde los volúmenes son aritmética.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from solido_corona import Solido  # noqa: E402
from troquel import Troquel, _indexa, cortar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


PASO = 0.2
DIMS = (100, 100, 60)                       # 20 × 20 × 12 mm
ix, iy, iz = np.indices(DIMS)
X, Y, Z = (ix + 0.5) * PASO, (iy + 0.5) * PASO, (iz + 0.5) * PASO
ARRIBA = np.array([0.0, 0.0, 1.0])
CENTRO = np.array([10.0, 10.0, 0.0])
BANCO = "medidas de banco de prueba, NO de una impresora real"

# El «modelo»: un bloque de 16 × 16 × 10 mm.
BLOQUE = (X >= 2) & (X <= 18) & (Y >= 2) & (Y <= 18) & (Z <= 10)
modelo = Solido(grilla=BLOQUE, origen=np.zeros(3), paso=PASO, procedencia={})


def poligono(n, r, achatar=None):
    """Un polígono regular de `n` lados y radio `r`. `achatar` corta una plana en x = -r·f."""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    P = np.column_stack([r * np.cos(t), r * np.sin(t)])
    if achatar is not None:
        P[:, 0] = np.maximum(P[:, 0], -r * achatar)
    return P


T = Troquel(holgura_mm=0.6, fuente=BANCO)

# ══ 1. LO QUE DECIDE TODO: ¿entra de una sola manera? ══════════════════════════════════════
#
# Un contorno de 64 lados es un círculo a todos los efectos: gira. Uno con una plana, no.
redondo = _indexa(poligono(64, 3.0), 15.0)
plano_ = _indexa(poligono(64, 3.0, achatar=0.55), 15.0)
ok(not redondo["indexa"] and plano_["indexa"],
   "un contorno redondo GIRA en su alojamiento; con una plana, no",
   f"redondo coincide {redondo['coincidencia_al_girar']*100:.1f} % al girar 15°, "
   f"con plana {plano_['coincidencia_al_girar']*100:.1f} %")

try:
    cortar(modelo, poligono(64, 3.0), ARRIBA, T, origen_plano=CENTRO)
    ok(False, "un contorno redondo tendría que rechazarse")
except ValueError as e:
    ok("entra girado" in str(e),
       "y se RECHAZA antes de cortar, diciendo qué pasa si no",
       str(e)[:100])


# ══ 2. VOLUMEN Y CONSERVACIÓN ══════════════════════════════════════════════════════════════
P = poligono(48, 3.0, achatar=0.55)
r = cortar(modelo, P, ARRIBA, T, origen_plano=CENTRO)
i = r["info"]

# Área del polígono por la fórmula del zapato, × altura del bloque.
area = 0.5 * abs(sum(P[k, 0] * P[(k + 1) % len(P), 1] - P[(k + 1) % len(P), 0] * P[k, 1]
                     for k in range(len(P))))
v_teorico = area * 10.0
err = abs(i["volumen_troquel_mm3"] - v_teorico) / v_teorico
ok(err <= 0.04, "el troquel es el prisma del contorno por el alto del modelo",
   f"{i['volumen_troquel_mm3']:.1f} mm³ contra {v_teorico:.1f} analítico ({err*100:.1f} %) — "
   f"área del contorno {area:.2f} mm²")

v_modelo = float(BLOQUE.sum()) * PASO ** 3
suma = (i["volumen_troquel_mm3"] + i["volumen_alojamiento_mm3"] + i["volumen_holgura_mm3"])
ok(abs(suma - v_modelo) < 1e-6,
   "troquel + alojamiento + holgura da EXACTAMENTE el modelo",
   f"{suma:.3f} contra {v_modelo:.3f} mm³ — si algo se cortara dos veces, no cerraría")

# Y las tres partes no se solapan: es lo que hace que la suma signifique algo.
solap = int((r["troquel"].grilla & r["alojamiento"].grilla).sum())
ok(solap == 0, "y las dos piezas no comparten un solo vóxel", f"{solap} de solapamiento")


# ══ 3. LA HOLGURA, MEDIDA ══════════════════════════════════════════════════════════════════
from scipy import ndimage  # noqa: E402

d = ndimage.distance_transform_edt(~r["troquel"].grilla, sampling=(PASO,) * 3)
sep = float(d[r["alojamiento"].grilla].min())
ok(abs(sep - T.holgura_mm) <= 1.5 * PASO,
   "la separación entre troquel y alojamiento es la holgura declarada",
   f"{sep:.2f} mm contra {T.holgura_mm:.2f} pedidos")

# CONTRAPRUEBA: con más holgura, más separación. Sin esto, «da la holgura» podría ser una
# función que siempre devuelve el mismo número.
T2 = Troquel(holgura_mm=1.0 - 1e-9, fuente=BANCO)
r2 = cortar(modelo, P, ARRIBA, T2, origen_plano=CENTRO)
d2 = ndimage.distance_transform_edt(~r2["troquel"].grilla, sampling=(PASO,) * 3)
sep2 = float(d2[r2["alojamiento"].grilla].min())
ok(sep2 > sep + 0.2, "y con más holgura declarada, más separación",
   f"{sep2:.2f} mm con 1,00 pedido contra {sep:.2f} con 0,60")


# ══ 4. LLEGA AL FONDO, Y CUANDO NO, LO DICE ════════════════════════════════════════════════
ok(i["llega_al_fondo"],
   "el troquel llega hasta el fondo del modelo: se empuja desde abajo",
   f"sobresale {i['sobresale_del_fondo_mm']} mm del fondo")

# Un modelo con un escalón: la parte de abajo es más chica y el prisma no la alcanza.
ESCALON = BLOQUE & ~((Z < 3) & ~((X >= 8) & (X <= 12) & (Y >= 8) & (Y <= 12)))
m2 = Solido(grilla=ESCALON, origen=np.zeros(3), paso=PASO, procedencia={})
r3 = cortar(m2, poligono(48, 3.0, achatar=0.55), ARRIBA, T,
            origen_plano=np.array([4.5, 10.0, 0.0]))
ok(not r3["info"]["llega_al_fondo"] and not r3["info"]["aprueba"]
   and any("empujar desde abajo" in a for a in r3["info"]["avisos"]),
   "y uno que NO llega al fondo se marca, diciendo por qué importa",
   (r3["info"]["avisos"][0] if r3["info"]["avisos"] else "")[:100])


# ══ 5. EL ALOJAMIENTO NO SE PARTE ═════════════════════════════════════════════════════════
#
# LA PRIMERA VERSIÓN DE ESTA SECCIÓN PROBABA OTRA COSA: que quedara pared de modelo todo
# alrededor. Sobre este bloque daba 0 % de pared faltante y parecía bien; sobre el modelo de
# una arcada REAL dio 44 % y reprobó un corte normal, porque un troquel de arcada llega a las
# caras vestibular y lingual y ahí no hay pared ni tiene que haberla. El requisito no existía.
ok(i["alojamiento_entero"] and i["material_suelto_mm3"] == 0.0,
   "el alojamiento queda en una sola pieza",
   f"{i['piezas_del_alojamiento']} pieza(s), {i['material_suelto_mm3']} mm³ sueltos")

# Un bloque con forma de puente: dos pilares unidos por arriba. Un corte al medio lo parte.
PUENTE = (X >= 2) & (X <= 18) & (Y >= 8) & (Y <= 12) & (Z <= 10)
mp = Solido(grilla=PUENTE, origen=np.zeros(3), paso=PASO, procedencia={})
rp = cortar(mp, poligono(48, 3.0, achatar=0.55), ARRIBA, T, origen_plano=CENTRO)
ok(not rp["info"]["alojamiento_entero"] and not rp["info"]["aprueba"]
   and any("partió el alojamiento" in a for a in rp["info"]["avisos"]),
   "y un corte que cruza de lado a lado lo parte en dos, y se avisa",
   f"{rp['info']['piezas_del_alojamiento']} piezas, "
   f"{rp['info']['fraccion_suelta']*100:.0f} % del material suelto — "
   + (rp["info"]["avisos"][0][:80] if rp["info"]["avisos"] else ""))

# El dato descriptivo, que NO decide: cuánto del contorno apoya contra modelo.
ok(0.0 <= i["contorno_contra_modelo"] <= 1.0,
   "y se informa cuánto del contorno apoya contra material, sin veredicto",
   f"{i['contorno_contra_modelo']*100:.0f} % — en una arcada real es bajo y está bien: "
   f"el troquel se sierra de lado a lado")


# ══ 6. SE NIEGA ════════════════════════════════════════════════════════════════════════════
def falla(fn, texto, msg):
    try:
        fn()
    except ValueError as e:
        ok(texto in str(e).lower(), msg, str(e)[:96])
        return
    ok(False, msg, "NO se negó")


falla(lambda: Troquel(0.6, "").verificar(), "no declara", "troquel sin fuente")
falla(lambda: Troquel(0.0, BANCO).verificar(), "fuera de todo rango", "holgura cero")
falla(lambda: Troquel(2.0, BANCO).verificar(), "fuera de todo rango", "holgura de 2 mm")
falla(lambda: cortar(modelo, P, np.zeros(3), T, origen_plano=CENTRO), "vector de 3 no nulo",
      "sin dirección de extracción")
falla(lambda: cortar(modelo, np.array([[0.0, 0.0], [1.0, 1.0]]), ARRIBA, T,
                     origen_plano=CENTRO), "al menos 3 puntos", "contorno de dos puntos")
falla(lambda: cortar(modelo, P, ARRIBA, Troquel(0.2, BANCO), origen_plano=CENTRO),
      "no cabe en una grilla", "holgura más chica que la grilla")
falla(lambda: cortar(modelo, P, ARRIBA, T, origen_plano=np.array([100.0, 100.0, 0.0])),
      "no toca el modelo", "un contorno que pasa por al lado")

# ══ 7. SOBRE UN MODELO DE ARCADA REAL ══════════════════════════════════════════════════════
#
# Todo lo de arriba corre sobre un bloque. Es donde se descubrió que la comprobación de pared
# estaba mal: sobre el bloque daba 0 % y sobre esto daba 44 % en un corte normal.
CASO = os.path.expanduser("~/Desktop/datasets/figshare_cbct_ios/casos/001/001_ios/"
                          "001_LowerJawScan.stl")
if not os.path.exists(CASO):
    print(f"\nSIN DATOS: no está {CASO} — la prueba sobre arcada real no corre")
else:
    print()
    import trimesh  # noqa: E402

    from reparar_malla import tapar_agujeros  # noqa: E402
    from modelo_imprimible import Base, _borde, construir  # noqa: E402
    from troquel import _marco  # noqa: E402

    mm, _ = tapar_agujeros(trimesh.load(CASO, process=True))
    Vr, Fr = np.asarray(mm.vertices, float), np.asarray(mm.faces)
    aro = Vr[np.unique(_borde(Vr, Fr))]
    cc = aro.mean(0)
    uu = np.linalg.svd(aro - cc)[2][2]
    if (Vr.mean(0) - cc) @ uu < 0:
        uu = -uu
    alto_r = float((Vr @ uu).max() - (Vr @ uu).min())
    # 0,3 y no 0,4: con la holgura de 0,6 mm, a 0,4 la guarda de 1,5 vóxeles queda justo en el
    # límite. Es la misma restricción que ya apareció con el espaciador de cemento, un orden de
    # magnitud más arriba: la grilla del modelo la fija la holgura del troquel.
    mod = construir(Vr, Fr, Base(alto_r + 12.0, 8.0, BANCO), uu, paso_mm=0.3)["solido"]

    # La cúspide más alta: ahí hay un diente, y ahí se corta.
    cusp = Vr[np.argmax(Vr @ uu)]
    t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    Pr = np.column_stack([5.5 * np.cos(t), 5.5 * np.sin(t)])
    Pr[:, 0] = np.maximum(Pr[:, 0], -3.0)          # la plana que lo hace indexar

    rr = cortar(mod, Pr, uu, Troquel(holgura_mm=0.6, fuente=BANCO), origen_plano=cusp)
    ir = rr["info"]
    ok(ir["aprueba"],
       "un troquel sobre una arcada REAL aprueba — y con las comprobaciones viejas no",
       f"troquel {ir['volumen_troquel_mm3']/1000:.2f} cm³ · alojamiento "
       f"{ir['volumen_alojamiento_mm3']/1000:.2f} · llega al fondo {ir['llega_al_fondo']}")

    ok(ir["piezas_del_alojamiento"] > 1 and ir["fraccion_suelta"] < 1e-4,
       "y las «piezas sueltas» del alojamiento son migas de discretización, no un modelo roto",
       f"{ir['piezas_del_alojamiento']-1} fragmentos, {ir['material_suelto_mm3']} mm³ = "
       f"{ir['fraccion_suelta']*100:.4f} % — contra decenas por ciento de un corte que parte "
       f"de verdad. Contar piezas reprobaba esto")

    suma_r = (ir["volumen_troquel_mm3"] + ir["volumen_alojamiento_mm3"]
              + ir["volumen_holgura_mm3"])
    v_mod = float(mod.grilla.sum()) * mod.paso ** 3
    ok(abs(suma_r - v_mod) < 1e-6,
       "y la conservación tambien cierra sobre datos reales",
       f"{suma_r/1000:.3f} contra {v_mod/1000:.3f} cm³")

    ok(ir["contorno_contra_modelo"] < 0.7,
       "el contorno apoya POCO contra material, que es lo normal en una arcada",
       f"{ir['contorno_contra_modelo']*100:.0f} % — se sierra de lado a lado, como con la "
       f"sierra de modelos. Con esto como veredicto, reprobaba")


# ══ 7. CONICIDAD, HOLGURA DINÁMICA Y ZANJA, contra formas de valor conocido ════════════════
from dataclasses import replace  # noqa: E402
print("\n── 7. el eje cónico, la holgura que crece con la profundidad y la zanja bajo el margen ──")
# Un triángulo rectángulo de catetos 8 y 6 (área 24, radio inscripto 2): retirarle d por lado deja el triángulo
# semejante de radio 2 − d, o sea área 24·(1 − d/2)². No es simétrico de giro: indexa.
TRI = np.array([[-4.0, -3.0], [4.0, -3.0], [-4.0, 3.0]])
A0, RIN = 24.0, 2.0
base0 = cortar(modelo, TRI, ARRIBA, T, origen_plano=CENTRO)
v0 = base0["info"]["volumen_troquel_mm3"]
ok(abs(base0["info"]["cuello_mm"] - 10.0) < PASO, "el cuello del bloque es su cara de arriba (10 mm)", f"{base0['info']['cuello_mm']}")
ok(abs(v0 - A0 * 10) / (A0 * 10) < 0.05, f"sin conicidad: el prisma triangular, 240 mm³ calculados", f"{v0:.1f}")
ang, lim = 5.0, 6.0
c5 = cortar(modelo, TRI, ARRIBA, replace(T, conicidad_grados=ang, conicidad_alto_mm=lim), origen_plano=CENTRO)
t = math.tan(math.radians(ang))
esperado = sum(A0 * (1 - t * min(z, lim) / RIN) ** 2 * 0.001 for z in np.arange(0.0005, 10, 0.001))
v5 = c5["info"]["volumen_troquel_mm3"]
ok(abs(v5 - esperado) / esperado < 0.05 and c5["info"]["conserva"],
   f"con 5° por lado en los primeros 6 mm: {esperado:.1f} mm³ calculados (tronco y después recto)", f"{v5:.1f}")
g = c5["troquel"].grilla
sec = lambda zz: int(g[:, :, int(zz / PASO)].sum()) * PASO ** 2  # noqa: E731
ok(abs(sec(9.9) - A0) / A0 < 0.08 and abs(sec(1.0) - A0 * (1 - t * lim / RIN) ** 2) / A0 < 0.08,
   "la sección: entera en el cuello y la del retiro máximo abajo (el alto limitado)", f"{sec(9.9):.1f} / {sec(1.0):.1f}")
ok(v5 < v0, "contraprueba: con conicidad sale menos troquel que sin ella")
falla(lambda: cortar(modelo, TRI, ARRIBA, replace(T, conicidad_grados=10.0), origen_plano=CENTRO),
      "se termina antes de llegar abajo", "una conicidad que se come el troquel antes del fondo se niega y dice qué achicar")

# un «diente» arriba del bloque (cilindro de radio 1,5 entre 10 y 13 mm): la conicidad empieza en el cuello y no lo toca
DIENTE = (np.hypot(X - 8.0, Y - 9.0) <= 1.5) & (Z > 10) & (Z <= 13)
mod_d = Solido(grilla=BLOQUE | DIENTE, origen=np.zeros(3), paso=PASO, procedencia={})
cd = cortar(mod_d, TRI, ARRIBA, replace(T, conicidad_grados=ang, conicidad_alto_mm=lim), origen_plano=CENTRO)
ok(bool((cd["troquel"].grilla[DIENTE]).all()), "la anatomía por encima del cuello queda entera en el troquel")

# HOLGURA DINÁMICA: 0,3 más entre 2 y 6 mm bajo el cuello. El hueco se lee como la distancia máxima del alojamiento
# al troquel, por franja de profundidad
from scipy import ndimage  # noqa: E402
hd = cortar(modelo, TRI, ARRIBA, replace(T, holgura_dinamica_mm=0.3, holgura_dinamica_desde_mm=2.0, holgura_dinamica_hasta_mm=6.0),
            origen_plano=CENTRO)
dd = ndimage.distance_transform_edt(~hd["troquel"].grilla, sampling=(PASO,) * 3)
hueco_en = lambda zz: float(dd[:, :, int(zz / PASO)][BLOQUE[:, :, int(zz / PASO)] & ~hd["troquel"].grilla[:, :, int(zz / PASO)]  # noqa: E731
                                                        & ~hd["alojamiento"].grilla[:, :, int(zz / PASO)]].max())
ok(abs(hueco_en(9.0) - 0.6) <= PASO and abs(hueco_en(6.0) - 0.75) <= PASO and abs(hueco_en(2.0 - 0.1 + 0.0) - 0.9) <= PASO,
   "el hueco: 0,6 arriba, 0,75 a mitad de la rampa y 0,9 abajo (calculados)", f"{hueco_en(9.0):.2f} / {hueco_en(6.0):.2f} / {hueco_en(1.9):.2f}")
ok(hd["info"]["volumen_holgura_mm3"] > base0["info"]["volumen_holgura_mm3"] and hd["info"]["conserva"],
   "contraprueba: con la rampa hay más hueco que sin ella, y las partes siguen sumando el modelo")

# LA ZANJA: un muñón cilíndrico de radio 2 sobre el bloque y el margen en su base (z = 10). Ancho 1 y profundidad 1:
# sale el anillo de 2,1 a 3 mm de radio (a medio vóxel del margen no se toca) y 1 mm de alto, π·(3² − 2,1²)·1 = 14,4 mm³
MUNON = (np.hypot(X - 6.75, Y - 8.375) <= 2.0) & (Z > 10) & (Z <= 13)
mod_m = Solido(grilla=BLOQUE | MUNON, origen=np.zeros(3), paso=PASO, procedencia={})
tt = np.linspace(0, 2 * np.pi, 48, endpoint=False)
MARGEN = np.c_[6.75 + 2.0 * np.cos(tt), 8.375 + 2.0 * np.sin(tt), np.full_like(tt, 10.0)]
# el triángulo agrandado (radio inscripto 3,25) con el muñón en su incentro: el anillo de la zanja cabe entero
TRI2 = TRI * 1.3
sin_z = cortar(mod_m, TRI2 * 1.25, ARRIBA, T, origen_plano=CENTRO)
con_z = cortar(mod_m, TRI2 * 1.25, ARRIBA, T, origen_plano=CENTRO, margen=MARGEN, zanja={"ancho_mm": 1.0, "profundidad_mm": 1.0})
vz = con_z["info"]["zanja"]["volumen_mm3"]
ok(abs(vz - math.pi * (9 - 2.1 ** 2)) / (math.pi * (9 - 2.1 ** 2)) < 0.1 and con_z["info"]["conserva"],
   "la zanja saca el anillo de 1 × 1 mm por fuera del margen: 14,4 mm³ calculados", f"{vz:.1f}")
ok(bool(con_z["troquel"].grilla[MUNON].all()), "y adentro del margen no toca nada: el muñón entero")
alto = MARGEN.copy(); alto[:, 2] = 12.0
z_alto = cortar(mod_m, TRI2 * 1.25, ARRIBA, T, origen_plano=CENTRO, margen=alto, zanja={"ancho_mm": 1.0, "profundidad_mm": 1.0})
ok(z_alto["info"]["zanja"]["volumen_mm3"] == 0 and z_alto["info"]["volumen_troquel_mm3"] == sin_z["info"]["volumen_troquel_mm3"],
   "contraprueba: con el margen 2 mm más arriba, por fuera no hay material a esa altura y no saca nada")
falla(lambda: cortar(mod_m, TRI2 * 1.25, ARRIBA, T, origen_plano=CENTRO, zanja={"ancho_mm": 1.0, "profundidad_mm": 1.0}),
      "sin la línea de margen", "la zanja sin margen se niega")

# ══ 8. VARIOS TROQUELES EN UN MODELO ═══════════════════════════════════════════════════════════
# Dos contornos con plana separados 4,125 mm (el borde redondo del primero en x = −1,5 y la plana del segundo en
# x = 2,625): lejos uno del otro, cortar los dos juntos tiene que dar EXACTAMENTE lo mismo que cortar cada uno solo, y
# el alojamiento ser lo que dejan los dos. Contrapruebas: si se pisan, se niega; si quedan a 0,8 mm con 0,6 de
# holgura, no queda pared entre ellos y se dice.
from troquel import cortar_varios  # noqa: E402


def _con(cx):
    return poligono(64, 2.5, achatar=0.55) + [cx, 0.0]


P1, P2 = _con(-4.0), _con(4.0)
rv = cortar_varios(modelo, [P1, P2], ARRIBA, T, origen_plano=CENTRO)
s1, s2 = cortar(modelo, P1, ARRIBA, T, origen_plano=CENTRO), cortar(modelo, P2, ARRIBA, T, origen_plano=CENTRO)
iguales = (np.array_equal(rv["troqueles"][0].grilla, s1["troquel"].grilla)
           and np.array_equal(rv["troqueles"][1].grilla, s2["troquel"].grilla))
aloj = np.array_equal(rv["alojamiento"].grilla, s1["alojamiento"].grilla & s2["alojamiento"].grilla)
sep = rv["separaciones"][0]["separacion_mm"]
ok(rv["aprueba"] and iguales and aloj, "dos troqueles lejos: cada uno igual que cortado solo, y el alojamiento es el de los dos",
   f"{int(rv['troqueles'][0].grilla.sum())} y {int(rv['troqueles'][1].grilla.sum())} vóxeles")
ok(abs(sep - 4.125) <= 0.25 and rv["separaciones"][0]["pared_mm"] > 2.5,
   "la separación entre los dos se mide (4,125 mm por construcción)", f"{sep:.3f} mm, pared {rv['separaciones'][0]['pared_mm']:.3f}")
try:
    cortar_varios(modelo, [_con(-1.0), _con(1.0)], ARRIBA, T, origen_plano=CENTRO)
    ok(False, "contraprueba: dos contornos que se pisan no se cortan")
except ValueError as e:
    ok("se pisan" in str(e), "contraprueba: dos contornos que se pisan no se cortan", str(e)[:90])
c = (3.875 + 0.8) / 2
rc = cortar_varios(modelo, [_con(-c), _con(c)], ARRIBA, T, origen_plano=CENTRO)
ok(not rc["aprueba"] and any("no queda pared" in a for a in rc["avisos"]) and abs(rc["separaciones"][0]["separacion_mm"] - 0.8) <= 0.25,
   "contraprueba: a 0,8 mm con 0,6 de holgura no queda pared entre los dos, y se dice", rc["avisos"][-1][:90])

# ══ 9. HOLGURA VERTICAL Y REPISA DE ASIENTO ═════════════════════════════════════════════════════
print("\n── 9. la holgura bajo el piso del troquel y la repisa donde asienta ──")
IX, IY = int(8.0 / PASO), int(9.0 / PASO)          # el incentro del triángulo: lejos de todas sus paredes


def hueco_bajo(r, ix=IX, iy=IY, desde=None):
    """En la columna (ix, iy): mm de vacío entre lo más bajo del troquel (o `desde`) y el alojamiento de abajo."""
    tq, al = r["troquel"].grilla[ix, iy], r["alojamiento"].grilla[ix, iy]
    piso = int(np.nonzero(tq)[0].min()) if desde is None else desde
    techo = np.nonzero(al[:piso])[0]
    return (piso - 1 - int(techo.max())) * PASO if len(techo) else None


TB = replace(T, dejar_base_mm=3.0)
v_igual = cortar(modelo, TRI, ARRIBA, TB, origen_plano=CENTRO)
v_mas = cortar(modelo, TRI, ARRIBA, replace(TB, holgura_vertical_mm=1.0), origen_plano=CENTRO)
v_menos = cortar(modelo, TRI, ARRIBA, replace(TB, holgura_vertical_mm=0.3), origen_plano=CENTRO)
hs = [hueco_bajo(x) for x in (v_igual, v_mas, v_menos)]
ok(abs(hs[0] - 0.6) <= PASO and abs(hs[1] - 1.0) <= PASO and abs(hs[2] - 0.3) <= PASO
   and all(x["info"]["conserva"] for x in (v_igual, v_mas, v_menos)),
   "bajo el piso: 0,6 con la misma que la horizontal, 1,0 y 0,3 cuando se declara otra (y las partes suman el modelo)",
   " / ".join(f"{h:.2f}" for h in hs))
dlat = lambda r: float(ndimage.distance_transform_edt(~r["troquel"].grilla, sampling=(PASO,) * 3)[:, :, int(7.0 / PASO)][  # noqa: E731
    BLOQUE[:, :, int(7.0 / PASO)] & ~r["troquel"].grilla[:, :, int(7.0 / PASO)] & ~r["alojamiento"].grilla[:, :, int(7.0 / PASO)]].max())
ok(abs(dlat(v_mas) - 0.6) <= PASO and abs(dlat(v_menos) - 0.6) <= PASO,
   "y la de los costados sigue siendo la horizontal", f"{dlat(v_mas):.2f} / {dlat(v_menos):.2f}")
falla(lambda: cortar(modelo, TRI, ARRIBA, replace(T, holgura_vertical_mm=1.0), origen_plano=CENTRO),
      "no hay piso", "contraprueba: holgura vertical con el troquel pasante (sin base) se niega")

# LA REPISA: 1,0 mm a 4 mm bajo el cuello (cuello = 10). Arriba la sección es el triángulo entero (24 mm²) y abajo el
# semejante de radio 2 − 1: 24·0,5² = 6 → el hombro mide 18 mm². Debajo del hombro, a la holgura, está el escalón.
TR = replace(T, repisa_ancho_mm=1.0, repisa_bajo_cuello_mm=4.0)
rp = cortar(modelo, TRI, ARRIBA, TR, origen_plano=CENTRO)
area = rp["info"]["repisa"]["hombro_mm2"]
ok(abs(area - 18.0) / 18.0 < 0.1 and rp["info"]["conserva"] and abs(rp["info"]["repisa"]["altura_mm"] - 6.0) <= PASO,
   "la repisa: el hombro mide 18 mm² calculados, a 6 mm (4 bajo el cuello)", f"{area} mm² a {rp['info']['repisa']['altura_mm']}")
g_ = rp["troquel"].grilla
_sec = g_.sum(axis=(0, 1)).astype(int)
k6 = int(np.argmax(_sec[1:] - _sec[:-1])) + 1           # la primera capa entera, arriba del escalón
anillo = np.argwhere(g_[:, :, k6] & ~g_[:, :, k6 - 1])
gaps = [hueco_bajo(rp, i, j, desde=k6) for i, j in anillo]
gaps_ok = [x for x in gaps if x is not None]
# el asiento es la repisa menos la holgura: las columnas del hombro que quedan a más de 0,6 del troquel de abajo
# (en el plano) tienen alojamiento debajo; las de adentro, hueco
_lejos = ndimage.distance_transform_edt(~g_[:, :, k6 - 1], sampling=(PASO, PASO))[tuple(anillo.T)] > 0.6
_con = np.array([x is not None for x in gaps])
ok(abs(int(_con.sum()) - int(_lejos.sum())) <= 0.1 * int(_lejos.sum()) and abs(float(np.median(gaps_ok)) - 0.6) <= PASO
   and abs(rp["info"]["repisa"]["asiento_mm"] - 0.4) < 1e-9,
   "debajo del hombro hay escalón a la holgura justo donde la repisa pasa la holgura (asiento 1,0 − 0,6 = 0,4)",
   f"{int(_con.sum())} columnas con apoyo vs {int(_lejos.sum())} calculadas · hueco mediano {np.median(gaps_ok):.2f} mm")
falla(lambda: cortar(modelo, TRI, ARRIBA, replace(T, repisa_ancho_mm=0.6, repisa_bajo_cuello_mm=4.0), origen_plano=CENTRO),
      "no deja asiento", "contraprueba: una repisa igual a la holgura no deja escalón y se niega")
ok(not (base0["troquel"].grilla[:, :, k6 - 3][tuple(anillo.T)] == False).any(),  # noqa: E712
   "contraprueba: sin repisa, esas mismas columnas son troquel hasta abajo (no hay dónde apoyar)")
falla(lambda: cortar(modelo, TRI, ARRIBA, replace(T, repisa_ancho_mm=1.0), origen_plano=CENTRO),
      "por debajo del cuello", "una repisa sin decir a qué profundidad se niega")
falla(lambda: cortar(modelo, TRI, ARRIBA, replace(T, repisa_ancho_mm=1.8, repisa_bajo_cuello_mm=2.0), origen_plano=CENTRO),
      "angostar la repisa", "una repisa que se come el eje se niega y dice qué achicar")
# con base, holgura vertical mayor y repisa: asienta en el hombro (0,6) y no en el piso (1,0)
rv = cortar(modelo, TRI, ARRIBA, replace(TR, dejar_base_mm=3.0, holgura_vertical_mm=1.0), origen_plano=CENTRO)
ok(abs(hueco_bajo(rv) - 1.0) <= PASO and rv["info"]["repisa"]["hombro_mm2"] > 10,
   "con base, repisa y 1,0 abajo: el piso queda suelto y apoya el hombro", f"piso {hueco_bajo(rv):.2f}")
# los pines cruzan la holgura vertical: el troquel con su pin sigue de una pieza
from pines import Pin, colocar as poner_pines  # noqa: E402
tv = cortar(modelo, TRI2 * 1.25, ARRIBA, replace(TB, holgura_vertical_mm=1.0), origen_plano=CENTRO)
pp = poner_pines(tv["troquel"], tv["alojamiento"], ARRIBA, Pin(diametro_mm=1.6, holgura_mm=0.35, fuente=BANCO), 3.0)
ok(pp["info"]["troquel_en_una_pieza"], "con holgura vertical de 1,0 el pin cruza el hueco y el troquel queda de una pieza",
   f"{pp['info']['volumen_pines_mm3']} mm³ de pines")

# ══ 10. LAS BARRAS DE FRICCIÓN ══════════════════════════════════════════════════════════════════
print("\n── 10. las barras de fricción del alojamiento ──")
# El triángulo de catetos 8 y 6 (perímetro 24) con 3 barras de 1 mm: centros a 4, 12 y 20 mm del primer vértice, todas
# sobre lados rectos (los vértices caen en 8 y 18). Entre 2 y 8 mm bajo el cuello el hueco baja de la holgura a 0,2: cada
# barra es una lámina de 1 × 6 mm (el redondeo a la grilla mueve el espesor, no el área)
FR = dict(friccion_barras=3, friccion_ancho_mm=1.0, friccion_holgura_mm=0.2, friccion_desde_mm=2.0, friccion_hasta_mm=8.0)
sin_b = cortar(modelo, TRI, ARRIBA, T, origen_plano=CENTRO)
con_b = cortar(modelo, TRI, ARRIBA, replace(T, **FR), origen_plano=CENTRO)
fi = con_b["info"]["friccion"]
ok(fi and fi["barras_con_material"] == 3 and abs(fi["perimetro_mm"] - 24.0) < 0.05,
   "3 barras sobre el perímetro de 24 mm: las tres con material", f"{fi}")
ok(abs((sin_b["info"]["volumen_holgura_mm3"] - con_b["info"]["volumen_holgura_mm3"]) - fi["volumen_mm3"]) < 1e-6
   and con_b["info"]["volumen_troquel_mm3"] == sin_b["info"]["volumen_troquel_mm3"] and con_b["info"]["conserva"],
   "lo que ganan las barras sale del hueco, exacto; el troquel no cambia y las partes suman el modelo")
ok(fi["distancia_min_al_troquel_mm"] > 0.2 and fi["distancia_min_al_troquel_mm"] <= 0.2 + PASO + 1e-9,
   "en las barras el alojamiento queda a 0,2 del troquel (lo pedido, al vóxel)", f"{fi['distancia_min_al_troquel_mm']}")
# contraprueba: lejos de las barras (el lado de 8 mm, x = 0 queda en la barra; en x = −2,5 no) el hueco sigue en 0,6
dS = ndimage.distance_transform_edt(~con_b["troquel"].grilla, sampling=(PASO,) * 3)
ix_l, iy_l, iz_l = int((10 - 2.5) / PASO), int((10 - 3.0 - 0.5) / PASO), int(5.0 / PASO)
col_al = con_b["alojamiento"].grilla[ix_l, :int((10 - 3.0) / PASO), iz_l]
col_bar = con_b["alojamiento"].grilla[int(10.0 / PASO), :int((10 - 3.0) / PASO), iz_l]
hueco_lejos = (int((10 - 3.0) / PASO) - 1 - int(np.nonzero(col_al)[0].max())) * PASO
hueco_barra = (int((10 - 3.0) / PASO) - 1 - int(np.nonzero(col_bar)[0].max())) * PASO
ok(hueco_barra < hueco_lejos and abs(hueco_lejos - 0.6) <= PASO,
   "contraprueba: lejos de las barras el hueco sigue en la holgura (0,6) y en la barra es menor",
   f"lejos {hueco_lejos:.2f} · en la barra {hueco_barra:.2f} mm")
# el volumen: el área de las láminas (3 · 1 · 6 mm²) por el espesor que quedó EN LA GRILLA (el hueco lejos menos el de la
# barra, medidos arriba: la cara del triángulo cae entre vóxeles y el hueco real es 0,4, no 0,6)
esp_b = hueco_lejos - hueco_barra
ok(esp_b > 0 and abs(fi["volumen_mm3"] - 18.0 * esp_b) / (18.0 * esp_b) < 0.25,
   f"y el volumen es 3 · 1 · 6 mm² por ese espesor ({18.0 * esp_b:.1f} mm³, ±25 %: la hipotenusa va escalonada)",
   f"{fi['volumen_mm3']} mm³")
falla(lambda: cortar(modelo, TRI, ARRIBA, replace(T, **{**FR, "friccion_holgura_mm": 0.6}), origen_plano=CENTRO),
      "no tocan nada", "barras con el mismo hueco que la holgura se niegan")
falla(lambda: cortar(modelo, TRI, ARRIBA, replace(T, **{**FR, "friccion_barras": 1}), origen_plano=CENTRO),
      "fuera de rango", "una sola barra se niega (empuja el troquel contra la pared de enfrente)")

print()
print(f"{'TODO EN VERDE' if not fallos else str(fallos) + ' FALLAS'}")
sys.exit(1 if fallos else 0)
