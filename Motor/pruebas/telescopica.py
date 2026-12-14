"""Pruebas de telescopica.py — python3 pruebas/telescopica.py

1. Contra un muñón de valor conocido: raíz de radio 3,5, hombro horizontal en z = 0 hasta radio 2,7 y pared que
   converge 6° hasta z = 5 (techo plano); margen = el borde del hombro. Primaria de 2° por pared, collar 0,5, hombro
   0,45, alto 6, cemento 0,03; secundaria con 0,03 / 0,05 de espacio y 0,4 de espesor. Todo lo medido se calcula a mano.
2. Contrapruebas: conicidad 0 mide 0; espacio radial 0 mide 0; hombro grande adelgaza la pared y avisa; secundaria más
   gruesa que el hombro sobresale y avisa; conicidad fuera del rango del material avisa; pared corta avisa; un vecino
   pegado avisa; sin fuente no se diseña.
3. Caso real: el banco (figshare 26965903, CC BY 4.0), puente 012: pilares 14 y 16 con el eje común. Las dos primarias
   cerradas, de una pieza, con la conicidad pedida contra el MISMO eje, y nada dentro del diente.
"""
import json
import os
import sys
import time

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from telescopica import Criterios, Primaria, Secundaria, disenar  # noqa: E402

fallos = 0
BANCO = "medidas de banco de prueba, NO clínicas"


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def revolucion(perfil, n=240):
    """Superficie de revolución cerrada de un perfil (r, z) que empieza y termina en el eje."""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    anillos = perfil[1:-1]
    V = [[0, 0, perfil[0][1]]] + [[r * np.cos(a), r * np.sin(a), z] for r, z in anillos for a in t] + [[0, 0, perfil[-1][1]]]
    F, m = [], len(anillos)
    for j in range(n):
        F.append([0, 1 + (j + 1) % n, 1 + j])
    for i in range(m - 1):
        for j in range(n):
            a, b = 1 + i * n + j, 1 + i * n + (j + 1) % n
            F += [[a, b, b + n], [a, b + n, a + n]]
    tope = len(V) - 1
    for j in range(n):
        F.append([tope, 1 + (m - 1) * n + j, 1 + (m - 1) * n + (j + 1) % n])
    malla = trimesh.Trimesh(np.array(V, float), np.array(F), process=True)
    trimesh.repair.fix_normals(malla)
    return malla


TAN6, TAN2 = np.tan(np.radians(6)), np.tan(np.radians(2))
r_top = 2.7 - 5 * TAN6
diente = revolucion([(0, -6), (3.5, -6), (3.5, 0), (2.7, 0)] + [(2.7 - z * TAN6, z) for z in np.linspace(0.25, 5, 20)]
                    + [(0, 5)])
diente = diente.subdivide_to_size(0.3)
t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
MARGEN = np.c_[3.5 * np.cos(t), 3.5 * np.sin(t), np.zeros_like(t)]
EJE = [0, 0, 1]
CRIT = Criterios(0.3, 4.0, 1.0, 4.0, BANCO)


def correr(malla=diente, pri=None, sec=None, crit=CRIT):
    pri = pri or Primaria(0.03, 6.0, 2.0, 0.5, 0.45, BANCO)
    sec = sec or Secundaria(0.03, 0.05, 0.4, BANCO)
    t0 = time.time()
    r = disenar(malla.vertices, malla.faces, MARGEN, pri, sec, crit, eje=EJE)
    print(f"  (diseño en {time.time() - t0:.0f} s)")
    return r


# ══ PARTE 1 — el muñón de valor conocido ═════════════════════════════════════════════════
r = correr()
m = r["medidas"]
print(" ", {k: v for k, v in m.items() if k != "fuentes"})
ok(abs(m["conicidad_grados"] - 2.0) <= 0.05, "conicidad de la pared: 2°", m["conicidad_grados"])
ok(abs(m["alto_retentivo_mm"] - 5.5) <= 0.06, "alto de la pared fresada: 6 − 0,5 de collar = 5,5", m["alto_retentivo_mm"])
# la pared más fina, 0,3 mm arriba del collar: (3,5 − 0,45 − 0,8·tan2°) − (2,7 − 0,8·tan6°) − 0,03
esperado = (3.5 - 0.45 - 0.8 * TAN2) - (2.7 - 0.8 * TAN6) - 0.03
# a lo largo de la normal del cono de 6° (×cos 6°) y con el margen de 120 lados inscripto (−0,0012)
esperado = ((3.5 - 0.45 - 0.8 * TAN2) - (2.7 - 0.8 * TAN6)) * np.cos(np.radians(6)) - 0.03
ok(abs(m["espesor_primaria_pared_mm"] - esperado) <= 0.01, f"espesor de la pared de la primaria: {esperado:.3f}",
   m["espesor_primaria_pared_mm"])
ok(abs(m["espesor_primaria_oclusal_mm"] - 0.97) <= 0.01, "espesor oclusal: 6 − 5 − 0,03 = 0,97",
   m["espesor_primaria_oclusal_mm"])
ok(abs(m["cemento_minimo_mm"] - 0.03) <= 0.02, "cemento real 0,03", m["cemento_minimo_mm"])
ok(abs(m["espesor_secundaria_mm"] - 0.4) <= 0.01, "espesor de la secundaria en la pared: 0,4", m["espesor_secundaria_mm"])
ok(abs(m["espesor_secundaria_oclusal_mm"] - 0.4) <= 0.01, "espesor de la secundaria arriba: 0,4",
   m["espesor_secundaria_oclusal_mm"])
ok(abs(m["espacio_radial_mm"] - 0.03) <= 0.01, "espacio radial 0,03", m["espacio_radial_mm"])
ok(abs(m["espacio_oclusal_mm"] - 0.05) <= 0.01, "espacio oclusal 0,05", m["espacio_oclusal_mm"])
# el escalón, donde termina el collar (z = 0,5): 0,45 − 0,03 − 0,4 + 0,5·tan2° = +0,037 (la secundaria apenas adentro)
ok(abs(m["escalon_mm"] - (0.02 + 0.5 * TAN2)) <= 0.03, "escalón contra el collar: +0,037 (adentro)", m["escalon_mm"])
ok(m["cerradas"] and m["piezas"] == [1, 1], "las dos coronas cerradas y de una pieza", m["piezas"])
ok(r["aprueba"] and not r["avisos"], "aprueba sin avisos", r["avisos"])
Vp = r["primaria"][0]
rp = np.linalg.norm(Vp[:, :2], axis=1)
ok(Vp[:, 2].min() > -0.1, "la primaria no baja del margen", round(float(Vp[:, 2].min()), 3))
ok(rp.max() <= 3.5 + 0.06, "la primaria no sale del contorno del diente", round(float(rp.max()), 3))

# ══ PARTE 2 — contrapruebas ══════════════════════════════════════════════════════════════
r0 = correr(pri=Primaria(0.03, 6.0, 0.0, 0.5, 0.45, BANCO), crit=Criterios(0.3, 4.0, 0.0, 4.0, BANCO))
ok(abs(r0["medidas"]["conicidad_grados"]) <= 0.15, "conicidad 0 mide 0", r0["medidas"]["conicidad_grados"])
r0 = correr(sec=Secundaria(0.0, 0.05, 0.4, BANCO))
ok(abs(r0["medidas"]["espacio_radial_mm"]) <= 0.02, "espacio radial 0 mide 0", r0["medidas"]["espacio_radial_mm"])
r0 = correr(pri=Primaria(0.03, 6.0, 2.0, 0.5, 0.7, BANCO), sec=Secundaria(0.03, 0.05, 0.6, BANCO))
ok(any("pared de la primaria" in a for a in r0["avisos"]) and r0["medidas"]["espesor_primaria_pared_mm"] < 0.15,
   "hombro de 0,7: la pared baja a ~0,13 y avisa", r0["medidas"]["espesor_primaria_pared_mm"])
r0 = correr(sec=Secundaria(0.03, 0.05, 0.6, BANCO))
ok(any("sobresale" in a for a in r0["avisos"]) and abs(r0["medidas"]["escalon_mm"] + 0.18 - 0.5 * TAN2) <= 0.03,
   "secundaria de 0,6 sobre hombro de 0,45: sobresale 0,16 y avisa", r0["medidas"]["escalon_mm"])
r0 = correr(pri=Primaria(0.03, 6.0, 6.0, 0.5, 0.45, BANCO))
ok(any("converge" in a for a in r0["avisos"]) and abs(r0["medidas"]["conicidad_grados"] - 6.0) <= 0.2,
   "6° con el rango 1–4° del material: avisa", r0["medidas"]["conicidad_grados"])
r0 = correr(pri=Primaria(0.03, 4.0, 2.0, 0.5, 0.45, BANCO))
ok(any("pared fresada" in a for a in r0["avisos"]) and abs(r0["medidas"]["alto_retentivo_mm"] - 3.5) <= 0.06,
   "alto 4: la pared mide 3,5 y avisa", r0["medidas"]["alto_retentivo_mm"])
vecino = trimesh.creation.box(extents=[3, 6, 6])
vecino.apply_translation([3.5 + 0.2 + 1.5, 0, 3])          # su cara a 0,2 del contorno
con_vecino = trimesh.util.concatenate([diente, vecino])
r0 = correr(malla=con_vecino, sec=Secundaria(0.03, 0.05, 0.72, BANCO))
ok(any("se mete en el escaneo" in a for a in r0["avisos"]), "un vecino a 0,2 mm y la secundaria saliendo 0,3: avisa",
   r0["medidas"]["secundaria_toca_escaneo"])
r0 = correr(malla=con_vecino)
ok(r0["medidas"]["secundaria_toca_escaneo"] == 0, "con la secundaria al ras, el mismo vecino no se toca",
   r0["medidas"]["secundaria_toca_escaneo"])
for f in ("", "valor supuesto"):
    for arma in (lambda: Primaria(0.03, 6, 2, 0.5, 0.45, f), lambda: Secundaria(0.03, 0.05, 0.4, f),
                 lambda: Criterios(0.3, 4, 1, 4, f)):
        try:
            arma().verificar()
            ok(False, f"sin fuente ({f!r}) no se diseña")
        except ValueError:
            pass
ok(True, "sin fuente («» y «valor supuesto») no se diseña: primaria, secundaria y criterios")

# ══ PARTE 3 — caso real: el banco, puente 012 con eje común ═════════════════════════════
P = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/puentes/012_14-15-16")
if os.path.isdir(P):
    v = json.load(open(f"{P}/verdad.json"))
    eje = np.asarray(v["eje_comun"]["vector"], float)
    real = trimesh.load(f"{P}/arcada_superior_preparada.stl", process=True)
    for fdi in ("14", "16"):
        M = np.asarray(v["pilares"][fdi]["margen_mm"], float)
        t0 = time.time()
        r = disenar(real.vertices, real.faces, M, Primaria(0.03, 6.0, 2.0, 0.5, 0.45, BANCO),
                    Secundaria(0.03, 0.05, 0.4, BANCO), CRIT, eje=eje)
        m = r["medidas"]
        print(f"  {fdi} ({time.time() - t0:.0f} s):", {k: m[k] for k in m if k not in ("fuentes", "eje")}, r["avisos"])
        ok(m["cerradas"] and m["piezas"] == [1, 1], f"{fdi}: las dos coronas cerradas y de una pieza", m["piezas"])
        ok(abs(m["conicidad_grados"] - 2.0) <= 0.3, f"{fdi}: la pared converge 2° contra el eje común",
           m["conicidad_grados"])
        ok(abs(m["cemento_minimo_mm"] - 0.03) <= 0.02, f"{fdi}: cemento real 0,03", m["cemento_minimo_mm"])
        # nada de la primaria dentro del diente: la normal de los vértices filtra, la superficie exacta confirma
        Vp, Fp = r["primaria"]
        Q = np.asarray(trimesh.Trimesh(Vp, Fp).sample(20000))
        from scipy.spatial import cKDTree
        dd, j = cKDTree(real.vertices).query(Q)
        sospecha = (((Q - real.vertices[j]) * real.vertex_normals[j]).sum(1) < 0) & (dd > 0.02)
        c = M.mean(0)
        cerca = real.submesh([np.nonzero(np.linalg.norm(real.triangles_center - c, axis=1) < 10)[0]], append=True)
        hondo = trimesh.proximity.ProximityQuery(cerca).signed_distance(Q[sospecha]) if sospecha.any() else np.zeros(0)
        # la distancia con signo en un recorte ABIERTO erra el lado junto a la encía (0,14 «adentro» que la cara más
        # cercana de la malla entera da afuera, 13/12): adentro es lo que las dos dan adentro
        if sospecha.any():
            cp, _, tri = trimesh.proximity.closest_point(real, Q[sospecha])
            lado = ((Q[sospecha] - cp) * real.face_normals[tri]).sum(1)
            adentro = (hondo > 0) & (lado < 0)
        else:
            adentro = np.zeros(0, bool)
        # en el borde del margen la primaria apoya en el diente (la película de cemento): se cuenta lo que ENTRA
        ok(int(adentro.sum()) == 0, f"{fdi}: nada de la primaria dentro del diente",
           f"{int(sospecha.sum())} sospechosos, {int(adentro.sum())} adentro"
           + (f" (hasta {hondo[adentro].max():.3f})" if adentro.any() else ""))
else:
    print("SALTO caso real: no está el banco")

print("\nTODO OK" if not fallos else f"\n{fallos} FALLAS")
sys.exit(1 if fallos else 0)
