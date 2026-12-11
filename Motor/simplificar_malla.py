"""Simplificación de mallas con el error geométrico MEDIDO.

Marching cubes sobre un cráneo entero a 0,25 mm da millones de triángulos. Sin simplificar,
doce estructuras no entran en un navegador. Pero simplificar mueve la superficie, y ahí está
el problema que este módulo trata como central:

    SI SIMPLIFICÁS EL CONDUCTO DENTARIO, LO MOVÉS.

Y la posición del conducto dentario es exactamente de lo que depende una planificación de
implantes. Una simplificación que no mide cuánto movió la superficie no es apta para
planificar cirugía: se ve bien, pesa poco, y miente en milímetros.

Por eso acá no se pide "reducí un 90%". Se pide "reducí todo lo que puedas SIN pasarte de
0,1 mm de error", y la función devuelve el error que realmente consiguió. La tolerancia es
por estructura: el tejido blando puede moverse un milímetro sin consecuencia, el conducto
no.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class Simplificada:
    vertices: np.ndarray
    caras: np.ndarray
    triangulos_original: int
    triangulos: int
    #: Distancia máxima entre la malla simplificada y la original, en mm (Hausdorff de una vía).
    error_max_mm: float
    #: Percentil 95. Un único pico local no descalifica una malla; el p95 dice cómo es en general.
    error_p95_mm: float
    error_medio_mm: float
    #: True si se respetó la tolerancia pedida.
    dentro_de_tolerancia: bool

    @property
    def reduccion(self) -> float:
        return 1 - self.triangulos / max(1, self.triangulos_original)


def _muestrear(vertices: np.ndarray, caras: np.ndarray, n: int, semilla: int = 0) -> np.ndarray:
    """Puntos repartidos sobre la superficie, con probabilidad proporcional al área.

    Se muestrea la SUPERFICIE y no los vértices: después de decimar quedan pocos vértices y
    justo en los lugares donde la malla no cambió, así que medir vértice a vértice subestima
    el error de forma sistemática.
    """
    rng = np.random.default_rng(semilla)
    tri = vertices[caras]
    v0, v1, v2 = tri[:, 0], tri[:, 1], tri[:, 2]
    areas = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)
    total = areas.sum()
    if total <= 0:
        return v0[:n]
    idx = rng.choice(len(caras), size=n, p=areas / total)
    u = rng.random((n, 1))
    w = rng.random((n, 1))
    fuera = (u + w) > 1
    u[fuera] = 1 - u[fuera]
    w[fuera] = 1 - w[fuera]
    a, b, c = v0[idx], v1[idx], v2[idx]
    return a + u * (b - a) + w * (c - a)


def _distancia_a_triangulos(p: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Distancia exacta de cada punto al triángulo correspondiente (regiones baricéntricas).

    Vectorizado sobre (N,3). Es el algoritmo clásico de proyección al plano y recorte contra
    las siete regiones de Voronoi del triángulo: cara, tres aristas y tres vértices.
    """
    ab, ac, ap = b - a, c - a, p - a
    d1 = np.einsum("ij,ij->i", ab, ap)
    d2 = np.einsum("ij,ij->i", ac, ap)
    bp = p - b
    d3 = np.einsum("ij,ij->i", ab, bp)
    d4 = np.einsum("ij,ij->i", ac, bp)
    cp = p - c
    d5 = np.einsum("ij,ij->i", ab, cp)
    d6 = np.einsum("ij,ij->i", ac, cp)

    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4
    denom = va + vb + vc
    seguro = np.where(np.abs(denom) < 1e-20, 1.0, denom)

    # Punto interior de la cara, por defecto.
    v = np.clip(vb / seguro, 0, 1)
    w = np.clip(vc / seguro, 0, 1)
    cerca = a + v[:, None] * ab + w[:, None] * ac

    # Regiones de vértice.
    cerca = np.where(((d1 <= 0) & (d2 <= 0))[:, None], a, cerca)
    cerca = np.where(((d3 >= 0) & (d4 <= d3))[:, None], b, cerca)
    cerca = np.where(((d6 >= 0) & (d5 <= d6))[:, None], c, cerca)

    # Regiones de arista.
    t = np.divide(d1, np.where(d1 - d3 == 0, 1, d1 - d3))
    cerca = np.where(((vc <= 0) & (d1 >= 0) & (d3 <= 0))[:, None], a + np.clip(t, 0, 1)[:, None] * ab, cerca)
    t = np.divide(d2, np.where(d2 - d6 == 0, 1, d2 - d6))
    cerca = np.where(((vb <= 0) & (d2 >= 0) & (d6 <= 0))[:, None], a + np.clip(t, 0, 1)[:, None] * ac, cerca)
    t = np.divide(d4 - d3, np.where((d4 - d3) + (d5 - d6) == 0, 1, (d4 - d3) + (d5 - d6)))
    cerca = np.where(((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0))[:, None],
                     b + np.clip(t, 0, 1)[:, None] * (c - b), cerca)

    return np.linalg.norm(p - cerca, axis=1)


def _una_via(
    origen_v: np.ndarray, origen_f: np.ndarray,
    destino_v: np.ndarray, destino_f: np.ndarray,
    muestras: int, vecinos: int, semilla: int,
) -> np.ndarray:
    """Distancias de puntos muestreados sobre `origen` a la superficie de `destino`."""
    from scipy.spatial import cKDTree

    puntos = _muestrear(origen_v, origen_f, muestras, semilla)
    # Los k baricentros más cercanos alcanzan sólo si ningún otro triángulo puede estar más cerca: uno cuyo baricentro está
    # a más de d + ρ (ρ: lo más lejos que un vértice queda de su baricentro) está a más de d. Con triángulos parejos se
    # cumple; con unos pocos largos no (los de un parche por orejas, 4 mm; los de las zonas ralas de un escaneo, 001_14:
    # 345 con ρ de hasta 2,8 mm sobre 249 mil), y el error salía inflado: 128 µm en una malla que se decodificaba idéntica,
    # 532 µm en 001_14 que mide 2,8 (11/12). Los largos se subdividen SÓLO para medir —la superficie es la misma— y el punto
    # que la cota todavía no cubre se recalcula con todos los de la bola.
    rho_t = lambda t: np.sqrt(((t - t.mean(axis=1, keepdims=True)) ** 2).sum(axis=2).max(axis=1))
    tri = destino_v[destino_f]
    r = rho_t(tri)
    tope = 3.0 * float(np.median(r))
    largos = r > tope
    rho = float(r.max())
    if largos.any():
        import trimesh
        dv, df = trimesh.remesh.subdivide_to_size(destino_v, destino_f[largos], max_edge=1.5 * tope, max_iter=20)
        tri = np.concatenate([tri[~largos], dv[df]])
        rho = max(float(r[~largos].max()) if (~largos).any() else 0.0, float(rho_t(dv[df]).max()))
    arbol = cKDTree(tri.mean(axis=1))
    k = min(vecinos, len(tri))
    dk, idx = arbol.query(puntos, k=k)
    idx = np.asarray(idx).reshape(len(puntos), k)
    dk = np.asarray(dk).reshape(len(puntos), k)[:, -1]
    cand = tri[idx.reshape(-1)]
    rep = np.repeat(puntos, k, axis=0)
    d = _distancia_a_triangulos(rep, cand[:, 0], cand[:, 1], cand[:, 2]).reshape(len(puntos), k).min(axis=1)
    # los que la cota no cubre piden el doble de vecinos, en tanda, hasta que la cubra (o ya estén todos)
    pend = np.nonzero(dk - rho < d)[0]
    kk = k
    while len(pend) and kk < len(tri):
        kk = min(2 * kk, len(tri))
        dk2, idx2 = arbol.query(puntos[pend], k=kk)
        idx2, dk2 = np.asarray(idx2).reshape(len(pend), kk), np.asarray(dk2).reshape(len(pend), kk)[:, -1]
        c = tri[idx2.reshape(-1)]
        d2 = _distancia_a_triangulos(np.repeat(puntos[pend], kk, axis=0), c[:, 0], c[:, 1], c[:, 2])
        d[pend] = np.minimum(d[pend], d2.reshape(len(pend), kk).min(axis=1))
        pend = pend[dk2 - rho < d[pend]]
    return d


def error_contra(
    original_v: np.ndarray, original_f: np.ndarray,
    simple_v: np.ndarray, simple_f: np.ndarray,
    muestras: int = 20000,
    vecinos: int = 24,
) -> tuple[float, float, float]:
    """(máximo, p95, medio) de la distancia punto-a-superficie, en las unidades de la malla.

    Se mide punto contra TRIÁNGULO, no contra vértice: un punto puede caer lejos de todos
    los vértices de la original y sin embargo estar sobre su superficie, y medir contra
    vértices subestimaría el error justo donde importa.

    Implementado con numpy y scipy solamente. La alternativa (`trimesh.proximity`) exige
    `rtree`, una librería nativa: no quiero que una medición de la que depende una decisión
    quirúrgica dependa de una dependencia opcional que puede no estar instalada.

    Se buscan los `vecinos` triángulos de baricentro más cercano y se calcula la distancia
    exacta contra esos. Con mallas de marching cubes —triángulos de tamaño parejo— es
    suficiente; el test lo verifica contra una esfera, cuya distancia se conoce analíticamente.

    SE MIDE EN LAS DOS DIRECCIONES. Medir solo desde la malla simplificada hacia la original
    detecta que la superficie se desplazó, pero NO detecta que algo desapareció: si la
    decimación borró un detalle fino entero, no queda ningún punto de la simplificada ahí
    para delatarlo. La segunda dirección —muestrear la original y medir contra la
    simplificada— es la que encuentra lo que se perdió. En estructuras finas como el conducto
    dentario, que es justo donde la fidelidad importa, esa es la falla que hay que atrapar.
    """
    d1 = _una_via(simple_v, simple_f, original_v, original_f, muestras, vecinos, 0)
    d2 = _una_via(original_v, original_f, simple_v, simple_f, muestras, vecinos, 1)
    d = np.concatenate([d1, d2])
    return float(d.max()), float(np.percentile(d, 95)), float(d.mean())


def simplificar(vertices: np.ndarray, caras: np.ndarray, reduccion: float) -> tuple[np.ndarray, np.ndarray]:
    """Colapso de aristas por métrica cuadrática. `reduccion` 0,9 = quedarse con el 10%."""
    import fast_simplification

    v, f = fast_simplification.simplify(
        np.asarray(vertices, dtype=np.float32),
        np.asarray(caras, dtype=np.int32),
        target_reduction=float(np.clip(reduccion, 0.0, 0.99)),
    )
    return np.asarray(v, dtype=np.float64), np.asarray(f, dtype=np.int64)


def simplificar_hasta_tolerancia(
    vertices: np.ndarray,
    caras: np.ndarray,
    tolerancia_mm: float,
    reduccion_max: float = 0.98,
    pasos: int = 7,
    muestras: int = 8000,
    minimo_triangulos: int = 0,
) -> Simplificada:
    """Simplifica lo MÁXIMO posible sin pasarse de `tolerancia_mm`.

    Búsqueda binaria sobre el factor de reducción. Es la forma correcta de pedirlo: el
    presupuesto no es de triángulos, es de milímetros, y cuántos triángulos hagan falta para
    respetarlo depende de la forma de cada estructura. Un conducto dentario —tubo largo y
    fino— tolera muchísima menos decimación que un maxilar.

    Si ni siquiera la reducción más baja entra en la tolerancia, devuelve la malla ORIGINAL
    con `dentro_de_tolerancia=False`. Nunca devuelve en silencio algo que se pasó.
    """
    vertices = np.asarray(vertices, dtype=np.float64)
    caras = np.asarray(caras, dtype=np.int64)
    n0 = len(caras)

    mejor: Optional[tuple[np.ndarray, np.ndarray, tuple[float, float, float]]] = None
    bajo, alto = 0.0, reduccion_max
    # El piso de densidad acota la reducción máxima: por debajo de `minimo` triángulos no se
    # baja aunque el error lo permita.
    if minimo_triangulos:
        alto = min(alto, max(0.0, 1.0 - minimo_triangulos / max(1, n0)))

    for _ in range(pasos):
        medio = (bajo + alto) / 2
        v, f = simplificar(vertices, caras, medio)
        if len(f) == 0:
            alto = medio
            continue
        err = error_contra(vertices, caras, v, f, muestras)
        if err[0] <= tolerancia_mm:
            mejor = (v, f, err)
            bajo = medio          # entra: se puede simplificar más
        else:
            alto = medio          # se pasó: hay que aflojar

    if mejor is None:
        err = (0.0, 0.0, 0.0)
        return Simplificada(vertices, caras, n0, n0, *err, dentro_de_tolerancia=False)

    v, f, (mx, p95, med) = mejor
    return Simplificada(v, f, n0, len(f), mx, p95, med, dentro_de_tolerancia=True)


#: OBJETIVO VISUAL por estructura, en mm. Es OTRA cosa que la tolerancia clínica de abajo.
#:
#: `TOLERANCIA_MM` es un techo de seguridad: cuánto puede moverse una estructura sin que
#: cambie una decisión clínica. Esto de acá es cuánto error se nota MIRANDO, y casi siempre
#: es más exigente. El hueso tolera 1,00 mm sin que cambie ninguna medición, pero a 1,00 mm
#: se ve facetado, y en un producto que el profesional le muestra al paciente eso importa.
#:
#: No es "cuanto más fino mejor". Se reparte según lo que cada estructura APORTA:
#: el hueso y las piezas son lo que se mira, así que llevan el presupuesto fino; el tejido
#: blando es contexto —nadie mide sobre la piel— y a 0,08 mm son 8,6 millones de triángulos
#: de cara y cuello que no aportan nada y hunden el visor. Medido.
DETALLE_MM = {
    "conducto_dentario": 0.05,
    "canal_incisivo": 0.05,
    "pulpa_superior": 0.05,
    "pulpa_inferior": 0.05,
    "dientes_superiores": 0.06,
    "dientes_inferiores": 0.06,
    "maxilar_superior": 0.08,
    "mandibula": 0.08,
    "craneo": 0.08,
    "seno": 0.15,
    "via_aerea": 0.15,
    "tejido_blando": 1.50,
}

#: PISO DE DENSIDAD, en triángulos por cm² de superficie.
#:
#: `DETALLE_MM` es un TECHO de error y por sí solo no alcanza. Al simplificar hasta ese
#: techo, el algoritmo saca todo lo que puede, y sobre superficies suaves puede sacar
#: muchísimo sin pasarse: quedan triángulos de 0,4 a 0,8 mm de lado, geométricamente
#: correctos y visiblemente facetados.
#:
#: VALOR POR DEFECTO PROPIO, A VALIDAR EN PANTALLA. Las nuestras estaban entre 310 y 1.214
#: triángulos por cm² y se veían facetadas. Por debajo del vóxel del CBCT (0,25 mm) NO hay
#: más información anatómica — hay una teselación más densa y uniforme, y eso es exactamente
#: lo que hace que no se vea una faceta a ningún zoom. El piso de abajo se eligió con ese
#: criterio y es barato en peso; no sale de ninguna fuente externa.
#:
#: Por eso la simplificación tiene ahora dos límites: no pasarse del error Y no bajar de
#: esta densidad.
DENSIDAD_MINIMA = {
    "conducto_dentario": 2000,
    "canal_incisivo": 2000,
    "pulpa_superior": 2000,
    "pulpa_inferior": 2000,
    "dientes_superiores": 2000,
    "dientes_inferiores": 2000,
    "maxilar_superior": 1800,
    "mandibula": 1800,
    "craneo": 1200,
    "seno": 1200,
    "via_aerea": 1200,
    #: El tejido blando es contexto y su superficie es enorme. Exigirle la misma densidad que
    #: al hueso son millones de triángulos de cara y cuello que no aportan nada.
    "tejido_blando": 350,
}


def area_total(vertices: np.ndarray, caras: np.ndarray) -> float:
    """Superficie de la malla, en mm²."""
    tri = np.asarray(vertices)[np.asarray(caras)]
    return float(np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1).sum() / 2)


def triangulos_minimos(vertices: np.ndarray, caras: np.ndarray, densidad_cm2: float) -> int:
    """Cuántos triángulos hacen falta para llegar a esa densidad."""
    return int(round(area_total(vertices, caras) / 100.0 * densidad_cm2))


#: Cuánto puede moverse cada estructura sin que cambie una decisión clínica.
#: No es una preferencia estética: es el presupuesto de error de cada una.
TOLERANCIA_MM = {
    "conducto_dentario": 0.10,   # de esto depende dónde NO poner un implante
    "canal_incisivo": 0.10,
    "pulpa_superior": 0.15,
    "pulpa_inferior": 0.15,
    "dientes_superiores": 0.15,  # si además se usa para diseñar coronas, el margen importa
    "dientes_inferiores": 0.15,
    "maxilar_superior": 0.30,
    "mandibula": 0.30,
    "seno": 0.50,
    "via_aerea": 0.50,
    "craneo": 1.00,
    "tejido_blando": 1.00,       # es contexto visual, no se mide nada sobre él
}
