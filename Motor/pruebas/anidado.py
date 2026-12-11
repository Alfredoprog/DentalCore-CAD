"""El anidado en el disco contra cilindros de radio conocido.

Disco Ø20, separación 1, cilindros Ø8: los centros tienen que quedar a 9 o más entre sí y a 5 o menos del centro
(10 − 1 − 4). Entran dos (en ±4,5). Tres no: el triángulo de lado 9 tiene circunradio 5,196 > 5. Esa es la contraprueba
de capacidad: el tercero tiene que salir en «no entran», no apretado.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from anidado import anidar, conectores  # noqa: E402

fallos = 0


def ok(c, que, det=""):
    global fallos
    print(("OK    " if c else "FALLA ") + que + (f"  → {det}" if det else ""))
    fallos += 0 if c else 1


def cil(r, h, n=96):
    m = trimesh.creation.cylinder(radius=r, height=h, sections=n)
    V = m.vertices - [0, 0, m.vertices[:, 2].min()]
    return {"V": V, "F": m.faces}


def caja(a, b, h):
    m = trimesh.creation.box(extents=[a, b, h])
    return {"V": m.vertices - m.vertices.min(0), "F": m.faces}


def al_disco(r, nombre, piezas):
    q = next(x for x in r["puestas"] if x["nombre"] == nombre)
    T = np.asarray(q["matriz_al_disco"])
    V = np.asarray(next(p for p in piezas if p["nombre"] == nombre)["V"])
    return V[:, :2] @ T[:2, :2].T + T[:2, 3]


# 1. dos entran, el tercero no
piezas = [{"nombre": f"c{i}", **cil(4.0, 6.0)} for i in range(3)]
r = anidar(piezas, 20.0, 12.0, 1.0, "prueba", paso_mm=0.1)
ok(len(r["puestas"]) == 2 and [x["nombre"] for x in r["no_entran"]] == ["c2"],
   "disco Ø20, separación 1, tres cilindros Ø8: entran dos y el tercero va a otro disco (circunradio 5,196 > 5)",
   f"puestas {[x['nombre'] for x in r['puestas']]} · {r['no_entran']}")
m_ = r["medido"]
ok(m_["separacion_min_mm"] >= 1.0 - 0.1 and m_["al_borde_min_mm"] >= 1.0 - 0.1,
   "lo medido sobre los vértices: separación y borde no bajan de 1 (menos un paso)", f"{m_}")
c0, c1 = (al_disco(r, n, piezas).mean(0) for n in ("c0", "c1"))
ok(np.hypot(*c0) <= 5.0 + 0.1 and np.hypot(*c1) <= 5.0 + 0.1 and np.linalg.norm(c0 - c1) >= 9.0 - 0.1,
   "los centros a ≤ 5 del centro del disco y a ≥ 9 entre sí", f"{np.round(c0, 2)} · {np.round(c1, 2)}")
ok(not r["aprueba"] and "otro disco" in r["avisos"][0], "y lo dice como aviso", r["avisos"][0][:80])
# contraprueba: con separación 0,4 los tres entran (circunradio pedido (8,4)/√3 = 4,85 ≤ 10 − 0,4 − 4 = 5,6)
r3 = anidar(piezas, 20.0, 12.0, 0.4, "prueba", paso_mm=0.1)
ok(len(r3["puestas"]) == 3 and r3["aprueba"] and r3["medido"]["separacion_min_mm"] >= 0.4 - 0.1,
   "contraprueba: con separación 0,4 entran los tres", f"{len(r3['puestas'])} · {r3['medido']}")

# 2. el alto: una pieza más alta que el disco no se ubica
r = anidar([{"nombre": "alta", **cil(2.0, 15.0)}, {"nombre": "baja", **cil(2.0, 5.0)}], 30.0, 12.0, 1.0, "prueba")
ok([x["nombre"] for x in r["puestas"]] == ["baja"] and "alto" in r["no_entran"][0]["motivo"],
   "una pieza de 15 de alto en un disco de 12 no se ubica (la de 5 sí)", f"{r['no_entran']}")

# 3. girar en el plano: una barra de 17 × 3 en un disco Ø20 con separación 1 entra (por el centro, de cualquier lado);
# y las piezas no se pisan aunque sean largas
r = anidar([{"nombre": "b1", **caja(17.0, 3.0, 4.0)}, {"nombre": "b2", **caja(14.0, 3.0, 4.0)}], 20.0, 12.0, 1.0,
           "prueba", paso_mm=0.1)
ok(len(r["puestas"]) == 2 and r["medido"]["separacion_min_mm"] >= 0.9 and r["medido"]["al_borde_min_mm"] >= 0.9,
   "dos barras (17 y 14 × 3) en un disco Ø20: entran las dos, separadas y adentro", f"{r['medido']} · {r['no_entran']}")

# 4. el hueco de una C es lugar libre: la huella de una U de 14 × 10 (hueco de 6 × 6) deja el hueco vacío y los brazos
# llenos (el relleno de huecos sólo tapa lo ENCERRADO). Y la U con un cilindro entran juntos en un disco Ø22.
from anidado import _huella  # noqa: E402
u = trimesh.util.concatenate([trimesh.creation.box(extents=[14, 4, 4]).apply_translation([0, -3, 0]),
                              trimesh.creation.box(extents=[4, 6.2, 4]).apply_translation([-5, 2, 0]),
                              trimesh.creation.box(extents=[4, 6.2, 4]).apply_translation([5, 2, 0])])
M, lo = _huella(u.vertices[:, :2], u.faces, 0.1)
celda = lambda x, y: bool(M[int(round((x - lo[0]) / 0.1)), int(round((y - lo[1]) / 0.1))])  # noqa: E731
ok(not celda(0, 2) and not celda(0, 4.5) and celda(-5, 2) and celda(5, 2) and celda(0, -3),
   "la huella de la U: el hueco (0, 2) libre, los brazos y la base llenos", f"{M.sum() * 0.01:.1f} mm² (U real: 104)")
ok(abs(M.sum() * 0.01 - (14 * 4 + 2 * 4 * 6.2 - 2 * 4 * 0.2)) < 4.0, "y su área es la de la U (104 mm², a un paso del borde)")
U = {"nombre": "U", "V": u.vertices - u.vertices.min(0), "F": u.faces}
r = anidar([U, {"nombre": "chico", **cil(1.5, 4.0)}], 22.0, 12.0, 1.0, "prueba", paso_mm=0.1)
ok(len(r["puestas"]) == 2 and r["medido"]["separacion_min_mm"] >= 0.9,
   "la U y un cilindro Ø3 en un disco Ø22: entran, separados", f"{r['medido']} · {r['no_entran']}")

# 5. se niega sin fuente y fuera de rango
for k, txt in (({"fuente": ""}, "fuente"), ({"diametro_mm": 5.0}, "fuera de rango"), ({"separacion_mm": 0.0}, "separación")):
    a = {"diametro_mm": 20.0, "alto_mm": 12.0, "separacion_mm": 1.0, "fuente": "prueba", **k}
    try:
        anidar(piezas[:1], **a)
        ok(False, f"se niega ({txt})")
    except ValueError as e:
        ok(txt in str(e), f"se niega ({txt})", str(e)[:70])

# 6. LOS CONECTORES DE SOSTÉN
# Un cuerpo de revolución con el ecuador conocido: r(z) = 4 − 0,6·|z − zc|, de 0 a 6 mm. El conector tiene que ir a zc,
# arrancar en r = 4 − Ø/2 y terminar en 4 + largo. Contraprueba: con el ecuador en otro lado, el conector lo sigue.
def revol(zc, h=6.0):
    zs = np.linspace(0, h, 121)
    prof = np.c_[4 - 0.6 * np.abs(zs - zc), zs]
    prof = np.r_[[[0, 0]], prof, [[0, h]]]
    m = trimesh.creation.revolve(prof, sections=96)
    return {"V": np.asarray(m.vertices), "F": np.asarray(m.faces)}


print("\n── 6. conectores de sostén ──")
for zc in (2.5, 3.6):
    rc = conectores([{"nombre": "rev", **revol(zc)}], 40.0, 3, 1.5, 2.0, "prueba")
    cs = rc["piezas"][0]["conectores"]
    radios = [(np.hypot(*c["desde"][:2]), np.hypot(*c["hasta"][:2])) for c in cs]
    ok(len(cs) == 3 and abs(rc["piezas"][0]["altura_mm"] - zc) <= 0.11
       and all(abs(a_ - 3.25) < 0.05 and abs(b_ - 6.0) < 0.05 for a_, b_ in radios) and rc["aprueba"],
       f"ecuador en {zc}: tres conectores a esa altura (a la grilla de 0,2), de r 3,25 (medio Ø adentro) a r 6 (2 mm afuera)",
       f"altura {rc['piezas'][0]['altura_mm']} · {[(round(a_, 2), round(b_, 2)) for a_, b_ in radios]}")
# la malla de los conectores: tres cilindros estancos de Ø1,5 × 2,75 → 3 · π · 0,75² · 2,75
mc = trimesh.Trimesh(rc["vertices"], rc["caras"], process=False)
vol = 3 * np.pi * 0.75 ** 2 * 2.75
ok(abs(abs(mc.volume) - vol) / vol < 0.02, "la malla son tres cilindros de Ø1,5 × 2,75 (volumen ±2 %, la sección es de 24 lados)",
   f"{abs(mc.volume):.3f} contra {vol:.3f}")


# una pieza larga (caja 10 × 4 × 5, eje largo en x): con dos conectores van en ±y (no sobre las caras chicas, donde
# irían los contactos proximales de un puente)
def caja_fina(a, b, h, x0=0.0, y0=0.0):
    m = trimesh.creation.box(extents=[a, b, h]).subdivide_to_size(0.25)
    if isinstance(m, tuple):
        m = trimesh.Trimesh(*m[:2])
    V = np.asarray(m.vertices) + [x0, y0, h / 2]
    return {"V": V, "F": np.asarray(m.faces)}


rc = conectores([{"nombre": "larga", **caja_fina(10, 4, 5)}], 40.0, 2, 1.5, 2.0, "prueba")
dirs = [np.subtract(c["hasta"][:2], c["desde"][:2]) for c in rc["piezas"][0]["conectores"]]
ok(len(dirs) == 2 and all(abs(d[0]) < 1e-6 and abs(d[1]) > 0 for d in dirs) and dirs[0][1] * dirs[1][1] < 0,
   "pieza larga: dos conectores, uno de cada lado del eje largo", str([np.round(d, 3).tolist() for d in dirs]))
# otra pieza enfrente, a 5 mm de la pared (la caja va de y −2 a 2: la otra empieza en 7): queda 5 − 2 = 3 libre
otra = {"nombre": "otra", **caja_fina(10, 4, 5, 0, 9.0)}
rc = conectores([{"nombre": "larga", **caja_fina(10, 4, 5)}, otra], 40.0, 2, 1.5, 2.0, "prueba")
ll = [c["libre_a_otra_pieza_mm"] for c in rc["piezas"][0]["conectores"]]
ok(rc["aprueba"] and abs(min(ll) - 3.0) <= 0.15, "con otra pieza a 5 mm de la pared, al conector le quedan 3 libres", str(ll))
# contraprueba: la otra a 1 mm → el de 2 mm se le mete 1 y se avisa
otra = {"nombre": "otra", **caja_fina(10, 4, 5, 0, 5.0)}
rc = conectores([{"nombre": "larga", **caja_fina(10, 4, 5)}, otra], 40.0, 2, 1.5, 2.0, "prueba")
ll = [c["libre_a_otra_pieza_mm"] for c in rc["piezas"][0]["conectores"]]
ok(not rc["aprueba"] and abs(min(ll) + 1.0) <= 0.15 and any("se mete" in x for x in rc["avisos"]),
   "contraprueba: con la otra a 1 mm, el conector se le mete 1 mm y no aprueba", f"{ll} · {rc['avisos'][:1]}")
# y contra el borde: en un disco Ø14 la caja centrada tiene la pared a 2 del centro → el conector termina en 4, a 3 del borde
rc = conectores([{"nombre": "larga", **caja_fina(10, 4, 5)}], 14.0, 2, 1.5, 2.0, "prueba")
ok(abs(rc["medido"]["al_borde_min_mm"] - (7 - 4 - 0.75)) < 0.05, "al borde: 7 − 4 − 0,75 = 2,25", str(rc["medido"]))
for k, txt in (({"fuente": ""}, "fuente"), ({"cantidad": 0}, "fuera de rango"), ({"diametro_mm": 9.0}, "fuera de rango")):
    a = {"diametro_disco_mm": 40.0, "cantidad": 2, "diametro_mm": 1.5, "largo_mm": 2.0, "fuente": "prueba", **k}
    try:
        conectores([{"nombre": "rev", **revol(2.5)}], **a)
        ok(False, f"conectores: se niega ({txt})")
    except ValueError as e:
        ok(txt in str(e), f"conectores: se niega ({txt})", str(e)[:70])

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
