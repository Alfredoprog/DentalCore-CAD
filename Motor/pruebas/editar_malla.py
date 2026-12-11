"""Pruebas de editar_malla.py — ../.venv/bin/python pruebas/editar_malla.py

Contra formas de valor conocido: una esfera vista de frente (lo que se ve es la mitad de adelante), dos esferas
separadas (un clic toma una sola), una esfera con agujeros de diámetro conocido y el borde del escaneo abierto, una esfera con ruido en el casquete
(alisar) y una placa con una muesca en el borde (puente).
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from editar_malla import cerrar_agujeros, quedarse, seleccionar_componente, seleccionar_poligono  # noqa: E402
from reparar_malla import _lazos_de_borde  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def camara(desde, hacia, fov=45.0, aspecto=1.0, cerca=1.0, lejos=500.0):
    """Proyección × vista de una cámara de three.js mirando de `desde` a `hacia` (arriba +y), por filas."""
    desde, hacia = np.asarray(desde, float), np.asarray(hacia, float)
    z = desde - hacia
    z /= np.linalg.norm(z)
    x = np.cross([0, 1.0, 0], z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    vista = np.eye(4)
    vista[:3, :3] = np.vstack([x, y, z])
    vista[:3, 3] = -vista[:3, :3] @ desde
    f = 1 / np.tan(np.radians(fov) / 2)
    P = np.array([[f / aspecto, 0, 0, 0], [0, f, 0, 0],
                  [0, 0, (lejos + cerca) / (cerca - lejos), 2 * lejos * cerca / (cerca - lejos)], [0, 0, -1, 0]])
    return P @ vista


TODO = [[-1, -1], [1, -1], [1, 1], [-1, 1]]

# ══ 1. Lo que se ve de una esfera vista de frente es la mitad de adelante ══════════════════════════════════════════
esf = trimesh.creation.icosphere(subdivisions=5, radius=5.0)
V, F = np.asarray(esf.vertices), np.asarray(esf.faces)
M = camara([0, 0, 40], [0, 0, 0])
sel = seleccionar_poligono(V, F, TODO, M)
cz = V[F].mean(1)[:, 2]
ok(sel.any() and cz[sel].min() > -0.3, "con «sólo lo visible» no entra nada de la mitad de atrás",
   f"{sel.sum()} de {len(F)} caras · z mínima {cz[sel].min():.2f} mm")
# desde 40 mm la cámara no ve la esfera hasta el ecuador: ve el casquete hasta el horizonte (z = r²/d = 0,625 mm)
ok(abs(sel.mean() - 0.5 * (1 - 5 / 40)) < 0.03, "y la parte vista es el casquete hasta el horizonte de la cámara",
   f"{sel.mean():.3f} del área contra {0.5 * (1 - 5 / 40):.3f}")
todo = seleccionar_poligono(V, F, TODO, M, solo_visible=False)
ok(todo.all(), "contraprueba: sin «sólo lo visible», el mismo polígono se lleva la esfera entera", f"{todo.sum()} caras")
# un polígono chico al centro: sólo las caras cerca del polo de adelante
chico = [[-0.05, -0.05], [0.05, -0.05], [0.05, 0.05], [-0.05, 0.05]]
s2 = seleccionar_poligono(V, F, chico, M)
ok(s2.any() and cz[s2].min() > 4.5, "un polígono chico al centro toma sólo el polo de adelante", f"{s2.sum()} caras")
# la matriz como la manda three.js (por columnas, plana) da lo mismo
s3 = seleccionar_poligono(V, F, TODO, M.T.ravel())
ok((s3 == sel).all(), "la matriz por columnas (Matrix4.elements) selecciona lo mismo")

# tapado: una esfera chica detrás de una grande no entra aunque caiga en el polígono
atras = trimesh.creation.icosphere(subdivisions=4, radius=2.0)
atras.apply_translation([0, 0, -12])
dos = trimesh.util.concatenate([esf, atras])
V2, F2 = np.asarray(dos.vertices), np.asarray(dos.faces)
s4 = seleccionar_poligono(V2, F2, TODO, M)
de_atras = np.arange(len(F2)) >= len(F)
ok(s4[~de_atras].any() and not s4[de_atras].any(), "lo que está tapado por otra superficie no entra",
   f"{s4[de_atras].sum()} caras de la esfera de atrás")
lado = trimesh.creation.icosphere(subdivisions=4, radius=2.0)
lado.apply_translation([9, 0, -12])
dos_b = trimesh.util.concatenate([esf, lado])
s5 = seleccionar_poligono(np.asarray(dos_b.vertices), np.asarray(dos_b.faces), TODO, M)
ok(s5[len(F):].any(), "contraprueba: la misma esfera corrida al costado (no tapada) sí entra", f"{s5[len(F):].sum()} caras")

# ══ 2. Un clic toma un pedazo entero, y sólo ése ═══════════════════════════════════════════════════════════════════
sc = seleccionar_componente(V2, F2, [0, 0, -14.5])
ok((sc == de_atras).all(), "el clic cerca de la esfera de atrás toma exactamente sus caras", f"{sc.sum()} de {de_atras.sum()}")
Vq, Fq = quedarse(V2, F2, ~sc)
ok(len(Fq) == len(F) and len(Vq) == len(V), "borrarla deja la esfera grande sin vértices sueltos", f"{len(Vq)} vértices")
Vr, Fr = quedarse(V2, F2, sc)
ok(len(Fr) == de_atras.sum() and len(Fq) + len(Fr) == len(F2), "quedarse con ella y borrarla suman la malla entera")

# ══ 3. Cerrar agujeros: los chicos sí, el borde del escaneo nunca ══════════════════════════════════════════════════
c = V[F].mean(1)
borde = c[:, 2] < -3.0                                      # el "borde del escaneo": un casquete grande abierto
ag1 = np.linalg.norm(c - [5, 0, 0], axis=1) < 0.8         # dos agujeros de ~1,6 mm
ag2 = np.linalg.norm(c - [0, 5, 0], axis=1) < 0.8
ag3 = np.linalg.norm(c - [-5, 0, 0], axis=1) < 1.6        # uno de ~3,2 mm
Va, Fa = quedarse(V, F, ~(borde | ag1 | ag2 | ag3))
lazos = _lazos_de_borde(Fa, len(Va))
ok(len(lazos) == 4, "la esfera de prueba tiene cuatro lazos de borde", f"{len(lazos)}")
Vb, Fb, rep = cerrar_agujeros(Va, Fa, max_diametro_mm=2.5)
ok(len(rep["cerrados"]) == 2 and rep["lazos_despues"] == 2, "con 2,5 mm cierra los dos agujeros chicos y nada más",
   " · ".join(f"{x['diametro_mm']:.2f}" for x in rep["cerrados"]) + " mm")
ok(any("borde del escaneo" in x["motivo"] for x in rep["no_cerrados"]), "el borde del escaneo queda y dice por qué")
Vc, Fc, rep2 = cerrar_agujeros(Va, Fa, max_diametro_mm=100)
ok(len(rep2["cerrados"]) == 3 and rep2["lazos_despues"] == 1,
   "con un diámetro enorme cierra los tres agujeros pero NO el borde del escaneo", f"{rep2['lazos_despues']} lazo")
_, Fd, rep3 = cerrar_agujeros(Va, Fa, max_diametro_mm=1.0)
ok(len(rep3["cerrados"]) == 0 and len(Fd) == len(Fa), "contraprueba: con 1 mm no cierra ninguno (todos son más grandes)")
# el parche: área cerca de la del disco que falta (un casquete chico casi plano) y orientado como la malla
ar = rep["cerrados"][0]["area_parche_mm2"]
d = rep["cerrados"][0]["diametro_mm"]
ok(abs(ar - np.pi * (d / 2) ** 2) / (np.pi * (d / 2) ** 2) < 0.25, "el parche tiene el área del disco del agujero",
   f"{ar:.2f} mm² contra {np.pi * (d / 2) ** 2:.2f}")
mc = trimesh.Trimesh(Vc, Fc, process=False)
ok(mc.is_winding_consistent, "los parches quedan orientados como el resto de la malla")
cerrada = trimesh.Trimesh(*cerrar_agujeros(*quedarse(V, F, ~(ag1 | ag2)), max_diametro_mm=5)[:2], process=False)
ok(not cerrada.is_watertight, "con sólo dos agujeros, el más largo cuenta como borde del escaneo y queda abierto")
# por selección: marcar alrededor del agujero 1 cierra ése solo
cerca1 = np.linalg.norm(Va[Fa].mean(1) - [5, 0, 0], axis=1) < 1.5
_, _, rep4 = cerrar_agujeros(Va, Fa, mascara=cerca1)
ok(len(rep4["cerrados"]) == 1 and abs(rep4["cerrados"][0]["centro"][0] - 5) < 0.3,
   "con una selección alrededor de un agujero cierra ése y no los otros")
try:
    cerrar_agujeros(Va, Fa)
    ok(False, "sin selección ni diámetro se niega")
except ValueError as e:
    ok(True, "sin selección ni diámetro se niega", str(e))

# ══ 4. Pedazos chicos: los sueltos de menos de N caras, nunca el mayor ═════════════════════════════════════════════
from editar_malla import pedazos_chicos  # noqa: E402
pc = pedazos_chicos(V2, F2, 6000)
ok((pc == de_atras).all(), "con 6000 caras marca la esfera chica (5120) y no la grande", f"{pc.sum()} caras")
ok(not pedazos_chicos(V2, F2, 100).any(), "contraprueba: con 100 caras no marca nada")
ok(not pedazos_chicos(V2, F2, 10 ** 9)[~de_atras].any(), "y aunque el tamaño sea enorme, el pedazo mayor nunca entra")

# ══ 5. Alisar: Taubin sólo en lo marcado ═══════════════════════════════════════════════════════════════════════════
from editar_malla import alisar  # noqa: E402
esf = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
Vs, Fs = np.asarray(esf.vertices, float), np.asarray(esf.faces, np.int64)
gen = np.random.default_rng(3)
casq = Vs[:, 2] > 3.0
Vr = Vs.copy()
Vr[casq] *= (1 + gen.uniform(-0.02, 0.02, casq.sum()))[:, None]        # ±0,1 mm radial en el casquete
selc = Vr[Fs].mean(1)[:, 2] > 2.5
desvio = lambda X: float(np.sqrt(((np.linalg.norm(X[casq], axis=1) - 5.0) ** 2).mean()))
Va2, inf = alisar(Vr, Fs, selc, 20)
fuera = ~np.isin(np.arange(len(Vs)), Fs[selc].ravel())
ok(desvio(Va2) < desvio(Vr) / 3, "alisar baja el ruido del casquete a menos de un tercio",
   f"desvío radial {desvio(Vr):.4f} → {desvio(Va2):.4f} mm · {inf}")
ok(np.abs(Va2[fuera] - Vr[fuera]).max() == 0, "lo que no está marcado no se mueve ni un µm")
vol = lambda X: trimesh.Trimesh(X, Fs, process=False).volume
ok(abs(vol(Va2) - vol(Vr)) / vol(Vr) < 0.002, "Taubin no hunde la zona: el volumen queda igual",
   f"{vol(Vr):.3f} → {vol(Va2):.3f} mm³")
Vl, infl = alisar(Vs, Fs, selc, 20)
# los vértices se deslizan sobre la superficie (el laplaciano uniforme también los mueve en tangente, hasta
# {infl['movimiento_max_mm']} mm) pero la FORMA no cambia: lo que se mide es el desvío del radio
ok(desvio(Vl) < 0.005, "contraprueba: sobre la esfera limpia la forma no cambia (no deforma lo que ya está liso)",
   f"desvío radial {desvio(Vs):.4f} → {desvio(Vl):.4f} mm; los vértices se deslizan hasta {infl['movimiento_max_mm']} mm")
for args, que in (((Vr, Fs, np.zeros(len(Fs), bool), 5), "selección vacía"), ((Vr, Fs, selc, 0), "cero pasadas")):
    try:
        alisar(*args); ok(False, f"se niega con {que}")
    except ValueError as e:
        ok(True, f"se niega con {que}", str(e))

# ══ 6. Puente: dos clics sobre el mismo borde cierran el tramo más corto ═══════════════════════════════════════════
from editar_malla import puente  # noqa: E402


def placa(agujero=False):
    """Una placa de 20 × 20 con una muesca de 4 × 4 mordida en el borde de arriba (y, si se pide, un agujero adentro)."""
    xs = np.arange(-10, 10.01, 0.5); X, Y = np.meshgrid(xs, xs, indexing="ij"); n = len(xs)
    idx = np.arange(n * n).reshape(n, n); caras = []
    for a in range(n - 1):
        for b in range(n - 1):
            cx, cy = (xs[a] + xs[a + 1]) / 2, (xs[b] + xs[b + 1]) / 2
            if abs(cx) < 2 and cy > 6:
                continue
            if agujero and abs(cx + 5) < 1 and abs(cy + 5) < 1:
                continue
            caras += [[idx[a, b], idx[a + 1, b], idx[a + 1, b + 1]], [idx[a, b], idx[a + 1, b + 1], idx[a, b + 1]]]
    m = trimesh.Trimesh(np.c_[X.ravel(), Y.ravel(), np.zeros(n * n)], np.array(caras), process=True)
    return np.asarray(m.vertices), np.asarray(m.faces, np.int64)


Vp, Fp = placa()
Vp2, Fp2, rp = puente(Vp, Fp, [-2, 10.1, 0], [2, 9.9, 0.2])
mp = trimesh.Trimesh(Vp2, Fp2, process=False)
ok(abs(rp["area_parche_mm2"] - 16.0) < 1e-9 and abs(mp.area - 400.0) < 1e-9,
   "los clics en las esquinas de la muesca la cierran exacta: 16 mm², la placa vuelve a 400", str(rp))
per = sum(np.linalg.norm(Vp2[lz] - Vp2[np.roll(lz, -1)], axis=1).sum() for lz in _lazos_de_borde(Fp2, len(Vp2)))
ok(abs(per - 80.0) < 1e-9 and rp["lazos_despues"] == 1, "el resto del borde sigue abierto: el cuadrado de 80 mm",
   f"{per:.3f} mm")
ok(mp.is_winding_consistent, "el parche va orientado como la placa")
# CON UNA CURVA DIBUJADA: el borde nuevo es un arco de radio 4 entre las esquinas de la muesca (cuerda 4, 60°), que se mete
# en ella. El parche es la muesca menos el segmento entre la cuerda y el arco (exacto para la poligonal de k tramos), y el
# borde de la placa lleva el arco en vez de la cuerda. Contraprueba: la misma muesca sin curva da los 16 de arriba.
R, k = 4.0, 8
th = 2 * np.arcsin(2 / R)
cy = 10 + np.sqrt(R ** 2 - 4)
ang = -np.pi / 2 - th / 2 + th * np.arange(1, k) / k
arco = np.c_[R * np.cos(ang), cy + R * np.sin(ang), np.zeros(k - 1)]
segmento = k * R ** 2 / 2 * np.sin(th / k) - R ** 2 / 2 * np.sin(th)
largo_arco = k * 2 * R * np.sin(th / (2 * k))
Vc, Fc, rc = puente(Vp, Fp, [-2, 10.1, 0], [2, 9.9, 0.2], curva=arco)
mc = trimesh.Trimesh(Vc, Fc, process=False)
perc = sum(np.linalg.norm(Vc[lz] - Vc[np.roll(lz, -1)], axis=1).sum() for lz in _lazos_de_borde(Fc, len(Vc)))
ok(abs(rc["area_parche_mm2"] - (16 - segmento)) < 1e-4 and abs(mc.area - (400 - segmento)) < 1e-9,
   "con un arco dibujado el parche es la muesca menos el segmento", f"{rc['area_parche_mm2']} mm² ({16 - segmento:.4f})")
ok(abs(perc - (76 + largo_arco)) < 1e-9 and rc["lazos_despues"] == 1 and mc.is_winding_consistent,
   "el borde nuevo es el arco (76 + su largo), sigue siendo un solo lazo y orientado", f"{perc:.4f} mm ({76 + largo_arco:.4f})")
try:
    puente(Vp, Fp, [-2, 10.1, 0], [2, 9.9, 0.2], curva=[[0.0, 6.0, 0.0]])
    ok(False, "se niega con un punto de la curva sobre el borde")
except ValueError as e:
    ok(True, "se niega con un punto de la curva sobre el borde", str(e))
Vq, Fq = placa(True)
for pa, pb, que in (([-2, 10, 0], [-4, -4, 0], "dos clics en bordes distintos"), ([-2, 10, 0], [0, 0, 0], "un clic lejos del borde")):
    try:
        puente(Vq, Fq, pa, pb); ok(False, f"se niega con {que}")
    except ValueError as e:
        ok(True, f"se niega con {que}", str(e))

print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
