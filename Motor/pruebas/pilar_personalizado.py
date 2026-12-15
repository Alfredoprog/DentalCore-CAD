"""El pilar personalizado contra una escena de valor conocido.

La encía: una superficie alrededor de un agujero de radio 2,3 (el scanbody, un cilindro de ese radio de z = 0 a 10, metido
en el mismo escaneo), de altura 3 + 0,6·cos 2θ en el borde (festoneada: alta en mesial y distal, baja en vestibular y
lingual). El implante: plataforma en el origen, eje z. Ti-base Ø 3,5 × 4,5 con 0,03 de cemento y canal de 2,2; pilar de
7 × 6,4 con 0,5 subgingival, hombro 0,6, muñón de 5, 8° de convergencia y pared mínima 0,5.

Lo que se sabe sin el programa:
· la encía medida es 3 + 0,6·cos 2θ, y el margen 0,5 más abajo;
· el margen sigue la elipse: radio 3,5 en MD (θ = 0) y 3,2 en VL (θ = 90°);
· el ángulo de emergencia es atan((r_m − r_0)/h_m), con r_0 = 1,75 + 0,03 + 0,5;
· la pared más fina alrededor de la ti-base es la mínima declarada (está en el cuello, por construcción);
· el alojamiento y el canal están vacíos, y la pared alrededor llena.
Contrapruebas: sin fuente no se arma; sin sacar el scanbody la encía sale mal; con 11 mm de ancho el ángulo pasa los 30°
y avisa; con pared mínima 1,2 la pared del muñón no llega y avisa.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pilar_personalizado import SECTORES, Pilar, TiBase, altura_encia, disenar, marco  # noqa: E402

fallos = 0
BANCO = "medidas de banco de prueba, NO clínicas"


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


RH = 2.3


def escena(amp=0.6):
    """Encía polar alrededor del agujero (anillos finos junto al borde) + el scanbody, en una sola malla."""
    nt = 180
    rs = RH + np.concatenate([np.arange(0, 1.0, 0.05), np.linspace(1.0, 10.0, 30)])
    th = np.linspace(0, 2 * np.pi, nt, endpoint=False)
    R_, T_ = np.meshgrid(rs, th, indexing="ij")
    Z = 3 + amp * np.cos(2 * T_) * np.exp(-(R_ - RH) / 12.0)
    Vg = np.c_[(R_ * np.cos(T_)).ravel(), (R_ * np.sin(T_)).ravel(), Z.ravel()]
    F = []
    for i in range(len(rs) - 1):
        for j in range(nt):
            a, b = i * nt + j, i * nt + (j + 1) % nt
            c, d = a + nt, b + nt
            F += [[a, c, b], [b, c, d]]
    gum = trimesh.Trimesh(Vg, np.array(F), process=False)
    sb = trimesh.creation.cylinder(radius=RH, height=10, sections=96)
    sb.apply_translation([0, 0, 5])
    sb = sb.subdivide_to_size(0.3)
    return trimesh.util.concatenate([gum, sb]), sb


TB = TiBase(diametro_mm=3.5, alto_mm=4.5, holgura_mm=0.03, canal_tornillo_mm=2.2, fuente=BANCO)
PI = Pilar(ancho_md_mm=7.0, ancho_vl_mm=6.4, subgingival_mm=0.5, hombro_mm=0.6, alto_munon_mm=5.0,
           convergencia_grados=8.0, pared_minima_mm=0.5, fuente=BANCO)
escaneo, sb = escena()
SB = (np.asarray(sb.vertices), np.asarray(sb.faces))
th_s = (np.arange(SECTORES) + 0.5) / SECTORES * 2 * np.pi

# la encía medida, con y sin sacar el scanbody
R = marco([0, 0, 1], [1, 0, 0])
hg, _ = altura_encia(escaneo.vertices, np.zeros(3), R, SB)
esperada = 3 + 0.6 * np.cos(2 * th_s)
ok(np.abs(hg - esperada).max() < 0.06, "la encía medida es 3 + 0,6·cos 2θ (festoneada)", f"error máx {np.abs(hg - esperada).max():.3f} mm")
hg_mal, _ = altura_encia(escaneo.vertices, np.zeros(3), R, None)
ok(np.abs(hg_mal - esperada).max() > 0.5, "contraprueba: sin sacar el scanbody la encía sale mal (se mide su pared)",
   f"error máx {np.abs(hg_mal - esperada).max():.2f} mm")

r = disenar(escaneo.vertices, [0, 0, 0], [0, 0, 1], TB, PI, md=[1, 0, 0], scanbody=SB)
med = r["medidas"]
M = r["margen"]
ok(np.abs(M[:, 2] - (esperada - 0.5)).max() < 0.06, "el margen va 0,5 por debajo de la encía, siguiendo el festón",
   f"error máx {np.abs(M[:, 2] - (esperada - 0.5)).max():.3f}")
rad = np.hypot(M[:, 0], M[:, 1])
a, b = 3.5, 3.2
elipse = a * b / np.sqrt((b * np.cos(th_s)) ** 2 + (a * np.sin(th_s)) ** 2)
ok(np.abs(rad - elipse).max() < 1e-6 and abs(rad.max() - 3.5) < 0.01 and abs(rad.min() - 3.2) < 0.01,
   "el margen sigue la elipse 7 × 6,4 (3,5 en MD, 3,2 en VL)", f"{rad.min():.3f}–{rad.max():.3f}")
r0 = 1.75 + 0.03 + 0.5
ang = np.degrees(np.arctan2(elipse - r0, esperada - 0.5)).max()
ok(abs(med["angulo_emergencia_max_grados"] - ang) < 1.0, "el ángulo de emergencia es atan((r_m − r_0)/h_m)",
   f"{med['angulo_emergencia_max_grados']}° contra {ang:.1f}°")
ok(abs(med["pared_minima_medida_mm"] - 0.5) <= 0.06, "la pared más fina alrededor de la ti-base es la mínima (0,5)",
   f"{med['pared_minima_medida_mm']}")
ok(r["aprueba"] and med["cerrada"] and med["piezas"] == 1, "aprueba: cerrado, una pieza, sin avisos", f"{r['avisos']}")
P = trimesh.Trimesh(r["V"], r["F"])
hm_max = float(esperada.max() - 0.5)
prueba = np.array([[1.65, 0, 2.0], [2.05, 0, 2.0], [0, 0, hm_max + 4.0], [1.5, 0, hm_max + 4.0], [0, 2.6, 1.0], [0, 3.4, 1.0]])
dentro = P.contains(prueba)
ok(list(dentro) == [False, True, False, True, True, False],
   "el alojamiento (r < 1,78) y el canal (r < 1,1) vacíos; la pared llena; la emergencia termina en la elipse",
   str(dentro.tolist()))
ok(abs(P.vertices[:, 2].max() - (hm_max + 5.0)) < 0.1, "la tapa del muñón está 5 mm sobre el punto más alto del margen",
   f"{P.vertices[:, 2].max():.2f} contra {hm_max + 5.0:.2f}")

# la dirección MD sola: con la arcada (una franja larga en y) alrededor, x del marco sale ±y
franja = np.c_[np.random.default_rng(0).uniform(-1, 1, 2000), np.random.default_rng(1).uniform(-9, 9, 2000), np.zeros(2000)]
Rm = marco([0, 0, 1], None, franja)
ok(abs(abs(Rm[0, 1]) - 1) < 0.01, "sin MD pedida, sale de la arcada alrededor (la franja larga en y → MD = y)", f"{np.round(Rm[0], 3)}")

for fu in ("", "valor supuesto"):
    try:
        disenar(escaneo.vertices, [0, 0, 0], [0, 0, 1], TiBase(3.5, 4.5, 0.03, 2.2, fu), PI, md=[1, 0, 0], scanbody=SB)
        ok(False, f"contraprueba: ti-base con fuente «{fu}» no arma")
    except ValueError:
        ok(True, f"contraprueba: ti-base con fuente «{fu}» no arma")
r2 = disenar(escaneo.vertices, [0, 0, 0], [0, 0, 1], TB, Pilar(11.0, 6.4, 0.5, 0.6, 5.0, 8.0, 0.5, BANCO), md=[1, 0, 0], scanbody=SB)
ok(not r2["aprueba"] and any("emergencia" in x for x in r2["avisos"]),
   "contraprueba: con 11 mm de ancho el ángulo pasa los 30° y avisa", f"{r2['medidas']['angulo_emergencia_max_grados']}°")
r3 = disenar(escaneo.vertices, [0, 0, 0], [0, 0, 1], TB, Pilar(7.0, 6.4, 0.5, 0.6, 5.0, 8.0, 1.2, BANCO), md=[1, 0, 0], scanbody=SB)
ok(not r3["aprueba"] and any("pared" in x for x in r3["avisos"]),
   "contraprueba: con pared mínima 1,2 el muñón no la da y avisa", f"{r3['medidas']['pared_minima_medida_mm']}")

# EL PERFIL DE LA EMERGENCIA: r(t) = r0 + Δ·t + c·4t(1−t). A media altura (t = ½) el radio es r0 + Δ/2 + c. En MD (θ = 0)
# el margen está a 3,1 y Δ = 3,5 − 2,28 = 1,22: a z = 1,55 el radio es 2,89 recto, 2,69 con c = −0,2 y 3,09 con +0,2. En VL
# (θ = 90°) margen a 1,9, Δ = 0,92: a z = 0,95, 2,74 recto. El tope es Δ_min/4 = 0,23.


def radio_en(malla, direccion, z):
    """El radio exterior del pilar en esa dirección y altura, por bisección sobre «está adentro»."""
    lo, hi = 2.0, 4.5
    for _ in range(30):
        m = (lo + hi) / 2
        dentro = malla.contains([[m * direccion[0], m * direccion[1], z]])[0]
        lo, hi = (m, hi) if dentro else (lo, m)
    return (lo + hi) / 2


medidos = {}
for c in (0.0, -0.2, 0.2):
    rc = disenar(escaneo.vertices, [0, 0, 0], [0, 0, 1], TB,
                 Pilar(7.0, 6.4, 0.5, 0.6, 5.0, 8.0, 0.5, BANCO, curvatura_emergencia_mm=c), md=[1, 0, 0], scanbody=SB)
    Pc = trimesh.Trimesh(rc["V"], rc["F"])
    medidos[c] = (rc, radio_en(Pc, (1, 0), 1.55), radio_en(Pc, (0, 1), 0.95))
for c, nombre in ((0.0, "recto"), (-0.2, "cóncavo"), (0.2, "convexo")):
    rc, rx, ry = medidos[c]
    ex, ey = 2.28 + 0.61 + c, 2.28 + 0.46 + c
    ok(abs(rx - ex) < 0.05 and abs(ry - ey) < 0.05 and rc["medidas"]["perfil"] == nombre,
       f"perfil {nombre}: a media altura el radio es r0 + Δ/2 + c en MD y en VL",
       f"MD {rx:.3f} de {ex:.2f}, VL {ry:.3f} de {ey:.2f}")
ok(medidos[-0.2][1] < medidos[0.0][1] - 0.15 < medidos[0.2][1] - 0.3,
   "contraprueba: recto, cóncavo y convexo NO dan el mismo radio a media altura",
   f"{medidos[-0.2][1]:.2f} < {medidos[0.0][1]:.2f} < {medidos[0.2][1]:.2f}")
mc, m0 = medidos[-0.2][0], medidos[0.0][0]
ok(np.abs(mc["margen"] - m0["margen"]).max() < 1e-9
   and mc["medidas"]["angulo_emergencia_max_grados"] == m0["medidas"]["angulo_emergencia_max_grados"],
   "la curvatura no mueve el margen ni el ángulo de la cuerda (el del umbral)")
tg = np.degrees(np.arctan2(elipse - r0 + 0.8, esperada - 0.5)).max()
ok(abs(mc["medidas"]["angulo_tangente_max_grados"] - tg) < 1.0 and m0["medidas"]["angulo_tangente_max_grados"]
   == m0["medidas"]["angulo_emergencia_max_grados"],
   "la tangente más empinada es atan((Δ + 4|c|)/h_m); recta, igual a la cuerda",
   f"{mc['medidas']['angulo_tangente_max_grados']}° de {tg:.1f}°")
ok(mc["aprueba"] and mc["medidas"]["cerrada"] and mc["medidas"]["piezas"] == 1 and abs(mc["medidas"]["pared_minima_medida_mm"] - 0.5) <= 0.06,
   "cóncavo: cerrado, una pieza, la pared mínima sigue en el cuello", f"{mc['medidas']['pared_minima_medida_mm']}")
for c in (-0.3, 0.3):
    try:
        disenar(escaneo.vertices, [0, 0, 0], [0, 0, 1], TB,
                Pilar(7.0, 6.4, 0.5, 0.6, 5.0, 8.0, 0.5, BANCO, curvatura_emergencia_mm=c), md=[1, 0, 0], scanbody=SB)
        ok(False, f"contraprueba: curvatura {c:+} (más que Δ_min/4 = 0,23) se niega")
    except ValueError as e:
        ok("±0,23 mm" in str(e), f"contraprueba: curvatura {c:+} (más que Δ_min/4 = 0,23) se niega y dice el tope", str(e)[:90])

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
