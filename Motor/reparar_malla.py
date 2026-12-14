"""REPARAR LA MALLA QUE LLEGA: contar el borde, agrupar los lazos y tapar los agujeros.

Un escaneo intraoral **viene con agujeros** —zonas que el escáner no alcanzó— y hasta que se
tapen no se puede hacer casi nada con él: no divide el espacio en adentro y afuera, así que no
se rellena, no se le pone base y no se le corta un troquel.

═══ DE DÓNDE SALE ESTE ARCHIVO ═══

De `ml/exportar_ios.py` de `dentalcore-dx`, que además hace ingesta de escaneos, registro
contra el CBCT y exportación a NRRD — nada de eso le sirve al CAD. `modelo_imprimible`
importaba ese módulo entero **para usar una función**, y con él se arrastraba media tomografía.

Acá viene sólo la reparación, que es geometría de mallas y no tiene nada de IOS.

═══ Y NO ES UNA COPIA QUE SE DEJA ENVEJECER ═══

Las dos versiones pueden evolucionar distinto y está bien: DX repara escaneos para segmentar,
el CAD para imprimir. Lo que **no** puede divergir es el criterio del lazo mayor —ver
`tapar_agujeros`—, porque es una afirmación sobre qué midió el escáner, no sobre qué queremos
hacer con eso.
"""
from __future__ import annotations

import numpy as np


def _aristas_borde(caras):
    """Cuántas aristas pertenecen a UNA sola cara: son el borde libre de la superficie.

    Se cuenta con numpy y no con `Trimesh.outline()`, que arma el grafo de contornos y sobre
    una malla de escáner ―cientos de miles de caras― tarda más que todo el resto del paso junto.
    Acá sólo hace falta el número, no los contornos.
    """
    e = np.sort(np.vstack([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]]), axis=1)
    _, cuenta = np.unique(e, axis=0, return_counts=True)
    return int((cuenta == 1).sum())


def _lazos_de_borde(caras, n_vert):
    """Agrupa las aristas de borde en lazos cerrados. Devuelve lista de listas de vértices."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    e = np.sort(np.vstack([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]]), axis=1)
    u, cuenta = np.unique(e, axis=0, return_counts=True)
    borde = u[cuenta == 1]
    if not len(borde):
        return []
    g = coo_matrix((np.ones(len(borde)), (borde[:, 0], borde[:, 1])), shape=(n_vert, n_vert))
    _, etiqueta = connected_components(g + g.T, directed=False)

    vecinos = {}
    for a, b in borde:
        vecinos.setdefault(int(a), []).append(int(b))
        vecinos.setdefault(int(b), []).append(int(a))

    lazos = []
    for comp in np.unique(etiqueta[np.unique(borde)]):
        vs = [int(v) for v in np.where(etiqueta == comp)[0] if v in vecinos]
        if len(vs) < 3:
            continue
        # Recorrer el ciclo: desde un vértice cualquiera, ir al vecino no visitado.
        orden, visto, actual = [vs[0]], {vs[0]}, vs[0]
        while True:
            sig = next((w for w in vecinos[actual] if w not in visto), None)
            if sig is None:
                break
            orden.append(sig)
            visto.add(sig)
            actual = sig
        lazos.append(orden)
    return lazos


def _orejas(V, F, lazo):
    """Triangula un lazo de borde cortando orejas: siempre la de MENOR ángulo interior del lado del agujero.

    Para los agujeros GRANDES (ver `tapar_agujeros(grandes=True)`). Un abanico desde el centroide sirve en un agujero
    redondo y chico; en una tira larga y curva ―la del 013 superior: 547 vértices, 85 mm de perímetro sobre los bordes
    incisales― el centroide cae afuera y el abanico tiende tela sobre lo que sí se escaneó. Tampoco alcanza cortar la
    oreja de arista nueva más corta: del lado cóncavo de la curva esa arista cruza por fuera del agujero (medido en la
    ranura en arco de `pruebas/modelo_imprimible.py`: 48,2 mm² de parche para 43,9 de agujero).

    El ángulo se mide en el plano tangente (normal = la de las caras que tocan cada vértice) y del lado del agujero,
    que es el contrario al de la cara vecina: en una malla con las caras orientadas, la arista de borde va en el
    sentido de su cara, y la cara queda a la izquierda."""
    idx = [int(x) for x in lazo]
    n_v = len(V)
    # sólo las caras que tocan el lazo: las aristas y las normales que importan son las de ellas (con todas, cada agujero
    # recorría la malla entera: 326 agujeros de un maxilar de 300 000 caras tardaban 166 s)
    en_lazo = np.zeros(n_v, bool)
    en_lazo[idx] = True
    toca = en_lazo[F].any(1)
    Ft = F[toca]
    # El lado del agujero: ¿el lazo recorre sus aristas en el sentido de las caras vecinas?
    cod = lambda a, b: np.asarray(a, np.int64) * n_v + np.asarray(b, np.int64)
    dirigidas = np.r_[cod(Ft[:, 0], Ft[:, 1]), cod(Ft[:, 1], Ft[:, 2]), cod(Ft[:, 2], Ft[:, 0])]
    sig = np.roll(idx, -1)
    mismo = np.isin(cod(idx, sig), dirigidas).sum()
    contra = np.isin(cod(sig, idx), dirigidas).sum()
    agujero_a_la_derecha = mismo >= contra
    # Normal de cada vértice del lazo: suma de las normales (con área) de sus caras
    Nf = np.cross(V[Ft[:, 1]] - V[Ft[:, 0]], V[Ft[:, 2]] - V[Ft[:, 0]])
    Nv = np.zeros((n_v, 3))
    for k in range(3):
        np.add.at(Nv, Ft[:, k], Nf)
    Nv /= np.maximum(np.linalg.norm(Nv, axis=1, keepdims=True), 1e-12)
    # un vértice del lazo sin caras (los de una curva dibujada en `editar_malla.puente`) toma la normal media del lazo
    sueltos = [v for v in set(idx) if not np.any(Nv[v])]
    if sueltos:
        media = Nv[idx].sum(0)
        Nv[sueltos] = media / max(np.linalg.norm(media), 1e-12)

    def angulo(p, v, q):
        d1, d2, n = V[v] - V[p], V[q] - V[v], Nv[v]
        giro = np.arctan2(n @ np.cross(d1, d2), d1 @ d2)  # positivo = dobla a la izquierda
        return np.pi + giro if agujero_a_la_derecha else np.pi - giro

    caras = []
    ang = [angulo(idx[k - 1], idx[k], idx[(k + 1) % len(idx)]) for k in range(len(idx))]
    while len(idx) > 3:
        n = len(idx)
        k = int(np.argmin(ang))
        p, v, q = idx[k - 1], idx[k], idx[(k + 1) % n]
        caras.append([p, v, q] if agujero_a_la_derecha else [q, v, p])
        del idx[k], ang[k]
        n -= 1
        for kk in ((k - 1) % n, k % n):
            ang[kk] = angulo(idx[kk - 1], idx[kk], idx[(kk + 1) % n])
    caras.append(idx if agujero_a_la_derecha else idx[::-1])
    return caras


def tapar_agujeros(malla, max_aristas=200, grandes=False):
    """Cierra los agujeros INTERNOS con un abanico desde su centroide.

    POR QUÉ NO ALCANZA `trimesh.repair.fill_holes`: sólo cierra agujeros de tres o cuatro
    aristas. Los de un escaneo intraoral son más grandes ―medidos en el caso 105: lazos de 9 a
    23 aristas, tres en la arcada superior y veintiséis en la inferior― y los deja como están,
    sin avisar. Se comprueba mirando el conteo de aristas de borde antes y después: no cambiaba.

    EL LAZO MÁS GRANDE NO SE TOCA. Es el borde del escaneo ―3.094 aristas en la superior contra
    9 del agujero más grande―, o sea hasta dónde llegó el escáner. Cerrarlo inventaría una
    superficie que nadie midió, y encima taparía la cara por donde la férula tiene que calzar.
    Cerrar ESE borde, cuando haga falta, es trabajo de la generación de la guía, que extruye y
    ahueca con un espesor conocido.

    `max_aristas` es la red de seguridad: un lazo más grande que eso no es un agujero de
    escaneo, es una zona que el escáner no vio, y taparla con un abanico plano sería inventar
    anatomía.

    `grandes=True` los tapa igual (por orejas, `_orejas`), y sólo porque el técnico lo pidió: es superficie inventada,
    y vuelve agujero por agujero en `agujeros_grandes` (vértices, perímetro, área del parche, arista más larga, centro y
    los puntos y los triángulos del parche) para que la respuesta lo diga y el troquel se niegue a cortar sobre eso. Nunca por defecto.
    """
    import trimesh

    V = np.asarray(malla.vertices, float)
    F = np.asarray(malla.faces)
    antes = _lazos_de_borde(F, len(V))
    if not antes:
        return malla, {"caras_antes": len(F), "caras_despues": len(F),
                       "agujeros_tapados": 0, "aristas_borde_antes": 0,
                       "aristas_borde_despues": 0, "estanca": bool(malla.is_watertight)}

    mayor = max(range(len(antes)), key=lambda i: len(antes[i]))
    nuevas, nuevos_v, tapados, grandes_info = [], [], 0, []
    for i, lazo in enumerate(antes):
        if i == mayor:
            continue
        if len(lazo) > max_aristas:
            if grandes:
                parche = np.array(_orejas(V, F, lazo), int)
                A, B, C = V[parche[:, 0]], V[parche[:, 1]], V[parche[:, 2]]
                Q = V[lazo]
                grandes_info.append({
                    "vertices": len(lazo),
                    "perimetro_mm": round(float(np.linalg.norm(Q - np.roll(Q, -1, 0), axis=1).sum()), 2),
                    "area_mm2": round(float(0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1).sum()), 2),
                    "arista_max_mm": round(float(np.linalg.norm(A - C, axis=1).max()), 2),
                    "centro": np.round(Q.mean(0), 2).tolist(),
                    "puntos": ((A + B + C) / 3).tolist(),
                    "triangulos": np.stack([A, B, C], axis=1).tolist()})
                nuevas.extend(parche.tolist())
            continue
        c = V[lazo].mean(0)
        idx = len(V) + len(nuevos_v)
        nuevos_v.append(c)
        for k in range(len(lazo)):
            nuevas.append([lazo[k], lazo[(k + 1) % len(lazo)], idx])
        tapados += 1

    if nuevos_v:
        V = np.vstack([V, np.array(nuevos_v)])
    if nuevas:
        F = np.vstack([F, np.array(nuevas, int)])
    m = trimesh.Trimesh(vertices=V, faces=F, process=False)
    trimesh.repair.fix_normals(m)
    despues = _lazos_de_borde(np.asarray(m.faces), len(m.vertices))
    return m, {
        "caras_antes": int(len(malla.faces)),
        "caras_despues": int(len(m.faces)),
        "agujeros_tapados": tapados,
        "agujeros_grandes": grandes_info,
        "lazos_antes": len(antes),
        "lazos_despues": len(despues),
        "aristas_borde_antes": int(sum(len(x) for x in antes)),
        "aristas_borde_despues": int(sum(len(x) for x in despues)),
        "borde_escaneo_aristas": len(antes[mayor]),
        "estanca": bool(m.is_watertight),
    }
