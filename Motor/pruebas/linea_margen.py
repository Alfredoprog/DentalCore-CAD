"""Pruebas de Motor/linea_margen.py — python3 pruebas/linea_margen.py

LO QUE HAY QUE PROBAR ACÁ, y por qué cada cosa:

La línea de margen no se puede verificar mirándola. Una curva que atraviesa el diente por
dentro y una que va pegada a la superficie se ven IGUAL en pantalla desde casi cualquier
ángulo, y la diferencia es de milímetros sobre una tolerancia de 200 µm. Así que se mide.

Los invariantes se comprueban primero contra una ESFERA de radio conocido —donde la
respuesta es analítica y no hay anatomía que disimule un error— y recién después sobre un
escaneo intraoral real. Es el mismo criterio de `pruebas/exportar_stl.py`: sobre un cráneo,
una normal invertida se ve perfecta; sobre una esfera, salta en el primer número.
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from linea_margen import (AVISO_CORRIMIENTO_MM, ITERACIONES, LAMBDA,  # noqa: E402
                          MAX_ITERACIONES,
                          MU, TOLERANCIA_MM, autocruces, enganchar, linea_margen, quiebre,
                          separacion_a_la_malla, suavizar_margen, _un_paso)

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


# ══ PARTE 1 — sobre una esfera, donde la geodésica tiene fórmula ══════════════════════════
import trimesh  # noqa: E402

R = 10.0
esfera = trimesh.creation.icosphere(subdivisions=5, radius=R)
Ve, Fe = np.asarray(esfera.vertices, float), np.asarray(esfera.faces, np.int32)

# Cuatro puntos sobre el ecuador, a 90° uno de otro.
ecuador = []
for ang in (0.0, np.pi / 2, np.pi, 3 * np.pi / 2):
    p = np.array([R * np.cos(ang), R * np.sin(ang), 0.0])
    ecuador.append(int(np.argmin(np.linalg.norm(Ve - p, axis=1))))

lm = linea_margen(Ve, Fe, ecuador, cerrada=True)

# En una esfera la geodésica entre dos puntos es el arco de círculo máximo. Cuatro puntos a
# 90° cerrados dan la circunferencia entera: 2πR. Si el código uniera los puntos en línea
# RECTA daría el perímetro del cuadrado inscrito, 4·R·√2 = 56,6 contra 62,8. Un 10% menos,
# que sobre un diente serían décimas de milímetro y no se verían.
esperado = 2 * np.pi * R
recta = 4 * R * np.sqrt(2)
ok(abs(lm.largo_mm - esperado) / esperado < 0.01,
   "sobre una esfera, la curva mide el círculo máximo y no el cuadrado inscrito",
   f"{lm.largo_mm:.2f} mm · exacto {esperado:.2f} · en recta habría dado {recta:.2f}")

r = np.linalg.norm(lm.puntos, axis=1)
ok(abs(r - R).max() < 0.01,
   "y TODOS sus puntos están sobre la esfera, no adentro ni afuera",
   f"radio entre {r.min():.4f} y {r.max():.4f} contra {R}")

ok(np.allclose(lm.puntos[0], lm.puntos[-1], atol=1e-9),
   "la curva cerrada CIERRA: el último punto es el primero")

lm_ab = linea_margen(Ve, Fe, ecuador, cerrada=False)
ok(lm_ab.largo_mm < lm.largo_mm,
   "y abierta mide menos que cerrada: falta justo un tramo",
   f"{lm_ab.largo_mm:.2f} contra {lm.largo_mm:.2f} mm")

# Determinismo: el método es iterativo y su documentación avisa que puede caer en distintos
# mínimos locales. Si no fuera reproducible, dos corridas sobre el mismo caso darían márgenes
# distintos y no se podría responder por ninguno.
lm2 = linea_margen(Ve, Fe, ecuador, cerrada=True)
ok(lm2.largo_mm == lm.largo_mm and len(lm2) == len(lm),
   "es determinista: mismos anclajes, misma curva",
   f"{len(lm)} puntos las dos veces")

# ══ PARTE 2 — el enganche del clic ════════════════════════════════════════════════════════
clics = Ve[[ecuador[0], ecuador[1]]] + np.array([0.02, -0.01, 0.015])
idx, mov = enganchar(Ve, clics)
ok(idx == [ecuador[0], ecuador[1]] and mov.max() < 0.05,
   "un clic con puntería imperfecta engancha al vértice correcto",
   f"se movió {mov.max()*1000:.0f} µm")

try:
    enganchar(Ve, np.array([[0.0, 0.0, 100.0]]))
    ok(False, "un clic lejos de la malla tiene que ser rechazado")
except ValueError as e:
    ok("no cayó sobre la malla" in str(e) or "por encima" in str(e),
       "un clic lejos de la malla se RECHAZA en vez de engancharse a cualquier cosa",
       str(e)[:60] + "…")


# ══ PARTE 4 — el suavizado ════════════════════════════════════════════════════════════════
#
# Lo que el suavizado tiene que hacer es SACAR LOS QUIEBRES de los anclajes sin mover la curva
# de su sitio. Eso segundo es lo crítico: un margen que se suavizó tanto que se corrió 300 µm
# ya no está donde el profesional lo dibujó, y sobre una tolerancia de 200 µm eso es un
# defecto, no un acabado.

# El caso realista: anclajes cada ~2 mm siguiendo un cuello, con el temblor de pulso de quien
# hace clic. NO un zigzag de milímetros — eso no es una línea de margen, es otra curva.
rng = np.random.default_rng(3)
cuello = []
for k in range(24):
    ang = 2 * np.pi * k / 24
    lat = 0.02 * rng.standard_normal()          # ±0,2 mm de temblor sobre el ecuador
    p = np.array([R * np.cos(ang) * np.cos(lat), R * np.sin(ang) * np.cos(lat),
                  R * np.sin(lat)])
    cuello.append(int(np.argmin(np.linalg.norm(Ve - p, axis=1))))
cuello = list(dict.fromkeys(cuello))
lc = linea_margen(Ve, Fe, cuello, cerrada=True)
q_antes = quiebre(lc.puntos)

ls = suavizar_margen(lc, Ve, Fe)
q_desp = quiebre(ls.puntos)

# El giro se mide A ESCALA de 0,5 mm de arco, no punto a punto: una geodésica zigzaguea entre
# aristas por construcción. Ver el docstring de `quiebre()`, con las dos métricas descartadas.
ok(q_desp["max"] < q_antes["max"] * 0.8,
   "el suavizado redondea las esquinas de los anclajes",
   f"máx {q_antes['max']:.1f}° → {q_desp['max']:.1f}°  ·  medio {q_antes['medio']:.1f}° → "
   f"{q_desp['medio']:.1f}°")

# LA COMPROBACIÓN CRÍTICA: cuánto corre el margen, y que ESO ESTÉ ACOTADO.
#
# El temblor que se le metió a los anclajes es de ±200 µm, así que sacárselo mueve la curva
# ~200 µm por definición: el corrimiento y el ruido son la misma cantidad. Lo que hay que
# garantizar no es que sea chico, es que SATURE — que no siga creciendo con las iteraciones,
# porque entonces el suavizado se estaría llevando el margen de paseo.
corr = ls.procedencia["suavizado"]["corrimiento_max_mm"]
ok(corr < 0.25,
   f"informa cuánto corrió el margen, y queda en el orden del temblor que le sacó (±200 µm)",
   f"{corr*1000:.0f} µm con {ITERACIONES} iteraciones")

l80 = suavizar_margen(lc, Ve, Fe, iteraciones=80)
c80 = l80.procedencia["suavizado"]["corrimiento_max_mm"]
ok(c80 <= corr * 1.15,
   "y SATURA: ocho veces más iteraciones no lo llevan más lejos",
   f"{corr*1000:.0f} µm con {ITERACIONES} contra {c80*1000:.0f} µm con 80")

ok(ls.procedencia["suavizado"]["aviso_corrimiento"] == (corr > AVISO_CORRIMIENTO_MM),
   f"y levanta aviso si pasa los {AVISO_CORRIMIENTO_MM*1000:.0f} µm: un corrimiento grande "
   f"es la medida de un trazo tembloroso, y hay que verlo",
   f"aviso={ls.procedencia['suavizado']['aviso_corrimiento']}")

rs = np.linalg.norm(ls.puntos, axis=1)
ok(abs(rs - R).max() < 0.05,
   "sigue sobre la esfera: proyectar en CADA paso la mantiene pegada",
   f"radio entre {rs.min():.4f} y {rs.max():.4f} contra {R}")

ok(ls.cerrada and np.allclose(ls.puntos[0], ls.puntos[-1], atol=1e-9),
   "y sigue cerrada")

# LA COMPROBACIÓN QUE JUSTIFICA TAUBIN. Se corre el mismo suavizado con laplaciano puro —los
# dos pasos hacia adentro, sin el de vuelta con mu— y se compara cuánto encoge cada uno. Sin
# esto, "Taubin" sería una palabra en un comentario.
import trimesh as _tm  # noqa: E402
_m = _tm.Trimesh(Ve, Fe, process=False)
def _lap(P, n):
    P = np.array(P[:-1], float)
    for _ in range(n):
        for _ in range(2):
            P = np.asarray(_tm.proximity.closest_point(_m, _un_paso(P, LAMBDA, True))[0], float)
    return np.vstack([P, P[0]])
P_lap = _lap(lc.puntos, ITERACIONES)
largo_lap = float(np.linalg.norm(np.diff(P_lap, axis=0), axis=1).sum())
ok(ls.largo_mm > largo_lap,
   "con laplaciano puro encogería más: por eso el paso de vuelta con mu",
   f"Taubin {ls.largo_mm:.2f} mm contra laplaciano {largo_lap:.2f} mm (λ={LAMBDA}, μ={MU})")

# Una curva que ya era suave no se puede degradar.
lg = suavizar_margen(lm, Ve, Fe)
ok(abs(lg.largo_mm - lm.largo_mm) / lm.largo_mm < 0.02,
   "una curva que ya era suave no se degrada al suavizarla",
   f"{lm.largo_mm:.2f} → {lg.largo_mm:.2f} mm (círculo máximo {2*np.pi*R:.2f})")

# EL TOPE DE ITERACIONES SE HACE CUMPLIR. Está medido que por encima de ~300 el suavizado
# deja de converger y la curva se ALARGA (396,6 mm a 100 iteraciones, 460,9 a 1000). Pedir
# más tiene que ser un error explícito, no un resultado peor entregado en silencio.
try:
    suavizar_margen(lc, Ve, Fe, iteraciones=MAX_ITERACIONES + 1)
    ok(False, "pedir más iteraciones que el tope tendría que rechazarse")
except ValueError as e:
    ok("deja de converger" in str(e),
       f"pedir más de {MAX_ITERACIONES} iteraciones se rechaza y explica por qué",
       str(e)[:70] + "…")

# ══ PARTE 3 — sobre un escaneo intraoral real ════════════════════════════════════════════════
REAL = os.path.expanduser(
    "~/Desktop/SAAS/_rescate_investigacion/scan_ios/001_UpperJawScan.stl")
if not os.path.exists(REAL):
    print("AVISO  no está el escaneo real; se saltea la parte 3")
else:
    m = trimesh.load(REAL)
    grande = max(m.split(only_watertight=False), key=lambda c: len(c.faces))
    Vr, Fr = np.asarray(grande.vertices, float), np.asarray(grande.faces, np.int32)

    # Un anillo alrededor de un diente: se toma el vértice más alto (una cúspide) y se marcan
    # ocho puntos en un círculo a 4 mm, que es el orden de un cuello.
    cusp = Vr[np.argmax(Vr[:, 2])]
    anillo = []
    for k in range(8):
        ang = 2 * np.pi * k / 8
        objetivo = cusp + np.array([4.0 * np.cos(ang), 4.0 * np.sin(ang), -2.0])
        anillo.append(int(np.argmin(np.linalg.norm(Vr - objetivo, axis=1))))
    anillo = list(dict.fromkeys(anillo))

    t0 = time.time()
    lr = linea_margen(Vr, Fr, anillo, cerrada=True)
    dt = time.time() - t0
    ok(len(lr) > 0 and lr.largo_mm > 0,
       "sobre un escaneo intraoral real de 210.000 caras, devuelve curva",
       f"{len(anillo)} anclajes → {len(lr):,} puntos · {lr.largo_mm:.2f} mm · {dt:.2f} s")

    ok(dt < 5.0, "y lo hace rápido: se puede editar en vivo", f"{dt*1000:.0f} ms")

    # LA VERIFICACIÓN QUE IMPORTA: que la curva no se despegue de la superficie.
    sep = separacion_a_la_malla(lr.puntos, Vr, Fr)
    ok(sep["dentro_tolerancia"],
       f"y la curva queda SOBRE la superficie, dentro de los {TOLERANCIA_MM*1000:.0f} µm",
       f"máx {sep['max_mm']*1000:.1f} µm · media {sep['media_mm']*1000:.1f} µm")

    # Contraprueba: la poligonal RECTA entre los mismos anclajes sí se despega. Sirve para
    # saber que la comprobación de arriba mide algo y no pasa siempre.
    sep_recta = separacion_a_la_malla(Vr[anillo], Vr, Fr)
    dens = np.vstack([np.linspace(Vr[anillo[i]], Vr[anillo[(i+1) % len(anillo)]], 40)
                      for i in range(len(anillo))])
    sep_dens = separacion_a_la_malla(dens, Vr, Fr)
    ok(sep_dens["max_mm"] > sep["max_mm"] * 2,
       "y la comprobación MIDE algo: unir los mismos anclajes en recta se despega mucho más",
       f"recta {sep_dens['max_mm']*1000:.0f} µm contra geodésica {sep['max_mm']*1000:.1f} µm")

    # Y el suavizado sobre una superficie REAL —con troneras, surcos y un borde abierto—
    # tiene que seguir dejando la curva pegada. Sobre la esfera es fácil; acá la proyección
    # tiene dónde equivocarse.
    lrs = suavizar_margen(lr, Vr, Fr)
    sep_s = separacion_a_la_malla(lrs.puntos, Vr, Fr)
    ok(sep_s["dentro_tolerancia"],
       f"suavizada sobre el escaneo real, SIGUE dentro de los {TOLERANCIA_MM*1000:.0f} µm",
       f"máx {sep_s['max_mm']*1000:.1f} µm · corrió "
       f"{lrs.procedencia['suavizado']['corrimiento_max_mm']*1000:.0f} µm")

    q_r = quiebre(lr.puntos)
    q_rs = quiebre(lrs.puntos)
    ok(q_rs["max"] <= q_r["max"],
       "y no le agrega esquinas a una curva real",
       f"máx {q_r['max']:.1f}° → {q_rs['max']:.1f}°")

    # Anclajes en componentes distintas: tiene que negarse, no devolver una curva rara.
    # La isla se FABRICA en vez de buscar una en el escaneo: buscarla dejaba la comprobación
    # sin correr cuando el escaneo no tenía ninguna suficientemente grande, y una prueba que
    # se saltea sola es una prueba que no existe.
    isla = trimesh.creation.icosphere(subdivisions=1, radius=1.0)
    isla.apply_translation(Vr.mean(axis=0) + np.array([0.0, 0.0, 200.0]))
    Vt = np.vstack([Vr, np.asarray(isla.vertices, float)])
    Ft = np.vstack([Fr, np.asarray(isla.faces, np.int32) + len(Vr)])
    try:
        linea_margen(Vt, Ft, [anillo[0], len(Vr) + 1, anillo[1]], cerrada=True)
        ok(False, "anclajes en islas separadas tendrían que rechazarse, y no se rechazaron")
    except Exception as e:
        ok(True, "anclajes en componentes conexas distintas: se niega en vez de inventar curva",
           f"{type(e).__name__}: {str(e)[:70]}…")

# ══ AUTOCRUCES — la curva en ocho que «Margen» aprobaba ══════════════════════════════════
# Formas de valor conocido: un círculo y un lazo festoneado no se cruzan; un ocho se cruza UNA vez; dos anclajes
# permutados en un octógono (la curva va y vuelve) se cruzan. Contraprueba de las dos puntas.
t = np.linspace(0, 2 * np.pi, 180, endpoint=False)
circ = np.column_stack([4 * np.cos(t), 4 * np.sin(t), np.zeros_like(t)])
ok(autocruces(circ)["cruces"] == 0, "un círculo no se cruza", str(autocruces(circ)["cruces"]))
fest = np.column_stack([4 * np.cos(t), 3 * np.sin(t), 2.5 * np.cos(2 * t)])   # cresta proximal de un anterior
ok(autocruces(fest)["cruces"] == 0, "un margen festoneado (sube 5 mm a lo largo del eje) tampoco",
   str(autocruces(fest)["cruces"]))
ocho = np.column_stack([4 * np.sin(t), 4 * np.sin(t) * np.cos(t), 0.3 * np.cos(t)])
ok(autocruces(ocho)["cruces"] == 1, "un ocho se cruza una vez", str(autocruces(ocho)["cruces"]))
k = np.arange(8) * np.pi / 4
octo = np.column_stack([4 * np.cos(k), 4 * np.sin(k), np.zeros(8)])
octo[[2, 5]] = octo[[5, 2]]
ok(autocruces(octo)["cruces"] > 0, "dos anclajes fuera de orden: se cruza", str(autocruces(octo)["cruces"]))

# Y contra datos reales: el margen verdadero de TODO el banco (coronas y carillas) es un lazo simple. Si uno solo diera
# cruce, el criterio frenaría márgenes buenos.
import glob, json  # noqa: E402
B_ = os.path.expanduser("~/Desktop/datasets/banco_preparaciones")
vs = sorted(glob.glob(f"{B_}/casos/*/verdad.json") + glob.glob(f"{B_}/carillas/*/verdad.json"))
malos = [v for v in vs if autocruces(np.asarray(json.load(open(v))["margen_mm"], float))["cruces"]]
ok(len(vs) > 0 and not malos, f"los {len(vs)} márgenes verdaderos del banco no se cruzan",
   ", ".join(os.path.basename(os.path.dirname(m)) for m in malos[:5]) or "0 con cruce")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
