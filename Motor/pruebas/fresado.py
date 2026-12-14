"""Pruebas de Motor/fresado.py — python3 pruebas/fresado.py

Esta validación contesta «¿se puede fabricar?», y una validación de fabricabilidad tiene un
modo de fallar que es peor que estar equivocada: **aprobar siempre**. Si el sobrante da cero
por una razón numérica ―la fresa más chica que el vóxel, la máscara vacía, el barrido
cubriendo todo― la pieza pasa, se manda al laboratorio y el defecto aparece en el sillón.

Así que acá no alcanza con «pasa»: cada número se compara contra una forma de **valor
analítico conocido**, y cada afirmación tiene su contraprueba.

    · arista cóncava de 90°          → altura sobrante = (1 − 1/√2)·R
    · hueco esférico de radio r < R  → queda relleno entero: altura = r, volumen = 4/3·π·r³
    · hueco esférico de radio r > R  → sobrante ≈ 0

Y la que importa para el producto: **la rampa del espacio de cemento de 0,5 mm, ¿se puede
fresar?** Es una decisión que tomamos el 29/08/2026 por otro motivo ―que un escalón concentra
tensión― y nunca comprobamos que una fresa la pudiera reproducir.
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fresado  # noqa: E402
from fresado import (Fresa, radio_minimo_fresable,  # noqa: E402
                     verificar_fresado)
from solido_corona import Solido  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def solido(grilla, paso, origen=(0.0, 0.0, 0.0)):
    return Solido(grilla=grilla, origen=np.asarray(origen, float), paso=paso, procedencia={})


# Fresas de banco. La fuente lo dice: no son datos de laboratorio, sirven para verificar
# geometría contra formas de valor conocido.
BANCO = "banco de prueba, NO es un dato de laboratorio — sólo verifica geometría"


# ══ 1. ARISTA CÓNCAVA DE 90°: el valor sale de la geometría, no de la corrida ══════════════
#
# Material = {x < 0} ∪ {y < 0}, aire = el primer cuadrante. La bola de radio R no puede
# acercarse al vértice más que hasta el círculo de centro (R,R): el punto del sobrante más
# alejado de las dos paredes está sobre la diagonal, a (1 − 1/√2)·R de cada una.
PASO = 0.04
N = 100                                   # 4 mm de lado
ix, iy, iz = np.indices((N, N, N))
X, Y = (ix + 0.5) * PASO, (iy + 0.5) * PASO
CORNER = 2.0
material = (X < CORNER) | (Y < CORNER)
esquina = solido(material, PASO)

# EL SESGO ES DE UN SOLO LADO, y eso importa más que su tamaño: la altura sale de una
# transformada de distancia sobre vóxeles, así que viene cuantizada en pasos de grilla y
# SIEMPRE POR DEBAJO. Se verifica el sesgo, no sólo la cercanía:
#
#     analítico − paso  <  medido  ≤  analítico
#
# La primera versión de esta prueba comparaba RAZONES entre dos fresas ―«el doble de radio,
# el doble de sobrante»― y fallaba: con un sesgo aditivo las razones no se conservan. La
# prueba estaba mal, no el módulo.
for d in (0.8, 1.2, 1.6):
    R = d / 2
    t0 = time.time()
    r = verificar_fresado(esquina, Fresa(f"Ø{d}", d, BANCO), tolerancia_mm=0.001)
    esperado = (1 - 1 / math.sqrt(2)) * R
    m = r["altura_max_mm"]
    ok(esperado - PASO < m <= esperado + 1e-9,
       f"arista de 90°, fresa Ø{d} mm: sobrante de {m*1000:.0f} µm",
       f"analítico (1−1/√2)·R = {esperado*1000:.0f} µm; medido {m*1000:.0f} = "
       f"{m/PASO:.0f} vóxeles exactos, subestima {(esperado-m)*1000:.0f} µm "
       f"· {time.time()-t0:.1f} s")


# ══ 2. LA CONTRAPRUEBA MAYOR: una cara plana no deja NADA ══════════════════════════════════
#
# Sin esto, todo lo de arriba podría ser una función que siempre encuentra sobrante.
plano = solido((iz + 0.5) * PASO < CORNER, PASO)
r = verificar_fresado(plano, Fresa("Ø1,6", 1.6, BANCO))
ok(r["aprueba"] and r["sobrante_voxeles"] == 0,
   "una cara plana no deja sobrante con ninguna fresa",
   f"{r['sobrante_voxeles']} vóxeles, altura {r['altura_max_mm']*1000:.0f} µm")

# Un cóncavo AMPLIO tampoco: cilindro de radio 1,5 mm contra fresa de radio 0,6.
r_cil = 1.5
cil = solido(np.hypot(X - CORNER, (iz + 0.5) * PASO - CORNER) >= r_cil, PASO)
r = verificar_fresado(cil, Fresa("Ø1,2", 1.2, BANCO), tolerancia_mm=2 * PASO)
ok(r["aprueba"], f"un cóncavo de radio {r_cil} mm SÍ lo hace una fresa de radio 0,60",
   f"sobrante {r['altura_max_mm']*1000:.0f} µm ≤ tolerancia {2*PASO*1000:.0f} µm")

# Y el mismo cilindro con una fresa MÁS GRANDE que él: tiene que reprobar.
r = verificar_fresado(cil, Fresa("Ø4,0", 4.0, BANCO), tolerancia_mm=2 * PASO)
ok(not r["aprueba"], f"el mismo cóncavo de radio {r_cil} NO lo hace una fresa de radio 2,00",
   f"sobrante {r['altura_max_mm']*1000:.0f} µm")


# ══ 3. HUECO ESFÉRICO: volumen y altura de valor exacto ════════════════════════════════════
PASO_E = 0.03
NE = 120                                  # 3,6 mm de lado
jx, jy, jz = np.indices((NE, NE, NE))
C = 1.8
rad = np.sqrt(((jx + 0.5) * PASO_E - C) ** 2 + ((jy + 0.5) * PASO_E - C) ** 2
              + ((jz + 0.5) * PASO_E - C) ** 2)

for r_hueco, d_fresa, entra in ((0.40, 1.0, False), (1.00, 1.0, True)):
    bloque = solido(rad >= r_hueco, PASO_E)
    r = verificar_fresado(bloque, Fresa(f"Ø{d_fresa}", d_fresa, BANCO), tolerancia_mm=0.001)
    vol_teo = 4 / 3 * math.pi * r_hueco ** 3
    if not entra:
        # La fresa no entra: el hueco queda relleno ENTERO.
        e_vol = abs(r["sobrante_mm3"] - vol_teo) / vol_teo
        e_alt = abs(r["altura_max_mm"] - r_hueco)
        ok(e_vol <= 0.05 and e_alt <= 2 * PASO_E,
           f"hueco de radio {r_hueco} < fresa de radio {d_fresa/2}: queda relleno entero",
           f"volumen {r['sobrante_mm3']:.3f} vs {vol_teo:.3f} mm³ ({e_vol*100:.1f}%), "
           f"altura {r['altura_max_mm']:.3f} vs {r_hueco:.3f} mm")
    else:
        ok(r["sobrante_mm3"] <= 0.02 * vol_teo,
           f"hueco de radio {r_hueco} > fresa de radio {d_fresa/2}: se limpia entero",
           f"sobrante {r['sobrante_mm3']:.4f} mm³ = {100*r['sobrante_mm3']/vol_teo:.2f}% "
           f"del hueco")


# ══ 4. EL ALCANCE: intradós o pieza entera (`MillingDiameterEverywhere`) ═══════════════════
#
# La misma pieza, la misma fresa, y el veredicto cambia según dónde se aplique la restricción.
# Es exactamente para lo que ellos tienen la bandera: una fresadora redondea los surcos
# oclusales y eso se acepta; el intradós no.
fuera = ~((X >= CORNER) & (Y >= CORNER))          # todo menos el rincón cóncavo
entera = verificar_fresado(esquina, Fresa("Ø1,2", 1.2, BANCO), tolerancia_mm=0.05)
acotada = verificar_fresado(esquina, Fresa("Ø1,2", 1.2, BANCO), cavidad=fuera,
                            tolerancia_mm=0.05)
ok(not entera["aprueba"] and acotada["aprueba"],
   "el alcance decide: la pieza entera reprueba y el intradós acotado aprueba",
   f"entera {entera['altura_max_mm']*1000:.0f} µm / acotada "
   f"{acotada['altura_max_mm']*1000:.0f} µm")


# ══ 5. SE NIEGA EN VEZ DE APROBAR DE GRATIS ════════════════════════════════════════════════
def falla(fn, texto, msg):
    try:
        fn()
    except ValueError as e:
        ok(texto in str(e).lower(), msg, str(e)[:90])
        return
    ok(False, msg, "NO se negó")


falla(lambda: Fresa("sin fuente", 1.0, "").verificar(), "no declara", "fresa sin fuente")
falla(lambda: Fresa("supuesta", 1.0, "valor supuesto").verificar(), "no declara",
      "fresa con fuente «supuesta»")
falla(lambda: Fresa("gigante", 12.0, BANCO).verificar(), "fuera de todo rango",
      "diámetro fuera de rango")

# LA TRAMPA: la herramienta demasiado chica para la grilla. Si no se negara, el sobrante daría
# cero y la pieza aprobaría SIEMPRE.
falla(lambda: verificar_fresado(esquina, Fresa("Ø0,25", 0.25, BANCO)), "no se puede validar",
      "fresa demasiado chica para la grilla")

# Y LA COMPROBACIÓN DE QUE LA GUARDA TAPA UN AGUJERO REAL, no uno imaginado.
#
# Se baja la constante al 1,5 que tenía la primera versión ―copiado del espaciador de cemento
# de `ahuecar_corona`, donde sí corresponde― y se mide sobre una arista de 90° que tiene
# 176 µm de sobrante conocido. Si con ese umbral el resultado es CERO, el umbral no servía.
grueso = solido(material[::8, ::8, ::8], PASO * 8)          # grilla de 0,32 mm
guarda_real = fresado.MINIMO_VOXELES_RADIO
try:
    fresado.MINIMO_VOXELES_RADIO = 1.5                      # el valor equivocado
    flojo = verificar_fresado(grueso, Fresa("Ø1,2", 1.2, BANCO), tolerancia_mm=0.001)
finally:
    fresado.MINIMO_VOXELES_RADIO = guarda_real
ok(flojo["sobrante_voxeles"] == 0 and flojo["aprueba"],
   "con la guarda vieja de 1,5 vóxeles la pieza APRUEBA DE GRATIS: por eso el umbral se deriva",
   f"a 0,32 mm de grilla, Ø1,2 pasaba esa guarda y devolvía "
   f"{flojo['sobrante_voxeles']} vóxeles sobre una arista que tiene "
   f"{(1-1/math.sqrt(2))*0.6*1000:.0f} µm. Con el umbral derivado "
   f"({guarda_real:.2f}) esa combinación se rechaza")

falla(lambda: verificar_fresado(grueso, Fresa("Ø1,2", 1.2, BANCO)), "no se puede validar",
      "y con la guarda derivada, esa misma combinación se rechaza")

falla(lambda: verificar_fresado(esquina, Fresa("Ø1,2", 1.2, BANCO),
                                cavidad=np.zeros_like(material)), "vacía", "cavidad vacía")
falla(lambda: verificar_fresado(esquina, Fresa("Ø1,2", 1.2, BANCO),
                                cavidad=np.zeros((3, 3, 3), bool)), "misma grilla",
      "cavidad en otra grilla")


# ══ 6. `radio_minimo_fresable`: la fresa más grande que todavía sirve ══════════════════════
#
# Sobre el cilindro de radio 1,5 la respuesta se sabe: Ø3,0 mm, o sea una fresa del mismo
# radio que el cóncavo.
lim = radio_minimo_fresable(cil, 4.0, tolerancia_mm=2 * PASO, pasos=7)
ok(abs(lim["diametro_max_mm"] - 2 * r_cil) <= 0.25,
   f"la fresa más grande que hace un cóncavo de radio {r_cil} es de ese mismo radio",
   f"medido Ø{lim['diametro_max_mm']:.2f} mm vs analítico Ø{2*r_cil:.2f}")

# Y si ni la más chica que la grilla resuelve alcanza, lo dice en vez de devolver el piso
# como si fuera un resultado.
sin_salida = radio_minimo_fresable(esquina, 4.0, tolerancia_mm=0.0005, pasos=3)
ok(sin_salida["diametro_max_mm"] is None and "motivo" in sin_salida,
   "cuando ninguna fresa alcanza, lo dice en vez de devolver el piso",
   sin_salida.get("motivo", "")[:80])


# ══ 7. LO QUE IMPORTA PARA EL PRODUCTO: ¿la rampa del cemento se puede fresar? ═════════════
#
# `ahuecar_corona.RAMPA_MM = 0.5` se eligió el 29/08/2026 porque un escalón en el intradós
# concentra tensión. Nunca se comprobó lo otro: que una fresa pueda REPRODUCIRLA.
#
# La rampa es un coseno de amplitud A sobre una longitud L. Su radio de curvatura mínimo, en
# el arranque ―justo donde el espacio de cemento empieza a abrirse―, vale
#
#     ρ = 1 / (A/2 · (π/L)²)
#
# El paso de esta prueba es 12,5 µm y no el de producción: la altura se cuantiza en pasos de
# grilla, así que a 0,05 mm el resultado sería «0 o 50 µm» y no distinguiría nada. Acá se
# quiere resolver el fenómeno, no simular la corrida.
print()
print("  la rampa del espacio de cemento — A = 80 µm, medida a 12,5 µm de grilla")
print(f"  {'rampa':>7} {'ρ analítico':>12}  | " + "  ".join(f"Ø{d}" for d in (0.6, 1.0, 1.2)))

PASO_R = 0.0125
kx, ky, kz = np.indices((170, 130, 76))            # 2,1 × 1,6 × 0,95 mm
XR, ZR = (kx + 0.5) * PASO_R, (kz + 0.5) * PASO_R
A = 0.080                                          # el espaciador de cemento
X0, Z0 = 1.05, 0.45
FRESAS = (0.6, 1.0, 1.2)
medido = {}
for L in (0.50, 0.35, 0.15):
    t = np.clip((XR - X0) / L, 0.0, 1.0)
    losa = solido(ZR < Z0 + A * (0.5 - 0.5 * np.cos(np.pi * t)), PASO_R)
    rho = 1.0 / (A / 2 * (np.pi / L) ** 2)
    medido[L] = [verificar_fresado(losa, Fresa(f"Ø{d}", d, BANCO),
                                   tolerancia_mm=0.001)["altura_max_mm"] for d in FRESAS]
    print(f"  {L:5.2f} mm {rho:9.3f} mm  | "
          + "  ".join(f"{v*1000:5.1f} µm" for v in medido[L]) + f"   (ρ={rho:.3f})")

ok(max(medido[0.50]) == 0.0,
   "LA RAMPA DE 0,5 mm QUE YA USAMOS SE FRESA: no deja nada medible",
   f"con Ø0,6, Ø1,0 y Ø1,2 el sobrante es 0 por debajo del cuanto de "
   f"{PASO_R*1000:.1f} µm — la decisión del 29/08 aguanta")

ok(min(medido[0.15]) > 0.0,
   "y la contraprueba: una rampa de 0,15 mm NO se fresa con ninguna",
   f"deja entre {min(medido[0.15])*1000:.1f} y {max(medido[0.15])*1000:.1f} µm — sin esta "
   f"línea, «0 µm» arriba no querría decir nada")

# EL RESULTADO QUE JUSTIFICA MEDIR UNA LONGITUD Y NO COMPARAR RADIOS.
#
# La rampa de 0,35 tiene ρ = 0,310 mm, MÁS CERRADO que el radio de una fresa de Ø1,0 (0,50) y
# que el de una de Ø1,2 (0,60). El criterio binario de los CAD de laboratorio ―«radio cóncavo < radio de
# fresa ⇒ infabricable»― la reprobaría. Medido, deja CERO.
ok(max(medido[0.35]) == 0.0,
   "un cóncavo MÁS CERRADO que la fresa igual se fabrica: el criterio binario sobra piezas",
   f"ρ = 0,310 mm contra fresas de radio 0,50 y 0,60 → 0 µm de sobrante. Por eso acá se "
   f"informa cuánto material queda y no si el radio pasa")

print()
print(f"{'TODO EN VERDE' if not fallos else str(fallos) + ' FALLAS'}")
sys.exit(1 if fallos else 0)
