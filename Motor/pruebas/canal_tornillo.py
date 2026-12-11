"""Pruebas de Motor/canal_tornillo.py — python3 pruebas/canal_tornillo.py

Contra un tubo (corona de pared conocida con un canal recto): radio interno 1,2 y externo 3 → atraviesa, radio 1,2,
pared 1,8. Contrapruebas: un cilindro macizo no atraviesa; un eje corrido 0,5 mm tampoco; con el material pidiendo 2 mm
la pared de 1,8 no aprueba. Y un tubo con el canal corrido hacia un lado: la pared mínima es la del lado fino.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from canal_tornillo import caras_de_intrados, en_canal, medir  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


tubo = trimesh.creation.annulus(r_min=1.2, r_max=3.0, height=6.0, sections=256)
r = medir(tubo.vertices, tubo.faces, [0, 0, 0], [0, 0, 1], 2.4, espesor_minimo_mm=1.0, oclusal=[0, 0, 1])
ok(r["aprueba"] and r["atraviesa"] and abs(r["radio_min_mm"] - 1.2) < 1e-3, "tubo: atraviesa y el radio es 1,2",
   f"{r.get('radio_min_mm')} · {r['avisos']}")
ok(abs(r["pared_min_mm"] - 1.8) < 0.01, "y la pared alrededor es 1,8 (3 − 1,2)", f"{r['pared_min_mm']:.4f}")
ok(abs(r["salida"][2] - 3.0) < 1e-6 and r["angulo_con_insercion_grados"] < 1e-6, "sale arriba (z = 3), sobre el eje de inserción")
r2 = medir(tubo.vertices, tubo.faces, [0, 0, 0], [0, 0, 1], 2.4, espesor_minimo_mm=2.0)
ok(not r2["aprueba"] and any("pared" in a for a in r2["avisos"]), "contraprueba: con el material pidiendo 2 mm, la pared de 1,8 no aprueba")
maciza = trimesh.creation.cylinder(radius=3.0, height=6.0, sections=128)
r3 = medir(maciza.vertices, maciza.faces, [0, 0, 0], [0, 0, 1], 2.4)
ok(not r3["atraviesa"] and not r3["aprueba"], "contraprueba: un cilindro macizo no atraviesa", str(r3["avisos"]))
r4 = medir(tubo.vertices, tubo.faces, [0.5, 0, 0], [0, 0, 1], 2.4)
ok(not r4["atraviesa"], "contraprueba: con el eje corrido 0,5 mm del canal, el destornillador toca", f"{r4['rayos_que_tocan']} rayos")
# canal corrido 1 mm hacia +x en un cilindro de radio 3: del lado +x la pared es 3 − 1 − 1,2 = 0,8
corrido = trimesh.creation.annulus(r_min=1.2, r_max=3.0, height=6.0, sections=256)
# un tubo excéntrico: los vértices de la cara externa se corren −1 en x (así el agujero queda a +1 del centro externo)
V = corrido.vertices.copy()
externa = np.linalg.norm(V[:, :2], axis=1) > 2.0
V[externa, 0] -= 1.0
r5 = medir(V, corrido.faces, [0, 0, 0], [0, 0, 1], 2.4, espesor_minimo_mm=1.0)
ok(abs(r5["pared_min_mm"] - 0.8) < 0.02 and r5["pared_min_en"][0] > 0 and not r5["aprueba"],
   "canal excéntrico: la pared mínima es la del lado fino (0,8) y no aprueba con 1 mm", f"{r5['pared_min_mm']:.4f} en x = {r5['pared_min_en'][0]:.2f}")

# con un intradós: el tubo con su cara de adentro marcada como intradós (externos = 0) y una «pared» interna a 0,3 mm del
# canal. Sin las marcas la pared mínima es 0,3 (contra el intradós); con ellas, la de la cara externa (1,8).
_ext = (np.linalg.norm(tubo.vertices[:, :2], axis=1) > 2.0).astype(np.uint8)
_cil = trimesh.creation.annulus(r_min=1.5, r_max=1.6, height=8.0, sections=256)   # (los vértices de la pared del tubo están en z = ±3)
_V = np.vstack([tubo.vertices, _cil.vertices])
_F = np.vstack([tubo.faces, _cil.faces + len(tubo.vertices)])
_e = np.r_[_ext, np.zeros(len(_cil.vertices), np.uint8)]
r7 = medir(_V, _F, [0, 0, 0], [0, 0, 1], 2.4)
r8 = medir(_V, _F, [0, 0, 0], [0, 0, 1], 2.4, externos=_e)
ok(abs(r7["pared_min_mm"] - 0.3) < 0.01 and abs(r8["pared_min_mm"] - 1.8) < 0.01,
   "con las marcas de la cáscara la pared se mide contra la cara externa, no contra el intradós",
   f"sin marcas {r7['pared_min_mm']:.3f} · con marcas {r8['pared_min_mm']:.3f}")

# EL ESPESOR CONTRA EL INTRADÓS NO CUENTA LA PARED DEL CANAL. Un vaso: cilindro macizo de radio 4 y alto 8 con un hueco
# (el intradós, radio 2 y hasta z = 4, marcado como no externo) y un canal de radio 1,15 desde el techo del hueco hasta
# arriba, marcado TAMBIÉN como no externo, como lo marca la chimenea de Apex. El espesor de la tapa (z de 4 a 8) es 4;
# medido contra «todo lo no externo», el punto de la cara de arriba junto al canal da casi 0 (la pared del canal)
import trimesh as _tm  # noqa: E402
_afuera = _tm.creation.cylinder(radius=4.0, height=8.0, sections=128)
_afuera.apply_translation([0, 0, 4.0])
_hueco = _tm.creation.cylinder(radius=2.0, height=4.0, sections=128)
_hueco.apply_translation([0, 0, 2.0])
_tun = _tm.creation.cylinder(radius=1.15, height=4.0, sections=128)
_tun.apply_translation([0, 0, 6.0])
_Vv = np.vstack([_afuera.vertices, _hueco.vertices, _tun.vertices])
_Fv = np.vstack([_afuera.faces, _hueco.faces + len(_afuera.vertices), _tun.faces + len(_afuera.vertices) + len(_hueco.vertices)])
_ev = np.r_[np.ones(len(_afuera.vertices), bool), np.zeros(len(_hueco.vertices) + len(_tun.vertices), bool)]
_cv = en_canal(_Vv, [0, 0, 0], [0, 0, 1], 2.3)
# puntos de la cara de arriba entre el canal y el borde del hueco (r de 1,3 a 1,9): ahí la tapa mide 4 hasta el techo
_arriba = np.column_stack([np.linspace(1.3, 1.9, 7), np.zeros(7), np.full(7, 8.0)])
_d_con = _tm.proximity.closest_point(_tm.Trimesh(_Vv, caras_de_intrados(_Fv, _ev, _cv), process=False), _arriba)[1]
_d_sin = _tm.proximity.closest_point(_tm.Trimesh(_Vv, caras_de_intrados(_Fv, _ev), process=False), _arriba)[1]
ok(abs(float(_d_con.min()) - 4.0) < 0.01 and float(_d_sin.min()) < 1.0,
   "el espesor de la tapa contra el intradós es 4 sin la pared del canal; contándola, la pared lo baja (contraprueba)",
   f"sin la pared {float(_d_con.min()):.3f} · con la pared {float(_d_sin.min()):.3f}")

# la chimenea de Apex sobre una esfera de radio 5 (la escribe `Geometria/examples/chimenea_stl.rs`): la pared contra la
# cara axial más cercana es √(25 − a²) − 1,15 en la altura a del vértice; donde la cara es oclusal (cerca de los polos) no
# se cuenta. Corre si el ejemplo está compilado (`cargo build --release --example chimenea_stl` en Geometria/).
import subprocess  # noqa: E402
import tempfile  # noqa: E402
BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                   "Geometria", "target", "release", "examples", "chimenea_stl")
if not os.path.exists(BIN):
    print(f"SIN EL EJEMPLO: no está {BIN} — no corre la prueba de la chimenea de Apex")
else:
    _t = tempfile.mkdtemp()
    trimesh.creation.icosphere(subdivisions=5, radius=5.0).export(os.path.join(_t, "esfera.stl"))
    subprocess.run([BIN, os.path.join(_t, "esfera.stl"), os.path.join(_t, "canal.stl"), "0", "0", "-6", "0", "0", "1", "1.15"],
                   check=True, capture_output=True)
    e = trimesh.load(os.path.join(_t, "canal.stl"))
    ok(e.is_watertight, "la chimenea de Apex deja la esfera estanca")
    r6 = medir(e.vertices, e.faces, [0, 0, -6], [0, 0, 1], 2.3, espesor_minimo_mm=1.0)
    # lo esperado: sobre los vértices de la pared cuyo rayo horizontal llega a la esfera donde su normal está a más de 45°
    # del eje (|z| < 5·cos 45°)
    rho = np.linalg.norm(e.vertices[:, :2], axis=1)
    zp = e.vertices[np.abs(rho - 1.15) <= 0.06, 2]
    zp = zp[np.abs(zp) < 5 * np.cos(np.radians(45))]
    esperado = float(np.min(np.sqrt(25 - zp ** 2) - 1.15))
    ok(r6["atraviesa"] and abs(r6["radio_min_mm"] - 1.15) < 0.01 and abs(r6["pared_min_mm"] - esperado) < 0.02,
       "la chimenea de Apex sobre la esfera: atraviesa, radio 1,15 y la pared axial es √(25 − z²) − 1,15",
       f"radio {r6['radio_min_mm']:.4f} · pared {r6['pared_min_mm']:.3f} (esperado {esperado:.3f})")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
