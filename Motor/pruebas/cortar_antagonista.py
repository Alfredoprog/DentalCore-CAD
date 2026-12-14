"""Pruebas de Motor/cortar_antagonista.py — python3 pruebas/cortar_antagonista.py

Esta función MODIFICA la pieza, que es distinto de medirla. Una medición equivocada se
discute; un corte equivocado se fabrica.

Los dos modos de fallar que se persiguen acá:

  · **cortar de más** — la corona queda por debajo del espesor mínimo, o perforada, y eso no
    se ve: sigue teniendo forma de corona;
  · **cortar de menos** — despejar la céntrica y dejar la interferencia en lateralidad. La
    corona «entra bien» en el modelo y el paciente choca al mover la mandíbula.

Todo se mide contra planos, donde el volumen quitado y la profundidad del corte tienen valor
conocido de antemano.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cortar_antagonista import (Antagonista, Holgura, cortar,  # noqa: E402
                                verificar_tras_corte)
from solido_corona import Solido  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


PASO = 0.1
DIMS = (80, 80, 100)                       # 8 × 8 × 10 mm
ORIGEN = np.zeros(3)
ix, iy, iz = np.indices(DIMS)
X = (ix + 0.5) * PASO
Y = (iy + 0.5) * PASO
Z = (iz + 0.5) * PASO
ARRIBA = np.array([0.0, 0.0, 1.0])


def solido(g):
    return Solido(grilla=g, origen=ORIGEN.copy(), paso=PASO, procedencia={})


# La corona de banco: un bloque de 6 × 6 × 6 mm, para que el volumen quitado sea aritmética.
BLOQUE = (X >= 1) & (X <= 7) & (Y >= 1) & (Y <= 7) & (Z <= 6)
corona = solido(BLOQUE)

BANCO = "valores de banco de prueba, NO clínicos — sólo verifican geometría"


def plano(altura_en, x0=-2.0, x1=10.0, y0=-2.0, y1=10.0, n=24, hueco=None):
    """Una lámina triangulada. `altura_en(x, y)` da la z. `hueco` = (x0,x1,y0,y1) a sacar."""
    xs = np.linspace(x0, x1, n)
    ys = np.linspace(y0, y1, n)
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    V = np.column_stack([gx.ravel(), gy.ravel(), altura_en(gx, gy).ravel()])
    F = []
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j, (i + 1) * n + j + 1
            if hueco is not None:
                cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
                if hueco[0] <= cx <= hueco[1] and hueco[2] <= cy <= hueco[3]:
                    continue
            F += [[a, b, c], [b, d, c]]
    return V, np.asarray(F)


def trasladar(dz):
    M = np.eye(4)
    M[2, 3] = dz
    return M


# ══ 1. UN PLANO: el volumen y la profundidad tienen valor exacto ═══════════════════════════
Z_ANT, HOLG = 5.0, 0.3
V, F = plano(lambda x, y: np.full_like(x, Z_ANT))
h = Holgura(distancia_antagonista_mm=HOLG, espesor_minimo_mm=0.6,
            espesor_minimo_oclusal_mm=0.8, fuente=BANCO)
ant = Antagonista(V, F, tipo="arcadas_registradas", grupo="céntrica")

r = cortar(corona, [ant], h, ARRIBA)
corte_esperado = Z_ANT - HOLG                       # 4,70 mm
vol_esperado = 6.0 * 6.0 * (6.0 - corte_esperado)   # 46,8 mm³
prof_esperada = 6.0 - corte_esperado                # 1,30 mm
ok(abs(r["volumen_quitado_mm3"] - vol_esperado) <= 6 * 6 * 2 * PASO,
   f"un plano a {Z_ANT} con holgura de {HOLG}: quita el volumen que da la cuenta",
   f"{r['volumen_quitado_mm3']:.1f} mm³ contra {vol_esperado:.1f} analítico")
ok(abs(r["profundidad_corte_mm"] - prof_esperada) <= 2 * PASO,
   "y la profundidad del corte es cuánto había que bajar",
   f"{r['profundidad_corte_mm']:.2f} mm contra {prof_esperada:.2f} analítico")

# LA HOLGURA SE RESPETA: nada de lo que queda está a menos de `HOLG` del antagonista.
alto = Z[r["solido"].grilla].max()
ok(abs(alto - corte_esperado) <= 1.5 * PASO,
   "lo que queda no llega al antagonista: deja la holgura declarada",
   f"la corona termina en z={alto:.2f}, el antagonista está en {Z_ANT} → hueco "
   f"{Z_ANT - alto:.2f} mm (pedido {HOLG})")

# CONTRAPRUEBA: con holgura CERO el corte llega hasta el antagonista mismo. Sin esto, «deja
# la holgura» podría ser una función que corta siempre en el mismo lado.
h0 = Holgura(0.0, 0.6, 0.8, BANCO)
r0 = cortar(corona, [ant], h0, ARRIBA)
alto0 = Z[r0["solido"].grilla].max()
ok(alto0 > alto + HOLG - 2 * PASO,
   "y con holgura CERO el corte llega hasta el antagonista",
   f"z={alto0:.2f} contra z={alto:.2f} con holgura de {HOLG}")


# ══ 2. NADA QUE CORTAR ES UNA RESPUESTA, NO UN ERROR ═══════════════════════════════════════
lejos = Antagonista(V, F, tipo="arcadas_registradas", grupo="céntrica",
                    transformacion=trasladar(4.0))          # el plano se va a z = 9
r = cortar(corona, [lejos], h, ARRIBA)
ok(r["aprueba"] and not r["corto"],
   "un antagonista que no llega a la pieza: no hay interferencia, y se dice",
   f"corto={r['corto']}")

# Y ESO COMPRUEBA QUE LA MATRIZ 4×4 SE APLICA. Es la misma malla que cortaba 46,8 mm³.
ok(r["volumen_quitado_mm3"] == 0 if "volumen_quitado_mm3" in r else True,
   "la transformación 4×4 se aplica de verdad: misma malla, otra matriz, otro resultado")


# ══ 3. LO CENTRAL: DOS GRUPOS DE OCLUSIÓN, NO UNO ══════════════════════════════════════════
#
# `getNumberOfOcclusionGroup`, `OcclusionFirst`/`OcclusionSecond`, `CmdMultiOcclusionForCAD`:
# en los CAD de laboratorio los grupos están en plural. Cortar sólo contra la céntrica deja la interferencia
# en lateralidad, que es la falla clínica clásica.
#
# Segundo plano: inclinado, más bajo del lado de x grande.
V2, F2 = plano(lambda x, y: 5.9 - 0.30 * x)
lateral = Antagonista(V2, F2, tipo="arcadas_registradas", grupo="lateralidad izquierda")

solo_centrica = cortar(corona, [ant], h, ARRIBA)["solido"]
ambos = cortar(corona, [ant, lateral], h, ARRIBA)


def sobra_contra(sol, altura_en):
    """Cuánto de `sol` invade la zona prohibida por ese plano, en mm³."""
    lim = altura_en(X, Y) - HOLG
    return float((sol.grilla & (Z > lim)).sum()) * PASO ** 3


inv_1 = sobra_contra(solo_centrica, lambda x, y: 5.9 - 0.30 * x)
inv_2 = sobra_contra(ambos["solido"], lambda x, y: 5.9 - 0.30 * x)
ok(inv_1 > 1.0,
   "cortando SÓLO contra la céntrica queda interferencia en lateralidad",
   f"{inv_1:.1f} mm³ del lado de trabajo — la corona «entra bien» y el paciente choca")
ok(inv_2 <= 0.5,
   "y cortando contra los DOS grupos a la vez, no queda",
   f"{inv_2:.2f} mm³")
ok(ambos["volumen_quitado_mm3"] > cortar(corona, [ant], h, ARRIBA)["volumen_quitado_mm3"],
   "el corte contra dos grupos quita más que contra uno",
   f"{ambos['volumen_quitado_mm3']:.1f} contra "
   f"{cortar(corona, [ant], h, ARRIBA)['volumen_quitado_mm3']:.1f} mm³")
ok(len(ambos["voxeles_por_grupo"]) == 2 and set(ambos["grupos"]) ==
   {"céntrica", "lateralidad izquierda"},
   "y los dos grupos quedan nombrados en el resultado", f"{ambos['voxeles_por_grupo']}")


# ══ 4. UN AGUJERO EN EL ESCANEO DEL ANTAGONISTA: NO SE CORTA ═══════════════════════════════
#
# Si el antagonista tiene un agujero justo encima de la pieza, no se sabe dónde está enfrente.
# Rellenarlo para poder seguir sería inventar la anatomía del otro maxilar.
Vh, Fh = plano(lambda x, y: np.full_like(x, Z_ANT), hueco=(2.5, 5.5, 2.5, 5.5))
roto = Antagonista(Vh, Fh, tipo="arcadas_registradas", grupo="céntrica")
r = cortar(corona, [roto], h, ARRIBA)
ok(not r["aprueba"] and not r["corto"] and "agujero" in (r.get("motivo") or ""),
   "con un agujero en el escaneo del antagonista NO se corta, y se dice por qué",
   (r.get("motivo") or "")[:104])


# ══ 5. SE NIEGA ════════════════════════════════════════════════════════════════════════════
def falla(fn, texto, msg):
    try:
        fn()
    except ValueError as e:
        ok(texto in str(e).lower(), msg, str(e)[:96])
        return
    ok(False, msg, "NO se negó")


falla(lambda: cortar(corona, [Antagonista(V, F, tipo="mordida_en_masilla")], h, ARRIBA),
      "oblea", "una mordida en masilla NO es el antagonista")
falla(lambda: cortar(corona, [Antagonista(V, F, tipo="marcador_de_movimiento")], h, ARRIBA),
      "trayectorias", "un marcador de movimiento no es una superficie")
falla(lambda: cortar(corona, [Antagonista(V, F, tipo="cualquiera")], h, ARRIBA),
      "no es un tipo de antagonista conocido", "tipo desconocido")
falla(lambda: cortar(corona, [], h, ARRIBA), "ningún grupo de oclusión",
      "sin antagonista no se ajusta a ciegas")
falla(lambda: cortar(corona, [ant], Holgura(0.3, 0.6, 0.8, ""), ARRIBA), "no declara",
      "holgura sin fuente")
falla(lambda: cortar(corona, [ant], Holgura(0.05, 0.6, 0.8, BANCO), ARRIBA), "no cabe",
      "holgura no nula más chica que la grilla")
falla(lambda: cortar(corona, [ant], h, np.zeros(3)), "vector de 3 no nulo",
      "sin dirección oclusal no se sabe cuál es el lado de afuera")
falla(lambda: cortar(corona, [Antagonista(V, F, tipo="arcadas_registradas",
                                          transformacion=np.eye(3))], h, ARRIBA),
      "no es una 4", "transformación que no es 4×4")

# Y LA CONTRAPRUEBA de que la guarda de la holgura no es copiada de los otros módulos: acá
# CERO sí es legítimo y no se rechaza, porque una holgura nula se representa exacta.
ok(cortar(corona, [ant], Holgura(0.0, 0.6, 0.8, BANCO), ARRIBA)["corto"],
   "pero una holgura de CERO sí se acepta: contacto buscado, y se representa exacta",
   "la guarda de 1,5 vóxeles de los otros módulos no aplica igual acá")


# ══ 6. LO QUE PASA DESPUÉS: ¿AGUANTA? Y SI NO, CUÁNTO FALTA TALLAR ═════════════════════════
#
# Una cáscara con 1,4 mm de pared oclusal. El corte a 4,70 le deja 0,10: la corona queda con
# forma de corona y se fractura a los meses. La respuesta accionable no es «no se puede» sino
# cuántos micrones de reducción le faltan al MUÑÓN.
CAVIDAD = (X >= 2.2) & (X <= 5.8) & (Y >= 2.2) & (Y <= 5.8) & (Z <= 4.6)
cascara = solido(BLOQUE & ~CAVIDAD)
rc = cortar(cascara, [ant], h, ARRIBA)
chk = verificar_tras_corte(rc, material_espesor_minimo_mm=0.6, holgura=h)
ok(not chk["aprueba"] and chk["reduccion_oclusal_faltante_mm"] > 0.3,
   "una cáscara que el corte deja demasiado fina NO aprueba",
   f"p1 {chk['p1_mm']:.2f} mm contra {chk['exigido_mm']:.2f} exigidos, "
   f"faltan {chk['reduccion_oclusal_faltante_mm']*1000:.0f} µm")
ok("el muñón, no la corona" in (chk["que_hacer"] or ""),
   "y lo que dice hacer es corregir el MUÑÓN, no bajar la corona igual",
   (chk["que_hacer"] or "")[:100])

# CONTRAPRUEBA: la misma cáscara sin corte sí aprueba. Sin esto, «no aprueba» podría ser una
# función que reprueba cualquier cáscara.
sin_corte = {"solido": cascara, "aprueba": True}
chk2 = verificar_tras_corte(sin_corte, material_espesor_minimo_mm=0.6, holgura=h)
ok(chk2["aprueba"] and chk2["reduccion_oclusal_faltante_mm"] == 0.0,
   "y la MISMA cáscara sin cortar aprueba: el problema es el corte, no la cáscara",
   f"p1 {chk2['p1_mm']:.2f} mm ≥ {chk2['exigido_mm']:.2f}")

print()
print(f"{'TODO EN VERDE' if not fallos else str(fallos) + ' FALLAS'}")
sys.exit(1 if fallos else 0)
