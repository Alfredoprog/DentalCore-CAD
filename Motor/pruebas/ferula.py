"""Pruebas de Motor/ferula.py — python3 pruebas/ferula.py

Contra un diente ANALÍTICO de revolución con retención conocida: cilindro r = 3 de z = −6 a 0, un bulbo
r(z) = 3 + sen(πz/6) hasta z = 6 (ecuador r = 4 en z = 3: 1 mm de retención en z = 0) y una cúpula hasta z = 8.
Cada número con su contraprueba.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ferula import CotasFerula, compensar_fresa, disenar, ocupacion, columnas  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def radio(z):
    z = np.asarray(z, float)
    return np.where(z < 0, 3.0, np.where(z <= 6, 3.0 + np.sin(np.pi * z / 6),
                                         3.0 * np.sqrt(np.clip(1 - ((z - 6) / 2) ** 2, 0, 1))))


def diente(n_t=96):
    zs = np.r_[np.linspace(-6, 0, 13), np.linspace(0, 6, 61)[1:], 6 + 2 * np.sin(np.linspace(0, np.pi / 2, 30)[1:])]
    ts = np.linspace(0, 2 * np.pi, n_t, endpoint=False)
    V = np.array([[radio(z) * np.cos(t), radio(z) * np.sin(t), z] for z in zs for t in ts])
    V[-n_t:, :2] = 0.0
    F = []
    for i in range(len(zs) - 1):
        for j in range(n_t):
            a, b = i * n_t + j, i * n_t + (j + 1) % n_t
            c, d = a + n_t, b + n_t
            F += [[a, b, d], [a, d, c]]   # normales hacia afuera
    return V, np.array(F)


V, F = diente()
borde = np.array([[3.0 * np.cos(t), 3.0 * np.sin(t), -1.0] for t in np.linspace(0, 2 * np.pi, 24, endpoint=False)])
FU = "arnés: valores de prueba, NO clínicos"


def cotas(**k):
    base = dict(separador_mm=0.1, retencion_mm=0.0, espesor_oclusal_mm=2.0, espesor_periferico_mm=1.5, impronta_mm=0.0,
                espesor_minimo_mm=1.0, fuente=FU)
    return CotasFerula(**{**base, **k})


def corte(r, z, paso=0.2):
    """Radios interno y externo de la férula a la altura z (el corte por el plano XZ, lado +X)."""
    Vm = r["vertices"]
    cerca = (np.abs(Vm[:, 2] - z) < paso * 0.75) & (np.abs(Vm[:, 1]) < 0.6) & (Vm[:, 0] > 0)
    x = Vm[cerca, 0]
    return (float(x.min()), float(x.max())) if len(x) else (None, None)


def cima(r):
    Vm = r["vertices"]
    c = np.hypot(Vm[:, 0], Vm[:, 1]) < 0.4
    return float(Vm[c, 2].min()), float(Vm[c, 2].max())


# ══ 1. LA OCUPACIÓN POR COLUMNA ══
x0, paso = np.array([-6.0, -6.0]), 0.2
ix, iy, z, sube = columnas(V, F, x0, paso, 60, 60)
M = ocupacion(ix, iy, z, sube, -7.0, paso, (60, 60, 80))
gz = -7.0 + (np.arange(80) + 0.5) * paso
i0 = 30  # la columna x ≈ 0,1
gx = x0[0] + (np.arange(60) + 0.5) * paso
col = M[np.argmin(np.abs(gx - 3.5)), np.argmin(np.abs(gx - 0.1))]
# en x = 3,5: dentro del bulbo donde r(z) > 3,5 (z de 1 a 5), vacío abajo (retención) y arriba
z_den = gz[col]
ok(len(z_den) and abs(z_den.min() - 1.0) < 0.25 and abs(z_den.max() - 5.0) < 0.25 and not col[gz < 0.5].any(),
   "la columna en x = 3,5 está llena de z ≈ 1 a 5 y vacía debajo (la retención)", f"{z_den.min() if len(z_den) else None} a {z_den.max() if len(z_den) else None}")

# ══ 2. SIN RETENCIÓN: BLOQUEO, SEPARADOR Y ESPESORES ══
r = disenar(V, F, [0, 0, 1], borde, cotas())
ok(r["aprueba"] and r["estanca"], "la férula sobre el diente analítico sale estanca y aprueba", "; ".join(r["avisos"]))
zi, zs_ = cima(r)
ok(abs(zi - 8.1) < 0.12, "separador: el intradós está a 0,1 mm de la cúspide (z = 8,1)", f"{zi:.3f}")
ok(abs(zs_ - 10.1) < 0.12, "espesor oclusal: la cara de arriba a 2,0 mm del intradós (z = 10,1)", f"{zs_:.3f}")
ri, re = corte(r, 0.0)
ok(ri is not None and abs(ri - 4.1) < 0.15, "bloqueo: en z = 0 el intradós está en el ecuador + separador (4,1), no en el diente (3,0)", f"{ri}")
ok(re is not None and abs(re - 5.6) < 0.15, "espesor periférico: la pared de afuera a 1,5 mm (5,6)", f"{re}")
ok(r["separador"] and abs(r["separador"]["mediana_mm"] - 0.1) < 0.06 and r["separador"]["adentro_del_diente"] == 0,
   "separador REAL (la base contra el escaneo): mediana ≈ 0,1 y nada adentro del diente", f"{r['separador']}")
ok(r["espesor"]["min_mm"] is not None and abs(r["espesor"]["min_mm"] - 1.5) < 0.12 and abs(r["espesor"]["oclusal_mediana_mm"] - 2.0) < 0.15,
   "espesor REAL: lo más fino es el periférico (1,5) y el oclusal (caras que miran arriba) da 2,0", f"{r['espesor']}")
ok(r["retencion"]["entra_mm"] == 0.0, "sin retención permitida la férula no entra en la retención")
ok(r["retencion"]["retentivo_antes_mm3"] > 20, "pero la retención estaba (volumen bajo el ecuador, sobre el borde)",
   f"{r['retencion']['retentivo_antes_mm3']:.1f} mm³")
ok(r["vertices"][:, 2].min() > -1.3, "el borde: nada por debajo de z = −1 (más la resolución)", f"{r['vertices'][:, 2].min():.2f}")

# EL SEPARADOR EN EL BORDE DE UN AGUJERO DEL ESCANEO: marching cubes deja la base más cerca del borde del agujero que lo
# declarado; se lleva hasta el separador y el agujero se avisa. Contraprueba: sin agujero, ni aviso ni agujeros
_c = V[F].mean(1)
_hueco = (np.abs(_c[:, 2] - 4.5) < 0.6) & (np.abs(np.arctan2(_c[:, 1], _c[:, 0])) < 0.25)
rh = disenar(V, F[~_hueco], [0, 0, 1], borde, cotas())
sh = rh["separador"]
ok(sh["min_antes_de_empujar_mm"] < 0.06 and sh["min_mm"] >= 0.094 and sh["agujeros_debajo"] == 1 and sh["adentro_del_diente"] == 0
   and any("agujero(s) debajo de la férula" in x for x in rh["avisos"]) and rh["estanca"],
   "con un agujero en la pared: la base quedaba a menos de 0,06 del borde; se lleva al separador (0,1 − 5 µm) y se avisa",
   f"{sh['min_antes_de_empujar_mm']:.3f} → {sh['min_mm']:.3f} mm, {sh['empujados']} vértices")
ok(r["separador"]["agujeros_debajo"] == 0 and not any("agujero" in x for x in r["avisos"]) and r["separador"]["min_mm"] >= 0.094,
   "contraprueba: sin agujero no hay aviso, y el mínimo también llega al separador", f"{r['separador']['min_mm']:.3f}")
# contraprueba del separador
r2 = disenar(V, F, [0, 0, 1], borde, cotas(separador_mm=0.3))
ok(abs(cima(r2)[0] - 8.3) < 0.12, "contraprueba: con 0,3 mm de separador el intradós sube a 8,3", f"{cima(r2)[0]:.3f}")

# ══ 3. CON RETENCIÓN: ENTRA LO PERMITIDO ══
r3 = disenar(V, F, [0, 0, 1], borde, cotas(retencion_mm=0.3))
ri3, _ = corte(r3, 0.0)
ok(ri3 is not None and abs(ri3 - 3.7) < 0.15, "retención 0,3: en z = 0 el intradós entra a 3,7 (ecuador − 0,3)", f"{ri3}")
ok(abs(r3["retencion"]["entra_mm"] - 0.3) < 0.1, "y lo medido dice que entra 0,3 mm", f"{r3['retencion']['entra_mm']:.3f}")

# ══ 4. EL ANTAGONISTA: IMPRONTA Y ESPESOR ══
plano = (np.array([[-20, -20, 12.0], [20, -20, 12.0], [20, 20, 12.0], [-20, 20, 12.0]]), np.array([[0, 2, 1], [0, 3, 2]]))
r4 = disenar(V, F, [0, 0, 1], borde, cotas(impronta_mm=0.4, espesor_minimo_mm=1.0), antagonista=plano)
ok(r4["antagonista"] and abs(r4["antagonista"]["apertura_mm"] + 2.3) < 0.15,
   "antagonista plano en z = 12, férula hasta 10,1, impronta 0,4: se cierra 2,3 mm", f"{r4['antagonista']}")
ok(abs(cima(r4)[1] - 9.7) < 0.12, "y la cara de arriba queda en 9,7 (la impronta)", f"{cima(r4)[1]:.3f}")
ok(r4["aprueba"], "con 1,6 mm de espesor que quedan y mínimo 1,0, aprueba", "; ".join(r4["avisos"]))
r5 = disenar(V, F, [0, 0, 1], borde, cotas(impronta_mm=0.4, espesor_periferico_mm=2.0, espesor_minimo_mm=1.8), antagonista=plano)
ok(not r5["aprueba"] and any("baja a" in a for a in r5["avisos"]), "contraprueba: con mínimo 1,8 la impronta lo deja fino y no aprueba",
   "; ".join(r5["avisos"])[:120])

# ══ 4'. EL CIERRE POR EL ARCO ══
# El mismo plano en z = 12, pero cerrando como la boca: gira sobre un eje de cóndilos 40 mm atrás, a la altura del plano
# (así el plano girado sigue pasando por el eje y queda z(x) = 12 − tan φ·(x + 40)). La impronta ya no es pareja: es una
# cuña, honda adelante. Se verifica con la pose devuelta: (1) la férula queda toda debajo del plano girado; (2) la
# férula sin antagonista sobresale de ese plano lo pedido (0,4), medido sobre sus propios vértices; (3) la cara impresa
# tiene la pendiente del plano, y la del cierre vertical es cero (contraprueba).
from articulador import pose as _pose  # noqa: E402
MO = {"incisal": np.array([10.0, 0, 12.0]), "condilo_izquierdo": np.array([-40.0, 25.0, 12.0]),
      "condilo_derecho": np.array([-40.0, -25.0, 12.0]), "arriba": np.array([0, 0, 1.0]), "adelante": np.array([1.0, 0, 0]),
      "izquierda": np.array([0, 1.0, 0]), "fuente": "arnés"}


def _sobre(Vm, giro):
    """Altura de cada vértice sobre el plano del antagonista en la pose `giro` (férula en la mandíbula: el maxilar se
    mueve con la inversa)."""
    T = np.linalg.inv(_pose(MO, MO["condilo_izquierdo"], MO["condilo_derecho"], giro))
    n = T[:3, :3] @ np.array([0, 0, 1.0])
    p0 = T[:3, :3] @ np.array([0, 0, 12.0]) + T[:3, 3]
    return (np.asarray(Vm) - p0) @ n


r_sin = disenar(V, F, [0, 0, 1], borde, cotas(impronta_mm=0.4, espesor_minimo_mm=1.0))
r_arc = disenar(V, F, [0, 0, 1], borde, cotas(impronta_mm=0.4, espesor_minimo_mm=1.0), antagonista=plano,
                arco={"montaje": MO, "en": "mandibula"})
ar = (r_arc["antagonista"] or {}).get("arco") or {}
g_ = ar.get("giro_grados", 0.0)
ok(r_arc["antagonista"]["modo"] == "arco" and g_ < 0 and r_arc["antagonista"]["apertura_mm"] < 0,
   "cierre por el arco: el antagonista gira cerrando (giro y apertura incisal negativos)", f"{ar}")
ok(float(_sobre(r_arc["vertices"], g_).max()) <= 0.12, "toda la férula queda debajo del plano en la pose devuelta",
   f"{float(_sobre(r_arc['vertices'], g_).max()):.3f}")
ok(abs(float(_sobre(r_sin["vertices"], g_).max()) - 0.4) <= 0.12,
   "y la férula sin antagonista sobresale de ese plano lo pedido (0,4), sobre sus propios vértices",
   f"{float(_sobre(r_sin['vertices'], g_).max()):.3f}")


def _pendiente(r):
    Vm = r["vertices"]
    c = (np.abs(Vm[:, 1]) < 0.6) & (np.abs(Vm[:, 0]) < 2.0)
    Vc = Vm[c]
    arriba_ = Vc[Vc[:, 2] > Vc[:, 2].max() - 0.6]
    return float(np.polyfit(arriba_[:, 0], arriba_[:, 2], 1)[0])


esperada = -np.tan(np.radians(-g_))
ok(abs(_pendiente(r_arc) - esperada) < 0.02 and abs(_pendiente(r4)) < 0.01,
   "la cara impresa tiene la pendiente del plano girado; la del cierre vertical, cero (contraprueba)",
   f"arco {_pendiente(r_arc):.4f} (plano {esperada:.4f}) · vertical {_pendiente(r4):.4f}")
# la apertura incisal pedida: 1 mm sobre el escaneo → se alcanza exacta, pero el plano no toca la férula (había 1,9 de
# hueco): se dice cuánto espesor falta y no aprueba
r_ab = disenar(V, F, [0, 0, 1], borde, cotas(impronta_mm=0.4, espesor_minimo_mm=1.0), antagonista=plano,
               arco={"montaje": MO, "en": "mandibula", "apertura_incisal_mm": 1.0})
ab = r_ab["antagonista"]["arco"]
ok(abs(ab["apertura_incisal_mm"] - 1.0) < 0.005 and ab["no_llega_mm"] and ab["no_llega_mm"] > 2.0
   and not r_ab["aprueba"] and any("no toca la férula" in x for x in r_ab["avisos"]),
   "apertura incisal pedida de 1 mm: se alcanza, el antagonista no toca y se dice cuánto espesor falta",
   f"{ab} · {r_ab['avisos'][:1]}")
try:
    disenar(V, F, [0, 0, 1], borde, cotas(impronta_mm=0.4), antagonista=plano, arco={"montaje": MO})
    ok(False, "sin decir en qué arcada va la férula, el arco se niega")
except ValueError as e:
    ok("«maxilar» o «mandibula»" in str(e), "sin decir en qué arcada va la férula, el arco se niega", str(e)[:70])

# ══ 4b. EL BLOQUEO CON CONICIDAD ══
# Con 10° el bloqueo se abre tan(10°) por mm debajo del ecuador (r 4 en z 3): en z = 0, 4 + 3·tan(10°) = 4,53, más el
# separador = 4,63. La contraprueba es la de arriba: con 0° el intradós en z = 0 está en 4,1
r7 = disenar(V, F, [0, 0, 1], borde, cotas(angulo_bloqueo_grados=10.0))
ri7, _ = corte(r7, 0.0)
ok(ri7 is not None and abs(ri7 - (4.0 + 3 * np.tan(np.radians(10)) + 0.1)) < 0.12,
   "bloqueo a 10°: en z = 0 el intradós se abre a 4,63 (4 + 3·tan 10° + separador)", f"{ri7}")
ok(r7["aprueba"] and r7["estanca"], "y la férula con conicidad sale estanca y aprueba", "; ".join(r7["avisos"]))

# ══ 4c. EL APLANADO DEL POSTERIOR ══
# La cara de arriba del diente es una cúpula: en x = ±2 queda más baja que en el centro (10,1). Aplanando del lado x > 0
# (recta x = 0, «hacia» +X), la columna x = +2 sube al plano de lo más alto de ese lado y la x = −2 no se toca.
def techo_en(r, x, y=0.0):
    Vm = r["vertices"]
    c = np.hypot(Vm[:, 0] - x, Vm[:, 1] - y) < 0.35
    return float(Vm[c, 2].max()) if c.any() else None
r8 = disenar(V, F, [0, 0, 1], borde, cotas(), aplanar={"puntos": [[0, -10, 0], [0, 10, 0]], "hacia": [1, 0, 0]})
plano = r8["aplanado"]["plano_mm"] if r8.get("aplanado") else None
ok(plano is not None and abs(plano - 10.1) < 0.05, "aplanado: el plano está a la altura de lo más alto del lado posterior (10,1)", f"{plano}")
ok(abs(techo_en(r8, 3.0) - plano) < 0.06 and techo_en(r, 3.0) < plano - 0.25,
   "la columna x = +3 sube al plano (sin aplanar quedaba más abajo)", f"{techo_en(r, 3.0):.2f} → {techo_en(r8, 3.0):.2f}")
ok(abs(techo_en(r8, -3.0) - techo_en(r, -3.0)) < 0.05, "contraprueba: del lado anterior (x = −3) no cambia nada",
   f"{techo_en(r, -3.0):.2f} → {techo_en(r8, -3.0):.2f}")
ok(techo_en(r8, 5.3) is None or techo_en(r8, 5.3) < plano - 0.5, "la pared de afuera (x = 5,3) no sube al plano",
   f"{techo_en(r, 5.3)} → {techo_en(r8, 5.3)}")
ok(r8["aprueba"] and r8["estanca"] and r8["espesor"]["min_mm"] >= r["espesor"]["min_mm"] - 0.03,
   "y aplanar sólo agrega: estanca, aprueba, lo más fino no baja", f"{r8['espesor']['min_mm']:.3f} vs {r['espesor']['min_mm']:.3f}")
try:
    disenar(V, F, [0, 0, 1], borde, cotas(), aplanar={"puntos": [[0, -10, 0], [0, 10, 0]], "hacia": [-1, 0, 0]})
    ok(True, "el aplanado del otro lado también corre (es la misma recta)")
except ValueError as e:
    ok(False, "el aplanado del otro lado también corre", str(e))
try:
    disenar(V, F, [0, 0, 1], borde, cotas(), aplanar={"puntos": [[30, -10, 0], [30, 10, 0]], "hacia": [1, 0, 0]})
    ok(False, "una recta con todo del lado anterior se niega")
except ValueError as e:
    ok("no hay férula" in str(e), "una recta con todo del lado anterior se niega", str(e)[:80])

# ══ 4c'. LA RAMPA CANINA ══
# Desde (−1, 0) sobre la cara de arriba hacia +Y, a 30° y 2 mm de ancho: en (−1, 2) la cara sube a z₁ + tan 30°·2 =
# z₁ + 1,155 (la cúpula ahí es más baja); en (−1, 1) a z₁ + 0,577. A 4 mm del costado de la franja (x = +3) no cambia.
z1 = techo_en(r, -1.0, 0.0)
RAMPA = {"puntos": [[-1.0, 0.0, z1], [-1.0, 3.0, z1]], "angulo_grados": 30.0, "ancho_mm": 2.0, "fuente": "prueba"}
rr_ = disenar(V, F, [0, 0, 1], borde, cotas(), rampa=RAMPA)
t30 = np.tan(np.radians(30.0))
# (techo_en toma lo más alto en 0,35 mm de radio: sobre una pendiente de 30° eso suma hasta 0,35·tan 30° = 0,20; la
# diferencia entre dos puntos de la rampa no la tiene)
_d1, _d2 = techo_en(rr_, -1.0, 1.0) - z1, techo_en(rr_, -1.0, 2.0) - z1
ok(abs((_d2 - _d1) - t30) < 0.06 and -0.06 < _d1 - t30 < 0.26,
   "rampa: la cara sube tan(30°) por mm recorrido (0,577 entre 1 y 2 mm; z₁ + 0,577 en 1 mm)",
   f"{techo_en(rr_, -1.0, 1.0) - z1:.3f} · {techo_en(rr_, -1.0, 2.0) - z1:.3f} mm")
ok(abs(techo_en(rr_, 3.0, 2.0) - techo_en(r, 3.0, 2.0)) < 0.05 and rr_["estanca"] and rr_["aprueba"]
   and rr_["rampa"]["agrega_mm3"] > 0,
   "contraprueba: a 4 mm del costado de la franja no cambia, y la férula con rampa queda estanca y aprueba",
   f"{rr_['rampa']}")
r0_ = disenar(V, F, [0, 0, 1], borde, cotas(), rampa={**RAMPA, "angulo_grados": 0.0})
ok(abs(techo_en(r0_, -1.0, 2.0) - z1) < 0.08, "con 0° la rampa es plana a la altura del clic", f"{techo_en(r0_, -1.0, 2.0) - z1:.3f}")
# con el antagonista plano de 4: la rampa no abre la mordida (misma apertura) y donde lo toparía se corta en la huella
_ant = (np.array([[-20, -20, 12.0], [20, -20, 12.0], [20, 20, 12.0], [-20, 20, 12.0]]), np.array([[0, 2, 1], [0, 3, 2]]))
rra = disenar(V, F, [0, 0, 1], borde, cotas(impronta_mm=0.4, espesor_minimo_mm=1.0), antagonista=_ant, rampa=RAMPA)
ok(abs(rra["antagonista"]["apertura_mm"] - r4["antagonista"]["apertura_mm"]) < 1e-9 and rra["rampa"]["topa_con_el_antagonista"],
   "con antagonista la rampa no abre la mordida (la misma apertura) y avisa que topa con la huella",
   f"{r4['antagonista']['apertura_mm']:.3f} vs {rra['antagonista']['apertura_mm']:.3f}")
for k_, txt in (({"fuente": ""}, "no declara"), ({"angulo_grados": 70.0}, "fuera de rango"),
                ({"puntos": [[-1, 0, z1], [-1, 0.5, z1]]}, "separados")):
    try:
        disenar(V, F, [0, 0, 1], borde, cotas(), rampa={**RAMPA, **k_})
        ok(False, f"rampa mal pedida se niega ({txt})")
    except ValueError as e:
        ok(txt in str(e), f"rampa mal pedida se niega ({txt})", str(e)[:70])

# ══ 4d. EL ALISADO (CIERRE MORFOLÓGICO) CON DOS DIENTES ══
# Dos dientes iguales con centros a ±4,5: en el ecuador (r 4) quedan a 1,0 mm, una tronera. Sin alisar la base, la
# férula entra en la tronera (hay material en |x| < 0,3 por debajo del ecuador); con 1 mm de alisado de base, no.
# Arriba, entre las dos cúpulas hay un valle: con 3 mm de alisado superior el techo en x = 0 sube; sin alisar, no.
V1, F1 = diente()
V2 = np.vstack([V1 + [-4.5, 0, 0], V1 + [4.5, 0, 0]])
F2 = np.vstack([F1, F1 + len(V1)])
_t = np.linspace(-np.pi / 2, np.pi / 2, 16)
borde2 = np.vstack([np.c_[4.5 + 3 * np.cos(_t), 3 * np.sin(_t), -np.ones_like(_t)],
                    np.c_[-4.5 - 3 * np.cos(_t), -3 * np.sin(_t), -np.ones_like(_t)]])
# la tronera es una V que abre hacia arriba (1,0 mm en el ecuador z = 3, 2,0 en z = 5). Una bola de 1 mm bajando
# por x = 0 se apoya donde su distancia a las paredes es 1: el cierre rellena por debajo de ella. Lo esperado para la
# férula en x = 0: el fondo de esa bola más el separador (0,1). Sin alisar, la férula baja por la tronera
_zz = np.linspace(-1.0, 8.0, 9001)
_pared = np.c_[4.5 - radio(_zz), _zz]
Z_BOLA = next(zc for zc in np.linspace(3.0, 8.0, 5001) if np.hypot(_pared[:, 0], _pared[:, 1] - zc).min() >= 1.0) - 1.0
def fondo_en_x0(r):
    m = trimesh.Trimesh(r["vertices"], r["caras"], process=False)
    loc, _, _ = m.ray.intersects_location([[0.0, 0.0, -20.0]], [[0.0, 0.0, 1.0]])
    return float(loc[:, 2].min()) if len(loc) else None
r9 = disenar(V2, F2, [0, 0, 1], borde2, cotas())
r10 = disenar(V2, F2, [0, 0, 1], borde2, cotas(suavizado_base_mm=1.0))
f9, f10 = fondo_en_x0(r9), fondo_en_x0(r10)
ok(f9 is not None and f10 is not None and f9 < Z_BOLA - 0.5 and abs(f10 - (Z_BOLA + 0.1)) < 0.2,
   "alisado de base 1 mm: la férula deja de bajar por la tronera y se queda donde se apoya una bola de 1 mm (+ separador)",
   f"fondo en x = 0: {f9:.2f} → {f10:.2f} (bola: {Z_BOLA + 0.1:.2f})")
ok(r10["aprueba"] and r10["separador"]["adentro_del_diente"] == 0, "y no se mete en los dientes", "; ".join(r10["avisos"]))
r11 = disenar(V2, F2, [0, 0, 1], borde2, cotas(suavizado_superior_mm=3.0))
v9, v11 = techo_en(r9, 0.0), techo_en(r11, 0.0)
def bola_rodando(Vm, x, y, rb):
    """Lo esperado del cierre en (x, y): una bola de radio rb apoyada desde arriba sobre los vértices de la férula sin
    alisar (el centro, lo más bajo que no la toca), y lo más bajo de esas bolas sobre el punto."""
    arriba = Vm[Vm[:, 2] > Vm[:, 2].max() - 4 * rb]
    mejor = np.inf
    for cx in np.linspace(x - rb, x + rb, 41):
        for cy in np.linspace(y - rb, y + rb, 41):
            d2 = (arriba[:, 0] - cx) ** 2 + (arriba[:, 1] - cy) ** 2
            q = d2 < rb * rb
            dd = (x - cx) ** 2 + (y - cy) ** 2
            if not q.any() or dd >= rb * rb:
                continue
            zc = float((arriba[q, 2] + np.sqrt(rb * rb - d2[q])).max())
            mejor = min(mejor, zc - np.sqrt(rb * rb - dd))
    return mejor
esperado = bola_rodando(r9["vertices"], 0.0, 0.0, 3.0)
ok(v11 is not None and abs(v11 - esperado) < 0.15 and esperado > v9 + 0.1 and abs(techo_en(r11, 4.5) - techo_en(r9, 4.5)) < 0.05,
   "alisado superior 3 mm: el valle entre las cúpulas (x = 0) sube a donde llega una bola de 3 mm rodando; la cima no cambia",
   f"{v9:.2f} → {v11:.2f} (bola: {esperado:.2f})")
ok(r11["aprueba"] and r11["espesor"]["min_mm"] >= r9["espesor"]["min_mm"] - 0.03 and r11["separador"]["adentro_del_diente"] == 0,
   "y sólo agrega: lo más fino no baja y el intradós no se rellena", f"{r9['espesor']['min_mm']:.3f} → {r11['espesor']['min_mm']:.3f}")

# ══ 5. SIN FUENTE O CON COTAS INCOHERENTES, NO HAY FÉRULA ══
for k, m in ((dict(fuente=""), "sin fuente"), (dict(espesor_minimo_mm=2.0), "el espesor oclusal por debajo del mínimo del material")):
    try:
        disenar(V, F, [0, 0, 1], borde, cotas(**k))
        ok(False, f"{m}: se niega")
    except ValueError as e:
        ok(True, f"{m}: se niega", str(e)[:90])

# ══ 4e. LA COMPENSACIÓN DE LA FRESA ══
# Un hueco que es un pin de radio 0,3 (más fino que una fresa de radio 0,5): la fresa no entra, y el alivio que lo
# arregla son las bolas de radio 0,5 que tocan cada punto desde adentro, centradas a 0,5 hacia el eje (o sea, a 0,2 del
# otro lado): el hueco queda de radio 2·0,5 − 0,3 = 0,7. Contraprueba: un hueco de radio 2 la fresa lo recorre entero.
pf = 0.04
gi, gj, gk = np.indices((60, 60, 30))
rr_ = np.hypot((gi + 0.5) * pf - 1.2, (gj + 0.5) * pf - 1.2)
al, nl = compensar_fresa(0.3 - rr_, 0.5, pf)
r_al = float(rr_[al].max()) if al.any() else 0.0
ok(nl > 0 and abs(r_al - 0.7) <= 1.5 * pf, "el pin de 0,3 con fresa de 0,5: el alivio lo abre a radio 0,7 (2r − ρ)", f"{r_al:.3f}")
ok(not (al & (rr_ < 0.3)).any(), "el alivio es sólo lo de más: no repite el hueco")
gi, gj, gk = np.indices((120, 120, 20))
rr2 = np.hypot((gi + 0.5) * pf - 2.4, (gj + 0.5) * pf - 2.4)
al2, nl2 = compensar_fresa(2.0 - rr2, 0.5, pf)
ok(nl2 == 0 and not al2.any(), "contraprueba: un hueco de radio 2 la fresa de 0,5 lo alcanza entero, sin alivio", f"{nl2} sin alcanzar")
# sobre la férula del bulbo (cúpula de radio 4: ninguna punta más fina que 0,5) no alivia nada, ni siquiera la escalera
# de la grilla (la distancia de la férula es exacta cerca del escaneo)
rf = disenar(V, F, [0, 0, 1], borde, cotas(fresa_mm=1.0))
ok(rf["estanca"] and rf["fresa"]["alivio_mm3"] == 0, "la cúpula ancha con fresa de 1 mm: sin alivio, estanca", f"{rf['fresa']}")

# ══ 6. DATOS REALES: LA ARCADA INFERIOR DE 001 (el antagonista del 16), DE PUNTA A PUNTA ══
# El eje y el borde son las PROPUESTAS del motor (en la pantalla se confirman). Lo que se prueba: que el eje no salga
# torcido (con la diferencia de centroides la franja cubría media arcada), que el borde dé la vuelta a la arcada (las
# troneras partían la franja diente por diente) y que la férula que sale sea estanca, asiente y tenga lo declarado.
BANCO = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos/001_16")
if os.path.isdir(BANCO):
    import trimesh
    from ferula import borde_propuesto, eje_de_la_arcada
    inf = trimesh.load(os.path.join(BANCO, "antagonista.stl"))
    sup = trimesh.load(os.path.join(BANCO, "arcada_preparada.stl"))
    e = eje_de_la_arcada(inf.vertices, inf.faces, sup.vertices)
    ok(abs(e @ np.array([0.0, 1.0, 0.0])) > 0.99, "eje propuesto: la normal del plano de la arcada, hacia el superior", f"{np.round(e, 3)}")
    bp = borde_propuesto(inf.vertices, inf.faces, e, 3.0)
    ok(bp["largo_mm"] > 200, "el borde propuesto da la vuelta a la arcada (no se parte en las troneras)", f"{bp['largo_mm']:.0f} mm")
    rr = disenar(inf.vertices, inf.faces, e, bp["borde"], cotas(retencion_mm=0.1, impronta_mm=0.2), antagonista=(sup.vertices, sup.faces))
    ok(rr["aprueba"] and rr["estanca"], "la férula sobre 001 sale estanca y aprueba", "; ".join(rr["avisos"]))
    ok(abs(rr["separador"]["mediana_mm"] - 0.1) < 0.03 and rr["separador"]["adentro_del_diente"] == 0
       and rr["separador"]["min_mm"] >= 0.094,
       "separador real ≈ 0,1, el mínimo llevado hasta el separador y nada adentro de los dientes", f"{rr['separador']}")
    ok(abs(rr["espesor"]["oclusal_mediana_mm"] - 2.0) < 0.15 and rr["espesor"]["min_mm"] > 1.48,
       "espesor real: oclusal ≈ 2,0; lo más fino, el periférico (1,5) también en las troneras: la cara externa se pone "
       "contra el intradós y la base empujada, no contra el escaneo solo (antes 1,39)", f"{rr['espesor']}")
    rf = disenar(inf.vertices, inf.faces, e, bp["borde"], cotas(retencion_mm=0.1, impronta_mm=0.2, fresa_mm=1.0),
                 antagonista=(sup.vertices, sup.faces))
    ok(rf["estanca"] and rf["fresa"]["alivio_mm3"] > 0 and rf["volumen_mm3"] < rr["volumen_mm3"]
       and rf["fresa"]["alivio_max_mm"] <= 1.0 + 0.2,
       "fresada con fresa de 1 mm: alivia donde no entra (puntas de cúspide), sigue estanca y el alivio no pasa de un diámetro",
       f"{rf['fresa']} · {rf['volumen_mm3']:.0f} vs {rr['volumen_mm3']:.0f} mm³")
    # el mínimo del material igual al periférico: aprueba (antes 28 puntos de las troneras a 1,39) ...
    r6 = disenar(inf.vertices, inf.faces, e, bp["borde"], cotas(retencion_mm=0.1, espesor_minimo_mm=1.5))
    ok(r6["aprueba"] and r6["espesor"]["bajo_minimo"] == 0,
       "con mínimo 1,5 = periférico la férula real aprueba: ningún punto de la pared por debajo", f"{r6['espesor']}")
    # ... y la contraprueba sobre la misma arcada: una impronta de 0,8 deja la cara oclusal en ~1,2 y la medida la ve
    r7 = disenar(inf.vertices, inf.faces, e, bp["borde"], cotas(retencion_mm=0.1, espesor_minimo_mm=1.5, impronta_mm=0.8),
                 antagonista=(sup.vertices, sup.faces))
    ok(not r7["aprueba"] and any("baja a" in a for a in r7["avisos"]),
       "contraprueba: con impronta de 0,8 y mínimo 1,5 no aprueba (la medida, no la cota, ve lo fino)", "; ".join(r7["avisos"])[:120])
    # la rampa sobre la férula real: desde lo más alto de su cara (por el eje) 3 mm hacia otro punto alto de la cara, a 20°. Entre 1,5 y
    # 2,5 mm del arranque la cara sube tan 20°·1,5 = 0,546 (lo de antes ahí es más bajo: se arrancó de lo más alto)
    Vs = np.asarray(r6["vertices"], float)
    p1 = Vs[np.argmax(Vs @ e)]
    # hacia otro punto de la cara de arriba a 3 mm en planta (así la franja queda sobre la férula, no cae por el costado)
    _dp = Vs - p1
    _pl = np.linalg.norm(_dp - np.outer(_dp @ e, e), axis=1)
    _cand = np.nonzero((np.abs(_pl - 3.0) < 0.3) & ((Vs - p1) @ e > -3.0))[0]
    w_ = _dp[_cand[np.argmax(Vs[_cand] @ e)]]
    w_ = w_ - (w_ @ e) * e; w_ /= np.linalg.norm(w_)
    rq = disenar(inf.vertices, inf.faces, e, bp["borde"], cotas(retencion_mm=0.1, espesor_minimo_mm=1.0),
                 rampa={"puntos": [p1.tolist(), (p1 + 3 * w_).tolist()], "angulo_grados": 20.0, "ancho_mm": 3.0, "fuente": "prueba"})
    Vq = np.asarray(rq["vertices"], float)

    def alto_en(q):
        d_ = Vq - q
        c_ = np.linalg.norm(d_ - np.outer(d_ @ e, e), axis=1) < 0.35
        return float((Vq[c_] @ e).max()) if c_.any() else np.nan
    # (lo más alto en 0,35 mm de radio suma lo mismo en dos puntos de adentro de la rampa; en la punta, no: ahí sigue
    # el faldón que baja, por eso se mide en 1 y 2,5 mm)
    sub = alto_en(p1 + 2.5 * w_) - alto_en(p1 + 1.0 * w_)
    ok(rq["estanca"] and abs(sub - np.tan(np.radians(20)) * 1.5) < 0.08 and rq["rampa"]["agrega_mm3"] > 0,
       "rampa sobre la férula real de 001: estanca y la cara sube tan 20° por mm (0,546 en 1,5 mm)", f"{sub:.3f} mm · {rq['rampa']}")
    # LA RAMPA CONTRA EL MOVIMIENTO (`desoclusion`): el articulador mueve la mandíbula con la férula puesta y se mide lo
    # que NO es rampa. La rampa va donde apoya el canino superior derecho en céntrica (el contacto del lado derecho más
    # adelante, a más de 8 mm de la línea media) y hacia donde ese canino se corre respecto de la mandíbula en la
    # lateralidad derecha (el movimiento relativo, del propio articulador), y lo bastante larga para los 3 mm del
    # recorrido (con 4 mm de camino la rampa quedaba de 2,8 en planta: a los 2,5 mm el canino se iba de la punta y volvían
    # los contactos de atrás)
    from articulador import _Simulacion, _cerrar, condilos, montaje, pose, posicion_condilos
    from ferula import desoclusion
    from mordida import PASO_MM
    ma = montaje(sup.vertices, sup.faces, inf.vertices, inf.faces, 101.6, 26.0, "prueba: Bonwill y Balkwill")
    co = condilos({"guia_grados": 30, "bennett_grados": 15}, {"guia_grados": 30, "bennett_grados": 15}, "prueba (no clínicos)")
    fl = rr                                           # la férula de arriba, sin rampa, con impronta
    Vfl = np.asarray(fl["vertices"], float)
    d0 = desoclusion(sup.vertices, sup.faces, None, None, Vfl, fl["caras"], "mandibula", None, ma, co, {"lateral_derecha": 3.0})
    sin_r = d0["movimientos"]["lateral_derecha"]
    sim = _Simulacion(sup.vertices, sup.faces, Vfl, fl["caras"], ma, PASO_MM)
    h0 = sim.holgura_puntos(Vfl, np.eye(4), "mandibula") - d0["holgura_centrica_mm"]
    lado = (Vfl - ma["incisal"]) @ ma["izquierda"]
    adel = (Vfl - ma["incisal"]) @ ma["adelante"]
    cand = np.nonzero(np.isfinite(h0) & (h0 < 0.1) & (lado < -8.0))[0]
    p1 = Vfl[cand[np.argmax(adel[cand])]]
    L3, R3 = posicion_condilos(ma, co, "lateral_derecha", 3.0)
    g3, _ = _cerrar(sim, ma, L3, R3, d0["holgura_centrica_mm"])
    T3 = pose(ma, L3, R3, g3)
    p2 = (p1 - T3[:3, 3]) @ T3[:3, :3]               # el punto del maxilar visto desde la mandíbula movida
    p2 = p1 + 8.0 * (p2 - p1) / max(np.linalg.norm(p2 - p1), 1e-9)

    def con_rampa(ang):
        f_ = disenar(inf.vertices, inf.faces, e, bp["borde"], cotas(retencion_mm=0.1, impronta_mm=0.2), antagonista=(sup.vertices, sup.faces),
                     rampa={"puntos": [p1.tolist(), p2.tolist()], "angulo_grados": ang, "ancho_mm": 4.0, "fuente": "prueba"})
        rp_ = {"puntos": [p1.tolist(), p2.tolist()], "ancho_mm": 4.0}
        return f_, desoclusion(sup.vertices, sup.faces, None, None, f_["vertices"], f_["caras"], "mandibula", rp_, ma, co,
                               {"lateral_derecha": 3.0})["movimientos"]["lateral_derecha"]
    f45, d45 = con_rampa(45.0)
    ok(sin_r["pasos"][-1]["contactos_fuera_de_rampa"] > 0 and d45["resto_separado_desde_mm"] is not None
       and d45["separacion_al_final_mm"] > max(sin_r["separacion_al_final_mm"], 0.0),
       "articulador: sin rampa la férula plana toca en la lateralidad; con la rampa de 45° en el canino lo demás se "
       "separa desde un punto del recorrido y queda más lejos al final",
       f"sin rampa: {sin_r['pasos'][-1]['contactos_fuera_de_rampa']} contactos, {sin_r['separacion_al_final_mm']:.2f} mm · "
       f"45°: separado desde {d45['resto_separado_desde_mm']} mm, {d45['separacion_al_final_mm']:.2f} mm al final")
    # LA RAMPA PROPUESTA desde el camino del canino apoyado en una rampa de 45°: la dirección es la del movimiento relativo
    # de arriba (la misma que se usó a mano), y el largo, el camino en planta + 1 de sobra. Con eso separa al final; con la mitad del camino, al
    # final vuelven los contactos (contraprueba: lo que se midió a mano con 4 mm)
    from ferula import rampa_propuesta
    rp3 = rampa_propuesta(sup.vertices, sup.faces, None, None, Vfl, fl["caras"], "mandibula", p1, ma, co, "lateral_derecha", 3.0,
                          45.0, 1.0, "prueba")
    _up = np.asarray(ma["arriba"], float)
    dir_p = np.subtract(rp3["puntos"][1], rp3["puntos"][0])
    dir_m = (p2 - p1) - ((p2 - p1) @ _up) * _up          # la de a mano, en planta (la rampa se mide en planta)
    cos_ = float(dir_p @ dir_m / np.linalg.norm(dir_p) / np.linalg.norm(dir_m))
    ok(cos_ > 0.95 and rp3["largo_camino_mm"] > 2.0, "rampa propuesta: va (en planta) hacia donde se movía el canino a mano y el camino mide más de 2 mm",
       f"cos {cos_:.3f} · camino {rp3['largo_camino_mm']} · largo {rp3['largo_mm']}")

    def con_puntos(pts):
        f_ = disenar(inf.vertices, inf.faces, e, bp["borde"], cotas(retencion_mm=0.1, impronta_mm=0.2), antagonista=(sup.vertices, sup.faces),
                     rampa={"puntos": pts, "angulo_grados": 45.0, "ancho_mm": 4.0, "fuente": "prueba"})
        return desoclusion(sup.vertices, sup.faces, None, None, f_["vertices"], f_["caras"], "mandibula",
                           {"puntos": pts, "ancho_mm": 4.0}, ma, co, {"lateral_derecha": 3.0})["movimientos"]["lateral_derecha"]
    # Medido 10/12: con 1 mm de sobra NO alcanza —a los 2 mm de recorrido la rampa deja de tocar y vuelven los de atrás—:
    # la rampa, recortada por el antagonista en céntrica, también la montan los dientes vecinos del canino, que van
    # adelante sobre ella. Con 2,5 de sobra sí. La sobra es del laboratorio; la comprobación con el articulador lo ve
    def con_sobra(sb):
        return [rp3["puntos"][0], (np.asarray(rp3["puntos"][0]) + (rp3["largo_camino_mm"] + sb) * dir_p / np.linalg.norm(dir_p)).tolist()]
    d1 = con_puntos(con_sobra(1.0))
    d25 = con_puntos(con_sobra(2.5))
    dc = con_puntos(con_sobra(-0.5 * rp3["largo_camino_mm"]))
    ok(d25["pasos"][-1]["contactos_fuera_de_rampa"] == 0 and d25["resto_separado_desde_mm"] is not None
       and d1["pasos"][-1]["contactos_fuera_de_rampa"] > 0 and dc["pasos"][-1]["contactos_fuera_de_rampa"] > 0,
       "camino + 2,5 separa lo de atrás hasta el final; camino + 1 no alcanza (los vecinos montan la rampa) y la mitad del "
       "camino tampoco (contraprueba)",
       f"+2,5: desde {d25['resto_separado_desde_mm']} · +1: {d1['pasos'][-1]['contactos_fuera_de_rampa']} · mitad: "
       f"{dc['pasos'][-1]['contactos_fuera_de_rampa']} contactos al final")
    # LA SOBRA QUE SEPARA, buscada: con 1 declarado no separa y la bisección encuentra una entre 1 y 2,5 (lo medido a
    # mano), que sí separa (está entre las probadas); contraprueba: con 2,5 declarado no busca nada (una sola prueba)
    from ferula import sobra_que_separa

    def separa_(sb):
        d_ = con_puntos(con_sobra(sb))
        return (d_["pasos"][-1]["contactos_fuera_de_rampa"] == 0 and d_["resto_separado_desde_mm"] is not None,
                {"contactos_al_final": d_["pasos"][-1]["contactos_fuera_de_rampa"]})
    # (tope 2,5 y resolución 0,75 para que sean 3 diseños: con 4 y 0,5 eran 6 y daba lo mismo, 2,5 —1,75 y 2,125 no—)
    bs = sobra_que_separa(separa_, 1.0, tope_mm=2.5, resolucion_mm=0.75)
    b25 = sobra_que_separa(separa_, 2.5, tope_mm=4.0, resolucion_mm=0.75)
    ok(not bs["declarada"]["separa"] and bs["sobra_que_separa_mm"] is not None and 1.0 < bs["sobra_que_separa_mm"] <= 2.5
       and {"sobra_mm": bs["sobra_que_separa_mm"], "separa": True} in bs["probadas"]
       and b25["sobra_que_separa_mm"] == 2.5 and len(b25["probadas"]) == 1,
       "la sobra que separa: con 1 declarado propone una entre 1 y 2,5 que sí separa; con 2,5 declarado no busca",
       f"{bs['sobra_que_separa_mm']} · probadas {bs['probadas']}")
    # el cierre por el arco sobre 001: estanca, la impronta llega a lo pedido y la apertura incisal sale negativa o
    # positiva según el escaneo (el vertical da el mismo signo)
    rarc = disenar(inf.vertices, inf.faces, e, bp["borde"], cotas(retencion_mm=0.1, impronta_mm=0.2), antagonista=(sup.vertices, sup.faces),
                   arco={"montaje": ma, "en": "mandibula"})
    aa = rarc["antagonista"]["arco"]
    ok(rarc["estanca"] and aa and np.sign(aa["apertura_incisal_mm"]) == np.sign(rr["antagonista"]["apertura_mm"])
       and abs(aa["hueco_min_mm"] + 0.2) <= 0.25,
       "cierre por el arco sobre 001: estanca, entra 0,2 en el antagonista y abre hacia el mismo lado que el vertical",
       f"{aa} · vertical {rr['antagonista']['apertura_mm']:.3f}")
    f0, d0r = con_rampa(0.0)
    ok(d0r["resto_separado_desde_mm"] is None or d0r["separacion_al_final_mm"] < d45["separacion_al_final_mm"],
       "contraprueba: con la rampa a 0° (plana) no separa como la de 45°",
       f"0°: desde {d0r['resto_separado_desde_mm']}, {d0r['separacion_al_final_mm']:.2f} mm")
else:
    print("(sin el banco de preparaciones: se saltea la arcada real)")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
