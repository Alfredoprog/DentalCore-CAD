"""El anclaje extracoronal de bola contra una forma de valor conocido.

La «corona» es un cilindro de radio 4 y alto 7 (eje Z, de z = 0 a 7). El anclaje sale de su cara en (4, 0, 4), hacia +X:
cuello Ø 1,4 y largo 2,5 (de la cara al centro de la bola), bola Ø 2,2. El centro queda en (6,5, 0, 4). El reborde es una
losa con la cara de arriba en z = 1: la bola baja hasta 4 − 1,1 = 2,9, a 1,9 del reborde. La retención es (2,2 − 1,4)/2 = 0,4.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from anclaje import CotasAnclaje, disenar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK   " if c else "FALLA") + f" {m}" + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


FU = "arnés: valores de prueba, NO clínicos"
cor = trimesh.creation.cylinder(radius=4.0, height=7.0, sections=256)
cor.apply_translation([0, 0, 3.5])
Vc, Fc = cor.vertices, cor.faces
losa = trimesh.creation.box(extents=[40, 40, 2])
losa.apply_translation([0, 0, 0.0])          # cara de arriba en z = 1
REB = (losa.vertices, losa.faces)
P, D, E = [4.0, 0.0, 4.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]


def cotas(**k):
    c = dict(diametro_bola_mm=2.2, diametro_cuello_mm=1.4, largo_cuello_mm=2.5, separacion_reborde_mm=1.0, fuente=FU)
    c.update(k)
    return CotasAnclaje(**c)


# ══ 1. LA FORMA ══
r = disenar(Vc, Fc, P, D, E, cotas(), reborde=REB)
m = r["medido"]
ok(r["aprueba"] and m["estanca"], "aprueba y la corona con el anclaje es estanca", str(r["avisos"]))
ok(np.allclose(m["centro_bola"], [6.5, 0, 4], atol=1e-3), "el centro de la bola en (6,5, 0, 4)", str(np.round(m["centro_bola"], 3)))
# el polígono inscripto de 96 lados lee el radio cos(π/96) de menos en el medio de las caras: hasta 0,0012 en Ø 2,2
ok(abs(m["diametro_bola_mm"] - 2.2) <= 0.003 and abs(m["diametro_bola_max_mm"] - 2.2) <= 1e-3,
   "Ø de la bola 2,2 (vértices sobre la esfera)", f"{m['diametro_bola_mm']:.4f} / {m['diametro_bola_max_mm']:.4f}")
ok(abs(m["diametro_cuello_mm"] - 1.4) <= 0.003, "Ø del cuello 1,4 (área de su sección)", f"{m['diametro_cuello_mm']:.4f}")
ok(abs(m["retencion_mm"] - 0.4) <= 0.003, "retención (2,2 − 1,4)/2 = 0,4", f"{m['retencion_mm']:.4f}")
ok(abs(m["separacion_reborde_mm"] - 1.9) <= 0.003, "a 1,9 del reborde (4 − 1,1 − 1)", f"{m['separacion_reborde_mm']:.4f}")
vol = np.pi * 16 * 7 * np.cos(np.pi / 256) * np.sin(2 * np.pi / 256) / (2 * np.pi / 256)  # el cilindro de 256 lados
extra = 4 / 3 * np.pi * 1.1 ** 3 + np.pi * 0.7 ** 2 * (2.5 - np.sqrt(1.1 ** 2 - 0.7 ** 2))  # bola + cuello visible
ok(abs(m["volumen_mm3"] - (vol + extra)) / (vol + extra) < 0.002, "el volumen es el de la corona + la bola + el cuello visible",
   f"{m['volumen_mm3']:.2f} contra {vol + extra:.2f}")
# la dirección se proyecta perpendicular al eje: (1, 0, 0,5) sale igual
r2 = disenar(Vc, Fc, P, [1, 0, 0.5], E, cotas(), reborde=REB)
ok(np.allclose(r2["medido"]["centro_bola"], [6.5, 0, 4], atol=1e-3), "una dirección inclinada se proyecta: el cuello sale horizontal",
   str(np.round(r2["medido"]["centro_bola"], 3)))

# ══ 2. CONTRAPRUEBAS ══
losa2 = trimesh.creation.box(extents=[40, 40, 2])
losa2.apply_translation([0, 0, 1.5])          # cara de arriba en z = 2,5: la bola a 0,4
r = disenar(Vc, Fc, P, D, E, cotas(), reborde=(losa2.vertices, losa2.faces))
ok(not r["aprueba"] and abs(r["medido"]["separacion_reborde_mm"] - 0.4) <= 0.003 and any("reborde" in a for a in r["avisos"]),
   "con el reborde a 0,4 (menos que el 1 declarado) no aprueba y lo dice", f"{r['medido']['separacion_reborde_mm']:.3f}")
losa3 = trimesh.creation.box(extents=[40, 40, 2])
losa3.apply_translation([0, 0, 2.5])          # cara de arriba en z = 3,5: la bola se mete
r = disenar(Vc, Fc, P, D, E, cotas(), reborde=(losa3.vertices, losa3.faces))
ok(not r["aprueba"] and abs(r["medido"]["separacion_reborde_mm"] + 0.6) <= 0.003 and any("se meten" in a for a in r["avisos"]),
   "con la bola metida 0,6 en el reborde (3,5 − 2,9), lo dice y mide −0,6", f"{r['medido']['separacion_reborde_mm']:.3f}")
an = trimesh.creation.box(extents=[6, 6, 4])
an.apply_translation([6.5, 0, 6.5])           # cara de abajo en z = 4,5: corta la bola (arriba en 5,1)
r = disenar(Vc, Fc, P, D, E, cotas(), antagonista=(an.vertices, an.faces))
ok(not r["aprueba"] and abs(r["medido"]["al_antagonista_mm"] + 0.6) <= 0.003 and any("antagonista" in a for a in r["avisos"]),
   "si la bola se mete 0,6 en el antagonista (5,1 − 4,5), lo dice y mide −0,6",
   f"{r['medido'].get('al_antagonista_mm')}")
an.apply_translation([0, 0, 1.0])             # ahora a 0,4 por encima
r = disenar(Vc, Fc, P, D, E, cotas(), antagonista=(an.vertices, an.faces))
ok(r["aprueba"] and abs(r["medido"]["al_antagonista_mm"] - 0.4) <= 0.003, "y separado 0,4, aprueba y lo mide",
   f"{r['medido']['al_antagonista_mm']:.3f}")
for k, msg, txt in ((dict(diametro_bola_mm=1.4), "una bola no más ancha que el cuello no retiene: se niega", "no retiene"),
                    (dict(largo_cuello_mm=1.0), "un cuello más corto que el radio de la bola: se niega", "metida"),
                    (dict(fuente="supuesto"), "sin fuente no se diseña", "fuente")):
    try:
        disenar(Vc, Fc, P, D, E, cotas(**k))
        ok(False, msg)
    except ValueError as ex:
        ok(txt in str(ex), msg, str(ex)[:70])
for args, msg, txt in (((Vc, Fc, [9, 0, 4], D, E), "un punto lejos de la corona se rechaza", "corona"),
                       ((Vc, Fc, P, [0, 0, 1], E), "una dirección paralela al eje se rechaza", "paralela")):
    try:
        disenar(*args, cotas())
        ok(False, msg)
    except ValueError as ex:
        ok(txt in str(ex), msg, str(ex)[:70])

# ══ 3. LA OPERACIÓN: el lado y la altura salen del marco de la corona ══
# Marco local girado 90° alrededor de Z (mundo = local·Rᵀ + c): el «mesial» local (1, 0, 0) es (0, 1, 0) en el mundo y el
# distal (0, −1, 0). Margen: círculo de radio 4 en z = 0. Con altura 4 sobre el margen, la bola distal queda en (0, −6,5, 4).
import tempfile  # noqa: E402
import servidor  # noqa: E402
Rz = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
ang = np.linspace(0, 2 * np.pi, 64, endpoint=False)
est = {"salida": tempfile.mkdtemp(), "mallas": {"arc": REB}, "margenes": {}, "rutas": {},
       "solidos": {"arc": (Vc, Fc)},
       "marcos_corona": {"arc": {"R": Rz, "c": np.zeros(3), "margen": np.c_[4 * np.cos(ang), 4 * np.sin(ang), np.zeros(64)],
                                 "mesial": np.array([1.0, 0.0, 0.0])}}}
op = servidor.OPERACIONES["anclaje"][0]
cot = dict(diametro_bola_mm=2.2, diametro_cuello_mm=1.4, largo_cuello_mm=2.5, separacion_reborde_mm=1.0, fuente=FU)
r = op(est, {"malla": "arc", "lado": "distal", "altura_sobre_margen_mm": 4.0, "cotas": cot})
ok(r["aprueba"] and np.allclose(r["medido"]["centro_bola"], [0, -6.5, 4], atol=1e-3),
   "la operación: distal por el marco girado, a 4 sobre el margen → (0, −6,5, 4)", str(np.round(r["medido"]["centro_bola"], 3)))
r = op(est, {"malla": "arc", "lado": "mesial", "altura_sobre_margen_mm": 4.0, "cotas": cot})
ok(np.allclose(r["medido"]["centro_bola"], [0, 6.5, 4], atol=1e-3) and len(est["anclajes"]["arc"]["base"][1]) == len(Fc),
   "y mesial al otro lado, armado sobre la corona SIN el anclaje anterior", str(np.round(r["medido"]["centro_bola"], 3)))
ok(est["solidos"]["arc"] is est["anclajes"]["arc"]["resultado"], "la corona con el anclaje queda como el sólido a enviar")
r = op(est, {"malla": "arc", "lado": "distal", "altura_sobre_margen_mm": 9.0, "cotas": cot})
ok(not r["aprueba"] and "cara" in r["avisos"][0], "a 9 mm (más alto que la corona) no hay cara: lo dice", r["avisos"][0][:60])
# EL PUNTO MARCADO: un clic a 45° sobre la pared (mundo), a 4 de altura. Sale por la normal de la cara: el centro de la
# bola queda a `largo_cuello` del punto (como con el lado: −4 → −6,5), y es mesial porque (1, 1)/√2 · (0, 1) > 0
c45 = np.array([np.cos(np.pi / 4), np.sin(np.pi / 4), 0.0])
r = op(est, {"malla": "arc", "punto": list(4 * c45 + [0, 0, 4]), "cotas": cot})
cb = np.asarray(r["medido"]["centro_bola"])          # la cara es una de 256: su normal, a menos de 0,7° de los 45°
ok(r["aprueba"] and r["lado"] == "mesial" and abs(np.hypot(cb[0], cb[1]) - 6.5) < 0.01 and abs(cb[2] - 4) < 0.01
   and np.degrees(np.arccos(cb[:2] @ c45[:2] / np.hypot(cb[0], cb[1]))) < 0.8
   and abs(r["altura_sobre_margen_mm"] - 4.0) < 0.02,
   "el punto marcado: sale por la normal de la cara, lado y altura medidos", f"{r['lado']} {np.round(r['medido']['centro_bola'], 3)} h {r['altura_sobre_margen_mm']}")
r = op(est, {"malla": "arc", "punto": list(-4 * c45 + [0, 0, 4]), "cotas": cot})
ok(r["aprueba"] and r["lado"] == "distal", "del otro lado, distal", f"{r['lado']} {r.get('avisos')}")
r = op(est, {"malla": "arc", "punto": [0.5, 0.5, 7.0], "cotas": cot})
ok(not r["aprueba"] and "oclusal" in r["avisos"][0], "un clic en la cara de arriba se niega (no sale de costado)", r["avisos"][0][:70])
r = op(est, {"malla": "arc", "punto": [9.0, 0.0, 2.0], "cotas": cot})
ok(not r["aprueba"] and "se marca sobre su cara" in r["avisos"][0], "un clic lejos de la corona se niega", r["avisos"][0][:60])
r = op(est, {"malla": "otra", "lado": "distal", "altura_sobre_margen_mm": 4.0, "cotas": cot})
ok(not r["aprueba"] and "sólida" in r["avisos"][0], "sin corona sólida, lo dice", r["avisos"][0][:60])

print("TODO OK" if not fallos else f"{fallos} FALLAS")
sys.exit(1 if fallos else 0)
