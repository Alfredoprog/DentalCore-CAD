"""Pruebas de Motor/barra.py — python3 pruebas/barra.py

Contra una encía ANALÍTICA: el plano z = 0 (y una variante con un bulto de 1 mm debajo del segmento). Dos implantes a
x = ±10 con la plataforma 1 mm debajo de la encía y eje +Z; sección de 2 × 4 (área 8 exacta, o 4 + π con esquinas de
radio 1); separación 0,5. Cada número con su contraprueba.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from barra import CotasBarra, area_seccion, curva_central, disenar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def encia(z=lambda x, y: 0 * x, lado=(26.0, 26.0), paso=0.25):
    xs = np.arange(-lado[0], lado[0] + 1e-9, paso)
    ys = np.arange(-lado[1], lado[1] + 1e-9, paso)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    V = np.c_[X.ravel(), Y.ravel(), z(X, Y).ravel()]
    ny = len(ys)
    F = []
    for i in range(len(xs) - 1):
        for j in range(ny - 1):
            a = i * ny + j
            F += [[a, a + ny, a + ny + 1], [a, a + ny + 1, a + 1]]
    return V, np.array(F)


def cotas(**k):
    base = dict(alto_mm=4.0, ancho_mm=2.0, radio_esquina_mm=0.0, separacion_encia_mm=0.5, area_conector_mm2=6.0,
                diametro_pilar_mm=4.0, fuente="prueba analítica (no clínica)")
    base.update(k)
    return CotasBarra(**base)


DOS = [{"punto": [-10, 0, -1], "eje": [0, 0, 1]}, {"punto": [10, 0, -1], "eje": [0, 0, 1]}]
V0, F0 = encia()

# 1. la curva central pasa por los implantes y, con dos, es la recta
C = curva_central(np.array([[-10, 0], [10, 0]]), 0.2)
ok(np.allclose(C[0], [-10, 0]) and np.allclose(C[-1], [10, 0]) and np.abs(C[:, 1]).max() < 1e-9
   and abs(np.sum(np.linalg.norm(np.diff(C, axis=0), axis=1)) - 20) < 1e-6,
   "la curva central de dos implantes es la recta entre ellos (largo 20)")

# 2. encía plana, sección 2 × 4
r = disenar(V0, F0, DOS, cotas())
s, g = r["seccion"], r["separacion"]
ok(r["estanca"], "sale estanca", f"volumen {r['volumen_mm3']} mm³")
# el volumen a mano: segmento 20 × 8 + dos cilindros r = 2 de z = −1 a 4,5, menos la mitad del segmento que queda adentro
# de cada pilar (|lat| ≤ 1 dentro del círculo: ∫ √(4 − x²) dx de −1 a 1, por 4 de alto)
from scipy.integrate import quad  # noqa: E402
dentro = quad(lambda x: np.sqrt(4 - x * x), -1, 1)[0] * 4
v_mano = 160 + 2 * np.pi * 4 * 5.5 - 2 * dentro
ok(abs(r["volumen_mm3"] - v_mano) / v_mano < 0.01, "el volumen es el calculado a mano (±1 %)", f"{r['volumen_mm3']} contra {v_mano:.1f}")
ok(abs(g["min_mm"] - 0.5) <= 0.03, "la separación medida a la encía es la pedida (0,5)", f"{g['min_mm']} mm")
ok(abs(s["area_min_mm2"] - 8) / 8 < 0.02 and abs(s["area_mediana_mm2"] - 8) / 8 < 0.02,
   "la sección medida es 2 × 4 = 8 mm² (±2 %)", f"mín {s['area_min_mm2']}, mediana {s['area_mediana_mm2']} en {s['cortes']} cortes")
ok(r["aprueba"] and abs(r["largo_mm"] - 20) < 0.01 and r["divergencia_grados"] == [0.0, 0.0],
   "aprueba (8 ≥ 6 mm² pedidos), largo 20, sin divergencia", str(r["avisos"])[:160])
# los pilares llegan a la plataforma: lo más bajo de la barra es z = −1
ok(abs(r["vertices"][:, 2].min() - (-1)) < 0.1, "los pilares bajan hasta la plataforma (z = −1)",
   f"{r['vertices'][:, 2].min():.3f}")

# 3. esquinas de radio 1: área 2·(4 − 2) + π = 7,142
r1 = disenar(V0, F0, DOS, cotas(radio_esquina_mm=1.0))
a1 = r1["seccion"]["area_mediana_mm2"]
ok(abs(a1 - (4 + np.pi)) / (4 + np.pi) < 0.02, "con esquinas de radio 1 la sección es 4 + π = 7,14 (±2 %)", f"{a1}")

# CONTRAPRUEBA: un conector pedido de 9 mm² con una sección de 8 no aprueba, y dice dónde y cuánto
r9 = disenar(V0, F0, DOS, cotas(area_conector_mm2=9.0))
ok(not r9["aprueba"] and any("menos que los 9.0 mm²" in x for x in r9["avisos"]),
   "contraprueba: con 9 mm² pedidos y 8 de sección no aprueba", str(r9["avisos"])[:160])
# CONTRAPRUEBA: con separación 0 el segmento apoya en la encía
r0 = disenar(V0, F0, DOS, cotas(separacion_encia_mm=0.0))
ok(r0["separacion"]["min_mm"] < 0.03, "contraprueba: con separación 0 el segmento toca la encía",
   f"{r0['separacion']['min_mm']} mm")

# 4. un bulto de 1 mm en la encía debajo del medio: la base sube y la separación vale en TODA la huella
Vb, Fb = encia(lambda x, y: 1.0 * np.exp(-(x ** 2 + y ** 2) / 4.0))
rb = disenar(Vb, Fb, DOS, cotas())
ok(rb["estanca"] and rb["separacion"]["min_mm"] >= 0.5 - 0.03,
   "con un bulto de 1 mm debajo, la separación sigue siendo ≥ 0,5 en toda la huella", f"{rb['separacion']['min_mm']} mm")
z_medio = rb["vertices"][np.abs(rb["vertices"][:, 0]) < 0.2][:, 2]
ok(abs(z_medio.min() - 1.5) < 0.1, "y la base sube sobre el bulto (1 + 0,5)", f"base en x = 0: {z_medio.min():.3f}")

# 5. tres implantes en arco (radio 20): la sección se mide perpendicular a la curva y sigue siendo 8
arco = [{"punto": [20 * np.sin(t), 20 * np.cos(t) - 20, -1], "eje": [0, 0, 1]} for t in np.radians([-35, 0, 35])]
ra = disenar(V0, F0, arco, cotas())
ok(ra["estanca"] and abs(ra["seccion"]["area_mediana_mm2"] - 8) / 8 < 0.03 and ra["separacion"]["min_mm"] >= 0.47,
   "en arco (3 implantes) sale estanca, sección 8 perpendicular a la curva, separación 0,5",
   f"{ra['seccion']}, {ra['separacion']}")

# 6. implantes divergentes ±5°: el eje común es la media y se informa cuánto se aparta cada uno
d = np.radians(5)
div = [{"punto": [-10, 0, -1], "eje": [-np.sin(d), 0, np.cos(d)]}, {"punto": [10, 0, -1], "eje": [np.sin(d), 0, np.cos(d)]}]
rd = disenar(V0, F0, div, cotas())
ok(np.allclose(rd["divergencia_grados"], [5, 5], atol=0.01) and np.allclose(rd["eje_comun"], [0, 0, 1], atol=1e-9)
   and any("eje común" in x for x in rd["avisos"]), "implantes a ±5°: eje común vertical y 5° de cada uno, avisado",
   str(rd["divergencia_grados"]))

# 8. LOS PERFILES: la sección medida contra la analítica de cada forma (las medidas, como siempre, del catálogo)
#    redonda Ø3: π·1,5² = 7,069 · ovalada 2,5 × 4: π·1,25·2 = 7,854 · Hader cabeza Ø3, alto 4,5, alma 1,2:
#    π·1,5² + 1,2·(4,5 − 1,5) − (0,6·√(1,5² − 0,6²) + 1,5²·asen(0,6/1,5)) = 7,069 + 3,6 − 1,751 = 8,918
for perfil, k in (("redondo", dict(ancho_mm=3.0, alto_mm=3.0)), ("ovalado", dict(ancho_mm=2.5, alto_mm=4.0)),
                  ("hader", dict(ancho_mm=3.0, alto_mm=4.5, alma_mm=1.2))):
    c_ = cotas(perfil=perfil, **k)
    rp_ = disenar(V0, F0, DOS, c_)
    am = rp_["seccion"]["area_mediana_mm2"]
    ok(rp_["estanca"] and abs(am - area_seccion(c_)) / area_seccion(c_) < 0.025 and abs(rp_["separacion"]["min_mm"] - 0.5) <= 0.04,
       f"perfil {perfil}: estanca, sección medida = la analítica {area_seccion(c_):.3f} (±2,5 %) y separación 0,5",
       f"{am} · sep {rp_['separacion']['min_mm']}")
ok(abs(area_seccion(cotas(perfil="hader", ancho_mm=3.0, alto_mm=4.5, alma_mm=1.2)) - 8.918) < 0.002,
   "la fórmula de la Hader da 8,918 (cuenta a mano en el comentario)")
for k, txt in ((dict(perfil="redondo", ancho_mm=3.0, alto_mm=4.0), "un solo diámetro"), (dict(perfil="hader", alma_mm=0.0), "alma"),
               (dict(perfil="ovalado", radio_esquina_mm=0.5), "radio de esquina"), (dict(perfil="trapecio"), "perfil"),
               (dict(alma_mm=1.0), "alma")):
    try:
        disenar(V0, F0, DOS, cotas(**k))
        ok(False, f"perfil mal pedido se niega ({txt})")
    except ValueError as e:
        ok(txt in str(e), f"perfil mal pedido se niega ({txt})", str(e)[:70])

# 9. LA ESTRUCTURA SECUNDARIA sobre la barra rectangular 2 × 4: holgura 0,3 y espesor 1,0. Arriba del segmento (techo en
#    z = 0,5 + 4 = 4,5) el hueco empieza en 4,8 y el material llega a 5,8; abajo termina a la altura de la base (0,5)
SEC = {"holgura_mm": 0.3, "espesor_mm": 1.0, "fuente": "prueba analítica (no clínica)"}
rs = disenar(V0, F0, DOS, cotas(), secundaria=SEC)
q = rs["secundaria"]
ok(q["aprueba"] and q["estanca"] and q["puntos_con_barra_encima"] == 0,
   "secundaria: estanca, aprueba y ningún punto tiene barra encima (sale por el eje común)", f"{q['avisos']}")
ok(abs(q["holgura"]["arriba_mediana_mm"] - 0.3) <= 0.1 and abs(q["espesor"]["arriba_mediana_mm"] - 1.0) <= 0.15
   and q["holgura"]["min_mm"] >= 0.3 - 0.15,
   "arriba: holgura 0,3 y espesor 1,0 medidos; la holgura no baja de 0,3 en ningún lado (± un paso)",
   f"{q['holgura']} · {q['espesor']}")
ok(abs(q["vertices"][:, 2].min() - 0.5) < 0.2 and abs(q["vertices"][:, 2].max() - 5.8) < 0.2,
   "la secundaria va de la base de la barra (0,5) a techo + holgura + espesor (5,8)",
   f"{q['vertices'][:, 2].min():.2f} a {q['vertices'][:, 2].max():.2f}")
# la Hader tiene retención debajo de la cabeza: la secundaria NO entra ahí (sería imposible sacarla). Debajo del centro
# de la cabeza (z < 0,5 + 4,5 − 1,5 = 3,5), entre el alma (|y| ≤ 0,6) y el borde de la cabeza (|y| < 1,5), no hay
# material de la secundaria: queda hueco
rh = disenar(V0, F0, DOS, cotas(perfil="hader", ancho_mm=3.0, alto_mm=4.5, alma_mm=1.2), secundaria=SEC)
qh = rh["secundaria"]
Vh = qh["vertices"]
lejos = np.abs(Vh[:, 0]) < 7.0                    # entre los pilares, lejos de las puntas
bajo_cabeza = lejos & (np.abs(Vh[:, 1]) < 1.5 - 0.05) & (Vh[:, 2] < 3.5 - 0.05)
ok(qh["aprueba"] and qh["puntos_con_barra_encima"] == 0 and not bajo_cabeza.any(),
   "Hader: la secundaria aprueba y no entra debajo de la cabeza (la retención queda hueca: sale por el eje)",
   f"{int(bajo_cabeza.sum())} vértices debajo de la cabeza · {qh['avisos']}")
for k, txt in (({"fuente": ""}, "no declara"), ({"espesor_mm": 0.1}, "fuera de rango"), ({"holgura_mm": 0.1}, "1,5 pasos")):
    try:
        disenar(V0, F0, DOS, cotas(), secundaria={**SEC, **k})
        ok(False, f"secundaria mal pedida se niega ({txt})")
    except ValueError as e:
        ok(txt in str(e), f"secundaria mal pedida se niega ({txt})", str(e)[:70])

# 7. negativas
for nombre, f in (("sin fuente", lambda: cotas(fuente="")), ("fuente supuesta", lambda: cotas(fuente="supuesta"))):
    try:
        disenar(V0, F0, DOS, f())
        ok(False, f"{nombre}: se niega")
    except ValueError as e:
        ok("fuente" in str(e), f"{nombre}: se niega", str(e)[:80])
try:
    disenar(V0, F0, [{"punto": [-1.5, 0, -1], "eje": [0, 0, 1]}, {"punto": [1.5, 0, -1], "eje": [0, 0, 1]}], cotas())
    ok(False, "pilares que se pisan: se niega")
except ValueError as e:
    ok("se pisan" in str(e), "pilares que se pisan: se niega", str(e)[:80])

print(f"\n{fallos} fallos")

# LA REDUCCIÓN DESDE EL ENCERADO: un «encerado» (caja) sobre el centro del segmento (|x| ≤ 6, lejos de los pilares en
# ±10) con el techo en z = 9. La barra: base 0,5 y techo 4,5. Con 5,5 de espacio el techo baja a 3,5 ahí → la sección
# 2 × 3 = 6 mm²; el espacio medido es el pedido; los pilares no cambian. Contraprueba: con 4 de espacio (techo 5) no
# cambia nada (8 mm²). Sin fuente no reduce, y si no deja lugar, lo dice
import trimesh as _tm  # noqa: E402
_caja = _tm.creation.box([12, 6, 3]); _caja.apply_translation([0, 0, 7.5])
_enc = lambda esp, fu="prueba (no clínica)": {"V": np.asarray(_caja.vertices), "F": np.asarray(_caja.faces), "espacio_mm": esp, "fuente": fu}  # noqa: E731
# la caja tiene vértices sólo en sus esquinas: se subdivide para que haya puntos en la huella
_caja = _caja.subdivide_to_size(0.4)
re_ = disenar(V0, F0, DOS, cotas(), encerado=_enc(5.5))
re4 = disenar(V0, F0, DOS, cotas(), encerado=_enc(4.0))
ok(abs(re_["seccion"]["area_min_mm2"] - 6) / 6 < 0.03 and abs(re_["encerado"]["espacio_min_mm"] - 5.5) <= 0.15
   and abs(re_["vertices"][:, 2].max() - 4.5) < 0.1 and re_["encerado"]["reducido_mm"] > 10 and re_["estanca"],
   "encerado a 9 con 5,5 de espacio: el techo baja a 3,5 sobre él (6 mm²), el espacio medido es el pedido y los pilares "
   "siguen hasta 4,5", f"{re_['seccion']} · {re_['encerado']} · z máx {re_['vertices'][:, 2].max():.2f}")
ok(abs(re4["seccion"]["area_min_mm2"] - 8) / 8 < 0.02 and re4["encerado"]["reducido_mm"] == 0,
   "contraprueba: con 4 de espacio (techo 5, por encima de 4,5) no se reduce nada", f"{re4['seccion']} · {re4['encerado']}")
def _err(f):
    try:
        f()
    except ValueError as e:
        return str(e)
    return ""
ok("fuente" in _err(lambda: disenar(V0, F0, DOS, cotas(), encerado=_enc(5.5, ""))) and
   "no deja lugar" in _err(lambda: disenar(V0, F0, DOS, cotas(), encerado={**_enc(6.0), "V": np.asarray(_caja.vertices) - [0, 0, 2.2]})),
   "sin fuente no reduce; con el encerado a 6,8 y 6 de espacio (techo a 0,8, casi en la base) dice que no deja lugar")


# EL ENCERADO INCLINADO DE COSTADO (la forma que escondía la caja de techo plano): la superficie z = 8 + 0,5·y sobre el
# centro (|x| ≤ 6, |y| ≤ 3), espacio 5. «plano»: el techo es lo más BAJO en la huella (y = −1 → 7,5) menos 5 = 2,5 →
# sección 2 × 2 = 4 y el espacio medido 5,0 también del lado bajo (con lo más alto, 3,5, el lado bajo quedaba a 4,0).
# «anatomica»: el techo sigue la superficie (2,5 a 3,5 en el ancho) → sección 2 × 2,5 = 5, espacio 5,0
_Vi, _Fi = encia(z=lambda x, y: 8 + 0.5 * y, lado=(6.0, 3.0), paso=0.25)
_ei = lambda forma: {"V": _Vi, "F": _Fi, "espacio_mm": 5.0, "fuente": "prueba (no clínica)", "forma": forma}  # noqa: E731
_pl, _an = disenar(V0, F0, DOS, cotas(), encerado=_ei("plano")), disenar(V0, F0, DOS, cotas(), encerado=_ei("anatomica"))
ok(abs(_pl["seccion"]["area_min_mm2"] - 4) / 4 < 0.04 and abs(_pl["encerado"]["espacio_min_mm"] - 5) <= 0.15 and _pl["estanca"],
   "encerado inclinado, «plano»: techo por lo más bajo de la huella → sección 4 y el espacio 5,0 en todo el ancho",
   f"{_pl['seccion']} · {_pl['encerado']}")
ok(abs(_an["seccion"]["area_min_mm2"] - 5) / 5 < 0.04 and abs(_an["encerado"]["espacio_min_mm"] - 5) <= 0.15 and _an["estanca"]
   and _an["encerado"]["forma"] == "anatomica",
   "«anatomica»: el techo sigue la superficie → sección 5 (2 × 2,5) con el espacio 5,0", f"{_an['seccion']} · {_an['encerado']}")
try:
    disenar(V0, F0, DOS, cotas(), encerado=_ei("ondulado"))
    ok(False, "una forma inventada se niega")
except ValueError as _x:
    ok("plano" in str(_x), "contraprueba: una forma de reducción inventada se niega", str(_x)[:80])


# LA SECCIÓN POR PUNTOS (la exacta de un catálogo): un rectángulo 2 × 4 dado como puntos tiene que dar lo mismo que el
# rectangular; un trapecio de base 3, techo 1,5 y alto 4 (área 9, calculada a mano) se mide 9; mal copiado (la caja no
# coincide con las cotas) o con el contorno cruzado, se niega
_rr = disenar(V0, F0, DOS, cotas())
_rp = disenar(V0, F0, DOS, cotas(perfil="puntos", puntos=[[-1, 0], [1, 0], [1, 4], [-1, 4]]))
_tp = disenar(V0, F0, DOS, cotas(perfil="puntos", ancho_mm=3.0, area_conector_mm2=6.0,
                                 puntos=[[-1.5, 0], [1.5, 0], [0.75, 4], [-0.75, 4]]))
ok(abs(_rp["seccion"]["area_mediana_mm2"] - _rr["seccion"]["area_mediana_mm2"]) < 0.02
   and abs(_rp["volumen_mm3"] - _rr["volumen_mm3"]) / _rr["volumen_mm3"] < 0.005 and _rp["estanca"],
   "sección por puntos: el rectángulo 2 × 4 en puntos da la misma sección y el mismo volumen que el rectangular",
   f"{_rp['seccion']['area_mediana_mm2']} / {_rr['seccion']['area_mediana_mm2']} · {_rp['volumen_mm3']} / {_rr['volumen_mm3']}")
ok(abs(_tp["seccion"]["area_mediana_mm2"] - 9) / 9 < 0.02 and abs(_tp["area_analitica_mm2"] - 9) < 1e-9 and _tp["estanca"],
   "el trapecio 3 / 1,5 × 4 se mide 9 mm² (±2 %), la calculada a mano", f"{_tp['seccion']} · {_tp['area_analitica_mm2']}")
def _neg(**k):
    try:
        cotas(**k).verificar()
    except ValueError as e:
        return str(e)
    return ""
ok("revisar lo copiado" in _neg(perfil="puntos", puntos=[[-1, 0], [1, 0], [1, 3], [-1, 3]])
   and "se cruza" in _neg(perfil="puntos", puntos=[[-1, 0], [1, 4], [1, 0], [-1, 4]])
   and "son de la sección" in _neg(puntos=[[-1, 0], [1, 0], [1, 4]]),
   "contraprueba: puntos que no miden lo que dicen las cotas, un contorno cruzado o puntos en otro perfil se niegan")

sys.exit(1 if fallos else 0)
