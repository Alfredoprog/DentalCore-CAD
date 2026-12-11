"""Pruebas de munon.py — python3 pruebas/munon.py

Primero contra un muñón de valor conocido (tronco de cono de 5° por pared, inclinado 0°, 3° y 8° contra el eje): la
pared que menos converge tiene que dar 5°, 2° y −3°. Después lo que hace al corte por el margen distinto de un radio: un
vecino pegado al muñón queda AFUERA (con el radio entraba), y un margen que no cierra se niega. Y contra el banco: los
pilares de todos los puentes con eje común (012 y 013, entre ellos el 13 del de 5 unidades, cuyo margen visto por el eje
es cóncavo y no rodea su propio centro) se tallaron con ≥ 5° por pared contra el eje común (`preparacion_virtual.py`) y no pueden retener
contra él; contra un eje inclinado más que su pared más paralela, sí.
"""
import glob
import json
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from munon import conicidad, eje_comun, munon  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def cono(inclinacion, vecino=False):
    """Tronco de cono (radio 3 en la base, 5° por pared, 6 de alto, tapado) sobre una placa (la encía); opcionalmente un
    vecino (una caja) a 0,3 mm de la pared. Todo inclinado `inclinacion`° sobre x. Devuelve malla y margen (la base)."""
    h, r0, a, n = 6.0, 3.0, np.radians(5), 180
    z = np.linspace(0, h, 61)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    V = np.array([[(r0 - zz * np.tan(a)) * np.cos(tt), (r0 - zz * np.tan(a)) * np.sin(tt), zz] for zz in z for tt in t])
    F = []
    for i in range(len(z) - 1):
        for j in range(n):
            q = [i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j]
            F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    top = len(V)
    V = np.vstack([V, [0, 0, h]])
    F += [[(len(z) - 1) * n + j, (len(z) - 1) * n + (j + 1) % n, top] for j in range(n)]
    partes = [trimesh.Trimesh(V, np.array(F))]
    # la encía: una placa con un agujero del tamaño del muñón, unida al borde del cono (anillos concéntricos)
    rs = np.linspace(r0, 12.0, 25)
    Vp = np.array([[r * np.cos(tt), r * np.sin(tt), 0.0] for r in rs for tt in t])
    Fp = []
    for i in range(len(rs) - 1):
        for j in range(n):
            q = [i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j]
            Fp += [[q[0], q[2], q[1]], [q[0], q[3], q[2]]]
    placa = trimesh.Trimesh(Vp, np.array(Fp))
    m = trimesh.util.concatenate(partes + [placa])
    m.merge_vertices()
    if vecino:
        caja = trimesh.creation.box((4.0, 6.0, 7.0))
        caja.apply_translation([r0 + 0.3 + 2.0, 0, 3.5])
        m = trimesh.util.concatenate([m, caja])
    R = trimesh.transformations.rotation_matrix(np.radians(inclinacion), [1, 0, 0])
    m.apply_transform(R)
    marg = np.c_[r0 * np.cos(t), r0 * np.sin(t), np.zeros(n)] @ R[:3, :3].T
    return m, marg


def hacia_pared(eje, c, mas=3.0, th=None):
    """El eje inclinado (pared más paralela + `mas`)° hacia donde se inclina esa pared: la pared converge, su línea va hacia
    el centro al subir; el eje que se lleva hacia el lado OPUESTO al de la pared (en el marco de `munon._marco`, contra la
    dirección hacia afuera de su franja, `rumbos`) se alinea con ella y la pasa. Hacia la pared, su convergencia aumenta."""
    oc = np.asarray(eje, float) / np.linalg.norm(eje)
    x = np.cross(oc, [1.0, 0, 0]) if abs(oc[0]) < 0.9 else np.cross(oc, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(oc, x)
    if th is None:
        ps = np.array([np.inf if v is None else v for v in c["por_sector"]])
        th = c["rumbos"][int(np.argmin(ps))]       # hacia afuera de la franja de esa pared
    b = np.radians(c["min_grados"] + mas)
    return np.cos(b) * oc - np.sin(b) * (np.cos(th) * x + np.sin(th) * y)


# ══ PARTE 1 — un muñón de valor conocido ════════════════════════════════════════════════
for incl, esperado in ((0, 5.0), (3, 2.0), (8, -3.0)):
    m, M = cono(incl)
    r = munon(m.vertices, m.faces, M, [0, 0, 1])
    c = conicidad(m.vertices, m.faces, r["caras"], M, [0, 0, 1]) if r["ok"] else r
    ok(c.get("ok") and abs(c["min_grados"] - esperado) < 0.1 and (c["retentivos"] > 0) == (esperado < 0),
       f"cono de 5° por pared inclinado {incl}°: la pared que menos converge da {esperado:+.0f}°",
       f"{c.get('min_grados', 0):+.2f}° · {c.get('retentivos')} sectores retentivos · {c.get('motivo', '')}")

# ══ PARTE 2 — el corte por el margen, no un radio ═══════════════════════════════════════
m, M = cono(0, vecino=True)
r = munon(m.vertices, m.faces, M, [0, 0, 1])
cv = m.vertices[np.unique(m.faces[r["caras"]])] if r["ok"] else np.zeros((1, 3))
ok(r["ok"] and cv[:, 0].max() < 3.05, "un vecino a 0,3 mm de la pared queda afuera del muñón (con un radio entraba)",
   f"lo más lejos en x: {cv[:, 0].max():.2f} mm (la pared llega a 3,0)")
c = conicidad(m.vertices, m.faces, r["caras"], M, [0, 0, 1])
ok(abs(c["min_grados"] - 5.0) < 0.1, "y la conicidad no cambia con el vecino al lado", f"{c['min_grados']:+.2f}°")
# un margen que no da la vuelta: medio círculo cerrado por la cuerda, que corta el muñón en dos y deja pasar la encía
m, M = cono(0)
medio = M[: len(M) // 2]
r = munon(m.vertices, m.faces, medio + [0, 0, 0], [0, 0, 1])
ok(not r["ok"] and "no cierra" in r.get("motivo", ""), "un margen que no rodea el muñón se niega y dice por qué",
   r.get("motivo", "NO se negó"))

# ══ PARTE 3 — el banco: pilares tallados paralelos al eje común ═════════════════════════
B = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/puentes")
puentes = [p for p in sorted(glob.glob(f"{B}/*")) if "eje_comun" in json.load(open(f"{p}/verdad.json"))]
for p in puentes:
    v = json.load(open(f"{p}/verdad.json"))
    eje = np.asarray(v["eje_comun"]["vector"], float)
    m = trimesh.load(f"{p}/arcada_superior_preparada.stl", process=True)
    for fdi in v["pilares"]:
        M = np.asarray(v["pilares"][fdi]["margen_mm"], float)
        r = munon(m.vertices, m.faces, M, eje)
        if not r["ok"]:
            ok(False, f"{os.path.basename(p)} pilar {fdi}: el margen corta el muñón", r["motivo"])
            continue
        c = conicidad(m.vertices, m.faces, r["caras"], M, eje)
        # contraprueba: el eje inclinado 3° MÁS que la pared que menos converge, alineándose con ella (`hacia_pared`), y
        # también hacia ocho rumbos (en una esquina curva la dirección del sector no es la de la pared): hacia alguno
        # tiene que pasar a retener
        peor = min((conicidad(m.vertices, m.faces, r["caras"], M, hacia_pared(eje, c, th=t))
                    for t in [None] + list(np.linspace(-np.pi, np.pi, 8, endpoint=False))), key=lambda q: q["min_grados"])
        b_ = np.radians(c["min_grados"] + 3.0)
        ok(c["ok"] and c["retentivos"] == 0 and peor["retentivos"] > 0,
           f"{os.path.basename(p)} pilar {fdi}: no retiene contra el eje común; inclinado más que su pared más paralela, sí",
           f"común: mín {c['min_grados']:+.1f}° · inclinado {np.degrees(b_):.1f}°: mín {peor['min_grados']:+.1f}°, "
           f"{peor['retentivos']} sectores")
ok(len(puentes) > 0, f"puentes del banco con eje común medidos: {len(puentes)}")

# el margen que traza Apex (otra curva, con tramos de hasta 0,4 mm, sobre caras más grandes que las de junto a la curva):
# con la franja por distancia de la primera versión la región se escapaba 53 mm; con el lazo de vértices corta el MISMO
# muñón que el margen de la verdad
P = f"{B}/012_14-15-16"
if os.path.exists(f"{P}/margenes_apex.json"):
    v = json.load(open(f"{P}/verdad.json"))
    eje = np.asarray(v["eje_comun"]["vector"], float)
    m = trimesh.load(f"{P}/arcada_superior_preparada.stl", process=True)
    for fdi, Ma in json.load(open(f"{P}/margenes_apex.json"))["pilares"].items():
        ra = munon(m.vertices, m.faces, np.asarray(Ma), eje)
        rv = munon(m.vertices, m.faces, np.asarray(v["pilares"][fdi]["margen_mm"]), eje)
        comun = len(np.intersect1d(ra["caras"], rv["caras"])) / len(rv["caras"]) if ra["ok"] and rv["ok"] else 0
        ok(comun > 0.95, f"012 pilar {fdi}: el margen de Apex corta el mismo muñón que el de la verdad",
           f"{100 * comun:.1f} % de las caras en común" if ra["ok"] else ra["motivo"])

# EL ESCANEO SUELTO DE UN PILAR (casos/012_14, el que usa el puente en modo banco). La deuda decía que `munon` no lo
# cortaba («la región se escapa 47,4 mm»), pero eran el arnés: eje [0,0,1] en una pieza inclinada ~60° (la semilla, lo más
# alto adentro del margen, caía en otro diente) y la malla STL sin soldar. Con su eje y soldada corta. Desde el 11/12 el
# muñón es el pedazo con más caras adentro entre los que no salen de la curva: con z (62–70° de su eje) corta EL MISMO.
C = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos")
for caso in ("012_14", "012_16"):
    if not os.path.exists(f"{C}/{caso}/verdad.json"):
        continue
    v = json.load(open(f"{C}/{caso}/verdad.json"))
    M, eje = np.asarray(v["margen_mm"], float), np.asarray(v["marco_mundo_a_pieza"], float)[2, :3]
    m = trimesh.load(f"{C}/{caso}/arcada_preparada.stl", process=True)
    r, rz = munon(m.vertices, m.faces, M, eje), munon(m.vertices, m.faces, M, [0.0, 0.0, 1.0])
    c = conicidad(m.vertices, m.faces, r["caras"], M, eje) if r["ok"] else {"ok": False}
    comun_z = len(np.intersect1d(rz.get("caras", []), r["caras"])) / len(r["caras"]) if r["ok"] else 0.0
    ok(r["ok"] and c["ok"] and rz["ok"] and comun_z > 0.99,
       f"{caso} escaneo suelto: con su eje corta el muñón y mide la pared; con el eje z (inclinado ~60°) corta el mismo ({comun_z:.3f})",
       f"{len(r['caras'])} caras, mín {c['min_grados']:+.1f}° · con z: {rz.get('motivo', 'cortó')[:60]}" if r["ok"] else r["motivo"])
    cruda = trimesh.load(f"{C}/{caso}/arcada_preparada.stl", process=False)
    rc = munon(cruda.vertices, cruda.faces, M, eje)
    ok(not rc["ok"] and "soldad" in rc["motivo"], f"{caso} sin soldar: lo dice, no «cruza un agujero»", rc.get("motivo", "")[:90])


# ══ un margen que SALTA UN SURCO (11/12): la curva de Apex en 012_14 venía por el labio de una zanja y saltaba al margen,
# 0,41 mm en línea recta y 3,57 por la malla, y el corte decía «cruza un agujero» sin haber ninguno. Analítico: muñón de
# radio 3 y 4 mm de alto, zanja de 0,2 mm de ancho y 1,5 de hondo a 3,2–3,4 del centro; la curva va a r = 3,1 salvo tres
# puntos seguidos en el labio de afuera (r = 3,5): el corte tiene que rodear la zanja y decir dónde, y el muñón ser el mismo
paso = 0.05
xs = np.arange(-6, 6 + paso / 2, paso)
X, Y = np.meshgrid(xs, xs, indexing="ij")
R_ = np.hypot(X, Y)
Z = np.where(R_ < 3.0, 4.0, np.where((R_ > 3.2) & (R_ < 3.4), -1.5, 0.0))
Vz = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
nx = len(xs)
i0 = (np.arange(nx - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
Fz = np.r_[np.c_[i0, i0 + nx, i0 + 1], np.c_[i0 + 1, i0 + nx, i0 + nx + 1]]
t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
r_c = np.full(len(t), 3.1)
Mlimpio = np.c_[r_c * np.cos(t), r_c * np.sin(t), np.zeros(len(t))]
r_c[40:43] = 3.5
Msalta = np.c_[r_c * np.cos(t), r_c * np.sin(t), np.zeros(len(t))]
z_ = [0.0, 0.0, 1.0]
ml = munon(Vz, Fz, Mlimpio, z_)
ms = munon(Vz, Fz, Msalta, z_)
ok(ml["ok"] and ml["saltos"] == [], "zanja analítica, curva limpia: corta sin saltos (contraprueba)", f"{len(ml.get('caras', []))} caras")
ok(ms["ok"] and len(ms["saltos"]) >= 1 and all(sl["por_la_malla_mm"] > 2.5 and sl["en_linea_recta_mm"] < 1.0 for sl in ms["saltos"]),
   "la curva salta la zanja (3 puntos en el labio): rodea y dice dónde, en vez de «cruza un agujero»", f"{ms.get('saltos') or ms.get('motivo')}")
ok(ms["ok"] and ml["ok"] and abs(len(ms["caras"]) - len(ml["caras"])) < 0.03 * len(ml["caras"]),
   "el muñón cortado con el salto es el mismo (±3 % de caras)", f"{len(ms.get('caras', []))} vs {len(ml.get('caras', []))}")
# una zanja más honda que el rodeo permitido: los 3 puntos del labio se saltean (SALTEO_MAX); 6 en el labio ya no se
# pueden saltear ni rodear y se niega: no se cruza cualquier cosa
Vh = np.c_[X.ravel(), Y.ravel(), np.where(R_ < 3.0, 4.0, np.where((R_ > 3.2) & (R_ < 3.4), -6.0, 0.0)).ravel()]
mh = munon(Vh, Fz, Msalta, z_)
ok(mh["ok"] and len(mh["salteados"]) == 3 and abs(len(mh["caras"]) - len(ml["caras"])) < 0.03 * len(ml["caras"]),
   "zanja de 6 mm (rodeo de más de 12): los 3 puntos del labio se saltean, se dicen y el muñón es el mismo",
   f"{len(mh.get('salteados', []))} salteados · {mh.get('motivo', '')[:60]}")
r_6 = np.full(len(t), 3.1)
r_6[40:46] = 3.5
mh6 = munon(Vh, Fz, np.c_[r_6 * np.cos(t), r_6 * np.sin(t), np.zeros(len(t))], z_)
ok(not mh6["ok"], "contraprueba: 6 puntos seguidos en el labio de la zanja honda (más de 3) se niegan", mh6.get("motivo", "")[:90])

# ══ puntos sueltos en OTRA superficie (11/12): la curva de Apex del 16 de 012 pasaba por el diente vecino, a décimas de
# mm en línea recta y a 23 mm por la malla. Analítico: una plaquita suelta 0,2 mm por encima del margen limpio; un punto
# de la curva sobre ella se saltea y se dice (la contraprueba de más de SALTEO_MAX seguidos es la de la zanja honda)
k0 = 60
cx, cy = Mlimpio[k0, 0], Mlimpio[k0, 1]
px = np.array([[cx - 0.3, cy - 0.3, 0.2], [cx + 0.3, cy - 0.3, 0.2], [cx + 0.3, cy + 0.3, 0.2], [cx - 0.3, cy + 0.3, 0.2]])
Vp = np.r_[Vz, px]
Fp = np.r_[Fz, len(Vz) + np.array([[0, 1, 2], [0, 2, 3]])]
Mp = Mlimpio.copy()
Mp[k0] = px[0]          # justo en una esquina de la plaquita: su vértice más cercano es de ella
rp = munon(Vp, Fp, Mp, z_)
ok(rp["ok"] and len(rp["salteados"]) == 1 and abs(len(rp["caras"]) - len(ml["caras"])) < 0.01 * len(ml["caras"]),
   "un punto de la curva sobre otra superficie: se saltea, se dice y el muñón es el mismo", f"{rp.get('salteados') or rp.get('motivo')}")
# ══ el eje inclinado: el puente 012 con el eje que buscó Apex (13° de la media). La cúspide del vecino caía adentro
# del margen visto por ese eje y la semilla (la cara más alta) se iba al vecino: la región salía 50 mm. Con el margen
# verdadero del 16, el muñón contra ese eje tiene que ser el mismo que contra el suyo
B16 = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos/012_16")
if os.path.isdir(B16):
    a16 = trimesh.load(os.path.join(B16, "arcada_preparada.stl"))
    v16 = json.load(open(os.path.join(B16, "verdad.json")))
    T16 = np.asarray(v16["margen_mm"], float)
    propio = munon(a16.vertices, a16.faces, T16, np.asarray(v16["marco_mundo_a_pieza"])[2, :3])
    incl = munon(a16.vertices, a16.faces, T16, [-0.074, -0.776, 0.627])
    com = len(np.intersect1d(incl.get("caras", []), propio["caras"])) / len(propio["caras"])
    ok(incl["ok"] and com > 0.99, "012_16 contra el eje inclinado 13°: el mismo muñón que contra el suyo (no se va al vecino)",
       f"{com:.3f} en común · {incl.get('motivo', '')[:80]}")

# ══ EL EJE COMÚN DESDE LOS MUÑONES (11/12), contra conos de valor conocido (5° por pared) ══════════════════════════
m0, M0 = cono(0)
e = eje_comun([(m0.vertices, m0.faces, M0)], [0, 0, 1.0])
ok(e["ok"] and e["giro_grados"] < 1e-6, "un cono derecho: el eje común es el suyo (giro 0)", f"{e.get('giro_grados')}")
m8, M8 = cono(8)
c_z = conicidad(m8.vertices, m8.faces, munon(m8.vertices, m8.faces, M8, [0, 0, 1.0])["caras"], M8, [0, 0, 1.0])
e8 = eje_comun([(m8.vertices, m8.faces, M8)], [0, 0, 1.0])
c_e = conicidad(m8.vertices, m8.faces, munon(m8.vertices, m8.faces, M8, e8["eje"])["caras"], M8, e8["eje"]) if e8["ok"] else {}
ok(c_z["retentivos"] > 0 and e8["ok"] and c_e.get("retentivos") == 0 and 3.0 - 1.5 <= e8["giro_grados"] <= 8.0 + 1e-6,
   "un cono inclinado 8° (retiene contra z): el eje común gira lo que hace falta y ya no retiene",
   f"giro {e8.get('giro_grados', 0):.1f}°, retentivos {c_z['retentivos']} → {c_e.get('retentivos')}")
mp, Mp = cono(4)
mn, Mn = cono(-4)
e44 = eje_comun([(mp.vertices, mp.faces, Mp), (mn.vertices, mn.faces, Mn)], [0, 0, 1.0])
ok(e44["ok"] and e44["giro_grados"] < 1e-6 and e44["retentiva_mm2"] < 1e-6,
   "dos pilares a ±4° (8° entre sí, 10° de conicidad total): z los saca a los dos sin retención", f"{e44.get('giro_grados')}")
mp9, Mp9 = cono(9)
mn9, Mn9 = cono(-9)
e99 = eje_comun([(mp9.vertices, mp9.faces, Mp9), (mn9.vertices, mn9.faces, Mn9)], [0, 0, 1.0])
ok(e99["ok"] and e99["retentiva_mm2"] > 0.5,
   "contraprueba: dos pilares a ±9° (18° entre sí, más que los 10° de conicidad) retienen con cualquier eje",
   f"{e99.get('retentiva_mm2', 0):.2f} mm² retentivos")

print()
print("Todo OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
