"""EL DOCUMENTO DE CASO y el MARCO DE CADA PIEZA (etapa 2 del plan).

Dos cosas que hasta acá no existían, y sin las cuales ningún resultado se puede volver a correr igual:

  · EL MARCO de la pieza: una matriz 4×4 mundo → pieza. Todo módulo la recibe; ninguno supone el Z del escáner.
  · EL DOCUMENTO: las entradas con su hash, y por pieza el marco, el margen, los parámetros EFECTIVOS con su `fuente`,
    el diente de biblioteca y la procedencia de cada campo. Reabrirlo reproduce idéntico.

═══ EL MARCO ═══

    origen   el centroide del margen (el mismo de `colocar_corona.plano_del_margen`)
    Z        oclusal: la normal del plano del margen, con el signo del MUÑÓN (`oclusal_desde_preparacion`). El
             antagonista queda como control cruzado: con sobremordida profunda dice lo contrario y se avisa.
    X        vestibular: la normal hacia afuera del CONTORNO de la arcada a la altura de la pieza (cápsula convexa de la
             arcada proyectada en su plano oclusal, promediada en ±4 mm), sin la componente en Z.
    Y        Z × X.

LA MATRIZ ES SIEMPRE UNA ROTACIÓN (det +1), y por eso Y NO es siempre mesial. Con X vestibular y Z oclusal, Z × X
apunta a mesial en los cuadrantes 2 y 4 y a DISTAL en el 1 y el 3: es geometría, no una elección (la 16 y la 26 son
imágenes especulares). La cuenta, en coordenadas del paciente R-A-S (derecha, anterior, superior; dextrógiras): en la
16 Z = −S y X = +R, así que Z × X = −(S × R) = −A, hacia atrás. La primera versión de este módulo hizo la cuenta en
L-A-S, que es levógira, y la tabla salió al revés; la agarró el banco real (mesial lejos de los centrales en
001_16/26/11/21). Una escena analítica armada con la misma cuenta la habría confirmado. Para que Y fuera mesial en las cuatro la matriz tendría que ser una reflexión, y una reflexión
aplicada a una malla con `p @ R.T + t` ―como la aplican todos los módulos― invierte sus caras sin avisar, y una corona
de biblioteca llevada con ella sale espejada: una 16 con forma de 26. Así que `mesial_en_y` (+1 / −1, del FDI) dice
hacia dónde está mesial, y el vector `mesial` va escrito en el documento.

QUE MESIAL APUNTE A LA LÍNEA MEDIA SE COMPRUEBA, no se supone: si la geometría dice lo contrario que el FDI, el
escaneo está espejado o la pieza no es la que se dijo, y el marco no aprueba. Es la misma clase de error que la corona
invertida: se ve como un diente normal, del lado que no es.

LO QUE LA ARCADA NO PUEDE DAR. Con un escaneo de cuadrante no hay contorno de arcada, y una tira de tres dientes no
distingue vestibular de lingual. No se adivina: se pide (`vestibular=`), y queda anotado que fue declarado.

═══ EL DOCUMENTO ═══

JSON con esquema versionado. Los números se guardan como los escribe Python (`repr`, el más corto que vuelve al mismo
float): ida y vuelta exacta, bit a bit. Un no-finito no se guarda como `null`, se rechaza: volvería distinto.

Las mallas se referencian por ruta RELATIVA a la carpeta del documento y por sha256. El documento va en la carpeta del
caso, al lado de sus mallas: así se lleva entero, y el nombre de la carpeta ―que suele ser el del paciente― no se
escribe adentro. Al abrir se recalcula cada hash; una malla cambiada o ausente se informa y el caso no aprueba: el
marco y el margen describen la malla que había.

La procedencia de cada campo dice qué módulo lo produjo y con qué código: `version` es el sha256 del archivo fuente
del módulo (no hay versiones a mano que se olviden de subir).
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import os

import numpy as np
from scipy.spatial import ConvexHull

from colocar_corona import BIBLIOTECA, oclusal_desde_antagonista, oclusal_desde_preparacion, plano_del_margen

ESQUEMA = "dentalcore-cad/caso"
VERSION = 1

# Valores DEL ALGORITMO, no clínicos.
#: Medio ancho de la ventana sobre el contorno en la que se promedia su normal: ±4 mm es medio molar, para que un solo
#: vértice de la cápsula no decida el vestibular.
VENTANA_MM = 4.0
#: Para llamar «arcada» a un contorno: la abertura posterior (la arista más larga de la cápsula) y la profundidad a lo
#: largo de la línea media. Una arcada completa mide ~40–55 mm de lado a lado y ~35–45 de fondo; un cuadrante de tres
#: o cuatro dientes, 15–20 mm de ancho. Los umbrales quedan en el medio.
ARCADA_ABERTURA_MIN_MM = 30.0
ARCADA_PROFUNDIDAD_MIN_MM = 25.0
#: Un pedazo con menos de este porcentaje de las caras es miga del escáner y no entra en el contorno.
MIGA = 0.01
#: Coseno a partir del cual la geometría confirma (o contradice) el mesial / vestibular del marco.
EVIDENCIA_MIN = 0.2
#: Qué tan lejos de la línea media ESTIMADA tiene que estar la pieza para que se pueda decir de qué lado está. La línea
#: media del contorno erra hasta 6,2 mm (ver `geometria_arcada`) y un central está a ~3,9 mm de la verdadera: para que
#: un central se lea del lado equivocado a más de 8 mm, el error tendría que pasar de 11,9 ―el doble del peor medido―.
#: Así los centrales quedan «no concluyente», y los laterales en adelante se juzgan. Sin esta franja, 4 de 31
#: centrales del banco (002, 006, 014, 015; todos 21) daban «espejado» con el marco bien (mesial hacia el 11).
LINEA_MEDIA_INCIERTA_MM = 8.0


def _version(ruta: str) -> str:
    return hashlib.sha256(open(ruta, "rb").read()).hexdigest()[:16]


def procedencia(modulo: str, **extra) -> dict:
    """Qué módulo produjo un campo, y con qué código (sha256 de su archivo fuente)."""
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{modulo}.py")
    return {"modulo": modulo, "version": _version(ruta), **extra}


def sha256_archivo(ruta: str) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


# ══ EL MARCO ═══════════════════════════════════════════════════════════════════════════════════════════════════════

def geometria_arcada(vertices: np.ndarray, caras: np.ndarray | None = None) -> dict:
    """El contorno de la arcada en su plano oclusal, su línea media y si alcanza para llamarla arcada.

    · Plano: el de menor varianza de los vértices (sin signo: sólo se proyecta).
    · Contorno: la cápsula convexa de la proyección, SIN su arista más larga, que es la abertura posterior (de la
      última pieza de un lado a la del otro). Las migas del escáner se descartan antes (pedazos de < 1 % de las caras):
      una sola lejos del arco movería la cápsula.
    · Línea media: el eje de SIMETRÍA del contorno ―la recta que mejor lo refleja sobre sí mismo―, buscada a partir
      del eje principal del polígono. Medido contra el medio de 11 y 21 del segmentador en 14 arcadas del banco: erra
      hasta 6,2 mm (mediana ~1,5); el eje de momentos erraba hasta 10,3 (006, con un lado del vestíbulo más escaneado)
      y por la mitad de la abertura, hasta 9,9. Sólo la usa la comprobación de mesial, no la matriz.
    """
    V = np.asarray(vertices, float)
    if caras is not None and len(caras):
        from trimesh.graph import connected_components
        from trimesh import Trimesh
        F = np.asarray(caras)
        m = Trimesh(V, F, process=False)
        trozos = connected_components(m.face_adjacency, nodes=np.arange(len(F)))
        grandes = [t for t in trozos if len(t) >= MIGA * len(F)]
        V = V[np.unique(F[np.concatenate(grandes)])]
    c0 = V.mean(0)
    _, e = np.linalg.eigh(np.cov((V - c0).T))
    n, u = e[:, 0], e[:, 2]
    v = np.cross(n, u)
    Q = np.c_[(V - c0) @ u, (V - c0) @ v]
    H = Q[ConvexHull(Q).vertices]                              # antihorario
    aristas = np.roll(H, -1, 0) - H
    largo = np.linalg.norm(aristas, axis=1)
    k = int(np.argmax(largo))
    normales = np.c_[aristas[:, 1], -aristas[:, 0]] / largo[:, None]   # hacia afuera, en antihorario

    # centroide de área y momentos del polígono
    x0, y0 = H[:, 0], H[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    cr = x0 * y1 - x1 * y0
    area = cr.sum() / 2
    G = np.array([((x0 + x1) * cr).sum(), ((y0 + y1) * cr).sum()]) / (6 * area)
    Hg = H - G
    a0, b0 = Hg[:, 0], Hg[:, 1]
    a1, b1 = np.roll(a0, -1), np.roll(b0, -1)
    crg = a0 * b1 - a1 * b0
    ixx = ((a0 * a0 + a0 * a1 + a1 * a1) * crg).sum() / 12
    iyy = ((b0 * b0 + b0 * b1 + b1 * b1) * crg).sum() / 12
    ixy = ((a0 * b1 + 2 * a0 * b0 + 2 * a1 * b1 + a1 * b0) * crg).sum() / 24
    _, ejes = np.linalg.eigh(np.array([[ixx, ixy], [ixy, iyy]]))
    adelante = -normales[k]
    eje = ejes[:, int(np.argmax(np.abs(ejes.T @ adelante)))]
    eje = eje if eje @ adelante > 0 else -eje
    O, eje = _eje_de_simetria(H, G, eje)

    # el punto anterior de la línea media: donde el rayo O + t·eje sale del polígono
    t_sal = np.inf
    for p, d in zip(H, aristas):
        A = np.array([eje, -d]).T
        if abs(np.linalg.det(A)) < 1e-12:
            continue
        t, s = np.linalg.solve(A, p - O)
        if t > 0 and -1e-9 <= s <= 1 + 1e-9:
            t_sal = min(t_sal, t)
    lateral = np.array([-eje[1], eje[0]])
    profundidad = float(np.ptp(H @ eje))
    completa = bool(largo[k] >= ARCADA_ABERTURA_MIN_MM and profundidad >= ARCADA_PROFUNDIDAD_MIN_MM)
    a3 = lambda q: c0 + q[0] * u + q[1] * v  # noqa: E731
    d3 = lambda q: q[0] * u + q[1] * v  # noqa: E731
    # el contorno abierto: de la punta posterior de un lado a la del otro, sin la abertura
    orden = (np.arange(len(H)) + k + 1) % len(H)
    return {
        "completa": completa,
        "normal": n,
        "centro": a3(G),
        "adelante": d3(eje),
        "punto_anterior": a3(O + t_sal * eje),
        "contorno": np.array([a3(q) for q in H[orden]]),
        "abertura_mm": float(largo[k]),
        "profundidad_mm": profundidad,
        "ancho_mm": float(np.ptp(H @ lateral)),
        "_plano": (c0, u, v),
        "_contorno2d": H[orden],
    }


#: El criterio de las PUNTAS (de la herramienta, no clínico; calibrado en 38 arcadas reales con su antagonista,
#: `pruebas/puntas_arcada.py`): un vértice es punta si es el más alto a `PUNTA_RADIO_MM` a la redonda y sobresale
#: `PUNTA_PROMINENCIA_MM` de la mediana de ese entorno. Hacia los dientes hubo 17 a 32; hacia el otro lado, 0 a 10 (el
#: peor, 24 contra 10). Se decide sólo si un lado tiene al menos `PUNTA_RAZON` veces las del otro y `PUNTA_MINIMO`.
PUNTA_RADIO_MM = 2.0
PUNTA_PROMINENCIA_MM = 0.3
PUNTA_LEJOS_DEL_BORDE_MM = 3.0
PUNTA_RAZON = 2.0
PUNTA_MINIMO = 10


def puntas_de_la_arcada(vertices: np.ndarray, caras: np.ndarray, u) -> dict:
    """De qué lado de la dirección `u` están las puntas de las cúspides y los bordes incisales: cuenta las puntas hacia
    +u y hacia −u (lejos del borde abierto, que es un corte). No mira la orientación de las caras ni de qué lado queda el
    borde: es la forma sola, un control independiente de los otros dos. `lado` = +1 (los dientes hacia u), −1, o None si
    ningún lado gana claro (un modelo sin dientes, muy gastado o recortado: queda sin confirmar)."""
    import trimesh
    from scipy.spatial import cKDTree
    V = np.asarray(vertices, float)
    u = np.asarray(u, float) / np.linalg.norm(u)
    m = trimesh.Trimesh(V, np.asarray(caras), process=False)
    ar = m.edges_sorted[trimesh.grouping.group_rows(m.edges_sorted, require_count=1)]
    borde = np.unique(ar)
    lejos = (cKDTree(V[borde]).query(V, workers=-1)[0] > PUNTA_LEJOS_DEL_BORDE_MM) if len(borde) else np.ones(len(V), bool)
    idx = np.nonzero(lejos)[0]
    vec = cKDTree(V).query_ball_point(V[idx], PUNTA_RADIO_MM, workers=-1, return_sorted=False)
    largos = np.fromiter((len(x) for x in vec), int, len(vec))
    todos = np.fromiter((j for x in vec for j in x), int, int(largos.sum()))
    ini = np.r_[0, np.cumsum(largos)[:-1]]
    h = V @ u
    cuenta = {}
    for s in (1, -1):
        hh = s * h[todos]
        es_max = s * h[idx] >= np.maximum.reduceat(hh, ini) - 1e-9
        pk = [idx[k] for k in np.nonzero(es_max)[0]
              if s * h[idx[k]] - np.median(hh[ini[k]:ini[k] + largos[k]]) > PUNTA_PROMINENCIA_MM]
        tomadas = []                                    # una punta con dos vértices empatados en lo más alto es una
        for i in sorted(pk, key=lambda i: -s * h[i]):
            if all(np.linalg.norm(V[i] - V[j]) >= PUNTA_RADIO_MM for j in tomadas):
                tomadas.append(i)
        cuenta[s] = len(tomadas)
    lado = None
    for s in (1, -1):
        if cuenta[s] >= PUNTA_MINIMO and cuenta[s] >= PUNTA_RAZON * cuenta[-s]:
            lado = s
    return {"hacia": cuenta[1], "contra": cuenta[-1], "lado": lado}


def oclusal_de_la_arcada(vertices: np.ndarray, caras: np.ndarray) -> np.ndarray:
    """La dirección oclusal de una arcada escaneada SIN el antagonista: la normal de su plano (`geometria_arcada`) con el
    signo que deja el BORDE ABIERTO del escaneo (el corte del vestíbulo y del piso de boca) del lado apical. No depende
    del bobinado de las caras, que no siempre viene bien. Medido el 10/12 en 19 pacientes del banco, arcada y
    antagonista (38 escaneos): 38/38 igual al signo que da el antagonista (`ferula.eje_de_la_arcada`), con el borde
    entre 4,0 y 7,6 mm hacia apical del centro (0,18 a 0,37 del alto). Se niega si el escaneo está cerrado o el borde
    queda a menos de 0,1 del alto del centro: ahí el lado no se deduce."""
    V = np.asarray(vertices, float)
    F = np.asarray(caras, np.int64)
    g = geometria_arcada(V, F)
    if not g["completa"]:
        raise ValueError(f"no es una arcada completa (abertura {g['abertura_mm']:.0f} mm, profundidad "
                         f"{g['profundidad_mm']:.0f} mm): su plano no dice hacia dónde es oclusal.")
    n = np.asarray(g["normal"], float)
    aristas = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    u, cuenta = np.unique(aristas, axis=0, return_counts=True)
    borde = np.unique(u[cuenta == 1])
    if len(borde) == 0:
        raise ValueError("el escaneo está cerrado (sin borde): el lado oclusal no se deduce de su corte.")
    alto = float((V[borde].mean(0) - V.mean(0)) @ n)
    if abs(alto) < 0.1 * float(np.ptp(V @ n)):
        raise ValueError(f"el borde del escaneo queda a {abs(alto):.1f} mm del centro, casi a su altura: el lado "
                         f"oclusal no se deduce.")
    return -n if alto > 0 else n


def _eje_de_simetria(H: np.ndarray, G: np.ndarray, eje0: np.ndarray, con_costo: bool = False) -> tuple:
    """La recta (punto, dirección) que mejor refleja el contorno sobre sí mismo: el contorno cerrado se muestrea cada
    0,5 mm, se refleja, y se minimiza la distancia media de lo reflejado al original. Grilla de ±20° y ±15 mm alrededor
    de G y `eje0`, y dos refinamientos (al final, 0,1° y 0,05 mm). Con `con_costo`, también la distancia media."""
    from scipy.spatial import cKDTree
    Q = np.vstack([H, H[:1]])
    D = np.vstack([a + np.outer(np.arange(n) / n, b - a) for a, b in zip(Q[:-1], Q[1:])
                   for n in [max(1, int(np.ceil(np.linalg.norm(b - a) / 0.5)))]])
    arbol = cKDTree(D)

    def costo(th, d):
        n = np.array([-np.sin(th), np.cos(th)])
        return float(arbol.query(D - 2 * np.outer((D - (G + d * n)) @ n, n), workers=-1)[0].mean())

    th, d = float(np.arctan2(eje0[1], eje0[0])), 0.0
    for ancho_t, paso_t, ancho_d, paso_d in ((20, 2, 15, 1), (2, 0.5, 1, 0.25), (0.5, 0.1, 0.25, 0.05)):
        c, th, d = min((costo(t, x), t, x) for t in th + np.radians(np.arange(-ancho_t, ancho_t + 1e-9, paso_t))
                       for x in d + np.arange(-ancho_d, ancho_d + 1e-9, paso_d))
    eje = np.array([np.cos(th), np.sin(th)])
    if con_costo:                                              # la distancia media de lo reflejado: para comparar arranques
        return G + d * np.array([-eje[1], eje[0]]), eje, c
    return G + d * np.array([-eje[1], eje[0]]), eje


def vestibular_desde_arcada(geo: dict, p: np.ndarray) -> tuple[np.ndarray, float]:
    """La normal hacia afuera del contorno de la arcada frente a `p` (3D, en el plano de la arcada) y la distancia de
    `p` al contorno (mm). Se integra la normal de cada arista sobre ±VENTANA_MM de largo alrededor del punto más
    cercano, recortando las aristas en el borde de la ventana: así es continua y no salta de una arista a la otra."""
    c0, u, v = geo["_plano"]
    q = np.array([(p - c0) @ u, (p - c0) @ v])
    C = geo["_contorno2d"]
    a, b = C[:-1], C[1:]
    d = b - a
    L = np.linalg.norm(d, axis=1)
    t = np.clip(((q - a) * d).sum(1) / L ** 2, 0, 1)
    dist = np.linalg.norm(a + t[:, None] * d - q, axis=1)
    j = int(np.argmin(dist))
    s0 = np.r_[0, np.cumsum(L)[:-1]]
    s = s0[j] + t[j] * L[j]
    peso = np.clip(np.minimum(s0 + L, s + VENTANA_MM) - np.maximum(s0, s - VENTANA_MM), 0, None)
    # la normal hacia afuera: el contorno abierto conserva el sentido antihorario de la cápsula
    nrm = np.c_[d[:, 1], -d[:, 0]] / L[:, None]
    n2 = (peso[:, None] * nrm).sum(0)
    n2 /= np.linalg.norm(n2)
    return n2[0] * u + n2[1] * v, float(dist[j])


#: EL ESPEJO DE LA ARCADA: el contorno da el plano de simetría con hasta 6,2 mm de error (`geometria_arcada`), más que
#: medio lateral. Se refleja la arcada por ese plano corrido de −8 a +8 mm cada 1 mm, se registra cada reflejo sobre la
#: arcada (`registro_preop.icp_plano`, recortado) y se queda el que más puntos deja a < 0,25 mm; después se afina. Es
#: «espejar el diente sano y usarlo de Pre-Op»: lo que cae sobre el sitio de una pieza es su contralateral. Medido en las
#: 19 arcadas del banco con dientes segmentados (09/12, sacando el diente del sitio de la arcada): el borde del lateral
#: espejado cae a 0,40 mm de mediana del verdadero (p90 0,94), el del canino a 0,50 (p90 1,06)
#: (`colocar_corona.borde_espejado`); comparando los dientes segmentados de los dos lados, 0,60 y 0,53: el registro no
#: agrega error.
ESPEJO_BARRIDO_MM = (-8.0, 8.0, 1.0)
ESPEJO_CERCA_MM = 0.25


def espejo_de_arcada(vertices: np.ndarray, caras: np.ndarray, geo: dict, excluir: np.ndarray | None = None,
                     semilla: int = 0) -> np.ndarray:
    """La afín 4 × 4 (con reflexión, det −1) que lleva la arcada a su imagen especular registrada sobre ella misma.
    `excluir` (máscara de vértices) queda fuera del registro: el muñón no tiene contralateral."""
    from scipy.spatial import cKDTree
    from trimesh import Trimesh
    from registro_preop import aplicar, icp_plano
    V = np.asarray(vertices, float)
    n = np.asarray(geo["normal"], float)
    w = np.cross(n, geo["adelante"])
    w /= np.linalg.norm(w)
    S = np.eye(4)
    S[:3, :3] = np.eye(3) - 2 * np.outer(w, w)
    S[:3, 3] = 2 * float(np.asarray(geo["punto_anterior"]) @ w) * w
    N = Trimesh(V, np.asarray(caras), process=False).vertex_normals
    iv = np.arange(len(V)) if excluir is None else np.nonzero(~np.asarray(excluir, bool))[0]
    rng = np.random.default_rng(semilla)
    dst_i = rng.choice(iv, min(40000, len(iv)), replace=False)
    src = V[rng.choice(iv, min(8000, len(iv)), replace=False)]
    dst, nrm = V[dst_i], N[dst_i]
    arbol = cKDTree(dst)

    def corrido(d):
        T = S.copy()
        T[:3, 3] += 2 * d * w
        return T

    def cerca(T):
        return float((arbol.query(aplicar(T, src), workers=-1)[0] < ESPEJO_CERCA_MM).mean())

    a, b, paso = ESPEJO_BARRIDO_MM
    candidatos = []
    for d in np.arange(a, b + 1e-9, paso):
        T = corrido(d)
        T = icp_plano(aplicar(T, src), dst, nrm, iters=8, umbrales=(1.0, 0.5), arbol=arbol) @ T
        candidatos.append((cerca(T), T))
    T = max(candidatos, key=lambda x: x[0])[1]
    return icp_plano(aplicar(T, src), dst, nrm, iters=40, arbol=arbol) @ T


def mesial_en_y(fdi: int) -> int:
    """+1 si Z × X apunta a mesial (cuadrantes 2 y 4, y 6 y 8 temporales), −1 si apunta a distal (1 y 3, 5 y 7)."""
    q, pieza = divmod(int(fdi), 10)
    if not (1 <= q <= 8 and 1 <= pieza <= 8):
        raise ValueError(f"{fdi} no es una pieza en notación FDI (cuadrante 1–8, pieza 1–8).")
    return 1 if q % 2 == 0 else -1


def marco_pieza(fdi: int, margen: np.ndarray, arcada_vertices: np.ndarray, arcada_caras: np.ndarray | None = None,
                antagonista_vertices: np.ndarray | None = None, geometria: dict | None = None,
                vestibular: np.ndarray | None = None) -> dict:
    """El marco de la pieza: matriz 4×4 mundo → pieza (filas X vestibular, Y = Z × X, Z oclusal; origen en el
    centroide del margen), con las comprobaciones que lo sostienen.

    `vestibular`, si viene, lo DECLARA una persona y reemplaza al del contorno; hace falta cuando el escaneo es de un
    cuadrante. `geometria` es la de `geometria_arcada`, para no recalcularla por pieza.
    """
    s = mesial_en_y(fdi)
    M = np.asarray(margen, float)
    c, _, _ = plano_del_margen(M)
    z = oclusal_desde_preparacion(M, np.asarray(arcada_vertices, float))
    avisos = []
    compr: dict = {}

    if antagonista_vertices is not None:
        try:
            compr["antagonista_confirma_oclusal"] = bool(
                oclusal_desde_antagonista(M, np.asarray(antagonista_vertices, float)) @ z > 0)
        except ValueError:
            compr["antagonista_confirma_oclusal"] = None
        if compr["antagonista_confirma_oclusal"] is False:
            avisos.append(
                "el antagonista de enfrente queda del lado APICAL del margen, al revés que el muñón. El marco se "
                "orientó por el muñón; revisar la mordida (sobremordida profunda, o el antagonista mal registrado).")

    geo = geometria if geometria is not None else geometria_arcada(arcada_vertices, arcada_caras)
    compr["arcada"] = {k: geo[k] for k in ("completa", "abertura_mm", "profundidad_mm", "ancho_mm")}
    if vestibular is not None:
        x = np.asarray(vestibular, float)
        origen_x = "declarado"
    else:
        if not geo["completa"]:
            raise ValueError(
                f"el escaneo no tiene contorno de arcada (abertura {geo['abertura_mm']:.0f} mm, fondo "
                f"{geo['profundidad_mm']:.0f} mm): con un cuadrante no se distingue vestibular de lingual. No se "
                f"adivina: se declara (`vestibular`).")
        x, compr["distancia_al_contorno_mm"] = vestibular_desde_arcada(geo, c)
        origen_x = "contorno de la arcada"
    x = x - (x @ z) * z
    if np.linalg.norm(x) < 0.3:
        raise ValueError("el vestibular es casi paralelo al eje oclusal: no define un giro.")
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    mesial = s * y

    def evidencia(hacia):
        h = hacia - (hacia @ z) * z
        return float(h @ mesial / np.linalg.norm(h)) if np.linalg.norm(h) > 1e-9 else 0.0

    def veredicto(e):
        return True if e >= EVIDENCIA_MIN else False if e <= -EVIDENCIA_MIN else None

    # mesial hacia la línea media (si hay arcada); vestibular hacia afuera del centro de la arcada
    if geo["completa"]:
        e_m = evidencia(geo["punto_anterior"] - c)
        lat = np.cross(z, geo["adelante"])
        a_la_linea = abs(float((c - geo["punto_anterior"]) @ lat)) / max(np.linalg.norm(lat), 1e-9)
        r = c - geo["centro"]
        r = r - (r @ z) * z
        e_v = float(r @ x / np.linalg.norm(r))
        compr["mesial_hacia_linea_media"] = {
            "coseno": round(e_m, 4), "a_la_linea_media_mm": round(a_la_linea, 2),
            "confirma": veredicto(e_m) if a_la_linea >= LINEA_MEDIA_INCIERTA_MM else None}
        compr["vestibular_hacia_afuera"] = {"coseno": round(e_v, 4), "confirma": veredicto(e_v)}
        if compr["mesial_hacia_linea_media"]["confirma"] is False:
            avisos.append(
                f"para la {fdi}, mesial (Z × X {'' if s > 0 else 'invertido '}por el cuadrante) apunta LEJOS de la "
                f"línea media: el escaneo está espejado o la pieza no es la {fdi}. Una corona puesta con este marco "
                f"queda con mesial y distal cambiados, y se ve como un diente normal.")
        elif compr["mesial_hacia_linea_media"]["confirma"] is None:
            avisos.append(
                f"la {fdi} está a {a_la_linea:.1f} mm de la línea media estimada, que erra hasta ~6 mm: la geometría "
                f"no alcanza a confirmar hacia dónde está mesial, y un escaneo espejado no se detectaría acá. Queda "
                f"el del FDI.")
        if veredicto(e_v) is False:
            avisos.append("el vestibular apunta hacia el centro de la arcada: el contorno no es el de esta pieza.")
    else:
        avisos.append("sin contorno de arcada no se puede comprobar que mesial apunte a la línea media.")

    R = np.stack([x, y, z])
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = -R @ c
    aprueba = not any(v is False for v in (
        compr.get("mesial_hacia_linea_media", {}).get("confirma"),
        compr.get("vestibular_hacia_afuera", {}).get("confirma")))
    return {
        "mundo_a_pieza": T,
        "origen_mm": c,
        "ejes": {"vestibular": x, "mesial": mesial, "oclusal": z},
        "mesial_en_y": s,
        "aprueba": aprueba,
        "avisos": avisos,
        "comprobaciones": compr,
        "procedencia": procedencia(
            "caso", origen="centroide del margen", oclusal="muñón (colocar_corona.oclusal_desde_preparacion)",
            vestibular=origen_x, colocar_corona=_version(os.path.join(os.path.dirname(__file__), "colocar_corona.py"))),
    }


# ══ EL DOCUMENTO ═══════════════════════════════════════════════════════════════════════════════════════════════════

def malla(ruta: str, vertices: int, caras: int, rol: str, sha256: str | None = None,
          saneado: dict | None = None, pose: list | None = None, editada: dict | None = None) -> dict:
    """Una entrada del documento. `vertices`/`caras` son los de la malla con la que se trabajó (soldada). `sha256`,
    si viene, es el que se calculó al CARGARLA: si el archivo cambió entre la carga y el guardado, el documento tiene
    que describir el que estaba en memoria. `saneado`, si la malla se saneó (`sanear_escaneo`): umbrales con fuente,
    pasos, hallazgos y la huella del resultado, para sanear igual al reabrir y volver a advertir. `editada`, si se
    editó a mano (`editar_malla`): `ruta` es entonces la malla editada que se escribió al guardar, y esto dice de qué
    archivo salió (nombre y hash) y qué ediciones se le hicieron; el saneado y la mordida ya vienen adentro."""
    m = {"ruta": os.path.abspath(os.path.expanduser(ruta)), "rol": rol,
         "sha256": sha256 or sha256_archivo(ruta), "vertices": int(vertices), "caras": int(caras)}
    if saneado is not None:
        m["saneado"] = saneado
    if pose is not None:
        # la mordida apoyada (`mordida.asentar`): matriz 4×4 que lleva el archivo a donde se trabajó
        m["pose"] = {"matriz": pose, "procedencia": "mordida.asentar"}
    if editada is not None:
        m["editada"] = editada
    return m


def biblioteca(fdi: int, carpeta: str = BIBLIOTECA) -> dict:
    """El diente de biblioteca usado: pieza, archivo y su hash (que es su versión)."""
    archivo = f"corona_{int(fdi)}.drc"
    return {"fdi": int(fdi), "archivo": archivo, "sha256": sha256_archivo(os.path.join(carpeta, archivo)),
            "procedencia": "Frontend/public/coronas (coronas.json)"}


def pieza(fdi: int, marco: dict, margen: np.ndarray, malla_margen: str, parametros: dict | None = None,
          biblioteca_usada: dict | None = None, procedencia_margen: dict | None = None) -> dict:
    """Una restauración. Cada parámetro es {"valor": …, "fuente": "…"}: sin fuente no se guarda."""
    for nombre, p in (parametros or {}).items():
        if not isinstance(p, dict) or "valor" not in p or not str(p.get("fuente", "")).strip():
            raise ValueError(
                f"el parámetro «{nombre}» no trae `fuente`. Un número con pinta clínica sin su origen es más "
                f"peligroso que un campo vacío: el caso no se guarda así.")
    return {"fdi": int(fdi), "marco": marco,
            "margen": {"malla": malla_margen, "puntos_mm": np.asarray(margen, float),
                       "procedencia": procedencia_margen or {}},
            "parametros": parametros or {}, "biblioteca": biblioteca_usada}


def _a_json(x, donde: str):
    if isinstance(x, np.ndarray):
        return _a_json(x.tolist(), donde)
    if isinstance(x, dict):
        return {str(k): _a_json(v, f"{donde}.{k}") for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_a_json(v, f"{donde}[{i}]") for i, v in enumerate(x)]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        if not math.isfinite(float(x)):
            raise ValueError(f"«{donde}» no es finito: no se guarda como null, porque volvería distinto.")
        return float(x)
    return x


def serializar(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, allow_nan=False) + "\n"


def guardar(ruta: str, mallas: dict, piezas: list[dict]) -> dict:
    """Escribe el documento y lo devuelve tal como quedó escrito. `mallas`: {nombre: malla(...)}."""
    ruta = os.path.abspath(os.path.expanduser(ruta))
    carpeta = os.path.dirname(ruta)
    entradas = {}
    for nombre, m in mallas.items():
        rel = os.path.relpath(m["ruta"], carpeta)
        if rel.startswith("..") or os.path.isabs(rel):
            raise ValueError(
                f"«{nombre}» está fuera de la carpeta del documento ({m['ruta']}). El caso va en la carpeta del caso, "
                f"al lado de sus mallas: así se lleva entero y la ruta no arrastra la carpeta del paciente.")
        entradas[nombre] = {**m, "ruta": rel.replace(os.sep, "/")}
    vistas = set()
    for p in piezas:
        if p["fdi"] in vistas:
            raise ValueError(f"la pieza {p['fdi']} está dos veces en el caso.")
        vistas.add(p["fdi"])
        if p["margen"]["malla"] not in entradas:
            raise ValueError(f"el margen de la {p['fdi']} está sobre «{p['margen']['malla']}», que no es una entrada.")
    doc = _a_json({
        "esquema": ESQUEMA, "version": VERSION, "unidades": "mm",
        "guardado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "procedencia": procedencia("caso"),
        "mallas": entradas,
        "piezas": sorted(piezas, key=lambda p: p["fdi"]),
    }, "caso")
    texto = serializar(doc)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(tmp, ruta)          # no queda un documento a medio escribir si algo se corta
    return doc


def abrir(ruta: str) -> dict:
    """Lee el documento y verifica cada malla contra su hash.

    No lanza por una malla cambiada: devuelve `aprueba: False` y dice cuál y cómo (`igual` · `cambio` · `falta`). Sí
    se niega con un esquema que no es éste o una versión más nueva: leerlo a medias sería inventar los campos que no
    conoce.
    """
    ruta = os.path.abspath(os.path.expanduser(ruta))
    doc = json.load(open(ruta, encoding="utf-8"))
    if doc.get("esquema") != ESQUEMA:
        raise ValueError(f"{os.path.basename(ruta)} no es un documento de caso de DentalCore CAD.")
    if int(doc.get("version", 0)) > VERSION:
        raise ValueError(f"el caso es de la versión {doc['version']} del esquema y este Motor lee hasta la "
                         f"{VERSION}: lo escribió un CAD más nuevo.")
    carpeta = os.path.dirname(ruta)
    estado, avisos = {}, []
    for nombre, m in doc["mallas"].items():
        absoluta = os.path.join(carpeta, m["ruta"])
        if not os.path.exists(absoluta):
            estado[nombre] = {"estado": "falta", "ruta": absoluta}
            avisos.append(f"falta «{nombre}» ({m['ruta']}): el caso no se puede reproducir sin ella.")
            continue
        igual = sha256_archivo(absoluta) == m["sha256"]
        estado[nombre] = {"estado": "igual" if igual else "cambio", "ruta": absoluta}
        if not igual:
            avisos.append(
                f"«{nombre}» ({m['ruta']}) CAMBIÓ desde que se guardó el caso (otro sha256). El margen y el marco "
                f"describen la malla que había: usarlos sobre ésta es medir otra cosa.")
    yo = procedencia("caso")["version"]
    if doc.get("procedencia", {}).get("version") != yo:
        avisos.append("el caso se guardó con otra versión de caso.py: recalcular un marco puede no dar idéntico.")
    return {"documento": doc, "aprueba": all(e["estado"] == "igual" for e in estado.values()),
            "avisos": avisos, "mallas": estado}
