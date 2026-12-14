"""Pruebas de Motor/pines.py — python3 pruebas/pines.py

El pin del troquel existe para una cosa: que el troquel entre en UNA sola posición. Y tiene un
modo de fallar que es el error clásico del Pindex y que **no se ve en el modelo**:

    dos pines iguales a la misma distancia del centro tienen simetría de 180°,
    así que el troquel entra al revés y encaja perfecto.

La corona que se pruebe encima queda girada media vuelta respecto de las vecinas, y en pantalla
está todo bien. Es lo que se persigue acá, con números.

Y el otro: que la altura del pin salga de la geometría y pueda no haber lugar —el
el error de altura negativa del pin de soporte—.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pines import Pin, _indexa_patron, colocar  # noqa: E402
from solido_corona import Solido  # noqa: E402
from troquel import Troquel, cortar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


BANCO = "medidas de banco de prueba, NO de una impresora real"

# ══ 1. LO QUE DEFINE TODO: la simetría de dos pines iguales ════════════════════════════════
#
# Sin tocar ninguna grilla: es geometría del patrón.
simetrico = _indexa_patron([(-4.0, 0.0), (4.0, 0.0)], [1.0, 1.0])
asimetrico = _indexa_patron([(-2.4, 0.0), (4.4, 0.0)], [1.0, 1.0])   # separados desparejo
distinto_d = _indexa_patron([(-4.0, 0.0), (4.0, 0.0)], [1.0, 1.5])
ok(not simetrico["indexa"],
   "DOS PINES IGUALES Y SIMÉTRICOS NO INDEXAN: el troquel entra al revés",
   f"coinciden {simetrico['coincidencia_al_girar']*100:.1f} % al girar "
   f"{simetrico['peor_giro_grados']:.0f}° — encaja perfecto en las dos posiciones")
# Y SEPARARLOS DESPAREJO NO ARREGLA NADA, que es lo que yo tenía mal: dos círculos iguales son
# simétricos a 180° respecto de su PROPIO punto medio, se pongan donde se pongan.
ok(not asimetrico["indexa"],
   "y separarlos desparejo NO arregla nada: la simetría es respecto de su punto medio",
   f"coinciden {asimetrico['coincidencia_al_girar']*100:.1f} % igual — la primera versión de "
   f"este módulo los separaba 0,55 y 0,30 creyendo que alcanzaba")
ok(distinto_d["indexa"],
   "lo único que lo rompe con dos pines es el DIÁMETRO distinto",
   f"{distinto_d['coincidencia_al_girar']*100:.1f} % de coincidencia con Ø1,0 y Ø1,5")

# Con TRES, un patrón escaleno indexa aunque sean iguales: la simetría de dos puntos no aplica.
tres = _indexa_patron([(-4.0, 0.0), (3.0, 0.0), (0.5, 3.5)], [1.0, 1.0, 1.0])
ok(tres["indexa"], "y con tres iguales en triángulo escaleno también alcanza",
   f"{tres['coincidencia_al_girar']*100:.1f} %")

# Un solo pin redondo tampoco indexa: gira sobre su propio eje.
uno = _indexa_patron([(0.0, 0.0)], [1.5])
ok(not uno["indexa"], "y un pin solo tampoco: gira sobre su propio eje",
   f"coincide {uno['coincidencia_al_girar']*100:.1f} % con cualquier giro")


# ══ 2. SOBRE UN MODELO ═════════════════════════════════════════════════════════════════════
PASO = 0.2
DIMS = (100, 100, 90)
ix, iy, iz = np.indices(DIMS)
X, Y, Z = (ix + 0.5) * PASO, (iy + 0.5) * PASO, (iz + 0.5) * PASO
ARRIBA = np.array([0.0, 0.0, 1.0])
BLOQUE = (X >= 2) & (X <= 18) & (Y >= 2) & (Y <= 18) & (Z <= 16)
modelo = Solido(grilla=BLOQUE, origen=np.zeros(3), paso=PASO, procedencia={})

t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
P = np.column_stack([5.0 * np.cos(t), 5.0 * np.sin(t)])
P[:, 0] = np.maximum(P[:, 0], -2.8)
CENTRO = np.array([10.0, 10.0, 0.0])

BASE_ABAJO = 4.0
T = Troquel(holgura_mm=0.6, fuente=BANCO, dejar_base_mm=BASE_ABAJO)
c = cortar(modelo, P, ARRIBA, T, origen_plano=CENTRO)
ok(c["info"]["necesita_pines"] and c["info"]["aprueba"],
   "con base debajo, el troquel no llega al fondo A PROPÓSITO y pide pines",
   f"quedan {c['info']['base_bajo_troquel_mm']} mm de base · "
   f"sobresale {c['info']['sobresale_del_fondo_mm']} mm")

PIN = Pin(diametro_mm=2.0, holgura_mm=0.35, fuente=BANCO, pared_mm=0.8, cantidad=2)
r = colocar(c["troquel"], c["alojamiento"], ARRIBA, PIN, BASE_ABAJO)
i = r["info"]

ok(i["cantidad"] == 2 and i["indexa"]["indexa"],
   "coloca dos pines y el patrón INDEXA",
   f"en {i['posiciones_en_el_plano']} · coinciden "
   f"{i['indexa']['coincidencia_al_girar']*100:.1f} % al girar")

# La altura sale de la geometría, no se declara.
ok(abs(i["altura_mm"] - BASE_ABAJO) < 1e-6,
   "la altura del pin SALE de cuánta base quedó debajo, no de un parámetro",
   f"{i['altura_mm']} mm de base disponible")

# El volumen: los dos cilindros, con SUS diámetros —el segundo más chico, que es lo que
# indexa—. Si esta cuenta usara dos veces el diámetro grande, daría 25,1 y "fallaría" el
# módulo por una expectativa mía.
v_teorico = sum(math.pi * (dd / 2) ** 2 for dd in i["diametros_mm"]) * BASE_ABAJO
err = abs(i["volumen_pines_mm3"] - v_teorico) / v_teorico
ok(err <= 0.12, "y el volumen de los pines es el de sus dos cilindros",
   f"{i['volumen_pines_mm3']:.1f} mm³ contra {v_teorico:.1f} analítico ({err*100:.0f} %) — "
   f"Ø{i['diametros_mm']}")

# El troquel CRECE y el alojamiento se ahueca: las dos cosas, o el pin no serviría.
ok(int(r["troquel"].grilla.sum()) > int(c["troquel"].grilla.sum())
   and int(r["alojamiento"].grilla.sum()) < int(c["alojamiento"].grilla.sum()),
   "el pin se le agrega al troquel Y se le quita al alojamiento",
   f"troquel {int(c['troquel'].grilla.sum()):,} → {int(r['troquel'].grilla.sum()):,} · "
   f"alojamiento {int(c['alojamiento'].grilla.sum()):,} → "
   f"{int(r['alojamiento'].grilla.sum()):,}")

# Y EL TROQUEL CON SUS PINES ES UNA SOLA PIEZA. Los pines se recortaban contra el alojamiento y la capa de holgura que
# está justo debajo del troquel no es alojamiento: cada pin quedaba una holgura más abajo, suelto. «El troquel crece»
# lo daba por bueno igual (crecía en vóxeles sueltos). Medido en el modelo de una arcada real (05/12).
from scipy import ndimage  # noqa: E402

n_antes = ndimage.label(c["troquel"].grilla)[1]
n_despues = ndimage.label(r["troquel"].grilla)[1]
ok(n_antes == 1 and n_despues == 1 and i["troquel_en_una_pieza"],
   "el troquel con sus pines es UNA pieza: el pin cruza la holgura y se pega al troquel",
   f"{n_antes} → {n_despues} componentes")

# Y NO SE TOCAN: si el pin y su agujero comparten un vóxel, en la impresora salen soldados.
solap = int((r["troquel"].grilla & r["alojamiento"].grilla).sum())
ok(solap == 0, "y no comparten un solo vóxel: en la impresora saldrían soldados",
   f"{solap} de solapamiento")

d = ndimage.distance_transform_edt(~r["troquel"].grilla, sampling=(PASO,) * 3)
sep = float(d[r["alojamiento"].grilla].min())
ok(sep >= PIN.holgura_mm - PASO,
   "la holgura del pin se respeta", f"separación mínima {sep:.2f} mm")


# ══ 3. SE NIEGA ════════════════════════════════════════════════════════════════════════════
def falla(fn, texto, msg):
    try:
        fn()
    except ValueError as e:
        ok(texto in str(e).lower(), msg, str(e)[:100])
        return
    ok(False, msg, "NO se negó")


# LA QUE IMPORTA: sin base debajo no hay dónde poner el pin. Es su propio error.
c0 = cortar(modelo, P, ARRIBA, Troquel(holgura_mm=0.6, fuente=BANCO), origen_plano=CENTRO)
falla(lambda: colocar(c0["troquel"], c0["alojamiento"], ARRIBA, PIN, 0.0),
      "altura negativa del pin",
      "sin base debajo NO hay dónde poner un pin, y se dice con su propio error")

# Y un pin de 4 mm no entra en una huella de 10: se dice en vez de meterlo igual.
falla(lambda: colocar(c["troquel"], c["alojamiento"], ARRIBA,
                      Pin(diametro_mm=5.0, holgura_mm=0.35, fuente=BANCO, pared_mm=2.0,
                          cantidad=2), BASE_ABAJO),
      "no entra en la huella", "un pin más gordo que el troquel")

falla(lambda: Pin(2.0, 0.35, "").verificar(), "no declara", "pin sin fuente")
falla(lambda: Pin(0.1, 0.35, BANCO).verificar(), "fuera de rango", "pin de 100 µm")
falla(lambda: Pin(2.0, 0.9, BANCO).verificar(), "fuera de rango", "holgura de pin enorme")
falla(lambda: Pin(2.0, 0.35, BANCO, cantidad=0).verificar(), "el troquel gira",
      "cero pines")
falla(lambda: Pin(2.0, 0.35, BANCO, cantidad=9).verificar(), "tolerancias acumuladas",
      "nueve pines")
falla(lambda: colocar(c["troquel"], c["alojamiento"], np.zeros(3), PIN, BASE_ABAJO),
      "vector de 3 no nulo", "sin dirección de extracción")
falla(lambda: colocar(c["troquel"], c["alojamiento"], ARRIBA,
                      Pin(2.0, 0.1, BANCO), BASE_ABAJO), "no cabe en una grilla",
      "holgura de pin más chica que la grilla")
falla(lambda: colocar(c["troquel"], c["alojamiento"], ARRIBA,
                      Pin(0.55, 0.35, BANCO), BASE_ABAJO), "no se representa",
      "pin más fino que tres vóxeles")

# ══ LAS RANURAS: dos anillos de 0,8 mm de alto y 0,38 de hondo por pin. Lo que se le saca a cada pin es la corona
# circular π·(r² − (r − 0,38)²)·0,8 por ranura, con Ø3 y Ø1,95 (el segundo al 65 %). El agujero no cambia (el
# alojamiento sale idéntico) y el troquel sigue de una pieza.
from dataclasses import replace  # noqa: E402
import math  # noqa: E402
P3 = replace(PIN, diametro_mm=3.0)
PR = replace(P3, ranuras=2, ranura_profundidad_mm=0.38, ranura_alto_mm=0.8)
sin_r = colocar(c["troquel"], c["alojamiento"], ARRIBA, P3, BASE_ABAJO)
con_r = colocar(c["troquel"], c["alojamiento"], ARRIBA, PR, BASE_ABAJO)
quita = sin_r["info"]["volumen_pines_mm3"] - con_r["info"]["volumen_pines_mm3"]
calc = 2 * 0.8 * math.pi * sum(r_ ** 2 - (r_ - 0.38) ** 2 for r_ in (1.5, 0.975))
ok(abs(quita - calc) / calc < 0.15 and abs(con_r["info"]["ranuras"]["volumen_mm3"] - quita) < 1e-6,
   f"las ranuras le sacan al pin {calc:.2f} mm³ calculados", f"{quita:.2f} (informado {con_r['info']['ranuras']['volumen_mm3']})")
ok(np.array_equal(con_r["alojamiento"].grilla, sin_r["alojamiento"].grilla) and con_r["info"]["troquel_en_una_pieza"],
   "contraprueba: el agujero del alojamiento no cambia, y el troquel con pines ranurados sigue de una pieza")
falla(lambda: replace(PIN, ranuras=2, ranura_profundidad_mm=0.3, ranura_alto_mm=0.8).verificar(), "se parte en la ranura",
      "una ranura más honda que el 40 % del radio del pin más chico se niega")
falla(lambda: colocar(c["troquel"], c["alojamiento"], ARRIBA, replace(P3, ranuras=4, ranura_profundidad_mm=0.3, ranura_alto_mm=1.0), 4.0),
      "no entran", "ranuras que ocupan más del 60 % del pin se niegan")

print()
print(f"{'TODO EN VERDE' if not fallos else str(fallos) + ' FALLAS'}")
sys.exit(1 if fallos else 0)
