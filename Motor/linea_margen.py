"""LA LÍNEA DE MARGEN: la curva de terminación de una preparación, sobre la superficie.

QUÉ ES. El borde donde termina el tallado del diente y empieza el diente sano. La corona
tiene que cerrar exactamente ahí: si queda corta, se ve una banda de preparación y entra
saliva; si se pasa, invade el espacio biológico y la encía se inflama. Es la curva que
define toda la restauración, y todo lo que sigue —recorte, offset, cierre— se apoya en ella.

POR QUÉ LA DIBUJA EL PROFESIONAL Y NO LA DETECTA UNA RED.

No es una limitación nuestra: es el estado del arte, y está medido.

  · El trabajo publicado más reciente sobre extracción automática de margen en incisivos
    reporta **7 de 13** casos dentro del umbral clínico de 200 µm.
  · **En el CAD dental habitual tampoco se detecta**: la dibuja el técnico, y la generación
    automática de corona la recibe como ENTRADA, no la produce.

Automatizarla es una mejora posterior, no un requisito. Lo que sí es requisito es que la
curva que el profesional dibuja **quede sobre la superficie**, y de eso se ocupa este módulo.

POR QUÉ GEODÉSICA Y NO UNA POLILÍNEA NI UNA SPLINE PROYECTADA.

Entre dos puntos de una preparación, el segmento recto **atraviesa el diente**: se mete por
dentro del esmalte en las zonas convexas y flota en el aire en las cóncavas. Una spline
suavizada empeora las dos cosas. Sobre un margen, donde la tolerancia es de 200 µm, un
milímetro de "atajo" por dentro del diente es un error de cinco veces la tolerancia.

La curva correcta es la GEODÉSICA: el camino más corto **medido sobre la superficie**. Por
construcción no se despega ni se hunde, porque sólo pasa por aristas y vértices de la malla.

CÓMO. `potpourri3d` (MIT) sobre `geometry-central` (MIT), con `EdgeFlipGeodesicSolver`:
parte de un camino inicial y lo endereza con volteos de arista hasta que es geodésico.

MEDIDO el 27/08/2026 sobre `001_UpperJawScan.stl` —un escaneo intraoral real de 210.504
triángulos y 13 componentes—: solver en **0,23 s**, cada tramo en **6 a 30 ms**. Una línea
de diez puntos se recalcula entera en ~0,2 s, o sea que se puede editar en vivo.

LA ADVERTENCIA QUE HAY QUE DECIR. El método de volteo de aristas es iterativo y su propia
documentación avisa que **no garantiza la geodésica globalmente más corta**: puede caer en
otro mínimo local. Para un margen no importa —los puntos de anclaje están a milímetros y el
profesional ve el resultado—, pero significa que la curva depende del camino inicial, y por
eso `linea_margen()` es determinista a propósito: mismos anclajes, misma curva.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from distancia import mas_cercano

#: Tolerancia clínica del margen. Sale de la literatura de extracción automática, donde se
#: usa como el error que un técnico humano considera aceptable. Todo lo que este módulo
#: promete se verifica contra este número.
TOLERANCIA_MM = 0.200

#: Distancia máxima que se acepta mover un clic del profesional para engancharlo a un
#: vértice. Más que esto y no se está corrigiendo la puntería: se está inventando otro punto.
SNAP_MAX_MM = 1.0


@dataclass
class LineaMargen:
    """La curva, con todo lo que hace falta para poder responder por ella."""
    puntos: np.ndarray                      #: (N,3) la polilínea sobre la superficie, en mm
    anclajes: list[int]                     #: índices de vértice que el profesional marcó
    cerrada: bool                           #: si se cerró el último tramo contra el primero
    largo_mm: float
    #: De dónde salió: qué malla, cuántas caras, y si los anclajes se movieron al enganchar.
    procedencia: dict = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.puntos)


def enganchar(vertices: np.ndarray, clics: np.ndarray,
              maximo_mm: float = SNAP_MAX_MM) -> tuple[list[int], np.ndarray]:
    """Lleva cada clic al vértice más cercano. Devuelve los índices y cuánto se movió cada uno.

    Se engancha a un VÉRTICE y no a un punto cualquiera de la cara porque el solver de
    geodésicas trabaja entre vértices. El desplazamiento se devuelve para poder informarlo:
    si un clic se movió 0,8 mm, el profesional marcó una cosa y la curva pasa por otra, y eso
    tiene que verse.
    """
    from scipy.spatial import cKDTree

    d, idx = cKDTree(np.asarray(vertices, float)).query(np.asarray(clics, float))
    if np.any(d > maximo_mm):
        peor = int(np.argmax(d))
        raise ValueError(
            f"el clic {peor} quedó a {d[peor]:.2f} mm del vértice más cercano, por encima "
            f"de {maximo_mm} mm. O no cayó sobre la malla, o la malla es demasiado gruesa "
            f"ahí. No se engancha a ciegas.")
    return [int(i) for i in idx], np.asarray(d, float)


def linea_margen(vertices: np.ndarray, caras: np.ndarray, anclajes,
                 cerrada: bool = True) -> LineaMargen:
    """La curva geodésica que pasa por `anclajes`, en ese orden, sobre la superficie.

    `anclajes` son índices de vértice. Con `cerrada`, agrega el tramo del último al primero:
    un margen SIEMPRE es cerrado —da la vuelta al diente— y dejarlo abierto haría que el
    recorte posterior no divida el espacio en adentro y afuera.
    """
    import potpourri3d as pp3d

    V = np.ascontiguousarray(np.asarray(vertices, float))
    F = np.ascontiguousarray(np.asarray(caras, np.int32))
    a = [int(x) for x in anclajes]
    if len(a) < 2:
        raise ValueError("hacen falta al menos dos anclajes para que haya curva.")
    if cerrada and len(a) < 3:
        raise ValueError("una curva cerrada necesita al menos tres anclajes.")

    solver = pp3d.EdgeFlipGeodesicSolver(V, F)
    pares = list(zip(a, a[1:])) + ([(a[-1], a[0])] if cerrada else [])

    tramos = []
    for i, (p, q) in enumerate(pares):
        if p == q:
            raise ValueError(f"el tramo {i} va de un vértice a sí mismo: hay anclajes repetidos.")
        camino = np.asarray(solver.find_geodesic_path(p, q), float)
        if len(camino) < 2:
            raise ValueError(
                f"el tramo {i} (v{p}→v{q}) no devolvió camino. Suele significar que los dos "
                f"anclajes caen en COMPONENTES CONEXAS distintas de la malla: sobre la "
                f"superficie no hay forma de ir de uno al otro.")
        # El primer punto de cada tramo repite el último del anterior: se saltea al concatenar.
        tramos.append(camino if not tramos else camino[1:])

    pts = np.vstack(tramos)
    largo = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
    return LineaMargen(
        puntos=pts, anclajes=a, cerrada=cerrada, largo_mm=largo,
        procedencia={"vertices": int(len(V)), "caras": int(len(F)),
                     "anclajes": len(a), "tramos": len(pares),
                     "metodo": "EdgeFlipGeodesicSolver/geometry-central"},
    )


def separacion_a_la_malla(puntos: np.ndarray, vertices: np.ndarray,
                          caras: np.ndarray) -> dict:
    """Cuánto se despega la curva de la superficie. **Es la verificación que importa.**

    Una curva de margen que flota sobre el diente o se hunde adentro no sirve para recortar
    nada, y a ojo se ve idéntica a una buena. Se mide punto a punto contra el TRIÁNGULO más
    cercano —no contra el vértice más cercano, que daría el error de discretización de la
    malla y no el de la curva—.
    """
    import trimesh

    m = trimesh.Trimesh(np.asarray(vertices, float), np.asarray(caras), process=False)
    from distancia import mas_cercano
    d = mas_cercano(m, np.asarray(puntos, float))[1]
    return {"max_mm": float(d.max()), "media_mm": float(d.mean()),
            "p95_mm": float(np.percentile(d, 95)),
            "dentro_tolerancia": bool(d.max() <= TOLERANCIA_MM)}


# ═════════════════════════════════════════════════════════════════════════════════════════
# SUAVIZADO
# ═════════════════════════════════════════════════════════════════════════════════════════

#: Los mismos factores que `suavizar_malla.taubin`, y por la misma razón. El suavizado
#: laplaciano común encoge sin parar —una curva cerrada termina en un punto—. Taubin alterna
#: un paso hacia adentro con factor lambda y uno hacia afuera con mu ligeramente mayor en
#: magnitud, y el encogimiento se cancela. Sobre una malla eso conserva el volumen; sobre una
#: curva cerrada, conserva el largo.
LAMBDA = 0.5
MU = -0.53

#: Tope de iteraciones. No es arbitrario: por encima de esto el suavizado deja de converger y
#: la curva se ALARGA. Medido sobre una esfera con un zigzag de ±3,5 mm — ver el docstring de
#: `suavizar_margen()`, que tiene el barrido entero.
MAX_ITERACIONES = 200

#: A partir de acá el suavizado AVISA de cuánto movió la curva. No es un tope que se hace
#: cumplir, y la razón es un resultado medido: el corrimiento está acotado por el temblor de
#: la mano, no por las iteraciones. Con un temblor de ±200 µm, satura en ~168 µm y ahí se
#: queda por más que se suavice:
#:
#:     iteraciones      2     5     8    10    15    20    40    80
#:     corrimiento µm  98   124   149   160   168   168   166   158
#:     quiebre máx °   16,9  16,6  16,3  16,1  15,6  15,2  13,8  12,3
#:
#: O sea que el suavizado no puede correr el margen más allá del ruido que le está sacando.
#: Un corrimiento grande no es un defecto del suavizado: **es la medida de lo tembloroso que
#: fue el trazo**, y eso el profesional lo tiene que ver, no que se lo tapen.
AVISO_CORRIMIENTO_MM = TOLERANCIA_MM / 2


def _un_paso(P: np.ndarray, factor: float, cerrada: bool) -> np.ndarray:
    """Un paso de promediado con los dos vecinos. `factor` positivo suaviza, negativo infla."""
    if cerrada:
        ant, sig = np.roll(P, 1, axis=0), np.roll(P, -1, axis=0)
        return P + factor * (0.5 * (ant + sig) - P)
    Q = P.copy()
    Q[1:-1] = P[1:-1] + factor * (0.5 * (P[:-2] + P[2:]) - P[1:-1])
    return Q                                   # los extremos no se mueven


#: Por qué 10 y no más: casi todo el redondeo pasa en las primeras iteraciones (el quiebre
#: máximo cae de 22,9° a 16,9° en DOS), y de ahí en adelante el rendimiento decae. Ver la
#: tabla de `AVISO_CORRIMIENTO_MM`.
ITERACIONES = 10


def suavizar_margen(linea: "LineaMargen", vertices: np.ndarray, caras: np.ndarray,
                    iteraciones: int = ITERACIONES) -> "LineaMargen":
    """Redondea los quiebres de la curva SIN despegarla de la superficie.

    POR QUÉ HACE FALTA. La geodésica es localmente recta dentro de cada tramo, pero en cada
    anclaje hay un quiebre: el profesional marcó ocho puntos y la curva dobla en los ocho. Un
    margen real no tiene esquinas ―la fresa no las hace― y una corona construida sobre una
    curva con vértices angulosos arrastra ese ángulo a su borde.

    POR QUÉ SE PROYECTA EN CADA PASO Y NO AL FINAL. Suavizar mueve los puntos por el aire:
    el promedio de dos vecinos sobre una superficie curva cae POR DENTRO de ella. Si se
    suaviza veinte veces y se proyecta una sola vez al final, la curva se hundió tanto que la
    proyección puede devolverla a la cara equivocada ―el otro lado de una tronera, la pared
    del diente vecino―. Proyectando en cada paso, el desvío nunca pasa de lo que se movió en
    UN paso, que es una fracción del tamaño de un triángulo.

    Es el mismo error que ya está documentado en `suavizar_malla.py`: difuminar la máscara y
    reumbralizar al final no es lo mismo que mover los vértices con cuidado.

    HASTA DÓNDE LLEGA ESTE SUAVIZADO, MEDIDO. No reforma la curva: le saca los quiebres.
    Barrido sobre una esfera de radio 10 con un zigzag deliberado de ±3,5 mm de amplitud:

        iteraciones     0      10      30     100     300    1000
        largo (mm)   419,9   399,2   396,3   396,6   406,6   460,9

    Converge en ~396 mm ―un 6% menos― y **nunca se acerca al círculo máximo de 62,8 mm**.
    Pasadas ~300 iteraciones empieza a empeorar, porque el promediado y la proyección se
    pelean y la curva se enreda.

    **Que no reforme es lo correcto, no una limitación.** Si el suavizado pudiera convertir un
    zigzag en un círculo, estaría moviendo el margen milímetros de donde lo puso el
    profesional, sobre una tolerancia de 200 µm. Lo que tiene que hacer es redondear la
    esquina de cada anclaje sin mover la curva de su sitio, y por eso el número de iteraciones
    está topeado: más no suaviza mejor, suaviza peor.
    """
    if int(iteraciones) > MAX_ITERACIONES:
        raise ValueError(
            f"{iteraciones} iteraciones: por encima de {MAX_ITERACIONES} el suavizado deja de "
            f"converger y la curva empieza a alargarse (medido: 396,6 mm a 100 iteraciones, "
            f"460,9 a 1000). Si hace falta más, el problema no es el suavizado: son los "
            f"anclajes.")
    import trimesh

    P = np.array(linea.puntos, float)
    cerrada = bool(linea.cerrada)
    if cerrada and len(P) > 1 and np.allclose(P[0], P[-1]):
        P = P[:-1]                             # el punto repetido rompería el promediado
    if len(P) < 4:
        return linea

    m = trimesh.Trimesh(np.asarray(vertices, float), np.asarray(caras), process=False)

    def pegar(Q):
        cerca, _, _ = mas_cercano(m, Q)
        return np.asarray(cerca, float)

    for _ in range(int(iteraciones)):
        P = pegar(_un_paso(P, LAMBDA, cerrada))
        P = pegar(_un_paso(P, MU, cerrada))

    if cerrada:
        P = np.vstack([P, P[0]])               # se vuelve a cerrar explícitamente

    largo = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
    # Cuánto se movió la curva. Es lo que hay que poder mirar: un margen que se suavizó
    # tanto que se corrió 300 µm ya no está donde el profesional lo dibujó.
    from scipy.spatial import cKDTree
    corrim = float(cKDTree(np.asarray(linea.puntos, float)).query(P)[0].max())
    proc = dict(linea.procedencia)
    proc.update(suavizado={"iteraciones": int(iteraciones), "lambda": LAMBDA, "mu": MU,
                           "largo_antes_mm": round(linea.largo_mm, 4),
                           "corrimiento_max_mm": round(corrim, 4),
                           "aviso_corrimiento": bool(corrim > AVISO_CORRIMIENTO_MM)})
    return LineaMargen(puntos=P, anclajes=linea.anclajes, cerrada=cerrada,
                       largo_mm=largo, procedencia=proc)


def quiebre(puntos: np.ndarray, cerrada: bool = True, escala_mm: float = 0.5) -> dict:
    """Cuánto dobla la curva, en grados, medido A ESCALA y no punto a punto.

    POR QUÉ NO PUNTO A PUNTO. Una geodésica de volteo de aristas va saltando de arista en
    arista, así que entre dos puntos consecutivos hay giros bruscos **por construcción**: son
    la discretización de la malla, no esquinas de la curva. Medidos así, dos curvas que a ojo
    son distintas dan casi lo mismo.

    Se probaron dos métricas antes de esta:
      · el PROMEDIO punto a punto — 5,12° antes y 5,11° después de un suavizado que cambia la
        curva por completo. Ciego: lo domina el ruido de discretización;
      · el p99 punto a punto — detecta algo (162° → 121°) pero sigue midiendo el zigzag de
        las aristas y no las esquinas.

    Lo que se hace acá es **remuestrear la curva cada `escala_mm`** y medir el giro sobre esa
    polilínea. A media décima de milímetro el zigzag de aristas se promedia y lo que queda es
    la forma real, que es la que le importa a una fresa.
    """
    P = np.asarray(puntos, float)
    if cerrada and len(P) > 1 and np.allclose(P[0], P[-1]):
        P = P[:-1]
    if len(P) < 4:
        return {"medio": 0.0, "p99": 0.0, "max": 0.0, "n": 0}

    cerrar = np.vstack([P, P[0]]) if cerrada else P
    paso = np.linalg.norm(np.diff(cerrar, axis=0), axis=1)
    arco = np.concatenate([[0.0], np.cumsum(paso)])
    n = max(8, int(arco[-1] / max(escala_mm, 1e-6)))
    objetivo = np.linspace(0.0, arco[-1], n, endpoint=not cerrada)
    R = np.column_stack([np.interp(objetivo, arco, cerrar[:, k]) for k in range(3)])

    a = np.roll(R, 1, axis=0) - R
    b = np.roll(R, -1, axis=0) - R
    na, nb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
    val = na * nb > 1e-12
    cos = np.clip((a[val] * b[val]).sum(1) / (na[val] * nb[val]), -1, 1)
    g = np.degrees(np.pi - np.arccos(cos))
    return {"medio": float(g.mean()), "p99": float(np.percentile(g, 99)),
            "max": float(g.max()), "n": int(val.sum())}


#: Un cruce que encierra menos curva que esto no es un ocho. MEDIDO el 08/12 en los 137 márgenes verdaderos del banco
#: (casos + carillas): las dos coronas anteriores con festoneado más alto (016_11 y 016_21, 10,7 mm de varianza a lo
#: largo del eje) dan, vistas desde el plano medio, un rulo entre tramos a dos de distancia (~0,3 mm de curva) donde la
#: línea baja casi paralela al eje. Un anclaje suelto o fuera de orden encierra varios mm (los anclajes van a 3–4 mm).
RULO_MIN_MM = 1.0


def autocruces(puntos: np.ndarray) -> dict:
    """Cuántas veces la curva cerrada se corta a sí misma, vista desde su eje.

    POR QUÉ. Separación y quiebre miden que la curva se apoye en la malla y cuánto dobla: una curva en ocho —un clic
    suelto en la encía, un anclaje marcado fuera de orden— pasa las dos. El paso «Margen» la aprobaba y el error recién
    salía en «Sólido» («el margen no es estrellado… o se cruza»), lejos de donde se cometió.

    CÓMO. Se proyecta sobre el plano medio de la curva (normal = la dirección de menor varianza, que en un margen es el
    eje de inserción aproximado) y se cuentan los pares de tramos NO vecinos que se cortan en el plano. Un margen bien
    marcado es un lazo simple visto desde ahí: lo es por definición para la corona (el sólido lo exige estrellado desde
    su eje), y para la ventana de una carilla vista desde vestibular. Un lazo festoneado (la cresta proximal de un
    anterior) sube y baja a lo largo del eje y no cambia la proyección.
    """
    P = np.asarray(puntos, float)
    if len(P) > 1 and np.allclose(P[0], P[-1]):
        P = P[:-1]
    n = len(P)
    if n < 4:
        return {"cruces": 0, "tramos": []}
    c = P - P.mean(axis=0)
    _, _, vt = np.linalg.svd(c, full_matrices=False)
    Q = c @ vt[:2].T                                   # (n,2) en el plano medio
    A, B = Q, np.roll(Q, -1, axis=0)                   # tramo i: A[i] → B[i]

    def orient(p, q, r):
        return (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])

    i, j = np.triu_indices(n, k=2)
    vecinos = (i == 0) & (j == n - 1)                  # el primero y el último comparten vértice
    i, j = i[~vecinos], j[~vecinos]
    d1, d2 = orient(A[i], B[i], A[j]), orient(A[i], B[i], B[j])
    d3, d4 = orient(A[j], B[j], A[i]), orient(A[j], B[j], B[i])
    corta = (d1 * d2 < 0) & (d3 * d4 < 0)              # cruce propio; tocarse en un punto no cuenta
    # Lo que encierra cada cruce, en mm de curva (por el lado corto). Un rulo de décimas es el festoneado visto de
    # canto, no un ocho: ver `RULO_MIN_MM`.
    paso = np.linalg.norm(B - A, axis=1)
    arco = np.concatenate([[0.0], np.cumsum(paso)])
    dentro = arco[j] - arco[i + 1]
    encierra = np.minimum(dentro, arco[-1] - dentro - paso[i] - paso[j])
    corta &= encierra >= RULO_MIN_MM
    pares = np.column_stack([i[corta], j[corta]])
    return {"cruces": int(len(pares)), "tramos": pares[:8].tolist()}


def aviso_autocruce(cr: dict) -> str | None:
    if not cr["cruces"]:
        return None
    return (f"la curva se cruza a sí misma ({cr['cruces']} cruce{'s' if cr['cruces'] > 1 else ''}, vista desde su eje): "
            f"suele ser un anclaje suelto fuera del borde o marcado fuera de orden. Con un margen en ocho no se puede "
            f"recortar la restauración. Deshacé el último anclaje o borrá el que quedó afuera.")
