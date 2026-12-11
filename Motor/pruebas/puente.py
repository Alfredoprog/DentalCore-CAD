"""Pruebas de Motor/puente.py — python3 pruebas/puente.py

El área del conector decide si el puente se rompe, y un área mal medida no se ve: se mide contra formas de área
conocida. Un cilindro (πr², el de n lados con su fórmula exacta), una cintura de revolución con la sección mínima en un
lugar sabido, y la contraprueba: dos piezas que no se tocan tienen que dar «cortado», no un área.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from puente import BARRIDO_MM as BARRIDO, agrandar_conector, area_conector, base_sobre_encia, espesor_del_puente, medir_conectores, rendijas_por_conector  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


X = np.array([1.0, 0, 0])

# ══ 1. CILINDRO: πr² (el polígono de n lados: ½·n·r²·sen(2π/n)) ═══════════════════════════
n, r = 96, 1.7
cil = trimesh.creation.cylinder(radius=r, height=12.0, sections=n)
cil.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))   # eje a lo largo de x
exacta = 0.5 * n * r * r * np.sin(2 * np.pi / n)
a = area_conector(cil, [0, 0, 0], X)
ok(abs(a["minima_mm2"] - exacta) < 1e-3, "cilindro: el área es la del polígono", f"{a['minima_mm2']:.4f} vs {exacta:.4f}")
ok(not a["cortado"] and a["tramo_mm"] == [-1.5, 1.5], "cilindro: no está cortado y el tramo es el barrido entero")

# ══ 2. CINTURA: la mínima en x = 0,4 (r(x) = 1 + (x − 0,4)²) ═══════════════════════════════
xs = np.linspace(-2, 2, 161)
perfil = np.c_[1.0 + (xs - 0.4) ** 2, xs]          # (radio, altura) para `revolve`, eje z
cin = trimesh.creation.revolve(perfil, sections=128)
cin = trimesh.Trimesh(cin.vertices[:, [2, 0, 1]], cin.faces)                          # eje z → x
a = area_conector(cin, [0, 0, 0], X)
exacta = 0.5 * 128 * 1.0 * np.sin(2 * np.pi / 128)
ok(abs(a["en_mm"] - 0.4) < 0.051, "cintura: encuentra la sección mínima donde está", f"en {a['en_mm']:.2f} mm")
ok(abs(a["minima_mm2"] - exacta) < 0.02, "cintura: y su área", f"{a['minima_mm2']:.4f} vs {exacta:.4f}")

# ══ 3. OTRA UNIDAD EN EL MISMO PLANO NO SUMA ═══════════════════════════════════════════════
otro = trimesh.creation.cylinder(radius=1.0, height=12.0, sections=n)
otro.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
otro.apply_translation([0, 6.0, 0])
dos = trimesh.util.concatenate([cil, otro])
a = area_conector(dos, [0, 0, 0], X)
ok(abs(a["minima_mm2"] - 0.5 * n * r * r * np.sin(2 * np.pi / n)) < 1e-3,
   "con otra pieza cortada por el mismo plano, mide sólo el lazo del eje", f"{a['minima_mm2']:.3f}")

# ══ 4. CONTRAPRUEBA: DOS PIEZAS QUE NO SE TOCAN ═══════════════════════════════════════════
a1 = trimesh.creation.box([4, 4, 4]); a1.apply_translation([-2.6, 0, 0])
b1 = trimesh.creation.box([4, 4, 4]); b1.apply_translation([2.6, 0, 0])
sep = trimesh.util.concatenate([a1, b1])
a = area_conector(sep, [0, 0, 0], X)
ok(a["cortado"], "dos piezas separadas 1,2 mm: el conector da cortado")
med, av = medir_conectores(sep, [{"par": [14, 15], "centro": [0, 0, 0], "eje": X, "area_declarada_mm2": 9.0}])
ok(any("cortado" in x for x in av), "y medir_conectores lo avisa")

# ══ 4b. EL EJE SALE DEL MATERIAL EN LAS PUNTAS: SE MIDE EL TRAMO, NO LA PUNTA ═══════════════════════════════
# Un cilindro de 2 mm de largo (el conector) entre dos cajas corridas a un costado: a ±1,0 mm el eje sale del material
# (pasa por la «tronera»), y ahí un lazo chico de la caja no es el conector.
c2 = trimesh.creation.cylinder(radius=1.7, height=2.25, sections=n)   # tapas en ±1,125: ningún plano coincide con una
c2.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
ca = trimesh.creation.box([2, 6, 6]); ca.apply_translation([-2.0, 3.6, 0])
cb = trimesh.creation.box([2, 6, 6]); cb.apply_translation([2.0, 3.6, 0])
a = area_conector(trimesh.util.concatenate([c2, ca, cb]), [0, 0, 0], X)
ok(not a["cortado"] and a["tramo_mm"] == [-1.1, 1.1] and abs(a["minima_mm2"] - 0.5 * n * r * r * np.sin(2 * np.pi / n)) < 1e-3,
   "el tramo termina donde el eje sale del material, y la mínima es la del conector", f"tramo {a['tramo_mm']}")

# ══ 5. MÁS ANGOSTO QUE LO DECLARADO: AVISA; MÁS ANCHO: NO ══════════════════════════════════
med, av = medir_conectores(cil, [{"par": [14, 15], "centro": [0, 0, 0], "eje": X, "area_declarada_mm2": 12.0}])
ok(len(av) == 1 and "menos que" in av[0], "9,07 mm² contra 12 declarados: avisa", av[0] if av else "sin aviso")
med, av = medir_conectores(cil, [{"par": [14, 15], "centro": [0, 0, 0], "eje": X, "area_declarada_mm2": 9.0}])
ok(not av, "9,07 mm² contra 9 declarados: no avisa", f"{med[0]['minima_mm2']:.2f}")

# ══ 6. RENDIJAS: UNA ARISTA PLEGADA JUNTO AL CONECTOR SE CUENTA; LEJOS, NO; SOBRE UN PILAR, ES DEL PILAR ═════════
def cuentas(r):
    """Sólo las cuentas; `puntos_nuevas` (dónde están) se mira aparte."""
    return [{k: x[k] for k in ("nuevas", "de_pilares")} for x in r]


ok(cuentas(rendijas_por_conector(cil, [{"centro": [0, 0, 0]}])) == [{"nuevas": 0, "de_pilares": 0}], "cilindro: sin rendijas")
PLIEGUE = np.array([[0, 0, 0], [0, 1, 0], [1, 0.5, 0], [1, 0.5, 0.14]]) * 0.5   # dos caras dobladas ≈ 172°


def pliegue(en):
    return trimesh.Trimesh(PLIEGUE + en, [[0, 1, 2], [1, 0, 3]], process=False)


cerca, lejos = pliegue([0, 2.5, 0]), pliegue([5.5, 2.5, 0])
r = rendijas_por_conector(trimesh.util.concatenate([cil, cerca]), [{"centro": [0, 0, 0]}])
ok(cuentas(r) == [{"nuevas": 1, "de_pilares": 0}], "un pliegue a 2,5 mm del conector: 1 rendija de la fusión", str(r))
# y dice DÓNDE: la arista doblada del pliegue va de (0, 2,5, 0) a (0, 3, 0)
ok(np.allclose(r[0]["puntos_nuevas"], [[0, 2.75, 0]], atol=0.01), "y dice dónde está: en el medio de la arista doblada",
   str(r[0]["puntos_nuevas"]))
r = rendijas_por_conector(trimesh.util.concatenate([cil, lejos]), [{"centro": [0, 0, 0]}])
ok(cuentas(r) == [{"nuevas": 0, "de_pilares": 0}], "el mismo pliegue a 6 mm: no es del conector", str(r))
# contraprueba del origen: el mismo pliegue, pero la cáscara del pilar ya lo traía → no es de la fusión
r = rendijas_por_conector(trimesh.util.concatenate([cil, cerca]), [{"centro": [0, 0, 0]}], (cerca,))
ok(cuentas(r) == [{"nuevas": 0, "de_pilares": 1}], "si está sobre la cáscara de un pilar, es del pilar", str(r))
r = rendijas_por_conector(trimesh.util.concatenate([cil, cerca]), [{"centro": [0, 0, 0]}], (pliegue([0, 2.5, 0.2]),))
ok(cuentas(r) == [{"nuevas": 1, "de_pilares": 0}], "un pilar a 0,2 mm no se la lleva (tolerancia 0,03 mm)", str(r))

# ══ 7. LA BASE DEL PÓNTICO SOBRE UN REBORDE DE ALTURA CONOCIDA ═══════════════════════════════════════════════════
# La encía: un cilindro r = 4 acostado sobre x (arriba z = 4). El «póntico»: una caja de 6 × 1,2 mm con la base a una
# altura sabida sobre la cresta; su base está a |y| ≤ 0,6, así que la distancia al cilindro es ≈ la altura (0,045 mm
# menos en los bordes: √(16 − 0,36) = 3,955).
cres = trimesh.creation.cylinder(radius=4.0, height=30.0, sections=192)
cres.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
Z = np.array([0, 0, 1.0])


def caja_sobre(alto):
    c = trimesh.creation.box([6.0, 1.2, 3.0], trimesh.transformations.translation_matrix([0, 0, 4.0 + alto + 1.5]))
    return c.subdivide().subdivide()


med, av = base_sobre_encia(caja_sobre(0.3).vertices, caja_sobre(0.3).faces, cres.vertices, cres.faces, Z, [0, 0, 4], 11.0, 0.3)
ok(med["penetracion_max_mm"] == 0 and abs(med["separacion_mediana_mm"] - 0.3) < 0.03 and not av,
   "base a 0,3 mm con 0,3 pedidos: no se mete, mediana 0,3, sin avisos", f"{med['separacion_mediana_mm']:.3f}")
med, av = base_sobre_encia(caja_sobre(-0.2).vertices, caja_sobre(-0.2).faces, cres.vertices, cres.faces, Z, [0, 0, 4], 11.0, 0.0)
ok(abs(med["penetracion_max_mm"] - 0.2) < 0.01 and any("se mete" in x for x in av),
   "base metida 0,2 mm con 0 pedidos: lo mide y avisa", f"{med['penetracion_max_mm']:.3f}")
med, av = base_sobre_encia(caja_sobre(-0.2).vertices, caja_sobre(-0.2).faces, cres.vertices, cres.faces, Z, [0, 0, 4], 11.0, -0.3)
ok(not any("se mete" in x for x in av), "la misma, con 0,3 mm de compresión pedida: no avisa que se mete")
ok(any("no a los" in x for x in av), "pero sí que la separación no es la pedida (−0,2 contra −0,3)")


# ══ EL ESPESOR SOBRE EL PUENTE FUSIONADO ══
def _pilar(centro, r_int=4.0, r_ext=5.0, abolladura=0.0):
    """Una cáscara analítica: semiesfera externa de radio r_ext y semiesfera interna (intradós) de radio r_int, las dos
    abiertas en z = 0 (el margen es la circunferencia de radio r_int). Espesor exacto r_ext − r_int."""
    def semi(r):
        m = trimesh.creation.icosphere(subdivisions=4, radius=r)
        quedan = m.vertices[m.faces].mean(1)[:, 2] > 0.05
        h = trimesh.Trimesh(m.vertices, m.faces[quedan], process=True)
        return h
    e, i = semi(r_ext), semi(r_int)
    Ve = e.vertices.copy()
    if abolladura:
        cerca = np.linalg.norm(Ve - [r_ext, 0, 2.0], axis=1) < 1.5
        Ve[cerca] *= (r_ext - abolladura) / r_ext
    P = np.vstack([Ve, i.vertices]) + centro
    ext = np.r_[np.ones(len(Ve), bool), np.zeros(len(i.vertices), bool)]
    F = np.vstack([e.faces, i.faces + len(Ve)])
    return P, ext, F


A = _pilar([0, 0, 0])
c, av = espesor_del_puente(A[0], [A], 1.0, 0.5)
ok(abs(c["min_mm"] - 1.0) < 0.02 and c["bajo_minimo"] == 0 and not av, "semiesferas 4/5 mm: espesor 1,0 y aprueba con mínimo 1,0",
   f"{c['min_mm']:.3f}")
c, av = espesor_del_puente(A[0], [A], 1.2, 0.5)
ok(c["bajo_minimo"] > 0 and av and "pilar 1" in av[0], "contraprueba: con mínimo 1,2 no aprueba", av[0] if av else "")
B = _pilar([0, 0, 0], abolladura=0.4)
c, av = espesor_del_puente(B[0], [B], 1.0, 0.5)
ok(abs(c["min_mm"] - 0.6) < 0.05 and c["bajo_minimo"] > 0, "abollada 0,4 mm: baja a ~0,6", f"{c['min_mm']:.3f}")
bd = c.get("bajo_donde", {})
_bp = np.asarray(bd.get("puntos", []), float).reshape(-1, 3)
ok(0 < len(_bp) <= 20 and abs(min(bd["espesor_mm"]) - c["min_mm"]) < 1e-3 and min(bd["al_margen_mm"]) > 0.5 + 0.5
   and np.linalg.norm(_bp - [5, 0, 2], axis=1).max() < 2.0,
   "y dice dónde: los puntos bajos están en la abolladura, lejos del margen, el primero es el mínimo",
   f"{len(_bp)} puntos, al margen ≥ {min(bd.get('al_margen_mm', [0])):.2f} mm")
c0, _ = espesor_del_puente(A[0], [A], 1.0, 0.5)
ok("bajo_donde" not in c0, "contraprueba: sin puntos bajos no hay «bajo_donde»")
# dos pilares: la cara abollada del primero, ADENTRO de una pieza que la tapa (la fusión), ya no es cara: no cuenta
C = _pilar([12, 0, 0])
V2 = np.vstack([A[0], C[0]])
c, av = espesor_del_puente(V2, [A, C], 1.0, 0.5)
ok(c["bajo_minimo"] == 0 and len(c["por_pilar"]) == 2, "dos pilares sanos: aprueba y mide los dos")
c, av = espesor_del_puente(np.vstack([B[0], C[0]]), [B, C], 1.0, 0.5)
ok(c["bajo_minimo"] > 0 and all("pilar 1" in a for a in av), "la abolladura se atribuye al pilar 1", " | ".join(av))
c, av = espesor_del_puente(np.vstack([B[0][~np.r_[np.linalg.norm(B[0][B[1]] - [5, 0, 2], axis=1) < 1.6, np.zeros((~B[1]).sum(), bool)]], C[0]]),
                           [B, C], 1.0, 0.5)
ok(c["bajo_minimo"] == 0, "sin la cara abollada (quedó dentro del conector): aprueba")
c, av = espesor_del_puente(A[0], [A], 1.0, 0.5, oclusal=[0, 0, 1], incremento_oclusal_mm=0.3)
ok(c["bajo_minimo"] > 0, "con 0,3 mm más en el tercio oclusal, la semiesfera de 1,0 no alcanza arriba")
# ══ AGRANDAR EL CONECTOR HASTA EL ÁREA DEL MATERIAL ═══════════════════════════════════════════════════════════════
# La cintura de arriba (mínima π·1² en x = 0,4) llevada a 4,5 mm²: llega (y no se pasa más de 5 %), las puntas (x = ±2,
# pasado el tramo medido más la caída de 0,4) no se mueven, ninguna cara se da vuelta. Contraprueba: pedir menos de lo que ya tiene
# no cambia nada. Y entre dos cajas unidas por una barra fina, las cajas no se mueven
ag = agrandar_conector(cin, [0, 0, 0], X, 4.5)
Vg = ag["vertices"]
puntas = np.abs(cin.vertices[:, 0]) > 1.95
ok(ag["llega"] and 4.5 <= ag["despues_mm2"] <= 4.5 * 1.05 and float(np.abs(Vg[puntas] - cin.vertices[puntas]).max()) < 1e-9
   and ag["plegadas"] <= ag["plegadas_antes"],
   "agrandar la cintura de π a 4,5 mm²: llega sin pasarse 5 %, las puntas quietas y sin caras dadas vuelta",
   f"{ag['antes_mm2']:.3f} → {ag['despues_mm2']:.3f} mm², k {ag['factor']}, {ag['iteraciones']} vueltas, movió {ag['movido_max_mm']:.3f}")
ag2 = agrandar_conector(cin, [0, 0, 0], X, 2.0)
ok(ag2["iteraciones"] == 0 and np.array_equal(ag2["vertices"], np.asarray(cin.vertices)),
   "contraprueba: si ya tiene más de lo pedido, no se toca")
# HACIA GINGIVAL: la misma cintura con `oclusal` = +z. El techo de la sección (lo que mira al antagonista, z máximo en
# x = 0,4) queda donde estaba y el piso baja; contraprueba: sin `oclusal` el techo sube
_sel = np.abs(cin.vertices[:, 0] - 0.4) < 0.026
_techo = float(cin.vertices[_sel, 2].max())
agg = agrandar_conector(cin, [0, 0, 0], X, 4.5, oclusal=[0, 0, 1])
agp = agrandar_conector(cin, [0, 0, 0], X, 4.5)
_t_g, _t_p = float(agg["vertices"][_sel, 2].max()), float(agp["vertices"][_sel, 2].max())
_p_g = float(agg["vertices"][_sel, 2].min())
ok(agg["llega"] and abs(_t_g - _techo) < 0.01 and _t_p > _techo + 0.1 and _p_g < -_techo - 0.2,
   "hacia gingival: el techo del conector queda donde estaba y crece hacia abajo; sin `oclusal` el techo sube",
   f"techo {_techo:.3f} → {_t_g:.3f} (parejo {_t_p:.3f}) · piso {-_techo:.3f} → {_p_g:.3f}")
# dos «coronas» de radio 3 unidas por una barra de radio 0,9 (cuerpo de revolución con el escalón en x = ±2)
_xs = np.r_[np.linspace(-5.5, -2.0, 36), np.linspace(-2.0, 2.0, 81), np.linspace(2.0, 5.5, 36)]
_r = np.where(np.abs(_xs) > 2.0 - 1e-9, 3.0, 0.9)
_r[35], _r[36], _r[116], _r[117] = 3.0, 0.9, 0.9, 3.0
cb = trimesh.creation.revolve(np.c_[_r, _xs], sections=96)
cb = trimesh.Trimesh(cb.vertices[:, [2, 0, 1]], cb.faces)
ab = agrandar_conector(cb, [0, 0, 0], X, 4.0)
lejos = np.abs(cb.vertices[:, 0]) > 1.9 + 1e-6
ok(ab["llega"] and float(np.abs(ab["vertices"][lejos] - cb.vertices[lejos]).max()) < 1e-9 and ab["plegadas"] <= ab["plegadas_antes"],
   "dos cuerpos unidos por una barra de Ø1,8: la barra llega a 4 mm² y nada pasado el tramo y su caída se mueve",
   f"{ab['antes_mm2']:.3f} → {ab['despues_mm2']:.3f} mm², movió {ab['movido_max_mm']:.3f}")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
