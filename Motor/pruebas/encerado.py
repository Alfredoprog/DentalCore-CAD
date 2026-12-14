"""Pruebas del encerado diagnóstico: colocar en el clic, el contralateral por el espejo registrado, mover con simetría y
en cadena, y medir. Primero contra una arcada simétrica construida (el plano de simetría conocido, girado y corrido),
después contra arcadas segmentadas del banco (el 11 espejado contra el 21 del mismo paciente)."""
import glob
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from caso import espejo_de_arcada, geometria_arcada  # noqa: E402
from encerado import colocar, contralateral, espejar, medir, mover, movimiento  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    fallos += not c
    print(f"{'OK   ' if c else 'FALLA'} {m}" + (f"  → {extra}" if extra else ""))


ok(contralateral(11) == 21 and contralateral(26) == 16 and contralateral(37) == 47 and contralateral(55) == 65
   and contralateral(9) is None, "el contralateral FDI de cada cuadrante")

# ── una arcada simétrica: 14 «dientes» (esferas) sobre una parábola, simétrica respecto de x = 0, y después girada y
#    corrida con una rígida conocida. El plano verdadero es el x = 0 llevado por esa rígida.
rng = np.random.default_rng(3)
xs = np.array([3.5, 10.0, 15.5, 20.0, 23.5, 26.0, 27.5])
sitios = [(s * x, 0.045 * x ** 2 * 1.6, 0.0) for x in xs for s in (-1, 1)]
partes = []
for i, c in enumerate(sitios):
    e = trimesh.creation.icosphere(subdivisions=3, radius=3.2 + 0.25 * (i // 2 % 3))
    e.vertices[:, 2] *= 1.4
    e.apply_translation(c)
    partes.append(e)
base = trimesh.util.concatenate(partes)
G = trimesh.transformations.rotation_matrix(0.6, [0.3, 0.2, 1.0])
G[:3, 3] = [12.0, -7.0, 4.0]
arc = base.copy()
arc.apply_transform(G)
V, F = arc.vertices, arc.faces
w_true = G[:3, :3] @ [1.0, 0, 0]
c_true = G[:3, 3]


def reflejar(P):
    d = (P - c_true) @ w_true
    return P - 2 * d[:, None] * w_true


geo = geometria_arcada(V, F)
S = espejo_de_arcada(V, F, geo)
muestra = V[rng.choice(len(V), 2000, replace=False)]
err_S = float(np.abs(muestra @ S[:3, :3].T + S[:3, 3] - reflejar(muestra)).max())
ok(geo["completa"] and np.linalg.det(S[:3, :3]) < 0 and err_S < 0.05,
   "el espejo registrado de la arcada simétrica es su plano verdadero", f"error máx {err_S:.4f} mm")

# el 11 en el sitio −3,5 (arriba de la esfera: su normal mira a +z de la arcada construida)
s11 = G[:3, :3] @ [-3.5, 0.045 * 3.5 ** 2 * 1.6, 3.2 * 1.4] + G[:3, 3]
z_arc = G[:3, :3] @ [0, 0, 1.0]
p11 = colocar(11, s11, z_arc, geo)
alto = p11["V"] @ p11["marco"][:, 2]
lat = (p11["V"].mean(0) - s11) - float((p11["V"].mean(0) - s11) @ p11["marco"][:, 2]) * p11["marco"][:, 2]
ok(abs(alto.max() - s11 @ p11["marco"][:, 2]) < 1e-9 and np.linalg.norm(lat) < 1e-9 and p11["marco"][:, 2] @ z_arc > 0.99,
   "colocar: la punta a la altura del clic, centrada en él, la oclusal hacia donde mira la cara del clic",
   f"oclusal·arcada {p11['marco'][:, 2] @ z_arc:.3f}")
ok(abs(abs(np.linalg.det(p11["marco"])) - 1) < 1e-9 and trimesh.Trimesh(p11["V"], p11["F"]).is_watertight
   and trimesh.Trimesh(p11["V"], p11["F"]).volume > 0, "la pieza colocada es una rotación propia, estanca y hacia afuera")
p11b = colocar(11, s11, -z_arc, geo)
ok(p11b["marco"][:, 2] @ z_arc < -0.99, "contraprueba: con la cara del clic al revés, la punta va al revés")
try:
    colocar(11, s11, np.cross(z_arc, w_true), geo)
    ok(False, "un clic en una cara axial se rechaza")
except ValueError as e:
    ok("incisal u oclusal" in str(e), "un clic en una cara axial se rechaza", str(e)[:70])

# el 21 por el espejo: cae exactamente sobre el 11 reflejado por el plano verdadero
p21 = espejar(p11, S, 11)
e21 = float(np.abs(p21["V"] - reflejar(p11["V"])).max())
m21 = trimesh.Trimesh(p21["V"], p21["F"])
ok(e21 < 0.05 and m21.is_watertight and m21.volume > 0, "el contralateral espejado cae sobre el reflejo verdadero, estanco y hacia afuera",
   f"error máx {e21:.4f} mm · volumen {m21.volume:.1f} vs {trimesh.Trimesh(p11['V'], p11['F']).volume:.1f}")
q21 = colocar(21, reflejar(s11[None])[0], z_arc, geo)
ang_v = np.degrees(np.arccos(np.clip(p21["marco"][:, 0] @ q21["marco"][:, 0], -1, 1)))
ang_m = np.degrees(np.arccos(np.clip(p21["marco"][:, 1] @ q21["marco"][:, 1], -1, 1)))
ok(ang_v < 1.0 and ang_m < 1.0, "el marco del espejado coincide con el del 21 colocado a mano en el sitio reflejado (vestibular y mesial)",
   f"vestibular {ang_v:.2f}° · mesial {ang_m:.2f}°")

# mover con simetría: el 21 queda el espejo exacto del 11 movido
piezas = {11: dict(p11), 21: dict(p21)}
A = movimiento(p11["marco"], p11["V"].mean(0), (0.5, 0.8, -0.3), giro_grados=7.0, escala=1.05)
mov = mover(piezas, 11, A, S=S)
e_sim = float(np.abs(piezas[21]["V"] - (piezas[11]["V"] @ S[:3, :3].T + S[:3, 3])).max())
ok(sorted(mov) == [11, 21] and e_sim < 1e-6, "con simetría el contralateral sigue siendo el espejo del movido", f"{e_sim:.2e} mm")
d11 = piezas[11]["V"].mean(0) - p11["V"].mean(0)
ok(abs(d11 @ p11["marco"][:, 1] - 0.8) < 0.05 and abs(d11 @ p11["marco"][:, 0] - 0.5) < 0.05,
   "el traslado va en los ejes de la pieza (vestibular, mesial)", f"V {d11 @ p11['marco'][:, 0]:.3f} · M {d11 @ p11['marco'][:, 1]:.3f}")
piezas2 = {11: dict(p11), 21: dict(p21)}
mover(piezas2, 11, A, S=None)
ok(np.array_equal(piezas2[21]["V"], p21["V"]), "contraprueba: sin simetría el contralateral no se mueve")
piezas3 = {11: dict(p11), 21: dict(p21)}
At = movimiento(p11["marco"], p11["V"].mean(0), (0, 0, 0.4))
mover(piezas3, 11, At, cadena=True)
ok(all(np.allclose(piezas3[f]["V"] - {11: p11, 21: p21}[f]["V"], 0.4 * p11["marco"][:, 2]) for f in (11, 21)),
   "en cadena el mismo movimiento a todas")

# la línea media marcada: el espejo corrido por un punto 1 mm al costado del plano verdadero deja ese punto fijo en la
# dirección de la normal, con la misma orientación, y el plano corrido exactamente 1 mm
from encerado import espejo_por_punto  # noqa: E402
_w = np.real(np.linalg.eig(S[:3, :3])[1][:, int(np.argmin(np.real(np.linalg.eig(S[:3, :3])[0])))])
_p0 = p11["V"].mean(0)
_p0 = _p0 + float((S[:3, :3] @ _p0 + S[:3, 3] - _p0) @ _w) / 2 * _w          # un punto del plano registrado
S1 = espejo_por_punto(S, _p0 + 1.0 * _w)
_q = _p0 + 1.0 * _w
ok(np.allclose(S1[:3, :3], S[:3, :3]) and abs(float((S1[:3, :3] @ _q + S1[:3, 3] - _q) @ _w)) < 1e-9
   and abs(float((S1[:3, 3] - S[:3, 3]) @ _w) / 2 - 1.0) < 1e-9,
   "línea media: el espejo corrido pasa por el punto marcado, misma orientación, 1 mm exacto")
ok(np.allclose(espejo_por_punto(S, _p0), S, atol=1e-9), "contraprueba: con un punto del plano, el espejo no cambia")

# guardar y abrir: cada pieza se guarda como la afín desde su diente de biblioteca (el 21 espejado, desde el 11 con
# det < 0) y se rehace igual; una pieza que no es una afín de su biblioteca no se guarda
import json  # noqa: E402
from encerado import documento, restaurar  # noqa: E402
doc = json.loads(json.dumps(documento(piezas, {"ruta": "arcada.stl", "sha256": "x"})))
re_ = restaurar(doc)
e_rest = max(float(np.abs(re_[f]["V"] - piezas[f]["V"]).max()) for f in (11, 21))
m21r = trimesh.Trimesh(re_[21]["V"], re_[21]["F"])
ok(e_rest < 1e-6 and doc["piezas"][1]["biblioteca_fdi"] == 11 and np.linalg.det(np.asarray(doc["piezas"][1]["afin"])[:3, :3]) < 0
   and np.array_equal(re_[21]["F"], piezas[21]["F"]) and m21r.is_watertight and m21r.volume > 0,
   "guardar y abrir rehace las piezas (el 21 espejado desde el 11, caras dadas vuelta, hacia afuera)", f"{e_rest:.1e} mm")
roto = {11: dict(piezas[11])}
roto[11]["V"] = roto[11]["V"].copy()
roto[11]["V"][0] += 0.2
try:
    documento(roto, {"ruta": "a", "sha256": "x"})
    ok(False, "contraprueba: una pieza deformada (no afín) no se guarda")
except ValueError as e:
    ok("afín" in str(e), "contraprueba: una pieza deformada (no afín) no se guarda", str(e)[:80])
try:
    movimiento(p11["marco"], [0, 0, 0], escala=2.5)
    ok(False, "escala fuera de 0,5–2,0 se rechaza")
except ValueError:
    ok(True, "escala fuera de 0,5–2,0 se rechaza")

# esculpir: un toque de agregar en la cara vestibular del 11 mueve el vértice del centro EXACTAMENTE la fuerza por su
# normal, nada desde el radio y nada de la cara palatina; con el mismo toque reflejado en el 21 (lo que hace la
# simetría) el 21 sigue siendo el espejo exacto del 11; sin él, deja de serlo. Y esculpida y movida se guarda y se
# rehace igual (el esculpido en coordenadas de la biblioteca).
from encerado import esculpir, _normales  # noqa: E402
E = {11: dict(p11), 21: dict(p21)}
V0 = E[11]["V"].copy()
N0 = _normales(V0, np.asarray(E[11]["F"]))
iv = int(np.argmax((V0 - V0.mean(0)) @ p11["marco"][:, 0]))
pv = V0[iv]
n_mov = esculpir(E[11], 11, pv, "agregar", 2.0, 0.3)
dV = E[11]["V"] - V0
lejos = np.linalg.norm(V0 - pv, axis=1) >= 2.0
atras = N0 @ N0[iv] <= 0
vol = [trimesh.Trimesh(x, E[11]["F"]).volume for x in (V0, E[11]["V"])]
ok(n_mov > 0 and np.allclose(dV[iv], 0.3 * N0[iv], atol=1e-12) and not dV[lejos].any() and not dV[atras].any() and vol[1] > vol[0],
   "esculpir: el centro sube exactamente la fuerza por su normal, nada desde el radio ni de la otra cara, y agrega volumen",
   f"{n_mov} vértices · {vol[0]:.1f} → {vol[1]:.1f} mm³")
esculpir(E[21], 21, S[:3, :3] @ pv + S[:3, 3], "agregar", 2.0, 0.3)
e_esc = float(np.abs(E[21]["V"] - (E[11]["V"] @ S[:3, :3].T + S[:3, 3])).max())
ok(e_esc < 1e-6, "esculpir con espejo: el mismo toque en el punto reflejado deja al 21 como espejo exacto del 11", f"{e_esc:.1e} mm")
E2 = {11: dict(p11), 21: dict(p21)}
esculpir(E2[11], 11, pv, "agregar", 2.0, 0.3)
e_sin = float(np.linalg.norm(E2[21]["V"] - (E2[11]["V"] @ S[:3, :3].T + S[:3, 3]), axis=1).max())
ok(abs(e_sin - 0.3) < 1e-9, "contraprueba: esculpido sólo el 11, el 21 ya no es su espejo", f"{e_sin:.4f} mm")
# alisar: un pico angosto (radio 0,8) se baja alisando
E3 = {11: dict(p11)}
esculpir(E3[11], 11, pv, "agregar", 0.8, 0.4)
pico = float(np.linalg.norm(E3[11]["V"] - V0, axis=1).max())
for _ in range(4):
    esculpir(E3[11], 11, E3[11]["V"][iv], "alisar", 1.5, 1.0)
alis = float(np.linalg.norm(E3[11]["V"][iv] - V0[iv]))
ok(alis < 0.6 * pico, "alisar baja un pico angosto", f"{pico:.3f} → {alis:.3f} mm en el centro")
E4 = {11: dict(p11)}
esculpir(E4[11], 11, pv, "quitar", 2.0, 0.3)
ok(trimesh.Trimesh(E4[11]["V"], E4[11]["F"]).volume < vol[0], "quitar saca volumen")
try:
    esculpir(dict(p11), 11, pv, "estirar", 2.0, 0.3)
    ok(False, "un pincel desconocido se rechaza")
except ValueError:
    ok(True, "un pincel desconocido se rechaza")
mover(E, 11, movimiento(E[11]["marco"], E[11]["V"].mean(0), (0.3, -0.2, 0.1), giro_grados=4.0), S=S)
docE = json.loads(json.dumps(documento(E, {"ruta": "arcada.stl", "sha256": "x"})))
reE = restaurar(docE)
e_re = max(float(np.abs(reE[f]["V"] - E[f]["V"]).max()) for f in (11, 21))
ok(e_re < 1e-6 and all("esculpido" in q for q in docE["piezas"]) and docE["piezas"][0]["esculpido"]["indices"] == docE["piezas"][1]["esculpido"]["indices"],
   "esculpida y movida se guarda y se abre igual (el 11 y su espejo, mismo esculpido en la biblioteca)", f"{e_re:.1e} mm")
mover(reE, 11, movimiento(reE[11]["marco"], reE[11]["V"].mean(0), (0, 0, 0.2)), S=S)
ok(float(np.abs(reE[21]["V"] - (reE[11]["V"] @ S[:3, :3].T + S[:3, 3])).max()) < 1e-6 and "afin" in reE[11],
   "abierta, sigue moviéndose con simetría y guardando su afín")

# medir: lo que agrega sobre la esfera de su sitio y el antagonista que se mete
r = medir({11: p11}, V, F)
ok(r["piezas"][11]["estanca"] and r["piezas"][11]["agrega_max_mm"] > 0, "medir: estanca y lo que sobresale del escaneo",
   f"agrega {r['piezas'][11]['agrega_max_mm']:.2f} mm")
tapa = trimesh.creation.box(extents=[12, 12, 2.0])
tapa.apply_translation([-3.5, 0.045 * 3.5 ** 2 * 1.6, 3.2 * 1.4 + 1.0 - 0.6])   # la cara de abajo 0,6 mm bajo la punta
tapa.apply_transform(G)
tapa = tapa.subdivide_to_size(0.5)
r2 = medir({11: p11}, V, F, antagonista=(tapa.vertices, tapa.faces))
ok(abs(r2["piezas"][11]["penetra_antagonista_mm"] - 0.6) < 0.02 and r2["avisos"],
   "medir: la pieza que se mete 0,6 mm en el antagonista", f"{r2['piezas'][11]['penetra_antagonista_mm']:.3f} mm")
tapa.apply_translation(z_arc * 1.0)
r3 = medir({11: p11}, V, F, antagonista=(tapa.vertices, tapa.faces))
ok(r3["piezas"][11]["penetra_antagonista_mm"] == 0 and not r3["avisos"], "contraprueba: con el antagonista 0,4 mm arriba, no se mete")

# contactos entre piezas vecinas: dos esferas r = 4 (polos en el eje que las une) con los centros a 7,5 → se pisan 0,5
# (8 − 7,5); a 8,3 → tronera 0,3; el 11 y el 13 no son vecinas y no se miden
from encerado import contactos, vecinas  # noqa: E402
ok(sorted(vecinas(11)) == [12, 21] and sorted(vecinas(18)) == [17] and sorted(vecinas(41)) == [31, 42] and sorted(vecinas(55)) == [54],
   "vecinas: la de al lado y, en los centrales, la del otro lado")
_esf = trimesh.creation.uv_sphere(radius=4.0, count=[96, 96])


def _par(d, f=11, g=21):
    A, B = _esf.copy(), _esf.copy()
    B.apply_translation([0, 0, d])
    return {f: {"V": np.asarray(A.vertices), "F": np.asarray(A.faces), "origen": "prueba"},
            g: {"V": np.asarray(B.vertices), "F": np.asarray(B.faces), "origen": "prueba"}}


c = contactos(_par(7.5))[0]
ok(c["piezas"] == [11, 21] and abs(c["se_pisan_mm"] - 0.5) < 0.02 and c["tronera_mm"] is None,
   "contactos: dos esferas con los centros a 7,5 se pisan 0,5 mm", str(c))
c = contactos(_par(8.3))[0]
ok(c["se_pisan_mm"] == 0 and abs(c["tronera_mm"] - 0.3) < 0.02, "contraprueba: a 8,3 no se pisan y la tronera es 0,3", str(c))
ok(contactos(_par(7.5, 11, 13)) == [], "el 11 y el 13 no son vecinas: no se mide el par")
r4 = medir(_par(7.5), V, F)
ok(any("11 y 21 se pisan 0.50" in x for x in r4["avisos"]) and r4["contactos"][0]["se_pisan_mm"] > 0,
   "medir devuelve los contactos y avisa cuando se pisan", str(r4["avisos"])[:120])
r5 = medir(_par(8.3), V, F)
ok(not any("se pisan" in x for x in r5["avisos"]), "contraprueba: con tronera no hay aviso de que se pisan")

# ── DATOS REALES: el 11 segmentado, espejado por la arcada registrada, contra el 21 del mismo paciente. La boca no es
#    simétrica: esto mide cuánto se parece, y que el espejo registrado es mejor que la línea media del contorno.
SEG = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/seg")
casos = sorted(glob.glob(os.path.join(SEG, "*_UpperJawScan")))[:3]
if casos:
    from scipy.spatial import cKDTree
    res = []
    for d in casos:
        if not all(os.path.exists(os.path.join(d, f"{f}.stl")) for f in (11, 21)):
            continue
        partes = [trimesh.load(p, force="mesh") for p in sorted(glob.glob(os.path.join(d, "*.stl")))]
        a = trimesh.util.concatenate(partes)
        g = geometria_arcada(a.vertices, a.faces)
        if not g["completa"]:
            continue
        T = espejo_de_arcada(a.vertices, a.faces, g)
        t11 = trimesh.load(os.path.join(d, "11.stl"), force="mesh").vertices
        t21 = cKDTree(trimesh.load(os.path.join(d, "21.stl"), force="mesh").vertices)
        reg = float(np.median(t21.query(t11 @ T[:3, :3].T + T[:3, 3])[0]))
        n = np.asarray(g["normal"], float)
        w = np.cross(n, g["adelante"])
        w /= np.linalg.norm(w)
        S0 = np.eye(3) - 2 * np.outer(w, w)
        lin = float(np.median(t21.query(t11 @ S0.T + 2 * float(np.asarray(g["punto_anterior"]) @ w) * w)[0]))
        res.append((os.path.basename(d)[:3], reg, lin))
    # 002 tiene la línea media dentaria corrida ~1,5 mm de la de la arcada (centros del segmentador: 11/21 en x −1,9;
    # 16/26 en −0,4): ningún plano refleja las dos cosas, y el espejo refleja la arcada. Por eso no hay un umbral
    # único: lo que se exige es que el registrado nunca sea peor que la línea media del contorno, y en los simétricos
    # quede bajo 1 mm.
    ok(len(res) >= 2 and all(r_ <= l_ + 0.01 for _, r_, l_ in res) and sum(r_ < 1.0 for _, r_, _ in res) >= 2,
       "banco: el 11 espejado por la arcada registrada cae sobre el 21 (bajo 1 mm salvo línea media corrida) y nunca peor que por la línea media",
       " · ".join(f"{c} {r_:.2f} vs {l_:.2f} mm" for c, r_, l_ in res))
    # contactos sobre 001: el 11 de biblioteca en la punta del 11 real y el 21 por el espejo se pisan; corriendo el 11
    # a distal con la simetría prendida (el 21 se va igual del otro lado) lo que se pisan baja, y ya abierta la tronera
    # crece EXACTAMENTE lo que se separaron (0,5 mm de cada lado = 1,0)
    d = casos[0]
    a = trimesh.util.concatenate([trimesh.load(p_, force="mesh") for p_ in sorted(glob.glob(os.path.join(d, "*.stl")))])
    g = geometria_arcada(a.vertices, a.faces)
    T = espejo_de_arcada(a.vertices, a.faces, g)
    n = np.asarray(g["normal"], float)
    t11 = trimesh.load(os.path.join(d, "11.stl"), force="mesh").vertices
    n = n if (t11.mean(0) - a.vertices.mean(0)) @ n > 0 else -n
    punta = t11[np.argmax(t11 @ n)]
    serie = []
    for paso in (0.0, 1.0, 2.5, 3.0):
        pz = {11: colocar(11, punta, n, g)}
        pz[21] = espejar(pz[11], T, 11)
        mover(pz, 11, movimiento(pz[11]["marco"], pz[11]["V"].mean(0), (0, -paso, 0)), S=T)
        serie.append(contactos(pz)[0])
    ok(serie[0]["se_pisan_mm"] > serie[1]["se_pisan_mm"] > 0 and serie[2]["tronera_mm"] and serie[3]["tronera_mm"]
       and abs(serie[3]["tronera_mm"] - serie[2]["tronera_mm"] - 1.0) < 0.05,
       "banco 001: separando 11 y 21 lo que se pisan baja, y la tronera crece lo que se separaron (1,0)",
       " · ".join(f"{c['se_pisan_mm']}/{c['tronera_mm']}" for c in serie))
    # la forma Natural (los maestros de Dundee): el 11 colocado en la punta del 11 real queda orientado como el de la
    # forma de siempre en el mismo clic; girado 180° en su eje (vestibular hacia palatino) se aparta más. Contra el 11
    # real la distancia no sirve: la colocación por clic deja ~1,7 mm de mediana con cualquiera de las dos
    from scipy.spatial import cKDTree  # noqa: E402
    from colocar_corona import carpeta_forma  # noqa: E402
    try:
        nat = carpeta_forma("natural")
    except ValueError:
        nat = None
    if nat:
        pn = colocar(11, punta, n, g, nat)
        pv = colocar(11, punta, n, g)
        Pm = np.asarray(pn["marco"], float)
        c_ = pn["V"].mean(0)
        R180 = trimesh.transformations.rotation_matrix(np.pi, Pm[:, 2])[:3, :3]
        girada = (pn["V"] - c_) @ R180.T + c_

        def chamfer(A, B):
            A, B = A - A.mean(0), B - B.mean(0)
            return 0.5 * float(cKDTree(B).query(A)[0].mean() + cKDTree(A).query(B)[0].mean())
        d_ = [chamfer(pn["V"], pv["V"]), chamfer(girada, pv["V"])]
        ok(d_[0] < d_[1] - 0.02, "banco 001: el 11 de la forma Natural queda orientado como el de siempre en el mismo clic",
           f"{d_[0]:.3f} mm contra {d_[1]:.3f} girado 180°")
        pz = {11: pn}
        pz[21] = espejar(pn, T, 11)
        lados = [sorted(np.linalg.svd(P_["V"] - P_["V"].mean(0), compute_uv=False)) for P_ in (pn, pz[21])]
        ok(np.allclose(lados[0], lados[1], rtol=1e-6),
           "banco 001: el 21 de la forma Natural por el espejo de la arcada es el 11 reflejado (mismo tamaño)")
    else:
        print("(sin la forma Natural instalada: salteada)")
    # la línea media marcada en el contacto 11-21: en 002 (línea media corrida) el 11 espejado cae sobre el 21; en los
    # simétricos no empeora
    lm = []
    for d in casos:
        a = trimesh.util.concatenate([trimesh.load(p_, force="mesh") for p_ in sorted(glob.glob(os.path.join(d, "*.stl")))])
        g = geometria_arcada(a.vertices, a.faces)
        T = espejo_de_arcada(a.vertices, a.faces, g)
        t11 = trimesh.load(os.path.join(d, "11.stl"), force="mesh").vertices
        t21 = cKDTree(trimesh.load(os.path.join(d, "21.stl"), force="mesh").vertices)
        dd, ii = t21.query(t11)
        k_ = int(np.argmin(dd))
        T2 = espejo_por_punto(T, (t11[k_] + t21.data[ii[k_]]) / 2)
        med = [float(np.median(t21.query(t11 @ M[:3, :3].T + M[:3, 3])[0])) for M in (T, T2)]
        lm.append((os.path.basename(d)[:3], *med))
    ok(all(b_ <= a_ + 0.05 for _, a_, b_ in lm) and dict((c, b_) for c, _, b_ in lm).get("002", 9) < 1.5,
       "banco: marcando la línea media en el contacto 11-21, 002 deja de salir corrido y los simétricos no empeoran",
       " · ".join(f"{c} {a_:.2f} → {b_:.2f} mm" for c, a_, b_ in lm))
else:
    print("(sin el banco segmentado: sección real salteada)")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
