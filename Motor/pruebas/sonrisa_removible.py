"""Pruebas de la sonrisa removible (`ferula.disenar` con `exterior`) — python3 pruebas/sonrisa_removible.py

La cáscara removible (clip-on) es una férula cuya cara de afuera es el ENCERADO donde el encerado deja más que el
espesor mínimo del material, y la cáscara mínima donde deja menos. Se verifica contra el diente analítico de la prueba
de la férula (cilindro r = 3 hasta z = 0, bulbo r = 3 + sen(πz/6) hasta z = 6, cúpula hasta z = 8: 1 mm de retención) y
un encerado de revolución 0,8 mm más grande en radio, cerrado (de z = −1 a una cúpula en z = 8,8).

Con separador 0,1 y espesor 0,5 (y mínimo 0,5), en el corte por el plano XZ:
  · z = 5: la base va a r = radio(5) + 0,1 = 3,6; el encerado a 4,3; la cáscara mínima a 4,16 (0,6 de distancia euclídea
    a una pared inclinada: más que 0,6 en horizontal) → afuera 4,3 (el encerado).
  · z = 3 (ecuador): base 4,1, encerado 4,8, mínima 4,6 → afuera 4,8.
  · z = 1 (en la retención, bloqueada): base 4,1 (el bloqueo es vertical bajo el ecuador), encerado 4,3, mínima 4,6
    → afuera 4,6: la cáscara sobresale del encerado 0,3.
  · arriba: base 8,1, encerado 8,8, mínima 8,6 → 8,8.
  · lo más que sobresale del encerado, lejos del borde (z > −1 + 0,5 + 2·paso): en z ≈ 0, encerado 3,8, mínima 4,6 → 0,8.
Contrapruebas: sin encerado la cara de afuera en z = 5 vuelve a la cáscara mínima (4,16); con un encerado más fino que el mínimo en todos
lados la cáscara sale igual que sin él; un encerado fuera de la arcada se rechaza; sin fuente no se diseña.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ferula import CotasFerula, disenar  # noqa: E402

fallos = 0
PASO = 0.1


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def radio(z):
    z = np.asarray(z, float)
    return np.where(z < 0, 3.0, np.where(z <= 6, 3.0 + np.sin(np.pi * z / 6),
                                         3.0 * np.sqrt(np.clip(1 - ((z - 6) / 2) ** 2, 0, 1))))


def revolucion(perfil, zs, n_t=128, cerrar_abajo=False):
    """Sólido de revolución de radio `perfil(z)`; la última fila debe tener radio 0 (la punta)."""
    ts = np.linspace(0, 2 * np.pi, n_t, endpoint=False)
    V = np.array([[perfil(z) * np.cos(t), perfil(z) * np.sin(t), z] for z in zs for t in ts])
    V[-n_t:, :2] = 0.0
    F = []
    for i in range(len(zs) - 1):
        for j in range(n_t):
            a, b = i * n_t + j, i * n_t + (j + 1) % n_t
            F += [[a, b, b + n_t], [a, b + n_t, a + n_t]]
    if cerrar_abajo:
        V = np.vstack([V, [[0, 0, zs[0]]]])
        c = len(V) - 1
        F += [[c, (j + 1) % n_t, j] for j in range(n_t)]
    return V, np.array(F)


ZS_D = np.r_[np.linspace(-6, 0, 31), np.linspace(0, 6, 121)[1:], 6 + 2 * np.sin(np.linspace(0, np.pi / 2, 40)[1:])]
V, F = revolucion(lambda z: float(radio(z)), ZS_D)


def r_enc(z, mas=0.8):
    if z <= 6:
        return float(radio(z)) + mas
    return (3.0 + mas) * np.sqrt(max(0.0, 1 - ((z - 6) / (2 + mas)) ** 2))


def encerado(mas=0.8):
    zs = np.r_[np.linspace(-1, 6, 141), 6 + (2 + mas) * np.sin(np.linspace(0, np.pi / 2, 50)[1:])]
    return revolucion(lambda z: r_enc(z, mas), zs, cerrar_abajo=True)


borde = np.array([[3.0 * np.cos(t), 3.0 * np.sin(t), -1.0] for t in np.linspace(0, 2 * np.pi, 48, endpoint=False)])
FU = "arnés: valores de prueba, NO clínicos"


def cotas(**k):
    base = dict(separador_mm=0.1, retencion_mm=0.0, espesor_oclusal_mm=0.5, espesor_periferico_mm=0.5,
                impronta_mm=0.0, espesor_minimo_mm=0.5, fuente=FU)
    return CotasFerula(**{**base, **k})


def corte(r, z):
    Vm = r["vertices"]
    cerca = (np.abs(Vm[:, 2] - z) < PASO * 0.75) & (np.abs(Vm[:, 1]) < 0.4) & (Vm[:, 0] > 0)
    x = np.hypot(Vm[cerca, 0], Vm[cerca, 1])
    return (float(x.min()), float(x.max())) if len(x) else (None, None)


def cima(r):
    Vm = r["vertices"]
    c = np.hypot(Vm[:, 0], Vm[:, 1]) < 0.3
    return float(Vm[c, 2].min()), float(Vm[c, 2].max())


def corrido(z, d):
    """El radio, a la altura z, de la superficie a distancia euclídea d del diente (por arriba del ecuador, donde no
    hay bloqueo): en una pared inclinada es más que radio(z) + d en horizontal."""
    zz = np.linspace(-1, 8, 90001)
    rr = radio(zz)
    lo, hi = float(radio(z)), float(radio(z)) + 3 * d
    for _ in range(60):
        r_ = (lo + hi) / 2
        lo, hi = (r_, hi) if np.hypot(rr - r_, zz - z).min() < d else (lo, r_)
    return (lo + hi) / 2


TOL = 0.03
R5 = corrido(5.0, 0.6)          # la cáscara mínima en z = 5, sin encerado (≈ 4,16)
# ══ 1. CON EL ENCERADO ══
r = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado()])
ok(r["estanca"], "la cáscara es estanca", str(r["estanca"]))
for z, adentro, afuera, que in ((5.0, 3.6, 4.3, "el encerado"), (3.0, 4.1, 4.8, "el encerado")):
    a, b = corte(r, z)
    ok(a is not None and abs(a - adentro) <= TOL and abs(b - afuera) <= TOL,
       f"en z = {z}: base {adentro}, afuera {afuera} ({que})", f"{a} / {b}")
# en z = 1 la base está frente al BLOQUEO, no al diente: sale de la distancia binaria al bloqueado, que pierde hasta
# medio vóxel (la misma tolerancia que la prueba de la férula, ahí ±0,15 a paso 0,2). La pared se mantiene: la cara de
# afuera es la cáscara mínima, a 0,5 de esa base, y no el encerado (que deja 0,2)
a, b = corte(r, 1.0)
ok(a is not None and abs(a - 4.1) <= PASO / 2 + 0.005 and abs((b - a) - 0.5) <= TOL and b > r_enc(1.0) + 0.2,
   "en z = 1 (retención bloqueada): base 4,1 a medio vóxel, la cara de afuera a 0,5 de ella y no en el encerado (4,3)",
   f"{a} / {b}")
lo, hi = cima(r)
ok(abs(lo - 8.1) <= TOL and abs(hi - 8.8) <= TOL, "arriba: base 8,1 y afuera 8,8 (el encerado)", f"{lo:.3f} / {hi:.3f}")
e = r["encerado"]
ok(e is not None and abs(e["sobresale_max_mm"] - 0.8) <= 0.05,
   "lo más que la cáscara sobresale del encerado es 0,8 (en z ≈ 0, encerado 3,8 contra 4,6)",
   str(e and e["sobresale_max_mm"]))
ok(e is not None and e["copia_p95_mm"] <= 0.02,
   "donde manda el encerado, la cara de afuera lo copia (p95 de la distancia)", str(e and e["copia_p95_mm"]))
ok(r["espesor"]["min_mm"] >= 0.5 - 0.03, "el espesor no baja del mínimo (0,5)", f"{r['espesor']['min_mm']:.3f}")

# ══ 2. CONTRAPRUEBAS ══
r0 = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO)
a, b = corte(r0, 5.0)
ok(b is not None and abs(b - R5) <= TOL, f"sin encerado, en z = 5 la cara de afuera vuelve a la cáscara mínima ({R5:.3f})", f"{b}")
b0 = b
ok(r0.get("encerado") is None, "sin encerado no se informa el encerado", str(r0.get("encerado")))
rf = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado(0.3)])
a, b = corte(rf, 5.0)
ok(b is not None and abs(b - b0) <= 0.01 and rf["encerado"]["copia_p95_mm"] is None,
   "con un encerado más fino que el mínimo en todos lados (0,3 < 0,1 + 0,5), la cáscara sale como sin él", f"{b}")
Vl, Fl = encerado()
try:
    disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[(Vl + [40, 0, 0], Fl)])
    ok(False, "un encerado fuera de la arcada se rechaza")
except ValueError as ex:
    ok("encerado" in str(ex), "un encerado fuera de la arcada se rechaza", str(ex))
try:
    disenar(V, F, [0, 0, 1], borde, cotas(fuente=" "), paso_mm=PASO, exterior=[encerado()])
    ok(False, "sin fuente no se diseña")
except ValueError as ex:
    ok("fuente" in str(ex), "sin fuente no se diseña", str(ex)[:60])

# ══ 3. EL BORDE PROPUESTO SIGUE AL ENCERADO ══
# Con el encerado entero (la pieza cubre todo el diente), cada punto del borde tiene encerado a menos de
# ALCANCE_ENCERADO_MM en planta (su ecuador está 1 mm afuera del borde cervical), y su fondo cerrado está en z = −1: todo el borde baja a −1. Sin encerado queda a
# 2 mm bajo la envolvente de las cúspides (la cima del diente es 8).
from ferula import borde_propuesto, PENDIENTE_BORDE_ENCERADO
bp0 = borde_propuesto(V, F, [0, 0, 1], 2.0)
bp1 = borde_propuesto(V, F, [0, 0, 1], 2.0, encerado=[Vl])
z0, z1 = bp0["borde"][:, 2], bp1["borde"][:, 2]
ok(z0.min() > 3.0 and bp0["bajados_por_el_encerado"] == 0, "sin encerado el borde queda arriba (2 mm bajo las cúspides)",
   f"{z0.min():.2f}")
ok(np.abs(z1 - Vl[:, 2].min()).max() < 1e-6 and bp1["bajados_por_el_encerado"] == len(z1),
   "con el encerado entero, todo el borde baja a su borde cervical (z = −1)", f"{z1.min():.3f} a {z1.max():.3f}")
# Un encerado de un solo costado (una esfera de radio 1 pegada a la cara, con su fondo en z = 1,5): ahí el borde baja a
# 1,5 y a los costados vuelve a la profundidad declarada en rampa, sin escalones de más de PENDIENTE por mm.
import trimesh
esf = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
cz = 2.5
Ve = esf.vertices + [float(radio(cz)) + 0.6, 0.0, cz]
bp2 = borde_propuesto(V, F, [0, 0, 1], 2.0, encerado=[Ve])
z2 = bp2["borde"][:, 2]
# los puntos del borde van cada 1 mm A LO LARGO del contorno (la cuerda en planta es un poco menos)
paso_b = 1.0
dz = np.abs(np.diff(z2))
# el contorno sale de una grilla de 0,3 mm y queda hasta media celda afuera del contorno del encerado: el vértice del
# polo puede caer apenas fuera del alcance, y entonces manda la primera fila de vértices, 0,04 mm más arriba
ok(0 <= z2.min() - Ve[:, 2].min() < 0.05, "con un encerado de un costado, el borde baja hasta su fondo (1,5; la primera fila de vértices a 0,04)", f"{z2.min():.3f}")
ok((dz <= PENDIENTE_BORDE_ENCERADO * paso_b + 1e-6).all(), "y vuelve en rampa: ningún escalón pasa la pendiente (2 mm por mm)",
   f"{dz.max():.2f}")
ok(np.isclose(z2.max(), z0.max(), atol=0.05) and 0 < bp2["bajados_por_el_encerado"] < len(z2),
   "lejos del encerado el borde no cambia", f"{z2.max():.2f} contra {z0.max():.2f}")

# ══ 4. EL CHOQUE CON EL ANTAGONISTA, EN LA MORDIDA ESCANEADA ══
# Un antagonista plano con su cara de abajo en z = 8,5: la sonrisa llega a 8,8 (la cúpula del encerado), así que entra
# 0,3 donde la cúpula pasa 8,5: r < 3,8·√(1 − (2,5/2,8)²) = 1,712, 9,2 mm². Para que entre, la mordida se abre 0,3 (con
# impronta 0). Con el plano a 9,0 no choca (hueco 0,2); sin encerado la cáscara mínima llega a 8,6 y también choca,
# pero el aviso es de la sonrisa: no sale
def placa(z):
    b_ = trimesh.creation.box(extents=[20, 20, 2])
    b_.apply_translation([0, 0, z + 1])
    return np.asarray(b_.vertices), np.asarray(b_.faces)
rc = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado()], antagonista=placa(8.5))
mo = rc["antagonista"]["en_mordida"]
r_ch = 3.8 * np.sqrt(1 - (2.5 / 2.8) ** 2)
ok(abs(mo["hueco_min_mm"] + 0.3) <= 0.02 and abs(mo["area_que_choca_mm2"] - np.pi * r_ch ** 2) <= 2 * np.pi * r_ch * PASO / 2,
   "la sonrisa contra un plano a 8,5: entra 0,3 en el disco de radio 1,71 (9,2 mm², a medio vóxel de perímetro)",
   f"{mo}")
ok(abs(rc["antagonista"]["apertura_mm"] - 0.3) <= 0.02 and any("la sonrisa choca" in x for x in rc["avisos"]),
   "para que entre la mordida se abre 0,3, y lo avisa", f"{rc['antagonista']['apertura_mm']:.3f} · {[x[:60] for x in rc['avisos'] if 'sonrisa' in x]}")
rl = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado()], antagonista=placa(9.0))
ml = rl["antagonista"]["en_mordida"]
ok(abs(ml["hueco_min_mm"] - 0.2) <= 0.02 and ml["columnas_que_chocan"] == 0 and not any("la sonrisa choca" in x for x in rl["avisos"]),
   "contraprueba: con el plano a 9,0 no choca (hueco 0,2) y no avisa", f"{ml}")
rs = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, antagonista=placa(8.5))
ok(rs["antagonista"]["en_mordida"]["hueco_min_mm"] < 0 and not any("la sonrisa choca" in x for x in rs["avisos"]),
   "contraprueba: sin encerado la férula también toca el plano, pero el aviso de la sonrisa no sale",
   f"{rs['antagonista']['en_mordida']}")

# ══ 5. CORTAR EL ENCERADO CONTRA EL ANTAGONISTA (en vez de abrir la mordida) ══
# Plano a 8,7: el encerado (8,8) se corta a 8,7 donde lo pasa, el disco de radio 3,8·√(1 − (2,7/2,8)²) = 1,007 (3,19 mm²),
# hasta 0,1; la cáscara mínima (8,6) no choca: la mordida no se abre y la sonrisa no pasa de 8,7. Plano a 8,5: el
# encerado se corta, pero la cáscara mínima (8,6) choca igual 0,1: la mordida se abre 0,1 y lo dice.
# Contraprueba: con «abrir», el plano a 8,7 abre 0,1 y no corta nada
rk = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado()], antagonista=placa(8.7),
             contra_antagonista="cortar")
ck = rk["antagonista"]["cortado"]
r_k = 3.8 * np.sqrt(1 - (2.7 / 2.8) ** 2)
ok(ck is not None and abs(ck["mm_max"] - 0.1) <= 0.02 and abs(ck["area_mm2"] - np.pi * r_k ** 2) <= 2 * np.pi * r_k * PASO / 2 + PASO ** 2,
   "cortar contra un plano a 8,7: el encerado baja hasta 0,1 en el disco de radio 1,01 (3,19 mm²)", f"{ck}")
ok(rk["antagonista"]["apertura_mm"] <= 0.01 and float(rk["vertices"][:, 2].max()) <= 8.7 + 0.02,
   "la mordida no se abre y la sonrisa no pasa del antagonista (z ≤ 8,7)",
   f"apertura {rk['antagonista']['apertura_mm']:.3f} · z máx {float(rk['vertices'][:, 2].max()):.3f}")
ok(any("se cortó contra él" in x for x in rk["avisos"]) and not any("se abre" in x for x in rk["avisos"]),
   "lo avisa (cortó, sin abrir)", f"{[x[:70] for x in rk['avisos'] if 'sonrisa' in x]}")
ok(rk["aprueba"] and rk["espesor"]["bajo_minimo"] == 0, "y aprueba, sin nada bajo el espesor mínimo",
   f"{rk['espesor']['bajo_minimo']} · {rk['avisos']}")
rk5 = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado()], antagonista=placa(8.5),
              contra_antagonista="cortar")
ok(abs(rk5["antagonista"]["apertura_mm"] - 0.1) <= 0.02 and rk5["antagonista"]["cortado"]["minimo_choca_mm"] > 0.08
   and any("choca igual" in x for x in rk5["avisos"]),
   "contra un plano a 8,5 la cáscara mínima (8,6) choca igual: la mordida se abre 0,1 y lo dice",
   f"{rk5['antagonista']['apertura_mm']:.3f} · {rk5['antagonista']['cortado']}")
ra = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado()], antagonista=placa(8.7))
ok(abs(ra["antagonista"]["apertura_mm"] - 0.1) <= 0.02 and ra["antagonista"]["cortado"] is None,
   "contraprueba: con «abrir» el plano a 8,7 abre 0,1 y no corta", f"{ra['antagonista']['apertura_mm']:.3f}")
# ADAPTAR contra el plano a 8,7: la cúpula baja entera (no se aplana): lo más alto queda en 8,7, la mordida no se abre,
# y en vez de una meseta de 3,19 mm² a 8,7 (el corte) queda una punta: a menos de 0,01 del plano, < 1 mm²; y alrededor
# también bajó (a r = 1,5 la cúpula está más baja que la original, en el corte no)
def alto_en(r_, rad):
    v_ = r_["vertices"]
    rr = np.hypot(v_[:, 0], v_[:, 1])
    sel = np.abs(rr - rad) < 0.15
    return float(v_[sel, 2].max()) if sel.any() else float("nan")
rd = disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado()], antagonista=placa(8.7),
             contra_antagonista="adaptar")
vd = rd["vertices"]
meseta = lambda r_: float(np.pi * (np.hypot(r_["vertices"][:, 0], r_["vertices"][:, 1])[r_["vertices"][:, 2] > 8.69].max(initial=0.0)) ** 2)
ok(rd["antagonista"]["apertura_mm"] <= 0.01 and float(vd[:, 2].max()) <= 8.7 + 0.02 and rd["espesor"]["bajo_minimo"] == 0,
   "adaptar contra un plano a 8,7: no abre, no pasa del plano, nada bajo el mínimo", f"z máx {float(vd[:, 2].max()):.3f}")
ok(meseta(rd) < 1.0 < meseta(rk), "y no queda una meseta: lo que toca el plano es una punta (< 1 mm²; el corte deja 3,2)",
   f"adaptar {meseta(rd):.2f} mm² · cortar {meseta(rk):.2f} mm²")
ok(alto_en(rd, 1.5) < alto_en(rk, 1.5) - 0.03, "alrededor también bajó (a r = 1,5, más bajo que con el corte)",
   f"adaptar {alto_en(rd, 1.5):.3f} · cortar {alto_en(rk, 1.5):.3f}")
ok(any("bajó en degradé" in x for x in rd["avisos"]), "y lo avisa", f"{[x[:80] for x in rd['avisos'] if 'sonrisa' in x]}")
try:
    disenar(V, F, [0, 0, 1], borde, cotas(), paso_mm=PASO, exterior=[encerado()], antagonista=placa(8.7), contra_antagonista="x")
    ok(False, "contraprueba: un modo que no existe se rechaza")
except ValueError:
    ok(True, "contraprueba: un modo que no existe se rechaza")

print("TODO OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
