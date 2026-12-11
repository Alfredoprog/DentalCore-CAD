"""ADAPTAR LA CORONA DE BIBLIOTECA A LA LÍNEA DE MARGEN DEL PACIENTE.

QUÉ HACE. Toma un diente anatómico de la biblioteca —el mismo para todos los pacientes— y lo
deforma para que su contorno cervical siga la curva de margen que el profesional dibujó sobre
ESTA preparación. Es el enfoque de deformación de plantilla, el mismo de MADCrowner
(Apache-2.0, Medical Image Analysis 2026) y el que usa cualquier CAD dental: no se inventa un
diente, se adapta uno bueno.

LA ORIENTACIÓN DE LA BIBLIOTECA, QUE COSTÓ ESTABLECER.

    +Z es OCLUSAL. −Z es CERVICAL.

No estaba escrito en ningún lado, y equivocarse significa colocar todas las coronas al revés
—que se ve como un diente igual, sólo que del lado que no es—. Se determinó el 27/08/2026
renderizando las 14 de perfil: molares y premolares muestran el surco entre cúspides arriba,
caninos la cúspide arriba, incisivos la cuña afinándose hacia el borde incisal arriba. 14/14.

Tres métodos que NO sirvieron, anotados para no repetirlos:

  · dispersión de las normales por cuartil — dio 9 a 5 y partido por tipo de diente. La
    métrica está invertida para una cara oclusal plana: sus normales apuntan casi todas a +Z,
    así que el promedio sale largo y la "rugosidad" baja;
  · cotejo del perfil radial contra 28 dientes anatómicos de referencia — 7 a 7, inconcluyente;
  · contactos interproximales en el arco de origen — los `.obj` de `Design/` vienen centrados
    de a uno, así que el arco no existe y los "contactos" no significan nada.

CÓMO SE DEFORMA. En el marco local de la corona, a cada vértice se le mide su ángulo θ
alrededor del eje. La curva de margen da, para cada θ, dónde tiene que estar el contorno: un
radio y una altura. La corona se lleva ahí con un factor que vale 1 en el cervical y se
apaga hacia el oclusal, así que **la anatomía de la cara oclusal no se toca**.

LO QUE ESTE MÓDULO NO HACE. No recorta ni ahueca: la corona sigue siendo un sólido cerrado
con la forma del diente. Recortar al margen, dar el espaciador de cemento y el espesor de
pared es la fase 4, y va sobre vóxeles.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

#: +Z es oclusal. Es una constante y no un parámetro a propósito: si algún día entra a la
#: biblioteca un diente con otra convención, lo que hay que arreglar es el diente.
OCLUSAL = +1

#: Hasta qué fracción de la altura de la corona llega la deformación. 0,45 deja la mitad
#: oclusal intacta, que es donde están las cúspides y los surcos: la anatomía que hace que un
#: diente se vea natural y que no tiene nada que ver con dónde termina la preparación.
ALTURA_ADAPTADA = 0.45

#: Bandas de altura que se prueban, en mm, para encontrar la pared de la corona a la altura
#: del margen. Se empieza fina y se ensancha sólo lo necesario: una banda ancha mezcla
#: alturas distintas de la pared y el contorno sale desdibujado. Medido: con ±0,6 mm el canino
#: 13 cubría 35 de 72 sectores y el molar 16 los 72 — la geometría cambia mucho entre piezas,
#: así que fijar una sola banda obliga a elegir entre desdibujar los molares o rechazar los
#: caninos.
BANDAS_MM = (0.6, 1.0, 1.5, 2.2)

#: Sectores angulares en los que se muestrea el margen. 72 son 5° cada uno: más fino que
#: cualquier detalle real de una línea de terminación, y suficientemente grueso para que el
#: ruido del trazo no se copie al diente.
SECTORES = 72


@dataclass
class CoronaAdaptada:
    vertices: np.ndarray
    caras: np.ndarray
    #: Cuánto se movió cada vértice. Es lo que hay que poder mirar.
    desplazamiento_max_mm: float
    desplazamiento_oclusal_mm: float
    procedencia: dict = field(default_factory=dict)


def _polar(P: np.ndarray, centro: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    Q = P - centro
    return np.arctan2(Q[:, 1], Q[:, 0]), np.hypot(Q[:, 0], Q[:, 1]), Q[:, 2]


def _por_sector(theta, valor, sectores=SECTORES, como="media"):
    """Resume `valor` en `sectores` cubetas angulares. Tabla cerrada en 2π.

    `como="max"` es para sacar el CONTORNO EXTERNO de un sólido, y no es un detalle: una
    corona de biblioteca es un sólido cerrado, así que su franja cervical incluye la TAPA que
    lo cierra, con vértices que llegan casi al eje. Medido en la 16: el radio de esa franja va
    de 0,81 a 5,18 mm. Promediarlo da 4,13 y el contorno real está en 5,18 — un 25% de error
    que se traduce en una corona 25% angosta en el cuello.
    """
    b = ((theta + np.pi) / (2 * np.pi) * sectores).astype(int) % sectores
    tabla = np.full(sectores, np.nan)
    for k in range(sectores):
        s = b == k
        if s.any():
            tabla[k] = valor[s].max() if como == "max" else valor[s].mean()
    if np.isnan(tabla).all():
        raise ValueError("no hay puntos para muestrear el contorno.")
    # Los sectores vacíos se rellenan con el vecino más cercano que sí tenga dato: un margen
    # muy inclinado puede no cubrir todos los ángulos, y dejar un NaN reventaría más adelante.
    idx = np.arange(sectores)
    lleno = ~np.isnan(tabla)
    tabla = np.interp(idx, idx[lleno], tabla[lleno], period=sectores)
    return tabla


def _leer(tabla, theta):
    s = len(tabla)
    x = (theta + np.pi) / (2 * np.pi) * s
    return np.interp(x, np.arange(s + 1), np.concatenate([tabla, tabla[:1]]))


def adaptar_al_margen(vertices: np.ndarray, caras: np.ndarray, margen: np.ndarray,
                      altura_adaptada: float = ALTURA_ADAPTADA,
                      banda_mm: float | None = None) -> CoronaAdaptada:
    """Lleva la pared de la corona a la curva de margen, dejando el oclusal quieto.

    `vertices`/`caras`: la corona de biblioteca, en su marco (+Z oclusal, centrada).
    `margen`: la curva cerrada, ya en el MISMO marco. Ponerla ahí es trabajo de la colocación.

    QUÉ AJUSTA Y QUÉ NO. Ajusta el RADIO de la pared, sector por sector, de modo que a la
    altura del margen la corona pase por donde pasa el margen. **No mueve nada en Z.**

    Que no toque Z es una decisión, no un olvido. La altura de la corona la fija la
    colocación, no el margen; y la ondulación del margen ―que sube y baja alrededor del
    diente― la resuelve el RECORTE de la fase 4, que corta el sólido siguiendo la curva. Una
    versión anterior sí movía Z y el resultado fue que la corona se acortaba 1,4 mm: estaba
    arrastrando el fondo del sólido hasta la altura del margen.

    DÓNDE SE ANCLA. El contorno de referencia se toma a la ALTURA DEL MARGEN, no en el fondo
    de la corona. La primera versión lo tomaba abajo y la corrección llegaba al margen
    debilitada por el peso ―un 78% a la altura típica―, así que la pared nunca terminaba de
    llegar. Ahora el peso vale 1 en el margen y se apaga hacia oclusal.
    """
    V = np.array(vertices, float)
    F = np.asarray(caras)
    M = np.asarray(margen, float)
    if len(M) < 8:
        raise ValueError("la curva de margen tiene muy pocos puntos para muestrear el contorno.")

    # El eje sale del margen, no de la corona: es el margen el que dice dónde está el diente
    # del paciente.
    centro = np.array([M[:, 0].mean(), M[:, 1].mean(), 0.0])
    th_v, r_v, z_v = _polar(V, centro)
    th_m, r_m, z_m = _polar(M, centro)

    obj_r = _por_sector(th_m, r_m)
    obj_z = _por_sector(th_m, z_m)
    alto = max(z_v.max() - z_v.min(), 1e-9)

    # El contorno de la corona A LA ALTURA DEL MARGEN. `como="max"` porque la corona es un
    # sólido: el promedio del sector mezclaría la pared con lo que hay adentro.
    b = ((th_v + np.pi) / (2 * np.pi) * SECTORES).astype(int) % SECTORES
    bandas = BANDAS_MM if banda_mm is None else (banda_mm,)
    ref = None
    for banda in bandas:
        cand = np.full(SECTORES, np.nan)
        for k in range(SECTORES):
            sel = (b == k) & (np.abs(z_v - obj_z[k]) <= banda)
            if sel.any():
                cand[k] = r_v[sel].max()
        if (~np.isnan(cand)).sum() >= SECTORES * 3 // 4:
            ref, banda_usada = cand, banda
            break
    if ref is None:
        raise ValueError(
            f"ni con una banda de ±{bandas[-1]} mm hay pared en tres cuartos de los "
            f"{SECTORES} sectores a la altura del margen. O el margen cae fuera de la corona, "
            f"o la corona está mal colocada.")
    lleno = ~np.isnan(ref)
    idx = np.arange(SECTORES)
    ref = np.interp(idx, idx[lleno], ref[lleno], period=SECTORES)

    # El peso: 1 a la altura del margen y por debajo, apagándose hacia oclusal con un coseno
    # alzado para que no quede una arista donde termina la deformación.
    zm_v = _leer(obj_z, th_v)
    t = np.clip((z_v - zm_v) / (altura_adaptada * alto), 0.0, 1.0)
    w = 0.5 * (1.0 + np.cos(np.pi * t))

    escala = 1.0 + w * (_leer(obj_r, th_v) / np.maximum(_leer(ref, th_v), 1e-6) - 1.0)

    Vn = V.copy()
    Vn[:, 0] = centro[0] + (V[:, 0] - centro[0]) * escala
    Vn[:, 1] = centro[1] + (V[:, 1] - centro[1]) * escala

    d = np.linalg.norm(Vn - V, axis=1)
    ocl = z_v >= z_v.min() + 0.75 * alto
    return CoronaAdaptada(
        vertices=Vn, caras=F,
        desplazamiento_max_mm=float(d.max()),
        desplazamiento_oclusal_mm=float(d[ocl].max()) if ocl.any() else 0.0,
        procedencia={"altura_adaptada": float(altura_adaptada), "sectores": SECTORES,
                     "banda_mm": float(banda_usada),
                     "centro": [round(float(x), 4) for x in centro],
                     "ajusta": "radio de la pared; NO mueve Z (eso es el recorte, fase 4)",
                     "convencion": "+Z oclusal (verificado por render, 27/08/2026)"},
    )


def separacion_al_margen(vertices: np.ndarray, margen: np.ndarray,
                         banda_mm: float = 0.6) -> dict:
    """A LA ALTURA DEL MARGEN, ¿dónde está la pared de la corona?

    QUÉ SE MIDE Y POR QUÉ ASÍ. Una corona de biblioteca es un SÓLIDO CERRADO: no tiene un
    borde cervical que se pueda apoyar sobre el margen. Ese borde aparece recién al recortar,
    que es la fase 4. Lo que la adaptación tiene que garantizar es otra cosa, y es la que de
    verdad importa: **que a la altura del margen, la pared de la corona pase por donde pasa el
    margen**. Si eso se cumple, el recorte posterior da un borde que cierra; si no, la corona
    queda corta o sobreextendida por más que se la recorte bien.

    Dos formas de medir que se probaron antes y NO sirven:

      · «del punto del margen al vértice cervical más cercano» — mide sobre todo lo espaciada
        que está la malla. Sobre la MISMA corona daba 4.146 µm tomando la franja del 2% y
        731 µm tomando la del 15%;
      · «franja cervical contra la curva, sector a sector» — la franja abarca más de un
        milímetro de altura, así que compara la mitad de la pared contra una curva.

    Acá se toma, para cada sector angular, los vértices que están a ±`banda_mm` de la ALTURA
    QUE TIENE EL MARGEN EN ESE SECTOR, y se compara su radio externo contra el del margen.
    """
    V = np.asarray(vertices, float)
    M = np.asarray(margen, float)
    centro = np.array([M[:, 0].mean(), M[:, 1].mean(), 0.0])
    th_v, r_v, z_v = _polar(V, centro)
    th_m, r_m, z_m = _polar(M, centro)

    obj_r = _por_sector(th_m, r_m)
    obj_z = _por_sector(th_m, z_m)

    b = ((th_v + np.pi) / (2 * np.pi) * SECTORES).astype(int) % SECTORES
    d = []
    for k in range(SECTORES):
        sel = (b == k) & (np.abs(z_v - obj_z[k]) <= banda_mm)
        if sel.sum() < 1:
            continue
        d.append(abs(float(r_v[sel].max()) - float(obj_r[k])))
    if len(d) < SECTORES // 2:
        raise ValueError(
            f"sólo {len(d)} de {SECTORES} sectores tienen pared a la altura del margen. "
            f"O el margen cae fuera de la corona, o la corona está mal colocada.")
    d = np.asarray(d)
    return {"max_mm": float(d.max()), "media_mm": float(d.mean()),
            "p95_mm": float(np.percentile(d, 95)), "sectores": int(len(d))}


# ══ ADAPTACIÓN POR FRANJA CERVICAL ═══════════════════════════════════════════════════════════════════════════════
#
# `adaptar_al_margen` deja la pared a 1,5 mm del margen en el banco aun con colocación de oráculo (25/10). Tres
# causas, medidas: el contorno de referencia es el máximo de los VÉRTICES de una banda de ±0,6 mm alrededor de la
# altura del margen (con aristas de 0,5 mm la pared real a esa altura no está en ningún vértice, y el máximo de la
# banda es la pared 0,6 mm más arriba, que ya se ensancha); el peso empieza a apagarse justo en el margen, así que un
# triángulo que lo cruza recibe la corrección a medias; y la tabla por sectores de 5° no sigue un festoneado de
# incisivo.
#
# Esta versión, en el marco de la pieza (Z = eje de inserción, el que da `caso.marco_pieza`):
#   · densifica la malla a aristas ≤ `ARISTA_MM` (la corrección es por vértice);
#   · mide la pared A LA ALTURA EXACTA del margen con un rayo horizontal desde el eje, cada 0,5°;
#   · escala el radio de cada vértice por r_margen/r_pared de su ángulo, con peso 1 por debajo del margen y hasta
#     `MESETA_MM` por encima, y un coseno alzado hasta 0 a `franja_mm` más arriba: la forma queda intacta lejos del
#     margen y se relaja sólo en la franja;
#   · vuelve a medir y corrige otra vez (tres pasadas), porque el escalado mueve la pared de los vecinos.
# Sigue siendo polar: sirve si el margen es estrellado alrededor de su centro (se comprueba y si no, se niega).

#: Ancho de la franja que se deforma por encima del margen. VALOR PROPIO de diseño, no clínico: con la pared entrando
#: ~1 mm hacia el margen, 1,5 mm de franja dan un perfil de emergencia de ~35°; más angosta la pared se quiebra, más
#: ancha se come el ecuador (y los contactos). Se informa en la procedencia.
FRANJA_CERVICAL_MM = 1.5
#: Arista máxima de la malla densificada y, por encima del margen, cuánto recibe la corrección completa (una arista:
#: el triángulo que cruza la altura del margen la recibe entera en sus dos extremos). Medido en 004_16/004_11
#: (26/10): con 0,25 mm la pared queda a 164/603 µm de máximo; con 0,12, a 116/172 (y 4× las caras). El piso es el
#: serrucho del propio margen —vértices de la malla, 0,13–0,29 mm de máximo contra su media móvil de 3°—, que una
#: deformación suave no copia.
ARISTA_MM = 0.15
MESETA_MM = ARISTA_MM
#: Paso angular de la tabla del margen y de los rayos.
PASO_GRADOS = 0.5
#: Cuánto puede retroceder el margen en ángulo (como arco) y seguir leyéndose como r(θ). El margen del banco son
#: vértices de la malla y su serrucho retrocede hasta 0,36 mm (003_26; 26/10); un margen que se dobla, milímetros.
RETROCESO_MAX_MM = 0.4
#: Debajo del margen, cuánto tiene que seguir la pared de la corona: lo que el recorte después corta. Sin eso, en el
#: ángulo donde el borde de la biblioteca queda por encima del margen el rayo pasa por debajo de la corona.
DEBAJO_MM = 0.3


def _tabla_margen(M: np.ndarray, centro: np.ndarray, paso_grados: float = PASO_GRADOS):
    """r(θ) y z(θ) del margen alrededor de `centro`, en una tabla cada `paso_grados`. Se niega si la curva no es
    estrellada (el ángulo no avanza siempre en el mismo sentido): ahí «el radio en ese ángulo» no está definido."""
    P = np.asarray(M, float)
    Q = np.vstack([P, P[:1]])
    D = np.vstack([a + np.outer(np.arange(k) / k, b - a) for a, b in zip(Q[:-1], Q[1:])
                   for k in [max(1, int(np.ceil(np.linalg.norm(b - a) / 0.05)))]])
    th = np.unwrap(np.arctan2(D[:, 1] - centro[1], D[:, 0] - centro[0]))
    r = np.hypot(D[:, 0] - centro[0], D[:, 1] - centro[1])
    sentido = np.sign(th[-1] - th[0])
    # cuánto RETROCEDE la curva en ángulo, como arco en mm: el serrucho de los vértices de la malla retrocede
    # centésimas (y se tolera); una curva que se dobla sobre sí misma, milímetros
    avance = sentido * th
    retroceso_mm = float(((np.maximum.accumulate(avance) - avance) * r).max())
    if abs(abs(th[-1] - th[0]) - 2 * np.pi) > 0.3 or retroceso_mm > RETROCESO_MAX_MM:
        raise ValueError(
            f"el margen no es estrellado alrededor de su centro (retrocede {retroceso_mm:.2f} mm en ángulo): la "
            f"adaptación por franja mide la pared en cada ángulo y ahí hay dos. No se adapta: hace falta la "
            f"deformación por correspondencia (etapa 8).")
    t = np.radians(np.arange(0, 360, paso_grados)) - np.pi
    thm = np.mod(th + np.pi, 2 * np.pi) - np.pi
    o = np.argsort(thm)
    return t, np.interp(t, thm[o], r[o], period=2 * np.pi), np.interp(t, thm[o], D[o, 2], period=2 * np.pi)


def _pared(V, F, centro, t, zt):
    """Radio de la pared externa (la intersección más lejana) de un rayo horizontal desde el eje a altura zt, hacia
    cada ángulo t. NaN donde el rayo no toca la corona."""
    import trimesh

    m = trimesh.Trimesh(V, F, process=False)
    o = np.c_[np.full(len(t), centro[0]), np.full(len(t), centro[1]), zt]
    d = np.c_[np.cos(t), np.sin(t), np.zeros(len(t))]
    loc, ir, _ = trimesh.ray.ray_triangle.RayMeshIntersector(m).intersects_location(o, d, multiple_hits=True)
    r = np.full(len(t), np.nan)
    if len(loc):
        dist = np.hypot(loc[:, 0] - centro[0], loc[:, 1] - centro[1])
        np.fmax.at(r, ir, dist)
    return r


def pared_al_margen(vertices: np.ndarray, caras: np.ndarray, margen: np.ndarray) -> dict:
    """A LA ALTURA EXACTA DEL MARGEN, ¿a cuánto queda la pared externa de la corona? Marco de la pieza (Z oclusal).

    Para cada ángulo (cada 0,5°), un rayo horizontal desde el eje a la altura que tiene el margen en ese ángulo; la
    intersección más lejana es la pared externa. Error = r_pared − r_margen (+ sobresale, − queda adentro).

    Por qué no `separacion_al_margen`: mide el máximo de los VÉRTICES a ±0,6 mm de la altura del margen. Depende de
    la densidad de la malla, y lo que encuentra es la pared hasta 0,6 mm más arriba, que en cualquier diente ya se
    ensancha: medida sobre el DIENTE ORIGINAL del banco contra su propio margen da 610–3004 µm de máximo, o no corre
    (26/10). `sin_pared` es la fracción de ángulos donde el rayo no toca la corona: la corona no llega al margen.
    """
    M = np.asarray(margen, float)
    centro = M.mean(0)
    t, r_m, z_m = _tabla_margen(M, centro)
    r_w = _pared(np.asarray(vertices, float), np.asarray(caras), centro, t, z_m)
    ok = np.isfinite(r_w)
    if not ok.any():
        raise ValueError("ningún rayo a la altura del margen toca la corona: no llega al margen.")
    e = r_w[ok] - r_m[ok]
    return {"max_mm": float(np.abs(e).max()), "media_mm": float(np.abs(e).mean()),
            "p95_mm": float(np.percentile(np.abs(e), 95)), "sobresale_max_mm": float(e.max()),
            "adentro_max_mm": float(-e.min()), "sin_pared": float(1 - ok.mean()), "angulos": int(len(t))}


def adaptar_franja_cervical(vertices: np.ndarray, caras: np.ndarray, margen: np.ndarray,
                            franja_mm: float = FRANJA_CERVICAL_MM) -> CoronaAdaptada:
    """Lleva la pared de la corona al margen moviendo sólo la franja cervical. Marco de la pieza: Z oclusal.

    `vertices`/`caras`: la corona ya colocada (`colocar_por_eje`) en el marco de la pieza. Devuelve otra malla (más
    densa: aristas ≤ `ARISTA_MM`). En Z sólo estira hacia abajo la franja donde la corona no llega al margen (la
    altura oclusal es de la colocación; el festoneado lo corta el recorte).
    """
    import trimesh

    if not (0.3 <= franja_mm <= 5.0):
        raise ValueError(f"franja de {franja_mm} mm: fuera de 0,3–5 mm.")
    M = np.asarray(margen, float)
    centro = M.mean(0)
    t, r_m, z_m = _tabla_margen(M, centro)
    V0, F = trimesh.remesh.subdivide_to_size(np.asarray(vertices, float), np.asarray(caras), max_edge=ARISTA_MM)
    F = np.asarray(F)
    V_entrada = V0
    th = np.arctan2(V0[:, 1] - centro[1], V0[:, 0] - centro[0])
    n = len(t)

    def leer(tabla, ang):
        x = (ang + np.pi) / (2 * np.pi) * n
        return np.interp(x, np.arange(n + 1), np.r_[tabla, tabla[:1]])

    # 1) donde el borde de la corona queda por encima del margen (el festoneado de la biblioteca no es el del
    #    paciente), la franja se estira HACIA ABAJO hasta DEBAJO_MM por debajo del margen. Nunca hacia arriba: la
    #    versión que subía el fondo hasta el margen acortaba la corona 1,4 mm.
    r_v = np.hypot(V0[:, 0] - centro[0], V0[:, 1] - centro[1])
    b = ((th + np.pi) / (2 * np.pi) * n).astype(int) % n
    pared = r_v >= 0.7 * leer(r_m, th)
    borde = np.full(n, np.nan)
    np.fmin.at(borde, b[pared], V0[pared, 2])
    idx = np.arange(n)
    if np.isnan(borde).all():
        raise ValueError("la corona no tiene pared a la distancia del margen: está mal colocada.")
    borde = np.interp(idx, idx[~np.isnan(borde)], borde[~np.isnan(borde)], period=n)
    baja = np.maximum(0.0, borde - (z_m - DEBAJO_MM))
    hb = V0[:, 2] - leer(borde, th)
    g = 0.5 * (1.0 + np.cos(np.pi * np.clip(hb / franja_mm, 0.0, 1.0)))
    V0 = V0.copy()
    V0[:, 2] -= g * leer(baja, th)
    estirado = float(baja.max())

    # 2) el radio, a la altura exacta del margen
    h = V0[:, 2] - leer(z_m, th)
    u = np.clip((h - MESETA_MM) / franja_mm, 0.0, 1.0)
    w = 0.5 * (1.0 + np.cos(np.pi * u))
    k = np.ones(n)
    sin_pared = 0.0
    V = V0
    for _ in range(3):
        r_w = _pared(V, F, centro, t, z_m)
        ok = np.isfinite(r_w)
        sin_pared = float(1 - ok.mean())
        if ok.mean() < 0.75:
            raise ValueError(
                f"en {100 * sin_pared:.0f} % de los ángulos la corona no llega a la altura del margen: está mal "
                f"colocada (alta) o el margen no es de esta pieza. No se estira hacia abajo: eso es la colocación.")
        corr = np.ones(n)
        corr[ok] = np.clip(r_m[ok] / r_w[ok], 0.5, 2.0)
        idx = np.arange(n)
        corr = np.interp(idx, idx[ok], corr[ok], period=n)
        k = k * corr
        f = 1.0 + w * (leer(k, th) - 1.0)
        V = V0.copy()
        V[:, 0] = centro[0] + (V0[:, 0] - centro[0]) * f
        V[:, 1] = centro[1] + (V0[:, 1] - centro[1]) * f
    d = np.linalg.norm(V - V_entrada, axis=1)
    alto = float(np.ptp(V_entrada[:, 2]))
    ocl = V_entrada[:, 2] >= V_entrada[:, 2].min() + 0.75 * alto
    return CoronaAdaptada(
        vertices=V, caras=F,
        desplazamiento_max_mm=float(d.max()),
        desplazamiento_oclusal_mm=float(d[ocl].max()) if ocl.any() else 0.0,
        procedencia={"metodo": "franja cervical: radio por ángulo a la altura exacta del margen, peso 1 hasta "
                               f"{MESETA_MM} mm sobre el margen y coseno alzado hasta {MESETA_MM + franja_mm} mm",
                     "franja_mm": float(franja_mm),
                     "franja_fuente": "propio (diseño): ver FRANJA_CERVICAL_MM",
                     "arista_mm": ARISTA_MM, "paso_grados": PASO_GRADOS,
                     "sin_pared_final": round(sin_pared, 3),
                     "estirado_hacia_abajo_max_mm": round(estirado, 3),
                     "ajusta": "radio de la pared, y Z sólo HACIA ABAJO en la franja donde la corona no llegaba "
                               f"a {DEBAJO_MM} mm por debajo del margen",
                     "convencion": "marco de la pieza: +Z oclusal / eje de inserción"},
    )
