"""Pruebas de Motor/sanear_escaneo.py — python3 pruebas/sanear_escaneo.py

LO QUE MANDA ACÁ: cada defecto se inyecta en una forma de valor conocido (una cúpula en grilla, con su borde exterior
de 4·(n−1) aristas) y se tiene que DETECTAR CON LA CUENTA EXACTA y REPARAR. Y la contraprueba que sostiene todo lo
demás: la cúpula limpia reporta cero y sale idéntica, bit a bit. Un saneado que «arregla» una malla sana está
cambiando geometría que nadie le pidió cambiar.

Después, contra datos reales: las arcadas de figshare y las arcadas preparadas del banco (que tienen la verdad del
margen): ningún vértice a menos de 1 mm del margen se mueve.
"""
import glob
import json
import os
import sys
import tempfile
import time

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sanear_escaneo import (autointersecciones, diagnosticar, enfrentadas, entre_arcadas, leer,  # noqa: E402
                            sanear, umbrales_con_fuente)

fallos = 0
CASOS = os.path.expanduser("~/Desktop/datasets/figshare_cbct_ios/casos")
BANCO = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos")


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


# ══ LA FORMA ANALÍTICA ══════════════════════════════════════════════════════════════════════════════════════════════
# Una cúpula z = altura + k·(x² + y²) sobre una grilla de n×n, paso h, caras antihorarias vistas desde +z. Con k < 0
# es una arcada abstracta: el borde abajo (apical), la malla hacia arriba (oclusal +z), normales hacia afuera.
N, H = 61, 0.25


def cupula(k=-0.04, altura=3.0, n=N, h=H, abajo=False):
    x = (np.arange(n) - (n - 1) / 2) * h
    X, Y = np.meshgrid(x, x, indexing="ij")
    V = np.c_[X.ravel(), Y.ravel(), (altura + k * (X ** 2 + Y ** 2)).ravel()]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij")
    a = (i * n + j).ravel()
    b, c, d = a + n, a + n + 1, a + 1
    F = np.vstack([np.c_[a, b, c], np.c_[a, c, d]]).astype(np.int64)
    return V, (F[:, ::-1] if abajo else F)


def idx(n, i, j):
    return i * n + j


def perimetro(V, ciclo):
    P = V[ciclo]
    return float(np.linalg.norm(P - np.roll(P, -1, 0), axis=1).sum())


V0, F0 = cupula()
borde_ciclo = ([idx(N, 0, j) for j in range(N)] + [idx(N, i, N - 1) for i in range(1, N)]
               + [idx(N, N - 1, j) for j in range(N - 2, -1, -1)] + [idx(N, i, 0) for i in range(N - 2, 0, -1)])
PER_BORDE = perimetro(V0, borde_ciclo)

# ══ 1. CONTRAPRUEBA: LA MALLA LIMPIA ════════════════════════════════════════════════════════════════════════════════
r = sanear(V0, F0)
a = r["antes"]
ok(all(a[k] == 0 for k in ("vertices_duplicados", "vertices_sueltos", "caras_degeneradas", "caras_duplicadas",
                           "aristas_no_manifold", "vertices_no_manifold", "aristas_orientacion_cruzada", "migas",
                           "agujeros", "vertices_cosibles", "no_finitos")),
   "la cúpula limpia reporta CERO en cada defecto")
ok(a["aristas_borde"] == 4 * (N - 1) and a["bordes_exteriores"] == 1 and a["componentes"] == 1
   and a["euler"] == 1 and a["asas"] == 0,
   f"con un solo borde exterior de {4 * (N - 1)} aristas, una componente y χ = 1 (disco: 2 − 2·0 − 1)")
ext = [x for x in a["lazos"] if x["exterior"]][0]
ok(abs(ext["perimetro_mm"] - PER_BORDE) < 1e-9, f"y el perímetro del borde es el de la grilla: {PER_BORDE:.6f} mm",
   f"{ext['perimetro_mm']}")
ok(r["hallazgos"] == [] and r["aprueba"] and not r["requiere_confirmacion"],
   "sin un solo hallazgo, aprueba y no pide confirmación", str([h["codigo"] for h in r["hallazgos"]]))
ok(r["vertices"] is V0 or (r["vertices"].dtype == V0.dtype and np.array_equal(r["vertices"], V0)),
   "y los vértices salen IDÉNTICOS, bit a bit")
ok(np.array_equal(r["caras"], F0), "y las caras también, en el mismo orden")
ok(r["despues"]["autointersecciones"]["pares"] == 0, "sin autointersecciones")
ok(all(p["caras_antes"] == p["caras_despues"] and p["vertices_antes"] == p["vertices_despues"] for p in r["pasos"]),
   "y ningún paso cambió la cuenta de caras ni de vértices")

# por un archivo indexado (PLY guarda los índices): lo mismo
tmp = tempfile.mkdtemp(prefix="sanear_")
ply = os.path.join(tmp, "cupula.ply")
trimesh.Trimesh(V0, F0, process=False).export(ply)
Vp, Fp = leer(ply)
rp = sanear(Vp, Fp)
# (el PLY de trimesh guarda float32: la comparación es contra lo LEÍDO, que es lo que entra al saneado)
ok(np.array_equal(rp["vertices"], Vp) and np.array_equal(rp["caras"], Fp) and np.array_equal(Fp, F0)
   and rp["hallazgos"] == [], "leída de un PLY, sale idéntica a lo leído y con las mismas caras")

# ══ 2. LOS DEFECTOS, UNO POR UNO Y TODOS JUNTOS ════════════════════════════════════════════════════════════════════
V, F = V0.copy(), F0.copy()
caras_de = {}
for f, t in enumerate(F):
    for v in t:
        caras_de.setdefault(int(v), []).append(f)

# (a) un agujero chico: el cuadrado (40, 40) sin sus dos triángulos → lazo de 4 aristas
hueco = [idx(N, 40, 40), idx(N, 41, 40), idx(N, 41, 41), idx(N, 40, 41)]
per_hueco = perimetro(V0, hueco)
quitar = {f for f in range(len(F)) if set(F[f]) <= set(hueco)}
assert len(quitar) == 2
# (b) una cara dada vuelta, lejos de todo
volteada = caras_de[idx(N, 15, 45)][0]
F[volteada] = F[volteada][::-1]
# (c) 5 vértices duplicados: una copia de cada uno, usada por UNA de sus caras
dup_de = [idx(N, 10, 10 + 3 * k) for k in range(5)]
for k, v in enumerate(dup_de):
    f = caras_de[v][0]
    F[f][F[f] == v] = len(V0) + k
V = np.vstack([V, V0[dup_de]])
# (d) dos degeneradas: una con un índice repetido y una astilla (área cero) pegada al borde y = mín
p, q = idx(N, 20, 20), idx(N, 20, 21)
ia, ib = idx(N, 30, 0), idx(N, 31, 0)                  # arista del borde exterior (j = 0)
m = len(V)
V = np.vstack([V, (V0[ia] + V0[ib]) / 2])
g = [f for f in caras_de[ia] if ib in F0[f]][0]
t = list(F0[g])
sentido = (t.index(ib) - t.index(ia)) % 3 == 1          # ¿la vecina recorre a→b?
astilla = [ib, ia, m] if sentido else [ia, ib, m]
# (e) una miga: un cuadradito suelto, lejos
c0 = len(V)
V = np.vstack([V, [[20, 20, 0], [20.5, 20, 0], [20.5, 20.5, 0], [20, 20.5, 0]]])
# (f) un vértice no-manifold: un triángulo que toca la cúpula en UN vértice (un «moño»)
vm = idx(N, 45, 15)
c1 = len(V)
V = np.vstack([V, V0[vm] + [0, 0, 1.0], V0[vm] + [0.3, 0, 1.0]])
F = np.vstack([np.delete(F, sorted(quitar), axis=0),
               [[p, p, q]], [astilla],
               [[c0, c0 + 1, c0 + 2], [c0, c0 + 2, c0 + 3]],
               [[vm, c1, c1 + 1]]])

r = sanear(V, F)
a, d = r["antes"], r["despues"]
ok(a["vertices_duplicados"] == 5, "detecta los 5 vértices duplicados", f"{a['vertices_duplicados']}")
ok(a["caras_degeneradas"] == 2, "detecta las 2 caras degeneradas (índice repetido + astilla)",
   f"{a['caras_degeneradas']}")
ok(a["aristas_orientacion_cruzada"] == 3, "detecta la cara volteada: sus 3 aristas con la orientación cruzada",
   f"{a['aristas_orientacion_cruzada']}")
ok(a["vertices_no_manifold"] == 1, "detecta el vértice no-manifold", f"{a['vertices_no_manifold']}")
ok(a["aristas_no_manifold"] == 0, "y no lo confunde con aristas no-manifold", f"{a['aristas_no_manifold']}")
ok(a["migas"] == 2 and a["caras_en_migas"] == 3, "detecta 2 migas (el cuadradito y el triángulo del moño), 3 caras",
   f"{a['migas']} migas, {a['caras_en_migas']} caras")
agu = [x for x in a["lazos"] if not x["exterior"] and not x["en_miga"]]
ok(a["agujeros"] == 1 and agu[0]["aristas"] == 4 and abs(agu[0]["perimetro_mm"] - per_hueco) < 1e-9,
   f"detecta el agujero: 4 aristas y {per_hueco:.6f} mm de perímetro", str(agu))
ext = [x for x in a["lazos"] if x["exterior"] and not x["en_miga"]]
ok(len(ext) == 1 and ext[0]["aristas"] == 4 * (N - 1) + 1,
   f"y el borde exterior aparte: {4 * (N - 1)} aristas + 1 de la astilla (a→m→b en vez de a→b)",
   str([x["aristas"] for x in ext]))
pasos = {x["paso"]: x for x in r["pasos"]}
ok(pasos["soldar"]["duplicados"] == 5, "suelda los 5")
ok(pasos["degeneradas"]["indice_repetido"] == 1 and pasos["degeneradas"]["astillas"] == 1,
   "quita la de índice repetido y resuelve la astilla partiendo la vecina", str(pasos["degeneradas"]))
ok(pasos["no_manifold"]["vertices_separados"] == 1, "separa el vértice no-manifold")
ok(pasos["orientacion"]["caras_dadas_vuelta"] == 1, "da vuelta exactamente 1 cara (la minoría)",
   f"{pasos['orientacion']['caras_dadas_vuelta']}")
ok(pasos["migas"]["quitadas"] == 2 and pasos["migas"]["caras_quitadas"] == 3, "quita las 2 migas")
ok(pasos["agujeros"]["tapados"] == 1 and pasos["agujeros"]["bordes_exteriores"] == 1,
   "tapa el agujero y NO el borde exterior")
ok(all(d[k] == 0 for k in ("vertices_duplicados", "caras_degeneradas", "aristas_orientacion_cruzada",
                           "vertices_no_manifold", "aristas_no_manifold", "migas", "agujeros")),
   "después: cero en todo", str({k: d[k] for k in ("vertices_duplicados", "caras_degeneradas",
                                                  "aristas_orientacion_cruzada", "vertices_no_manifold", "migas",
                                                  "agujeros")}))
ok(d["componentes"] == 1 and d["bordes_exteriores"] == 1 and d["aristas_borde"] == 4 * (N - 1) + 1
   and d["euler"] == 1, "una componente, un borde exterior, χ = 1: un disco otra vez")
ok(len(r["caras"]) == len(F0) + 3 and len(r["vertices"]) == len(V0) + 2,
   "con las cuentas exactas: +3 caras (−2 del hueco +4 del abanico +1 de la astilla) y +2 vértices (m y el centro)",
   f"{len(r['caras']) - len(F0)} caras, {len(r['vertices']) - len(V0)} vértices")
ok(np.array_equal(r["vertices"][:len(V0)], V0), "los vértices originales siguen ahí, en su lugar y en su orden")
ok(r["desplazamiento_max_mm"] == 0.0, "y el desplazamiento máximo medido es 0")
ok(r["aprueba"] and not r["requiere_confirmacion"], "aprueba: todo era reparable sin preguntar")
cod = {h["codigo"]: h for h in r["hallazgos"]}
ok({"vertices_duplicados", "caras_degeneradas", "no_manifold", "orientacion_incoherente", "migas",
    "agujeros_tapados"} <= set(cod) and all(cod[k]["nivel"] == "D" and cod[k]["reparado"] for k in
                                            ("vertices_duplicados", "migas", "agujeros_tapados")),
   "y cada arreglo queda como hallazgo D, «corregido: …»", str(sorted(cod)))
# la orientación de la cara volteada quedó como la de sus vecinas: la cúpula entera tiene normales hacia +z
Vr, Fr = r["vertices"], r["caras"]
nz = np.cross(Vr[Fr[:, 1]] - Vr[Fr[:, 0]], Vr[Fr[:, 2]] - Vr[Fr[:, 0]])[:, 2]
ok((nz > 0).all(), "todas las caras quedaron con la normal hacia afuera (+z)", f"{(nz <= 0).sum()} no")

# ══ 3. NaN: BLOQUEO DURO, SIN TOCAR NADA ════════════════════════════════════════════════════════════════════════════
Vn = V0.copy()
Vn[123, 1] = np.nan
Vn[456, 2] = np.inf
r = sanear(Vn, F0)
ok(not r["aprueba"] and [h["codigo"] for h in r["hallazgos"]] == ["no_finitos"] and r["hallazgos"][0]["nivel"] == "A"
   and r["hallazgos"][0]["cantidad"] == 2, "dos vértices no finitos: un hallazgo A con la cuenta exacta")
ok(r["vertices"] is Vn and r["caras"] is F0 and r["pasos"] == [], "y no se repara nada: la malla sale como entró")
r = sanear(V0, np.vstack([F0, [[0, 1, len(V0) + 5]]]))
ok(not r["aprueba"] and r["hallazgos"][0]["codigo"] == "indices_invalidos", "un índice fuera de rango: A")

# ══ 4. EL MARGEN: LO QUE ESTÁ CERCA NO SE TOCA A CIEGAS ════════════════════════════════════════════════════════════
Vh, Fh = V0, np.delete(F0, sorted(quitar), axis=0)
centro = V0[hueco].mean(0)
ang = np.linspace(0, 2 * np.pi, 64, endpoint=False)
margen_cerca = centro + np.c_[0.8 * np.cos(ang), 0.8 * np.sin(ang), np.zeros(64)]
r = sanear(Vh, Fh, margen=margen_cerca)
ok(r["antes"]["agujeros_en_margen"] == 1 and {x["paso"]: x for x in r["pasos"]}["agujeros"]["tapados"] == 0,
   "un agujero a menos de 1 mm del margen NO se tapa")
h = [x for x in r["hallazgos"] if x["codigo"] == "agujeros_en_margen"]
ok(h and h[0]["nivel"] == "C" and r["requiere_confirmacion"], "y queda como C: pide confirmación")
ok(r["margen"]["desplazamiento_max_mm"] == 0.0 and r["margen"]["vertices_en_zona"] > 0,
   f"los {r['margen']['vertices_en_zona']} vértices de la zona del margen no se movieron")
margen_lejos = margen_cerca + [-6.0, -6.0, 0]
r = sanear(Vh, Fh, margen=margen_lejos)
ok({x["paso"]: x for x in r["pasos"]}["agujeros"]["tapados"] == 1 and not r["requiere_confirmacion"],
   "contraprueba: con el margen lejos, el mismo agujero se tapa")
# una miga junto al margen tampoco se quita
Vc = np.vstack([V0, margen_cerca[0] + [[0, 0, 0.3], [0.2, 0, 0.3], [0, 0.2, 0.3]]])
Fc = np.vstack([F0, [[len(V0), len(V0) + 1, len(V0) + 2]]])
r = sanear(Vc, Fc, margen=margen_cerca)
ok({x["paso"]: x for x in r["pasos"]}["migas"]["en_margen_conservadas"] == 1 and len(r["caras"]) == len(Fc)
   and any(x["codigo"] == "migas_en_margen" and x["nivel"] == "C" for x in r["hallazgos"]),
   "una miga a menos de 1 mm del margen se conserva y se avisa (C)")
r = sanear(Vc, Fc, margen=margen_lejos)
ok(len(r["caras"]) == len(F0), "contraprueba: con el margen lejos, la misma miga se quita")

# ══ 5. LOS UMBRALES LLEVAN FUENTE ═══════════════════════════════════════════════════════════════════════════════════
try:
    umbrales_con_fuente({"agujero_max_mm": {"valor": 2.0}})
    ok(False, "un umbral cambiado sin fuente tendría que rechazarse")
except ValueError as e:
    ok("fuente" in str(e), "un umbral cambiado SIN fuente se rechaza", str(e)[:80])
r = sanear(Vh, Fh, umbrales={"agujero_max_mm": {"valor": per_hueco - 0.01, "fuente": "prueba"}})
ok({x["paso"]: x for x in r["pasos"]}["agujeros"]["grandes"] == 1 and r["umbrales"]["agujero_max_mm"]["fuente"] ==
   "prueba", "con fuente se acepta, y un agujero más grande que el umbral queda sin tapar (zona no escaneada)")
ok(all(r["umbrales"][k]["fuente"] for k in r["umbrales"]), "y cada umbral efectivo sale con su fuente")

# ══ 6. AL REVÉS ═════════════════════════════════════════════════════════════════════════════════════════════════════
esf = trimesh.creation.icosphere(subdivisions=3, radius=5.0)
Ve, Fe = np.asarray(esf.vertices), np.asarray(esf.faces)
r = sanear(Ve, Fe[:, ::-1])
ok(r["antes"]["cerrados_al_reves"] == 1 and r["despues"]["cerrados_al_reves"] == 0
   and np.array_equal(r["caras"], Fe), "una esfera con las normales adentro se da vuelta y queda como la original")
r = sanear(Ve, Fe)
ok(r["hallazgos"] == [] or [x["codigo"] for x in r["hallazgos"]] == ["orientacion_dudosa"],
   "contraprueba: la esfera bien orientada no se toca (sólo «orientación dudosa»: cerrada, sin lado apical)",
   str([x["codigo"] for x in r["hallazgos"]]))
ok(np.array_equal(r["caras"], Fe), "y sale idéntica")
r = sanear(V0, F0[:, ::-1])
ok(any(x["codigo"] == "abierta_al_reves" and x["nivel"] == "C" for x in r["hallazgos"])
   and np.array_equal(r["caras"], F0[:, ::-1]),
   "una cúpula ABIERTA dada vuelta se detecta (C) y no se toca: en una abierta es inferencia")

# ══ 7. ORIENTACIÓN DEL ESCANEO ══════════════════════════════════════════════════════════════════════════════════════
o = diagnosticar(V0, F0, con_autointersecciones=False)["orientacion"]
ok(o["determinada"] and np.allclose(o["oclusal"], [0, 0, 1], atol=1e-9) and o["eje_cercano"] == "+Z"
   and o["normales_afuera"], "la cúpula: oclusal +Z, determinada, normales hacia afuera", str(o))
peor = 0.0
for s in range(5):
    R = Rotation.random(random_state=s).as_matrix()
    o2 = diagnosticar(V0 @ R.T + [3, -7, 11], F0, con_autointersecciones=False)["orientacion"]
    peor = max(peor, np.degrees(np.arccos(min(1, float(np.asarray(o2["oclusal"]) @ (R @ [0, 0, 1]))))))
ok(peor < 1e-4, f"rotada al azar (5 veces), la oclusal gira con ella: error máx {peor:.1e}°")
Vplano, Fplano = cupula(k=0.0)
o = diagnosticar(Vplano, Fplano, con_autointersecciones=False)["orientacion"]
ok(not o["determinada"], "contraprueba: un plano NO tiene lado oclusal — orientación dudosa", o.get("motivo", ""))

# ══ 8. AUTOINTERSECCIONES ═══════════════════════════════════════════════════════════════════════════════════════════
f = caras_de[idx(N, 30, 30)][0]
cg = V0[F0[f]].mean(0)
pincha = cg + [[0, 0, -0.05], [0.02, 0, 0.05], [-0.02, 0.01, 0.05]]
Vi = np.vstack([V0, pincha])
Fi = np.vstack([F0, [[len(V0), len(V0) + 1, len(V0) + 2]]])
ai = autointersecciones(Vi, Fi)
ok(ai["pares"] == 1 and sorted(ai["caras"].tolist()) == sorted([f, len(F0)]),
   "un triángulo que atraviesa una cara: 1 par, esas 2 caras", f"{ai['pares']} pares, caras {ai['caras']}")
ai = autointersecciones(np.vstack([V0, pincha + [0, 0, 0.2]]), Fi)
ok(ai["pares"] == 0, "contraprueba: el mismo triángulo 0,2 mm más arriba no se cruza con nada")
ok(autointersecciones(V0, F0)["pares"] == 0, "y la cúpula sola, 0")
# un anillo PLANO e inclinado (todas las caras coplanares, coordenadas de senos y cosenos): 0. Con el umbral de
# paralelo absoluto (1e-18) este anillo daba 1 par falso, y la encía sintética de pruebas/preparacion_virtual 170
t_ = np.linspace(-np.pi, np.pi, 60, endpoint=False)
Vp = np.vstack([np.c_[r * np.cos(t_), r * np.sin(t_), 0.5 * r * np.cos(t_) + 0.13 * r * np.sin(t_) - 0.05]
                for r in (2.0, 2.5, 3.0, 4.0)])
q = (np.arange(3)[:, None] * 60 + np.arange(60)[None, :]).ravel()
q1 = (np.arange(3)[:, None] * 60 + (np.arange(60)[None, :] + 1) % 60).ravel()
Fp = np.vstack([np.c_[q, q + 60, q1], np.c_[q1, q + 60, q1 + 60]])
ok(autointersecciones(Vp, Fp)["pares"] == 0, "un anillo plano inclinado (caras coplanares): 0 pares")

# ══ 9. ENTRE ARCADAS ════════════════════════════════════════════════════════════════════════════════════════════════
# La inferior con el vértice en z = 0 (oclusal +z); la superior, una taza con el vértice en z = −δ (oclusal −z).
k = -0.02
Vi_, Fi_ = cupula(k=k, altura=0.0)
for delta, nombre in ((0.3, "se meten 0,3 mm"), (-0.2, "separadas 0,2 mm")):
    Vs_, Fs_ = cupula(k=-k, altura=-delta, abajo=True)
    e = entre_arcadas(Vs_, Fs_, Vi_, Fi_)
    if delta > 0:
        ok(abs(e["penetracion_max_mm"] - delta) < 1e-4 and abs(e["primera_en_segunda"]["penetracion_max_mm"] - delta)
           < 1e-4 and abs(e["segunda_en_primera"]["penetracion_max_mm"] - delta) < 1e-4,
           f"dos cúpulas que {nombre}: penetración {e['penetracion_max_mm']:.6f} mm en los dos sentidos")
        ok(e["nivel"] == "D", "al nivel del umbral (0,3 mm) es aviso, no diálogo")
        e2 = entre_arcadas(Vs_, Fs_, Vi_, Fi_, umbrales_con_fuente({"interseccion_mm": {"valor": 0.1,
                                                                                         "fuente": "prueba"}})[0])
        ok(e2["nivel"] == "C", "con un umbral de 0,1 mm la misma penetración pide confirmación (C)")
        o_s = diagnosticar(Vs_, Fs_, con_autointersecciones=False)["orientacion"]
        o_i = diagnosticar(Vi_, Fi_, con_autointersecciones=False)["orientacion"]
        en = enfrentadas(o_s, o_i, Vs_, Vi_)
        ok(en["confirma"] and en["oclusales_opuestas"] < -0.999, "y las oclusales se miran una a la otra", str(en))
    else:
        ok(e["penetracion_max_mm"] == 0.0 and abs(e["primera_en_segunda"]["distancia_min_mm"] - 0.2) < 1e-4,
           f"contraprueba: {nombre}, penetración 0 y distancia mínima "
           f"{e['primera_en_segunda']['distancia_min_mm']:.6f} mm")

# ══ 10. DATOS REALES ════════════════════════════════════════════════════════════════════════════════════════════════
# Una muestra corta (la CPU de la laptop no tiene disipador): dos pares de figshare y dos casos del banco. La corrida
# entera se hace a mano con el bloque de abajo de este archivo (`--todo`).
pares = sorted(glob.glob(os.path.join(CASOS, "*", "*_ios", "*_UpperJawScan.stl")))
banco = sorted(glob.glob(os.path.join(BANCO, "*", "arcada_preparada.stl")))
TODO = "--todo" in sys.argv
if not pares:
    print(f"\nSIN DATOS: no está {CASOS} — no corren las pruebas con escaneos reales")
else:
    filas = []
    for sup in (pares if TODO else pares[:2]):
        inf = sup.replace("UpperJawScan", "LowerJawScan")
        res = {}
        for nombre, ruta in (("sup", sup), ("inf", inf)):
            t0 = time.time()
            Vr, Fr = leer(ruta)
            res[nombre] = sanear(Vr, Fr)
            res[nombre]["t"] = time.time() - t0
            filas.append((os.path.basename(ruta), res[nombre]))
        en = enfrentadas(res["sup"]["despues"]["orientacion"], res["inf"]["despues"]["orientacion"],
                         res["sup"]["vertices"], res["inf"]["vertices"])
        e = entre_arcadas(res["sup"]["vertices"], res["sup"]["caras"], res["inf"]["vertices"], res["inf"]["caras"])
        print(f"      {os.path.basename(sup)[:3]}: enfrentadas {en['confirma']}  penetración "
              f"{e['penetracion_max_mm']:.3f} mm ({e['segundos']:.1f} s)")
        ok(en["confirma"], f"{os.path.basename(sup)[:3]}: la oclusal de cada arcada mira a la otra", str(en))
    for n, x in filas:
        d = x["despues"]
        print(f"      {n:24s} {x['t']:5.1f} s  {d['triangulos']:7d} tri  " + " ".join(
            f"{h['nivel']}:{h['codigo']}={h['cantidad']}" for h in x["hallazgos"]))
    ok(all(x["aprueba"] for _, x in filas), f"las {len(filas)} arcadas reales aprueban (ni A ni B)")
    ok(all(x["desplazamiento_max_mm"] == 0.0 for _, x in filas), "y en ninguna se movió un vértice")
    ok(all(x["despues"]["bordes_exteriores"] == 1 and x["despues"]["aristas_no_manifold"] == 0
           and x["despues"]["caras_degeneradas"] == 0 and x["despues"]["migas"] == 0 for _, x in filas),
       "y todas quedan con UN borde exterior, sin no-manifold, degeneradas ni migas")
    ok(all(x["despues"]["orientacion"].get("determinada") and x["despues"]["orientacion"].get("normales_afuera")
           for _, x in filas), "con la orientación determinada y las normales hacia afuera")

if not banco:
    print(f"\nSIN DATOS: no está {BANCO} — no corre la prueba del margen del banco")
else:
    peor, n = 0.0, 0
    for ruta in (banco if TODO else banco[:2]):
        margen = np.asarray(json.load(open(os.path.join(os.path.dirname(ruta), "verdad.json")))["margen_mm"])
        Vr, Fr = leer(ruta)
        x = sanear(Vr, Fr, margen=margen, con_autointersecciones=TODO)
        peor = max(peor, x["margen"]["desplazamiento_max_mm"])
        n += x["margen"]["vertices_en_zona"]
        ok(x["aprueba"] and x["margen"]["vertices_en_zona"] > 0,
           f"{os.path.basename(os.path.dirname(ruta))}: aprueba, {x['margen']['vertices_en_zona']} vértices a ≤ 1 mm "
           f"del margen", " ".join(f"{h['nivel']}:{h['codigo']}" for h in x["hallazgos"]))
    ok(peor == 0.0, f"en los {n} vértices junto al margen del banco, el desplazamiento máximo es {peor} mm")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
