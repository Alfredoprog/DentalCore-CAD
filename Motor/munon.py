"""EL MUÑÓN Y SU CONICIDAD CONTRA UN EJE.

El muñón se separa del escaneo **cortándolo por el margen**: es la parte de la malla que encierra la curva, y los vecinos
y la encía quedan del otro lado (así lo arman los CAD de laboratorio: el margen corta el escaneo, el muñón no se
segmenta aparte). Medirlo con un radio alrededor del margen no sirve: en la arcada real la ventana se mete en los vecinos
y en la encía (−50° a −74° en el banco, 08/12), y del lado retentivo la pared sale por fuera del radio del margen.

La conicidad se mide como la ve un paralelizador: por punto del margen, hacia afuera, el punto más afuera de cada
altura, y la pendiente del radio contra la altura. Positivo, la pared converge hacia oclusal; negativo, retiene contra
ese eje. Con 10° de convergencia total cada pared converge 5° (Goodacre CJ, Campagni WV, Aquilino SA. J Prosthet Dent
2001;85:363-76): un pilar de puente desviado más que eso del eje común deja una pared retentiva.
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

# Las alturas que se miden: desde 0,5 mm sobre el margen hasta 1 mm debajo de lo más alto del muñón. El chaflán y las
# pendientes oclusales que quedan adentro sólo SUMAN convergencia (el radio baja al subir): no pueden inventar una
# retención, y ensanchar la franja baja el ruido en muñones cortos. Medido en el banco (08/12): con 1,0 / 1,5 mm el 16 de
# 012 (3,3 mm sobre el margen) dejaba 0,8 mm para medir y daba −0,0° en un muñón tallado a ≥ 5° por pared; con 0,5 / 1,0
# todos los pilares de 012 y 013 dan ≥ 4,7°, y los conos de valor conocido no cambian.
DESDE_MARGEN_MM = 0.5
HASTA_TOPE_MM = 1.0
SECTORES = 36
SALTO_MAX = 2.0


def _marco(eje, centro):
    oc = np.asarray(eje, float)
    oc = oc / np.linalg.norm(oc)
    x = np.cross(oc, [1.0, 0, 0]) if abs(oc[0]) < 0.9 else np.cross(oc, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    R = np.vstack([x, np.cross(oc, x), oc])
    return lambda p: (np.asarray(p, float) - centro) @ R.T


def _adentro(P2: np.ndarray, M2: np.ndarray) -> np.ndarray:
    """Puntos 2D adentro del polígono `M2` (cerrado), por paridad de cruces: el margen visto por el eje no siempre rodea
    su propio centro (cóncavo en un canino visto de costado: 013, pilar 13), y un radio desde el centro ahí miente."""
    a, b = M2, np.roll(M2, -1, axis=0)
    x, y = P2[:, :1], P2[:, 1:2]
    cruza = ((a[:, 1] > y) != (b[:, 1] > y)) & (x < a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / np.where(b[:, 1] == a[:, 1], 1e-12, b[:, 1] - a[:, 1]))
    return cruza.sum(1) % 2 == 1


def _al_borde_mm(P2: np.ndarray, M2: np.ndarray) -> np.ndarray:
    """Distancia 2D de cada punto a la polilínea cerrada."""
    a, ab = M2[None], (np.roll(M2, -1, axis=0) - M2)[None]
    d = np.empty(len(P2))
    for i in range(0, len(P2), 4000):
        q = P2[i:i + 4000, None]
        t = np.clip(((q - a) * ab).sum(2) / np.maximum((ab * ab).sum(2), 1e-12), 0, 1)
        d[i:i + 4000] = np.linalg.norm(q - (a + t[..., None] * ab), axis=2).min(1)
    return d


#: Cuánto más que la holgura puede rodear el camino entre dos puntos seguidos del margen (un surco que la curva salta).
#: De construcción, no clínico: lo que rodea se dice en `saltos`.
RODEO_MM = 5.0
#: Cuántos puntos seguidos de la curva se pueden saltear cuando caen en otra superficie (un vecino a décimas de mm).
#: De construcción: con la curva cada 0,2–0,4 mm son ~1 mm de margen, y lo salteado se dice en `salteados`.
SALTEO_MAX = 3


def munon(V: np.ndarray, F: np.ndarray, margen: np.ndarray, eje) -> dict:
    """Las caras del muñón: la región de la malla del lado de adentro de la curva del margen. La curva se lleva a un lazo
    cerrado de VÉRTICES de la malla (el camino más corto por aristas entre cada punto y el siguiente) y se sacan las caras
    que tocan el lazo: un lazo cerrado separa los dos lados siempre, sea cual sea el tamaño de las caras. (Una franja por
    distancia a la curva no: en el 14 de 012, con el margen que traza Apex, la franja medía 0,12 mm y la curva cruzaba
    caras cuyo centro quedaba a 0,12–0,17 mm; la región se escapaba 53 mm.) Se toma la componente que contiene lo más
    alto (por el eje) adentro del margen. Si sale de la curva más de lo que una pared puede, el corte no cerró: se niega."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    M = np.asarray(margen, float)
    m = trimesh.Trimesh(V, F, process=False)
    # un STL leído sin soldar trae cada triángulo con sus propios vértices: ahí ningún camino cruza de una cara a otra y
    # el aviso sería «cruza un agujero», que manda a buscar un agujero que no existe
    if len(F) > 100 and len(np.unique(F)) >= 2.5 * len(F):
        return {"ok": False, "motivo": "la malla no está soldada (cada triángulo con sus propios vértices): soldarla "
                                       "antes de cortar el muñón."}
    _, iv = m.nearest.vertex(M)
    iv = iv[np.r_[True, iv[1:] != iv[:-1]]]
    if len(iv) > 1 and iv[0] == iv[-1]:
        iv = iv[:-1]
    if len(iv) < 3:
        return {"ok": False, "motivo": "el margen tiene menos de tres puntos distintos sobre la malla."}
    # el grafo de aristas cerca de la curva (lo que el camino puede recorrer)
    seg = np.linalg.norm(np.roll(M, -1, axis=0) - M, axis=1)
    holgura = 3.0 * float(seg.max()) + 1.0
    cerca = np.nonzero(((V >= M.min(0) - holgura) & (V <= M.max(0) + holgura)).all(1))[0]
    local = np.full(len(V), -1)
    local[cerca] = np.arange(len(cerca))
    E = m.edges_unique
    E = E[(local[E] >= 0).all(1)]
    w = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    G = coo_matrix((w, (local[E[:, 0]], local[E[:, 1]])), shape=(len(cerca), len(cerca))).tocsr()
    origen = local[iv]
    # el camino puede rodear hasta RODEO_MM más: una curva trazada a mano (la de Apex en 012_14, 11/12) que viene por el
    # labio de un surco y salta al margen junta dos puntos a 0,41 mm en línea recta y a 3,57 mm por la malla. No es un
    # agujero (la malla es una sola pieza, sin bordes ahí): se rodea y se dice dónde
    dist, pred = dijkstra(G, directed=False, indices=origen, return_predecessors=True, limit=holgura + RODEO_MM)
    # Un punto suelto de la curva puede caer en OTRA superficie a décimas de milímetro: en el 16 de 012 la curva de Apex
    # pasaba por el diente vecino (0,23 mm en línea recta, 23 mm por la malla). Ese punto se saltea —hasta SALTEO_MAX
    # seguidos— y el lazo une el anterior con el siguiente; lo salteado y lo rodeado se dice
    n_p = len(iv)
    llega = lambda a, b: np.isfinite(dist[a, origen[b % n_p]])  # noqa: E731
    inicio = next((k for k in range(n_p) if llega(k, k + 1) and llega(k - 1, k)), None)
    if inicio is None:
        inicio = 0
    lazo, saltos, salteados = [], [], []
    k, recorrido = inicio, 0
    while recorrido < n_p:
        paso_ = next((s_ for s_ in range(1, SALTEO_MAX + 2) if llega(k, k + s_) and recorrido + s_ <= n_p), None)
        if paso_ is None:
            return {"ok": False, "motivo": f"entre dos puntos seguidos del margen no hay camino por la malla de menos de "
                                           f"{holgura + RODEO_MM:.1f} mm: el margen cruza un agujero del escaneo o un surco "
                                           f"hondo. Revisar que el margen esté entero sobre el escaneo y vaya por el borde "
                                           f"del tallado."}
        salteados += [V[iv[(k + s_) % n_p]].round(3).tolist() for s_ in range(1, paso_)]
        destino = origen[(k + paso_) % n_p]
        if dist[k % n_p, destino] > holgura:
            saltos.append({"punto": V[iv[k % n_p]].round(3).tolist(), "por_la_malla_mm": round(float(dist[k % n_p, destino]), 2),
                           "en_linea_recta_mm": round(float(np.linalg.norm(V[iv[k % n_p]] - V[iv[(k + paso_) % n_p]])), 2)})
        q = destino
        while q != origen[k % n_p]:
            lazo.append(q)
            q = pred[k % n_p, q]
        lazo.append(origen[k % n_p])
        k, recorrido = k + paso_, recorrido + paso_
    lazo = cerca[np.unique(lazo)]
    quedan = ~np.isin(F, lazo).any(1)
    cen = V[F].mean(1)
    # componentes de las caras que quedan (adyacencia por arista)
    adj = m.face_adjacency
    ok = quedan[adj[:, 0]] & quedan[adj[:, 1]]
    a, b = adj[ok, 0], adj[ok, 1]
    n = len(F)
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n))
    _, etiqueta = connected_components(g, directed=False)
    # la semilla: la cara más alta por el eje entre las que caen adentro del margen visto desde el eje
    loc = _marco(eje, M.mean(0))
    Cl, Ml = loc(cen), loc(M)
    adentro = quedan.copy()
    adentro[quedan] = _adentro(Cl[quedan, :2], Ml[:, :2])
    if not adentro.any():
        return {"ok": False, "motivo": "no quedan caras adentro del margen: ¿el margen está sobre esta malla?"}
    # el corte cerró si la región no sale de la curva (vista por el eje) más que unos milímetros: lo que sale es la pared
    # que se ensancha hacia el margen (si retiene) o una fuga hacia un vecino o la encía, que se va lejos.
    # De los pedazos que el lazo deja con caras adentro de la curva vista por el eje, el muñón es el que más caras tiene
    # adentro entre los que no salen de ella más de 3 mm (si ninguno, el que menos sale, y se niega abajo). Antes era el
    # de la cara más alta por el eje, y con el eje inclinado 13° (el de Apex para el puente 012) la cúspide del vecino
    # caía adentro y la región salía 50 mm (11/12)
    def fuera_mm(et):
        P2 = Cl[etiqueta == et, :2]
        return float(np.where(_adentro(P2, Ml[:, :2]), 0.0, _al_borde_mm(P2, Ml[:, :2])).max())
    candidatas, n_adentro = np.unique(etiqueta[adentro], return_counts=True)
    medidas = [(fuera_mm(candidatas[o]), int(n_adentro[o]), candidatas[o]) for o in np.argsort(-n_adentro)[:8]]
    cierran = [x for x in medidas if x[0] <= 3.0]
    lejos, _, et_m = max(cierran, key=lambda x: x[1]) if cierran else min(medidas)
    caras = np.nonzero(etiqueta == et_m)[0]
    if lejos > 3.0:
        return {"ok": False, "motivo": f"el margen no cierra el muñón: la región se escapa {lejos:.1f} mm "
                                       f"por fuera de la curva (hacia un vecino o la encía). Revisar que el margen "
                                       f"esté entero sobre el escaneo."}
    return {"ok": True, "caras": caras, "lazo_vertices": int(len(lazo)), "saltos": saltos,
            "salteados": salteados}


def conicidad(V: np.ndarray, F: np.ndarray, caras: np.ndarray, margen: np.ndarray, eje,
              sectores: int = SECTORES) -> dict:
    """La convergencia de cada pared del muñón contra `eje`, en grados (positivo converge, negativo retiene), en
    `sectores` puntos del margen repartidos por largo: cada uno mira hacia afuera por la normal de la curva en planta, y
    su pared son los vértices que lo tienen como punto del margen más cercano en planta. Por cada altura, el punto más afuera de la franja (lo que toca un paralelizador).

    Por punto del margen y no por rumbo desde un polo: con el margen cóncavo (013, pilar 13) un rayo desde cualquier polo
    cruza dos paredes y los sectores juntaban las dos (−41,7° entre vecinos de +6 a +8). La normal del margen es local:
    cada franja ve su propia pared, también en la concavidad. `rumbos`: la dirección hacia afuera de cada franja, en el
    marco de `_marco`."""
    V = np.asarray(V, float)
    M = np.asarray(margen, float)
    loc = _marco(eje, M.mean(0))
    iv = np.unique(np.asarray(F)[caras])
    P, Ml = loc(V[iv]), loc(M)
    # el margen repartido por largo (en planta) y su normal hacia afuera
    seg = np.linalg.norm(np.diff(np.vstack([Ml, Ml[:1]])[:, :2], axis=0), axis=1)
    acum = np.r_[0.0, np.cumsum(seg)]
    perimetro = float(acum[-1])
    cerrada = np.vstack([Ml, Ml[:1]])
    t_k = np.arange(sectores) * perimetro / sectores
    Q = np.c_[[np.interp(t_k, acum, cerrada[:, c]) for c in range(3)]].T
    tang = np.roll(Q, -1, axis=0)[:, :2] - np.roll(Q, 1, axis=0)[:, :2]
    tang /= np.maximum(np.linalg.norm(tang, axis=1), 1e-12)[:, None]
    area2 = float(np.sum(Ml[:, 0] * np.roll(Ml[:, 1], -1) - np.roll(Ml[:, 0], -1) * Ml[:, 1]))
    afuera = np.c_[tang[:, 1], -tang[:, 0]] * (1.0 if area2 > 0 else -1.0)
    # cada vértice es de la franja del punto del margen que tiene más cerca en planta: una franja recta hacia afuera desde
    # la concavidad vuelve a cruzar el otro lóbulo del muñón (013, pilar 13: −50°), el más cercano no
    t_fino = np.arange(0, perimetro, 0.05)
    fino = np.c_[[np.interp(t_fino, acum, cerrada[:, c]) for c in range(2)]].T
    from scipy.spatial import cKDTree
    de_franja = (np.floor((t_fino[cKDTree(fino).query(P[:, :2])[1]] / perimetro * sectores) + 0.5) % sectores).astype(int)
    tope = float(np.percentile(P[:, 2], 99))
    angulos = np.full(sectores, np.nan)
    for k in range(sectores):
        a_ = (P[:, :2] - Q[k, :2]) @ afuera[k]
        h = P[:, 2] - Q[k, 2]
        s = (de_franja == k) & (h > DESDE_MARGEN_MM) & (P[:, 2] < tope - HASTA_TOPE_MM)
        if s.sum() < 20:
            continue
        banda = np.round(h[s] / 0.25)
        zs = np.array([h[s][banda == b].mean() for b in np.unique(banda)])
        rs = np.array([a_[s][banda == b].max() for b in np.unique(banda)])
        # si igual se juntan dos superficies, el radio
        # salta más que lo que cambia cualquier pared tallada, `SALTO_MAX` mm por mm de alto (63°): ahí se corta el
        # perfil y se mide el tramo continuo más largo
        corte = np.nonzero(np.abs(np.diff(rs)) > SALTO_MAX * np.diff(zs))[0] + 1
        tramo = max(np.split(np.arange(len(zs)), corte), key=len)
        if len(tramo) < 4:
            continue
        angulos[k] = float(np.degrees(np.arctan(-np.polyfit(zs[tramo], rs[tramo], 1)[0])))
    v = angulos[np.isfinite(angulos)]
    if not len(v):
        return {"ok": False, "motivo": "el muñón no tiene pared axial medible (menos de 1,5 mm de alto sobre el margen)"}
    return {"ok": True, "sectores": int(len(v)), "min_grados": float(v.min()), "mediana_grados": float(np.median(v)),
            "retentivos": int((v < 0).sum()), "por_sector": [None if not np.isfinite(x) else round(float(x), 2) for x in angulos],
            "alto_medido_mm": round(tope - float(Ml[:, 2].mean()) - HASTA_TOPE_MM - DESDE_MARGEN_MM, 2),
            "rumbos": [round(float(np.arctan2(y, x)), 4) for x, y in afuera]}


def eje_comun(pilares, eje0, cono_grados: float = 20.0) -> dict:
    """EL EJE DE INSERCIÓN DE UN PUENTE, DESDE SUS MUÑONES: el que deja menos área retentiva sumando las caras de todos
    los muñones (`preparacion_virtual.eje_de_menor_retencion`, la misma búsqueda con la que se eligió la vía de cada
    preparación virtual), en un cono de `cono_grados` alrededor de `eje0`. `pilares`: [(V, F, margen)], uno por pilar
    (cada uno puede venir de su propia malla). Cada muñón se corta con `munon` por su margen.

    Por qué hace falta: los candidatos que salen de las cáscaras de Apex (la media de sus ejes por corona y su búsqueda
    de voladizos) miran la corona, no el muñón. En los dos puentes virtuales del 015 (11/12) los seis pilares no retienen
    contra el eje con el que se tallaron (paredes de 4,6 a 7,4°) y esos dos candidatos dejaban 2 sectores retentivos.
    No decide: es un candidato más, y `conicidad` lo juzga por pilar como a los otros.
    """
    from preparacion_virtual import eje_de_menor_retencion

    e0 = np.asarray(eje0, float)
    e0 = e0 / np.linalg.norm(e0)
    N, A = [], []
    for k, (V, F, M) in enumerate(pilares):
        r = munon(V, F, M, e0)
        if not r["ok"]:
            return {"ok": False, "motivo": f"pilar {k + 1}: {r['motivo']}"}
        T = np.asarray(V, float)[np.asarray(F)[r["caras"]]]
        c = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        a = 0.5 * np.linalg.norm(c, axis=1)
        N.append(c / np.maximum(2 * a, 1e-12)[:, None])
        A.append(a)
    N, A = np.vstack(N), np.concatenate(A)
    # sin la tolerancia de 0,5 mm² de las coronas clínicas: en un muñón cualquier área que mira hacia apical es una pared
    # que retiene (cono de 5° inclinado 8°: con 0,5 elegía 2°, donde la pared queda en −1° y retiene en 7 sectores)
    e = eje_de_menor_retencion(N, A, e0, cono_grados=cono_grados, tolerancia_mm2=0.0)
    ret = lambda x: float((A * np.clip(-(N @ x), 0, None)).sum())
    return {"ok": True, "eje": e, "giro_grados": float(np.degrees(np.arccos(np.clip(e @ e0, -1, 1)))),
            "retentiva_mm2": ret(e), "retentiva_eje0_mm2": ret(e0)}
