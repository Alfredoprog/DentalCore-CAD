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
from puente import separar_coincidentes, SOLDADURA_FUSION_MM, BARRIDO_MM as BARRIDO, agrandar_conector, area_conector, base_sobre_encia, espesor_del_puente, medir_conectores, rendijas_por_conector, unir_pilares  # noqa: E402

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

# ── unir_pilares: dos «coronas» analíticas (esfera de 5 mm con una cavidad de 3 mm, la cavidad = el intradós) ──
def cascara(c, r_cav=3.0):
    ext = trimesh.creation.icosphere(subdivisions=4, radius=5.0); ext.apply_translation(c)
    cav = trimesh.creation.icosphere(subdivisions=3, radius=r_cav); cav.apply_translation(c); cav.invert()
    m = trimesh.util.concatenate([ext, cav])
    return m.vertices, m.faces, np.r_[np.ones(len(ext.vertices), bool), np.zeros(len(cav.vertices), bool)]


A_, B_ = cascara([0, 0, 0]), cascara([9.4, 0, 0])                  # las paredes externas se meten 0,6 mm una en la otra
up = unir_pilares(*A_, *B_)
lente = 2 * np.pi * 0.3 ** 2 * (3 * 5.0 - 0.3) / 3                   # dos casquetes esféricos de 0,3 mm de alto
ok(up["aprueba"] and up["estanca"] and all(x["movido_max_mm"] < 1e-5 for x in up["intrados"]),
   "dos pilares solapados 0,6 mm: la unión es estanca y ningún vértice del intradós se mueve",
   f"intradós {[round(x['movido_max_mm'] * 1000, 4) for x in up['intrados']]} µm")
ok(abs(up["solape_mm3"] - lente) / lente < 0.05, "el solape medido es el de la lente analítica (±5 %, la esfera es poliédrica)",
   f"{up['solape_mm3']:.3f} vs {lente:.3f} mm³")
ok(int(np.sum(np.asarray(up["externos"]) == 0)) == int((~A_[2]).sum() + (~B_[2]).sum()),
   "los vértices del intradós de los dos siguen marcados como intradós en la unión")
ok(abs(up["conector"]["centro"][0] - 4.7) < 0.05 and abs(up["conector"]["eje"][0] - 1) < 1e-6,
   "el conector queda en el medio del solape y su eje va de un pilar al otro", f"centro x {up['conector']['centro'][0]:.3f}")
# la pared de cada uno entra 1 mm en el hueco del muñón del otro (márgenes más cerca que dos espesores): se recorta
# justo eso y los dos intradós quedan exactos; adentro de los huecos no queda material
C_ = cascara([7.0, 0, 0])
uc = unir_pilares(*A_, *C_)
rc = trimesh.Trimesh(np.asarray(uc["posiciones"]).reshape(-1, 3), np.asarray(uc["indices"]).reshape(-1, 3), process=False)
adentro = rc.contains([[2.5, 0, 0], [4.5, 0, 0]])
# lo de cada pared que cae en el hueco del otro: la lente entre la esfera externa (5) y el hueco (3) a 7 mm (las dos
# cavidades no se tocan), Weisstein, MathWorld «Sphere-Sphere Intersection»; una por pilar
r1, r2, d_ = 3.0, 5.0, 7.0
casquete = 2 * np.pi * (r1 + r2 - d_) ** 2 * (d_ ** 2 + 2 * d_ * r2 - 3 * r2 ** 2 + 2 * d_ * r1 + 6 * r1 * r2 - 3 * r1 ** 2) / (12 * d_)
ok(uc["aprueba"] and all(x["movido_max_mm"] < 1e-5 for x in uc["intrados"]) and not adentro.any(),
   "las paredes que entran en el hueco del muñón vecino se recortan: intradós exactos y nada adentro de los huecos",
   f"intradós {[round(x['movido_max_mm'] * 1000, 4) for x in uc['intrados']]} µm, adentro {adentro.tolist()}")
ok(abs(uc["recortado_mm3"] - casquete) / casquete < 0.05, "lo recortado es lo que cada pared metía en el hueco del otro: dos lentes analíticas (±5 %)",
   f"{uc['recortado_mm3']:.2f} vs {casquete:.2f} mm³")
# contraprueba: sin restar los huecos, la unión sí los rellena (el intradós se movería): lo que hace el recorte es real
import manifold3d as _mf  # noqa: E402
_M = lambda t: _mf.Manifold(_mf.Mesh(vert_properties=np.asarray(t[0], np.float32), tri_verts=np.asarray(t[1], np.uint32)))  # noqa: E731
_sin = trimesh.Trimesh(*(lambda m: (np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts)))((_M(A_) + _M(C_)).to_mesh()), process=False)
ok(bool(_sin.contains([[2.5, 0, 0]])[0]), "contraprueba: sin restar los huecos, la unión deja material adentro del hueco del muñón")
# contraprueba: dos muñones en el mismo lugar (los huecos se tocan) se niega
ud = unir_pilares(*A_, *cascara([5.0, 0, 0]))
ok(not ud["aprueba"] and any("huecos de los dos muñones" in x for x in ud["avisos"]),
   "contraprueba: si los huecos de los dos muñones se tocan, se niega", " · ".join(ud["avisos"])[:80])
# contraprueba: sin solape no hay nada que unir
ok(not unir_pilares(*A_, *cascara([10.5, 0, 0]))["aprueba"], "contraprueba: dos pilares que no se tocan no se unen")
# y una malla abierta no se acepta como sólido
try:
    unir_pilares(A_[0], A_[1][:-5], A_[2], *B_)
    ok(False, "una malla abierta tendría que negarse")
except ValueError as e:
    ok("no es un sólido cerrado" in str(e), "una malla abierta se niega antes de unir")



# ── separar_coincidentes: dos tetraedros que comparten una arista con vértices DISTINTOS en el mismo lugar (lo que deja
# la unión booleana en un pellizco). Soldados a la tolerancia de la fusión, esa arista queda con 4 caras (no-manifold).
def _no_manifold(V, F, tol):
    m = trimesh.Trimesh(np.asarray(V), np.asarray(F), process=False)
    m.merge_vertices(digits_vertex=int(round(-np.log10(tol))))
    _, c = np.unique(np.sort(m.edges, 1), axis=0, return_counts=True)
    return int((c > 2).sum())
T1 = np.array([[0, 0, 0], [1, 0, 0], [0.3, 1, 0], [0.3, 0.3, 1]], float)
T2 = np.array([[0, 0, 0], [1, 0, 0], [0.7, -1, 0], [0.7, -0.3, -1]], float)
Ft = np.array([[0, 2, 1], [0, 1, 3], [1, 2, 3], [0, 3, 2]])
Vt, Fp = np.r_[T1, T2], np.r_[Ft, Ft + 4]
ok(_no_manifold(Vt, Fp, SOLDADURA_FUSION_MM) == 1, "contraprueba: soldados a la tolerancia de la fusión, la arista compartida queda no-manifold")
Vs, n, mov, quedan = separar_coincidentes(Vt, Fp)
ok(n == 4 and quedan == 0 and _no_manifold(Vs, Fp, SOLDADURA_FUSION_MM) == 0 and mov < 10 * SOLDADURA_FUSION_MM,
   "separar_coincidentes corre las 4 copias (< 1 µm), ningún par queda bajo la tolerancia y la soldadura ya no arma no-manifold",
   f"{n} corridos, máx {mov * 1000:.3f} µm, quedan {quedan}")
ok(np.allclose(Vs[[2, 3, 6, 7]], Vt[[2, 3, 6, 7]]), "los vértices sin copia no se mueven")
_d = np.linalg.norm(Vs[[0, 1]] - Vs[[4, 5]], axis=1)
ok((_d >= 3 * SOLDADURA_FUSION_MM).all() and (Vs[[0, 1], 1] > Vs[[4, 5], 1]).all(),
   "cada copia se aleja de la otra hacia su propia hoja (T1 hacia +y, T2 hacia −y), a ≥ 3 veces la soldadura",
   f"separadas {np.round(_d * 1000, 3).tolist()} µm")

# pedazos: la cáscara analítica (esfera + cavidad) es UN sólido aunque sean dos superficies; un sólido suelto al lado
# (B = la cáscara que se solapa + una esfera a 30 mm) deja la unión en dos pedazos y se niega
ok(up["pedazos"] == 1, "la cáscara con su cavidad cuenta como un pedazo (la cavidad tiene volumen negativo)", f"{up['pedazos']}")
_suelta = trimesh.creation.icosphere(subdivisions=2, radius=1.0); _suelta.apply_translation([40, 0, 0])
_B2 = (np.r_[B_[0], _suelta.vertices], np.r_[B_[1], _suelta.faces + len(B_[0])], np.r_[B_[2], np.ones(len(_suelta.vertices), bool)])
u2 = unir_pilares(*A_, *_B2)
ok(not u2["aprueba"] and u2["pedazos"] == 2 and any("pedazos" in x for x in u2["avisos"]),
   "contraprueba: con un sólido suelto la unión queda en dos pedazos y se niega", " · ".join(u2["avisos"])[:90])

# migas: con la fresa declarada, un sólido suelto más chico que la esfera de su diámetro se descarta (ninguna fresa lo
# talla) y se informa; uno más grande sigue negando. Esfera suelta de r 0,2 mm (0,034 mm³) con fresa de 0,6 (0,113 mm³)
_miga = trimesh.creation.icosphere(subdivisions=2, radius=0.2); _miga.apply_translation([40, 0, 0])
_B3 = (np.r_[B_[0], _miga.vertices], np.r_[B_[1], _miga.faces + len(B_[0])], np.r_[B_[2], np.ones(len(_miga.vertices), bool)])
u3 = unir_pilares(*A_, *_B3, fresa_mm=0.6)
ok(u3["aprueba"] and u3["pedazos"] == 1 and u3["migas"]["descartadas"] == 1 and abs(u3["migas"]["mm3"][0] - _miga.volume) < 1e-6,
   "una miga más chica que la punta de la fresa se descarta y se informa su volumen", f"{u3['migas']}")
ok(not unir_pilares(*A_, *_B3)["aprueba"], "contraprueba: sin fresa declarada la misma miga no se descarta y se niega")
ok(not unir_pilares(*A_, *_B2, fresa_mm=0.6)["aprueba"], "contraprueba: un sólido suelto más grande que la punta de la fresa sigue negando")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
