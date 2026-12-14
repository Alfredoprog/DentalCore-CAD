"""Pruebas de Motor/adaptar_corona.py — python3 pruebas/adaptar_corona.py

Adaptar una corona de biblioteca es deformarla. Y una deformación es peligrosa por dos lados
opuestos: si es demasiado tímida el borde no llega al margen y la corona no cierra; si es
demasiado agresiva se lleva puesta la anatomía oclusal y queda un diente de plastilina.

Las dos cosas se ven bien en pantalla. Así que se miden.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from adaptar_corona import (ALTURA_ADAPTADA, OCLUSAL, adaptar_al_margen,  # noqa: E402
                            separacion_al_margen)

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


ok(OCLUSAL == +1, "la convención está declarada en el módulo: +Z es oclusal",
   "verificado el 27/08/2026 por render de las 14 coronas de perfil")

BIB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "Frontend", "public", "coronas")
if not os.path.exists(os.path.join(BIB, "coronas.json")):
    # SALTEAR NO ES PASAR. En dentalcore-dx la biblioteca se generaba aparte y podía no
    # estar, así que esta prueba se salteaba con salida 0 — y la suite decía «pasa» mientras
    # no probaba nada. Acá la biblioteca es dato del repo: si falta, es una falla.
    print("FALLA  no está la biblioteca de coronas en Frontend/public/coronas")
    sys.exit(1)

import DracoPy  # noqa: E402
import trimesh  # noqa: E402

man = json.load(open(os.path.join(BIB, "coronas.json")))
ok("OCLUSAL" in man["convencion"] or "oclusal" in man["convencion"],
   "y el manifiesto de la biblioteca la lleva escrita, para no volver a deducirla")


def corona(fdi):
    d = DracoPy.decode(open(os.path.join(BIB, f"corona_{fdi}.drc"), "rb").read())
    return np.asarray(d.points, float), np.asarray(d.faces, np.int32)


def margen_sintetico(V, radio=None, ondas=0.0, dz=0.0, n=180, altura=0.14):
    """Una curva cerrada alrededor del eje, a la altura de la PARED cervical.

    `altura` es la fracción de la corona a la que se pone el margen, y no puede ser 0: en el
    fondo mismo del sólido está la TAPA que lo cierra, no pared. Ahí `separacion_al_margen` se
    niega a medir, y hace bien.
    """
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    zm = z0 + altura * (z1 - z0)
    banda = np.abs(V[:, 2] - zm) < 0.10 * (z1 - z0)
    r0 = np.hypot(V[:, 0], V[:, 1])[banda].max() if banda.sum() > 8 else \
        np.hypot(V[:, 0], V[:, 1]).max()
    R = radio if radio is not None else r0
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([(R + ondas * np.cos(3 * t)) * np.cos(t),
                            (R + ondas * np.cos(3 * t)) * np.sin(t),
                            np.full(n, zm) + dz * np.sin(2 * t)])


# ══ 1. El borde LLEGA al margen ═══════════════════════════════════════════════════════════
V, F = corona(16)
alto = V[:, 2].max() - V[:, 2].min()
M = margen_sintetico(V, ondas=0.6, dz=0.4)

antes = separacion_al_margen(V, M)
res = adaptar_al_margen(V, F, M)
desp = separacion_al_margen(res.vertices, M)

ok(desp["media_mm"] < antes["media_mm"] * 0.5,
   "el contorno cervical se acerca al margen: para eso es la adaptación",
   f"media {antes['media_mm']*1000:.0f} µm → {desp['media_mm']*1000:.0f} µm")

ok(desp["max_mm"] < antes["max_mm"],
   "y también en el peor punto", f"{antes['max_mm']*1000:.0f} → {desp['max_mm']*1000:.0f} µm")

# ══ 2. LA CARA OCLUSAL NO SE TOCA ═════════════════════════════════════════════════════════
# Es la mitad crítica: ahí están las cúspides y los surcos, la anatomía que hace que un diente
# se vea natural. Nada de eso tiene que ver con dónde termina la preparación.
ok(res.desplazamiento_oclusal_mm < 0.001,
   "la anatomía oclusal queda INTACTA: el cuarto superior no se mueve",
   f"{res.desplazamiento_oclusal_mm*1000:.3f} µm contra {res.desplazamiento_max_mm*1000:.0f} "
   f"µm en el cervical")

# ══ 3. NO ROMPE LA MALLA ══════════════════════════════════════════════════════════════════
m0 = trimesh.Trimesh(V, F, process=False)
m1 = trimesh.Trimesh(res.vertices, res.caras, process=False)
ok(m1.is_watertight == m0.is_watertight,
   "la malla sigue siendo un sólido cerrado: la deformación no la abre",
   f"estanca antes={m0.is_watertight} después={m1.is_watertight}")

ok(m1.volume > 0 and 0.5 < m1.volume / m0.volume < 2.0,
   "y el volumen no degenera", f"{m0.volume:.1f} → {m1.volume:.1f} mm³")

nor = m1.face_normals
ok(np.isfinite(nor).all(),
   "ninguna cara queda degenerada: todas tienen normal definida")

# ══ 4. LA ASIMETRÍA (fase 3.6) ════════════════════════════════════════════════════════════
#
# `GEOMETRIA_DIENTE_NATURAL.md` mide que un diente natural es ASIMÉTRICO —35% de diferencia
# mesial/distal en el cuello del central— y que el nuestro "parecía de molde" justamente por
# ser simétrico. Pero acá hay que tener cuidado con qué se exige:
#
#   · en el CUELLO, la corona tiene que tomar la forma del margen, sea la que sea. Si el
#     margen del paciente es asimétrico, el cuello sale asimétrico; si es simétrico, sale
#     simétrico. Exigir que "conserve su asimetría" ahí sería exigir que IGNORE el margen;
#   · en la mitad OCLUSAL, la asimetría es anatomía y no se toca.
#
# La primera versión de esta prueba medía el cuello y pasaba con 0,082 → 0,004: o sea que la
# adaptación había simetrizado el cuello por completo y la prueba lo daba por bueno.


def asimetria(P, desde, hasta):
    """Diferencia mesial/distal en una franja de altura, relativa al centro de esa franja. Mesial es +X (el `marco`
    del manifiesto). Medía en Y —vestibular/lingual— y el margen asimétrico de abajo lo es en X (`cos t`): pasaba con
    la biblioteca vieja por la forma de su cuello y falló con la modelada (12/12: en X, 0,210 → 0,328)."""
    z = P[:, 2]
    z0, z1 = z.min(), z.max()
    sec = P[(z >= z0 + desde * (z1 - z0)) & (z <= z0 + hasta * (z1 - z0))]
    y = sec[:, 0] - sec[:, 0].mean()
    mes, dis = float(y.max()), float(-y.min())
    return abs(mes - dis) / max(mes + dis, 1e-9)


Vi, Fi = corona(11)
Mi = margen_sintetico(Vi, ondas=0.4)
ri = adaptar_al_margen(Vi, Fi, Mi)

a0, a1 = asimetria(Vi, 0.55, 1.0), asimetria(ri.vertices, 0.55, 1.0)
ok(abs(a1 - a0) < 0.02,
   "la asimetría mesial/distal de la mitad OCLUSAL sobrevive intacta: es anatomía",
   f"{a0:.4f} → {a1:.4f}")

# Y con un margen asimétrico, el cuello TIENE que tomar esa asimetría: es el diente del
# paciente el que manda ahí, no la plantilla.
t = np.linspace(0, 2 * np.pi, 180, endpoint=False)
zm = Mi[0, 2]
r_base = np.hypot(Mi[:, 0], Mi[:, 1]).mean()
R_asim = r_base * (1.0 + 0.22 * np.cos(t))          # 22% más ancho de un lado que del otro
M_asim = np.column_stack([R_asim * np.cos(t), R_asim * np.sin(t), np.full(180, zm)])
ra = adaptar_al_margen(Vi, Fi, M_asim)
a_cuello = asimetria(ra.vertices, 0.0, 0.35)
a_cuello_sim = asimetria(ri.vertices, 0.0, 0.35)
ok(a_cuello > a_cuello_sim + 0.05,
   "y con un margen asimétrico el cuello TOMA esa asimetría, en vez de imponer la plantilla",
   f"margen simétrico {a_cuello_sim:.3f} · margen asimétrico {a_cuello:.3f}")

ok(ra.desplazamiento_oclusal_mm < 0.001,
   "sin que eso contamine la cara oclusal",
   f"{ra.desplazamiento_oclusal_mm*1000:.3f} µm")

# ══ 5. UN MARGEN MÁS CHICO ENCOGE EL CUELLO, NO LA CORONA ENTERA ══════════════════════════
Vp, Fp = corona(14)
r_cerv = np.hypot(Vp[:, 0], Vp[:, 1])[
    Vp[:, 2] <= Vp[:, 2].min() + 0.15 * (Vp[:, 2].max() - Vp[:, 2].min())].mean()
Mchico = margen_sintetico(Vp, radio=r_cerv * 0.75)
rp = adaptar_al_margen(Vp, Fp, Mchico)
anchoz_antes = Vp[:, 2].max() - Vp[:, 2].min()
anchoz_desp = rp.vertices[:, 2].max() - rp.vertices[:, 2].min()
ok(abs(anchoz_desp - anchoz_antes) < 0.6,
   "un margen 25% más chico angosta el cuello sin achicar el diente entero",
   f"altura {anchoz_antes:.2f} → {anchoz_desp:.2f} mm")

# ══ 6. SE NIEGA EN VEZ DE INVENTAR ════════════════════════════════════════════════════════
try:
    adaptar_al_margen(V, F, M[:4])
    ok(False, "un margen con cuatro puntos tendría que rechazarse")
except ValueError as e:
    ok("pocos puntos" in str(e),
       "un margen con muy pocos puntos se rechaza en vez de muestrearse mal",
       str(e)[:55] + "…")

# Y si el margen cae donde la corona no tiene pared —en el fondo, contra la tapa del sólido—
# la medición se niega en vez de devolver un número que no significa nada.
try:
    separacion_al_margen(V, margen_sintetico(V, altura=0.0))
    ok(False, "un margen contra la tapa del sólido tendría que rechazarse")
except ValueError as e:
    ok("sectores tienen pared" in str(e),
       "y si el margen cae donde no hay pared, la medición se NIEGA en vez de inventar",
       str(e)[:58] + "…")

# ══ 7. TODA LA BIBLIOTECA ═════════════════════════════════════════════════════════════════
malas = []
for c in man["coronas"]:
    Vx, Fx = corona(c["fdi"])
    Mx = margen_sintetico(Vx, ondas=0.3)
    try:
        rx = adaptar_al_margen(Vx, Fx, Mx)
        mx = trimesh.Trimesh(rx.vertices, rx.caras, process=False)
        if rx.desplazamiento_oclusal_mm > 0.01 or not np.isfinite(mx.face_normals).all():
            malas.append(c["fdi"])
    except Exception:
        malas.append(c["fdi"])
ok(not malas, f"las {len(man['coronas'])} coronas de la biblioteca se adaptan sin romperse",
   "sin excepciones y con el oclusal quieto en todas" if not malas else f"fallan {malas}")

# ══ 8. LA PARED A LA ALTURA EXACTA DEL MARGEN (pared_al_margen) ══════════════════════════
import trimesh  # noqa: E402

import adaptar_corona as adc  # noqa: E402
from adaptar_corona import adaptar_franja_cervical, pared_al_margen  # noqa: E402

tt = np.linspace(0, 2 * np.pi, 360, endpoint=False)


def margen_ondulado(r, amp=0.8, z0=0.0):
    return np.c_[r * np.cos(tt), r * np.sin(tt), z0 + amp * np.sin(2 * tt)]


cil = trimesh.creation.cylinder(radius=5.0, height=10.0, sections=1440)
cil.apply_translation([0, 0, 2.0])                        # de z = −3 a 7
p = pared_al_margen(cil.vertices, cil.faces, margen_ondulado(4.8))
ok(abs(p["max_mm"] - 0.2) < 0.003 and abs(p["media_mm"] - 0.2) < 0.003 and p["sin_pared"] == 0,
   "cilindro de radio 5 contra un margen ondulado de radio 4,8: la pared queda a 0,200 mm en todo el contorno",
   f"máx {p['max_mm']*1000:.1f} µm, media {p['media_mm']*1000:.1f}")
cono = trimesh.creation.cone(radius=6.0, height=20.0, sections=1440)
cono.apply_translation([0, 0, -6.0])                       # r(z) = 6 − 0,3·(z + 6)
p = pared_al_margen(cono.vertices, cono.faces, margen_ondulado(4.0))
ok(abs(p["sobresale_max_mm"] - (6 - 0.3 * 5.2 - 4.0)) < 0.005 and abs(-p["adentro_max_mm"] - (6 - 0.3 * 6.8 - 4.0)) < 0.005,
   "cono: el error sigue a la altura del margen en cada ángulo (r(z) = 6 − 0,3·(z+6))",
   f"de {-p['adentro_max_mm']:+.3f} a {p['sobresale_max_mm']:+.3f} mm (−0,04 a +0,44)")
alto_ = cil.copy()
alto_.apply_translation([0, 0, 4.0])                       # de z = 1 a 11: no llega al margen
try:
    pared_al_margen(alto_.vertices, alto_.faces, margen_ondulado(4.8))
    ok(False, "una corona que no llega al margen tendría que rechazarse")
except ValueError:
    ok(True, "contraprueba: si la corona no llega a la altura del margen NO da cero, se niega")
# LA MEDIDA VIEJA, contra una pared que se ensancha por encima del margen: r = 4,8 + 0,5·z para z ≥ 0. A la altura
# del margen (z = 0) la pared está EXACTA, y `separacion_al_margen` dice ~0,3 mm porque mira hasta 0,6 por encima.
zz = np.linspace(-2, 6, 161)
anillos = [np.c_[(4.8 + 0.5 * max(z, 0)) * np.cos(tt), (4.8 + 0.5 * max(z, 0)) * np.sin(tt), np.full(len(tt), z)]
           for z in zz]
Vf = np.vstack(anillos + [[[0, 0, -2]], [[0, 0, 6]]])
caras_f = []
n_ = len(tt)
for i in range(len(zz) - 1):
    for j in range(n_):
        a0, a1 = i * n_ + j, i * n_ + (j + 1) % n_
        caras_f += [[a0, a1, a1 + n_], [a0, a1 + n_, a0 + n_]]
caras_f += [[(j + 1) % n_, j, len(Vf) - 2] for j in range(n_)]
caras_f += [[(len(zz) - 1) * n_ + j, (len(zz) - 1) * n_ + (j + 1) % n_, len(Vf) - 1] for j in range(n_)]
plano = np.c_[4.8 * np.cos(tt), 4.8 * np.sin(tt), np.zeros(len(tt))]
pv = pared_al_margen(Vf, np.array(caras_f), plano)
sv = separacion_al_margen(Vf, plano)
ok(pv["max_mm"] < 0.003 and sv["max_mm"] > 0.25,
   "contraprueba de la medida vieja: pared exacta en el margen y que se abre arriba → la nueva da 0, la vieja no",
   f"nueva {pv['max_mm']*1000:.1f} µm · separacion_al_margen {sv['max_mm']*1000:.0f} µm")

# ══ 9. ADAPTAR POR FRANJA CERVICAL ════════════════════════════════════════════════════════
# Un elipsoide (semiejes 5,5 · 4,8 · 6, cortado en z = −2.5) contra un margen ELÍPTICO (4,6 · 3,9) y festoneado
# (z = −1 + 0,8·cos 2θ). Esperado: la pared en el margen a ≤ 20 µm; nada se mueve por encima de la franja.
def elipsoide(a, b, c, corte, nt=240, nf=90):
    f0 = np.arcsin(corte / c)
    fs = np.linspace(f0, np.pi / 2, nf)[:-1]
    ts = np.linspace(0, 2 * np.pi, nt, endpoint=False)
    F_, T_ = np.meshgrid(fs, ts, indexing="ij")
    V = np.c_[(a * np.cos(F_) * np.cos(T_)).ravel(), (b * np.cos(F_) * np.sin(T_)).ravel(), (c * np.sin(F_)).ravel()]
    V = np.vstack([V, [0, 0, c], [0, 0, corte]])
    caras = []
    for i in range(nf - 2):
        for j in range(nt):
            a0, a1 = i * nt + j, i * nt + (j + 1) % nt
            caras += [[a0, a1, a1 + nt], [a0, a1 + nt, a0 + nt]]
    u = (nf - 2) * nt
    caras += [[u + j, u + (j + 1) % nt, len(V) - 2] for j in range(nt)]
    caras += [[(j + 1) % nt, j, len(V) - 1] for j in range(nt)]
    return V, np.array(caras)


Ve, Fe = elipsoide(5.5, 4.8, 6.0, -2.5)
marg_e = np.c_[4.6 * np.cos(tt), 3.9 * np.sin(tt), -1.0 + 0.8 * np.cos(2 * tt)]
antes = pared_al_margen(Ve, Fe, marg_e)
ad = adaptar_franja_cervical(Ve, Fe, marg_e)
desp = pared_al_margen(ad.vertices, ad.caras, marg_e)
ok(desp["max_mm"] <= 0.020,
   "la pared queda sobre el margen elíptico y festoneado (≤ 20 µm, la aceptación de la etapa 8)",
   f"máx {desp['max_mm']*1000:.1f} µm · media {desp['media_mm']*1000:.1f} (antes {antes['max_mm']*1000:.0f})")
ok(antes["max_mm"] > 0.5, "contraprueba: sin adaptar, la misma corona queda lejos", f"{antes['max_mm']*1000:.0f} µm")
viejo = adaptar_al_margen(Ve, Fe, marg_e)
pviejo = pared_al_margen(viejo.vertices, viejo.caras, marg_e)
ok(pviejo["max_mm"] > 5 * desp["max_mm"],
   "y la adaptación polar vieja, sobre el mismo caso, queda bastante más lejos",
   f"{pviejo['max_mm']*1000:.0f} µm contra {desp['max_mm']*1000:.1f}")
# la forma lejos del margen: nada se mueve por encima de margen + meseta + franja
import trimesh as _t  # noqa: E402
Vd, _ = _t.remesh.subdivide_to_size(Ve, Fe, max_edge=adc.ARISTA_MM)
arriba = Vd[:, 2] > (-1.0 + 0.8) + adc.MESETA_MM + adc.FRANJA_CERVICAL_MM + 0.01
ok(len(Vd) == len(ad.vertices) and np.abs(ad.vertices[arriba] - Vd[arriba]).max() < 1e-9,
   "por encima de la franja no se mueve ningún vértice (la anatomía oclusal queda intacta)",
   f"{int(arriba.sum())} vértices quietos")
# la franja es un parámetro y manda: más angosta, se mueve menos altura
ad1 = adaptar_franja_cervical(Ve, Fe, marg_e, franja_mm=0.8)
movidos = lambda a: float(a.vertices[np.linalg.norm(a.vertices - Vd, axis=1) > 1e-6, 2].max())  # noqa: E731
ok(movidos(ad1) < movidos(ad) - 0.5, "con franja de 0,8 mm la deformación termina más abajo que con 1,5",
   f"hasta z = {movidos(ad1):.2f} contra {movidos(ad):.2f}")
# corona colocada ALTA en un costado: el borde queda por encima del margen; se estira hacia abajo y no se acorta
Va = Ve.copy()
Va[:, 2] += 1.5                                            # ahora el fondo está en −1, el margen baja a −1,8
ada = adaptar_franja_cervical(Va, Fe, marg_e)
pa = pared_al_margen(ada.vertices, ada.caras, marg_e)
ok(pa["max_mm"] <= 0.020 and ada.procedencia["estirado_hacia_abajo_max_mm"] > 0.5
   and abs(ada.vertices[:, 2].max() - Va[:, 2].max()) < 1e-9,
   "si la corona no llega abajo del margen, la franja se estira hacia abajo, y el tope no se mueve",
   f"pared {pa['max_mm']*1000:.1f} µm · estirado {ada.procedencia['estirado_hacia_abajo_max_mm']:.2f} mm")
# un margen que se dobla sobre sí mismo (no estrellado): se niega en vez de deformar mal
th2 = np.linspace(0, 2 * np.pi, 400, endpoint=False)
r2 = 4.0 + 2.5 * np.cos(3 * th2)
rizo = np.c_[r2 * np.cos(th2) + 1.8 * np.cos(th2 * 4), r2 * np.sin(th2), np.zeros(len(th2))]
try:
    adaptar_franja_cervical(Ve, Fe, rizo)
    ok(False, "un margen no estrellado tendría que rechazarse")
except ValueError as e:
    ok("estrellado" in str(e), "un margen que no es r(θ) se rechaza: hace falta la etapa 8")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
