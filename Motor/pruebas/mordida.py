"""Pruebas de Motor/mordida.py — python3 pruebas/mordida.py

Contra formas de respuesta conocida: dos placas (bajar: la holgura queda en lo pedido; apoyar una placa inclinada sobre
otra: gira exactamente lo que estaba inclinada) y tres esferas bajo una placa (apoyar: la placa queda tangente a las tres,
el plano se calcula a mano). Cada una con su contraprueba. Después, la mordida real de 001.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mordida import CONTACTO_MM, asentar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def caja(lo, hi):
    # partida en triángulos de 1 mm, como un escaneo (la rasterización recorre el rectángulo de cada triángulo)
    b = trimesh.creation.box(bounds=[lo, hi])
    return trimesh.remesh.subdivide_to_size(b.vertices, b.faces, 1.0)


def mover(V, T):
    T = np.asarray(T)
    return V @ T[:3, :3].T + T[:3, 3]


Z = [0, 0, 1.0]

# ══ 1. BAJAR: DOS PLACAS METIDAS 0,3 mm ══
Vf, Ff = caja([-20, -15, -5], [20, 15, 0])
Va, Fa = caja([-18, -12, -0.3], [18, 12, 4])
r = asentar(Vf, Ff, Va, Fa, Z, modo="bajar")
ok(abs(r["antes"]["penetracion_max_mm"] - 0.3) < 1e-6, "mide la interpenetración de antes (0,3)", f"{r['antes']['penetracion_max_mm']:.4f}")
ok(r["aprueba"] and abs(r["subio_mm"] - 0.3) < 1e-6 and abs(r["despues"]["holgura_min_mm"]) < 1e-6 and r["giro_grados"] == 0,
   "bajar: sube 0,3 por el eje, holgura 0, sin girar", f"subió {r['subio_mm']:.4f} · holgura {r['despues']['holgura_min_mm']:.5f}")
ok(r["despues"]["puntos_en_contacto"] > 1000, "placa sobre placa: toda la cara en contacto", str(r["despues"]["puntos_en_contacto"]))
r = asentar(Vf, Ff, Va, Fa, Z, modo="bajar", objetivo_mm=0.2)
ok(abs(r["despues"]["holgura_min_mm"] - 0.2) < 1e-6 and r["despues"]["puntos_en_contacto"] == 0,
   f"contraprueba: con 0,2 de holgura pedida queda a 0,2 y no cuenta contactos (> {CONTACTO_MM})",
   f"{r['despues']['holgura_min_mm']:.4f} · {r['despues']['puntos_en_contacto']}")
Ta = np.eye(4)
Ta[:3, 3] = [0, 0, 1.3]
r = asentar(Vf, Ff, mover(Va, Ta), Fa, Z, modo="bajar")
ok(abs(r["subio_mm"] + 1.0) < 1e-6, "separadas 1 mm: baja 1 (cierra la separación)", f"{r['subio_mm']:.4f}")

# ══ 2. APOYAR UNA PLACA INCLINADA SOBRE OTRA ══
ang = np.radians(2.0)
Rt = trimesh.transformations.rotation_matrix(ang, [0, 1, 0], point=[0, 0, 1])
Ti = Rt.copy()
Ti[2, 3] += 1.0
Vi = mover(Va, Ti)
r = asentar(Vf, Ff, Vi, Fa, Z, modo="apoyar")
ok(r["aprueba"] and abs(r["giro_grados"] - 2.0) < 0.02 and abs(r["despues"]["holgura_min_mm"]) < 0.002,
   "apoyar: la placa inclinada 2° gira 2° y queda apoyada entera", f"giro {r['giro_grados']:.3f}° · {r['avisos']}")
Vfin = mover(Vi, r["matriz"])
fondo = Vfin[np.isclose(Va[:, 2], -0.3)]
ok(np.ptp(fondo[:, 2]) < 0.01, "y la cara de abajo quedó horizontal", f"desnivel {np.ptp(fondo[:, 2]):.4f} mm")
r = asentar(Vf, Ff, Vi, Fa, Z, modo="bajar")
ok(r["giro_grados"] == 0 and r["despues"]["puntos_en_contacto"] < 0.1 * 172440,
   "contraprueba: bajar no gira: la placa inclinada toca sólo en su borde", f"{r['despues']['puntos_en_contacto']} puntos")

# ══ 3. TRES ESFERAS BAJO UNA PLACA ══
# Esferas de radio 2 con la cima a 1,0 / 1,6 / 2,2 sobre un piso a 0, en un triángulo que rodea al centro. La placa
# apoyada queda tangente a las tres: su plano es el de los centros corrido r por la normal.
rad = 2.0
centros = np.array([[-8.0, -6.0, 1.0 - rad], [8.0, -6.0, 1.6 - rad], [0.0, 8.0, 2.2 - rad]])
piso = trimesh.Trimesh(*caja([-20, -15, -5], [20, 15, 0]))
esferas = [trimesh.creation.icosphere(subdivisions=5, radius=rad).apply_translation(c) for c in centros]
fijo = trimesh.util.concatenate([piso] + esferas)
Vp, Fp = caja([-18, -12, 4], [18, 12, 8])
r = asentar(fijo.vertices, fijo.faces, Vp, Fp, Z, modo="apoyar")
n = np.cross(centros[1] - centros[0], centros[2] - centros[0])
n = n / np.linalg.norm(n) * np.sign(n[2])
d = n @ centros[0] + rad
Vfin = mover(Vp, r["matriz"])
fondo = Vfin[np.isclose(Vp[:, 2], 4.0)]
nf = np.asarray(r["matriz"])[:3, :3] @ [0, 0, 1.0]
err_ang = np.degrees(np.arccos(np.clip(nf @ n, -1, 1)))
err_d = np.abs(fondo @ n - d).max()
ok(r["aprueba"] and err_ang < 0.05 and err_d < 0.01,
   "apoyar sobre tres esferas: tangente a las tres (plano calculado a mano)",
   f"{len(r['contactos'])} contactos · ángulo {err_ang:.4f}° · distancia {err_d:.4f} mm · giro {r['giro_grados']:.2f}°")
cerca = [np.min(np.linalg.norm(np.asarray(r["contactos"])[:, :2] - c[:2], axis=1)) for c in centros]
ok(max(cerca) < 1.0, "y los contactos son las tres esferas", f"{np.round(cerca, 2)}")
r = asentar(fijo.vertices, fijo.faces, Vp, Fp, Z, modo="bajar")
ok(r["giro_grados"] == 0 and r["despues"]["puntos_en_contacto"] < 300,
   "contraprueba: bajar sólo toca la esfera más alta", f"{r['despues']['puntos_en_contacto']} puntos")
r = asentar(fijo.vertices, fijo.faces, Vp, Fp, Z, modo="apoyar", carga=[0, -14.0, 0])
toca = [np.min(np.linalg.norm(np.asarray(r["contactos"])[:, :2] - c[:2], axis=1)) < 1.0 for c in centros]
ok(not all(toca), "contraprueba: con la carga afuera del triángulo (y = −14) rueda y no se queda en las tres esferas",
   f"contactos en esferas: {toca} · {r['avisos']}")

# ══ 4. LA MORDIDA REAL DE 001 ══
C = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos/001_16/")
if os.path.isdir(C):
    from caso import geometria_arcada
    from ferula import eje_de_la_arcada
    inf, sup = trimesh.load(C + "antagonista.stl"), trimesh.load(C + "arcada_preparada.stl")
    eje = eje_de_la_arcada(inf.vertices, inf.faces, sup.vertices)
    g = geometria_arcada(inf.vertices, inf.faces)
    izq = np.cross(eje, g["adelante"])
    rb = asentar(inf.vertices, inf.faces, sup.vertices, sup.faces, eje, modo="bajar", lateral=izq)
    ra = asentar(inf.vertices, inf.faces, sup.vertices, sup.faces, eje, modo="apoyar", lateral=izq)
    print(f"      001 escaneada: penetración {rb['antes']['penetracion_max_mm']:.3f} mm, contactos {rb['antes']['por_lado']}")
    print(f"      bajar: subió {rb['subio_mm']:.3f} · contactos {rb['despues']['por_lado']}")
    print(f"      apoyar: subió {ra['subio_mm']:.3f} · giró {ra['giro_grados']:.2f}° · contactos {ra['despues']['por_lado']} · {ra['avisos']}")
    ok(rb["aprueba"] and rb["despues"]["penetracion_max_mm"] < 0.005, "001 bajar: sin interpenetración")
    ok(ra["despues"]["penetracion_max_mm"] < 0.005 and ra["giro_grados"] < 5.0, "001 apoyar: sin interpenetración y giro dentro del rango")
    ok(ra["despues"]["por_lado"].get("izquierda", 0) > 0 and ra["despues"]["por_lado"].get("derecha", 0) > 0,
       "001 apoyar: contactos de los dos lados", str(ra["despues"]["por_lado"]))

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
