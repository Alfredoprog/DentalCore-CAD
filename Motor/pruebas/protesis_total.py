"""Prueba de `protesis_total` contra un reborde ANALÍTICO: una herradura cuya cresta es una curva conocida (media elipse de
semiejes 27 × 33 mm más 15 mm rectos hacia atrás), de perfil gaussiano (alto 8, ancho 4) y, en la superior, el paladar a
2 mm. Se sabe dónde está la cresta, de qué lado es cada cuadrante y dónde tiene que quedar cada punta."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import protesis_total as pt  # noqa: E402

fallos = 0


def ok(c, que, detalle=""):
    global fallos
    print(("OK    " if c else "FALLA ") + que + (f"  → {detalle}" if detalle else ""))
    fallos += 0 if c else 1


FU = "valores de banco de prueba, NO clínicos"
A_, B_, RECTO, ALTO, ANCHO = 27.0, 33.0, 15.0, 8.0, 4.0
fi = np.linspace(-np.pi / 2, np.pi / 2, 721)
CURVA = np.vstack([np.c_[np.full(60, -A_), np.linspace(-RECTO, 0, 60, endpoint=False)],
                   np.c_[A_ * np.sin(fi), B_ * np.cos(fi)],
                   np.c_[np.full(60, A_), np.linspace(0, -RECTO, 61)[1:]]])


def reborde(paladar: bool, paso=0.3):
    from matplotlib.path import Path
    from scipy.spatial import cKDTree
    xs, ys = np.arange(-40, 40 + 1e-9, paso), np.arange(-RECTO - 12, B_ + 12 + 1e-9, paso)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    P = np.c_[X.ravel(), Y.ravel()]
    d = cKDTree(CURVA).query(P)[0]
    adentro = Path(np.vstack([CURVA, [[A_, -RECTO - 30], [-A_, -RECTO - 30]]])).contains_points(P) & (P[:, 1] > -RECTO)
    Z = ALTO * np.exp(-(d / ANCHO) ** 2)
    if paladar:
        Z = np.where(adentro, np.maximum(Z, 2.0), Z)
    mascara = (d <= 12) | (adentro if paladar else False)
    mascara &= P[:, 1] >= -RECTO - (0 if paladar else 0)
    idx = -np.ones(len(P), int)
    idx[mascara] = np.arange(mascara.sum())
    I = idx.reshape(X.shape)
    caras = []
    for a, b, c, e in ((I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]),):
        for t in ((a, b, c), (a, c, e)):
            T = np.stack([x.ravel() for x in t], 1)
            caras.append(T[(T >= 0).all(1)])
    Fm = np.vstack(caras)
    Vm = np.c_[P[mascara], Z[mascara]]
    return Vm, Fm


def borde_de(Vm, paladar: bool):
    """El borde de la base a 6 mm por fuera de la cresta y, en la superior, cruzando el paladar atrás (en la inferior, a 6
    mm por dentro). Sobre la superficie: la altura del vértice más cercano."""
    from scipy.spatial import cKDTree
    t = np.gradient(CURVA, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    nor = np.c_[t[:, 1], -t[:, 0]]
    nor *= np.sign(((CURVA - [0, 0]) * nor).sum(1))[:, None]
    afuera = CURVA + 6 * nor
    if paladar:
        atras = np.c_[np.linspace(afuera[-1, 0], afuera[0, 0], 40), np.full(40, -RECTO + 1)]
        B = np.vstack([afuera[::6], atras])
    else:
        B = np.vstack([afuera[::6], (CURVA - 6 * nor)[::-6]])
    k = cKDTree(Vm[:, :2]).query(B)[1]
    return np.c_[B, Vm[k, 2]]


# ══ 1. LA CRESTA Y EL EJE ══
Vs, Fs = reborde(True)
eje = pt.eje_del_reborde(Vs, Fs)
ok(abs(eje[2] - 1) < 1e-3, "el eje de la superior apunta hacia la boca (+Z, por las caras)", str(np.round(eje, 4)))
ok(abs(pt.eje_del_reborde(Vs, Fs[:, ::-1])[2] + 1) < 1e-3, "con las caras al revés, el eje se da vuelta (contraprueba)")
# un MODELO cerrado (el reborde con un zócalo plano debajo): las caras se anulan, el eje sale del zócalo
import trimesh as _tm  # noqa: E402
_ab = _tm.Trimesh(Vs, Fs, process=False)
_bor = _ab.edges_sorted[_tm.grouping.group_rows(_ab.edges_sorted, require_count=1)]
_lazo = _tm.graph.traversals(_bor, mode="dfs")
ok(len(_lazo) == 1, "el reborde abierto tiene un solo borde (para cerrarlo con el zócalo)", str(len(_lazo)))
_l, _n = _lazo[0], len(Vs)
_k = np.arange(len(_l))
_Vc = np.vstack([Vs, np.c_[Vs[_l, :2], np.full(len(_l), -5.0)], [[*Vs[_l, :2].mean(0), -5.0]]])  # pared y zócalo en z = −5
_Fc = np.vstack([Fs, np.c_[_l, np.roll(_l, -1), _n + np.roll(_k, -1)], np.c_[_l, _n + np.roll(_k, -1), _n + _k],
                 np.c_[_n + _k, _n + np.roll(_k, -1), np.full(len(_l), _n + len(_l))]])
_cerr = _tm.Trimesh(_Vc, _Fc, process=True)
_tm.repair.fix_normals(_cerr)
ok(_cerr.is_watertight and _cerr.volume > 0, "el modelo cerrado de prueba es un sólido", f"{len(_cerr.faces)} caras")
ejc = pt.eje_del_reborde(np.asarray(_cerr.vertices), np.asarray(_cerr.faces))
ok(ejc[2] > 0.99, "en el modelo cerrado el eje apunta a la boca (lejos del zócalo)", str(np.round(ejc, 3)))
_inv = pt.eje_del_reborde(np.asarray(_cerr.vertices) * [1, 1, -1], np.asarray(_cerr.faces)[:, ::-1])
ok(_inv[2] < -0.99, "el mismo modelo dado vuelta: el eje también (contraprueba)", str(np.round(_inv, 3)))
_bola = _tm.creation.icosphere(3, 20.0)
try:
    pt.eje_del_reborde(np.asarray(_bola.vertices), np.asarray(_bola.faces))
    ok(False, "un sólido cerrado sin base plana: se niega")
except ValueError as e:
    ok("sin una base plana" in str(e), "un sólido cerrado sin base plana: se niega (contraprueba)", str(e)[:50])
import ferula  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402
# sin zócalo plano: el lado áspero. Un sólido cerrado liso (elipsoide) con «cúspides» de 1,5 mm de un solo lado
_el = _tm.creation.icosphere(5, 1.0)
_Ve = np.asarray(_el.vertices) * [20.0, 15.0, 6.0]
_arr = _Ve[:, 2] > 0
_Ve[_arr, 2] += 1.5 * np.abs(np.sin(0.9 * _Ve[_arr, 0]) * np.sin(0.9 * _Ve[_arr, 1])) * (_Ve[_arr, 2] / 6.0)
_ea = pt.eje_del_reborde(_Ve, np.asarray(_el.faces))
ok(_ea[2] > 0.99, "sin zócalo: el eje sale del lado de las cúspides", f"{np.round(_ea, 3)} · ásperos "
   f"{pt._aspereza(_Ve, np.array([0, 0, 1.0])):.3f} contra {pt._aspereza(_Ve, np.array([0, 0, -1.0])):.3f}")
_eb = pt.eje_del_reborde(_Ve * [1, 1, -1], np.asarray(_el.faces)[:, ::-1])
ok(_eb[2] < -0.99, "el mismo sólido dado vuelta: el eje también (contraprueba)", str(np.round(_eb, 3)))
# en modelos reales sin zócalo (ProsthoObjects3D, CC BY): los dientes segmentados quedan del lado al que apunta el eje
_P3 = os.path.expanduser("~/Desktop/datasets/zenodo_prostho3d")
for _sid in ("256",):
    _st = [os.path.join(r, f) for r, _, fs in os.walk(_P3) if "seg" not in r for f in fs if f == f"{_sid}.stl"]
    if not _st or not os.path.isdir(os.path.join(_P3, "seg", _sid)):
        continue
    _m = _tm.load(_st[0])
    _ej = pt.eje_del_reborde(np.asarray(_m.vertices), np.asarray(_m.faces))
    # local: en la planta de cada diente, su centro queda por encima de la mitad del espesor del modelo ahí
    _R3 = ferula.marco(_ej)
    _Vm = np.asarray(_m.vertices) @ _R3.T
    _kd = cKDTree(_Vm[:, :2])
    _dd = []
    for f in sorted(os.listdir(os.path.join(_P3, "seg", _sid))):
        if not f[:2].isdigit():
            continue
        _ct = _tm.load(os.path.join(_P3, "seg", _sid, f)).vertices.mean(0) @ _R3.T
        _z = _Vm[_kd.query_ball_point(_ct[:2], 2.0), 2]
        _dd.append(float(_ct[2] - (_z.min() + _z.max()) / 2))
    ok(len(_dd) > 0 and min(_dd) > 0, f"modelo real {_sid} sin zócalo: los {len(_dd)} dientes quedan del lado del eje",
       f"de {min(_dd):.1f} a {max(_dd):.1f} mm sobre la mitad del modelo en su lugar")
# y en modelos reales CON zócalo, donde decide el zócalo: el lado áspero es el mismo (referencia independiente)
for _sid in ("24", "106", "201", "370"):
    _st = [os.path.join(r, f) for r, _, fs in os.walk(_P3) if "seg" not in r for f in fs if f == f"{_sid}.stl"]
    if not _st:
        continue
    _m = _tm.load(_st[0])
    _V3, _F3 = np.asarray(_m.vertices), np.asarray(_m.faces)
    _ez = pt.eje_del_reborde(_V3, _F3)
    _a, _b = pt._aspereza(_V3, _ez), pt._aspereza(_V3, -_ez)
    ok(_a > pt.ASPEREZA_COCIENTE * _b, f"modelo real {_sid} con zócalo: el lado áspero es el de la boca que da el zócalo",
       f"{_a:.3f} contra {_b:.3f}")
cr = pt.cresta(Vs, Fs, eje)
from scipy.spatial import cKDTree  # noqa: E402
dcur = cKDTree(CURVA).query(cr["puntos"][:, :2])[0]
ok(np.percentile(dcur, 95) < 0.3 and abs(np.median(cr["puntos"][:, 2]) - ALTO) < 0.05,
   "la cresta sigue la curva (p95 en planta) a la altura 8", f"p95 {np.percentile(dcur, 95):.3f} mm, z {np.median(cr['puntos'][:, 2]):.3f}")
lm = cr["linea_media"]
ok(abs(lm["punto"][0]) < 0.3 and abs(lm["adelante"][1] - 1) < 1e-3, "la línea media es x = 0, hacia +Y",
   f"{np.round(lm['punto'], 3)} {np.round(lm['adelante'], 4)}")
ok(cr["puntos"][:, 1].min() > -RECTO + 0.5, "la cresta termina antes del corte del escaneo (no toma el borde)",
   f"y mín {cr['puntos'][:, 1].min():.2f}")

# la cresta MARCADA a mano (12 puntos sobre la curva, de un extremo al otro): la misma curva y la misma línea media
mk = np.c_[CURVA[np.linspace(10, len(CURVA) - 11, 12).astype(int)], np.full(12, ALTO)]
crm = pt.cresta(Vs, Fs, eje, mk)
dm = cKDTree(CURVA).query(crm["puntos"][:, :2])[0]
ok(np.percentile(dm, 95) < 0.6 and abs(crm["linea_media"]["punto"][0]) < 0.3 and crm["linea_media"]["adelante"][1] > 0.999,
   "la cresta marcada a mano sigue la curva y da la misma línea media", f"p95 {np.percentile(dm, 95):.3f} mm")
ok(np.allclose(pt.cresta(Vs, Fs, eje, mk[::-1])["puntos"], crm["puntos"]), "marcada al revés, el mismo sentido")
for malos, que in ((mk[:3], "al menos 4 puntos"), (np.c_[np.linspace(-20, 20, 6), np.zeros(6), np.full(6, ALTO)], "herradura")):
    try:
        pt.cresta(Vs, Fs, eje, malos)
        ok(False, f"cresta marcada mal: se niega ({que})")
    except ValueError as e:
        ok(que in str(e), f"cresta marcada mal: se niega ({que})", str(e)[:60])
# contraprueba: una placa plana (sin reborde) no da cresta; se niega y no inventa una
import trimesh as _tm  # noqa: E402
_pl = _tm.creation.box((60, 50, 2))
try:
    pt.cresta(np.asarray(_pl.vertices), np.asarray(_pl.faces), np.array([0, 0, 1.0]))
    ok(False, "una placa plana no da cresta")
except ValueError as e:
    ok("no se encuentra el reborde" in str(e), "una placa plana no da cresta: se niega", str(e)[:50])

# ══ 2. EL MONTAJE ══
cm = pt.CotasMontaje(altura_anterior_mm=14.0, altura_posterior_mm=11.0, adelante_anterior_mm=2.0, fuente=FU)
r = pt.montar(Vs, Fs, eje, "superior", cm)
P = r["piezas"]
ok(sorted(P) == [*range(11, 18), *range(21, 28)], "14 piezas, 11–17 y 21–27", str(sorted(P)))
# local +x es la izquierda del paciente en la superior (z oclusal hacia abajo del paciente, y adelante): el 1 a −x
ok(all(P[10 + k]["V"][:, 0].mean() < 0 < P[20 + k]["V"][:, 0].mean() for k in range(1, 8)),
   "el cuadrante 1 queda del lado derecho del paciente (−x acá) y el 2 del izquierdo")
n = np.array(r["plano"]["normal"])
d0 = float(n @ np.array(r["plano"]["punto"]))
puntas = [float((P[f]["V"] @ n).max() - d0) for f in P]
ok(max(abs(x) for x in puntas) < 1e-6, "todas las puntas sobre el plano oclusal", f"{max(abs(x) for x in puntas):.2e} mm")
# el plano: a 10 de la cresta en la línea media (la cresta ahí está a z = 8, en (0, 33))
za = (d0 - n[0] * 0 - n[1] * B_) / n[2]
ok(abs(za - (ALTO + 14)) < 0.05, "el plano pasa a 14 mm sobre la cresta en la línea media", f"z {za:.3f}")
sep = [v["separacion_mm"] for v in r["vecinas"]]
sol = [v["solape_mm3"] for v in r["vecinas"]]
ok(max(sep) < 0.05 and max(sol) < 5e-3, "cada diente toca al de al lado: ni espacio ni solape (malla contra malla)",
   f"separación máx {max(sep):.4f} mm, solape máx {max(sol):.5f} mm³")
ok(r["vecinas"][0]["piezas"] == [11, 21] and r["vecinas"][0]["separacion_mm"] < 0.05, "11 y 21 se tocan en la línea media")
c16 = P[16]["V"].mean(0)[:2]
c13 = P[13]["V"].mean(0)[:2]
ok(cKDTree(CURVA).query(c16)[0] < 0.3, "el 16 sobre la cresta (su centro en planta)", f"{cKDTree(CURVA).query(c16)[0]:.3f} mm")
ok(abs(cKDTree(CURVA).query(c13)[0] - 2.0) < 0.3, "el 13 corrido 2 mm por vestibular", f"{cKDTree(CURVA).query(c13)[0]:.3f} mm")
v11 = P[11]["marco"][:, 0]
ok(v11[1] > 0.9, "la cara vestibular del 11 mira adelante", str(np.round(v11, 3)))

# ══ 3. LA INFERIOR (sin paladar): los cuadrantes 3 y 4 ══
Vi, Fi = reborde(False)
ri = pt.montar(Vi, Fi, pt.eje_del_reborde(Vi, Fi), "inferior",
               pt.CotasMontaje(altura_anterior_mm=8.0, altura_posterior_mm=7.0, adelante_anterior_mm=0.0, fuente=FU))
Pi = ri["piezas"]
# en la inferior z oclusal es arriba del paciente: local +x es la derecha, el 4 a +x
ok(sorted(Pi) == [*range(31, 38), *range(41, 48)] and all(Pi[30 + k]["V"][:, 0].mean() < 0 < Pi[40 + k]["V"][:, 0].mean()
                                                          for k in range(1, 8)),
   "inferior: 31–37 y 41–47, el 4 a la derecha del paciente (+x acá)")

# ══ 3b. LA CURVA DE COMPENSACIÓN: las puntas sobre una esfera de radio 100 por las mismas tres puntas ══
def _con_esfera(Vx, Fx, ejex, arcada, base_c, radio):
    c = pt.CotasMontaje(**{**base_c.__dict__, "radio_compensacion_mm": radio})
    return pt.montar(Vx, Fx, ejex, arcada, c)


cmi = pt.CotasMontaje(altura_anterior_mm=8.0, altura_posterior_mm=7.0, adelante_anterior_mm=0.0, fuente=FU)
for nom, (Vx, Fx, ejex, arc, c0, Pplano) in {"superior": (Vs, Fs, eje, "superior", cm, r),
                                              "inferior": (Vi, Fi, pt.eje_del_reborde(Vi, Fi), "inferior", cmi, ri)}.items():
    re_ = _con_esfera(Vx, Fx, ejex, arc, c0, 100.0)
    C = np.array(re_["esfera"]["centro"])
    al = [abs(m["punta_a_la_esfera_mm"]) for m in re_["medido"].values()]
    ok(max(al) < 1e-6, f"{nom}, radio 100: todas las puntas sobre la esfera", f"máx {max(al):.1e} mm")
    nn = np.array(re_["plano"]["normal"])
    ok((C - np.array(re_["plano"]["punto"])) @ nn * (1 if arc == "inferior" else -1) > 90,
       f"{nom}: el centro de la esfera, arriba (del lado del cráneo)")
    q = 1 if arc == "superior" else 3
    pm = {f: re_["medido"][f]["punta_al_plano_mm"] for f in (10 * q + 4, 10 * q + 5)}
    signo = 1 if arc == "superior" else -1               # la superior convexa hacia abajo, la inferior cóncava
    ok(all(0.2 < signo * x < 4.0 for x in pm.values()),
       f"{nom}: los premolares salen del plano hacia {'abajo (convexa)' if arc == 'superior' else 'abajo (cóncava: Spee)'}",
       ", ".join(f"{f}: {x:+.2f} mm" for f, x in pm.items()))
    f6 = 10 * q + 6
    ejez = re_["piezas"][f6]["marco"][:, 2]
    # el eje es el radio por el punto de la cresta debajo del diente (el diente se centra sobre esa vertical); la cresta
    # de esta escena está a z = 8 en todo su largo
    radial = (np.r_[re_["piezas"][f6]["V"].mean(0)[:2], ALTO] - C) * (1 if arc == "superior" else -1)
    ang = np.degrees(np.arccos(abs(ejez @ radial) / np.linalg.norm(radial)))
    ok(ang < 0.5, f"{nom}: el eje del {f6} apunta al centro de la esfera (Wilson)", f"{ang:.2f}°")
    sep = max(v["separacion_mm"] for v in re_["vecinas"])
    ok(sep < 0.05, f"{nom}: con la curva siguen tocándose", f"separación máx {sep:.4f} mm")
    # contraprueba: con un radio de 500 casi plano, los premolares apenas salen del plano; sin radio, no hay esfera
    r5 = _con_esfera(Vx, Fx, ejex, arc, c0, 500.0)
    p5 = abs(r5["medido"][10 * q + 5]["punta_al_plano_mm"])
    ok(p5 < abs(pm[10 * q + 5]) / 3, f"{nom}, contraprueba: con radio 500 el premolar sale mucho menos del plano",
       f"{p5:.2f} contra {abs(pm[10 * q + 5]):.2f} mm")
ok(r["esfera"] is None, "sin radio no hay esfera (el plano de siempre)")
try:
    _con_esfera(Vs, Fs, eje, "superior", cm, 30.0)
    ok(False, "radio de 30 mm: se niega")
except ValueError as e:
    ok(True, "radio de 30 mm: se niega", str(e)[:60])

# ══ 4. CONTRAPRUEBAS DEL MONTAJE ══
for que, kw in (("sin fuente", dict(fuente="")), ("fuente «supuesta»", dict(fuente="supuesto")),
                ("altura de 0", dict(altura_anterior_mm=0.0))):
    c = dict(altura_anterior_mm=10.0, altura_posterior_mm=8.0, adelante_anterior_mm=2.0, fuente=FU)
    c.update(kw)
    try:
        pt.montar(Vs, Fs, eje, "superior", pt.CotasMontaje(**c))
        ok(False, f"{que}: se niega")
    except ValueError as e:
        ok(True, f"{que}: se niega", str(e)[:70])
for que, args in (("piezas salteadas", dict(piezas=(1, 3))), ("arcada inventada", dict(arcada="media"))):
    try:
        pt.montar(Vs, Fs, eje, args.get("arcada", "superior"), cm, **{k: v for k, v in args.items() if k != "arcada"})
        ok(False, f"{que}: se niega")
    except ValueError as e:
        ok(True, f"{que}: se niega", str(e)[:70])

# ══ 5. EL BORDE PROPUESTO ══
bp = pt.borde_propuesto(Vs, Fs, eje, "superior", 6.0)["borde"]
t_ = np.gradient(CURVA, axis=0)
t_ /= np.linalg.norm(t_, axis=1)[:, None]
nor_ = np.c_[t_[:, 1], -t_[:, 0]]
nor_ *= np.sign((CURVA * nor_).sum(1) - (CURVA * nor_).sum(1).min() + 1e-9)[:, None]
afuera_ = CURVA + 6 * np.c_[t_[:, 1], -t_[:, 0]] * np.sign(((CURVA - [0, -40]) * np.c_[t_[:, 1], -t_[:, 0]]).sum(1))[:, None]
del_lado = bp[bp[:, 1] > -RECTO + 4]
d6 = cKDTree(afuera_).query(del_lado[:, :2])[0]
ok(np.median(d6) < 0.3, "borde propuesto de la superior: 6 mm por fuera de la cresta (mediana contra la curva corrida)",
   f"mediana {np.median(d6):.3f} mm")
atras_ = bp[(np.abs(bp[:, 0]) < 3) & (bp[:, 1] < 0)]
ok(len(atras_) >= 3 and atras_[:, 1].max() < -5, "y cierra atrás, de lado a lado del paladar (pasa por x = 0 detrás)",
   f"y en x≈0: {np.round(atras_[:, 1], 1) if len(atras_) else 'no pasa'}")
import trimesh  # noqa: E402
dsup = trimesh.proximity.closest_point(trimesh.Trimesh(Vs, Fs, process=False), bp)[1]
ok(dsup.max() < 0.2, "cada punto, sobre el escaneo (distancia a la superficie)", f"máx {dsup.max():.3f} mm")
bi = pt.borde_propuesto(Vi, Fi, pt.eje_del_reborde(Vi, Fi), "inferior", 6.0, 5.0)["borde"]
di = cKDTree(CURVA).query(bi[:, :2])[0]
ok(np.percentile(di, 10) > 4.5 and np.percentile(di, 90) < 6.5, "inferior: por vestibular y por lingual, sin paladar",
   f"p10 {np.percentile(di, 10):.2f}, p90 {np.percentile(di, 90):.2f} mm")
try:
    pt.borde_propuesto(Vi, Fi, pt.eje_del_reborde(Vi, Fi), "inferior", 6.0)
    ok(False, "inferior sin lingual: se niega")
except ValueError as e:
    ok(True, "inferior sin lingual: se niega", str(e)[:60])

# ══ 6. LA BASE CON LA ENCÍA ══
cb = pt.CotasBase(espesor_mm=2.0, espesor_minimo_mm=1.5, alivio_mm=0.0, encia_cervical_mm=1.5, fuente=FU)
b = pt.disenar_base(Vs, Fs, eje, bp, cb, P, n, paso_mm=0.3)
ok(b["estanca"], "la base (con los alvéolos) es un sólido cerrado", f"volumen {b['volumen_mm3']:.0f} mm³")
ok(b["espesor"]["min_mm"] >= 1.5 - 0.3, "el espesor de la base sobre el reborde llega al mínimo (a un paso de grilla)",
   f"mín {b['espesor']['min_mm']:.2f}, mediana {b['espesor']['mediana_mm']:.2f}")
cub = [m["encia_sobre_el_cuello_mm"] for m in b["medido"].values()]
ok(min(cub) > 1.5 - 0.35 and max(cub) < 1.5 + 0.35, "la encía cubre 1,5 mm del cuello de cada diente (medido en la base)",
   f"{min(cub):.2f} a {max(cub):.2f} mm")
import manifold3d as mf  # noqa: E402
base = pt._solido(b["vertices"], b["caras"], "base")
solape = max((base ^ pt._solido(P[f]["V"], P[f]["F"], "")).volume() for f in P)
ok(solape < 0.05, "los dientes no se meten en la base: van en sus alvéolos", f"solape máx {solape:.4f} mm³")
ok(not any("encerado deja menos" in x for x in b["avisos"]), "sin el aviso de la sonrisa removible (la encía pasa la cáscara a propósito)")
dent = [m["al_reborde_mm"] for m in b["medido"].values()]
ok(b["aprueba"] and min(dent) >= 1.5, "con el plano a 14/11 mm debajo de cada diente entra el mínimo: aprueba",
   f"al reborde mín {min(dent):.2f} mm")
# festoneada: papila de 2 mm sobre la línea de 1,5 de la encía; en el medio de cada diente sigue 1,5
cbf = pt.CotasBase(espesor_mm=2.0, espesor_minimo_mm=1.5, alivio_mm=0.0, encia_cervical_mm=1.5, fuente=FU, papila_mm=2.0)
bf = pt.disenar_base(Vs, Fs, eje, bp, cbf, P, n, paso_mm=0.3)
cubf = [m["encia_sobre_el_cuello_mm"] for m in bf["medido"].values()]
papf = [(p["entre"], p["sube_mm"], p["contacto_mm"]) for p in bf["papilas"]]
esp = [min(2.0, p["contacto_mm"]) for p in bf["papilas"]]
ok(bf["estanca"] and bf["aprueba"] and min(cubf) > 1.5 - 0.35 and max(cubf) < 1.5 + 0.35 and len(papf) == len(P) - 1
   and all(abs(p[1] - e) < 0.35 for p, e in zip(papf, esp)),
   "base festoneada: estanca, aprueba, 1,5 en el medio de cada cuello y la papila sube 2 (o hasta el contacto) en cada tronera",
   f"medio {min(cubf):.2f} a {max(cubf):.2f} · {papf} · {bf['avisos']}")
solf = max((pt._solido(bf["vertices"], bf["caras"], "base") ^ pt._solido(P[f]["V"], P[f]["F"], "")).volume() for f in P)
ok(solf < 0.05 and abs(bf["volumen_mm3"] - b["volumen_mm3"]) > 5,
   "festoneada: los dientes siguen en sus alvéolos y la base cambió (la encía sube entre los dientes)",
   f"solape {solf:.4f} · volumen {b['volumen_mm3']:.0f} → {bf['volumen_mm3']:.0f} mm³")
# eminencias de 1 mm: cada raíz sobresale 1 de la cara del cuello a mitad de camino entre la línea de la encía y la cara de
# afuera de la base sobre la vertiente vestibular; los alvéolos siguen limpios y el paladar no cambia
cbe = pt.CotasBase(espesor_mm=2.0, espesor_minimo_mm=1.5, alivio_mm=0.0, encia_cervical_mm=1.5, fuente=FU, eminencia_mm=1.0)
be_ = pt.disenar_base(Vs, Fs, eje, bp, cbe, P, n, paso_mm=0.3)
emi = {f: m.get("eminencia_mm") for f, m in be_["medido"].items()}
ok(be_["estanca"] and be_["aprueba"] and all(e is not None and abs(e - 1.0) < 0.2 for e in emi.values()),
   "base con eminencias: estanca, aprueba, cada raíz sobresale 1 (a un paso de grilla)", f"{emi} · {be_['avisos']}")
sole = max((pt._solido(be_["vertices"], be_["caras"], "base") ^ pt._solido(P[f]["V"], P[f]["F"], "")).volume() for f in P)
ok(sole < 0.05 and be_["volumen_mm3"] > b["volumen_mm3"] + 5 and abs(be_["espesor"]["min_mm"] - b["espesor"]["min_mm"]) < 0.05,
   "eminencias: los alvéolos siguen limpios, la base crece y el espesor sobre el reborde no cambia",
   f"solape {sole:.4f} · {b['volumen_mm3']:.0f} → {be_['volumen_mm3']:.0f} mm³")
# depresiones de 0,5 entre las raíces, con las eminencias: cada tronera vestibular se hunde 0,5 sobre su línea (medido en
# la base terminada contra la cara de antes), debajo queda más que el mínimo, los alvéolos siguen limpios, la base pierde
# volumen contra la de sólo eminencias y las eminencias no cambian
cbd = pt.CotasBase(espesor_mm=2.0, espesor_minimo_mm=1.5, alivio_mm=0.0, encia_cervical_mm=1.5, fuente=FU, eminencia_mm=1.0,
                   depresion_mm=0.5)
bd = pt.disenar_base(Vs, Fs, eje, bp, cbd, P, n, paso_mm=0.3)
dep = bd["depresiones"]
ok(bd["estanca"] and bd["aprueba"] and len(dep) == len(P) - 1
   and all(d["hunde_mm"] is not None and abs(d["hunde_mm"] - 0.5) < 0.05 and d["base_debajo_mm"] >= 1.5 for d in dep.values()),
   "base con depresiones: estanca, aprueba, las 13 troneras se hunden 0,5 y debajo queda más que el mínimo",
   f"{ {k: (d['hunde_mm'], d['base_debajo_mm']) for k, d in dep.items()} } · {bd['avisos']}")
sold = max((pt._solido(bd["vertices"], bd["caras"], "base") ^ pt._solido(P[f]["V"], P[f]["F"], "")).volume() for f in P)
emd = {f: m.get("eminencia_mm") for f, m in bd["medido"].items()}
ok(sold < 0.05 and bd["volumen_mm3"] < be_["volumen_mm3"] - 1 and all(abs(emd[f] - emi[f]) < 0.02 for f in emi),
   "depresiones: los alvéolos limpios, la base pierde volumen y las eminencias quedan como estaban",
   f"solape {sold:.4f} · {be_['volumen_mm3']:.0f} → {bd['volumen_mm3']:.0f} mm³")
# contraprueba: una depresión de 2 mm deja debajo del fondo menos que el mínimo del material: lo dice y no aprueba
cbh = pt.CotasBase(espesor_mm=2.0, espesor_minimo_mm=1.5, alivio_mm=0.0, encia_cervical_mm=1.5, fuente=FU, eminencia_mm=1.0,
                   depresion_mm=2.0)
bh = pt.disenar_base(Vs, Fs, eje, bp, cbh, P, n, paso_mm=0.3)
poco = [k for k, d in bh["depresiones"].items() if d["base_debajo_mm"] < 1.5]
ok(not bh["aprueba"] and poco and any("menos que el mínimo del material" in x for x in bh["avisos"]),
   "contraprueba: con una depresión de 2 mm debajo queda menos que el mínimo: lo dice y no aprueba",
   f"{len(poco)} troneras · {min(d['base_debajo_mm'] for d in bh['depresiones'].values()):.2f} mm")
# contraprueba: con el plano 2 mm más bajo que lo que miden los dientes, alguno toca el reborde y no aprueba
rb = pt.montar(Vs, Fs, eje, "superior", pt.CotasMontaje(altura_anterior_mm=3.0, altura_posterior_mm=2.5,
                                                         adelante_anterior_mm=2.0, fuente=FU))
bb = pt.disenar_base(Vs, Fs, eje, borde_de(Vs, True), cb, rb["piezas"], np.array(rb["plano"]["normal"]), paso_mm=0.3)
ok(not bb["aprueba"] and any("del reborde" in a for a in bb["avisos"]),
   "con el plano a 3 mm de la cresta los dientes tocan el reborde: no aprueba y dice qué hacer",
   next((a[:80] for a in bb["avisos"] if "del reborde" in a), ""))
try:
    pt.CotasBase(espesor_mm=1.0, espesor_minimo_mm=1.5, alivio_mm=0, encia_cervical_mm=1, fuente=FU).verificar()
    ok(False, "base más fina que el mínimo: se niega")
except ValueError as e:
    ok(True, "base más fina que el mínimo: se niega", str(e)[:60])

# ══ 6b. EL POST-DAM: un cordón parabólico hundido en el paladar plano (z = 2), a lo ancho y atrás ══
import trimesh  # noqa: E402
from distancia import columnas  # noqa: E402
cpd = pt.CotasPostDam(profundidad_mm=1.0, ancho_mm=4.0, fuente=FU)
LINEA = np.c_[np.linspace(-16, 16, 9), np.full(9, -RECTO + 4), np.full(9, 2.0)]
Vd, Fd, info = pt.cordon_post_dam(Vs, Fs, eje, LINEA, cpd, encima_mm=0.5)
cordon = trimesh.Trimesh(Vd, Fd)
ok(cordon.is_watertight, "el cordón es un sólido cerrado", f"largo {info['largo_mm']} mm")
# el perfil: a la distancia s de la línea, el fondo está a 2 − p·(1 − (2s/a)²)
s_ = np.array([0.0, 0.5, 1.0, 1.5])
ip, zc = columnas(Vd, Fd, np.eye(3), np.c_[np.zeros(4), -RECTO + 4 + s_])
fondo = np.array([zc[ip == i].min() for i in range(4)])
esperado = 2 - 1.0 * (1 - (2 * s_ / 4.0) ** 2)
ok(np.abs(fondo - esperado).max() < 0.06, "el perfil es la parábola pedida (profundidad 1, ancho 4), a la grilla",
   f"fondo {np.round(fondo, 3)} contra {np.round(esperado, 3)}")
ip, zc = columnas(Vd, Fd, np.eye(3), np.array([[0, -RECTO + 4 + 2.3], [16.3, -RECTO + 4]]))
ok(len(ip) == 0, "afuera del ancho y pasada la punta no hay cordón")
ip, zc = columnas(Vd, Fd, np.eye(3), np.array([[15.5, -RECTO + 4]]))
ok(len(ip) and abs(2 - zc.min() - 0.25) < 0.06, "en la punta se afina (a 0,5 mm del extremo, un cuarto de la profundidad)",
   f"{2 - zc.min():.2f} mm")
for mal, que in ((pt.CotasPostDam(1.0, 4.0, "supuesto"), "sin fuente"),
                 (pt.CotasPostDam(5.0, 4.0, FU), "5 mm de profundidad")):
    try:
        pt.cordon_post_dam(Vs, Fs, eje, LINEA, mal, encima_mm=0.5)
        ok(False, f"post-dam {que}: se niega")
    except ValueError as e:
        ok(True, f"post-dam {que}: se niega", str(e)[:60])
for linea, que in ((LINEA[:1], "un solo punto"), (LINEA[4:6], "una línea de 4 mm"),
                   (LINEA + [0, -60, 0], "una línea fuera del escaneo")):
    try:
        pt.cordon_post_dam(Vs, Fs, eje, linea, cpd, encima_mm=0.5)
        ok(False, f"post-dam con {que}: se niega")
    except ValueError as e:
        ok(True, f"post-dam con {que}: se niega", str(e)[:60])
# en la base: lo que entra en el paladar, medido sobre la base terminada; contraprueba: sin post-dam no entra
bd = pt.disenar_base(Vs, Fs, eje, bp, cb, P, n, paso_mm=0.3, post_dam={"linea": LINEA, "cotas": cpd})
e_ = bd["post_dam"]["entra_mm"]
ok(bd["estanca"] and abs(e_["mediana"] - 1.0) < 0.1 and e_["min"] > 0.85,
   "con post-dam la base entra 1 mm en el paladar a lo largo de la línea (medido en la base) y sigue cerrada", str(e_))
ok(not any("post-dam" in x for x in bd["avisos"]), "y no avisa")
R0 = np.eye(3)
med = np.c_[np.linspace(-12, 12, 25), np.full(25, -RECTO + 4)]
ipb, zb = columnas(b["vertices"], b["caras"], R0, med)
piso = np.array([zb[ipb == i].min() for i in range(25)])
ok(np.abs(piso - 2.0).max() < 0.1, "contraprueba: sin post-dam la base apoya sobre el paladar (no entra)",
   f"piso {piso.min():.2f} a {piso.max():.2f} (paladar en 2)")

# ══ 6c. LAS ZONAS DE ALIVIO: un cuadrado de 8 mm en el paladar plano, separado 0,5 mm más ══
cal = pt.CotasAlivio(alivio_mm=0.5, rampa_mm=1.0, fuente=FU)
ZONA = np.array([[-4, 2, 2], [4, 2, 2], [4, 10, 2], [-4, 10, 2.0]])
Vh, Fh, ih = pt.hueco_alivio(Vs, Fs, eje, ZONA, cal, sobre_mm=0.0)
ok(trimesh.Trimesh(Vh, Fh).is_watertight and ih["area_mm2"] == 64.0, "el hueco es un sólido cerrado sobre los 64 mm²")
ip, zc = columnas(Vh, Fh, np.eye(3), np.array([[0, 6], [3.5, 6], [3.9, 6], [5, 6]]))
techo = np.array([zc[ip == i].max() if (ip == i).any() else np.nan for i in range(4)])
ok(abs(techo[0] - 2.5) < 0.06 and abs(techo[1] - 2.25) < 0.06 and techo[2] < 2.1 and np.isnan(techo[3]),
   "el techo: 0,5 adentro, la mitad a medio milímetro del borde (rampa de 1 mm), nada afuera", str(np.round(techo, 3)))
for mal, que in ((pt.CotasAlivio(0.5, 1.0, ""), "sin fuente"), (pt.CotasAlivio(4.0, 1.0, FU), "4 mm")):
    try:
        pt.hueco_alivio(Vs, Fs, eje, ZONA, mal, sobre_mm=0.0)
        ok(False, f"alivio {que}: se niega")
    except ValueError as e:
        ok(True, f"alivio {que}: se niega", str(e)[:60])
for zona, que in ((ZONA[:2], "dos puntos"), (ZONA[:3] * [1, 0, 1] + [0, 6, 0], "tres puntos en fila"),
                  (ZONA + [0, 80, 0], "fuera del escaneo")):
    try:
        pt.hueco_alivio(Vs, Fs, eje, zona, cal, sobre_mm=0.0)
        ok(False, f"alivio con {que}: se niega")
    except ValueError as e:
        ok(True, f"alivio con {que}: se niega", str(e)[:60])
ba_ = pt.disenar_base(Vs, Fs, eje, bp, cb, P, n, paso_mm=0.3, alivios=[{"contorno": ZONA, "cotas": cal}])
sa = ba_["alivios"][0]["separacion_mm"]
ok(ba_["estanca"] and abs(sa["mediana"] - 0.5) < 0.05 and sa["min"] > 0.4,
   "en la base, adentro de la zona el intradós queda a 0,5 mm del paladar (medido) y sigue cerrada", str(sa))
ok(not any("alivio" in x for x in ba_["avisos"]), "y no avisa")
ipb, zb = columnas(b["vertices"], b["caras"], np.eye(3), np.array([[0, 6]]))
ok(abs(zb.min() - 2.0) < 0.05, "contraprueba: sin la zona, el intradós apoya en el paladar", f"{zb.min():.3f}")

# ══ 7. LAS OPERACIONES: propuesta → montaje (queda como encerado) → base ══
import tempfile  # noqa: E402
import servidor  # noqa: E402
est = {"salida": tempfile.mkdtemp(), "mallas": {"sup": (Vs, Fs)}, "margenes": {}, "rutas": {}}
OP = servidor.OPERACIONES
pr = OP["protesis_propuesta"][0](est, {"malla": "sup", "arcada": "superior", "vestibular_mm": 6.0})
mc = OP["protesis_montaje"][0](est, {"malla": "sup", "arcada": "superior", "eje": pr["eje"],
                                     "cotas": {"altura_anterior_mm": 14, "altura_posterior_mm": 11, "adelante_anterior_mm": 2,
                                               "fuente": FU, "radio_compensacion_mm": "100"}})
ok(mc["esfera"]["radio_mm"] == 100 and max(abs(p_["punta_a_la_esfera_mm"]) for p_ in mc["piezas"]) < 1e-6,
   "montaje con la curva por la operación: las puntas sobre la esfera", str(np.round(mc["esfera"]["centro"], 1)))
ok(pr["aprueba"] and abs(pr["eje"][2] - 1) < 1e-3 and len(pr["borde"]) > 50, "propuesta: eje y borde", f"{len(pr['borde'])} puntos")
mo = OP["protesis_montaje"][0](est, {"malla": "sup", "arcada": "superior", "eje": pr["eje"],
                                     "cotas": {"altura_anterior_mm": 14, "altura_posterior_mm": 11,
                                               "adelante_anterior_mm": 2, "fuente": FU}})
ok(mo["aprueba"] and len(est["encerados"]["sup"]["piezas"]) == 14 and os.path.exists(os.path.join(est["salida"], mo["archivo"])),
   "montaje: 14 piezas en el encerado de la arcada, y su dibujo", mo["archivo"])
mal = OP["protesis_montaje"][0](est, {"malla": "sup", "arcada": "superior", "cotas": {"altura_anterior_mm": 14}})
ok(not mal["aprueba"] and "faltan datos" in mal["avisos"][0], "montaje sin todas las cotas: lo dice", mal["avisos"][0][:60])
ba = OP["protesis_base"][0](est, {"malla": "sup", "eje": pr["eje"], "borde": pr["borde"],
                                  "cotas": {"espesor_mm": 2, "espesor_minimo_mm": 1.5, "alivio_mm": 0,
                                            "encia_cervical_mm": 1.5, "fuente": FU},
                                  "post_dam": {"linea": LINEA.tolist(), "profundidad_mm": 1.0, "ancho_mm": 4.0, "fuente": FU},
                                  "alivios": [{"contorno": ZONA.tolist(), "alivio_mm": 0.5, "rampa_mm": 1.0, "fuente": FU}]})
ok(ba["alivios"] and abs(ba["alivios"][0]["separacion_mm"]["mediana"] - 0.5) < 0.05,
   "base con una zona de alivio por la operación: la mide", str(ba["alivios"]))
ok(ba["post_dam"] and abs(ba["post_dam"]["entra_mm"]["mediana"] - 1.0) < 0.1, "base con post-dam por la operación: lo mide",
   str(ba["post_dam"]))
sf = OP["protesis_base"][0](est, {"malla": "sup", "eje": pr["eje"], "borde": pr["borde"],
                                  "cotas": {"espesor_mm": 2, "espesor_minimo_mm": 1.5, "alivio_mm": 0,
                                            "encia_cervical_mm": 1.5, "fuente": FU},
                                  "post_dam": {"linea": LINEA.tolist(), "profundidad_mm": 1.0, "ancho_mm": 4.0}})
ok(not sf["aprueba"] and "post-dam" in sf["avisos"][0], "post-dam sin fuente por la operación: se niega", sf["avisos"][0][:60])
ok(ba["aprueba"] and ba["estanca"] and all(os.path.exists(os.path.join(est["salida"], x)) for x in ba["stl"].values()),
   "base: aprueba, estanca, y escribe base, dientes y entera", ", ".join(ba["stl"].values()))
import trimesh as _t  # noqa: E402
ent = _t.load(os.path.join(est["salida"], ba["stl"]["entera"]))
ok(ent.is_watertight and abs(ent.volume - (ba["volumen_mm3"] + sum(_t.Trimesh(q["V"], q["F"]).volume
                                                                   for q in est["encerados"]["sup"]["piezas"].values()))) < 1.0,
   "la entera es la base más los dientes (volúmenes)", f"{ent.volume:.0f} mm³")
sin = OP["protesis_base"][0]({**est, "encerados": {}}, {"malla": "sup", "eje": pr["eje"], "borde": pr["borde"], "cotas": {}})
ok(not sin["aprueba"] and "Montar" in sin["avisos"][0], "base sin dientes montados: lo dice", sin["avisos"][0][:60])

# ══ 9. LA INFERIOR CONTRA LA SUPERIOR YA MONTADA ══
# La herradura inferior girada 180° sobre y (no espejada) y subida 40 mm: su cresta a z = 32, enfrentada a la superior
# (cresta a 8, dientes hasta el plano a 22 adelante y 19 atrás). Con 10 mm de altura, el plano de la inferior queda a 22:
# los posteriores a ~3 mm de los de arriba. Con los de enfrente y contacto 0,05, cada posterior baja hasta quedar a
# 0,05 de ellos (medido aparte, con la distancia con signo de trimesh), nada metido; los anteriores, por el resalte de
# 2 mm de arriba, pueden no alcanzar y se dice. Contraprueba: sin ellos los posteriores quedan a ~3 mm.
import trimesh as _tm9  # noqa: E402
Vant = np.vstack([P[f]["V"] for f in sorted(P)])
_of = np.cumsum([0] + [len(P[f]["V"]) for f in sorted(P)])[:-1]
Fant = np.vstack([np.asarray(P[f]["F"]) + o for f, o in zip(sorted(P), _of)])
Vio = np.c_[-Vi[:, 0], Vi[:, 1], 40.0 - Vi[:, 2]]
Fio = Fi                                             # un giro conserva la orientación de las caras
ejei = pt.eje_del_reborde(Vio, Fio)
ok(ejei[2] < -0.99, "la inferior enfrentada: su eje oclusal apunta hacia abajo (a la superior)", str(np.round(ejei, 3)))
c9 = dict(altura_anterior_mm=10.0, altura_posterior_mm=10.0, adelante_anterior_mm=0.0, fuente=FU)
sin9 = pt.montar(Vio, Fio, ejei, "inferior", pt.CotasMontaje(**c9))
con9 = pt.montar(Vio, Fio, ejei, "inferior", pt.CotasMontaje(**c9, contacto_antagonista_mm=0.05), antagonista=(Vant, Fant))
mant = _tm9.Trimesh(Vant, Fant, process=False)
def sep9(r_, f, trimesh_=False):
    """Separación de la pieza a los de enfrente (negativa = metida): con trimesh (rayos, independiente pero lento) o con
    `distancia.con_signo` (exacta, validada contra trimesh en pruebas/distancia.py)."""
    from distancia import con_signo
    d_ = _tm9.proximity.signed_distance(mant, r_["piezas"][f]["V"]) if trimesh_ else con_signo(mant, r_["piezas"][f]["V"])
    return float(-np.max(d_))
post = [f for f in con9["piezas"] if f % 10 >= 4]
s_con = {f: sep9(con9, f, trimesh_=True) for f in post}
s_sin = {f: sep9(sin9, f) for f in post}
ok(all(abs(v - 0.05) < 0.01 for v in s_con.values()), "con los de enfrente: cada posterior queda a 0,05 de ellos (medido aparte)",
   f"{min(s_con.values()):.3f} a {max(s_con.values()):.3f} mm")
ok(all(con9["medido"][f]["antagonista"]["en_contacto"] for f in post), "y lo informa en contacto",
   str({f: con9["medido"][f]["antagonista"] for f in post[:2]}))
ok(min(s_sin.values()) > 1.5, "contraprueba: sin los de enfrente, los posteriores quedan lejos (en su plano)",
   f"{min(s_sin.values()):.2f} a {max(s_sin.values()):.2f} mm")
ant9 = [f for f in con9["piezas"] if f % 10 <= 3]
ok(all(sep9(con9, f) >= 0.04 for f in con9["piezas"]), "ningún diente se mete en los de enfrente",
   f"mín {min(sep9(con9, f) for f in con9['piezas']):.3f} mm")
sin_c = [f for f in ant9 if not con9["medido"][f]["antagonista"]["en_contacto"]]
ok(all(any(str(f) in x for x in con9["avisos"]) for f in sin_c), "los que no alcanzan (anteriores con resalte) se dicen",
   f"{sin_c} · {con9['avisos'][-1][:90] if con9['avisos'] else ''}")
sol9 = max(v["solape_mm3"] for v in con9["vecinas"])
ok(sol9 < 0.05, "corridos uno por uno, los vecinos no se pisan", f"solape máx {sol9:.4f} mm³")
Vmal = np.c_[-Vi[:, 0], Vi[:, 1], 26.0 - Vi[:, 2]]   # 14 mm más abajo: la inferior se mete en los de arriba
try:
    pt.montar(Vmal, Fio, pt.eje_del_reborde(Vmal, Fio), "inferior", pt.CotasMontaje(**c9, contacto_antagonista_mm=0.05),
              antagonista=(Vant, Fant))
    ok(False, "contraprueba: con las arcadas fuera de relación se niega")
except ValueError as e:
    ok("no están en relación" in str(e), "contraprueba: con las arcadas fuera de relación se niega", str(e)[:70])
try:
    pt.montar(Vio, Fio, ejei, "inferior", pt.CotasMontaje(**c9), antagonista=(Vant, Fant))
    ok(False, "los de enfrente sin la distancia de contacto se niegan")
except ValueError as e:
    ok(True, "los de enfrente sin la distancia de contacto se niegan", str(e)[:60])

print("TODO OK" if not fallos else f"{fallos} FALLAS")
