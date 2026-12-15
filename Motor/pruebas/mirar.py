"""Pruebas de Motor/mirar.py — python3 pruebas/mirar.py

La imagen es para mirar, pero lo que muestra tiene que ser cierto: si una esfera sale ovalada o una pieza tapa a la
que tiene delante, el asistente describe otra cosa. Contra formas de medida conocida:

  1. Una esfera de radio r se ve como un disco de área π r² (en px, con `mm_por_px`), desde cualquier lado.
  2. Una caja de 10 × 20 × 4 mm vista desde +z es un rectángulo de 10 × 20 mm; desde +x, uno de 20 × 4.
  3. De dos esferas en fila, se ve la de adelante: el color del centro es el de la que está del lado de `desde`.
     Contraprueba: mirando desde el otro lado, se ve la otra.
     Y con triángulos grandes (un plano de dos triángulos delante de otro), ni un píxel de adelante deja ver el de
     atrás: con puntos al azar, uno de cada veinte se colaba (moteado).
  4. Una línea que rodea una esfera por el ecuador, vista desde arriba en diagonal: la mitad de adelante va en su
     color y la de atrás apagada. Contraprueba: desde el otro lado se invierten.
  5. El PNG se vuelve a leer igual (cabecera, tamaño y los mismos píxeles).
  6. `desde` nulo y `px` fuera de rango se niegan.
"""
import os
import struct
import sys
import zlib

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mirar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


def ocupado(r):
    img = r["imagen"].astype(int)
    return np.any(np.abs(img - np.array(mirar.FONDO)) > 0, axis=2)


# 1. esfera
esf = trimesh.creation.icosphere(subdivisions=5, radius=5.0)
for desde in ([0, 0, 1], [1, 2, -0.5]):
    r = mirar.pintar([(esf.vertices, esf.faces, mirar.COLORES["pieza"])], desde, px=512)
    area_mm2 = ocupado(r).sum() * r["mm_por_px"] ** 2
    esperado = np.pi * 25
    ok(abs(area_mm2 / esperado - 1) < 0.02, f"esfera r=5 desde {desde}: disco de π r² ({esperado:.1f} mm²)",
       f"{area_mm2:.1f} mm²")

# 2. caja
caja = trimesh.creation.box(extents=[10, 20, 4])
r = mirar.pintar([(caja.vertices, caja.faces, mirar.COLORES["pieza"])], [0, 0, 1], arriba=[0, 1, 0], px=600)
o = ocupado(r)
filas, cols = np.where(o)
ancho = (cols.max() - cols.min() + 1) * r["mm_por_px"]
alto = (filas.max() - filas.min() + 1) * r["mm_por_px"]
ok(abs(ancho - 10) < 0.15 and abs(alto - 20) < 0.15, "caja desde +z (arriba = +y): 10 × 20 mm", f"{ancho:.2f} × {alto:.2f}")
ok(o.sum() / (o.shape[0] * o.shape[1]) > 0 and abs(o.sum() * r["mm_por_px"] ** 2 - 200) < 4, "y llena: 200 mm²",
   f"{o.sum() * r['mm_por_px'] ** 2:.1f}")
r = mirar.pintar([(caja.vertices, caja.faces, mirar.COLORES["pieza"])], [1, 0, 0], arriba=[0, 0, 1], px=600)
filas, cols = np.where(ocupado(r))
ancho = (cols.max() - cols.min() + 1) * r["mm_por_px"]
alto = (filas.max() - filas.min() + 1) * r["mm_por_px"]
ok(abs(ancho - 20) < 0.15 and abs(alto - 4) < 0.15, "la misma caja desde +x (arriba = +z): 20 × 4 mm", f"{ancho:.2f} × {alto:.2f}")

# 3. oclusión: dos esferas en fila sobre z, roja en z=+10 y azul en z=-10 (mismo tamaño)
a = trimesh.creation.icosphere(subdivisions=4, radius=4.0)
roja = (a.vertices + [0, 0, 10], a.faces, (255, 0, 0))
azul = (a.vertices + [0, 0, -10], a.faces, (0, 0, 255))
for desde, cual in (([0, 0, 1], "roja"), ([0, 0, -1], "azul")):
    r = mirar.pintar([azul, roja], desde, px=256)
    c = r["imagen"][128, 128].astype(int)
    vista = "roja" if c[0] > c[2] else "azul"
    ok(vista == cual, f"desde {desde}: se ve la {cual}, la de adelante", c.tolist())

V = np.array([[-10, -10, 0], [10, -10, 0], [10, 10, 0], [-10, 10, 0]], float)
F = np.array([[0, 1, 2], [0, 2, 3]])
def colados_al_pintar(px, adelante=(V * 0.8, F)):
    r = mirar.pintar([(V + [0, 0, -3], F, (0, 0, 255)), (*adelante, (255, 0, 0))], [0.2, 0.3, 1], px=px)
    img = r["imagen"].astype(int)
    c, der, arr = (np.asarray(r[k]) for k in ("centro", "derecha", "arriba"))
    esq = np.array([[px / 2 + (q - c) @ der / r["mm_por_px"], px / 2 - (q - c) @ arr / r["mm_por_px"]] for q in V * 0.8])
    yy, xx = np.mgrid[0:px, 0:px] + 0.5
    adentro = np.ones((px, px), bool)  # a más de 2 px adentro de cada lado del cuadrilátero rojo (convexo)
    u, w = esq[1] - esq[0], esq[2] - esq[1]
    giro = np.sign(u[0] * w[1] - u[1] * w[0])
    for p0, p1 in zip(esq, np.roll(esq, -1, 0)):
        e = p1 - p0
        adentro &= giro * (e[0] * (yy - p0[1]) - e[1] * (xx - p0[0])) / np.hypot(*e) > 2
    return int((adentro & (img[..., 0] < 100)).sum()), int(adentro.sum())


for px in (256, 1024):
    colados, total = colados_al_pintar(px)
    ok(total > 1000 and colados == 0, f"plano de 2 triángulos delante de otro, {px} px: ningún píxel de atrás se cuela",
       f"{colados} de {total}")
# el mismo cuadrado como abanico de 400 agujas desde una esquina (triángulos de 16 mm × 0,1 mm, como los de un
# cilindro mal triangulado): con «el doble del lado más largo» pedían 8 M de puntos, se recortaba la grilla y salía un
# moiré. Y trae una cara de área cero (la esquina repetida), que no se pinta: sin normal salía una raya oscura
borde = np.vstack([np.c_[np.linspace(8, 8, 201), np.linspace(-8, 8, 201)], np.c_[np.linspace(8, -8, 201), np.full(201, 8)]])
Vf = np.vstack([[-8, -8, 0], np.c_[borde, np.zeros(len(borde))]])
Ff = np.array([[0, i, i + 1] for i in range(1, len(Vf) - 1)])
colados, total = colados_al_pintar(1024, (Vf, Ff))
ok(total > 1000 and colados == 0, "el mismo cuadrado hecho de 400 agujas, 1024 px: ningún píxel de atrás se cuela", f"{colados} de {total}")
pasos = mirar.PASOS_POR_PX
mirar.PASOS_POR_PX = 0.4  # contraprueba: con una grilla rala la prueba tiene que ver lo que se cuela
try:
    colados, total = colados_al_pintar(256)
finally:
    mirar.PASOS_POR_PX = pasos
ok(colados > 0, "contraprueba: con la grilla rala (0,4 pasos por px) sí se cuelan, y la prueba lo ve", f"{colados} de {total}")

# 4. línea tapada: ecuador de una esfera r=5, mirado desde (0, -1, 1): el lado -y está adelante
t = np.linspace(0, 2 * np.pi, 361)
ecuador = np.c_[5 * np.cos(t), 5 * np.sin(t), 0 * t]
amarillo = np.array(mirar.COLORES["linea"])
for desde, adelante in (([0, -1, 1], -1), ([0, 1, 1], 1)):
    r = mirar.pintar([(esf.vertices, esf.faces, mirar.COLORES["pieza"])], desde, lineas=[(ecuador, mirar.COLORES["linea"])], px=400)
    c, der, arr = (np.asarray(r[k]) for k in ("centro", "derecha", "arriba"))
    def color_en(q):
        x = int(200 + (q - c) @ der / r["mm_por_px"]); y = int(200 - (q - c) @ arr / r["mm_por_px"])
        return r["imagen"][y, x].astype(int)
    frente = color_en(np.array([0, 5 * adelante, 0]))
    atras = color_en(np.array([0, -5 * adelante, 0]))
    # apagada = 35 % de amarillo sobre la superficie: el azul (60 en el amarillo) queda lejos del pleno
    ok(np.array_equal(frente, amarillo) and atras[2] > 100 and atras[0] > 150,
       f"desde {desde}: el ecuador de adelante en su color, el de atrás apagado", f"{frente.tolist()} / {atras.tolist()}")

# 5. PNG
r = mirar.pintar([(esf.vertices, esf.faces, mirar.COLORES["pieza"])], [0, 0, 1], px=128)
datos = mirar.png(r["imagen"])
ancho, alto = struct.unpack(">II", datos[16:24])
i = datos.index(b"IDAT")
largo = struct.unpack(">I", datos[i - 4:i])[0]
crudo = zlib.decompress(datos[i + 4:i + 4 + largo])
filas = np.frombuffer(crudo, np.uint8).reshape(128, 1 + 128 * 3)
ok(datos[:8] == b"\x89PNG\r\n\x1a\n" and (ancho, alto) == (128, 128), "PNG: firma y 128 × 128")
ok(np.array_equal(filas[:, 1:].reshape(128, 128, 3), r["imagen"]), "y los mismos píxeles al releerlo")

# 6. se niega
for args, que in ((dict(desde=[0, 0, 0]), "desde nulo"), (dict(desde=[0, 0, 1], px=10), "px = 10")):
    try:
        mirar.pintar([(esf.vertices, esf.faces, (1, 1, 1))], **args)
        ok(False, f"{que} se niega")
    except ValueError as e:
        ok(True, f"{que} se niega", e)

print("TODO OK" if not fallos else f"{fallos} FALLAN")
sys.exit(1 if fallos else 0)
