"""Prueba de `distancia.mas_cercano` (el punto más cercano de una malla).

1 · Analítica: un cubo de lado 10 (la distancia a sus caras, aristas y vértices se sabe de memoria) y una esfera fina
    (la distancia a la superficie poliédrica, contra la de trimesh).
2 · Contra trimesh, punto por punto, en un escaneo real y en una malla con triángulos largos (un parche de 4 mm): la
    misma distancia (exacta, no aproximada) y el punto sobre el triángulo devuelto.
3 · Contraprueba de la cota: con la cota desactivada (sin pedir más vecinos) el error aparece en la malla con triángulos
    largos; es la cota la que la hace exacta.
4 · Tiempo: mucho más rápida que trimesh en el escaneo real.
5 · Las columnas (cruces de la vertical por cada punto en planta): un cubo girado, y contra los rayos de trimesh en el
    escaneo real.
6 · Con el núcleo Rust compilado: a ~2 mm del escaneo (la banda de un separador), la misma distancia que el camino en
    Python, el triángulo que la da, más rápido, y `hasta`.
7 · La distancia con signo (`con_signo`): un cubo de memoria, una esfera y una caja girada contra trimesh (mismo signo
    a 1 µm de los vértices), y con una malla abierta, la de trimesh."""
import os
import sys
import time

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import distancia as ds  # noqa: E402

FALLAS = 0


def ok(c, que, detalle=""):
    global FALLAS
    print(("OK    " if c else "FALLA ") + que + (f"  → {detalle}" if detalle else ""))
    if not c:
        FALLAS += 1


def tm_cp(malla, P, tanda=2000):
    """trimesh por tandas: de una sola vez, 20 000 puntos sobre el escaneo le piden 9 GB (la versión nueva, 0,6)."""
    partes = [trimesh.proximity.closest_point(malla, P[i:i + tanda]) for i in range(0, len(P), tanda)]
    return tuple(np.concatenate([x[k] for x in partes]) for k in range(3))


# ══ 1. ANALÍTICA ══
cubo = trimesh.creation.box((10, 10, 10))
P = np.array([[0, 0, 8.0],          # sobre la cara de arriba: 3
              [8, 8, 0.0],          # frente a una arista: √(3² + 3²)
              [8, 8, 8.0],          # frente a un vértice: √27
              [0, 0, 0.0],          # adentro, en el centro: 5
              [5, 0, 0.0]])         # sobre la cara: 0
q, d, t = ds.mas_cercano(cubo, P)
esperado = np.array([3, np.sqrt(18), np.sqrt(27), 5, 0])
ok(np.abs(d - esperado).max() < 1e-12, "cubo de 10: cara 3, arista √18, vértice √27, centro 5, sobre la cara 0",
   str(np.round(d, 6)))
ok(np.allclose(q[0], [0, 0, 5]) and np.allclose(q[2], [5, 5, 5]), "y el punto: (0,0,5) y la esquina (5,5,5)")
ok(np.allclose(np.linalg.norm(q - P, axis=1), d), "la distancia es la del punto devuelto")
ok(all(abs(cubo.face_normals[t[i]] @ np.array([0, 0, 1.0]) - 1) < 1e-12 for i in (0,)), "el triángulo del primero es de la cara de arriba")

esf = trimesh.creation.icosphere(5, 7.0)
rng = np.random.default_rng(3)
Pe = rng.normal(size=(5000, 3)) * 6
_, de, _ = ds.mas_cercano(esf, Pe)
_, dt, _ = tm_cp(esf, Pe)
ok(np.abs(de - dt).max() < 1e-9, "esfera de 20 000 caras, 5 000 puntos adentro y afuera: igual que trimesh",
   f"máx {np.abs(de - dt).max():.1e} mm")

# ══ 2. CONTRA TRIMESH EN MALLAS REALES ══
ESC = os.path.expanduser("~/Desktop/datasets/figshare_cbct_ios/casos/001/001_ios/001_UpperJawScan.stl")
if not os.path.exists(ESC):
    import glob
    ESC = sorted(glob.glob(os.path.expanduser("~/Desktop/datasets/figshare_cbct_ios/casos/*/*_ios/*UpperJawScan.stl")))[0]
m = trimesh.load(ESC)
ok(len(m.faces) > 100000, f"escaneo real: {os.path.basename(os.path.dirname(ESC))}/{os.path.basename(ESC)}", f"{len(m.faces)} caras")
lo, hi = m.bounds
Pr = lo + rng.random((20000, 3)) * (hi - lo)
Pr[:10000] = m.vertices[rng.choice(len(m.vertices), 10000)] + rng.normal(size=(10000, 3)) * 0.3   # la mitad cerca
t0 = time.time()
qd, dd, td = ds.mas_cercano(m, Pr)
t_ds = time.time() - t0
t0 = time.time()
qt, dt, tt = tm_cp(m, Pr)
t_tm = time.time() - t0
ok(np.abs(dd - dt).max() < 1e-6, "escaneo real, 20 000 puntos: la misma distancia que trimesh (a 1e-6 mm: el redondeo en triángulos casi degenerados)", f"máx {np.abs(dd - dt).max():.1e} mm")
Qt = ds.punto_en_triangulo(Pr, *(m.vertices[m.faces[td, k]] for k in range(3)))
ok(np.abs(np.linalg.norm(Qt - Pr, axis=1) - dd).max() < 1e-9, "el triángulo devuelto es el que da esa distancia")
ok(t_ds * 5 < t_tm, "más de 5 veces más rápida que trimesh", f"{t_ds:.2f} s contra {t_tm:.2f} s")

# triángulos largos: el mismo escaneo con un parche de un solo par de triángulos de 6 mm metido en el medio
V = np.asarray(m.vertices)
c = V.mean(axis=0)
Vp = np.vstack([V, c + [[-3, -3, 2], [3, -3, 2], [3, 3, 2], [-3, 3, 2]]])
n = len(V)
Fp = np.vstack([m.faces, [[n, n + 1, n + 2], [n, n + 2, n + 3]]])
mp = trimesh.Trimesh(Vp, Fp, process=False)
Pl = c + rng.normal(size=(3000, 3)) * [3, 3, 1.5] + [0, 0, 2]
_, dl, _ = ds.mas_cercano(mp, Pl)
_, dlt, _ = tm_cp(mp, Pl)
ok(np.abs(dl - dlt).max() < 1e-9, "con un parche de triángulos de 6 mm: igual que trimesh", f"máx {np.abs(dl - dlt).max():.1e} mm")

# ══ 3. CONTRAPRUEBA: sin la cota (sólo los 16 primeros baricentros, en un solo árbol) no es exacta ══
from scipy.spatial import cKDTree  # noqa: E402
T = Vp[Fp]
arbol = cKDTree(T.mean(axis=1))
_, ik = arbol.query(Pl, k=16)
Q = ds.punto_en_triangulo(np.repeat(Pl, 16, axis=0), *(T[ik.ravel(), k] for k in range(3)))
d16 = np.linalg.norm(np.repeat(Pl, 16, axis=0) - Q, axis=1).reshape(-1, 16).min(axis=1)
ok((d16 - dlt).max() > 0.1, "contraprueba: sin la cota, los 16 baricentros más cercanos se equivocan cerca del parche",
   f"error máx {(d16 - dlt).max():.2f} mm")

# `hasta`: los que están a menos, exactos; los demás, más que `hasta` (nunca menos)
_, dh, _ = ds.mas_cercano(m, Pr, hasta=0.5)
cerca_ = dt < 0.5
ok(np.abs(dh[cerca_] - dt[cerca_]).max() < 1e-6 and (dh[~cerca_] >= 0.5 - 1e-9).all(),
   "con hasta = 0,5 mm: exacta adentro, y afuera nunca menos que 0,5", f"{cerca_.sum()} adentro de {len(Pr)}")

# ══ 5. LAS COLUMNAS: lo mismo que rayos a lo largo del eje ══
# analítica: un cubo de lado 10 girado: cada vertical por adentro de su planta lo cruza dos veces, arriba y abajo
from scipy.spatial.transform import Rotation  # noqa: E402
Rg = Rotation.from_euler("xyz", [20, -35, 10], degrees=True).as_matrix()
cubo_g = trimesh.Trimesh(cubo.vertices @ Rg.T, cubo.faces)            # el cubo girado en el mundo
ipc, zc = ds.columnas(cubo_g.vertices, cubo_g.faces, Rg.T, np.array([[1, 2], [2, -3], [6, 0]]))  # local = mundo @ Rg
ok(sorted(zip(ipc.tolist(), np.round(zc, 9).tolist())) == [(0, -5.0), (0, 5.0), (1, -5.0), (1, 5.0)],
   "cubo de 10 girado, en su marco: dos cruces (z = ±5) adentro de la planta, ninguno afuera", str(len(ipc)))
# contra trimesh en el escaneo real, una grilla de 0,3 mm girada en planta. El eje es el vertical del mundo: con un eje
# inclinado, los rayos de trimesh piden 9 GB y 79 s para 15 000 columnas (la caja de cada rayo es enorme) y la prueba
# no entra en la máquina; la inclinación ya la prueba el cubo girado
Rr = Rotation.from_euler("xyz", [0, 0, 30], degrees=True).as_matrix()
Lr = np.asarray(m.vertices) @ Rr.T
xs = np.arange(Lr[:, 0].min(), Lr[:, 0].max(), 0.3)
ys = np.arange(Lr[:, 1].min(), Lr[:, 1].max(), 0.3)
X, Y = np.meshgrid(xs, ys, indexing="ij")
G = np.c_[X.ravel(), Y.ravel()]
# los tiempos, el mejor de tres para cada uno: la suite corre diez pruebas a la vez y una sola medida sale ruidosa
t_c = np.inf
for _ in range(3):
    t0 = time.time()
    zc = ds.lo_mas_alto(m.vertices, m.faces, Rr, G)
    t_c = min(t_c, time.time() - t0)
o = np.c_[G, np.full(len(G), Lr[:, 2].max() + 5)] @ Rr
dir_ = np.repeat((np.array([0, 0, -1.0]) @ Rr)[None], len(o), 0)
t_r = np.inf
for _ in range(3):
    t0 = time.time()
    pts, rayo, _ = m.ray.intersects_location(o, dir_, multiple_hits=True)
    t_r = min(t_r, time.time() - t0)
zr = np.full(len(G), -np.inf)
np.maximum.at(zr, rayo, pts @ Rr.T[:, 2])
ambos = np.isfinite(zc) & np.isfinite(zr)
dif = np.isfinite(zc) != np.isfinite(zr)
ok(np.abs(zc[ambos] - zr[ambos]).max() < 1e-6 and dif.sum() <= 1e-4 * len(G),
   f"escaneo real, grilla de 0,3 mm ({len(G)} columnas): la misma altura que los rayos",
   f"máx {np.abs(zc[ambos] - zr[ambos]).max():.1e} mm, {dif.sum()} columnas que uno toca y el otro no")
ok(t_c * 2 < t_r, "más de 2 veces más rápido que los rayos verticales (con el eje inclinado, 400 veces)", f"{t_c:.2f} s contra {t_r:.2f} s")

# una clase de pocos triángulos grandes: una media esfera fina tapada por un abanico (la tapa del corte de una corona).
# Los puntos SOBRE la tapa están a 0; antes, con el tope del baricentro más cercano (que es uno chico del borde), los
# triángulos de la tapa —baricentro lejos— no se miraban y daba hasta el radio
esf = trimesh.creation.icosphere(subdivisions=5, radius=5.0)
arriba = esf.vertices[:, 2] >= -1e-9
borde = esf.vertices[np.abs(esf.vertices[:, 2]) < 1e-9]
import manifold3d as mf  # noqa: E402
medio = mf.Manifold(mf.Mesh(vert_properties=np.asarray(esf.vertices, np.float32), tri_verts=np.asarray(esf.faces, np.uint32)))
mm_ = medio.trim_by_plane([0.0, 0.0, 1.0], 0.0).to_mesh()
tapa = trimesh.Trimesh(np.asarray(mm_.vert_properties)[:, :3].astype(float), np.asarray(mm_.tri_verts), process=True)
rng_ = np.random.default_rng(3)
ang, rad = rng_.uniform(0, 2 * np.pi, 400), 4.5 * np.sqrt(rng_.uniform(0, 1, 400))
sobre = np.c_[rad * np.cos(ang), rad * np.sin(ang), np.zeros(400)]
_, dt_, _ = ds.mas_cercano(tapa, sobre)
_, dref, _ = trimesh.proximity.closest_point(tapa, sobre)
ok(np.abs(dt_ - dref).max() < 1e-9 and dt_.max() < 1e-6,
   "puntos sobre la tapa de un corte (pocos triángulos grandes): a 0, igual que trimesh",
   f"máx {dt_.max():.2e} (trimesh {dref.max():.2e}) · {len(tapa.faces)} triángulos")

# entrada como (V, F) y vacía
_, d2, _ = ds.mas_cercano((cubo.vertices, cubo.faces), P)
ok(np.allclose(d2, d), "acepta (V, F) además de un Trimesh")
ok(len(ds.mas_cercano(cubo, np.zeros((0, 3)))[1]) == 0, "sin puntos: devuelve vacío")

# ══ 6 · El núcleo Rust (árbol de cajas, `Geometria/src/ffi.rs`) contra el camino en Python, lejos de la malla ══
if ds._nativo() is None:
    print("--    sin el núcleo Rust compilado (cd Geometria && cargo build --release --lib): sólo el camino en Python")
else:
    rng6 = np.random.default_rng(6)
    i6 = rng6.choice(len(m.vertices), 60000)
    P6 = m.vertices[i6] + m.vertex_normals[i6] * rng6.uniform(1.5, 2.5, len(i6))[:, None]   # la banda de un separador
    tiempos, res6 = {}, {}
    for modo in ("rust", "python"):
        if modo == "python":
            os.environ["DC_SIN_NATIVO"] = "1"
        mm6 = trimesh.Trimesh(m.vertices, m.faces, process=False)
        t0 = time.perf_counter()
        res6[modo] = ds.mas_cercano(mm6, P6)
        tiempos[modo] = time.perf_counter() - t0
    os.environ.pop("DC_SIN_NATIVO", None)
    dd = np.abs(res6["rust"][1] - res6["python"][1])
    ok(float(dd.max()) < 1e-9, "a ~2 mm del escaneo: la misma distancia que el camino en Python (exacta)", f"máx {float(dd.max()):.1e} mm")
    Tq = m.vertices[m.faces[res6["rust"][2]]]
    dq = np.abs(np.linalg.norm(ds.punto_en_triangulo(P6, Tq[:, 0], Tq[:, 1], Tq[:, 2]) - P6, axis=1) - res6["rust"][1])
    ok(float(dq.max()) < 1e-9, "y el triángulo devuelto es el que da esa distancia", f"máx {float(dq.max()):.1e}")
    ok(tiempos["rust"] * 3 < tiempos["python"], "más de 3 veces más rápido que el camino en Python",
       f"{tiempos['rust']:.2f} s contra {tiempos['python']:.2f} s")
    q7, d7, _ = ds.mas_cercano(m, P6[:2000], hasta=1.8)
    ok(bool(np.all(np.isinf(d7) | (d7 <= 1.8))) and np.isinf(d7).any() and np.isfinite(d7).any(),
       "con hasta = 1,8: los de más lejos salen a distancia infinita", f"{int(np.isfinite(d7).sum())} adentro de 2000")

# ══ 7 · La distancia con signo (positiva adentro), contra la de trimesh ══
cubo7 = trimesh.creation.box((10, 10, 10))
d7c = ds.con_signo(cubo7, [[0, 0, 0], [0, 0, 4], [0, 0, 6], [6, 6, 6], [5, 5, 5], [4.999, 4.999, 4.999]])
ok(np.allclose(d7c, [5, 1, -1, -np.sqrt(3), 0, 0.001]), "cubo de 10: centro 5, a 1 de la cara ±1, esquina −√3, sobre ella 0, al lado del vértice +0,001",
   f"{np.round(d7c, 6)}")
for nombre7, m7 in [("esfera de 20 480 caras", trimesh.creation.icosphere(subdivisions=5, radius=5.0)),
                    ("caja girada", trimesh.creation.box((10, 6, 4)).apply_transform(
                        trimesh.transformations.random_rotation_matrix(np.random.default_rng(1).random(3))))]:
    r7 = np.random.default_rng(7)
    P7 = r7.uniform(m7.bounds[0] - 1, m7.bounds[1] + 1, (5000, 3))
    P7 = np.r_[P7, m7.vertices[:300] + 1e-3 * m7.vertex_normals[:300], m7.vertices[:300] - 1e-3 * m7.vertex_normals[:300]]
    a7, b7 = ds.con_signo(m7, P7), trimesh.proximity.signed_distance(m7, P7)
    ok(float(np.abs(a7 - b7).max()) < 1e-6 and not np.any((np.sign(a7) != np.sign(b7)) & (np.abs(b7) > 1e-9)),
       f"{nombre7}: la misma que trimesh, con el mismo signo (también a 1 µm de los vértices, adentro y afuera)",
       f"máx {float(np.abs(a7 - b7).max()):.1e}")
abierta = trimesh.Trimesh(m.vertices, m.faces, process=False)
ok(not abierta.is_watertight and np.allclose(ds.con_signo(abierta, m.vertices[:50] + 0.5),
                                              trimesh.proximity.signed_distance(abierta, m.vertices[:50] + 0.5)),
   "con una malla abierta (el escaneo) usa la de trimesh")

print("TODO OK" if FALLAS == 0 else f"{FALLAS} FALLAS")
sys.exit(1 if FALLAS else 0)
