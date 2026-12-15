"""PRÓTESIS TOTAL: el montaje de los dientes sobre el reborde desdentado y la base con su encía.

1. `cresta`: la cresta del reborde —lo más oclusal de cada corte vestíbulo-lingual— y la línea media, en el marco del
   eje (el eje de la arcada: del reborde hacia la boca, como el de la férula).
2. `montar`: los dientes de biblioteca uno al lado del otro sobre la cresta, desde la línea media hacia atrás, cada uno
   corrido sobre la curva hasta que TOCA al anterior (el primero, hasta tocar el plano medio): las puntas sobre el plano
   oclusal, que pasa a `altura_anterior_mm` de la cresta en la línea media y a `altura_posterior_mm` donde termina el
   último diente; los anteriores (1 a 3) corridos `adelante_anterior_mm` por vestibular de la cresta, los posteriores
   sobre ella. Las tres cotas las pone el que diseña, con su fuente: dependen del paciente (el labio, la dimensión
   vertical, la reabsorción) y el escaneo del reborde no las trae. Las piezas salen en el formato del encerado, así que
   se ajustan después con sus herramientas.
3. `disenar_base`: la base por `ferula.disenar` —el intradós copia el reborde (más el alivio), el espesor es el de la
   base— con la ENCÍA de los dientes como cara de afuera: debajo de cada diente, la cápsula convexa de su franja cervical
   (lo que la encía le cubre) y de esa misma franja bajada hasta el reborde. Después se le restan los dientes: la base
   queda con los alvéolos y los dientes aparte, como se fabrica (base impresa o fresada y dientes pegados).

Las papilas, las eminencias y las depresiones entre las raíces, como en la encía del puente (`papila_mm`,
`eminencia_mm`, `depresion_mm`; ver encia_puente).

4. EL JUEGO POSTERIOR (`juego_desde_piezas`, `estatica_lado`, `colocar_juego`, `mover_bloque`): los posteriores de
   arriba y de abajo de cada lado, engranados una vez por quien arma el juego (la relación cúspide-fosa), se guardan
   juntos y se montan en bloque donde lo dice la estática del inferior (FUENTE_ESTATICA); el bloque se mueve entero.

Lo que NO hace: la oclusión balanceada con el antagonista. Ver docs/general-deuda.md.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from distancia import mas_cercano

#: EL EJE: un escaneo abierto tiene área neta proyectada sobre el eje de al menos ABIERTO_FRACCION de su área (el
#: reborde de la prueba da 0,6; un sólido cerrado, 0 por el teorema de la divergencia). En uno cerrado, el zócalo: las caras
#: con el coseno contra el eje por encima de ZOCALO_COS (8°), que suman al menos ZOCALO_FRACCION del área
ABIERTO_FRACCION = 0.05
ZOCALO_COS = 0.99
ZOCALO_FRACCION = 0.05
#: sin zócalo plano, el lado de la boca es el ÁSPERO (dientes, cúspides, cresta, scanbodies); el de abajo de un modelo es
#: liso (la tapa con que se cerró el escaneo). Aspereza = mediana de cuánto se aparta la altura de su promedio en un disco
#: de este radio (mm), en una grilla de este paso (mm). Medido en 28 modelos reales (ProsthoObjects3D, uno cada doce): el
#: lado de la boca da 2,0 a 670 veces más; en los 9 con zócalo coincide con el zócalo
ASPEREZA_RADIO_MM = 2.0
ASPEREZA_PASO_MM = 0.5
#: si un lado no es al menos esto más áspero que el otro, no se decide (el más justo de los 28 dio 2,0)
ASPEREZA_COCIENTE = 1.5
#: ancho de cada sector angular de la cresta (grados)
SECTOR_GRADOS = 3.0
#: la bisección del contacto termina con este error (mm) en la posición sobre la curva
CONTACTO_TOL_MM = 0.01
#: volumen que se acepta como «se tocan sin meterse» (mm³): el de dos mallas de 10 000 caras que se rozan
SOLAPE_MAX_MM3 = 1e-3
PIEZAS_POR_LADO = (1, 2, 3, 4, 5, 6, 7)
#: LA CRESTA (medido en 40 modelos reales de Mendeley, CDMB-SegNet, y en la herradura analítica): cada vértice se mide
#: por cuánto sobresale del promedio de alrededor en un radio de CRESTA_RADIO_MM; cuenta si sobresale CRESTA_REALCE_MM y
#: está a más de CRESTA_BORDE_MM del borde del escaneo (el zócalo de un modelo es tan alto como la cresta y su canto
#: también sobresale). En la grilla sector × anillo de CRESTA_ANILLO_MM se busca el camino que más sobresale sumado,
#: con saltos de hasta CRESTA_SALTO_MM entre sectores (castigados CRESTA_CASTIGO por mm) y huecos de hasta CRESTA_HUECO
#: sectores sin vértices (un escaneo ralo)
CRESTA_RADIO_MM = 5.0
CRESTA_REALCE_MM = 0.3
CRESTA_BORDE_MM = 2.0
CRESTA_ANILLO_MM = 0.5
CRESTA_SALTO_MM = 5.0
CRESTA_CASTIGO = 0.1
CRESTA_HUECO = 2
#: un lado de la cresta automática más corto que esta fracción del otro: se niega (en los modelos medidos, las crestas
#: buenas quedan entre 0,8 y 1; las que se van por el zócalo o se cortan, por debajo de 0,6)
CRESTA_PAREJA = 0.65
#: el apartamiento medio que se le permite a la curva suave respecto de los puntos de la cresta (mm)
CRESTA_SUAVIZADO_MM = 0.15


def _solido(V, F, que):
    import manifold3d as mf
    try:
        return mf.Manifold(mf.Mesh(vert_properties=np.ascontiguousarray(V, np.float32),
                                   tri_verts=np.ascontiguousarray(F, np.uint32)))
    except mf.ManifoldError as e:
        raise ValueError(f"{que} no es un sólido cerrado y orientado ({e}).") from None


def eje_del_reborde(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    """El eje de una arcada desdentada: la normal del plano de menor varianza, con el signo hacia donde miran las caras
    del escaneo (hacia la boca: las caras de un escaneo intraoral apuntan afuera del tejido). En un sólido cerrado (un
    modelo con zócalo) las caras se anulan: el signo sale del zócalo, la superficie plana grande, que queda del otro lado;
    sin zócalo, del lado áspero (`_aspereza`: los dientes contra la tapa lisa); si ninguno es claramente más áspero, se
    niega."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    _, e = np.linalg.eigh(np.cov((V - V.mean(0)).T))
    n = e[:, 0]
    C = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    area = np.linalg.norm(C, axis=1)
    neta = float(C.sum(0) @ n)
    if abs(neta) > ABIERTO_FRACCION * area.sum():
        return n if neta > 0 else -n
    # un sólido cerrado (un modelo con zócalo): las caras se anulan entre sí. El zócalo es una cara plana grande
    # perpendicular al eje; el reborde, no: el eje va del lado contrario al de la superficie plana
    cos = (C @ n) / np.maximum(area, 1e-12)
    plano_mas, plano_menos = area[cos > ZOCALO_COS].sum(), area[cos < -ZOCALO_COS].sum()
    if max(plano_mas, plano_menos) >= ZOCALO_FRACCION * area.sum():
        return -n if plano_mas > plano_menos else n
    mas, menos = _aspereza(V, n), _aspereza(V, -n)
    if max(mas, menos) < ASPEREZA_COCIENTE * max(min(mas, menos), 1e-6):
        raise ValueError("el escaneo es un sólido cerrado sin una base plana y los dos lados son parecidos: no se sabe "
                         "de qué lado está la boca. Mandá el eje (o usá «Invertir» después de proponer).")
    return n if mas > menos else -n


def _aspereza(V: np.ndarray, n: np.ndarray) -> float:
    """Cuán áspera es la superficie que se ve desde `n`: la altura más alta por celda (grilla de `ASPEREZA_PASO_MM`), menos
    su promedio en un disco de `ASPEREZA_RADIO_MM`; la mediana del valor absoluto, sólo donde el disco está entero (el
    canto del contorno no cuenta)."""
    from scipy.signal import fftconvolve
    e1 = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    P = np.c_[V @ e1, V @ np.cross(n, e1)]
    c = ASPEREZA_PASO_MM
    ij = np.floor((P - P.min(axis=0)) / c).astype(int)
    H = np.full(tuple(ij.max(axis=0) + 1), -np.inf)
    np.maximum.at(H, (ij[:, 0], ij[:, 1]), V @ n)
    hay = np.isfinite(H)
    k = int(np.ceil(ASPEREZA_RADIO_MM / c))
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    disco = ((xx ** 2 + yy ** 2) * c * c <= ASPEREZA_RADIO_MM ** 2).astype(float)
    S = fftconvolve(np.where(hay, H, 0.0), disco, mode="same")
    N = fftconvolve(hay.astype(float), disco, mode="same")
    entero = hay & (N > disco.sum() - 0.5)
    if not entero.any():
        return 0.0
    return float(np.median(np.abs(H - S / np.maximum(N, 1e-9))[entero]))


def _realce(Vl: np.ndarray, radio: float) -> np.ndarray:
    """Cuánto sobresale cada vértice del promedio de alrededor (en planta, dentro de `radio`): la cresta sobresale; el
    zócalo plano de un modelo da cero y el paladar, negativo."""
    # en una grilla de 0,25 mm (sumas y cuentas por celda, convolución con un disco): con 300 000 vértices, una consulta
    # por vértice tarda minutos; la grilla, menos de un segundo
    from scipy.signal import fftconvolve
    c = 0.25
    ij = np.floor((Vl[:, :2] - Vl[:, :2].min(axis=0)) / c).astype(int)
    n = int(np.ceil(radio / c))
    forma = tuple(ij.max(axis=0) + 1)
    suma, cuenta = np.zeros(forma), np.zeros(forma)
    np.add.at(suma, (ij[:, 0], ij[:, 1]), Vl[:, 2])
    np.add.at(cuenta, (ij[:, 0], ij[:, 1]), 1.0)
    yy, xx = np.mgrid[-n:n + 1, -n:n + 1]
    disco = ((xx ** 2 + yy ** 2) * c * c <= radio * radio).astype(float)
    S = fftconvolve(suma, disco, mode="same")
    N = fftconvolve(cuenta, disco, mode="same")
    k = (ij[:, 0], ij[:, 1])
    return Vl[:, 2] - S[k] / np.maximum(N[k], 1e-9)


def cresta(V: np.ndarray, F: np.ndarray, eje, marcada=None) -> dict:
    """La cresta del reborde en el marco del eje (`ferula.marco`).

    AUTOMÁTICA: lo que sobresale de su alrededor (`_realce`), lejos del borde del escaneo; la línea media es el eje de
    simetría de eso (`caso._eje_de_simetria`, arrancando en seis direcciones: un modelo es redondo y tiene más de un eje
    casi igual de bueno, así que se prueban todos los que salen); alrededor de un centro detrás de la arcada, el
    camino de sector en sector que más sobresale sumado (una ruga o un torus no siguen toda la arcada), en cada sector el
    vértice más alto a menos de 1 mm. De todos los ejes y sus dos sentidos, el que da el tramo más largo que cruza la
    línea media una sola vez. Sin un tramo de 20 sectores se niega (que marque la cresta a mano).

    MARCADA: `marcada` = los puntos que se marcaron sobre la cresta, en orden de un extremo al otro (al menos 4). La línea
    media pasa por el punto medio de los extremos y por el del medio de la curva."""
    from scipy.ndimage import median_filter
    from scipy.spatial import ConvexHull, cKDTree
    from caso import _eje_de_simetria
    from ferula import marco
    import trimesh

    R = marco(eje)
    Vl = np.asarray(V, float) @ R.T
    Q = Vl[:, :2]
    if marcada is not None:
        M = np.asarray(marcada, float)
        if M.ndim != 2 or M.shape[1] != 3 or len(M) < 4:
            raise ValueError("la cresta marcada necesita al menos 4 puntos sobre el reborde, en orden de un extremo al otro.")
        Ml = M @ R.T
        t = cKDTree(Q)
        P = np.array([Vl[t.query_ball_point(q[:2], 1.0) or [t.query(q[:2])[1]]][:, 2].max() for q in Ml])
        P = np.c_[Ml[:, :2], P]
        lc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]
        medio = np.array([np.interp(lc[-1] / 2, lc, P[:, k]) for k in (0, 1)])
        O = (P[0, :2] + P[-1, :2]) / 2
        if np.linalg.norm(medio - O) < 5.0:
            raise ValueError("la cresta marcada no tiene forma de herradura: marcala de un extremo de atrás al otro, "
                             "pasando por adelante.")
        adelante = (medio - O) / np.linalg.norm(medio - O)
        lat = np.array([-adelante[1], adelante[0]])
        centro = O - adelante * 0.35 * float(np.linalg.norm(medio - O))
        if (P[0, :2] - O) @ lat > 0:                           # en el mismo sentido que la automática
            P = P[::-1]
    else:
        m = trimesh.Trimesh(np.asarray(V, float), np.asarray(F, np.int64), process=False)
        ar_ = np.sort(m.edges, axis=1)
        u_, c_ = np.unique(ar_, axis=0, return_counts=True)
        borde_esc = cKDTree(Q[np.unique(u_[c_ == 1])]) if (c_ == 1).any() else None
        re = _realce(Vl, CRESTA_RADIO_MM)
        dist_borde = borde_esc.query(Q)[0] if borde_esc is not None else np.full(len(Q), np.inf)
        sob = Q[(re >= CRESTA_REALCE_MM) & (dist_borde > CRESTA_BORDE_MM)]
        H = Q[ConvexHull(Q).vertices] if len(sob) < 30 else sob[ConvexHull(sob).vertices]
        x0, y0 = H[:, 0], H[:, 1]
        cr = x0 * np.roll(y0, -1) - np.roll(x0, -1) * y0
        G = np.array([((x0 + np.roll(x0, -1)) * cr).sum(), ((y0 + np.roll(y0, -1)) * cr).sum()]) / (3 * cr.sum())
        # cada arranque converge a un eje de simetría; un modelo redondo tiene más de uno casi tan bueno (a lo largo y a lo
        # ancho): se recorren todos y gana el que da la cresta más larga
        ejes_s = [_eje_de_simetria(H, G, np.array([np.cos(t), np.sin(t)]), con_costo=True)
                  for t in np.radians(np.arange(0.0, 180.0, 30.0))]

        def recorrer(O0, adelante):
            u = (Q - O0) @ adelante
            O = O0 + adelante * float(u.min())                # la línea media donde termina el escaneo atrás
            centro = O - adelante * 0.35 * float(u.max() - u.min())   # detrás: los extremos quedan a menos de 90°
            lat = np.array([-adelante[1], adelante[0]])
            d = Q - centro
            ang = np.degrees(np.arctan2(d @ lat, d @ adelante))
            rad = np.linalg.norm(d, axis=1)
            sec = np.floor((ang + 90.0) / SECTOR_GRADOS).astype(int)
            ani = np.floor((rad - rad.min()) / CRESTA_ANILLO_MM).astype(int)
            ns, na = int(round(180.0 / SECTOR_GRADOS)), int(ani.max()) + 1
            idx = np.nonzero((sec >= 0) & (sec < ns) & (dist_borde > CRESTA_BORDE_MM))[0]
            orden = idx[np.argsort(re[idx])]
            S = np.full((ns, na), -np.inf)
            cel = np.full((ns, na), -1)
            S[sec[orden], ani[orden]] = re[orden]              # lo que más sobresale en cada celda
            cel[sec[orden], ani[orden]] = orden
            Sv = np.where(np.isfinite(S), S, -CRESTA_REALCE_MM)
            k = int(round(CRESTA_SALTO_MM / CRESTA_ANILLO_MM))
            mejor, de = Sv[0].copy(), np.zeros((ns, na), int)
            for s_ in range(1, ns):
                cand = np.full((2 * k + 1, na), -np.inf)
                for j_, dj in enumerate(range(-k, k + 1)):
                    desde = np.roll(mejor, dj)
                    if dj > 0:
                        desde[:dj] = -np.inf
                    elif dj < 0:
                        desde[dj:] = -np.inf
                    cand[j_] = desde - CRESTA_CASTIGO * abs(dj) * CRESTA_ANILLO_MM
                jj = np.argmax(cand, axis=0)
                de[s_] = np.arange(na) - (jj - k)
                mejor = cand[jj, np.arange(na)] + Sv[s_]
            camino = [int(np.argmax(mejor))]
            for s_ in range(ns - 1, 0, -1):
                camino.append(int(de[s_, camino[-1]]))
            tramos, actual, hueco = [], [], 0
            for s_, a_ in enumerate(camino[::-1]):
                if not np.isfinite(S[s_, a_]) and actual and hueco < CRESTA_HUECO:
                    hueco += 1                                 # una celda sin vértices (escaneo ralo): se salta
                    continue
                hueco = 0
                if np.isfinite(S[s_, a_]) and S[s_, a_] >= CRESTA_REALCE_MM:
                    cerca = np.nonzero(np.linalg.norm(Q - Q[cel[s_, a_]], axis=1) < 1.0)[0]
                    actual.append(Vl[cerca[np.argmax(Vl[cerca, 2])]])
                elif actual:
                    tramos.append(actual)
                    actual = []
            if actual:
                tramos.append(actual)

            def cruces(t):                                     # una herradura cruza la línea media una sola vez
                lado = np.sign((np.asarray(t)[:, :2] - O) @ lat)
                lado = lado[lado != 0]
                return int((np.diff(lado) != 0).sum())
            validos = [t for t in tramos if cruces(t) <= 1]
            return (max(validos, key=len) if validos else []), O, adelante, centro, lat

        pts, O, adelante, centro, lat = max((recorrer(e_[0], sg * e_[1]) for e_ in ejes_s for sg in (1.0, -1.0)),
                                            key=lambda x: len(x[0]))
        if len(pts) < 20:
            raise ValueError("no se encuentra el reborde: el escaneo tiene que ser la arcada desdentada entera, vista desde "
                             "oclusal (si lo es, invertí el eje o marcá la cresta a mano).")
        P = np.array(pts)
        for j in range(3):                                     # la mediana por coordenada, en orden angular
            P[:, j] = median_filter(P[:, j], size=5, mode="nearest")
    P = P[np.r_[True, np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1) > 1e-6]]   # sin repetidos (el spline se niega)
    # una curva suave (spline de suavizado, ~0,15 mm por punto) muestreada cada 0,1 mm: con la polilínea de los sectores
    # la tangente salta en cada vértice y el diente que se corre sobre ella gira de golpe (el contacto no se encuentra)
    from scipy.interpolate import splev, splprep
    tck, _ = splprep(P.T, s=len(P) * CRESTA_SUAVIZADO_MM ** 2)
    uu = np.linspace(0, 1, 4000)
    D = np.array(splev(uu, tck)).T
    largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(D[:, :2], axis=0), axis=1))]
    P = np.array(splev(np.interp(np.arange(0, largo[-1], 0.1), largo, uu), tck)).T
    lado = (P[:, :2] - O) @ lat
    if marcada is None:
        largos = [float(np.linalg.norm(np.diff(P[lado * sg > 0, :2], axis=0), axis=1).sum()) for sg in (-1, 1)]
        if min(largos) < CRESTA_PAREJA * max(largos):
            raise ValueError(f"la cresta encontrada sale despareja (un lado {min(largos):.0f} mm, el otro "
                             f"{max(largos):.0f}): no es confiable. Marcá la cresta a mano.")
    return {"marco": R, "puntos_l": P, "puntos": P @ R, "origen_linea_media": O, "adelante": adelante,
            "linea_media": {"punto": np.r_[O, 0.0] @ R, "adelante": np.r_[adelante, 0.0] @ R},
            "lateral": lat, "centro": centro, "lado": np.sign(lado)}


def _curva(P: np.ndarray):
    """Largo acumulado y una función s → (punto, tangente), las dos interpoladas linealmente entre los puntos (la
    tangente de cada punto, por diferencias centradas): sin saltos de dirección entre un tramo y el siguiente."""
    seg = np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1)
    s = np.r_[0.0, np.cumsum(seg)]
    T = np.gradient(P, s, axis=0)

    def en(t):
        t = float(np.clip(t, 0.0, s[-1]))
        i = int(np.clip(np.searchsorted(s, t, side="right") - 1, 0, len(seg) - 1))
        u = (t - s[i]) / seg[i] if seg[i] > 0 else 0.0
        tg = (1 - u) * T[i] + u * T[i + 1]
        return P[i] + u * (P[i + 1] - P[i]), tg / np.linalg.norm(tg[:2])
    return s, en


@dataclass
class CotasMontaje:
    altura_anterior_mm: float
    altura_posterior_mm: float
    adelante_anterior_mm: float
    fuente: str
    radio_compensacion_mm: float | None = None      # la esfera de las puntas (curva de Spee y de Wilson); None = plano
    contacto_antagonista_mm: float | None = None    # con los dientes de la otra arcada montados: a cuánto de ellos queda cada uno

    def verificar(self) -> None:
        f = (self.fuente or "").strip()
        if not f or "supuest" in f.lower():
            raise ValueError("Falta la fuente de las cotas del montaje (alturas del plano oclusal sobre la cresta y "
                             "cuánto van los anteriores por vestibular). Sin fuente no hay montaje.")
        for nombre, v, lo, hi in (("altura anterior", self.altura_anterior_mm, 2.0, 30.0),
                                  ("altura posterior", self.altura_posterior_mm, 2.0, 30.0),
                                  ("anteriores por vestibular", self.adelante_anterior_mm, -3.0, 10.0)):
            if not np.isfinite(v) or not lo <= v <= hi:
                raise ValueError(f"{nombre} de {v} mm: fuera de rango ({lo} a {hi}).")
        r = self.radio_compensacion_mm
        if r is not None and (not np.isfinite(r) or not 50.0 <= r <= 500.0):
            raise ValueError(f"radio de la curva de compensación de {r} mm: fuera de rango (50 a 500).")
        k = self.contacto_antagonista_mm
        if k is not None and (not np.isfinite(k) or not -0.2 <= k <= 1.0):
            raise ValueError(f"contacto con los dientes de enfrente de {k} mm: fuera de rango (−0,2 a 1).")


#: Hasta cuánto sube o baja un diente por la normal del plano buscando a los de enfrente. Más allá, las dos arcadas no
#: están en relación (o ese diente no tiene antagonista: un anterior con resalte). Es de la herramienta, no clínico.
ANTAGONISTA_BUSQUEDA_MM = 5.0


def _al_antagonista(W, n, ant, contacto):
    """Cuánto correr el diente `W` por `n` (hacia la otra arcada) para que quede a `contacto` de los dientes de enfrente
    (`ant`, un Trimesh cerrado en el mismo marco). La separación es la distancia con signo de sus vértices (negativa =
    metido). Devuelve (corrimiento, separación final) o (0, separación en el plano) si no los alcanza en
    `ANTAGONISTA_BUSQUEDA_MM`; se niega si ya en el extremo de abajo está metido (las arcadas no están en relación)."""
    from distancia import con_signo

    def sep(t):
        return float(-con_signo(ant, W + t * n).max())
    lo, hi = -ANTAGONISTA_BUSQUEDA_MM, ANTAGONISTA_BUSQUEDA_MM
    if sep(hi) > contacto:
        return 0.0, sep(0.0)
    if sep(lo) < contacto:
        raise ValueError("los dientes de enfrente quedan metidos en éste aun bajándolo "
                         f"{ANTAGONISTA_BUSQUEDA_MM:.0f} mm: las dos arcadas no están en relación (cargar los escaneos "
                         "con su registro de mordida).")
    while hi - lo > 0.002:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sep(mid) > contacto else (lo, mid)
    return lo, sep(lo)


def _a_la_esfera(W: np.ndarray, C: np.ndarray, radio: float, afuera: bool) -> float:
    """Cuánto subir (+z local) los vértices `W` para que toquen la esfera (C, radio): desde afuera (inferior: el diente
    queda afuera y su punta la toca al entrar) o desde adentro (superior: la punta la toca al salir). Por vértice es la
    raíz de |w + t·z − C|² = radio²; manda la del primero que toca."""
    d = W - C
    b = d[:, 2]
    q = b * b - ((d * d).sum(1) - radio ** 2)
    ok = q >= 0
    if not ok.any():
        raise ValueError("el diente no cruza la esfera de compensación por la vertical.")
    t = (-b - np.sqrt(np.where(ok, q, 0))) if afuera else (-b + np.sqrt(np.where(ok, q, 0)))
    return float(t[ok].min())


def montar(V: np.ndarray, F: np.ndarray, eje, arcada: str, cotas: CotasMontaje, piezas=PIEZAS_POR_LADO,
           biblioteca: str | None = None, cresta_marcada=None, antagonista=None) -> dict:
    """Los dientes de biblioteca sobre la cresta (ver el docstring del módulo). `arcada`: «superior» o «inferior».
    `piezas`: los números de pieza por lado (1 = central … 7 = segundo molar), consecutivos desde el 1. Devuelve las
    piezas en el formato del encerado ({fdi: {V, F, marco, origen, biblioteca, procedencia}}), el plano y lo medido.
    `cresta_marcada`: la cresta marcada a mano (ver `cresta`).
    `antagonista` (V, F): los dientes YA MONTADOS de la otra arcada, en el mismo marco que este escaneo (los dos escaneos
    cargados en su relación, la del registro de mordida). Con él y `cotas.contacto_antagonista_mm`, cada diente, puesto
    sobre la cresta como siempre, sube o baja por la normal del plano hasta quedar a esa distancia de los de enfrente; el
    que no los alcanza en `ANTAGONISTA_BUSQUEDA_MM` (un anterior con resalte) queda en el plano y se dice."""
    from colocar_corona import BIBLIOTECA, cargar, ejes_biblioteca

    cotas.verificar()
    if arcada not in ("superior", "inferior"):
        raise ValueError(f"arcada «{arcada}»: es «superior» o «inferior».")
    piezas = [int(p) for p in piezas]
    if not piezas or piezas != list(range(1, len(piezas) + 1)) or len(piezas) > 8:
        raise ValueError("las piezas van consecutivas desde el central (1, 2, 3…): el montaje las pone una al lado de la "
                         "otra desde la línea media.")
    carpeta = biblioteca or BIBLIOTECA
    if (antagonista is None) != (cotas.contacto_antagonista_mm is None):
        raise ValueError("los dientes de enfrente van con la distancia de contacto a la que queda cada diente (y su "
                         "fuente), y la distancia con los dientes de enfrente.")
    cr = cresta(V, F, eje, cresta_marcada)
    R, O, adelante, lat = cr["marco"], cr["origen_linea_media"], cr["adelante"], cr["lateral"]
    ant = None
    if antagonista is not None:
        import trimesh
        ant = trimesh.Trimesh(np.asarray(antagonista[0], float) @ R.T, np.asarray(antagonista[1]), process=False)
    Pl = cr["puntos_l"]
    # la curva de cada lado arranca donde la cresta cruza la línea media y sigue hacia atrás
    dl = (Pl[:, :2] - O) @ lat
    cruce = int(np.nonzero(np.diff(np.sign(dl)) != 0)[0][0])
    u = dl[cruce] / (dl[cruce] - dl[cruce + 1])
    M0 = Pl[cruce] + u * (Pl[cruce + 1] - Pl[cruce])
    lados = {int(np.sign(dl[cruce])): np.vstack([M0, Pl[cruce::-1]]), int(np.sign(dl[cruce + 1])): np.vstack([M0, Pl[cruce + 1:]])}
    biblio = {}
    for q in ((1, 2) if arcada == "superior" else (3, 4)):
        for p in piezas:
            fdi = 10 * q + p
            Vb, Fb = cargar(fdi, carpeta)
            vl, ml, zl = ejes_biblioteca(fdi, carpeta)
            biblio[fdi] = (Vb, Fb, np.column_stack([vl, ml, zl]))

    # el plano oclusal: por la cresta en la línea media + altura anterior, y por la cresta donde termina cada lado
    def ancho(fdi):
        Vb, _, L = biblio[fdi]
        return float(np.ptp(Vb @ L[:, 1]))
    alto = {}
    for sg, C in lados.items():
        s, en = _curva(C)
        largo = sum(ancho(10 * (1 if arcada == "superior" else 3) + p) for p in piezas)
        if largo > s[-1]:
            raise ValueError(f"los {len(piezas)} dientes por lado miden {largo:.1f} mm y la cresta de un lado "
                             f"{s[-1]:.1f}: no entran (menos piezas, o revisar que el escaneo sea la arcada entera).")
        alto[sg] = en(largo)[0]
    A = M0 + np.array([0, 0, cotas.altura_anterior_mm])
    Pa = alto[-1] + np.array([0, 0, cotas.altura_posterior_mm])
    Pb = alto[1] + np.array([0, 0, cotas.altura_posterior_mm])
    n = np.cross(Pa - A, Pb - A)
    n /= np.linalg.norm(n)
    n = n if n[2] > 0 else -n
    d_plano = float(n @ A)
    # la curva de compensación: la esfera de radio dado por las mismas tres puntas (adelante y el final de cada lado),
    # con el centro del lado del cráneo —arriba—: en la inferior del lado de la normal oclusal, en la superior del otro.
    # Cada diente va con su eje hacia el centro y sube (o baja) por la vertical hasta que la punta la toca: las puntas
    # quedan sobre la esfera (Spee de adelante atrás, Wilson de lado a lado)
    centro_esfera = None
    if cotas.radio_compensacion_mm is not None:
        Rk = cotas.radio_compensacion_mm
        a_, b_ = Pa - A, Pb - A
        w_ = np.cross(a_, b_)
        cc = A + (np.cross(w_, a_) * (b_ @ b_) + np.cross(b_, w_) * (a_ @ a_)) / (2 * (w_ @ w_))   # circuncentro
        rc = float(np.linalg.norm(cc - A))
        if rc >= Rk:
            raise ValueError(f"con un radio de {Rk} mm la curva no pasa por las tres puntas (hace falta más de "
                             f"{rc:.0f} mm).")
        centro_esfera = cc + (1 if arcada == "inferior" else -1) * np.sqrt(Rk ** 2 - rc ** 2) * n

    salida, medido = {}, {}
    for sg, C in lados.items():
        s, en = _curva(C)
        lat_s = sg * lat                                        # hacia este lado
        prev = None
        for p in piezas:
            # el cuadrante por la orientación: en la superior el lado con det(v, m, z) = −1 es el 1, en la inferior el 3
            pm, tg = en(min(s[-1], 5.0))
            vv = np.r_[np.array([tg[1], -tg[0]]), 0.0]
            vv = vv if vv[:2] @ (pm[:2] - cr["centro"]) > 0 else -vv
            det = float(np.linalg.det(np.column_stack([vv, -tg / np.linalg.norm(tg), n])))
            q = (1 if det < 0 else 2) if arcada == "superior" else (3 if det < 0 else 4)
            fdi = 10 * q + p
            Vb, Fb, L = biblio[fdi]

            def pose(t, Vb=Vb, L=L, p=p):
                c, tg = en(t)
                t2 = np.r_[tg[:2], 0.0]
                t2 -= float(t2 @ n) * n
                t2 /= np.linalg.norm(t2)
                v = np.cross(t2, n)
                v = v if v[:2] @ (c[:2] - cr["centro"]) > 0 else -v
                m = -t2                                         # hacia la línea media
                if p <= 3:
                    c = c + cotas.adelante_anterior_mm * np.r_[v[:2] / np.linalg.norm(v[:2]), 0.0]
                nt = n
                if centro_esfera is not None:                   # el eje del diente, por el radio de la esfera
                    nt = (centro_esfera - c) if arcada == "inferior" else (c - centro_esfera)
                    nt = nt / np.linalg.norm(nt)
                    m = m - float(m @ nt) * nt                  # Gram-Schmidt: conserva la orientación del marco
                    m /= np.linalg.norm(m)
                    v = v - float(v @ nt) * nt - float(v @ m) * m
                    v /= np.linalg.norm(v)
                Pm = np.column_stack([v, m, nt])
                Rt = Pm @ L.T
                W = Vb @ Rt.T
                # centrado sobre la vertical del eje que pasa por el punto de la curva, y bajado por esa misma vertical hasta
                # que la punta toca el plano: con el plano inclinado, centrar perpendicular a su normal corría el diente
                # ~0,5 mm (el centro está 8 mm arriba de la cresta)
                dd = c - W.mean(0)
                W = W + np.r_[dd[:2], 0.0]
                W = W + np.r_[0.0, 0.0, (d_plano - float((W @ n).max())) / n[2]]
                if centro_esfera is not None:
                    W = W + np.r_[0.0, 0.0, _a_la_esfera(W, centro_esfera, cotas.radio_compensacion_mm,
                                                         afuera=arcada == "inferior")]
                contra = None
                if ant is not None:                             # hasta los dientes de enfrente, por la normal del plano,
                    corre, queda = _al_antagonista(W, n, ant, cotas.contacto_antagonista_mm)   # ANTES del contacto
                    W = W + corre * n                           # con el vecino: así ése se busca a la altura final
                    contra = {"corrido_mm": round(corre, 3), "separacion_mm": round(queda, 3),
                              "en_contacto": bool(corre != 0.0 or abs(queda - cotas.contacto_antagonista_mm) < 0.01)}
                return W, Pm, Rt, c, contra

            def mete(t):
                W = pose(t)[0]
                if prev is None:                                # el primero: no cruza el plano medio
                    return float((-(W[:, :2] - O) @ lat_s).max()) > 0
                a = _solido(W, Fb, "la pieza") ^ prev
                return a.volume() > SOLAPE_MAX_MM3
            lo, hi = (0.0, 0.0) if prev is None else (prev_t, prev_t)
            while mete(hi):
                hi += 1.0
                if hi > s[-1]:
                    raise ValueError(f"la {fdi} no entra sobre la cresta: menos piezas o revisar el escaneo.")
            while hi - lo > CONTACTO_TOL_MM:
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if mete(mid) else (lo, mid)
            W, Pm, Rt, c, contra = pose(hi)
            if np.linalg.det(Rt) < 0:
                raise ValueError(f"la {fdi} saldría espejada: el lado de la arcada no coincide con el cuadrante.")
            Ww = W @ R
            salida[fdi] = {"V": Ww, "F": np.asarray(Fb), "marco": R.T @ Pm, "origen": "biblioteca", "biblioteca": carpeta,
                           "procedencia": {"metodo": "montaje sobre la cresta", "fdi": fdi, "escala": 1.0,
                                           "contacto": "corrida sobre la curva hasta tocar la anterior"}}
            dist = np.linalg.norm(W - centro_esfera, axis=1) if centro_esfera is not None else None
            medido[fdi] = {"sobre_la_curva_mm": round(hi, 3),
                           "punta_al_plano_mm": float((W @ n).max() - d_plano),
                           "punta_a_la_esfera_mm": None if dist is None else float(
                               (dist.min() if arcada == "inferior" else dist.max()) - cotas.radio_compensacion_mm),
                           "corrida_vestibular_mm": cotas.adelante_anterior_mm if p <= 3 else 0.0,
                           "antagonista": contra}
            prev, prev_t = _solido(W, Fb, "la pieza"), hi
    # lo medido por fuera de la construcción: separación entre vecinas (malla contra malla) y solape
    vecinas = []
    orden = {q: [10 * q + p for p in piezas] for q in ((1, 2) if arcada == "superior" else (3, 4))}
    qa, qb = orden
    pares = [(orden[qa][0], orden[qb][0])] + [(o[i], o[i + 1]) for o in orden.values() for i in range(len(o) - 1)]
    for a, b in pares:
        Va, Vb_ = salida[a]["V"], salida[b]["V"]
        import trimesh
        gap = float(mas_cercano(trimesh.Trimesh(Va, salida[a]["F"], process=False), Vb_)[1].min())
        sol = (_solido(Va, salida[a]["F"], "") ^ _solido(Vb_, salida[b]["F"], "")).volume()
        vecinas.append({"piezas": [a, b], "separacion_mm": round(gap, 4), "solape_mm3": round(float(sol), 5)})
    avisos = []
    lejos = [v for v in vecinas if v["separacion_mm"] > 0.3]
    if lejos:
        avisos.append("quedan espacios entre " + ", ".join(f"{a}-{b} ({v['separacion_mm']:.2f} mm)" for v in lejos
                                                            for a, b in [v["piezas"]])
                      + ": la curva de la cresta dobla más de lo que el contacto puede seguir; ajustarlos en el encerado.")
    if ant is not None:
        sin = sorted(f for f, m_ in medido.items() if not m_["antagonista"]["en_contacto"])
        if sin:
            avisos.append("no alcanzan a los dientes de enfrente (quedan en el plano): " + ", ".join(
                f"{f} ({medido[f]['antagonista']['separacion_mm']:.1f} mm)" for f in sin)
                + (". En los anteriores es lo esperable con resalte; en un posterior, revisar el plano o el montaje de "
                   "enfrente." if any(f % 10 > 3 for f in sin) else ". En los anteriores es lo esperable con resalte."))
    esfera = None if centro_esfera is None else {"centro": (centro_esfera @ R).tolist(),
                                                  "radio_mm": cotas.radio_compensacion_mm}
    return {"piezas": salida, "plano": {"normal": (n @ R).tolist(), "punto": (A @ R).tolist()}, "esfera": esfera,
            "cresta": cr["puntos"], "medido": medido, "vecinas": vecinas, "avisos": avisos, "cotas": cotas}


# ══ EL JUEGO POSTERIOR: arriba y abajo engranados, montados en bloque ══════════════════════════════════════════════
# Los posteriores (4 a 7) de los dos cuadrantes de un lado se arman UNA vez engranados —la relación cúspide-fosa la decide
# quien arma el juego— y se montan juntos: el bloque se mueve entero y la relación no se pierde. Dónde va el bloque lo
# dice la estática del inferior (FUENTE_ESTATICA): el 6 inferior sobre el punto más profundo de la cresta, la fisura de
# los posteriores sobre la estática base (del 4 al cojinete retromolar) y nada más atrás de la línea de stop.

FUENTE_ESTATICA = ("bredent GmbH & Co. KG. neo.lign Vollzähne: Aufstellanleitung. Doc. 0004680D-20220118, págs. 3–4 y "
                   "15–17: el primer molar inferior (la mayor unidad masticatoria) sobre el punto más profundo del "
                   "recorrido de la cresta, perpendicular al plano oclusal; la línea de stop a 22,5° desde ahí hacia "
                   "distal (donde corta la cresta termina el montaje); la estática base del inferior por la posición del 4 "
                   "y el centro del cojinete retromolar, con la fisura central de los posteriores sobre ella.")
STOP_GRADOS = 22.5
#: los dos cuadrantes de cada lado del paciente: (superior, inferior)
LADOS_JUEGO = {"derecho": (1, 4), "izquierdo": (2, 3)}
POSTERIORES = (4, 5, 6, 7)


def _al_plano(x, n, P0):
    """`x` llevado por la normal hasta el plano (n, P0)."""
    x = np.asarray(x, float)
    return x + np.outer((np.asarray(P0, float) - x) @ n, n) if x.ndim == 2 else x + float((P0 - x) @ n) * n


def cresta_a_la_malla(C, V, n, radio_mm=1.0) -> np.ndarray:
    """Cada punto de la cresta, a la altura (hacia `n`) del vértice de la malla más alto a menos de `radio_mm` en planta
    (la misma regla que `cresta` para cada sector). La curva de `cresta` sale suavizada —mediana de cinco sectores y spline—
    y eso achata un pozo angosto del reborde: la profundidad se mide sobre la malla, no sobre la curva."""
    from scipy.spatial import cKDTree
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    a /= np.linalg.norm(a)
    B = np.vstack([a, np.cross(n, a)])
    V = np.asarray(V, float)
    C = np.asarray(C, float)
    t = cKDTree(V @ B.T)
    h = V @ n
    out = C.copy()
    for i, vec in enumerate(t.query_ball_point(C @ B.T, radio_mm)):
        if vec:                                          # el punto queda sobre la curva; sólo cambia su altura
            out[i] = C[i] + (h[vec].max() - C[i] @ n) * n
    return out


def estatica_lado(C, n, P0, premolar, retromolar, borde_retromolar) -> dict:
    """La estática de un lado del inferior (FUENTE_ESTATICA) sobre la cresta `C` (sus puntos, en orden a lo largo del
    reborde, cada ~0,1 mm), con el plano oclusal (`n`, `P0`) y los tres clics: la posición del 4 (`premolar`), el
    centro del cojinete retromolar (`retromolar`) y su borde mesial (`borde_retromolar`, donde empieza: no se carga).

    · El punto más profundo: entre el 4 y el borde del cojinete, el de la cresta más lejos del plano (por la normal).
    · La línea de stop: desde ese punto hacia distal, la recta que sube STOP_GRADOS contra el plano; donde la cresta la
      alcanza (el ángulo desde el punto más profundo llega a STOP_GRADOS), termina el montaje. Si no la alcanza antes del
      borde del cojinete, el límite es el borde.
    · La estática base: la recta por los dos clics, en el plano. El 6 va donde la perpendicular al plano por el punto más
      profundo cae sobre ella.

    Devuelve todo en el mundo; `arriba` es la normal orientada del reborde hacia el plano (hacia la otra arcada) y
    `mesial` la dirección de la estática base hacia el 4."""
    C = np.asarray(C, float)
    n = np.asarray(n, float) / np.linalg.norm(n)
    P0 = np.asarray(P0, float)
    h = (P0 - C) @ n
    if np.median(h) < 0:
        n, h = -n, -h
    # el clic cae sobre el reborde, no justo en la cresta ni a su altura: el punto de la cresta más cerca EN EL PLANO
    Cp = _al_plano(C, n, P0)
    ip = int(np.argmin(np.linalg.norm(Cp - _al_plano(np.asarray(premolar, float), n, P0), axis=1)))
    ir = int(np.argmin(np.linalg.norm(Cp - _al_plano(np.asarray(borde_retromolar, float), n, P0), axis=1)))
    if abs(ip - ir) < 10:
        raise ValueError("los clics del 4 y del borde del cojinete retromolar caen en el mismo lugar de la cresta: "
                         "marcá el 4 adelante y el cojinete atrás, del mismo lado.")
    idx = np.arange(ip, ir + 1) if ir > ip else np.arange(ip, ir - 1, -1)     # de mesial a distal
    T, d = C[idx], h[idx]
    k = int(np.argmax(d))
    D = T[k]
    plano = _al_plano(T, n, P0)
    horiz = np.linalg.norm(plano[k + 1:] - plano[k], axis=1)
    sube = d[k] - d[k + 1:]
    ang = np.degrees(np.arctan2(sube, horiz))
    j = np.nonzero(ang >= STOP_GRADOS)[0]
    stop = T[-1] if not len(j) else T[k + 1 + int(j[0])]
    a, b = _al_plano(np.asarray(premolar, float), n, P0), _al_plano(np.asarray(retromolar, float), n, P0)
    mesial = (a - b) / np.linalg.norm(a - b)
    Dp = _al_plano(D, n, P0)
    molar = a + float((Dp - a) @ mesial) * mesial
    return {"profundo": D, "profundidad_mm": float(d[k]), "molar": molar, "mesial": mesial, "arriba": n,
            "stop": stop, "stop_por_angulo": bool(len(j)), "stop_mm": float((molar - _al_plano(stop, n, P0)) @ mesial),
            "profundo_a_la_estatica_mm": float(np.linalg.norm(Dp - molar)),
            "profundo_en_el_extremo": k in (0, len(T) - 1)}


def juego_desde_piezas(superior: dict, inferior: dict, n, P0, nombre: str, autor: str, formas=(None, None)) -> dict:
    """El juego de los posteriores de dos encerados ya engranados (`superior`, `inferior`: {fdi: {V, F, marco}}), con el
    plano oclusal (`n`, `P0`). Cada lado en su marco: origen = el centro del 6 inferior llevado al plano, x = hacia el 4
    inferior (en el plano), z = la normal del inferior hacia el superior. Del 4 al 6 en las dos arcadas son obligatorios;
    el 7, si está en las dos. Los dientes, de biblioteca sin esculpir (`formas` = la forma de cada arcada, superior e
    inferior): así el encerado donde se pongan los sigue guardando como cualquier diente de biblioteca."""
    if not (autor or "").strip():
        raise ValueError("el juego va con su autor (quién lo engranó y con qué criterio): sin eso no se guarda.")
    if not (nombre or "").strip():
        raise ValueError("el juego necesita un nombre.")
    tallados = sorted(f for arc in (superior, inferior) for f, p in arc.items() if f % 10 in POSTERIORES
                      and (p.get("esculpida") or "afin" in p))
    if tallados:
        raise ValueError(f"{', '.join(map(str, tallados))} están esculpidos: el juego se arma con dientes de biblioteca "
                         f"movidos, girados o escalados, sin esculpir.")
    n = np.asarray(n, float) / np.linalg.norm(n)
    cen = lambda p: np.asarray(p["V"], float).mean(0)
    sube = np.mean([cen(p) for p in superior.values()], 0) - np.mean([cen(p) for p in inferior.values()], 0)
    if sube @ n < 0:
        n = -n
    lados = {}
    for lado, (qs, qi) in LADOS_JUEGO.items():
        falta = [10 * q + p for q, arc in ((qs, superior), (qi, inferior)) for p in (4, 5, 6) if 10 * q + p not in arc]
        if falta:
            raise ValueError(f"para el lado {lado} faltan {', '.join(map(str, falta))}: el juego lleva del 4 al 6 en las "
                             f"dos arcadas.")
        c6, c4 = cen(inferior[10 * qi + 6]), cen(inferior[10 * qi + 4])
        O = _al_plano(c6, n, P0)
        e1 = c4 - c6 - float((c4 - c6) @ n) * n
        e1 /= np.linalg.norm(e1)
        M = np.vstack([e1, np.cross(n, e1), n])
        con7 = 10 * qs + 7 in superior and 10 * qi + 7 in inferior
        dientes = {}
        for q, arc in ((qs, superior), (qi, inferior)):
            for p in POSTERIORES:
                f = 10 * q + p
                if p == 7 and not con7:
                    continue
                pz = arc[f]
                dientes[f] = {"V": (np.asarray(pz["V"], float) - O) @ M.T, "F": np.asarray(pz["F"]),
                              "marco": M @ np.asarray(pz["marco"], float)}
        lados[lado] = dientes
    return {"nombre": nombre.strip(), "autor": autor.strip(), "lados": lados,
            "formas": {"superior": formas[0], "inferior": formas[1]}}


def colocar_juego(juego: dict, lado: str, molar, mesial, arriba) -> dict:
    """Los dientes de ese lado del juego en el paciente: el origen del juego en `molar`, su x en `mesial`, su z en
    `arriba`. El mismo movimiento rígido para los de arriba y los de abajo: la relación entre ellos queda como se armó."""
    n = np.asarray(arriba, float) / np.linalg.norm(arriba)
    e1 = np.asarray(mesial, float) - float(np.asarray(mesial, float) @ n) * n
    e1 /= np.linalg.norm(e1)
    M = np.vstack([e1, np.cross(n, e1), n])
    O = np.asarray(molar, float)
    return {f: {"V": np.asarray(d["V"]) @ M + O, "F": np.asarray(d["F"]), "marco": M.T @ np.asarray(d["marco"]),
                "origen": "juego", "procedencia": {"metodo": "juego posterior", "juego": juego["nombre"],
                                                   "autor": juego["autor"]}}
            for f, d in juego["lados"][lado].items()}


def montar_juego(juego: dict, cresta_inferior, n, P0, clics: dict, anteriores: dict | None = None) -> dict:
    """El juego en el paciente, lado por lado (`clics` = {lado: {premolar, retromolar, borde_retromolar}} sobre el
    inferior, `cresta_inferior` = sus puntos de `cresta`): el bloque donde lo pone `estatica_lado`. Si el 7 de abajo
    pasa la línea de stop, ese lado va sin los 7 (los dos: el bloque); si la pasa el 6, se dice y no aprueba.
    `anteriores` ({fdi: {V, F}}, los 3 ya montados) para medir el paso del 3 al 4 de cada cuadrante."""
    import trimesh
    piezas, estat, avisos, pasos = {}, {}, [], []
    for lado, c in clics.items():
        if lado not in juego["lados"]:
            raise ValueError(f"el juego «{juego['nombre']}» no tiene el lado {lado}.")
        e = estatica_lado(cresta_inferior, n, P0, c["premolar"], c["retromolar"], c["borde_retromolar"])
        pz = colocar_juego(juego, lado, e["molar"], e["mesial"], e["arriba"])
        qs, qi = LADOS_JUEGO[lado]
        distal = lambda f: float(((pz[f]["V"] - e["molar"]) @ e["mesial"]).min())
        sin7 = 10 * qi + 7 in pz and distal(10 * qi + 7) < -e["stop_mm"] - 1e-9
        if sin7:
            del pz[10 * qi + 7], pz[10 * qs + 7]
            avisos.append(f"lado {lado}: el 7 pasa la línea de stop ({'22,5°' if e['stop_por_angulo'] else 'el borde del cojinete'}"
                          f"): ese lado va sin segundos molares.")
        if distal(10 * qi + 6) < -e["stop_mm"] - 1e-9:
            avisos.append(f"lado {lado}: el 6 de abajo pasa la línea de stop por {-distal(10 * qi + 6) - e['stop_mm']:.1f} mm: "
                          f"sobre esa parte del reborde la prótesis se desliza. Revisar los clics o achicar el juego.")
        if e["profundo_en_el_extremo"]:
            avisos.append(f"lado {lado}: el punto más profundo del reborde cae en la punta del tramo marcado: revisar los "
                          f"clics (un alvéolo de extracción reciente también lo puede correr).")
        for q in (qs, qi):
            tres = (anteriores or {}).get(10 * q + 3)
            if tres is not None and 10 * q + 4 in pz:
                m3 = trimesh.Trimesh(np.asarray(tres["V"], float), np.asarray(tres["F"]), process=False)
                gap = float(mas_cercano(m3, pz[10 * q + 4]["V"])[1].min())
                sol = float((_solido(np.asarray(tres["V"], float), tres["F"], "") ^
                             _solido(pz[10 * q + 4]["V"], pz[10 * q + 4]["F"], "")).volume())
                pasos.append({"piezas": [10 * q + 3, 10 * q + 4], "separacion_mm": round(gap, 4),
                              "solape_mm3": round(sol, 5)})
        estat[lado] = {"profundo": e["profundo"].tolist(), "profundidad_mm": round(e["profundidad_mm"], 3),
                       "molar": e["molar"].tolist(), "stop": e["stop"].tolist(), "stop_mm": round(e["stop_mm"], 3),
                       "stop_por_angulo": e["stop_por_angulo"], "sin_7": bool(sin7),
                       "profundo_a_la_estatica_mm": round(e["profundo_a_la_estatica_mm"], 3)}
        piezas.update(pz)
    malos = [p for p in pasos if p["solape_mm3"] > SOLAPE_MAX_MM3 or p["separacion_mm"] > 0.3]
    if malos:
        def cual(p):
            a, b = p["piezas"]
            return f"{a}-{b} se meten" if p["solape_mm3"] > SOLAPE_MAX_MM3 else f"{a}-{b} quedan a {p['separacion_mm']:.2f} mm"
        avisos.append("del 3 al 4: " + ", ".join(cual(p) for p in malos)
                      + ". El bloque va donde dice la estática; correr el 3 o el bloque.")
    return {"piezas": piezas, "estatica": estat, "pasos_3_4": pasos, "avisos": avisos}


def guardar_juego(juego: dict, carpeta: str) -> str:
    import json
    import os
    os.makedirs(carpeta, exist_ok=True)
    nombre = "".join(c if c.isalnum() or c in "-_ " else "_" for c in juego["nombre"]).strip()
    datos = {"meta": np.array(json.dumps({"nombre": juego["nombre"], "autor": juego["autor"], "version": 1,
                                          "formas": juego.get("formas") or {},
                                          "dientes": {l: sorted(d) for l, d in juego["lados"].items()}}))}
    for l, d in juego["lados"].items():
        for f, x in d.items():
            for k in ("V", "F", "marco"):
                datos[f"{l}_{f}_{k}"] = np.asarray(x[k])
    ruta = os.path.join(carpeta, f"{nombre}.juego.npz")
    np.savez_compressed(ruta, **datos)
    return ruta


def leer_juego(ruta: str) -> dict:
    import json
    z = np.load(ruta, allow_pickle=False)
    meta = json.loads(str(z["meta"]))
    return {"nombre": meta["nombre"], "autor": meta["autor"], "formas": meta.get("formas") or {},
            "lados": {l: {int(f): {k: z[f"{l}_{f}_{k}"] for k in ("V", "F", "marco")} for f in fs}
                      for l, fs in meta["dientes"].items()}}


def mover_bloque(piezas: list[dict], centro, arriba, mesial, mesial_mm=0.0, vestibular_mm=0.0, giro_grados=0.0,
                 vestibular=None):
    """El bloque de un lado (las piezas de arriba y de abajo, `piezas`: [{V, marco}]) movido entero: giro alrededor de la
    normal por `centro` y corrimiento hacia mesial y hacia vestibular, en el plano. Devuelve las piezas nuevas."""
    n = np.asarray(arriba, float) / np.linalg.norm(arriba)
    e1 = np.asarray(mesial, float) - float(np.asarray(mesial, float) @ n) * n
    e1 /= np.linalg.norm(e1)
    e2 = np.asarray(vestibular, float) if vestibular is not None else np.cross(n, e1)
    e2 = e2 - float(e2 @ n) * n - float(e2 @ e1) * e1
    e2 /= np.linalg.norm(e2)
    g = np.radians(giro_grados)
    K = np.array([[0, -n[2], n[1]], [n[2], 0, -n[0]], [-n[1], n[0], 0]])
    Rg = np.eye(3) + np.sin(g) * K + (1 - np.cos(g)) * K @ K
    c = np.asarray(centro, float)
    t = mesial_mm * e1 + vestibular_mm * e2
    return [{**p, "V": (np.asarray(p["V"], float) - c) @ Rg.T + c + t, "marco": Rg @ np.asarray(p["marco"], float)}
            for p in piezas]


def borde_propuesto(V: np.ndarray, F: np.ndarray, eje, arcada: str, vestibular_mm: float,
                    lingual_mm: float | None = None, cresta_marcada=None) -> dict:
    """Una PROPUESTA de borde de la base, para confirmar: la cresta corrida `vestibular_mm` hacia afuera (en planta) y, en
    la inferior, `lingual_mm` hacia adentro; en la superior se cierra con la recta entre los dos extremos de atrás, de
    lado a lado del paladar (el post-dam de verdad se marca en la boca: esta recta es sólo dónde termina la propuesta).
    Cada punto, a la altura del escaneo ahí (la del vértice más cercano en planta); si el corrimiento se
    sale del escaneo, el punto vuelve hacia la cresta de a 0,5 mm hasta caer en él."""
    from scipy.spatial import cKDTree

    if arcada not in ("superior", "inferior"):
        raise ValueError(f"arcada «{arcada}»: es «superior» o «inferior».")
    if not 0.5 <= vestibular_mm <= 15:
        raise ValueError(f"vestibular de {vestibular_mm} mm: fuera de rango (0,5 a 15).")
    if arcada == "inferior" and (lingual_mm is None or not 0.5 <= lingual_mm <= 15):
        raise ValueError("en la inferior el borde también va por lingual: falta `lingual_mm` (0,5 a 15).")
    cr = cresta(V, F, eje, cresta_marcada)
    R, P = cr["marco"], cr["puntos_l"]
    Vl = np.asarray(V, float) @ R.T
    arbol = cKDTree(Vl[:, :2])
    T = np.gradient(P[:, :2], axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    nor = np.c_[T[:, 1], -T[:, 0]]
    nor *= np.sign(((P[:, :2] - cr["centro"]) * nor).sum(1))[:, None]

    def corrida(dist, hacia):
        out = []
        for c, nn in zip(P[:, :2], hacia * nor):
            d = dist
            while d > 0 and not arbol.query_ball_point(c + d * nn, 0.5):
                d -= 0.5
            out.append(c + max(d, 0.0) * nn)
        return np.array(out)
    afuera = corrida(vestibular_mm, 1)
    if arcada == "superior":
        k = max(2, int(np.linalg.norm(afuera[-1] - afuera[0])))
        cierre = afuera[-1] + np.linspace(0, 1, k + 1)[1:-1, None] * (afuera[0] - afuera[-1])
        xy = np.vstack([afuera, cierre])
    else:
        xy = np.vstack([afuera, corrida(lingual_mm, -1)[::-1]])
    largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([xy, xy[:1]]), axis=0), axis=1))]
    t = np.arange(0, largo[-1], 1.0)
    xc = np.vstack([xy, xy[:1]])
    xy = np.c_[np.interp(t, largo, xc[:, 0]), np.interp(t, largo, xc[:, 1])]
    z = Vl[arbol.query(xy)[1], 2]
    return {"borde": np.c_[xy, z] @ R, "largo_mm": float(largo[-1]), "vestibular_mm": vestibular_mm,
            "lingual_mm": lingual_mm}


@dataclass
class CotasBase:
    espesor_mm: float
    espesor_minimo_mm: float
    alivio_mm: float
    encia_cervical_mm: float
    fuente: str
    papila_mm: float = 0.0      # 0 = el borde de la encía recto; > 0, festoneado (encia_puente.festoneado)
    eminencia_mm: float = 0.0   # 0 = sin eminencias; > 0, cuánto sobresale cada raíz (encia_puente.eminencia)
    depresion_mm: float = 0.0   # 0 = sin depresiones; > 0, cuánto se hunde la tronera entre dos raíces (encia_puente.canal)

    def verificar(self) -> None:
        f = (self.fuente or "").strip()
        if not f or "supuest" in f.lower():
            raise ValueError("Falta la fuente de las cotas de la base (espesor, mínimo del material, alivio y cuánto "
                             "del cuello del diente cubre la encía). Sin fuente no hay base.")
        for nombre, v, lo, hi in (("espesor de la base", self.espesor_mm, 0.5, 6.0),
                                  ("mínimo del material", self.espesor_minimo_mm, 0.3, 6.0),
                                  ("alivio", self.alivio_mm, 0.0, 1.0),
                                  ("encía sobre el cuello", self.encia_cervical_mm, 0.0, 4.0)):
            if not np.isfinite(v) or not lo <= v <= hi:
                raise ValueError(f"{nombre} de {v} mm: fuera de rango ({lo} a {hi}).")
        if self.papila_mm and not (np.isfinite(self.papila_mm) and 0.5 <= self.papila_mm <= 5.0):
            raise ValueError(f"papila de {self.papila_mm} mm: fuera de rango (0,5 a 5).")
        if self.eminencia_mm and not (np.isfinite(self.eminencia_mm) and 0.2 <= self.eminencia_mm <= 3.0):
            raise ValueError(f"eminencia de {self.eminencia_mm} mm: fuera de rango (0,2 a 3).")
        if self.depresion_mm and not (np.isfinite(self.depresion_mm) and 0.2 <= self.depresion_mm <= 2.0):
            raise ValueError(f"depresión de {self.depresion_mm} mm: fuera de rango (0,2 a 2).")
        if self.espesor_mm < self.espesor_minimo_mm:
            raise ValueError(f"el espesor de la base ({self.espesor_mm} mm) es menor que el mínimo del material "
                             f"({self.espesor_minimo_mm} mm).")


def encia(pieza_V: np.ndarray, n: np.ndarray, cubre_mm: float, hasta: float):
    """La encía de un diente: la cápsula convexa de su franja cervical (desde el punto más cervical hasta `cubre_mm`
    más arriba, a lo largo de `n`) y de esa franja bajada hasta la altura `hasta` (debajo del reborde)."""
    import trimesh
    h = pieza_V @ n
    franja = pieza_V[h <= h.min() + cubre_mm]
    abajo = franja - np.outer(franja @ n - hasta, n)
    c = trimesh.convex.convex_hull(np.vstack([franja, abajo]))
    return np.asarray(c.vertices), np.asarray(c.faces)


def _solido_por_columnas(xs, ys, abajo, arriba, R, paso_mm):
    """El sólido cerrado que, en cada columna (x, y) de la grilla del marco `R`, va de `abajo` a `arriba` (z local; inf/−inf
    donde no hay nada), por marching cubes a `paso_mm`. Devuelve (V, F) en el mundo, con las caras hacia afuera."""
    from skimage.measure import marching_cubes
    hay = np.isfinite(abajo) & np.isfinite(arriba)
    z0, z1 = float(abajo[hay].min()) - 2 * paso_mm, float(arriba[hay].max()) + 2 * paso_mm
    zz = np.arange(z0, z1 + paso_mm, paso_mm)
    with np.errstate(invalid="ignore"):
        vol = np.minimum(zz[None, None] - abajo[..., None], arriba[..., None] - zz[None, None])   # > 0 adentro
    vol[~np.isfinite(vol)] = -1.0
    vol[np.abs(vol) < 1e-6 * paso_mm] = -1e-6 * paso_mm     # una muestra justo en cero deja vértices repetidos (no variedad)
    vol = np.pad(vol, 1, constant_values=-1.0)
    v, f, _, _ = marching_cubes(vol, 0.0, spacing=(paso_mm,) * 3)
    v = v - paso_mm + np.array([xs[0], ys[0], z0])
    return v @ R, f[:, ::-1].astype(np.int64)


@dataclass
class CotasAlivio:
    """Una zona de alivio de la superior (papila incisiva, rafe, torus): adentro del contorno marcado la base se separa
    `alivio_mm` más del tejido, con una rampa de `rampa_mm` desde el contorno hacia adentro para no dejar un escalón.
    Cuánto depende de la zona y del paciente: lo pone el profesional con su fuente."""
    alivio_mm: float
    rampa_mm: float
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip()
        if not f or "supuest" in f.lower():
            raise ValueError("Falta la fuente del alivio (cuánto y la rampa). Sin fuente no hay alivio.")
        for nombre, v, lo, hi in (("alivio de la zona", self.alivio_mm, 0.05, 3.0),
                                  ("rampa del alivio", self.rampa_mm, 0.0, 5.0)):
            if not np.isfinite(v) or not lo <= v <= hi:
                raise ValueError(f"{nombre} de {v} mm: fuera de rango ({lo} a {hi}).")


def hueco_alivio(V, F, eje, contorno, cotas: CotasAlivio, sobre_mm: float, debajo_mm: float = 1.0, paso_mm: float = 0.1):
    """El hueco de una zona de alivio como sólido cerrado (V, F), para restarlo de la base: en planta, el polígono de
    `contorno` (≥ 3 puntos sobre el escaneo); por columna, desde `debajo_mm` bajo el escaneo hasta el escaneo + `sobre_mm`
    (el alivio general de la base: ahí está su intradós) + el alivio de la zona, con la rampa desde el borde."""
    from ferula import marco
    from distancia import lo_mas_alto
    from matplotlib.path import Path

    cotas.verificar()
    C = np.asarray(contorno, float)
    if C.ndim != 2 or C.shape[1] != 3 or len(C) < 3:
        raise ValueError("la zona de alivio necesita al menos 3 puntos sobre el paladar, dando la vuelta.")
    R = marco(np.asarray(eje, float))
    Cl = (C @ R.T)[:, :2]
    area = 0.5 * abs(np.dot(Cl[:, 0], np.roll(Cl[:, 1], -1)) - np.dot(Cl[:, 1], np.roll(Cl[:, 0], -1)))
    if area < 1.0:
        raise ValueError(f"la zona de alivio mide {area:.1f} mm²: marcá su contorno dando la vuelta.")
    lo, hi = Cl.min(axis=0) - 2 * paso_mm, Cl.max(axis=0) + 2 * paso_mm
    xs, ys = np.arange(lo[0], hi[0] + paso_mm, paso_mm), np.arange(lo[1], hi[1] + paso_mm, paso_mm)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    G = np.c_[X.ravel(), Y.ravel()]
    adentro = Path(Cl).contains_points(G)
    # la distancia al contorno (para la rampa)
    A, B = Cl, np.roll(Cl, -1, axis=0)
    AB = B - A
    t = np.clip(((G[:, None] - A[None]) * AB[None]).sum(-1) / np.maximum((AB ** 2).sum(-1), 1e-12)[None], 0, 1)
    d = np.linalg.norm(G[:, None] - (A[None] + t[..., None] * AB[None]), axis=-1).min(axis=1)
    k = np.ones(len(G)) if cotas.rampa_mm == 0 else np.clip(d / cotas.rampa_mm, 0, 1)
    zs = lo_mas_alto(V, F, R, G)
    vale = adentro & np.isfinite(zs)
    if not vale.any():
        raise ValueError("la zona de alivio no cae sobre el escaneo.")
    abajo = np.where(vale, zs - debajo_mm, np.inf).reshape(X.shape)
    arriba = np.where(vale, zs + sobre_mm + cotas.alivio_mm * k, -np.inf).reshape(X.shape)
    Vh, Fh = _solido_por_columnas(xs, ys, abajo, arriba, R, paso_mm)
    return Vh, Fh, {"area_mm2": round(float(area), 1)}


@dataclass
class CotasPostDam:
    """El cierre palatino posterior (post-dam) de la superior: un cordón a lo largo de la línea marcada (de una escotadura
    hamular a la otra, por la línea de vibración), hundido en el paladar blando `profundidad_mm` en el medio de su ancho y
    con perfil parabólico de `ancho_mm` de lado a lado (de adelante hacia atrás). Las dos medidas dependen del paciente
    (cuánto se deja comprimir la mucosa) y las pone el profesional con su fuente."""
    profundidad_mm: float
    ancho_mm: float
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip()
        if not f or "supuest" in f.lower():
            raise ValueError("Falta la fuente del post-dam (profundidad y ancho). Sin fuente no hay post-dam.")
        for nombre, v, lo, hi in (("profundidad del post-dam", self.profundidad_mm, 0.2, 3.0),
                                  ("ancho del post-dam", self.ancho_mm, 1.0, 15.0)):
            if not np.isfinite(v) or not lo <= v <= hi:
                raise ValueError(f"{nombre} de {v} mm: fuera de rango ({lo} a {hi}).")


def cordon_post_dam(V: np.ndarray, F: np.ndarray, eje, linea, cotas: CotasPostDam, encima_mm: float,
                    paso_mm: float = 0.1):
    """El cordón del post-dam como sólido cerrado (V, F), para sumarlo a la base. `linea`: puntos sobre el escaneo (≥ 2,
    en orden); `encima_mm`: hasta dónde sube por encima del escaneo (el alivio de la base y algo más, para que se funda).
    En planta (perpendicular al eje): la franja de `ancho_mm` alrededor de la línea; en cada columna, de la altura del
    escaneo menos la profundidad del perfil —p · (1 − (2s/a)²), s la distancia a la línea, a el ancho— hasta el escaneo
    más `encima_mm`. En los extremos se afina en medio ancho (la profundidad baja a cero), para no dejar un escalón."""
    from ferula import marco
    from distancia import lo_mas_alto

    cotas.verificar()
    L = np.asarray(linea, float)
    if L.ndim != 2 or L.shape[1] != 3 or len(L) < 2:
        raise ValueError("la línea del post-dam necesita al menos 2 puntos sobre el paladar (de una escotadura hamular a "
                         "la otra).")
    R = marco(np.asarray(eje, float))
    Ll = L @ R.T
    seg = np.linalg.norm(np.diff(Ll[:, :2], axis=0), axis=1)
    if seg.sum() < 5.0:
        raise ValueError(f"la línea del post-dam mide {seg.sum():.1f} mm: marcala de lado a lado del paladar.")
    a = cotas.ancho_mm
    lo = Ll[:, :2].min(axis=0) - a
    hi = Ll[:, :2].max(axis=0) + a
    xs, ys = np.arange(lo[0], hi[0] + paso_mm, paso_mm), np.arange(lo[1], hi[1] + paso_mm, paso_mm)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    G = np.c_[X.ravel(), Y.ravel()]
    # la distancia en planta de cada columna a la polilínea, y por dónde de su largo cae (para afinar las puntas)
    A, B = Ll[:-1, :2], Ll[1:, :2]
    AB = B - A
    t = np.clip(((G[:, None] - A[None]) * AB[None]).sum(-1) / np.maximum((AB ** 2).sum(-1), 1e-12)[None], 0, 1)
    D = np.linalg.norm(G[:, None] - (A[None] + t[..., None] * AB[None]), axis=-1)
    k = np.argmin(D, axis=1)
    s = D[np.arange(len(G)), k]
    acum = np.r_[0, np.cumsum(seg)]
    pos = acum[k] + t[np.arange(len(G)), k] * seg[k]                   # el largo recorrido hasta el pie
    punta = np.clip(np.minimum(pos, acum[-1] - pos) / (a / 2), 0, 1)   # 0 en las puntas, 1 desde medio ancho adentro
    prof = cotas.profundidad_mm * np.clip(1 - (2 * s / a) ** 2, 0, None) * punta
    zs = lo_mas_alto(V, F, R, G)
    dentro = (prof > 0) & np.isfinite(zs)
    if not dentro.any():
        raise ValueError("la línea del post-dam no cae sobre el escaneo.")
    abajo = np.where(dentro, zs - prof, np.inf).reshape(X.shape)
    arriba = np.where(dentro, zs + encima_mm, -np.inf).reshape(X.shape)
    v, f = _solido_por_columnas(xs, ys, abajo, arriba, R, paso_mm)
    return v, f, {"largo_mm": round(float(seg.sum()), 2), "profundidad_max_mm": round(float(prof.max()), 3)}


def disenar_base(V: np.ndarray, F: np.ndarray, eje, borde: np.ndarray, cotas: CotasBase, piezas: dict, plano_normal,
                 paso_mm: float = 0.3, post_dam: dict | None = None, alivios: list | None = None) -> dict:
    """La base (ver el docstring del módulo). `piezas`: {fdi: {V, F}} (del montaje o del encerado), `plano_normal`: la
    normal del plano oclusal (hacia oclusal). `post_dam`: {"linea": puntos, "cotas": CotasPostDam} (sólo la superior):
    el cordón se suma a la base y se mide en la base terminada cuánto entra en el escaneo. `alivios`: [{"contorno": puntos,
    "cotas": CotasAlivio}]: cada hueco se resta de la base y se mide la separación al tejido adentro de la zona."""
    import trimesh
    from ferula import CotasFerula, disenar
    from scipy.spatial import cKDTree

    cotas.verificar()
    if post_dam is not None:
        post_dam["cotas"].verificar()                      # antes de las cuentas largas
    for z in alivios or []:
        z["cotas"].verificar()
    if not piezas:
        raise ValueError("no hay dientes montados: la base va debajo de los dientes.")
    n = np.asarray(plano_normal, float)
    n /= np.linalg.norm(n)
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    plano = np.linalg.svd(np.eye(3) - np.outer(n, n))[0][:, :2]     # dos ejes del plano oclusal
    arbol = cKDTree(V @ plano)
    exterior, encias = [], {}
    for fdi, pz in piezas.items():
        Vp = np.asarray(pz["V"], float)
        cerca = arbol.query_ball_point(Vp.mean(0) @ plano, 6.0)
        if not cerca:
            raise ValueError(f"la {fdi} no está sobre el reborde.")
        hasta = float((V[cerca] @ n).min()) - 2.0
        Ve, Fe = encia(Vp, n, cotas.encia_cervical_mm + cotas.papila_mm, hasta)
        encias[fdi] = (Ve, Fe)
        exterior.append((Ve, Fe))                          # sólo la encía: el diente va aparte, en su alvéolo
    if cotas.papila_mm:
        # festoneada: la tronera entre vecinas se llena hasta la papila (la cápsula de las dos encías juntas)
        import encia_puente as ep
        claves = {int(k): k for k in encias}
        orden = sorted(claves, key=ep._lugar)
        for a_, b_ in zip(orden, orden[1:]):
            if ep._lugar(a_)[0] == ep._lugar(b_)[0] and ep._lugar(b_)[1] - ep._lugar(a_)[1] == 1:
                c = trimesh.convex.convex_hull(np.vstack([encias[claves[a_]][0], encias[claves[b_]][0]]))
                exterior.append((np.asarray(c.vertices), np.asarray(c.faces)))
    raices = {}
    if cotas.eminencia_mm:
        # las eminencias de las raíces: de la línea de la encía hasta la cara de afuera de la base sobre la vertiente
        # vestibular del reborde (escaneo + alivio + espesor); van al exterior como las encías y se recortan igual
        import encia_puente as ep
        from ferula import marco
        Re = marco(n)
        Le_ = V @ Re.T
        arbol_e = cKDTree(Le_[:, :2])
        for fdi, pz in piezas.items():
            Lp = np.asarray(pz["V"], float) @ Re.T
            v = ep.vestibular(pz, Re)
            vl = Re @ v
            cuello = Lp[Lp[:, 2] <= Lp[:, 2].min() + 1.0]
            pv = cuello[:, :2].mean(0) + vl[:2] * float(((cuello[:, :2] - cuello[:, :2].mean(0)) @ vl[:2]).max())
            bajo = arbol_e.query_ball_point(pv, 1.5)
            if not bajo:
                raise ValueError(f"debajo de la cara vestibular de la {fdi} no hay reborde escaneado para la eminencia.")
            za = float(Lp[:, 2].min()) + cotas.encia_cervical_mm
            zb = float(Le_[bajo, 2].max()) + cotas.alivio_mm + cotas.espesor_mm
            em = ep.eminencia(pz["V"], Re, v, za, zb, cotas.eminencia_mm)
            if em is not None:
                exterior.append(em)
                raices[fdi] = (vl, za, zb)
    cf = CotasFerula(separador_mm=cotas.alivio_mm, retencion_mm=0.0, espesor_oclusal_mm=cotas.espesor_mm,
                     espesor_periferico_mm=cotas.espesor_mm, impronta_mm=0.0, espesor_minimo_mm=cotas.espesor_minimo_mm,
                     fuente=cotas.fuente)
    r = disenar(V, F, eje, borde, cf, paso_mm=paso_mm, exterior=exterior)
    if "vertices" not in r:
        return {"aprueba": False, "avisos": r["avisos"]}
    entera = _solido(r["vertices"], r["caras"], "la base")
    troneras = {}
    if cotas.depresion_mm:
        # las depresiones entre las raíces: el canal de cada tronera vestibular, medido contra la cara de la base sin él
        import encia_puente as ep
        from ferula import marco
        Rt = marco(n)
        Lt = V @ Rt.T
        arbol_t = cKDTree(Lt[:, :2])
        claves = {int(k): k for k in piezas}
        orden = sorted(claves, key=ep._lugar)
        Vr, Fr = np.asarray(r["vertices"], float), np.asarray(r["caras"])
        for a_, b_ in zip(orden, orden[1:]):
            if not (ep._lugar(a_)[0] == ep._lugar(b_)[0] and ep._lugar(b_)[1] - ep._lugar(a_)[1] == 1):
                continue
            c, v, radio, h0 = ep.tronera_vestibular(piezas[claves[a_]], piezas[claves[b_]], Rt)
            bajo = arbol_t.query_ball_point(c, 1.5)
            if not bajo:
                raise ValueError(f"debajo de la tronera {a_}-{b_} no hay reborde escaneado para la depresión.")
            zb = ep.alturas_de_la_tronera(Vr, Fr, Rt, c, v, radio, h0 + cotas.encia_cervical_mm,
                                          float(Lt[bajo, 2].max()) + cotas.alivio_mm + cotas.espesor_mm)
            if zb is None:
                continue
            zs, bs = zb
            entera = entera - _solido(*ep.canal(c, v, radio, zs, bs, cotas.depresion_mm, Rt), "una depresión")
            troneras[(a_, b_)] = (c, v, zs, bs)
    fest = None
    if cotas.papila_mm:
        # el festoneado: la encía de cada diente sube hasta la papila en los contactos y baja en el medio
        import encia_puente as ep
        from ferula import marco
        Rn = marco(n)
        fest = ep.festoneado(piezas, Rn, cotas.encia_cervical_mm + cotas.papila_mm)
        Lb = np.asarray(r["vertices"], float) @ Rn.T
        Vf, Ff = ep.debajo_festoneado(fest, cotas.encia_cervical_mm, cotas.papila_mm, paso_mm, Lb[:, :2].min(0) - 1.0,
                                      Lb[:, :2].max(0) + 1.0, float(Lb[:, 2].min()) - 5.0, float(Lb[:, 2].max()) + 5.0,
                                      Rn)
        entera = entera ^ _solido(Vf, Ff, "el festoneado")
    restar = None                                          # los dientes (los alvéolos) y los huecos de alivio
    for pz in piezas.values():
        s = _solido(pz["V"], pz["F"], "un diente")
        restar = s if restar is None else restar + s
    pd = None
    if post_dam is not None:
        Vd, Fd, pd = cordon_post_dam(V, F, eje, post_dam["linea"], post_dam["cotas"],
                                     encima_mm=cotas.alivio_mm + 0.5)
        cordon = trimesh.Trimesh(Vd, Fd, process=True)
        if cordon.volume < 0:
            cordon.invert()
        entera = entera + _solido(np.asarray(cordon.vertices), np.asarray(cordon.faces), "el post-dam")
    huecos = []
    for z in alivios or []:
        Vh, Fh, info = hueco_alivio(V, F, eje, z["contorno"], z["cotas"], sobre_mm=cotas.alivio_mm)
        huecos.append(info)
        restar = restar + _solido(Vh, Fh, "una zona de alivio")
    base = (entera - restar).to_mesh()
    Vb, Fb = np.asarray(base.vert_properties)[:, :3].astype(float), np.asarray(base.tri_verts)
    mb = trimesh.Trimesh(Vb, Fb, process=False)
    escaneo = trimesh.Trimesh(V, F, process=False)
    # el aviso de la sonrisa removible («donde el encerado deja menos que el separador más el espesor…») no aplica: acá la
    # encía SIEMPRE pasa la cáscara mínima, es la cara de afuera de la base
    avisos = [x for x in r["avisos"] if not x.startswith("donde el encerado deja menos")]
    medido = {}
    for fdi, pz in piezas.items():
        Vp = np.asarray(pz["V"], float)
        h = Vp @ n
        en_base = mas_cercano(mb, Vp, hasta=0.02)[1] < 0.02
        cubre = float(h[en_base].max() - h.min()) if en_base.any() else 0.0
        sube = 0.0
        if fest is not None and en_base.any():
            import encia_puente as ep
            medio = en_base & (ep.u_festoneado(fest, int(fdi), (Vp @ Rn.T)[:, :2]) < 0.15)
            if medio.any():
                sube, cubre = cubre - float(h[medio].max() - h.min()), float(h[medio].max() - h.min())
        bajo = float(mas_cercano(escaneo, Vp[h <= h.min() + 1.0])[1].min())
        medido[fdi] = {"encia_sobre_el_cuello_mm": round(cubre, 3), "sube_sobre_el_diente_mm": round(sube, 3),
                       "al_reborde_mm": round(bajo, 3)}
        if bajo < cotas.espesor_minimo_mm + cotas.alivio_mm:
            avisos.append(f"la {fdi} queda a {bajo:.2f} mm del reborde: debajo no entra el mínimo de base "
                          f"({cotas.espesor_minimo_mm} mm). Subir el plano oclusal o desgastar el diente por cervical, "
                          f"como se hace en el laboratorio.")
    if raices:
        import encia_puente as ep
        LbE = Vb @ Re.T
        for fdi, (vl, za, zb) in raices.items():
            e = ep.medir_eminencia(LbE, np.asarray(piezas[fdi]["V"], float) @ Re.T, vl, za, zb)
            medido[fdi]["eminencia_mm"] = None if e is None else round(e, 3)
            if e is None or e < cotas.eminencia_mm - 0.15:
                avisos.append(f"en la {fdi} la eminencia sobresale {0 if e is None else e:.2f} mm, menos que lo pedido: el "
                              f"reborde está muy cerca de la línea de la encía o el festoneado se la come."
                              .replace(".", ",", 1))
    depresiones = {}
    if troneras:
        import encia_puente as ep
        for (a_, b_), (c, v, zs, bs) in troneras.items():
            i = len(zs) // 2
            ahora = float(ep.cara_por_vestibular(Vb, Fb, Rt, c, v, zs[i:i + 1])[0])
            hunde = float(bs[i] - ahora) if np.isfinite(ahora) else None
            # lo que queda de base debajo del fondo del canal: del punto más hondo de cada anillo al escaneo, menos el alivio
            D = cotas.depresion_mm * 4 * np.linspace(0, 1, len(zs)) * (1 - np.linspace(0, 1, len(zs)))
            fondo = np.c_[c + np.outer(bs - D, v), zs] @ Rt
            queda = float(mas_cercano(escaneo, fondo)[1].min()) - cotas.alivio_mm
            depresiones[f"{a_}-{b_}"] = {"hunde_mm": None if hunde is None else round(hunde, 3),
                                         "base_debajo_mm": round(queda, 3)}
            if hunde is None or abs(hunde - cotas.depresion_mm) > 0.15:
                avisos.append(f"entre la {a_} y la {b_} la depresión se hunde {0 if hunde is None else hunde:.2f} mm, no "
                              f"lo pedido ({cotas.depresion_mm:g} mm): el festoneado o el reborde la cortan."
                              .replace(".", ","))
            if queda < cotas.espesor_minimo_mm:
                avisos.append(f"entre la {a_} y la {b_} la depresión deja {queda:.2f} mm de base, menos que el mínimo del "
                              f"material ({cotas.espesor_minimo_mm} mm): hundirla menos.".replace(".", ","))
    papilas = []
    if fest is not None:
        import encia_puente as ep
        papilas, av = ep.medir_papilas(fest, Vb @ Rn.T, cotas.encia_cervical_mm, cotas.papila_mm)
        avisos += av
    if pd is not None:
        # medido en la base terminada: lo que entra en el escaneo a lo largo de la línea (en las columnas del cordón)
        from ferula import marco
        R = marco(np.asarray(eje, float))
        Ll = np.asarray(post_dam["linea"], float) @ R.T
        u = np.linspace(0, 1, 200)
        acum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Ll[:, :2], axis=0), axis=1))]
        sobre = np.c_[np.interp(u * acum[-1], acum, Ll[:, 0]), np.interp(u * acum[-1], acum, Ll[:, 1])]
        medio = sobre[(u * acum[-1] > post_dam["cotas"].ancho_mm) & (u * acum[-1] < acum[-1] - post_dam["cotas"].ancho_mm)]
        from distancia import columnas
        ip_e, z_e = columnas(V, F, R, medio)
        ip_b, z_b = columnas(Vb, Fb, R, medio)
        esc = np.full(len(medio), -np.inf)
        np.maximum.at(esc, ip_e, z_e)
        piso = np.full(len(medio), np.inf)
        np.minimum.at(piso, ip_b, z_b)                       # la cara de abajo de la base (la que toca el paladar)
        entra = esc - piso
        pd["entra_mm"] = {"min": round(float(np.nanmin(entra)), 3), "mediana": round(float(np.nanmedian(entra)), 3),
                          "max": round(float(np.nanmax(entra)), 3)}
        if np.nanmin(entra) < post_dam["cotas"].profundidad_mm - 0.15:
            avisos.append(f"el post-dam entra {np.nanmin(entra):.2f} mm en el paladar en algún punto de la línea, menos "
                          f"que los {post_dam['cotas'].profundidad_mm} mm pedidos: revisar que la línea caiga adentro del "
                          f"borde de la base.".replace(".", ",", 1))
    if huecos:
        # medido en la base terminada: la separación del intradós al tejido adentro de cada zona, pasada la rampa
        from distancia import columnas
        from ferula import marco
        from matplotlib.path import Path
        R = marco(np.asarray(eje, float))
        for z, info in zip(alivios, huecos):
            Cl = (np.asarray(z["contorno"], float) @ R.T)[:, :2]
            lo, hi = Cl.min(axis=0), Cl.max(axis=0)
            X, Y = np.meshgrid(np.arange(lo[0], hi[0], 0.5), np.arange(lo[1], hi[1], 0.5), indexing="ij")
            G = np.c_[X.ravel(), Y.ravel()]
            A, B = Cl, np.roll(Cl, -1, axis=0)
            AB = B - A
            t = np.clip(((G[:, None] - A[None]) * AB[None]).sum(-1) / np.maximum((AB ** 2).sum(-1), 1e-12)[None], 0, 1)
            d = np.linalg.norm(G[:, None] - (A[None] + t[..., None] * AB[None]), axis=-1).min(axis=1)
            G = G[Path(Cl).contains_points(G) & (d > z["cotas"].rampa_mm + 0.3)]
            if not len(G):
                info["separacion_mm"] = None
                avisos.append(f"la zona de alivio de {info['area_mm2']} mm² es más chica que su rampa: no se pudo medir.")
                continue
            ie, ze = columnas(V, F, R, G)
            ib, zb = columnas(Vb, Fb, R, G)
            esc = np.full(len(G), -np.inf)
            np.maximum.at(esc, ie, ze)
            piso = np.full(len(G), np.inf)
            np.minimum.at(piso, ib, zb)
            sep = (piso - esc)[np.isfinite(piso - esc)]
            pedido = cotas.alivio_mm + z["cotas"].alivio_mm
            info["separacion_mm"] = {"min": round(float(sep.min()), 3), "mediana": round(float(np.median(sep)), 3),
                                     "pedido": round(pedido, 3)} if len(sep) else None
            if not len(sep) or sep.min() < pedido - 0.15:
                avisos.append(f"en la zona de alivio de {info['area_mm2']} mm² la base queda a "
                              f"{(sep.min() if len(sep) else 0):.2f} mm del tejido, menos que los {pedido:.2f} pedidos: "
                              f"revisar que la zona caiga adentro del borde de la base.")
    ok = bool(r["aprueba"] and mb.is_watertight and all(m["al_reborde_mm"] >= cotas.espesor_minimo_mm + cotas.alivio_mm
                                                         for m in medido.values())
              and all(d["base_debajo_mm"] >= cotas.espesor_minimo_mm for d in depresiones.values()))
    return {"aprueba": ok, "avisos": avisos, "vertices": Vb, "caras": Fb, "estanca": bool(mb.is_watertight),
            "volumen_mm3": float(mb.volume) if mb.is_watertight else None,
            "entera": (np.asarray(r["vertices"]), np.asarray(r["caras"])), "encias": encias,
            "espesor": r["espesor"], "medido": medido, "cotas": cotas, "post_dam": pd, "alivios": huecos,
            "papilas": papilas, "depresiones": depresiones}
