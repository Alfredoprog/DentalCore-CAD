"""Pruebas de Motor/caso.py — python3 pruebas/caso.py

LO QUE MANDA ACÁ son dos aceptaciones del plan (etapa 2): reabrir el caso reproduce IDÉNTICO, y mover el escaneo al
azar da el mismo marco (≤ 1 µm y 0,01° después de deshacer el movimiento). Y una tercera que no se ve: que mesial
apunte a la línea media en los cuatro cuadrantes. Un marco con mesial y distal cambiados pone la corona girada 180°,
y se ve como un diente normal.

La escena analítica está en coordenadas del paciente R-A-S (+x derecha del paciente, +y anterior, +z superior), que es
dextrógira. Con +x a la IZQUIERDA ―levógira― la escena confirmaría el error de signo que tuvo la primera versión del
módulo, y que agarró el banco real: por eso las dos van juntas, y la 16 del banco se comprueba a la derecha del
paciente con la regla de la mano derecha.
"""
import json
import os
import shutil
import sys
import tempfile

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from caso import (abrir, biblioteca, geometria_arcada, guardar, malla, marco_pieza, mesial_en_y,  # noqa: E402
                  pieza, serializar, sha256_archivo)

fallos = 0
BANCO = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos")


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


# ══ LA ESCENA ANALÍTICA ═══════════════════════════════════════════════════════════════════════════════════════════
# Una arcada en herradura: encía como una banda de 14 mm de ancho barrida sobre la parábola y = 30 − x²/22, y dientes
# como cápsulas paradas sobre ella. La pieza a restaurar es un tronco de cono (el muñón) con el margen en su base. El
# contorno de la arcada es la curva paralela a la parábola a 7 mm, así que el vestibular verdadero es la normal de la
# parábola en el centro de la pieza, y mesial, su tangente hacia x = 0.
ANCHOS = [8.5, 6.5, 7.5, 7.0, 6.5, 10.0, 9.0]          # de central a segundo molar (una forma de prueba, no clínica)
SEPARACION = 18.0                                     # de la encía inferior a la superior


def _parabola():
    x = np.linspace(-30, 30, 60001)
    y = 30 - x ** 2 / 22
    s = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    return x, y, s - np.interp(0, x, s)


def _banda(medio=7.0, alto=8.0, x_de=-27.0, x_a=27.0):
    xs = np.arange(x_de, x_a + 1e-9, 1.0)
    p = np.c_[xs, 30 - xs ** 2 / 22]
    n = np.c_[xs / 11, np.ones_like(xs)]
    n /= np.linalg.norm(n, axis=1)[:, None]
    esquinas = [(+medio, 0), (-medio, 0), (-medio, -alto), (+medio, -alto)]
    V = np.vstack([np.c_[p + o * n, np.full(len(xs), z)] for o, z in esquinas])   # 4 tiras
    k = len(xs)
    F = []
    for a in range(4):
        b = (a + 1) % 4
        for i in range(k - 1):
            F += [[a * k + i, b * k + i, a * k + i + 1], [b * k + i, b * k + i + 1, a * k + i + 1]]
    for i in (0, k - 1):
        F += [[i, k + i, 2 * k + i], [i, 2 * k + i, 3 * k + i]]
    return V, np.array(F)


def _munon(r, alto=4.0, sectores=64):
    t = np.linspace(0, 2 * np.pi, sectores, endpoint=False)
    anillos = [(r + (0.65 * r - r) * h / alto, h) for h in np.linspace(0, alto, 9)]
    anillos += [(0.65 * r * f, alto) for f in (0.8, 0.6, 0.4, 0.2)]
    V = np.vstack([np.c_[rr * np.cos(t), rr * np.sin(t), np.full(sectores, h)] for rr, h in anillos] + [[0, 0, alto]])
    F = []
    for a in range(len(anillos) - 1):
        for i in range(sectores):
            j = (i + 1) % sectores
            F += [[a * sectores + i, a * sectores + j, (a + 1) * sectores + i],
                  [a * sectores + j, (a + 1) * sectores + j, (a + 1) * sectores + i]]
    c = len(V) - 1
    F += [[(len(anillos) - 1) * sectores + i, (len(anillos) - 1) * sectores + (i + 1) % sectores, c] for i in range(sectores)]
    return V, np.array(F), V[:sectores]


def arcada(cuadrantes, tallada=None):
    """Una arcada INFERIOR (dientes hacia +z) con las piezas de esos cuadrantes; la `tallada`, como muñón.

    Devuelve (V, F, margen, verdad). La superior es esta misma reflejada en z ―que NO es un paciente espejado: la
    izquierda sigue a la izquierda y lo anterior adelante―."""
    x, y, s = _parabola()
    partes, margen, verdad = [_banda()], None, None
    for q in cuadrantes:
        derecha = q in (1, 4)                         # derecha del paciente = +x
        acum = 0.0
        for i, w in enumerate(ANCHOS):
            centro_s = acum + w / 2
            acum += w
            xc = float(np.interp(centro_s if derecha else -centro_s, s, x))
            yc = 30 - xc ** 2 / 22
            fdi = 10 * q + i + 1
            if tallada is not None and fdi == tallada:
                V, F, M = _munon(0.45 * w)
                margen = M + [xc, yc, 0]
                partes.append((V + [xc, yc, 0], F))
                tg = np.array([1.0, -xc / 11, 0]); tg /= np.linalg.norm(tg)
                vest = np.array([xc / 11, 1.0, 0]); vest /= np.linalg.norm(vest)
                verdad = {"vestibular": vest, "mesial": -np.sign(xc) * tg, "oclusal": np.array([0, 0, 1.0])}
            else:
                c = trimesh.creation.capsule(height=4.0, radius=0.45 * w, count=[16, 16])
                partes.append((np.asarray(c.vertices) + [xc, yc, 2.0], np.asarray(c.faces)))
    V, F, n = [], [], 0
    for v, f in partes:
        V.append(v); F.append(f + n); n += len(v)
    return np.vstack(V), np.vstack(F), margen, verdad


def escena(fdi):
    """La arcada de la pieza con su muñón y el antagonista, en oclusión. Superior = la inferior reflejada en z."""
    q = fdi // 10
    sup = q in (1, 2)
    # la superior se arma como su homóloga inferior (16 → 46, 26 → 36: mismo lado) y se refleja en z
    V, F, M, v = arcada([4, 3] if sup else [3, 4], 10 * {1: 4, 2: 3}[q] + fdi % 10 if sup else fdi)
    Va, Fa, _, _ = arcada([4, 3] if sup else [1, 2])
    refl = np.array([1, 1, -1.0])
    if sup:      # la tallada se armó como su homóloga inferior y se refleja: queda en el cuadrante superior pedido
        V, M, Va = V * refl + [0, 0, SEPARACION], M * refl + [0, 0, SEPARACION], Va
        v = {**v, "oclusal": -v["oclusal"]}
    else:
        Va = Va * refl + [0, 0, SEPARACION]
    return V, F, M, Va, Fa, v


def angulo(a, b):
    return float(np.degrees(np.arccos(np.clip(np.dot(a, b) / np.linalg.norm(a) / np.linalg.norm(b), -1, 1))))


def rigida(semilla):
    g = np.random.default_rng(semilla)
    R = Rotation.random(random_state=semilla).as_matrix()
    T = np.eye(4); T[:3, :3] = R; T[:3, 3] = g.uniform(-100, 100, 3)
    return T


def mover(T, p):
    return np.asarray(p, float) @ T[:3, :3].T + T[:3, 3]


def invariante(nombre, fdi, M, V, F, Va, semilla):
    """El marco del escaneo movido por T tiene que ser el original seguido de T⁻¹ (≤ 1 µm, ≤ 0,01°)."""
    T = rigida(semilla)
    a = marco_pieza(fdi, M, V, F, Va)["mundo_a_pieza"]
    b = marco_pieza(fdi, mover(T, M), mover(T, V), F, mover(T, Va))["mundo_a_pieza"]
    esperado = a @ np.linalg.inv(T)
    giro = float(np.degrees(Rotation.from_matrix(b[:3, :3] @ esperado[:3, :3].T).magnitude()))
    lejos = np.linalg.norm(mover(b, mover(T, M)) - mover(a, M), axis=1).max()    # el margen, en el marco de la pieza
    ok(giro <= 0.01 and lejos <= 0.001,
       f"{nombre}: movido al azar, da el mismo marco", f"{giro:.1e}° · margen en el marco a {lejos * 1000:.1e} µm")


# ══ 0. LA TABLA DEL CUADRANTE ══════════════════════════════════════════════════════════════════════════════════════
ok([mesial_en_y(f) for f in (16, 26, 36, 46, 55, 65, 75, 85)] == [-1, 1, -1, 1, -1, 1, -1, 1],
   "Z × X es mesial en los cuadrantes 2 y 4 (y 6, 8) y distal en 1 y 3 (5, 7)")
for malo in (19, 90, 10, 3):
    try:
        mesial_en_y(malo)
        ok(False, f"{malo} no es FDI y se aceptó")
    except ValueError:
        pass
ok(True, "y un número que no es FDI se rechaza (19, 90, 10, 3)")

# ══ 1. ORIENTACIÓN EN LOS CUATRO CUADRANTES (analítico) ════════════════════════════════════════════════════════════
peor = {"oclusal": 0.0, "vestibular": 0.0, "mesial": 0.0}
todas, centrales = True, True
for fdi in (16, 14, 11, 21, 26, 36, 31, 41, 46):
    V, F, M, Va, Fa, v = escena(fdi)
    r = marco_pieza(fdi, M, V, F, Va)
    for k in peor:
        peor[k] = max(peor[k], angulo(r["ejes"][k], v[k]))
    R = r["mundo_a_pieza"][:3, :3]
    lm = r["comprobaciones"]["mesial_hacia_linea_media"]
    # los centrales están a 4,25 mm de la línea media: dentro de la franja en la que no se puede juzgar
    if fdi % 10 == 1:
        centrales &= lm["confirma"] is None and lm["coseno"] > 0.5 and any("no alcanza" in x for x in r["avisos"])
    todas &= (r["aprueba"] and (lm["confirma"] is True or fdi % 10 == 1)
              and r["comprobaciones"]["antagonista_confirma_oclusal"] is True
              and abs(np.linalg.det(R) - 1) < 1e-12 and np.allclose(R @ R.T, np.eye(3), atol=1e-12))
ok(peor["oclusal"] < 1e-6, "Z es la oclusal verdadera en las 9 piezas (16 14 11 21 26 36 31 41 46)",
   f"peor {peor['oclusal']:.1e}°")
ok(peor["vestibular"] < 1.0 and peor["mesial"] < 1.0,
   "X es la normal de la arcada y mesial la tangente hacia la línea media, en los cuatro cuadrantes",
   f"peor vestibular {peor['vestibular']:.2f}°, mesial {peor['mesial']:.2f}°")
ok(todas, "y las 9 aprueban, con la línea media y el antagonista confirmando, y la matriz es una rotación (det +1)")
ok(centrales, "los centrales quedan «no concluyente» con aviso (a 4,25 mm de la línea media, que en el banco erra "
   "hasta 6,2): ni confirman ni bloquean, aunque el coseno dé bien")

# la superior cubre las dos por reflexión: la 16 y la 46 (misma posición en x, una arriba y otra abajo) tienen el
# mismo vestibular y el mismo mesial, y oclusal opuesta
r16, r46 = (marco_pieza(f, *[escena(f)[i] for i in (2, 0, 1, 3)]) for f in (16, 46))
ok(angulo(r16["ejes"]["vestibular"], r46["ejes"]["vestibular"]) < 1e-6
   and angulo(r16["ejes"]["mesial"], r46["ejes"]["mesial"]) < 1e-6
   and angulo(r16["ejes"]["oclusal"], -r46["ejes"]["oclusal"]) < 1e-6,
   "16 y 46: mismo vestibular y mismo mesial, oclusal opuesta (por eso mesial_en_y cambia de signo)")

# CONTRAPRUEBA 1: el escaneo ESPEJADO (x → −x). Se ve igual de normal; mesial queda lejos de la línea media.
espejo = np.array([-1.0, 1, 1])
rechazos = []
for fdi in (16, 26, 36, 46, 14):
    V, F, M, Va, Fa, v = escena(fdi)
    r = marco_pieza(fdi, M * espejo, V * espejo, F, Va * espejo)
    rechazos.append(not r["aprueba"] and r["comprobaciones"]["mesial_hacia_linea_media"]["confirma"] is False
                    and "espejado" in " ".join(r["avisos"]))
ok(all(rechazos), "contraprueba: con el escaneo espejado ninguna aprueba, y el aviso dice «espejado»", str(rechazos))

# CONTRAPRUEBA 2: la pieza equivocada. La 26 declarada como 16 (lado contrario): no aprueba.
V, F, M, Va, Fa, v = escena(26)
r = marco_pieza(16, M, V, F, Va)
ok(not r["aprueba"], "contraprueba: la 26 declarada como 16 no aprueba",
   f"coseno {r['comprobaciones']['mesial_hacia_linea_media']['coseno']}")

# UN CUADRANTE NO DA VESTIBULAR: se pide.
Vq, Fq, Mq, vq = arcada([4], tallada=46)
recorte = Vq[:, 0] > 9.0                              # sólo la tira de premolares y molares
caras = Fq[recorte[Fq].all(1)]
usados = np.unique(caras)
nuevo = -np.ones(len(Vq), int); nuevo[usados] = np.arange(len(usados))
Vq, Fq = Vq[usados], nuevo[caras]
try:
    marco_pieza(46, Mq, Vq, Fq)
    ok(False, "con un escaneo de cuadrante el vestibular se adivinó")
except ValueError as e:
    ok("se declara" in str(e), "con un escaneo de cuadrante el vestibular no se adivina: se pide", str(e)[:110])
r = marco_pieza(46, Mq, Vq, Fq, vestibular=vq["vestibular"])
ok(angulo(r["ejes"]["vestibular"], vq["vestibular"]) < 1e-6 and r["procedencia"]["vestibular"] == "declarado"
   and angulo(r["ejes"]["mesial"], vq["mesial"]) < 1.0,
   "y declarado, se usa, queda anotado como declarado, y mesial sale bien igual",
   f"mesial a {angulo(r['ejes']['mesial'], vq['mesial']):.2f}°")

# ══ 2. INVARIANCIA (analítico) ═════════════════════════════════════════════════════════════════════════════════════
for i, fdi in enumerate((16, 41)):
    V, F, M, Va, Fa, v = escena(fdi)
    invariante(f"escena analítica, {fdi}", fdi, M, V, F, Va, 100 + i)

# ══ 3. EL BANCO REAL: orientación, invariancia y la mordida ═══════════════════════════════════════════════════════
if os.path.isdir(os.path.join(BANCO, "001_16")):
    def cargar(c):
        a = trimesh.load(os.path.join(BANCO, c, "arcada_preparada.stl"), process=True)
        ant = trimesh.load(os.path.join(BANCO, c, "antagonista.stl"), process=True)
        v = json.load(open(os.path.join(BANCO, c, "verdad.json")))
        return np.asarray(a.vertices), np.asarray(a.faces), np.asarray(ant.vertices), np.asarray(ant.faces), v

    centros = {c: np.array(json.load(open(os.path.join(BANCO, c, "verdad.json")))["margen_mm"]).mean(0)
               for c in ("001_11", "001_21", "001_16", "001_26")}
    medio_inc = (centros["001_11"] + centros["001_21"]) / 2
    medio_mol = (centros["001_16"] + centros["001_26"]) / 2
    # cada pieza contra las otras, sin pasar por la geometría de la arcada: hacia dónde queda «afuera» y la línea media
    afuera = {"001_16": centros["001_16"] - centros["001_26"], "001_26": centros["001_26"] - centros["001_16"],
              "001_11": centros["001_11"] - medio_mol}
    hacia_medio = {"001_16": medio_inc - centros["001_16"], "001_26": medio_inc - centros["001_26"],
                   "001_11": centros["001_21"] - centros["001_11"]}
    for i, c in enumerate(("001_16", "001_11", "001_26")):
        fdi = int(c[-2:])
        V, F, Va, Fa, v = cargar(c)
        M = np.array(v["margen_mm"])
        r = marco_pieza(fdi, M, V, F, Va)
        e = r["ejes"]
        cv = float(e["vestibular"] @ afuera[c] / np.linalg.norm(afuera[c]))
        cm = float(e["mesial"] @ hacia_medio[c] / np.linalg.norm(hacia_medio[c]))
        z_verdad = angulo(e["oclusal"], np.array(v["marco_mundo_a_pieza"])[2, :3])
        ok(r["aprueba"] and cv > 0.8 and cm > 0.8 and z_verdad < 20,
           f"{c}: vestibular hacia afuera y mesial hacia los centrales, medido contra las OTRAS piezas",
           f"cos vest {cv:.2f} · cos mesial {cm:.2f} · Z a {z_verdad:.1f}° del eje de inserción del banco")
        if fdi == 16:
            # que el escaneo NO esté espejado, con la regla de la mano derecha y nada del módulo: derecha = A × S.
            # S es contrario a la oclusal de una superior; A, de los molares a los centrales.
            A = medio_inc - medio_mol
            S = -e["oclusal"]
            derecha = np.cross(A, S)
            ok(float(derecha @ (centros["001_16"] - centros["001_26"])) > 0,
               "  y la 16 del segmentador cae a la DERECHA del paciente (A × S): el escaneo no está espejado, así que "
               "el banco puede juzgar la tabla del cuadrante")
            # la arcada inferior: misma línea media que la superior, mirando hacia el mismo lado
            gi, gs = geometria_arcada(Va, Fa), geometria_arcada(V, F)
            ok(gi["completa"] and angulo(gi["adelante"] - (gi["adelante"] @ S) * S,
                                         gs["adelante"] - (gs["adelante"] @ S) * S) < 15,
               "  la inferior del mismo caso da una arcada completa con la misma dirección anterior",
               f"{angulo(gi['adelante'], gs['adelante']):.1f}°")
        if fdi in (16, 11):
            invariante(f"{c} (banco real)", fdi, M, V, F, Va, 200 + i)
        if fdi == 11:
            ok(r["comprobaciones"]["antagonista_confirma_oclusal"] is False and r["avisos"],
               "  001_11: el antagonista dice lo contrario que el muñón (sobremordida) y se avisa, sin cambiar Z")
    # LA LÍNEA MEDIA, contra el medio de 11 y 21 del segmentador. 006 es la peor del banco: el eje de momentos erraba
    # 10,3 mm ahí, y su 21 salía «espejado» con el marco bien.
    SEG = os.path.join(os.path.dirname(BANCO), "seg")
    for k, tope in (("001", 2.0), ("006", 6.5)):
        V, F, *_ = cargar(f"{k}_21")
        g = geometria_arcada(V, F)
        lat = np.cross(g["normal"], g["adelante"]); lat /= np.linalg.norm(lat)
        medio = sum(trimesh.load(os.path.join(SEG, f"{k}_UpperJawScan", f"{n}.stl")).vertices.mean(0) for n in ("11", "21")) / 2
        err = abs(float((g["punto_anterior"] - medio) @ lat))
        ok(err <= tope, f"{k}: la línea media del contorno (eje de simetría) cae a ≤ {tope} mm del medio de los centrales",
           f"{err:.1f} mm")
    V, F, Va, Fa, v = cargar("006_21")
    r = marco_pieza(21, np.array(v["margen_mm"]), V, F, Va)
    ok(r["aprueba"] and r["comprobaciones"]["mesial_hacia_linea_media"]["confirma"] is None,
       "006_21 (el 21 más lejos de la línea media estimada) ya no sale «espejado»: queda no concluyente")
else:
    ok(False, f"falta el banco en {BANCO}: sin datos reales esta prueba no dice nada de los escaneos")

# ══ 4. EL DOCUMENTO: ida y vuelta idéntica ══════════════════════════════════════════════════════════════════════════
tmp = tempfile.mkdtemp(prefix="caso_")
try:
    V, F, M, Va, Fa, v = escena(16)
    trimesh.Trimesh(V, F, process=False).export(os.path.join(tmp, "arcada.stl"))
    trimesh.Trimesh(Va, Fa, process=False).export(os.path.join(tmp, "antagonista.stl"))
    a = trimesh.load(os.path.join(tmp, "arcada.stl"), process=True)
    b = trimesh.load(os.path.join(tmp, "antagonista.stl"), process=True)
    mallas = {"arcada": malla(os.path.join(tmp, "arcada.stl"), len(a.vertices), len(a.faces), "arcada_preparada"),
              "antagonista": malla(os.path.join(tmp, "antagonista.stl"), len(b.vertices), len(b.faces), "antagonista")}
    marco = marco_pieza(16, M, a.vertices, a.faces, b.vertices)
    raro = 0.1 + 0.2                                  # 0.30000000000000004: si se redondea, no vuelve
    par = {"espaciador_mm": {"valor": raro, "fuente": "valor de prueba, no clínico"}}
    p = pieza(16, marco, M, "arcada", par, biblioteca(16), {"modulo": "prueba"})
    ruta = os.path.join(tmp, "caso.json")
    escrito = guardar(ruta, mallas, [p])
    abierto = abrir(ruta)
    texto = open(ruta, encoding="utf-8").read()
    d = abierto["documento"]
    ok(abierto["aprueba"] and all(m["estado"] == "igual" for m in abierto["mallas"].values()),
       "reabre con las dos mallas iguales a su hash", str(abierto["avisos"]))
    ok(d == escrito and serializar(d) == texto, "y lo leído es lo escrito, y volver a escribirlo da los mismos bytes")
    T0 = np.array(d["piezas"][0]["marco"]["mundo_a_pieza"])
    ok(np.array_equal(T0, marco["mundo_a_pieza"]) and d["piezas"][0]["parametros"]["espaciador_mm"]["valor"] == raro
       and np.array_equal(np.array(d["piezas"][0]["margen"]["puntos_mm"]), M),
       "y los números vuelven BIT a bit: la matriz, el margen y 0.1 + 0.2")
    # REABRIR REPRODUCE IDÉNTICO: con las mallas que el documento nombra y el margen que guarda, el marco sale igual
    a2 = trimesh.load(abierto["mallas"]["arcada"]["ruta"], process=True)
    b2 = trimesh.load(abierto["mallas"]["antagonista"]["ruta"], process=True)
    T1 = marco_pieza(16, np.array(d["piezas"][0]["margen"]["puntos_mm"]), a2.vertices, a2.faces,
                     b2.vertices)["mundo_a_pieza"]
    ok(np.array_equal(T1, T0), "reabrir y recalcular el marco da la MISMA matriz, bit a bit")
    ok(d["mallas"]["arcada"]["ruta"] == "arcada.stl" and tmp not in texto,
       "las mallas van por ruta relativa: la carpeta del caso (la del paciente) no queda escrita adentro")
    ok(d["piezas"][0]["marco"]["procedencia"]["modulo"] == "caso" and len(d["procedencia"]["version"]) == 16,
       "y cada campo dice qué módulo lo produjo y con qué código", d["procedencia"]["version"])

    # CONTRAPRUEBA: una malla CAMBIADA cambia el hash, y abrir lo dice (no lo deja pasar callado)
    antes = sha256_archivo(os.path.join(tmp, "arcada.stl"))
    crudo = bytearray(open(os.path.join(tmp, "arcada.stl"), "rb").read())
    crudo[200] ^= 0x01                                # un bit de una coordenada
    open(os.path.join(tmp, "arcada.stl"), "wb").write(bytes(crudo))
    r = abrir(ruta)
    ok(sha256_archivo(os.path.join(tmp, "arcada.stl")) != antes and not r["aprueba"]
       and r["mallas"]["arcada"]["estado"] == "cambio" and r["mallas"]["antagonista"]["estado"] == "igual"
       and "CAMBIÓ" in r["avisos"][0],
       "contraprueba: un bit cambiado en la arcada cambia su hash, y abrir dice cuál cambió y no aprueba",
       r["avisos"][0][:90])
    os.remove(os.path.join(tmp, "antagonista.stl"))
    r = abrir(ruta)
    ok(r["mallas"]["antagonista"]["estado"] == "falta" and not r["aprueba"], "y una malla ausente, también")

    # LAS NEGATIVAS
    def niega(f, que, texto_esperado):
        try:
            f()
            ok(False, que, "se aceptó")
        except ValueError as e:
            ok(texto_esperado in str(e), que, str(e)[:100])
    niega(lambda: pieza(16, marco, M, "arcada", {"espaciador_mm": {"valor": 0.04}}),
          "un parámetro sin fuente no se guarda", "fuente")
    niega(lambda: pieza(16, marco, M, "arcada", {"espaciador_mm": {"valor": 0.04, "fuente": "  "}}),
          "ni con la fuente en blanco", "fuente")
    con_nan = pieza(16, marco, M, "arcada", {"x": {"valor": float("nan"), "fuente": "prueba"}})
    niega(lambda: guardar(ruta, mallas, [con_nan]), "un NaN no se guarda como null", "no es finito")
    afuera_m = {**mallas, "otra": {**mallas["arcada"], "ruta": os.path.join(os.path.dirname(tmp), "x.stl")}}
    niega(lambda: guardar(ruta, afuera_m, [p]), "una malla fuera de la carpeta del caso no se referencia", "fuera")
    niega(lambda: guardar(ruta, mallas, [p, p]), "la misma pieza dos veces, tampoco", "dos veces")
    doc = json.load(open(ruta)); doc["version"] = 99
    json.dump(doc, open(os.path.join(tmp, "nuevo.json"), "w"))
    niega(lambda: abrir(os.path.join(tmp, "nuevo.json")), "un caso de una versión más nueva no se lee a medias",
          "más nuevo")

    # EL BANCO REAL, por enlace (no se escribe nada en el banco): hashes de archivos de 13 MB
    if os.path.isdir(os.path.join(BANCO, "001_16")):
        real = os.path.join(tmp, "real")
        os.makedirs(real)
        for n in ("arcada_preparada.stl", "antagonista.stl"):
            os.symlink(os.path.join(BANCO, "001_16", n), os.path.join(real, n))
        V, F, Va, Fa, v = cargar("001_16")
        M = np.array(v["margen_mm"])
        mr = {"arcada": malla(os.path.join(real, "arcada_preparada.stl"), len(V), len(F), "arcada_preparada"),
              "antagonista": malla(os.path.join(real, "antagonista.stl"), len(Va), len(Fa), "antagonista")}
        esc = guardar(os.path.join(real, "caso.json"), mr, [pieza(16, marco_pieza(16, M, V, F, Va), M, "arcada")])
        ab = abrir(os.path.join(real, "caso.json"))
        ok(ab["aprueba"] and ab["documento"] == esc, "el caso 001_16 del banco va y vuelve igual, con sus hashes")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ══ EL ESPEJO DE LA ARCADA ════════════════════════════════════════════════════════════════
# Una arcada sintética simétrica respecto de x = 0 (una U de esferas de radios distintos sobre una placa) movida y girada
# al azar. El espejo registrado tiene que llevar cada esfera sobre su contralateral (< 0,1 mm) y ser una reflexión
# (det −1), aunque el diente de un lado se saque del registro y haya encía escaneada de un solo lado. Contraprueba: la
# reflexión por el plano del contorno SIN el registro deja las esferas corridas (la encía corre la línea media).
from caso import espejo_de_arcada  # noqa: E402
from registro_preop import aplicar  # noqa: E402

rng = np.random.default_rng(3)
radios = [4.3, 3.6, 4.0, 3.8, 4.6, 5.2, 5.0]
partes, centros = [], {}
for i, r in enumerate(radios):
    t = 0.18 + 0.2 * i
    for lado in (1, -1):
        cen = np.array([lado * 24 * np.sin(t), 30 * np.cos(t), r * 0.6])
        e = trimesh.creation.icosphere(subdivisions=3, radius=r)
        e.apply_translation(cen)
        partes.append(e)
        centros[(i, lado)] = cen
placa = trimesh.creation.box([60, 45, 1.0])
placa.apply_translation([0, 15, -0.5])
# encía escaneada de un solo lado (como el vestíbulo más escaneado de 006): corre la línea media del contorno
extra = trimesh.creation.box([8.0, 30.0, 1.0])
extra.apply_translation([34.0, 12.0, -0.5])
extra = trimesh.Trimesh(*trimesh.remesh.subdivide_to_size(extra.vertices, extra.faces, max_edge=1.0))  # no es miga
arc = trimesh.util.concatenate(partes + [placa, extra])
Rm = Rotation.from_rotvec(rng.normal(size=3) * 0.3).as_matrix()
tm = rng.normal(size=3) * 10
Va = arc.vertices @ Rm.T + tm
mueve = lambda p: np.asarray(p) @ Rm.T + tm  # noqa: E731
ga = geometria_arcada(Va, arc.faces)
fuera = np.linalg.norm(Va - mueve(centros[(1, 1)]), axis=1) < radios[1] + 0.01   # el «tallado» de un lado
A = espejo_de_arcada(Va, arc.faces, ga, excluir=fuera)
err = max(float(np.linalg.norm(aplicar(A, mueve(centros[(i, 1)])[None])[0] - mueve(centros[(i, -1)])))
          for i in range(len(radios)))
ok(err < 0.1 and abs(np.linalg.det(A[:3, :3]) + 1) < 1e-6,
   "espejo de la arcada: cada diente cae sobre su contralateral, con uno sacado del registro", f"peor {err:.3f} mm")
w = np.cross(ga["normal"], ga["adelante"])
w /= np.linalg.norm(w)
S = lambda p: p - 2 * ((p - ga["punto_anterior"]) @ w) * w  # noqa: E731
err0 = max(float(np.linalg.norm(S(mueve(centros[(i, 1)])) - mueve(centros[(i, -1)]))) for i in range(len(radios)))
ok(err0 > 1.0, "contraprueba: sin el registro, la reflexión por el plano del contorno deja los dientes corridos",
   f"{err0:.3f} mm")

# LA DIRECCIÓN OCLUSAL SIN ANTAGONISTA (`oclusal_de_la_arcada`): contra el signo que da el antagonista
# (`ferula.eje_de_la_arcada`) en dos pacientes; con las caras dadas vuelta da lo mismo (no mira el bobinado); una esfera
# cerrada no es una arcada y se niega
import trimesh as _tm  # noqa: E402
from caso import oclusal_de_la_arcada  # noqa: E402
from ferula import eje_de_la_arcada  # noqa: E402
_B = os.path.expanduser("~/Desktop/datasets/banco_preparaciones/casos")
for _c in ("001_11", "014_14"):
    if not os.path.isdir(os.path.join(_B, _c)):
        print(f"(sin el banco: {_c} no se prueba)")
        continue
    _a, _n = _tm.load(os.path.join(_B, _c, "arcada_preparada.stl")), _tm.load(os.path.join(_B, _c, "antagonista.stl"))
    _Va, _Fa = np.asarray(_a.vertices), np.asarray(_a.faces)
    _o, _r = oclusal_de_la_arcada(_Va, _Fa), eje_de_la_arcada(_Va, _Fa, np.asarray(_n.vertices))
    _ov = oclusal_de_la_arcada(_Va, _Fa[:, ::-1])
    ok(_o @ _r > 0.999 and np.allclose(_o, _ov), f"{_c}: la dirección oclusal sin antagonista es la que da el antagonista "
       f"y no cambia con las caras dadas vuelta", f"{np.round(_o, 3)} · {np.round(_r, 3)}")
try:
    _e = _tm.creation.icosphere(subdivisions=3, radius=20.0)
    oclusal_de_la_arcada(np.asarray(_e.vertices), np.asarray(_e.faces))
    ok(False, "una esfera cerrada se niega")
except ValueError as _x:
    ok(True, "contraprueba: una esfera cerrada no es una arcada y se niega", str(_x)[:90])

print(f"\n{'Todo OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
