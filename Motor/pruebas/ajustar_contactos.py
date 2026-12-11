"""Pruebas de ajustar_contactos.py — .venv/bin/python pruebas/ajustar_contactos.py

Un ajuste oclusal que «se ve bien» sobre un diente no prueba nada: la cúspide aplanada contra el antagonista también se
ve bien. Así que se mide contra un DOMO (esfera de radio 5) bajo un plano abierto que lo penetra una cantidad conocida,
donde todo tiene valor exacto: la penetración, el área que deja un corte puro (π·(R² − z²)), lo que tiene que quedar
quieto. Y el bloqueo de retenciones contra un vecino esférico, donde la sombra es un cilindro bajo su ecuador.

Cada afirmación con su contraprueba: con radio 0 el domo SÍ se aplana; sin zona protegida la franja SÍ se mueve; sin
bloquear, la corona SÍ llena la sombra.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ajustar_contactos import (ZONA_PROTEGIDA_MM, Objetivos, Politica, ajustar,  # noqa: E402
                               altura_sobre_margen, bloquear_retenciones, hallazgos_de_signo)
from contactos import _areas_por_vertice, distancia_con_signo_abierta  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def plano(lado, n, z=0.0):
    """Cuadrado ABIERTO de lado `lado`, n×n celdas, a altura z, normal −Z (mira a la corona, que está abajo)."""
    x = np.linspace(-lado / 2, lado / 2, n + 1)
    X, Y = np.meshgrid(x, x, indexing="ij")
    V = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]
    k = (np.arange(n)[:, None] * (n + 1) + np.arange(n)[None]).ravel()
    F = np.r_[np.c_[k, k + n + 1, k + n + 2], np.c_[k, k + n + 2, k + 1]]
    return V, F[:, ::-1]


PRUEBA = Objetivos(0.0, 0.0, 0.05, "valores de banco de prueba, NO clínicos")
# El domo: esfera de radio 5; el margen, el círculo de radio 4 a z = −3 (donde la esfera lo corta).
R = 5.0
E = trimesh.creation.icosphere(subdivisions=5, radius=R)
Vd, Fd = np.asarray(E.vertices, float), np.asarray(E.faces)
th = np.linspace(-np.pi, np.pi, 360, endpoint=False)
margen = np.c_[4 * np.cos(th), 4 * np.sin(th), np.full(len(th), -3.0)]
h = altura_sobre_margen(Vd, margen)
area0 = _areas_por_vertice(Vd, Fd)

# ══ 1. OCLUSAL: EL DOMO BAJO UN PLANO QUE LO PENETRA 0,30 mm ═══════════════════════════════════════════════════════
ZP = R - 0.30
Va, Fa = plano(24.0, 120, ZP)
cap = Vd[:, 2] > ZP
r = ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Va, Fa), radio_mm=2.0)
o = r.medidas["obstaculos"]["antagonista"]
ok(abs(o["hueco_min_antes_mm"] + 0.30) < 0.005, "la penetración inicial se mide: 0,30 mm",
   f"{o['hueco_min_antes_mm']:+.4f} mm")
ok(abs(o["hueco_min_mm"]) <= 0.005 and o["queda_mm"] <= 0.005,
   "después del ajuste NO penetra y TOCA (meta 0)", f"hueco mínimo {o['hueco_min_mm'] * 1000:+.1f} µm")
d = np.linalg.norm(r.vertices - Vd, axis=1)
from scipy.spatial import cKDTree  # noqa: E402
# el campo oclusal es una columna: falloff EN PLANTA y una rampa en altura hasta la zona protegida
dist_cap = cKDTree(Vd[cap, :2]).query(Vd[:, :2])[0]
ok(d[dist_cap > 2.0 + 1e-6].max() == 0.0,
   "falloff: todo lo que está, en planta, a más del radio (2 mm) de la zona que penetraba queda EXACTAMENTE quieto",
   f"{(dist_cap > 2.0).sum()} vértices, desplazamiento máx {d[dist_cap > 2.0 + 1e-6].max():.1e}")
# y la pared se comprime sin plegarse: ninguna cara se da vuelta, y la altura de la pared baja en forma monótona
n0 = trimesh.Trimesh(Vd, Fd, process=False).face_normals
n1 = trimesh.Trimesh(r.vertices, Fd, process=False).face_normals
ok(((n0 * n1).sum(1) < 0).sum() == 0 and not [x for x in r.hallazgos if x["codigo"] == "malla_invalida"],
   "ninguna cara se da vuelta (la compresión de la pared se reparte en toda su altura)")
ok(d[h <= ZONA_PROTEGIDA_MM].max() == 0.0, "la franja junto al margen no se mueve")
# la forma se conserva: la cúspide baja ENTERA (casi una traslación), no se aplana
top = np.hypot(Vd[:, 0], Vd[:, 1]) < 1.0 - 0.01        # la meseta del campo: radio/2 desde lo más hundido
dz = (Vd - r.vertices)[top & (Vd[:, 2] > 0), 2]
ok(np.ptp(dz) < 0.002 and o["faceta_mm2"] < 0.5,
   "conserva la forma: a menos de radio/2 de la cima la cúspide baja como un bloque (0,30) y la faceta es un punto",
   f"descenso {dz.min():.3f}–{dz.max():.3f} mm · faceta {o['faceta_mm2']:.2f} mm²")
ok(r.aprueba and r.medidas["volumen_cambio_mm3"] < 0, "aprueba, y el volumen baja",
   f"{r.medidas['volumen_cambio_mm3']} mm³")

# CONTRAPRUEBA: radio 0 es un corte puro. La cúspide se aplana a la altura del plano y la faceta es el disco del corte.
rc = ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Va, Fa), radio_mm=0.0)
oc = rc.medidas["obstaculos"]["antagonista"]
disco = np.pi * (R ** 2 - ZP ** 2)
dc = rc.vertices - Vd
ok(np.abs(rc.vertices[cap, 2] - ZP).max() <= 0.005 and np.abs(dc[:, :2]).max() == 0.0
   and np.abs(dc[~cap]).max() == 0.0,
   "contraprueba, radio 0: corte puro — los que penetraban quedan EN el plano, sólo en Z, y nada más se mueve",
   f"|z − plano| máx {np.abs(rc.vertices[cap, 2] - ZP).max() * 1000:.1f} µm")
ok(abs(oc["faceta_mm2"] - disco) / disco < 0.15 and oc["faceta_mm2"] > 20 * o["faceta_mm2"],
   "contraprueba: el corte puro deja la faceta plana de π·(R² − z²); con falloff, un punto",
   f"{oc['faceta_mm2']:.2f} mm² contra {disco:.2f} analítico · {o['faceta_mm2']:.2f} con falloff")

# DISTANCIA BUSCADA: meta 0,10 contra un plano INCLINADO 20° (la búsqueda va en Z, la distancia es euclídea)
ang = np.radians(20)
Rx = np.array([[1, 0, 0], [0, np.cos(ang), -np.sin(ang)], [0, np.sin(ang), np.cos(ang)]])
Vi = (plano(24.0, 120, 0.0)[0]) @ Rx.T + [0, 0, R - 0.25]
Fi = plano(24.0, 120)[1]
ri = ajustar(Vd, Fd, margen, Objetivos(0.10, 0.0, 0.0, "prueba"), antagonista=(Vi, Fi), radio_mm=2.0)
dd = distancia_con_signo_abierta(ri.vertices, Vi, Fi)["d"]
ok(abs(dd.min() - 0.10) <= 0.005,
   "respeta la distancia buscada (0,10 mm) contra un plano inclinado 20°: medida euclídea, aparte",
   f"mínimo {dd.min():.4f} mm (antes {ri.medidas['obstaculos']['antagonista']['hueco_min_antes_mm']:+.3f})")

# PENETRACIÓN HONDA (2 mm, más que el alcance exacto de contactos.py): también se resuelve, sin plegar la malla
Vh, Fh = plano(24.0, 120, R - 2.0)
rh = ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Vh, Fh), radio_mm=2.0)
oh = rh.medidas["obstaculos"]["antagonista"]
dh = distancia_con_signo_abierta(rh.vertices, Vh, Fh)["d"]
ok(abs(oh["hueco_min_antes_mm"] + 2.0) < 0.6 and abs(dh.min()) <= 0.005
   and not [x for x in rh.hallazgos if x["codigo"] == "malla_invalida"],
   "penetración de 2 mm: queda en contacto, sin caras dadas vuelta (la rampa en columna reparte la compresión en la pared)",
   f"mínimo {dh.min() * 1000:+.1f} µm · {[x['codigo'] for x in rh.hallazgos]}")

# ══ 1b. VARIAS POSES DEL ANTAGONISTA (LA IMPRONTA DINÁMICA) ══════════════════════════════════════════════════════
# El plano en céntrica deja 0,5 de holgura (z = 5,5); en un paso del movimiento baja a 4,7 (se mete 0,3). Contra las
# dos poses la corona queda en contacto con la de abajo y a 0,8 de la de arriba; contra la céntrica sola, la pose del
# movimiento sigue metida 0,3 (contraprueba). Y con tres planos inclinados (±20° y 0, cada uno 0,25 metido) la corona
# queda a 0 del más cercano y por fuera de todos: la distancia es a la UNIÓN.
Pc, Fpc = plano(24.0, 120, R + 0.5)
Pm, Fpm = plano(24.0, 120, R - 0.3)
rd = ajustar(Vd, Fd, margen, PRUEBA, antagonista=[(Pc, Fpc), (Pm, Fpm)], radio_mm=2.0)
d_m = distancia_con_signo_abierta(rd.vertices, Pm, Fpm)["d"].min()
d_c = distancia_con_signo_abierta(rd.vertices, Pc, Fpc)["d"].min()
rs_ = ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Pc, Fpc), radio_mm=2.0)
d_ms = distancia_con_signo_abierta(rs_.vertices, Pm, Fpm)["d"].min()
ok(abs(d_m) <= 0.005 and abs(d_c - 0.8) <= 0.01 and abs(d_ms + 0.3) <= 0.01,
   "dos poses: en contacto con la del movimiento (0) y a 0,8 de la céntrica; contra la céntrica sola, la otra sigue metida 0,3",
   f"movimiento {d_m:+.4f} · céntrica {d_c:+.4f} · sólo céntrica → {d_ms:+.4f}")
inclinados = []
for g in (-20.0, 0.0, 20.0):
    Rg = trimesh.transformations.rotation_matrix(np.radians(g), [1, 0, 0])[:3, :3]
    inclinados.append(((plano(24.0, 120, 0.0)[0]) @ Rg.T + [0, 0, R - 0.25], plano(24.0, 120)[1]))
rt = ajustar(Vd, Fd, margen, PRUEBA, antagonista=inclinados, radio_mm=2.0)
dts = [distancia_con_signo_abierta(rt.vertices, Vq, Fq)["d"].min() for Vq, Fq in inclinados]
ok(min(dts) >= -0.005 and abs(min(dts)) <= 0.005, "tres planos inclinados: la corona por fuera de los tres y en contacto con el más cercano",
   " · ".join(f"{x:+.4f}" for x in dts))
# una pose lejos de la corona (10 mm arriba) no cambia nada: se descarta
rl2 = ajustar(Vd, Fd, margen, PRUEBA, antagonista=[(Pm, Fpm), (Pm + [0, 0, 10.0], Fpm)], radio_mm=2.0)
ok(np.allclose(rl2.vertices, ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Pm, Fpm), radio_mm=2.0).vertices, atol=1e-9),
   "una pose lejos de la corona no cambia el resultado")

# ══ 2. LA ZONA PROTEGIDA, Y «QUEDAN n mm» ═════════════════════════════════════════════════════════════════════════
# Con un radio grande el campo llegaría a la franja; con la zona protegida no la toca. Contraprueba: zona 0.
rg = ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Va, Fa), radio_mm=9.0)
r0 = ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Va, Fa), radio_mm=9.0, zona_protegida_mm=0.0)
banda = h <= ZONA_PROTEGIDA_MM
mg = np.linalg.norm(rg.vertices - Vd, axis=1)[banda].max()
m0 = np.linalg.norm(r0.vertices - Vd, axis=1)[banda].max()
# (sin zona, la rampa de la columna arranca en el margen: a 1,65 mm de él baja ~10 % de los 0,30)
ok(mg == 0.0 and m0 > 0.01,
   "radio 9 mm: la franja protegida no se mueve; contraprueba sin zona protegida, sí se mueve",
   f"{mg:.1e} contra {m0:.3f} mm")
# Si lo que penetra está en la zona protegida, no se corrige y se informa cuánto queda.
rq = ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Va, Fa), zona_protegida_mm=20.0)
hq = [x for x in rq.hallazgos if x["codigo"] == "penetracion_antagonista"]
ok(len(hq) == 1 and abs(hq[0]["queda_mm"] - 0.30) < 0.005 and np.abs(rq.vertices - Vd).max() == 0,
   "lo que cae en la zona protegida no se toca y se informa: «quedan 0,30 mm»",
   hq[0]["mensaje"][:70] if hq else "sin hallazgo")
ok(hq and hq[0]["nivel"] == "B" and rq.aprueba
   and not ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Va, Fa), zona_protegida_mm=20.0,
                   politica=Politica("consultorio")).aprueba,
   "nivel B: en laboratorio avisa y aprueba; en consultorio bloquea")

# Sin contacto: no se sube hacia el antagonista, se avisa (D).
Vlej, Flej = plano(24.0, 60, R + 1.0)
rl = ajustar(Vd, Fd, margen, PRUEBA, antagonista=(Vlej, Flej))
ok(np.abs(rl.vertices - Vd).max() == 0 and rl.aprueba
   and [x["nivel"] for x in rl.hallazgos if x["codigo"] == "sin_contacto_oclusal"] == ["D"],
   "antagonista a 1 mm: la corona no sube, y avisa sin contacto oclusal (D)")

# ══ 3. PROXIMAL: BLOQUEO DE RETENCIONES DEL VECINO ════════════════════════════════════════════════════════════════
# Vecino: esfera de radio 4 con centro en (0, 9, 3), abierta (sólo la mitad que mira a la corona). Respecto de +Z su
# sombra es el cilindro x² + (y − 9)² < 16 debajo del ecuador (z < 3): la pared bloqueada es s_B = 9 − √(16 − x²).
N = trimesh.creation.icosphere(subdivisions=5, radius=4.0)
N.apply_translation([0, 9, 3])
Vn, Fn = np.asarray(N.vertices, float), np.asarray(N.faces)
Fn = Fn[Vn[Fn].mean(1)[:, 1] < 10.0]
muro = bloquear_retenciones(Vn, Fn, np.zeros(3), np.array([0, 1.0, 0]), (-3, 3), (-3, 8))
X, Z = np.meshgrid(muro.xs, muro.zs, indexing="ij")
cil = 9 - np.sqrt(np.maximum(16 - X ** 2, 0))
esf = 9 - np.sqrt(np.maximum(16 - X ** 2 - (Z - 3) ** 2, 0))
dentro = (np.abs(X) < 2.9) & (np.abs(Z - 3) < np.sqrt(np.maximum(16 - X ** 2, 0)) - 0.2)
debajo = (Z < 3) & (np.abs(X) < 2.9) & (Z > -2)
arriba = (Z >= 3) & dentro
ok(np.abs(muro.s[dentro] - esf[dentro]).max() < 0.01,
   "la pared del vecino rasterizada es la esfera (exacta en los nodos)",
   f"error máx {np.abs(muro.s[dentro] - esf[dentro]).max() * 1000:.1f} µm")
ok(np.abs(muro.s_bloqueada[debajo] - cil[debajo]).max() < 0.01
   and np.abs(muro.s_bloqueada[arriba] - esf[arriba]).max() < 0.01,
   "bloqueada: debajo del ecuador es el cilindro 9 − √(16 − x²); arriba, la esfera",
   f"{np.abs(muro.s_bloqueada[debajo] - cil[debajo]).max() * 1000:.1f} / "
   f"{np.abs(muro.s_bloqueada[arriba] - esf[arriba]).max() * 1000:.1f} µm")


def en_sombra_analitica(P):
    """Subiendo en +Z desde P se choca la esfera vecina (y P no está adentro)."""
    q = (P[:, 0] ** 2 + (P[:, 1] - 9) ** 2)
    return (np.sqrt(q) < 4 - 0.005) & (P[:, 2] < 3 + np.sqrt(np.maximum(16 - q, 0)) - 0.005) \
        & (np.linalg.norm(P - [0, 9, 3], axis=1) > 4 - 0.005)


# La corona: esfera de radio 4,7 en el origen. Al vecino crudo le falta 0,79 mm (lo más cercano, en la línea de
# centros, cae DEBAJO del ecuador del vecino: en su sombra); a la pared bloqueada, 0,30 (en el ecuador de la corona).
Rc = 4.7
C = trimesh.creation.icosphere(subdivisions=5, radius=Rc)
Vc, Fc = np.asarray(C.vertices, float), np.asarray(C.faces)
mc = np.c_[3.6 * np.cos(th), 3.6 * np.sin(th), np.full(len(th), -np.sqrt(Rc ** 2 - 3.6 ** 2))]
ac = _areas_por_vertice(Vc, Fc)
vec = {"mesial": (Vn, Fn, np.array([0, 1.0, 0]))}
rb = ajustar(Vc, Fc, mc, PRUEBA, vecinos=vec, radio_mm=2.0)
rs = ajustar(Vc, Fc, mc, PRUEBA, vecinos=vec, radio_mm=2.0, bloquear=False)
ob, os_ = rb.medidas["obstaculos"]["mesial"], rs.medidas["obstaculos"]["mesial"]
sb, ss = en_sombra_analitica(rb.vertices), en_sombra_analitica(rs.vertices)
ok(abs(ob["hueco_min_antes_mm"] - 0.30) < 0.01 and abs(os_["hueco_min_antes_mm"] - (np.hypot(9, 3) - 8.7)) < 0.01,
   "hueco inicial: 0,30 a la pared bloqueada y 0,79 al vecino crudo",
   f"{ob['hueco_min_antes_mm']:.3f} / {os_['hueco_min_antes_mm']:.3f} mm")
ok(ac[sb].sum() < 0.05 and ob["sombra_mm2"] < 0.05 and abs(ob["hueco_min_mm"]) <= 0.005 and rb.aprueba,
   "con bloqueo: la corona llega al contacto (meta 0) SIN entrar en la sombra del vecino (medida analítica)",
   f"sombra {ac[sb].sum():.3f} mm² · hueco {ob['hueco_min_mm'] * 1000:+.1f} µm · tirado {ob['tirado_mm']:.3f} mm")
ok(ac[ss].sum() > 1.0,
   "contraprueba, sin bloqueo: la corona tirada hacia el vecino crudo SÍ llena su sombra (no entraría)",
   f"{ac[ss].sum():.2f} mm² en la sombra")
# Contacto de área: la entrada antes de recortar deja una faceta; con entrada 0, un punto.
r_e0 = ajustar(Vc, Fc, mc, Objetivos(0.0, 0.0, 0.0, "prueba"), vecinos=vec, radio_mm=2.0)
f0 = r_e0.medidas["obstaculos"]["mesial"]["faceta_mm2"]
ok(ob["faceta_mm2"] > 0.5 and ob["faceta_mm2"] > 5 * f0,
   "tirar, entrar 0,05 mm y recortar da un contacto de ÁREA; con entrada 0, un punto",
   f"{ob['faceta_mm2']:.2f} contra {f0:.3f} mm²")
# Penetrando: el vecino corrido 0,5 mm hacia la corona deja la pared en 4,5; la corona (4,7) entra 0,2 y se corre.
# La penetración llega a z = −1,37: con el margen más abajo (z = −4,4) queda toda por encima de la zona protegida y su
# transición (con el margen de arriba, la parte baja cae en la transición, se corre a medias y se informa).
Vn2 = Vn - [0, 0.5, 0]
mc2 = np.c_[1.65 * np.cos(th), 1.65 * np.sin(th), np.full(len(th), -np.sqrt(Rc ** 2 - 1.65 ** 2))]
rp = ajustar(Vc, Fc, mc2, PRUEBA, vecinos={"mesial": (Vn2, Fn, np.array([0, 1.0, 0]))}, radio_mm=2.0)
op = rp.medidas["obstaculos"]["mesial"]
ok(op["hueco_min_antes_mm"] < -0.15 and abs(op["hueco_min_mm"]) <= 0.005 and en_sombra_analitica(
    rp.vertices + [0, 0.5, 0]).sum() == 0,
   "si penetra la pared bloqueada, se corre para atrás hasta el contacto, sin sombra",
   f"{op['hueco_min_antes_mm']:+.3f} → {op['hueco_min_mm'] * 1000:+.1f} µm")

# ══ 4. POLÍTICA Y PROCEDENCIA ═════════════════════════════════════════════════════════════════════════════════════
try:
    ajustar(Vd, Fd, margen, Objetivos(0.0, 0.0, 0.0, ""), antagonista=(Va, Fa))
    ok(False, "sin fuente en las distancias buscadas, se niega")
except ValueError as e:
    ok("no declaran de dónde salen" in str(e), "sin fuente en las distancias buscadas, se niega")
try:
    Politica("chairside").verificar()
    ok(False, "una edición desconocida no se acepta")
except ValueError:
    ok(True, "una edición desconocida no se acepta")
hs = hallazgos_de_signo({"cerca_de_borde_mm2": 1.2, "signo_debil_mm2": 0.0}, "antagonista")
hb = hallazgos_de_signo({"cerca_de_borde_mm2": 1.2, "signo_debil_mm2": 0.0}, "antagonista",
                        Politica("consultorio", signo_no_confiable="B"))
ok(hs[0]["nivel"] == "D" and not hs[0]["bloquea"] and "pendiente" in hs[0] and hb[0]["bloquea"],
   "signo no confiable: D por defecto, marcado PENDIENTE; configurado B en consultorio, bloquea")
ok(not hallazgos_de_signo({"cerca_de_borde_mm2": 0.0, "signo_debil_mm2": 0.0}, "x"),
   "sin zonas dudosas, no hay hallazgo de signo")
ok("espesor_minimo" in r.pendiente and r.procedencia["orden"][-1].startswith("espesor")
   and r.procedencia["objetivos"]["fuente"] == PRUEBA.fuente,
   "el resultado deja anotado el orden y que el espesor mínimo (etapa 10) está pendiente")

# ══ `fijos`: EL INTRADÓS DE UNA CÁSCARA NO SE MUEVE ═══════════════════════════════════════════════════════════════
# Cáscara cerrada (esfera r5 + intradós r4 dado vuelta) contra una esfera r5 corrida 9,4 mm: se meten 0,6 mm. Con el
# intradós fijo queda en contacto y el intradós intacto; la contraprueba, sin la máscara, lo arrastra los 0,6 mm.
import trimesh  # noqa: E402

_af, _ad = trimesh.creation.icosphere(4, 5.0), trimesh.creation.icosphere(4, 4.0)
_Vb = np.vstack([_af.vertices, _ad.vertices])
_Fb = np.vstack([_af.faces, _ad.faces[:, ::-1] + len(_af.vertices)])
_ext = np.r_[np.ones(len(_af.vertices), bool), np.zeros(len(_ad.vertices), bool)]
_Va = _af.vertices + [9.4, 0, 0]
_M = np.array([[5.5 * np.cos(t), 5.5 * np.sin(t), -7.0] for t in np.linspace(0, 2 * np.pi, 24, endpoint=False)])
_obj = Objetivos(0.0, 0.0, 0.05, "prueba analítica")
res = {}
for nombre, fij in (("fijo", ~_ext), ("libre", None)):
    aj = ajustar(_Vb, _Fb, _M, _obj, vecinos={"v": (_Va, _af.faces, _Va.mean(0))}, bloquear=False, fijos=fij)
    res[nombre] = (aj.medidas["obstaculos"]["v"], float(np.abs(aj.vertices[~_ext] - _Vb[~_ext]).max()))
ok(abs(res["fijo"][0]["hueco_min_antes_mm"] + 0.6) < 0.01 and res["fijo"][0]["penetracion_max_mm"] <= 0.005
   and res["fijo"][1] == 0.0,
   "fijos: dos cáscaras que se meten 0,6 mm quedan en contacto y el intradós no se mueve",
   f"{res['fijo'][0]['hueco_min_antes_mm']} → {res['fijo'][0]['penetracion_max_mm']} mm · intradós {res['fijo'][1]}")
ok(res["libre"][1] > 0.3, "contraprueba: sin la máscara el ajuste arrastra el intradós", f"{res['libre'][1]:.3f} mm")
try:
    ajustar(_Vb, _Fb, _M, _obj, vecinos={"v": (_Va, _af.faces, _Va.mean(0))}, fijos=np.ones(3, bool))
    ok(False, "una máscara del tamaño equivocado se niega")
except ValueError as e:
    ok("fijos" in str(e), "una máscara del tamaño equivocado se niega", str(e))

print()
# ══ 9. LA IMPRONTA DINÁMICA SOBRE 001_16 REAL ═════════════════════════════════════════════════════════════════════
# El antagonista en cada paso de los movimientos del articulador (montaje 101,6/26°, cóndilos 30/15 de prueba). 001 tiene
# guía canina: en las excursiones el molar se separa, así que el ajuste contra las poses tiene que dejar LO MISMO que el
# estático (medido 10/12: ninguna pose se acerca a la corona) y el articulador, después, sin interferencia
_d16 = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos/001_16")
if os.path.isdir(_d16):
    import json as _json
    from articulador import condilos as _condilos, montaje as _montaje, recorrer as _recorrer
    _ver = _json.load(open(os.path.join(_d16, "verdad.json")))
    _A = trimesh.load(os.path.join(_d16, "arcada_preparada.stl"), process=True)
    _N = trimesh.load(os.path.join(_d16, "antagonista.stl"), process=True)
    _C = trimesh.load(os.path.join(_d16, "corona_ideal.stl"), process=True)
    _T = np.asarray(_ver["marco_mundo_a_pieza"], float)
    _loc = lambda X: np.asarray(X, float) @ _T[:3, :3].T + _T[:3, 3]  # noqa: E731
    _mun = lambda X: (np.asarray(X, float) - _T[:3, 3]) @ _T[:3, :3]  # noqa: E731
    _M = _loc(np.asarray(_ver["margen_mm"], float).reshape(-1, 3))
    _mt = _montaje(_A.vertices, _A.faces, _N.vertices, _N.faces, 101.6, 26.0, "prueba")
    _cd = _condilos({"guia_grados": 30, "bennett_grados": 15}, {"guia_grados": 30, "bennett_grados": 15}, "prueba")
    _rec = {"lateral_izquierda": 3.0, "lateral_derecha": 3.0, "protrusion": 3.0}
    _ra = _recorrer(_A.vertices, _A.faces, _N.vertices, _N.faces, _mt, _cd, _rec, 1.0, restauracion=(_C.vertices, "maxilar"))
    _poses = [(_loc(_N.vertices), _N.faces)] + [(_loc(np.asarray(_N.vertices) @ Tm[:3, :3].T + Tm[:3, 3]), _N.faces)
                                               for r_ in _ra["movimientos"].values() for k_, Tm in enumerate(r_["matrices"]) if k_]
    _obj = Objetivos(0.0, 0.0, 0.0, "prueba")
    _s = ajustar(_loc(_C.vertices), _C.faces, _M, _obj, antagonista=_poses[0])
    _dn = ajustar(_loc(_C.vertices), _C.faces, _M, _obj, antagonista=_poses)
    _rr = _recorrer(_A.vertices, _A.faces, _N.vertices, _N.faces, _mt, _cd, _rec, 1.0, restauracion=(_mun(_dn.vertices), "maxilar"))
    ok(len(_poses) == 10 and float(np.abs(_dn.vertices - _s.vertices).max()) <= 0.01
       and _rr["restauracion"]["interferencia_max_mm"] <= 0.02,
       "001_16 con guía canina: contra 9 poses del movimiento queda igual que contra la céntrica, y sin interferencia",
       f"diferencia {float(np.abs(_dn.vertices - _s.vertices).max()):.4f} mm · interferencia {_rr['restauracion']['interferencia_max_mm']:.3f}")
else:
    print("(sin el banco: se saltea la impronta dinámica real)")

print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
