"""Prueba del JUEGO POSTERIOR de `protesis_total` contra formas de valor conocido.

1. La estática de un lado sobre una cresta analítica: recta a lo largo de −x, con altura z(s) = 3 + k·(s − 15)² y el plano
   oclusal en z = 10. El punto más profundo está en s = 15; desde ahí el ángulo con el plano es atan(k·(s − 15)), así
   que la línea de stop de 22,5° corta en s = 15 + tan(22,5°)/k.
2. El juego: cajas de tamaño conocido por diente, arriba y abajo. Guardado y vuelto a poner, la relación entre los de
   arriba y los de abajo es la misma al 1e-9 (es un único movimiento rígido); el 6 de abajo cae en el punto que da la
   estática; el 7 sale si pasa la línea de stop; el paso del 3 al 4 se mide.
"""
import os
import sys
import tempfile

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import protesis_total as pt  # noqa: E402

fallos = 0


def ok(c, que, detalle=""):
    global fallos
    print(("OK    " if c else "FALLA ") + que + (f"  → {detalle}" if detalle else ""))
    fallos += 0 if c else 1


# ══ 1. LA ESTÁTICA DE UN LADO ══
N, P0 = np.array([0.0, 0, 1]), np.array([0.0, 0, 10])


def cresta(k, y=0.0, largo=30.0):
    s = np.arange(0, largo + 1e-9, 0.1)
    return np.c_[-s, np.full_like(s, y), 3 + k * (s - 15) ** 2]


C = cresta(0.05)
e = pt.estatica_lado(C, N, P0, premolar=[0, 0, 3], retromolar=[-35, 2, 3], borde_retromolar=[-30, 0, 3])
ok(abs(e["profundo"][0] + 15) < 0.051 and abs(e["profundidad_mm"] - 7) < 1e-6, "el punto más profundo: s = 15, a 7 del plano",
   f"{e['profundo'].round(3)}, {e['profundidad_mm']:.3f}")
s_stop = 15 + np.tan(np.radians(22.5)) / 0.05
ok(e["stop_por_angulo"] and abs(-e["stop"][0] - s_stop) < 0.11, "la línea de stop corta donde el ángulo llega a 22,5°",
   f"s = {-e['stop'][0]:.2f} (exacto {s_stop:.2f})")
# la estática base es la recta por el 4 (0, 0) y el centro del cojinete (−35, 2): el 6 queda sobre ella, al pie de la
# perpendicular por el punto más profundo; la distancia del punto a la recta es 15·2/√(35² + 2²)
d_ = np.array([-35.0, 2.0]) / np.hypot(35, 2)
ok(abs(d_[0] * e["molar"][1] - d_[1] * e["molar"][0]) < 1e-9 and abs((e["molar"][:2] - [-15, 0]) @ d_) < 1e-9 and abs(e["molar"][2] - 10) < 1e-9,
   "el 6 va sobre la estática base, en el plano, al pie de la perpendicular", f"{e['molar'].round(4)}")
ok(abs(e["profundo_a_la_estatica_mm"] - 30 / np.hypot(35, 2)) < 1e-6, "la distancia del punto más profundo a la estática",
   f"{e['profundo_a_la_estatica_mm']:.4f}")
ok(np.allclose(e["mesial"], np.r_[-d_, 0]) and np.allclose(e["arriba"], N), "mesial hacia el 4, arriba hacia el plano")
# los clics van sobre el reborde, a cualquier altura (se buscan en el plano)
# contraprueba: con la cresta casi plana detrás del punto más profundo no llega a 22,5° y el límite es el borde del cojinete
e2 = pt.estatica_lado(cresta(0.01), N, P0, [0, 0, 3], [-35, 2, 3], [-30, 0, 3])
ok(not e2["stop_por_angulo"] and abs(e2["stop"][0] + 30) < 1e-9, "contraprueba: sin 22,5° el límite es el borde del cojinete",
   f"{e2['stop'].round(2)}")
# el plano dado al revés (normal hacia el reborde) da lo mismo
e3 = pt.estatica_lado(C, -N, P0, [0, 0, 3], [-35, 2, 3], [-30, 0, 3])
ok(np.allclose(e3["molar"], e["molar"]) and np.allclose(e3["arriba"], N), "la normal del plano en cualquier sentido")
try:
    pt.estatica_lado(C, N, P0, [0, 0, 3], [-35, 2, 3], [-0.3, 0, 3])
    ok(False, "el 4 y el borde del cojinete en el mismo lugar se niegan")
except ValueError as x:
    ok("mismo lugar" in str(x), "el 4 y el borde del cojinete en el mismo lugar se niegan", str(x)[:70])


# ══ 2. EL JUEGO ══
def caja(centro, ext):
    m = trimesh.creation.box(extents=ext)
    m.apply_translation(centro)
    return {"V": np.asarray(m.vertices), "F": np.asarray(m.faces), "marco": np.eye(3)}


# abajo (z ∈ [−4, 0]) y arriba (z ∈ [0, 4]); a lo largo de x el 4 adelante (+x). El de arriba corrido medio diente hacia
# distal, como la relación de clase I que arma quien hace el juego (para la prueba sólo importa que sea DISTINTA de 0)
X = {4: (14, 6), 5: (8, 6), 6: (0, 10), 7: (-10, 9)}
inf, sup = {}, {}
for q_i, q_s, y in ((4, 1, 0.0), (3, 2, 40.0)):
    for p, (x, l) in X.items():
        inf[10 * q_i + p] = caja([x, y, -2], [l, 9, 4])
        sup[10 * q_s + p] = caja([x - 2.5, y + 0.5, 2.05], [l, 10, 4])
juego = pt.juego_desde_piezas(sup, inf, N, np.zeros(3), "prueba", "banco de prueba")
ok(sorted(juego["lados"]) == ["derecho", "izquierdo"] and len(juego["lados"]["derecho"]) == 8, "el juego tiene los dos lados, 8 por lado")
c6 = juego["lados"]["derecho"][46]["V"].mean(0)
ok(np.allclose(c6, [0, 0, -2]), "en el marco del juego el 6 de abajo está en el origen (centro, en el plano)", f"{c6.round(6)}")
try:
    pt.juego_desde_piezas({k: v for k, v in sup.items() if k != 16}, inf, N, np.zeros(3), "x", "banco")
    ok(False, "sin el 16 no hay juego")
except ValueError as x:
    ok("16" in str(x), "sin el 16 no hay juego", str(x)[:60])
try:
    pt.juego_desde_piezas(sup, inf, N, np.zeros(3), "x", "")
    ok(False, "sin autor no se guarda")
except ValueError as x:
    ok("autor" in str(x), "sin autor no se guarda")

with tempfile.TemporaryDirectory() as d:
    ruta = pt.guardar_juego(juego, d)
    leido = pt.leer_juego(ruta)
ok(leido["autor"] == "banco de prueba" and all(np.array_equal(leido["lados"][l][f]["V"], juego["lados"][l][f]["V"])
                                               for l in juego["lados"] for f in juego["lados"][l]),
   "guardado y leído, idéntico")


def contacto(pz, a, b):
    return float(trimesh.proximity.signed_distance(trimesh.Trimesh(pz[a]["V"], pz[a]["F"]), pz[b]["V"]).max())


# en el paciente: un marco cualquiera (girado y corrido); la relación arriba-abajo no cambia
ang = np.radians(37)
mes = np.array([np.cos(ang), np.sin(ang), 0.3])
arr = np.array([0.2, -0.1, 1.0])
pz = pt.colocar_juego(juego, "derecho", [5, -7, 12], mes, arr)
dist_juego = np.linalg.norm(juego["lados"]["derecho"][16]["V"][:, None] - juego["lados"]["derecho"][46]["V"][None], axis=2)
dist_pac = np.linalg.norm(pz[16]["V"][:, None] - pz[46]["V"][None], axis=2)
ok(np.abs(dist_juego - dist_pac).max() < 1e-9, "puesto en el paciente, las distancias arriba-abajo son las del juego",
   f"{np.abs(dist_juego - dist_pac).max():.1e}")
ok(np.linalg.norm(pz[46]["V"].mean(0) - ([5, -7, 12] - 2 * arr / np.linalg.norm(arr))) < 1e-9,
   "el centro del 6 de abajo cae en el punto pedido (2 mm debajo del plano, como en el juego)")

# ══ 3. MONTADO: la estática pone el bloque; el 7 que pasa la línea de stop sale ══
cres = np.vstack([cresta(0.05, 0.0), cresta(0.05, 40.0)])
clics = {"derecho": {"premolar": [0, 0, 3], "retromolar": [-35, 0, 3], "borde_retromolar": [-30, 0, 3]},
         "izquierdo": {"premolar": [0, 40, 3], "retromolar": [-35, 40, 3], "borde_retromolar": [-30, 40, 3]}}
r = pt.montar_juego(juego, cres, N, P0, clics)
ok(np.allclose(r["piezas"][46]["V"].mean(0), [-15, 0, 8]) and np.allclose(r["piezas"][36]["V"].mean(0), [-15, 40, 8]),
   "el 6 de abajo sobre el punto más profundo, a la altura del plano del juego", f"{r['piezas'][46]['V'].mean(0).round(4)}")
# el 7 de abajo va de −14,5 a −5,5 desde el 6: su cara distal a 14,5 del 6; la línea de stop está a 8,28 → sale
ok(47 not in r["piezas"] and 17 not in r["piezas"] and r["estatica"]["derecho"]["sin_7"], "el 7 pasa la línea de stop: sale (los dos)",
   f"stop a {r['estatica']['derecho']['stop_mm']:.2f} mm")
ok(any("sin segundos molares" in a for a in r["avisos"]), "y se dice")
ok(abs(contacto(r["piezas"], 16, 46) - contacto(juego["lados"]["derecho"], 16, 46)) < 1e-9, "el contacto 16-46 es el del juego")
# contraprueba: con la cresta casi plana el límite es el borde del cojinete (15 mm del 6): el 7 entra
r2 = pt.montar_juego(juego, np.vstack([cresta(0.01, 0.0), cresta(0.01, 40.0)]), N, P0, clics)
ok(47 in r2["piezas"] and 17 in r2["piezas"] and not r2["avisos"], "contraprueba: con lugar, el 7 queda y no hay avisos",
   f"{r2['avisos']}")
# la línea de stop a 0,83 del 6: el 6 mismo la pasa → se dice
r3 = pt.montar_juego(juego, np.vstack([cresta(0.5, 0.0), cresta(0.5, 40.0)]), N, P0, clics)
ok(any("el 6 de abajo pasa la línea de stop" in a for a in r3["avisos"]), "el 6 que pasa la línea de stop se dice")

# el paso del 3 al 4: el 44 queda de x = −4 a 2 (centro en −15 + 14); un 43 de 2 a 8 lo toca, uno de 1 a 7 se mete
toca = {43: caja([5, 0, 8], [6, 9, 4])}
r4 = pt.montar_juego(juego, cres, N, P0, {"derecho": clics["derecho"]}, anteriores=toca)
p4 = r4["pasos_3_4"][0]
ok(p4["piezas"] == [43, 44] and p4["separacion_mm"] < 1e-6 and p4["solape_mm3"] < 1e-3 and not any("del 3 al 4" in a for a in r4["avisos"]),
   "el 43 que toca al 44: sin aviso", f"{p4}")
r5 = pt.montar_juego(juego, cres, N, P0, {"derecho": clics["derecho"]}, anteriores={43: caja([4, 0, 8], [6, 9, 4])})
ok(r5["pasos_3_4"][0]["solape_mm3"] > 30 and any("43-44 se meten" in a for a in r5["avisos"]), "el 43 metido en el 44: se dice",
   f"{r5['pasos_3_4'][0]}")

# ══ 4. EL BLOQUE SE MUEVE ENTERO ══
lado = [r2["piezas"][f] for f in (14, 15, 16, 17, 44, 45, 46, 47)]
mov = pt.mover_bloque(lado, centro=r2["estatica"]["derecho"]["molar"], arriba=N, mesial=[1, 0, 0],
                      mesial_mm=1.5, vestibular_mm=-0.7, giro_grados=8, vestibular=[0, -1, 0])
d0 = np.linalg.norm(lado[2]["V"][:, None] - lado[6]["V"][None], axis=2)
d1 = np.linalg.norm(mov[2]["V"][:, None] - mov[6]["V"][None], axis=2)
ok(np.abs(d0 - d1).max() < 1e-9, "movido el bloque, el 16 y el 46 siguen igual entre sí")
c0, c1 = lado[6]["V"].mean(0), mov[6]["V"].mean(0)
ok(np.allclose(c1 - c0, [1.5, 0.7, 0]), "el 6 (centro del giro) se corre 1,5 a mesial y 0,7 a lingual", f"{(c1 - c0).round(6)}")
eje16 = mov[0]["marco"] @ np.array([1.0, 0, 0])
ok(abs(np.degrees(np.arctan2(eje16[1], eje16[0])) - 8) < 1e-9, "y gira 8° sobre la normal")

# ══ 5. POR EL SERVIDOR, SOBRE UNA HERRADURA ANALÍTICA CON DIENTES DE BIBLIOTECA ══
# La inferior: herradura (media elipse 27 × 33 más 15 mm rectos hacia atrás) de perfil gaussiano, alto 8, con un pozo de
# 2 mm centrado en y = −3 (ancho 4): el punto más profundo de cada lado está en y = −3. La superior: la misma herradura
# girada 180° sobre y y subida a 36, montada primero; la inferior contra ella (contacto 0,05). Con eso: juego guardado,
# vuelto a poner con los clics del 4 (y = 10), del borde del cojinete (y = −14,5) y de su centro (y = −15).
import servidor  # noqa: E402
from matplotlib.path import Path  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

fi = np.linspace(-np.pi / 2, np.pi / 2, 721)
CURVA = np.vstack([np.c_[np.full(60, -27.0), np.linspace(-15, 0, 60, endpoint=False)],
                   np.c_[27 * np.sin(fi), 33 * np.cos(fi)], np.c_[np.full(60, 27.0), np.linspace(0, -15, 61)[1:]]])


def herradura(pozo):
    xs, ys = np.arange(-40, 40 + 1e-9, 0.4), np.arange(-15, 45 + 1e-9, 0.4)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    P_ = np.c_[X.ravel(), Y.ravel()]
    d = cKDTree(CURVA).query(P_)[0]
    Z = (8 - pozo * np.exp(-((P_[:, 1] + 3) / 4) ** 2)) * np.exp(-(d / 4) ** 2)
    m = d <= 12
    idx = -np.ones(len(P_), int)
    idx[m] = np.arange(m.sum())
    I = idx.reshape(X.shape)
    F_ = np.vstack([T[(T >= 0).all(1)] for T in (np.stack([I[:-1, :-1].ravel(), I[1:, :-1].ravel(), I[1:, 1:].ravel()], 1),
                                                np.stack([I[:-1, :-1].ravel(), I[1:, 1:].ravel(), I[:-1, 1:].ravel()], 1))])
    return np.c_[P_[m], Z[m]], F_


Vinf, Finf = herradura(2.0)
Vs0, Fs0 = herradura(0.0)
Vsup = np.c_[-Vs0[:, 0], Vs0[:, 1], 36.0 - Vs0[:, 2]]
FU = "valores de banco de prueba, NO clínicos"
est = {"salida": tempfile.mkdtemp(), "mallas": {"sup": (Vsup, Fs0), "inf": (Vinf, Finf)}, "margenes": {}, "rutas": {}}
OP = servidor.OPERACIONES
sin_montar = OP["protesis_juego_guardar"][0](est, {"inferior": "inf", "superior": "sup", "nombre": "x", "autor": "y"})
ok(not sin_montar["aprueba"] and "Montá los dientes de abajo" in sin_montar["avisos"][0], "sin montaje de abajo no hay plano: lo dice")
ms = OP["protesis_montaje"][0](est, {"malla": "sup", "arcada": "superior", "eje": pt.eje_del_reborde(Vsup, Fs0).tolist(),
                                     "cotas": {"altura_anterior_mm": 10, "altura_posterior_mm": 10, "adelante_anterior_mm": 0,
                                               "fuente": FU}})
mi = OP["protesis_montaje"][0](est, {"malla": "inf", "arcada": "inferior", "eje": pt.eje_del_reborde(Vinf, Finf).tolist(),
                                     "antagonista": "sup",
                                     "cotas": {"altura_anterior_mm": 7, "altura_posterior_mm": 7, "adelante_anterior_mm": 0,
                                               "fuente": FU, "contacto_antagonista_mm": 0.05}})
ok("archivo" in ms and "archivo" in mi, "las dos arcadas montadas", f"{ms['avisos'][:1]} {mi['avisos'][:1]}")
g = OP["protesis_juego_guardar"][0](est, {"inferior": "inf", "superior": "sup", "nombre": "Banco 1", "autor": "banco de prueba"})
ok(g["aprueba"] and g["dientes"]["derecho"] == [14, 15, 16, 17, 44, 45, 46, 47], "juego guardado de los dos encerados", str(g))
lista = OP["protesis_juegos"][0](est, {})["juegos"]
ok([j_["nombre"] for j_ in lista] == ["Banco 1"], "y aparece en la lista")
antes = {f: est["encerados"][m]["piezas"][f]["V"].copy() for m, fs in (("sup", (16,)), ("inf", (46,))) for f in fs}
x10 = 27 * np.sin(np.arccos(10 / 33))
cl = {"derecho": {"premolar": [x10, 10, 8], "borde_retromolar": [27, -14.5, 8], "retromolar": [27, -15, 8]},
      "izquierdo": {"premolar": [-x10, 10, 8], "borde_retromolar": [-27, -14.5, 8], "retromolar": [-27, -15, 8]}}
mj = OP["protesis_juego_montar"][0](est, {"inferior": "inf", "superior": "sup", "juego": lista[0]["archivo"], "clics": cl})
pi_, ps_ = est["encerados"]["inf"]["piezas"], est["encerados"]["sup"]["piezas"]
# contraprueba de `cresta_a_la_malla`: la curva de `cresta` (suavizada) no ve el pozo de 2 mm; medida sobre la malla, sí
cr_ = pt.cresta(Vinf, Finf, est["protesis"]["inf"]["eje"])["puntos"]
lado_ = (cr_[:, 0] > 20) & (cr_[:, 1] < 5)
ok(cr_[lado_, 2].min() > 7.5 and pt.cresta_a_la_malla(cr_, Vinf, [0, 0, 1])[lado_, 2].min() < 6.2,
   "la curva suavizada no ve el pozo (más de 7,5); sobre la malla, sí (6 en el fondo)")
ok(all(abs(mj["estatica"][l]["profundo"][1] + 3) < 0.3 for l in cl), "el punto más profundo de cada lado, en y = −3",
   str({l: np.round(mj["estatica"][l]["profundo"], 2).tolist() for l in cl}))
ok(abs(pi_[46]["V"].mean(0)[1] + 3) < 0.5 and abs(pi_[36]["V"].mean(0)[1] + 3) < 0.5, "el 46 y el 36 sobre él",
   f"y {pi_[46]['V'].mean(0)[1]:.2f}, {pi_[36]['V'].mean(0)[1]:.2f}")
dj = np.linalg.norm(antes[16][:, None] - antes[46][None], axis=2)
dp = np.linalg.norm(ps_[16]["V"][:, None] - pi_[46]["V"][None], axis=2)
ok(np.abs(dj - dp).max() < 1e-6, "el 16 y el 46 engranados como en el juego", f"{np.abs(dj - dp).max():.1e}")
ok(47 not in pi_ and 17 not in ps_ and any("sin segundos molares" in a for a in mj["avisos"]),
   "el 7 no entra antes del cojinete: los dos afuera, y se dice", str(mj["estatica"]["derecho"]["stop_mm"]))
ok(13 in ps_ and 43 in pi_ and len(mj["pasos_3_4"]) == 4, "los anteriores quedan y se mide el paso del 3 al 4",
   str([(p_["piezas"], p_["separacion_mm"]) for p_ in mj["pasos_3_4"]]))
ok(all(os.path.exists(os.path.join(est["salida"], x)) for x in mj["archivos"].values()), "los dos encerados, dibujados de nuevo")
c46 = pi_[46]["V"].mean(0).copy()
mv = OP["protesis_juego_mover"][0](est, {"inferior": "inf", "superior": "sup", "lado": "derecho", "mesial_mm": 1.0})
dm = np.linalg.norm(est["encerados"]["sup"]["piezas"][16]["V"][:, None] - est["encerados"]["inf"]["piezas"][46]["V"][None],
                    axis=2)
ok(mv["aprueba"] and np.abs(dm - dj).max() < 1e-6, "el bloque corrido 1 mm: el engranaje no cambia")
ok(abs(np.linalg.norm(est["encerados"]["inf"]["piezas"][46]["V"].mean(0) - c46) - 1.0) < 1e-9, "y el 46 se corrió 1 mm")
# contraprueba: sin pozo (reborde parejo) no hay punto más profundo: cae en la punta del tramo y se dice
est["mallas"]["inf"] = herradura(0.0)
mj0 = OP["protesis_juego_montar"][0](est, {"inferior": "inf", "superior": "sup", "juego": lista[0]["archivo"], "clics": cl})
ok(any("punta del tramo" in a for a in mj0["avisos"]), "contraprueba: reborde parejo, el punto más profundo en la punta: lo dice",
   str(mj0["avisos"])[:120])

print("\nTODO OK" if not fallos else f"\n{fallos} FALLAN")
sys.exit(1 if fallos else 0)
