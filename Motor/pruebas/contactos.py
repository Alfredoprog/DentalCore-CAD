"""Pruebas de Motor/contactos.py — python3 pruebas/contactos.py

Un contacto oclusal mal medido no se ve: la corona se ve perfecta en pantalla y el paciente
muerde primero ahí. Así que se mide contra ESFERAS a distancias conocidas, donde el
solapamiento y la separación tienen valor exacto de antemano.

Y se verifica lo que casi nunca se verifica: que la FALTA de contacto también sea un defecto.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from contactos import (CONTACTO_MM, UmbralesOclusion, es_anterior,  # noqa: E402
                       UmbralesInterproximal, evaluar_interproximal, evaluar_oclusion, medir)

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


import trimesh  # noqa: E402

U = UmbralesOclusion(anterior_mm=0.05, posterior_mm=0.15,
                     fuente="valores de banco de prueba, NO clínicos")

# ══ 1. LA SEPARACIÓN SE MIDE BIEN ═════════════════════════════════════════════════════════
# Dos esferas de radio 5 con los centros a una distancia conocida: la luz entre superficies
# es d − 10. Si el módulo mide bien, ese número tiene que salir.
A = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
Va, Fa = np.asarray(A.vertices, float), np.asarray(A.faces)

for sep, etiqueta in ((2.0, "separadas 2 mm"), (0.20, "a 200 µm"), (-0.30, "penetrando 300 µm")):
    B = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
    B.apply_translation([10.0 + sep, 0, 0])
    c = medir(Va, Fa, np.asarray(B.vertices, float), np.asarray(B.faces))
    dmin = float(c.distancias_mm.min())
    ok(abs(dmin - sep) < 0.06,
       f"mide la luz entre superficies: {etiqueta}",
       f"mínimo {dmin:+.3f} mm contra {sep:+.2f} esperado")

# ══ 2. EL SIGNO: NEGATIVO ES SOLAPAMIENTO ═════════════════════════════════════════════════
# Es la convención de la literatura y la que se pinta en rojo. Con el signo al revés, una
# penetración de 300 µm se informaría como una luz de 300 µm: el error se vería como su
# opuesto exacto.
B = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
B.apply_translation([9.7, 0, 0])
c = medir(Va, Fa, np.asarray(B.vertices, float), np.asarray(B.faces))
ok(c.solapamiento_mm2 > 0 and c.penetracion_max_mm > 0.25,
   "una penetración da distancia NEGATIVA y se informa como solapamiento",
   f"{c.solapamiento_mm2:.2f} mm² solapados · penetra {c.penetracion_max_mm*1000:.0f} µm")

B2 = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
B2.apply_translation([12.0, 0, 0])
c2 = medir(Va, Fa, np.asarray(B2.vertices, float), np.asarray(B2.faces))
ok(c2.solapamiento_mm2 == 0 and c2.penetracion_max_mm == 0,
   "y una separación no reporta solapamiento ninguno")

# ══ 3. EL CONTACTO SE INFORMA EN mm², NO EN VÉRTICES ══════════════════════════════════════
# «120 vértices en contacto» depende de lo fina que esté la malla y no significa nada. Se
# comprueba corriendo lo mismo con la malla al doble de resolución.
Afino = trimesh.creation.icosphere(subdivisions=5, radius=5.0)
Bt = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
Bt.apply_translation([10.1, 0, 0])
c_g = medir(Va, Fa, np.asarray(Bt.vertices, float), np.asarray(Bt.faces))
c_f = medir(np.asarray(Afino.vertices, float), np.asarray(Afino.faces),
            np.asarray(Bt.vertices, float), np.asarray(Bt.faces))
rel = abs(c_f.contacto_mm2 - c_g.contacto_mm2) / max(c_g.contacto_mm2, 1e-9)
ok(rel < 0.30,
   "el área de contacto no depende de lo fina que esté la malla",
   f"{c_g.contacto_mm2:.2f} mm² con {len(Fa):,} caras · {c_f.contacto_mm2:.2f} con "
   f"{len(Afino.faces):,} ({rel*100:.0f}% de diferencia)")

# ══ 4. ANTERIORES Y POSTERIORES NO LLEVAN EL MISMO UMBRAL ═════════════════════════════════
ok(es_anterior(11) and es_anterior(23) and es_anterior(43),
   "incisivos y caninos se reconocen como anteriores")
ok(not es_anterior(16) and not es_anterior(24) and not es_anterior(48),
   "y premolares y molares como posteriores")
ok(U.para(11) < U.para(16),
   "el umbral del anterior es más estricto que el del posterior",
   f"{U.para(11)} mm en el 11 contra {U.para(16)} en el 16")

# La MISMA geometría aprueba en un molar y no en un incisivo. Es el punto de separar sectores.
pen = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
pen.apply_translation([9.90, 0, 0])          # penetra ~100 µm
Vp, Fp = np.asarray(pen.vertices, float), np.asarray(pen.faces)
v_post = evaluar_oclusion(Va, Fa, Vp, Fp, 16, U)
v_ant = evaluar_oclusion(Va, Fa, Vp, Fp, 11, U)
ok(v_post["aprueba"] and not v_ant["aprueba"],
   "la MISMA geometría aprueba en un molar y NO en un incisivo",
   f"penetra {v_post['penetracion_max_mm']*1000:.0f} µm · molar ≤{U.para(16)*1000:.0f} ok · "
   f"incisivo ≤{U.para(11)*1000:.0f} no")

# ══ 5. QUE FALTE CONTACTO TAMBIÉN ES DEFECTO ══════════════════════════════════════════════
# Es lo que casi nunca se verifica. Sin punto de contacto interproximal se impacta comida y a
# los meses hay caries entre las piezas.
UMB_IP = UmbralesInterproximal(0.5, 0.05, "valores de banco, NO clínicos")
lejos = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
lejos.apply_translation([13.0, 0, 0])
r_falta = evaluar_interproximal(Va, Fa, {12: (np.asarray(lejos.vertices, float),
                                              np.asarray(lejos.faces))}, UMB_IP)
ok(not r_falta["aprueba"],
   "una vecina SIN contacto no aprueba: la falta de contacto es un defecto, no una holgura",
   f"{r_falta['vecinas'][12]['contacto_mm2']:.2f} mm² contra "
   f"{r_falta['minimo_mm2']} exigidos")

toca = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
toca.apply_translation([10.05, 0, 0])
r_ok = evaluar_interproximal(Va, Fa, {12: (np.asarray(toca.vertices, float),
                                           np.asarray(toca.faces))}, UMB_IP)
ok(r_ok["aprueba"], "y una que sí toca, aprueba",
   f"{r_ok['vecinas'][12]['contacto_mm2']:.2f} mm²")

ok(evaluar_interproximal(Va, Fa, {}, UMB_IP)["aprueba"]
   and "aviso" in evaluar_interproximal(Va, Fa, {}, UMB_IP),
   "sin vecinas declaradas no falla, pero AVISA que no verificó nada",
   "callarse sería peor que fallar")
try:
    evaluar_interproximal(Va, Fa, {12: (np.asarray(toca.vertices, float), np.asarray(toca.faces))},
                          UmbralesInterproximal(0.5, 0.05, ""))
    ok(False, "sin fuente, los umbrales interproximales se niegan")
except ValueError as e:
    ok("de dónde salen" in str(e), "sin fuente, los umbrales interproximales se niegan", str(e)[:60])

# ══ 6. SE NIEGA EN VEZ DE INVENTAR ════════════════════════════════════════════════════════
for f, etq in (("", "sin fuente"), ("supuesta", "fuente «supuesta»")):
    try:
        evaluar_oclusion(Va, Fa, Vp, Fp, 16, UmbralesOclusion(0.05, 0.15, f))
        ok(False, f"umbrales con {etq} tendrían que rechazarse")
    except ValueError as e:
        ok("no declaran de dónde" in str(e),
           f"umbrales con {etq} se rechazan: un umbral inventado no se ve",
           str(e)[:50] + "…")

# ══ 7. LOS ESCANEOS SON ABIERTOS, Y AHORA SE MIDEN ════════════════════════════════════════
# Antes se rechazaba toda malla no estanca: en el banco de 96 casos la oclusión corría en 0,
# porque ningún escaneo intraoral es estanco. Ahora el signo sale del número de giro de un
# parche local. Se verifica contra formas de valor conocido: un plano y un casquete ABIERTOS.
import time  # noqa: E402

from contactos import (ALCANCE_MM, BORDE_MM, PARCHE_MM,  # noqa: E402
                       distancia_con_signo_abierta, numero_de_giro)


def plano(lado, n, z=0.0, ruido=0.0, semilla=0):
    """Cuadrado de lado `lado` centrado en el origen, n×n celdas, normal +Z, ABIERTO."""
    x = np.linspace(-lado / 2, lado / 2, n + 1)
    X, Y = np.meshgrid(x, x, indexing="ij")
    Z = np.full_like(X, z) + (np.random.default_rng(semilla).normal(0, ruido, X.shape) if ruido else 0)
    V = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
    k = (np.arange(n)[:, None] * (n + 1) + np.arange(n)[None]).ravel()
    F = np.r_[np.c_[k, k + n + 1, k + n + 2], np.c_[k, k + n + 2, k + 1]]
    return V, F


Vpl, Fpl = plano(20.0, 100)
ok(trimesh.Trimesh(Vpl, Fpl, process=False).face_normals[:, 2].min() > 0.999,
   "el plano de prueba es abierto y mira a +Z", f"{len(Fpl):,} caras")

# 7a. Puntos a distancias conocidas a cada lado, lejos del borde (el plano mide 20 mm).
h = np.array([0.02, 0.1, 0.3, 0.45, 1.0, 2.5])
pts = np.r_[np.c_[0.3 * h, -0.2 * h, h], np.c_[0.3 * h, -0.2 * h, -h]]
esperado = np.r_[h, -h]                       # abajo = del lado de atrás = solapamiento
r = distancia_con_signo_abierta(pts, Vpl, Fpl)
ex = np.abs(esperado) <= ALCANCE_MM
ok(np.abs(r["d"][ex] - esperado[ex]).max() < 1e-9 and np.all(np.sign(r["d"]) == np.sign(esperado)),
   f"plano abierto: SIGNO correcto de los dos lados de 20 µm a 2,5 mm, y distancia exacta hasta "
   f"{ALCANCE_MM} mm", f"error máx {np.abs(r['d'][ex] - esperado[ex]).max():.1e} mm")
# Los vértices que ninguna cara usa no cuentan: es pasar la arcada entera con las caras de una
# sola vecina. Uno suelto JUSTO en el punto no puede dar distancia 0.
r_suelto = distancia_con_signo_abierta(pts[:1], np.r_[Vpl, pts[:1]], Fpl)
ok(abs(r_suelto["d"][0] - h[0]) < 1e-9,
   "un vértice que no usa ninguna cara no se mide (pasar la arcada con las caras de una vecina)",
   f"{r_suelto['d'][0] * 1000:.0f} µm, no 0")
# Más allá del alcance, la del vértice más cercano: nunca MENOS que la verdadera (una penetración
# no se achica) y a lo sumo una arista más (la del plano: 0,2 mm).
exceso = np.abs(r["d"][~ex]) - np.abs(esperado[~ex])
ok(np.all(exceso >= -1e-12) and np.all(exceso <= 0.2) and not r["exacta"][~ex].any(),
   "y más allá del alcance la sobrestima a lo sumo en una arista, y lo declara",
   f"exceso máx {exceso.max() * 1000:.0f} µm")
# El parche de un punto solo es un disco de radio √(R² − h²): |w| = ½·(1 − h/R) (un poco más,
# porque entran las caras con ALGÚN vértice a menos de R de ALGÚN punto). Es una cota de abajo
# que no se anula antes de R: el signo no cambia.
teo = 0.5 * (1 - np.r_[h, h] / PARCHE_MM)
ok(np.all(r["giro"][:len(h)] < 0) and np.all(r["giro"][len(h):] > 0)
   and np.all(np.abs(r["giro"]) >= teo - 0.01),
   "y el número de giro del parche es negativo afuera y positivo adentro, con |w| = ½(1 − h/R): "
   "el umbral es 0",
   f"a 20 µm {r['giro'][0]:+.2f}/{r['giro'][len(h)]:+.2f} · a 2,5 mm "
   f"{r['giro'][len(h) - 1]:+.2f}/{r['giro'][-1]:+.2f} (teoría ±{teo[len(h) - 1]:.2f})")

# 7b. CONTRAPRUEBA DEL UMBRAL. El 0,5 de Jacobson es para mallas que encierran algo: sobre un
# plano abierto el número de giro no llega a 0,5 de ningún lado, y con ese umbral un punto
# 0,2 mm ADENTRO se informa afuera ―una penetración se leería como luz―.
w_entero = numero_de_giro(np.array([[0, 0, -0.2], [0, 0, 0.2]]), Vpl, Fpl, exacto=True)
ok(w_entero[0] < 0.5 and w_entero[0] > 0 > w_entero[1],
   "contraprueba: con el umbral 0,5 un punto 0,2 mm adentro de un plano abierto saldría AFUERA; "
   "con 0 sale bien", f"w adentro {w_entero[0]:+.3f} · afuera {w_entero[1]:+.3f}")

# 7b'. POR QUÉ NO LA NORMAL DEL TRIÁNGULO MÁS CERCANO. Un triángulo invertido justo en el pie
# ―una astilla del escaneo― le da vuelta el signo a ese método; el número de giro integra el
# parche entero y sigue bien. Punto 0,1 mm por ENCIMA (afuera) del triángulo dado vuelta.
Fmal = Fpl.copy()
k = int(np.argmin(np.linalg.norm(Vpl[Fpl].mean(1) - [0.07, 0.07, 0], axis=1)))
Fmal[k] = Fmal[k, ::-1]
q = np.r_[Vpl[Fpl[k]].mean(0) + [0, 0, 0.1]][None]
pie, _, tri = trimesh.proximity.closest_point(trimesh.Trimesh(Vpl, Fmal, process=False), q)
por_normal = np.sign(((q - pie) * trimesh.Trimesh(Vpl, Fmal, process=False).face_normals[tri]).sum(1))
r = distancia_con_signo_abierta(q, Vpl, Fmal)
ok(tri[0] == k and por_normal[0] < 0 < r["d"][0],
   "con un triángulo invertido en el pie, la normal del más cercano dice ADENTRO y el número de "
   "giro, bien, afuera", f"w {r['giro'][0]:+.2f} · d {r['d'][0]:+.3f} mm")

# 7c. Casquete esférico ABIERTO (media esfera de radio 5, borde en el ecuador). Puntos a r = 5 ± h
# hasta 60° del polo: la distancia es |r − 5| y el signo, el lado.
S = trimesh.creation.icosphere(subdivisions=5, radius=5.0)
cap = S.faces[S.triangles_center[:, 2] > 0]
Vs = np.asarray(S.vertices, float)
rng = np.random.default_rng(1)
th, ph = np.radians(rng.uniform(0, 60, 400)), rng.uniform(0, 2 * np.pi, 400)
u = np.c_[np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)]
hh = rng.uniform(-1.0, 1.0, 400)
r = distancia_con_signo_abierta(u * (5.0 + hh)[:, None], Vs, cap)
# la teselación de la esfera queda hasta ~5 µm adentro de la esfera ideal
ok(np.abs(r["d"] - hh).max() < 0.01 and np.all(np.sign(r["d"]) == np.sign(hh)),
   "casquete abierto: 400 puntos de −1 a +1 mm, signo correcto en todos y distancia a ±10 µm",
   f"error máx {np.abs(r['d'] - hh).max() * 1000:.1f} µm")

# 7d. CONTRAPRUEBA: en una malla ESTANCA el camino nuevo da lo mismo que `signed_distance`.
B = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
B.apply_translation([9.8, 0, 0])
viejo = -np.asarray(trimesh.proximity.signed_distance(B, Va), float)
r = distancia_con_signo_abierta(Va, np.asarray(B.vertices, float), np.asarray(B.faces))
ex = r["exacta"]
ok(ex.sum() > 100 and np.abs(r["d"][ex] - viejo[ex]).max() < 1e-6
   and np.all(np.sign(r["d"]) == np.sign(viejo)),
   "esfera estanca: número de giro y signed_distance coinciden punto a punto",
   f"{ex.sum()} puntos a menos de {ALCANCE_MM} mm · dif. máx "
   f"{np.abs(r['d'][ex] - viejo[ex]).max():.1e} mm · mismo signo en los {len(Va)}")

# 7e. Cerrada contra abierta: la MISMA esfera, con un agujero del lado de atrás. Lejos del
# agujero tiene que dar lo mismo; y `medir` ya no se niega.
abierta_f = np.asarray(B.faces)[B.triangles_center[:, 0] < 13.0]       # agujero en x > 13
c_cerr = medir(Va, Fa, np.asarray(B.vertices, float), np.asarray(B.faces))
c_abie = medir(Va, Fa, np.asarray(B.vertices, float), abierta_f)
ok(not trimesh.Trimesh(B.vertices, abierta_f).is_watertight
   and np.all(np.sign(c_abie.distancias_mm) == np.sign(c_cerr.distancias_mm))
   and abs(c_abie.penetracion_max_mm - c_cerr.penetracion_max_mm) < 1e-6
   and abs(c_abie.contacto_mm2 - c_cerr.contacto_mm2) < 1e-6,
   "la misma esfera cerrada y con un agujero atrás dan el mismo signo, contacto y penetración",
   f"penetra {c_cerr.penetracion_max_mm * 1000:.0f} µm las dos · "
   f"{c_abie.contacto_mm2:.2f} mm² las dos")
ok(c_cerr.metodo.startswith("signed_distance") and "número de giro" in c_abie.metodo,
   "y cada una declara de dónde salió el signo", c_abie.metodo[:60] + "…")

# 7f. EL AVISO DE BORDE. Una esfera que penetra 0,2 mm el plano EN EL CENTRO no avisa; la misma
# esfera a caballo del borde del plano sí: ahí no se sabe si la superficie seguía.
E = trimesh.creation.icosphere(subdivisions=4, radius=3.0)
Ve, Fe = np.asarray(E.vertices, float), np.asarray(E.faces)
centro = medir(Ve + [0, 0, 2.8], Fe, Vpl, Fpl)
borde = medir(Ve + [10.0, 0, 2.8], Fe, Vpl, Fpl)
ok(not centro.avisos and centro.cerca_de_borde_mm2 == 0
   and abs(centro.penetracion_max_mm - 0.2) < 0.01,
   "penetrando 0,2 mm en el centro del plano: mide 200 µm y no avisa",
   f"penetra {centro.penetracion_max_mm * 1000:.0f} µm")
ok(bool(borde.avisos) and borde.cerca_de_borde_mm2 > 0,
   f"la misma, sobre el borde del escaneo, AVISA que el signo no es confiable (pie a < {BORDE_MM} mm)",
   f"{borde.cerca_de_borde_mm2:.2f} mm² afectados")
ocl_b = evaluar_oclusion(Ve + [10.0, 0, 2.8], Fe, Vpl, Fpl, 16, U)
ok(ocl_b["avisos"] and "número de giro" in ocl_b["metodo"],
   "y el veredicto oclusal lleva el método y el aviso, no sólo el número")

# 7f'. TRIÁNGULOS LARGOS. El mismo plano hecho con DOS triángulos de 20 mm: los vértices quedan a
# 10 mm de la esfera, pero la superficie está ahí. Si el parche y el alcance se eligieran por
# vértices a secas, la penetración desaparecería (pasaba con la tira de costura del banco).
V2, F2 = plano(20.0, 1)
gr = medir(Ve + [0, 0, 2.8], Fe, V2, F2)
ok(abs(gr.penetracion_max_mm - 0.2) < 1e-6 and len(F2) == 2,
   "con un plano de 2 triángulos de 20 mm también mide los 200 µm",
   f"penetra {gr.penetracion_max_mm * 1000:.0f} µm")

# 7g. ISLAS EN UNA MALLA REAL. Se contaban sólo con menos de 2000 vértices: una corona de verdad
# informaba 0 islas. Una esfera de 10 k vértices entre dos planos toca en DOS zonas.
Ef = trimesh.creation.icosphere(subdivisions=5, radius=3.0)
Vef, Fef = np.asarray(Ef.vertices, float), np.asarray(Ef.faces)
Vtech = Vpl.copy(); Vtech[:, 2] = 6.1
dos = np.r_[Vpl + [0, 0, -0.1], Vtech[:, [0, 1, 2]]]
Fdos = np.r_[Fpl, Fpl[:, ::-1] + len(Vpl)]                 # el de arriba mira hacia abajo
c2 = medir(Vef + [0, 0, 3.0], Fef, dos, Fdos)
c1 = medir(Vef + [0, 0, 3.0], Fef, Vpl + [0, 0, -0.1], Fpl)
ok(len(Vef) > 2000 and c2.n_islas == 2 and c1.n_islas == 1,
   "con 10 k vértices cuenta las islas: dos zonas entre dos planos, una con uno solo",
   f"{c2.n_islas} y {c1.n_islas}")

# 7h. TIEMPO CON UN ESCANEO DEL TAMAÑO REAL: ~300 k caras, con ruido de escáner (5 µm). Una
# corona de 10 k vértices penetrando 0,3 mm.
Vg, Fg = plano(40.0, 388, ruido=0.005)
t0 = time.time()
cg = medir(Vef + [0, 0, 2.7], Fef, Vg, Fg)
seg = time.time() - t0
ok(abs(cg.penetracion_max_mm - 0.3) < 0.03 and not cg.avisos and seg < 10,
   f"escaneo de {len(Fg) // 1000} k caras: mide la penetración y tarda poco",
   f"penetra {cg.penetracion_max_mm * 1000:.0f} µm (300 ± ruido) · {seg:.1f} s · "
   f"{cg.metodo.split('(')[1].split(';')[0]}")

# ══ CONTACTO CON UN PARCHE INVENTADO (agujero grande tapado en el modelo) ═══════════════════════════════════════
# Un cuadrado de 6 mm en z = 0 (dos triángulos) y una esfera de r = 2. A 0,2 mm encima el casquete a menos de 0,45 mm
# tiene área conocida: 2πR·h con h = 0,45 − 0,2 = 0,25 mm → 3,14 mm². A 1 mm encima no toca. Al costado, tampoco.
from contactos import contacto_con_parche  # noqa: E402
cuad = [[[-3, -3, 0], [3, -3, 0], [3, 3, 0]], [[-3, -3, 0], [3, 3, 0], [-3, 3, 0]]]
bola = trimesh.creation.icosphere(subdivisions=5, radius=2.0)
cerca = contacto_con_parche(bola.vertices + [0, 0, 2.2], bola.faces, cuad)
casquete = 2 * np.pi * 2.0 * (CONTACTO_MM - 0.2)
ok(abs(cerca["contacto_mm2"] - casquete) < 0.15 * casquete and abs(cerca["distancia_min_mm"] - 0.2) < 0.01,
   "una esfera a 0,2 mm de un parche: el casquete en la banda tiene el área de la fórmula",
   f"{cerca['contacto_mm2']:.2f} mm² contra 2πRh = {casquete:.2f}; lo más cerca {cerca['distancia_min_mm']*1000:.0f} µm")
lejos = contacto_con_parche(bola.vertices + [0, 0, 3.0], bola.faces, cuad)
ok(lejos["vertices"] == 0, "a 1 mm encima no toca", f"{lejos['distancia_min_mm']*1000:.0f} µm")
costado = contacto_con_parche(bola.vertices + [10, 0, 0], bola.faces, cuad)
ok(costado["vertices"] == 0, "al costado del parche, tampoco (no es un plano infinito)", f"{costado['distancia_min_mm']:.1f} mm")
ok(contacto_con_parche(bola.vertices, bola.faces, [])["contacto_mm2"] == 0.0, "sin parche, cero")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
