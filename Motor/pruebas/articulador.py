"""Pruebas del articulador virtual. Primero la cinemática contra sus fórmulas, después la guía de los dientes contra una
rampa de ángulo conocido (el «incisivo» inferior tiene que seguir el plano), y la interferencia de una corona contra una
cúspide de altura conocida, con su contraprueba. Al final, las dos arcadas reales de un caso del banco."""
import json
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from articulador import condilos, montaje, pose, posicion_condilos, recorrer  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    fallos += not c
    print(f"{'OK   ' if c else 'FALLA'} {m}" + (f"  → {extra}" if extra else ""))


def falla_con(f, texto):
    try:
        f()
    except ValueError as e:
        return texto in str(e)
    return False


# ── un montaje construido: z arriba, y adelante, la izquierda del paciente en −x
M = {"incisal": np.zeros(3), "condilo_izquierdo": np.array([-50.0, -88.0, 30.0]),
     "condilo_derecho": np.array([50.0, -88.0, 30.0]), "arriba": np.array([0, 0, 1.0]),
     "adelante": np.array([0, 1.0, 0]), "izquierda": np.array([-1.0, 0, 0]), "lado_bonwill_mm": 100.0,
     "angulo_balkwill_grados": 20.0, "fuente": "prueba"}


def C(guia, bennett=15.0, iss=0.0):
    p = {"guia_grados": guia, "bennett_grados": bennett, "desplazamiento_inmediato_mm": iss}
    return condilos(p, dict(p), "prueba (valores construidos)")


# 1. protrusión: cada cóndilo avanza s y baja s·tan(guía)
c = condilos({"guia_grados": 30, "bennett_grados": 15}, {"guia_grados": 40, "bennett_grados": 10}, "prueba")
L, R = posicion_condilos(M, c, "protrusion", 4.0)
ok(np.allclose(L - M["condilo_izquierdo"], [0, 4, -4 * np.tan(np.radians(30))], atol=1e-9)
   and np.allclose(R - M["condilo_derecho"], [0, 4, -4 * np.tan(np.radians(40))], atol=1e-9),
   "protrusión: cada cóndilo avanza 4 mm y baja por SU guía (30° y 40°)")

# 2. lateralidad derecha: viaja el izquierdo; 1 mm de desplazamiento inmediato hacia adentro y después Bennett
c = condilos({"guia_grados": 35, "bennett_grados": 15, "desplazamiento_inmediato_mm": 1.0},
             {"guia_grados": 20, "bennett_grados": 5, "desplazamiento_inmediato_mm": 0.0}, "prueba")
L1, R1 = posicion_condilos(M, c, "lateral_derecha", 1.0)
L5, R5 = posicion_condilos(M, c, "lateral_derecha", 5.0)
d = L5 - L1
ang = np.degrees(np.arctan2(d[0], d[1]))
caida = -d[2] / np.hypot(d[0], d[1]) / np.cos(np.radians(15))
ok(np.allclose(L1 - M["condilo_izquierdo"], [1.0, 0, 0], atol=1e-9), "lateralidad: el desplazamiento inmediato es 1 mm hacia adentro, sin avanzar")
ok(abs(ang - 15) < 1e-6 and abs(caida - np.tan(np.radians(35))) < 1e-6,
   "lateralidad: después, el cóndilo de balanceo va con SU Bennett (15°) y baja por SU guía (35°)", f"{ang:.4f}°")
ok(all(abs(np.linalg.norm(r - l) - 100.0) < 1e-9 for l, r in ((L1, R1), (L5, R5))) and R5[0] > R1[0] > 50.0,
   "lateralidad: el de trabajo se corre hacia afuera y la distancia entre cóndilos no cambia",
   f"trabajo corrido {R5[0] - 50:.3f} mm")
Li, Ri = posicion_condilos(M, c, "lateral_izquierda", 5.0)
ok(Ri[0] < 50 and Ri[1] > -88 and abs(Li[1] + 88) < 0.5,
   "hacia la izquierda viaja el derecho (con SUS valores: 5° de Bennett) y rota el izquierdo")

# 3. la pose: rígida, lleva los cóndilos donde van, y abrir baja el frente
T = pose(M, L5, R5, 3.0)
Rm = T[:3, :3]
ok(np.allclose(Rm @ Rm.T, np.eye(3), atol=1e-12) and abs(np.linalg.det(Rm) - 1) < 1e-12
   and np.allclose(Rm @ M["condilo_izquierdo"] + T[:3, 3], L5, atol=1e-9)
   and np.allclose(Rm @ M["condilo_derecho"] + T[:3, 3], R5, atol=1e-9), "la pose es rígida y pone los cóndilos en su lugar")
ab = pose(M, M["condilo_izquierdo"], M["condilo_derecho"], 2.0)
zi = (ab[:3, :3] @ M["incisal"] + ab[:3, 3])[2]
brazo = np.hypot(88.0, 30.0)
ok(zi < 0 and abs(-zi - (brazo * np.sin(np.radians(2) + np.arctan2(30, 88)) - 30.0)) < 1e-6,
   "abrir 2° baja el punto incisal lo que manda el brazo al eje de los cóndilos", f"{-zi:.3f} mm")


# ── la guía de los dientes contra una rampa: el maxilar es z = 0, salvo adelante del «incisivo» (y > 1), donde baja con
#    la pendiente α (la cara palatina del superior). La mandíbula: un plano a z = −10 (lejos de la rampa en todo el
#    recorrido) con una esfera de radio 1 centrada en (0, 0, −1) que toca el maxilar en el origen (el borde del incisivo
#    inferior) y, si se pide, una cúspide (casquete de radio 1 centrado en z = −3 en y = −24, que llega a −2).
def grilla(fz, x=(-30, 30), y=(-60, 12), paso=0.25):
    xs, ys = np.arange(x[0], x[1] + 1e-9, paso), np.arange(y[0], y[1] + 1e-9, paso)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    V = np.c_[X.ravel(), Y.ravel(), fz(X, Y).ravel()]
    ny = len(ys)
    i, j = np.meshgrid(np.arange(len(xs) - 1), np.arange(ny - 1), indexing="ij")
    a = (i * ny + j).ravel()
    F = np.r_[np.c_[a, a + ny, a + 1], np.c_[a + 1, a + ny, a + ny + 1]]
    return V, F


def maxilar(alfa):
    return grilla(lambda X, Y: -np.tan(np.radians(alfa)) * np.maximum(Y - 1.0, 0.0), y=(-60, 6.5))


def mandibula(cuspide=True):
    def z(X, Y):
        r0 = X ** 2 + Y ** 2
        r1 = X ** 2 + (Y + 24) ** 2
        return np.maximum.reduce([np.full_like(X, -10.0), np.where(r0 < 1, -1 + np.sqrt(np.clip(1 - r0, 0, 1)), -9),
                                  np.where((r1 < 1) & cuspide, -3 + np.sqrt(np.clip(1 - r1, 0, 1)), -9)])
    return grilla(z, y=(-60, 2), paso=0.1)


Vi, Fi = mandibula()
alfa = 40.0
Vs, Fs = maxilar(alfa)
r = recorrer(Vs, Fs, Vi, Fi, M, C(20.0), {"protrusion": 4.0}, paso_mm=0.5)
pasos = r["movimientos"]["protrusion"]["pasos"]
centro = np.array([0, 0, -1.0])
err = []
for p, T in zip(pasos, r["movimientos"]["protrusion"]["matrices"]):
    cc = T[:3, :3] @ centro + T[:3, 3]
    esperado = min(-1.0, -1 / np.cos(np.radians(alfa)) - np.tan(np.radians(alfa)) * (cc[1] - 1.0))
    err.append(abs(cc[2] - esperado))
ok(max(err) < 0.03 and not any(p.get("problema") for p in pasos),
   f"guía de los dientes: el «incisivo» sigue la rampa de {alfa:g}° (centro de la esfera contra el analítico)",
   f"error máx {1000 * max(err):.1f} µm; apertura incisal al final {pasos[-1]['apertura_incisal_mm']:.2f} mm")
r60 = recorrer(maxilar(60.0)[0], Fs, Vi, Fi, M, C(20.0), {"protrusion": 4.0}, paso_mm=1.0)
ok(r60["movimientos"]["protrusion"]["pasos"][-1]["apertura_incisal_mm"] > pasos[-1]["apertura_incisal_mm"] + 0.5,
   "contraprueba: con la rampa a 60° la mandíbula abre más que a 40°")
Vplano, _ = maxilar(0.0)  # misma grilla que `Fs`
rp = recorrer(Vplano, Fs, Vi, Fi, M, C(0.0), {"protrusion": 4.0}, paso_mm=1.0)
ok(all(abs(p["giro_grados"]) < 0.01 for p in rp["movimientos"]["protrusion"]["pasos"]),
   "contraprueba: maxilar plano y guía condílea 0°: la mandíbula se desliza sin abrir ni cerrar")

# ── la interferencia: una «corona» en el maxilar (esfera de radio 2 con el polo de abajo en z = −2,9, en y = −20).
#    En céntrica la cúspide inferior está 4 mm atrás; con guía plana y 0° la protrusión de 4 mm la pone debajo: se mete
#    −2 − (−2,9) = 0,9 mm.
corona = trimesh.creation.uv_sphere(radius=2.0, count=[64, 64])
corona.apply_translation([0, -20.0, -0.9])
ri = recorrer(Vplano, Fs, Vi, Fi, M, C(0.0), {"protrusion": 4.0}, paso_mm=0.25, restauracion=(corona.vertices, "maxilar"))
mi = ri["movimientos"]["protrusion"]
ok(abs(mi["interferencia_mm"] - 0.9) < 0.03 and abs(mi["interferencia_en_mm"] - 4.0) < 0.26 and not ri["aprueba"],
   "interferencia: la corona se mete 0,9 mm en la cúspide a 4 mm de protrusión, y no aprueba",
   f"{mi['interferencia_mm']:.3f} mm a {mi['interferencia_en_mm']} mm")
ok([p["giro_grados"] for p in mi["pasos"]] == [p["giro_grados"] for p in
                                                recorrer(Vplano, Fs, Vi, Fi, M, C(0.0), {"protrusion": 4.0}, paso_mm=0.25)
                                                ["movimientos"]["protrusion"]["pasos"]],
   "la restauración no guía: el recorrido es el mismo con ella y sin ella")
alta = corona.copy()
alta.apply_translation([0, 0, 1.0])
ra = recorrer(Vplano, Fs, Vi, Fi, M, C(0.0), {"protrusion": 4.0}, paso_mm=0.25, restauracion=(alta.vertices, "maxilar"))
ok(ra["movimientos"]["protrusion"]["interferencia_mm"] <= 0.04 and ra["aprueba"],
   "contraprueba: la misma corona 1 mm más arriba (0,1 mm sobre la cúspide) no interfiere y aprueba")
# en la mandíbula: la cúspide es la restauración (fuera de la guía), viaja con ella y llega a un escalón del maxilar
Vesc, Fesc = grilla(lambda X, Y: np.where((Y > -22) & (Y < -18), -2.4, 0.0), y=(-60, 6.5))
Vi0, Fi0 = mandibula(cuspide=False)
cusp = trimesh.creation.uv_sphere(radius=1.0, count=[48, 48])
cusp.apply_translation([0, -24.0, -3.0])
rm = recorrer(Vesc, Fesc, Vi0, Fi0, M, C(0.0), {"protrusion": 4.0}, paso_mm=0.25, restauracion=(cusp.vertices, "mandibula"))
ok(abs(rm["movimientos"]["protrusion"]["interferencia_mm"] - 0.4) < 0.05,
   "restauración en la mandíbula: viaja con ella; la cúspide (arriba en −2) se mete 0,4 mm en el escalón de −2,4",
   f"{rm['movimientos']['protrusion']['interferencia_mm']:.3f} mm")

# ── LA MESA INCISAL: maxilar plano y guía 0° (los dientes dejan deslizar sin abrir); con la mesa a 20° el punto
#    incisal baja tan(20°) por lo que avanza, y en la lateralidad derecha a 30°, tan(30°) por lo que se corre al costado
from articulador import mesa_incisal  # noqa: E402
Mm = {**M, "mesa": mesa_incisal({"inclinacion_grados": 20.0, "lateral_izquierda_grados": 10.0,
                                 "lateral_derecha_grados": 30.0, "fuente": "prueba"})}
rm_ = recorrer(Vplano, Fs, Vi, Fi, Mm, C(0.0), {"protrusion": 4.0, "lateral_derecha": 3.0}, paso_mm=1.0)
def _err_mesa(mov):
    e_ = []
    for T in rm_["movimientos"][mov]["matrices"][1:]:
        d_ = T[:3, :3] @ M["incisal"] + T[:3, 3] - M["incisal"]
        e_.append(abs(-d_[2] - (np.tan(np.radians(20)) * max(0.0, d_[1]) + np.tan(np.radians(30 if d_[0] > 0 else 10)) * abs(d_[0]))))
    return max(e_)
ok(_err_mesa("protrusion") < 0.01 and _err_mesa("lateral_derecha") < 0.01
   and rm_["movimientos"]["protrusion"]["pasos"][-1]["apertura_incisal_mm"] > 1.0,   # el giro lo retrasa: avanza < 4
   "mesa incisal: el punto incisal baja lo que pide la mesa (20° adelante, 30° en la lateralidad derecha)",
   f"error {1000 * _err_mesa('protrusion'):.1f} / {1000 * _err_mesa('lateral_derecha'):.1f} µm · apertura "
   f"{rm_['movimientos']['protrusion']['pasos'][-1]['apertura_incisal_mm']:.2f} mm")
r60m = recorrer(maxilar(60.0)[0], Fs, Vi, Fi, Mm, C(20.0), {"protrusion": 4.0}, paso_mm=1.0)
ok([p["giro_grados"] for p in r60m["movimientos"]["protrusion"]["pasos"]]
   == [p["giro_grados"] for p in r60["movimientos"]["protrusion"]["pasos"]],
   "con dientes a 60° la mesa a 20° no cambia nada: abren más los dientes (gana el que más abre)")
M0 = {**M, "mesa": mesa_incisal({"inclinacion_grados": 0.0, "lateral_izquierda_grados": 0.0,
                                 "lateral_derecha_grados": 0.0, "fuente": "prueba"})}
ok(all(abs(p["giro_grados"]) < 0.01 for p in recorrer(Vplano, Fs, Vi, Fi, M0, C(0.0), {"protrusion": 4.0},
                                                     paso_mm=1.0)["movimientos"]["protrusion"]["pasos"]),
   "contraprueba: con la mesa plana y los dientes planos no abre")
ok(falla_con(lambda: mesa_incisal({"inclinacion_grados": 20, "lateral_izquierda_grados": 10, "lateral_derecha_grados": 10}),
             "fuente"), "la mesa sin fuente no se usa")
# «manda la mesa»: con los dientes a 60° y la mesa a 20°, el frente baja lo que pide la mesa (no lo que abren los
# dientes) y se informa cuánto se meten los dientes; con «la que mas abre» (arriba) ganaban los dientes
Mmm = {**M, "mesa": mesa_incisal({"inclinacion_grados": 20.0, "lateral_izquierda_grados": 10.0,
                                  "lateral_derecha_grados": 30.0, "fuente": "prueba", "guia": "mesa"})}
rm_ = recorrer(maxilar(60.0)[0], Fs, Vi, Fi, Mmm, C(20.0), {"protrusion": 4.0}, paso_mm=1.0)
_met = [p["dientes_metidos_mm"] for p in rm_["movimientos"]["protrusion"]["pasos"]]
ok(_err_mesa("protrusion") < 0.01 and _met[0] < 0.01 and _met[-1] > 1.0
   and any("manda la mesa" in a for a in rm_["avisos"]),
   "«manda la mesa»: con dientes a 60° el frente baja lo de la mesa a 20° y los dientes metidos se informan",
   f"error {1000 * _err_mesa('protrusion'):.1f} µm · metidos {[round(x, 2) for x in _met]}")
ok(falla_con(lambda: mesa_incisal({"inclinacion_grados": 20, "lateral_izquierda_grados": 10, "lateral_derecha_grados": 10,
                                   "fuente": "prueba", "guia": "dientes"}), "la que mas abre"),
   "contraprueba: una guía inventada se niega")
# ── LA RETRUSIÓN: los dos cóndilos atrás, en horizontal; con todo plano, sin abrir; más de 3 mm se rechaza
Lr, Rr = posicion_condilos(M, C(30.0), "retrusion", 1.0)
rr_ = recorrer(Vplano, Fs, Vi, Fi, M, C(30.0), {"retrusion": 1.0}, paso_mm=0.5)
ok(np.allclose(Lr - M["condilo_izquierdo"], [0, -1, 0]) and np.allclose(Rr - M["condilo_derecho"], [0, -1, 0])
   and all(abs(p["giro_grados"]) < 0.01 for p in rr_["movimientos"]["retrusion"]["pasos"])
   and falla_con(lambda: recorrer(Vs, Fs, Vi, Fi, M, C(20.0), {"retrusion": 4.0}), "fuera de rango"),
   "retrusión: 1 mm atrás en horizontal (con guía 30°, no sube ni baja), sin abrir sobre lo plano; 4 mm se rechaza")

# ── lo que se manda
ok(falla_con(lambda: condilos({"guia_grados": 30, "bennett_grados": 15}, {"guia_grados": 30, "bennett_grados": 15}, ""),
             "fuente"), "sin fuente de los cóndilos no simula")
ok(falla_con(lambda: condilos({"guia_grados": 300, "bennett_grados": 15}, {"guia_grados": 30, "bennett_grados": 15}, "x"),
             "fuera de rango"), "una guía de 300° se rechaza (unidades)")
ok(falla_con(lambda: recorrer(Vs, Fs, Vi, Fi, M, C(20.0), {"mediotrusion": 1.0}), "los que hay"),
   "un movimiento que no existe se dice")

# ── real: el maxilar preparado y su antagonista de un caso del banco
banco = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos")
caso = os.path.join(banco, "001_16")
if os.path.isdir(caso):
    up = trimesh.load(os.path.join(caso, "arcada_preparada.stl"), force="mesh")
    lo = trimesh.load(os.path.join(caso, "antagonista.stl"), force="mesh")
    ok(falla_con(lambda: montaje(up.vertices, up.faces, lo.vertices, lo.faces, 101.6, 26.0, ""), "fuente"),
       "sin fuente del montaje no se monta")
    m = montaje(up.vertices, up.faces, lo.vertices, lo.faces, 101.6, 26.0, "prueba: triángulo de Bonwill y Balkwill")
    lado = float(np.linalg.norm(m["condilo_derecho"] - m["condilo_izquierdo"]))
    alto = float((m["condilo_izquierdo"] - m["incisal"]) @ m["arriba"])
    ok(abs(lado - 101.6) < 1e-6 and abs(alto - 101.6 * np.sin(np.radians(60)) * np.sin(np.radians(26))) < 1e-6
       and float((m["condilo_izquierdo"] - m["incisal"]) @ m["izquierda"]) > 0,
       "montaje: cóndilos a 101,6 mm, el triángulo inclinado 26° y el izquierdo a la izquierda", f"altura {alto:.1f} mm")
    cr = condilos({"guia_grados": 30, "bennett_grados": 15, "desplazamiento_inmediato_mm": 0.5},
                  {"guia_grados": 30, "bennett_grados": 15, "desplazamiento_inmediato_mm": 0.5},
                  "prueba (no clínicos)")
    v = json.load(open(os.path.join(caso, "verdad.json")))
    ideal = trimesh.load(os.path.join(caso, "corona_ideal.stl"), force="mesh")
    rr = recorrer(up.vertices, up.faces, lo.vertices, lo.faces, m, cr,
                  {"protrusion": 4.0, "lateral_izquierda": 4.0, "lateral_derecha": 4.0}, paso_mm=0.5,
                  restauracion=(ideal.vertices, "maxilar"))
    sin_problema = all(not any(p.get("problema") for p in x["pasos"]) for x in rr["movimientos"].values())
    lat = rr["movimientos"]["lateral_derecha"]["pasos"][-1]
    pro = rr["movimientos"]["protrusion"]["pasos"]
    ok(sin_problema and lat["contactos_derecha"] > 0 and pro[-1]["apertura_incisal_mm"] > pro[0]["apertura_incisal_mm"],
       "001_16: en los tres movimientos la mandíbula encuentra el contacto; a la derecha toca el lado de trabajo; la protrusión abre",
       f"apertura en protrusión {pro[-1]['apertura_incisal_mm']:.2f} mm · lateral der.: {lat['contactos_derecha']} der / "
       f"{lat['contactos_izquierda']} izq · {rr['avisos']}")
    base_i = rr["restauracion"]["interferencia_max_mm"]
    # contraprueba: la misma pieza 0,5 mm hacia la mandíbula
    baja = ideal.vertices - 0.5 * m["arriba"]
    rb = recorrer(up.vertices, up.faces, lo.vertices, lo.faces, m, cr,
                  {"protrusion": 4.0, "lateral_izquierda": 4.0, "lateral_derecha": 4.0}, paso_mm=0.5,
                  restauracion=(baja, "maxilar"))
    ok(rb["restauracion"]["interferencia_max_mm"] > base_i + 0.35 and not rb["aprueba"],
       "001_16: el diente original bajado 0,5 mm hacia la mandíbula interfiere más en el recorrido y no aprueba",
       f"{base_i:.2f} → {rb['restauracion']['interferencia_max_mm']:.2f} mm")
else:
    print("(sin el banco: sección real salteada)")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
