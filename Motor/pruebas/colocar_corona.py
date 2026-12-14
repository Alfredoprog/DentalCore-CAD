"""Pruebas de Motor/colocar_corona.py — python3 pruebas/colocar_corona.py

LA PRUEBA QUE MANDA ACÁ es que la corona NO quede invertida. El plano de una curva cerrada
tiene dos normales, y con la equivocada la corona queda con el oclusal hacia la raíz. Se ve
como un diente perfectamente normal, del lado que no es — la misma clase de error que el STL
espejado o el registro reflejado, y ninguna de las dos se detecta mirando.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from colocar_corona import (cargar, colocar, oclusal_desde_antagonista, oclusal_desde_preparacion,  # noqa: E402
                            piezas_disponibles, plano_del_margen)

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def margen_para(V0, escala=1.0, centro=(0, 0, 0), n=180):
    """Un margen del tamaño del cuello de esa corona, en un plano horizontal."""
    z = V0[:, 2]
    cuello = z <= z.min() + 0.20 * (z.max() - z.min())
    r = float(np.hypot(V0[cuello, 0], V0[cuello, 1]).mean()) * escala
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([r * np.cos(t), r * np.sin(t), np.zeros(n)]) + np.asarray(centro)


hay = piezas_disponibles()
ok(hay == [*range(11, 19), *range(21, 29), *range(31, 39), *range(41, 49)],
   "la biblioteca declara sus 32 piezas (las dos arcadas completas, con los terceros molares)", f"{hay[0]}–{hay[-1]}")

V0, F0 = cargar(16)
M = margen_para(V0)

# ══ 1. QUE NO QUEDE INVERTIDA ═════════════════════════════════════════════════════════════
# El oclusal de la biblioteca es +Z (verificado el 27/08 por render de las 14). Colocada con
# la oclusal hacia +Z global, la parte de la corona que estaba arriba tiene que seguir arriba.
arriba = V0[:, 2] > V0[:, 2].mean()
r = colocar(16, M, direccion_oclusal=[0, 0, 1])
ok(r.vertices[arriba, 2].mean() > r.vertices[~arriba, 2].mean(),
   "colocada con la oclusal hacia +Z, el oclusal de la corona queda arriba",
   f"oclusal a z={r.vertices[arriba,2].mean():.2f} · cervical a "
   f"{r.vertices[~arriba,2].mean():.2f}")

r_inv = colocar(16, M, direccion_oclusal=[0, 0, -1])
ok(r_inv.vertices[arriba, 2].mean() < r_inv.vertices[~arriba, 2].mean(),
   "y con la oclusal hacia −Z queda al revés: la dirección MANDA, no se ignora",
   f"oclusal a z={r_inv.vertices[arriba,2].mean():.2f} · cervical a "
   f"{r_inv.vertices[~arriba,2].mean():.2f}")

# ══ 2. LA DEDUCE DEL ANTAGONISTA ══════════════════════════════════════════════════════════
# Es el único dato que resuelve el signo sin ambigüedad: el diente de enfrente está, por
# definición, del lado por donde se muerde.
ant_arriba = np.random.default_rng(0).normal(0, 1, (200, 3)) + np.array([0, 0, 12.0])
ant_abajo = np.random.default_rng(0).normal(0, 1, (200, 3)) + np.array([0, 0, -12.0])
ok(float(oclusal_desde_antagonista(M, ant_arriba) @ [0, 0, 1]) > 0.9,
   "deduce la oclusal del antagonista: si está arriba, la oclusal apunta arriba")
ok(float(oclusal_desde_antagonista(M, ant_abajo) @ [0, 0, 1]) < -0.9,
   "y si está abajo, apunta abajo")
# Regresión del banco (25/10): un incisivo superior. Los incisivos de enfrente están del lado oclusal (+Z) pero el
# resto de la arcada antagonista queda detrás y hacia apical, y arrastraba el centroide: la corona salía invertida.
g = np.random.default_rng(1)
enfrente = g.normal(0, 0.8, (150, 3)) + np.array([0, -2.0, 9.0])
resto_arcada = g.normal(0, 4.0, (3000, 3)) + np.array([0, -25.0, -4.0])
inc = np.vstack([enfrente, resto_arcada])
ok(float(inc.mean(0)[2] - M.mean(0)[2]) < 0, "  (la prueba ejercita el caso: el centroide de la arcada queda del lado apical)")
ok(float(oclusal_desde_antagonista(M, inc) @ [0, 0, 1]) > 0.9,
   "incisivo: decide el antagonista de ENFRENTE, no el centroide de la arcada entera")
# Desde el muñón: un tronco de cono sobre el margen (+Z) y encía alrededor, por fuera de la huella. Contraprueba: el
# mismo muñón dado vuelta da −Z.
tt = np.linspace(0, 2 * np.pi, 400)
hh = np.linspace(0.3, 5.0, 30)
T, H = np.meshgrid(tt, hh)
rad_m = float(plano_del_margen(M)[2])
munon_pts = np.c_[((rad_m - 0.2 * H) * np.cos(T)).ravel(), ((rad_m - 0.2 * H) * np.sin(T)).ravel(), H.ravel()]
encia = np.c_[g.uniform(-15, 15, (4000, 2)), g.normal(-1.0, 0.5, 4000)]
encia = encia[np.hypot(encia[:, 0], encia[:, 1]) > rad_m + 0.5]
arc = np.vstack([munon_pts, encia]) + np.r_[M.mean(0)[:2], 0]
ok(float(oclusal_desde_preparacion(M, arc) @ [0, 0, 1]) > 0.9, "desde el muñón: la oclusal es hacia donde está el muñón")
arc_inv = arc.copy(); arc_inv[:, 2] *= -1
ok(float(oclusal_desde_preparacion(np.c_[M[:, :2], -M[:, 2]], arc_inv) @ [0, 0, 1]) < -0.9,
   "contraprueba: el muñón dado vuelta da la oclusal al revés")

# ══ 3. EL CUELLO QUEDA SOBRE EL MARGEN ════════════════════════════════════════════════════
ok(abs(r.vertices[:, 2].min()) < 0.05,
   "el punto más cervical queda sobre el plano del margen, no flotando ni hundido",
   f"z mínimo {r.vertices[:,2].min():+.3f} mm")

c_m, _, r_m = plano_del_margen(M)
ok(np.linalg.norm(r.vertices[:, :2].mean(0) - c_m[:2]) < 1.0,
   "y centrada sobre el margen", f"a {np.linalg.norm(r.vertices[:,:2].mean(0)-c_m[:2]):.2f} mm")

# ══ 4. LA ESCALA SIGUE AL MARGEN ══════════════════════════════════════════════════════════
r_gr = colocar(16, margen_para(V0, escala=1.30), direccion_oclusal=[0, 0, 1])
ok(abs(r_gr.escala / r.escala - 1.30) < 0.05,
   "un margen 30% más grande escala la corona 30%",
   f"×{r.escala:.3f} → ×{r_gr.escala:.3f}")

caja0 = V0.max(0) - V0.min(0)
caja1 = r_gr.vertices.max(0) - r_gr.vertices.min(0)
ok(abs(caja1.max() / caja0.max() / r_gr.escala - 1.0) < 0.05,
   "y escala en los TRES ejes: no la achata",
   f"caja ×{caja1.max()/caja0.max():.3f} contra escala ×{r_gr.escala:.3f}")

# ══ 5. EL GIRO ════════════════════════════════════════════════════════════════════════════
ok(r.procedencia["giro_declarado"] is False and r.procedencia["aviso"],
   "sin declarar vestibular, AVISA que la corona puede quedar girada",
   "una corona rotada pone las cúspides donde no van")

r_v = colocar(16, M, direccion_oclusal=[0, 0, 1], vestibular=[1, 0, 0])
ok(r_v.procedencia["giro_declarado"] is True and not r_v.procedencia["aviso"],
   "y con vestibular declarado, no avisa")

# ══ 6. SE NIEGA EN VEZ DE INVENTAR ════════════════════════════════════════════════════════
try:
    cargar(19)
    ok(False, "una pieza que no está tendría que rechazarse")
except FileNotFoundError as e:
    ok("NO se sustituye" in str(e),
       "una pieza que no está en la biblioteca se rechaza en vez de sustituirse",
       "un molar en el sitio de un premolar se ve como un diente")

try:
    colocar(16, margen_para(V0, escala=3.0), direccion_oclusal=[0, 0, 1])
    ok(False, "un margen tres veces más grande tendría que rechazarse")
except ValueError as e:
    ok("es otra pieza" in str(e),
       "y un margen desproporcionado también: escalar ×3 no es ajustar",
       str(e)[:52] + "…")

try:
    colocar(16, M, direccion_oclusal=[0, 0, 0])
    ok(False, "el vector nulo tendría que rechazarse")
except ValueError as e:
    ok("vector nulo" in str(e), "un vector oclusal nulo se rechaza")

try:
    colocar(16, M, direccion_oclusal=[0, 0, 1], vestibular=[0, 0, 1])
    ok(False, "un vestibular paralelo al eje tendría que rechazarse")
except ValueError as e:
    ok("no fija el giro" in str(e),
       "y un vestibular paralelo al eje también: no fija nada")

# ══ 7. LAS 32 SE COLOCAN ══════════════════════════════════════════════════════════════════
malas = []
for fdi in hay:
    Vx, _ = cargar(fdi)
    try:
        rx = colocar(fdi, margen_para(Vx), direccion_oclusal=[0, 0, 1])
        az = Vx[:, 2] > Vx[:, 2].mean()
        if rx.vertices[az, 2].mean() <= rx.vertices[~az, 2].mean():
            malas.append(fdi)
    except Exception:
        malas.append(fdi)
ok(not malas, f"las {len(hay)} piezas se colocan sin invertirse",
   "todas con el oclusal arriba" if not malas else f"fallan {malas}")

# ══ 8. EL MARCO DE LA BIBLIOTECA ══════════════════════════════════════════════════════════
# +X mesial y +Z oclusal en las 14, medido contra la arcada de origen (`biblioteca_coronas.medir_en_arcada`). La
# colocación vieja ponía +X en VESTIBULAR: todas giradas 90°.
import json  # noqa: E402
import tempfile  # noqa: E402

import trimesh  # noqa: E402

import colocar_corona as cc  # noqa: E402
from colocar_corona import (CONTACTO_JUSTO, Holguras, colocar_por_eje, contactos_vecinos,  # noqa: E402
                            ejes_biblioteca, ejes_pieza, mesial_en_y)

man = json.load(open(os.path.join(cc.BIBLIOTECA, "coronas.json")))
giros = [abs(c["giro_contra_arcada_grados"]) for c in man["coronas"]]
ok(man.get("marco", {}).get("mesial") == [1.0, 0.0, 0.0] and max(giros) <= 10,
   "la biblioteca declara su marco (+X mesial) y la arcada de origen lo confirma", f"giro máximo {max(giros):.1f}°")
ok(all(c["contactos"]["mesial"] for c in man["coronas"])
   and all(c["contactos"]["distal"] is None for c in man["coronas"] if c["fdi"] in (18, 28, 38, 48))
   and all(c["contactos"]["distal"] for c in man["coronas"] if c["fdi"] in (17, 27, 37, 47)),
   "y trae los contactos de cada corona (sin distal la 18, 28, 38 y 48, que no tienen vecino; la 17 sí)")
# LAS 32 (modeladas): cada corona estanca, el contacto mesial en +X, el cuadrante 2 con las medidas del 1 y el 3 con
# las del 4 (son espejo) y el error de la simplificación medido exacto contra su pieza subdividida
import trimesh  # noqa: E402
todas = {c["fdi"]: c for c in man["coronas"]}
estancas = [f for f in todas if trimesh.Trimesh(*cargar(f), process=True).is_watertight]
mesial_x = all(todas[f]["contactos"]["mesial"][0] > 2 for f in todas)
espejo = all(np.allclose(todas[f]["caja_mm"], todas[{2: f - 10, 3: f + 10}[f // 10]]["caja_mm"], atol=0.05)
             for f in todas if f // 10 in (2, 3))
ok(len(todas) == 32 and len(estancas) == 32 and mesial_x and espejo and max(c["error_mm"] for c in todas.values()) <= 0.05,
   "las 32 coronas estancas, el contacto mesial en +X, 2x = 1x y 3x = 4x espejados, error ≤ 0,05 mm",
   f"error máx {max(c['error_mm'] for c in todas.values())} mm")
# SIN AGUJAS: triángulos de calidad < 0,1 (4√3·área / Σ lados²; 1 = equilátero). El ajuste de contactos no mueve un
# vértice si eso da vuelta una cara, y con agujas casi todo movimiento da vuelta alguna: con 3.609 en la 16 la corona
# quedaba 0,37 mm metida en la restauración de enfrente (12/12). Se cuenta sobre el .drc, no se cree al manifiesto; la
# contraprueba es que la cuenta SÍ ve una aguja (un triángulo de 10 × 0,05 mm)


def _agujas(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    q = 4 * np.sqrt(3) * 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1) / (
        np.square(b - a).sum(1) + np.square(c - b).sum(1) + np.square(a - c).sum(1))
    return int((q < 0.1).sum())


_por_forma = {f["id"]: sum(_agujas(*cargar(p, cc.carpeta_forma(f["id"])))
                           for p in sorted(piezas_disponibles(cc.carpeta_forma(f["id"]))))
              for f in man.get("formas", [])} or {"única": sum(_agujas(*cargar(p)) for p in todas)}
ok(max(_por_forma.values()) <= 32 and _agujas(np.array([[0, 0, 0], [10, 0, 0], [5, 0.05, 0]], float), np.array([[0, 1, 2]])) == 1,
   "las coronas no tienen agujas (triángulos de calidad < 0,1), y la cuenta sí ve una", str(_por_forma))
# LAS FORMAS: la misma pieza con otro contorno, cada una completa; una forma que no está se rechaza
formas = man.get("formas", [])
carpetas = [cc.carpeta_forma(f["id"]) for f in formas[1:]]
# completas: las 32, o las 28 sin terceros molares (la Natural: los maestros de Dundee no los traen)
terceros = {18, 28, 38, 48}
completas = all(set(piezas_disponibles(c)) in (set(hay), set(hay) - terceros) for c in carpetas)
distintas = len({tuple(json.load(open(os.path.join(c, "coronas.json")))["coronas"][0]["caja_mm"])
                 for c in [cc.BIBLIOTECA, *carpetas]}) == len(formas)
ok(len(formas) >= 2 and cc.carpeta_forma(None) == cc.BIBLIOTECA and completas and distintas,
   "las formas: cada una con las 32 piezas (o las 28 sin terceros molares), y el 11 de cada una distinto",
   f"{len(formas)} formas")
try:
    cc.carpeta_forma("no-existe")
    ok(False, "una forma que no está tendría que rechazarse")
except ValueError as e:
    ok("no tiene la forma" in str(e), "contraprueba: una forma que no está se rechaza en vez de usar la de siempre")
_sin3 = [f["id"] for f, c in zip(formas[1:], carpetas) if set(piezas_disponibles(c)) == set(hay) - terceros]
if _sin3:
    try:
        cargar(18, cc.carpeta_forma(_sin3[0]))
        ok(False, f"la forma {_sin3[0]} no tiene el 18: tendría que negarse")
    except FileNotFoundError as e:
        ok("NO se sustituye" in str(e), f"contraprueba: en la forma {_sin3[0]} el 18 se niega, no se sustituye por el 17")
# y se coloca como una superior: en un margen de su propio cuello, con la oclusal y el vestibular declarados
V36, F36 = cargar(36)
r36 = colocar(36, margen_para(V36), direccion_oclusal=[0, 0, 1], vestibular=[0, -1, 0])
ok(r36.vertices[:, 2].max() > 3 and abs(r36.escala - 1) < 0.15,
   "la 36 de la biblioteca se coloca sobre un margen de su tamaño, oclusal arriba", f"escala {r36.escala:.3f}")
# la regla del cuadrante: con X vestibular y Z oclusal, el 11 y el 21 tienen el mismo Z × X y mesial opuesto
ok(mesial_en_y(11) == -1 and mesial_en_y(21) == 1 and mesial_en_y(36) == -1 and mesial_en_y(46) == 1,
   "mesial = ±(Z × X) según el cuadrante: − en 1 y 3, + en 2 y 4")
xb, mb, zb = ejes_biblioteca(16)
ok(np.allclose(xb, [0, 1, 0]) and np.allclose(ejes_biblioteca(26)[0], [0, -1, 0]),
   "vestibular de la biblioteca: +Y en la 16, −Y en la 26 (la misma regla)")
# colocar con vestibular = +X del paciente: la cara VESTIBULAR de la biblioteca (+Y en la 16) tiene que ir a +X
Vb, _ = cargar(16)
rv = colocar(16, M, direccion_oclusal=[0, 0, 1], vestibular=[1, 0, 0])
lado_v = Vb @ xb > np.percentile(Vb @ xb, 80)
ok(rv.vertices[lado_v, 0].mean() > rv.vertices[:, 0].mean() + 2.0,
   "colocar: la cara vestibular de la biblioteca queda del lado vestibular declarado (antes, girada 90°)",
   f"{rv.vertices[lado_v, 0].mean() - rv.vertices[:, 0].mean():+.2f} mm hacia vestibular")

# ══ 9. COLOCACIÓN POR EJE, CONTRA UNA ESCENA ANALÍTICA ════════════════════════════════════
# La «corona de biblioteca» es un elipsoide de semiejes MD 5 · VL 5,5 · OG 6, cortado en z = −2 (tapa plana): su
# ancho MD es 10 entre los contactos (±5 en el ecuador) y su borde cervical, una elipse de 2·5,5·√(1−(2/6)²) = 10,37
# de VL. El paciente: margen elíptico de VL 9,2 y MD 7,8 en z = 0; dos cajas (los vecinos) con caras a ±4,5 en MD
# (hueco de 9,0); antagonista plano a 6,0 mm. Lo esperado sale de la cuenta, no del algoritmo:
#   MD 9,0 (contactos) · VL 11·9,2/10,37 = 9,76 · alto: el plano, con la penetración que se informa.
tmp = tempfile.mkdtemp(prefix="bib_")


def elipsoide_cortado(a=5.0, b=5.5, c=6.0, corte=-2.0, nt=180, nf=60):
    """Elipsoide de semiejes (a, b, c) cortado en z = corte con tapa plana: sólido cerrado, armado a mano."""
    f0 = np.arcsin(corte / c)
    fs = np.linspace(f0, np.pi / 2, nf)[:-1]
    ts = np.linspace(0, 2 * np.pi, nt, endpoint=False)
    F_, T_ = np.meshgrid(fs, ts, indexing="ij")
    V = np.c_[(a * np.cos(F_) * np.cos(T_)).ravel(), (b * np.cos(F_) * np.sin(T_)).ravel(), (c * np.sin(F_)).ravel()]
    V = np.vstack([V, [0, 0, c], [0, 0, corte]])
    tope, fondo = len(V) - 2, len(V) - 1
    caras = []
    for i in range(nf - 2):
        for j in range(nt):
            a0, a1 = i * nt + j, i * nt + (j + 1) % nt
            b0, b1 = a0 + nt, a1 + nt
            caras += [[a0, a1, b1], [a0, b1, b0]]
    ult = (nf - 2) * nt
    caras += [[ult + j, ult + (j + 1) % nt, tope] for j in range(nt)]
    caras += [[(j + 1) % nt, j, fondo] for j in range(nt)]
    return trimesh.Trimesh(V, np.array(caras), process=False)


eli = elipsoide_cortado()
assert eli.is_watertight and eli.volume > 0
from exportar_draco import codificar  # noqa: E402
for f_ in (16, 26, 11, 21, 12, 23):
    open(os.path.join(tmp, f"corona_{f_}.drc"), "wb").write(codificar(eli.vertices, eli.faces, tolerancia_mm=0.005).datos)
json.dump({"marco": man["marco"], "coronas": [
    {"fdi": f_, "archivo": f"corona_{f_}.drc", "contactos": {"mesial": [5.0, 0, 0], "distal": [-5.0, 0, 0]}}
    for f_ in (16, 26, 11, 21, 12, 23)]}, open(os.path.join(tmp, "coronas.json"), "w"))


def escena(fdi, giro_vecinos=0.0, vecinos=(+1, -1), hueco=9.0, altos=None):
    """Margen, arcada (encía + muñón + vecinos) y antagonista, en un marco X vestibular / Z oclusal."""
    x, m, z = ejes_pieza(fdi, [0, 0, 1], [1, 0, 0])
    t = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    marg = np.outer(4.6 * np.cos(t), x) + np.outer(3.9 * np.sin(t), m)
    g = np.radians(giro_vecinos)
    mg = np.cos(g) * m + np.sin(g) * x                        # el eje MD real, girado respecto del declarado
    xg = np.cross(mg, z) * mesial_en_y(fdi)
    partes = []
    for i, lado in enumerate(vecinos):
        h_ = 8.0 if altos is None else altos[i]
        b = trimesh.creation.box([12.0, 8.0, h_])
        b.apply_translation([0, lado * (hueco / 2 + 4.0), h_ / 2])   # caja en marco (x, m, z)
        v, f = trimesh.remesh.subdivide_to_size(b.vertices, b.faces, max_edge=0.3)
        partes.append(trimesh.Trimesh(np.c_[v[:, :1], v[:, 1:2], v[:, 2:]] @ np.array([xg, mg, z]), f))
    munon = trimesh.creation.cylinder(radius=3.0, height=4.0, sections=64)
    munon.apply_translation([0, 0, 2.2])
    encia = trimesh.creation.box([40, 40, 0.5])
    encia.apply_translation([0, 0, -1.0])
    arc = trimesh.util.concatenate(partes + [munon, encia])
    ant = trimesh.creation.box([30, 30, 1.0])
    ant.apply_translation([0, 0, 6.5])                       # cara inferior en z = 6,0
    va, fa = trimesh.remesh.subdivide_to_size(ant.vertices, ant.faces, max_edge=0.25)
    return marg, arc, va, x, m


def extension(V, eje):
    return float(np.ptp(V @ eje))


for fdi_ in (16, 26):
    marg, arc, ant_v, x_, m_ = escena(fdi_)
    con = contactos_vecinos(arc.vertices, arc.faces, marg, fdi_, [0, 0, 1], [1, 0, 0])
    ok(con["confianza"] == "dos contactos" and abs(float((con["mesial"] - con["distal"]) @ m_) - 9.0) < 0.05
       and float(con["mesial"] @ m_) > 0,
       f"{fdi_}: encuentra los dos contactos en las caras de los vecinos, el mesial del lado mesial",
       f"distancia {float((con['mesial'] - con['distal']) @ m_):.3f} mm (9,0)")
    col = colocar_por_eje(fdi_, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v,
                          carpeta=tmp)
    md, vl = extension(col.vertices, m_), extension(col.vertices, x_)
    ok(abs(md - 9.0) < 0.1, f"{fdi_}: el ancho MD es el hueco entre los vecinos", f"{md:.3f} mm (9,0)")
    ok(abs(vl - 11.0 * 9.2 / (2 * 5.5 * np.sqrt(1 - (2 / 6) ** 2))) < 0.1,
       f"{fdi_}: el VL sigue al margen contra el borde cervical de la biblioteca", f"{vl:.3f} mm (9,76)")
    # el contacto de la biblioteca cae sobre el del vecino, del lado que corresponde
    Vb2 = col.vertices
    ok(abs(float((Vb2 @ m_).max()) - 4.5) < 0.1 and abs(float((Vb2 @ m_).min()) + 4.5) < 0.1,
       f"{fdi_}: y queda entre los vecinos, tocándolos (contacto justo)",
       f"MD de {float((Vb2 @ m_).min()):+.2f} a {float((Vb2 @ m_).max()):+.2f}")
    tope = float(col.vertices[:, 2].max())
    ok(abs(tope - 6.0 - col.procedencia["penetracion_oclusal_mm"]) < 0.02,
       f"{fdi_}: el alto llega al antagonista y lo que se mete en él se informa",
       f"tope {tope:.3f}, se mete {col.procedencia['penetracion_oclusal_mm']:.3f} mm")

# con penetración 0 el tope queda EXACTO en el antagonista; con holgura oclusal de 0,5 mm, 0,5 por debajo
marg, arc, ant_v, x_, m_ = escena(16)
con = contactos_vecinos(arc.vertices, arc.faces, marg, 16, [0, 0, 1], [1, 0, 0])
pen0, cc.PENETRACION_OCLUSAL = cc.PENETRACION_OCLUSAL, 0.0
c0 = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v, carpeta=tmp)
c5 = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], Holguras(0.0, 0.5, "prueba analítica"), contactos=con,
                     antagonista=ant_v, carpeta=tmp)
cc.PENETRACION_OCLUSAL = pen0
ok(abs(c0.vertices[:, 2].max() - 6.0) < 0.02 and abs(c5.vertices[:, 2].max() - 5.5) < 0.02,
   "sin penetración, el tope toca el antagonista; con 0,5 mm de holgura queda 0,5 por debajo",
   f"{c0.vertices[:, 2].max():.3f} y {c5.vertices[:, 2].max():.3f}")
# holgura proximal: 0,2 por lado → MD 8,6
cp = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], Holguras(0.2, 0.0, "prueba analítica"), contactos=con,
                     antagonista=ant_v, carpeta=tmp)
ok(abs(extension(cp.vertices, m_) - 8.6) < 0.1, "con 0,2 mm de holgura proximal por lado el MD baja a 8,6",
   f"{extension(cp.vertices, m_):.3f}")

# CONTRAPRUEBA: la colocación isotrópica sobre la misma escena erra el MD por más de 1 mm
iso = colocar(16, marg, [0, 0, 1], vestibular=[1, 0, 0], carpeta=tmp)
ok(abs(extension(iso.vertices, m_) - 9.0) > 0.3,
   "contraprueba: escalando igual en los tres ejes por el cuello, el MD erra más que la aceptación (±0,3)",
   f"{extension(iso.vertices, m_):.2f} mm contra 9,0")

# el giro: los vecinos girados 15° respecto del vestibular declarado → la línea de contactos lo deduce
marg, arc, ant_v, x_, m_ = escena(16, giro_vecinos=15.0)
cg = contactos_vecinos(arc.vertices, arc.faces, marg, 16, [0, 0, 1], [1, 0, 0])
# (la aceptación del plan para el giro es ±10°; la línea entre centroides de cajas giradas se corre ~2,5°)
ok(abs(abs(cg["giro_grados"]) - 15.0) < 3.0, "el giro sale de la línea entre los vecinos (±3°)",
   f"{cg['giro_grados']:.1f}° (15)")

# un vecino ausente: avisa y el MD sale de UN contacto; sin vecinos, del margen y avisa
marg, arc, ant_v, x_, m_ = escena(16, vecinos=(+1,))
c1 = contactos_vecinos(arc.vertices, arc.faces, marg, 16, [0, 0, 1], [1, 0, 0])
col1 = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=c1, antagonista=ant_v, carpeta=tmp)
ok(c1["confianza"] == "un contacto" and c1["distal"] is None and any("distal" in a for a in c1["avisos"])
   and any("UN contacto" in a for a in col1.procedencia["avisos"]),
   "sin vecino distal: lo dice el contacto Y lo dice la colocación (no en silencio)")
# contraprueba del aviso de dientes soldados: donde de verdad no hay vecino no lo dice
ok(not any("soldó" in a for a in c1["avisos"]), "sin vecino distal: no lo confunde con un contacto soldado")
# DIENTES SOLDADOS (012_21, mesial): el 11 está a ~0,2 mm, pero el escáner soldó el contacto y no queda cara que mire a la
# pieza. Antes decía «no hay vecino mesial a menos de 3 mm (lo más cercano a 7,3)»; ahora dice que hay vecino sin cara
_c = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos/012_21")
if os.path.exists(f"{_c}/verdad.json"):
    from caso import marco_pieza
    from medir_banco import a_marco, malla_en_marco
    _v = json.load(open(f"{_c}/verdad.json"))
    _M = np.array(_v["marco_mundo_a_pieza"])
    _aw, _an = trimesh.load(f"{_c}/arcada_preparada.stl"), trimesh.load(f"{_c}/antagonista.stl")
    _vest = _M[:3, :3] @ marco_pieza(21, np.array(_v["margen_mm"]), _aw.vertices, _aw.faces, _an.vertices)["ejes"]["vestibular"]
    _arc = malla_en_marco(f"{_c}/arcada_preparada.stl", _M)
    _cs = contactos_vecinos(_arc.vertices, _arc.faces, a_marco(_M, np.array(_v["margen_mm"])), 21, [0, 0, 1], _vest)
    ok(_cs["mesial"] is None and any("soldó" in a for a in _cs["avisos"])
       and not any("no hay vecino mesial" in a for a in _cs["avisos"]) and _cs["distal"] is not None,
       "012_21 mesial soldado: dice que hay vecino sin cara proximal, no «no hay vecino»; el distal se encuentra",
       next((a[:90] for a in _cs["avisos"] if "soldó" in a), "sin aviso"))
marg, arc, ant_v, x_, m_ = escena(16, vecinos=())
c00 = contactos_vecinos(arc.vertices, arc.faces, marg, 16, [0, 0, 1], [1, 0, 0])
col0 = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=c00, antagonista=ant_v, carpeta=tmp)
ok(c00["confianza"] == "sin contactos" and col0.procedencia["fuentes"]["md"].startswith("margen")
   and any("sin contactos" in a for a in col0.procedencia["avisos"]),
   "sin vecinos: el MD sale del margen, con su aviso")
# SOBRE IMPLANTE: el margen es el del ti-base (anillo de ⌀ 4,8, mucho más angosto que el molar). Sin contactos la
# pieza queda a su tamaño de biblioteca en MD y VL, con su aviso; con contactos el VL sigue al MD. Contraprueba: el
# mismo anillo sin declarar el implante se niega (pide escalar por debajo de ×0,5)
marg, arc, ant_v, x_, m_ = escena(16, vecinos=())
ci = marg.mean(0)
th_ = np.linspace(0, 2 * np.pi, 90, endpoint=False)
anillo = ci + np.column_stack([2.4 * np.cos(th_), 2.4 * np.sin(th_), np.zeros_like(th_)])
Vbi, _ = cargar(16, tmp)
xbi, mbi, _ = ejes_biblioteca(16, tmp)
coli = colocar_por_eje(16, anillo, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=None, antagonista=ant_v, carpeta=tmp,
                       sobre_implante=True)
ok(abs(extension(coli.vertices, m_) - float(np.ptp(Vbi @ mbi))) < 0.05
   and abs(extension(coli.vertices, x_) - float(np.ptp(Vbi @ xbi))) < 0.05
   and any("sobre implante" in a for a in coli.procedencia["avisos"]),
   "sobre implante sin vecinos: MD y VL los de la biblioteca (no los del ti-base), con su aviso",
   f"MD {extension(coli.vertices, m_):.2f}/{float(np.ptp(Vbi @ mbi)):.2f} · VL {extension(coli.vertices, x_):.2f}/{float(np.ptp(Vbi @ xbi)):.2f}")
try:
    colocar_por_eje(16, anillo, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=None, antagonista=ant_v, carpeta=tmp)
    ok(False, "contraprueba: el anillo del ti-base sin declarar el implante tendría que negarse")
except ValueError as e:
    ok("×0." in str(e), "contraprueba: el mismo anillo sin declarar el implante se niega (escala del margen)", str(e)[:90])
marg, arc, ant_v, x_, m_ = escena(16)
con_i = contactos_vecinos(arc.vertices, arc.faces, marg, 16, [0, 0, 1], [1, 0, 0])
colc = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con_i, antagonista=ant_v, carpeta=tmp,
                       sobre_implante=True)
ok(abs(colc.escalas["vl"] - colc.escalas["md"]) < 1e-9
   and abs(extension(colc.vertices, m_) - 9.0) < 0.1,
   "sobre implante con contactos: el MD de los contactos (9,0) y el VL igual al MD",
   f"md ×{colc.escalas['md']:.3f} vl ×{colc.escalas['vl']:.3f}")
# los clics del técnico mandan sobre lo deducido
marg, arc, ant_v, x_, m_ = escena(16)
ck = contactos_vecinos(arc.vertices, arc.faces, marg, 16, [0, 0, 1], [1, 0, 0],
                       clic_mesial=4.0 * m_ + [0, 0, 3], clic_distal=-4.0 * m_ + [0, 0, 3])
colk = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=ck, antagonista=ant_v, carpeta=tmp)
ok(ck["origen"] == {"mesial": "clic", "distal": "clic"} and abs(extension(colk.vertices, m_) - 8.0) < 0.1,
   "los contactos marcados a mano reemplazan a los deducidos (MD 8,0)", f"{extension(colk.vertices, m_):.3f}")
# contraprueba: los dos clics cambiados de botón (M sobre el distal) no se usan y lo dice; queda el deducido
cx = contactos_vecinos(arc.vertices, arc.faces, marg, 16, [0, 0, 1], [1, 0, 0],
                       clic_mesial=-4.0 * m_ + [0, 0, 3], clic_distal=[0.0, 0.0, 3.0])
ok(cx["origen"] == {"mesial": "vecino", "distal": "vecino"}
   and sum("no cae del lado" in a for a in cx["avisos"]) == 2,
   "un clic del lado equivocado (o sobre el muñón) no se toma como contacto, y lo dice", str(cx["origen"]))
# sin fuente en las holguras, se niega
try:
    colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], Holguras(0.0, 0.0, ""), contactos=ck, carpeta=tmp)
    ok(False, "unas holguras sin fuente tendrían que rechazarse")
except ValueError as e:
    ok("no declaran de dónde" in str(e), "holguras sin fuente: se niega")
# sin antagonista: el alto sale de la proporción, y lo dice
cs = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=ck, antagonista=None, carpeta=tmp)
ok(any("no hay antagonista" in a for a in cs.procedencia["avisos"]), "sin antagonista: el alto se avisa")

# ══ 10. EL ALTO DE UN CENTRAL SUPERIOR SALE DEL HOMÓLOGO ══════════════════════════════════
# El vecino mesial (el otro central) llega a 7,5; el distal (el lateral), a 6,5; el antagonista, a 6,0. Con la arcada y su
# normal, el p99 de la corona sobre la normal tiene que quedar en 7,5 —el del mesial, no el del distal— y sin ellas,
# en el antagonista. Un molar con la misma arcada sigue yendo al antagonista: la regla es sólo de los centrales.
def p99(V, n=(0, 0, 1)):
    return float(np.percentile(V @ np.asarray(n, float), 99))


for fdi_ in (11, 21):
    marg, arc, ant_v, x_, m_ = escena(fdi_, altos=(7.5, 6.5))
    con = contactos_vecinos(arc.vertices, arc.faces, marg, fdi_, [0, 0, 1], [1, 0, 0])
    ch = colocar_por_eje(fdi_, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v,
                         carpeta=tmp, arcada=arc.vertices, normal_arcada=[0, 0, 1])
    ca = colocar_por_eje(fdi_, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v,
                         carpeta=tmp)
    ok(abs(p99(ch.vertices) - 7.5) < 0.02 and abs(ch.procedencia["borde_homologo_mm"] - 7.5) < 0.02
       and "homólogo" in ch.procedencia["fuentes"]["og"],
       f"{fdi_}: el borde llega al del central de al lado (mesial, 7,5), no al lateral (6,5)",
       f"p99 {p99(ch.vertices):.3f} · homólogo {ch.procedencia['borde_homologo_mm']}")
    ok(p99(ca.vertices) < 6.3 and "antagonista" in ca.procedencia["fuentes"]["og"],
       f"{fdi_}: sin la arcada, el alto sigue saliendo del antagonista", f"p99 {p99(ca.vertices):.3f}")
# la normal de la arcada inclinada 10° respecto del eje de la pieza: la altura se mide sobre ESA normal
tl = np.radians(10)
n10 = np.array([np.sin(tl), 0, np.cos(tl)])
marg, arc, ant_v, x_, m_ = escena(21, altos=(7.5, 6.5))
con = contactos_vecinos(arc.vertices, arc.faces, marg, 21, [0, 0, 1], [1, 0, 0])
cn = colocar_por_eje(21, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v, carpeta=tmp,
                     arcada=arc.vertices, normal_arcada=n10)
ok(abs(p99(cn.vertices, n10) - cn.procedencia["borde_homologo_mm"]) < 0.02,
   "con la normal de la arcada inclinada, la corona y el homólogo se miden sobre la misma normal",
   f"corona {p99(cn.vertices, n10):.3f} · homólogo {cn.procedencia['borde_homologo_mm']}")
# sin el otro central (sólo el lateral): se avisa y vuelve al antagonista
marg, arc, ant_v, x_, m_ = escena(21, vecinos=(-1,), altos=(6.5,))
cf = colocar_por_eje(21, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=None, antagonista=ant_v, carpeta=tmp,
                     arcada=arc.vertices, normal_arcada=[0, 0, 1])
ok(cf.procedencia["borde_homologo_mm"] is None and any("homólogo" in a for a in cf.procedencia["avisos"])
   and "antagonista" in cf.procedencia["fuentes"]["og"],
   "sin el central de al lado: avisa y el alto sale del antagonista")
# un molar con la misma arcada: la regla no se aplica
marg, arc, ant_v, x_, m_ = escena(16, altos=(7.5, 6.5))
con = contactos_vecinos(arc.vertices, arc.faces, marg, 16, [0, 0, 1], [1, 0, 0])
cm_ = colocar_por_eje(16, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v, carpeta=tmp,
                      arcada=arc.vertices, normal_arcada=[0, 0, 1])
ok(cm_.procedencia["borde_homologo_mm"] is None and "antagonista" in cm_.procedencia["fuentes"]["og"],
   "un molar con la arcada: el alto sigue saliendo del antagonista")

# ══ 11. EL LATERAL Y EL CANINO: DEL CONTRALATERAL ESPEJADO ═══════════════════════════════
# La «arcada espejada» es una caja sobre el sitio con la cara de arriba en z = 7,2 (lo que el espejo pone ahí: el
# contralateral). El p99 de la corona sobre la normal tiene que quedar en 7,2; con el espejo corrido 30 mm (no deja nada
# sobre el sitio), avisa y vuelve al antagonista. Un central con el mismo espejo y sin arcada no lo usa.
def caja_espejo(alto, corrida=0.0):
    b = trimesh.creation.box([7.0, 7.0, alto])
    b.apply_translation([corrida, 0, alto / 2])
    v, _ = trimesh.remesh.subdivide_to_size(b.vertices, b.faces, max_edge=0.3)
    return v


for fdi_ in (12, 23):
    marg, arc, ant_v, x_, m_ = escena(fdi_)
    con = contactos_vecinos(arc.vertices, arc.faces, marg, fdi_, [0, 0, 1], [1, 0, 0])
    ce = colocar_por_eje(fdi_, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v,
                         carpeta=tmp, normal_arcada=[0, 0, 1], arcada_espejada=caja_espejo(7.2))
    ok(abs(p99(ce.vertices) - 7.2) < 0.02 and abs(ce.procedencia["borde_espejado_mm"] - 7.2) < 0.02
       and "espejado" in ce.procedencia["fuentes"]["og"]
       and any("contralateral espejado" in a for a in ce.procedencia["avisos"]),
       f"{fdi_}: el borde llega al del contralateral espejado (7,2) y avisa que los lados no son iguales",
       f"p99 {p99(ce.vertices):.3f} · espejo {ce.procedencia['borde_espejado_mm']}")
    cf = colocar_por_eje(fdi_, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v,
                         carpeta=tmp, normal_arcada=[0, 0, 1], arcada_espejada=caja_espejo(7.2, corrida=30.0))
    ok(cf.procedencia["borde_espejado_mm"] is None and "antagonista" in cf.procedencia["fuentes"]["og"]
       and any("espejo de la arcada no deja diente" in a for a in cf.procedencia["avisos"]),
       f"{fdi_}: si el espejo no deja diente sobre el sitio, avisa y el alto sale del antagonista")
marg, arc, ant_v, x_, m_ = escena(21)
con = contactos_vecinos(arc.vertices, arc.faces, marg, 21, [0, 0, 1], [1, 0, 0])
cc_ = colocar_por_eje(21, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v, carpeta=tmp,
                      normal_arcada=[0, 0, 1], arcada_espejada=caja_espejo(7.2))
ok(cc_.procedencia["borde_espejado_mm"] is None and "antagonista" in cc_.procedencia["fuentes"]["og"],
   "un central no usa el espejo (su regla es el homólogo)")

# ══ 12. PIEZA CONTRA SITIO: SE FRENA SÓLO DONDE EL RANGO ESTÁ MEDIDO ════════════════════════
# Una biblioteca aparte con la pieza más ancha (MD 16) en el hueco de 9: pide ×0,56, fuera del rango de todas
# (×0,72 − 15 % = 0,61) y del de la pieza 1. En un lateral (sin rango propio) avisa y coloca; en un central (rango
# medido) se niega. Antes los dos se negaban.
tmp_g = tempfile.mkdtemp(prefix="bib_g_")
gran = elipsoide_cortado(a=8.0)
for f_ in (11, 12):
    open(os.path.join(tmp_g, f"corona_{f_}.drc"), "wb").write(codificar(gran.vertices, gran.faces, tolerancia_mm=0.005).datos)
json.dump({"marco": man["marco"], "coronas": [
    {"fdi": f_, "archivo": f"corona_{f_}.drc", "contactos": {"mesial": [8.0, 0, 0], "distal": [-8.0, 0, 0]}}
    for f_ in (11, 12)]}, open(os.path.join(tmp_g, "coronas.json"), "w"))
marg, arc, ant_v, x_, m_ = escena(12)
con = contactos_vecinos(arc.vertices, arc.faces, marg, 12, [0, 0, 1], [1, 0, 0])
cl = colocar_por_eje(12, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v, carpeta=tmp_g)
ok(any("no hay rango medido y no se frena" in a for a in cl.procedencia["avisos"]),
   "un lateral que pide ×0,56 en MD (sin rango medido para la pieza 2): avisa y no se frena",
   f"MD ×{cl.escalas['md']:.2f}")
marg, arc, ant_v, x_, m_ = escena(11)
con = contactos_vecinos(arc.vertices, arc.faces, marg, 11, [0, 0, 1], [1, 0, 0])
try:
    colocar_por_eje(11, marg, [0, 0, 1], [1, 0, 0], CONTACTO_JUSTO, contactos=con, antagonista=ant_v, carpeta=tmp_g)
    ok(False, "contraprueba: un central que pide ×0,56 tendría que negarse (la pieza 1 tiene rango medido)")
except ValueError as e:
    ok("no es la misma pieza" in str(e), "contraprueba: el mismo sitio con un central (rango medido) se niega")

# sin biblioteca (el repo público y sus instaladores): se niega diciendo qué falta, no con un error de archivo suelto
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as vacia:
    for nombre, f in (("piezas_disponibles", lambda: piezas_disponibles(vacia)), ("cargar", lambda: cargar(16, vacia))):
        try:
            f()
            ok(False, f"sin biblioteca, {nombre} tendría que negarse")
        except FileNotFoundError as e:
            ok("no trae biblioteca de coronas" in str(e), f"sin biblioteca, {nombre} dice que falta la biblioteca", str(e)[:60])
ok(len(piezas_disponibles()) > 0, "contraprueba: con la biblioteca local, la lista no está vacía")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
