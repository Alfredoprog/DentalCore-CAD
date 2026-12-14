"""LA CORONA REDUCIDA Y LA COFIA: la estructura que después se recubre con cerámica estratificada.

Una corona anatómica se fresa entera en un material. Para estratificar (zirconio o metal debajo, cerámica de
recubrimiento encima) se fresa la ESTRUCTURA: la misma corona achicada lo que va a ocupar la cerámica, para que la
capa quede pareja y apoyada en toda la pieza. Es la reducción que los CAD de laboratorio llaman «shrinking» o
«cutback»; la cofia es el caso extremo, cuando no queda nada de la anatomía y la estructura es una cáscara de espesor
parejo sobre el muñón.

CÓMO SE HACE. La corona ajustada (la de «Oclusión») se lleva a vóxeles y se ERODE la reducción pedida con la
transformada de distancia (exacta, no depende de la forma del elemento como una erosión iterada). A lo que queda se le
une el muñón (la parte del escaneo adentro del margen, hasta su techo por el eje), así la pieza siempre cubre la
preparación. El piso de espesor NO se pone acá: lo pone la cáscara de `generar_solido` (Apex), que empuja la cara
externa hasta el espesor mínimo del material sobre el intradós. Con la reducción total (cofia) la pieza es el muñón
mismo, y lo que sale es la cáscara pareja del espesor mínimo.

LA REDUCCIÓN ES DEL FABRICANTE DE LA CERÁMICA DE RECUBRIMIENTO, NO NUESTRA: va con su `fuente`, o no se reduce.
"""
from __future__ import annotations

import numpy as np
from distancia import mas_cercano

from solido_corona import PASO_MM, Solido, a_malla, rasterizar, voxelizar


def _marco(eje):
    oc = np.asarray(eje, float)
    oc = oc / np.linalg.norm(oc)
    x = np.cross(oc, [1.0, 0, 0]) if abs(oc[0]) < 0.9 else np.cross(oc, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    return np.vstack([x, np.cross(oc, x), oc])          # mundo → local (filas); z = el eje


def reducir(corona_V, corona_F, munon_V, munon_F, eje, reduccion_mm: float | None, fuente: str = "",
            paso: float = PASO_MM, piso_mm: float | None = None) -> dict:
    """La estructura: `reduccion_mm` menos que la corona por todos lados, unida al muñón. `reduccion_mm=None` = cofia
    (el muñón más el piso). `munon_*`: las caras del escaneo adentro del margen (`munon.munon`).

    `piso_mm`: el espacio de cemento más el espesor mínimo del material. Todo lo que esté a menos de eso del muñón queda
    (sin pasarse de la anatómica): la estructura nunca baja del mínimo. Hace falta acá y no alcanza con la cáscara: su
    empuje está suavizado y no llega (12/12, 001_16: reducida 1,0 mm, 236 µm de pared en 1365 puntos contra 600
    declarados). La cofia lo exige: sin piso sería el muñón pelado.

    Devuelve `{V, F, medidas}` en las coordenadas de entrada."""
    from scipy import ndimage

    cofia = reduccion_mm is None
    if not cofia:
        if not str(fuente).strip() or "supuest" in str(fuente).lower():
            raise ValueError("la reducción para la cerámica de recubrimiento va con su fuente (el fabricante de la "
                             "cerámica): sin ella no se reduce.")
        if not (0.0 < reduccion_mm < 3.0):
            raise ValueError(f"reducción de {reduccion_mm} mm: fuera de rango (más de 0 y menos de 3 mm).")
        if reduccion_mm < 1.5 * paso:
            raise ValueError(f"la reducción de {reduccion_mm * 1000:.0f} µm no cabe en la grilla de {paso * 1000:.0f} µm.")
    R = _marco(eje)
    c = np.asarray(corona_V, float).mean(0)
    loc = lambda p: (np.asarray(p, float) - c) @ R.T   # noqa: E731
    s = voxelizar(loc(corona_V), corona_F, paso)
    munon_F = np.asarray(munon_F)
    # los vértices que usan las caras del muñón (a veces llega la arcada entera con sólo las caras del muñón)
    mu = loc(np.asarray(munon_V, float)[np.unique(munon_F)])
    G = s.grilla

    # el muñón como sólido: en cada columna (por el eje), lo que está debajo de su superficie, adentro de la corona
    sup = np.zeros(G.shape, bool)
    rasterizar(loc(munon_V), munon_F, s.origen, paso, salida=sup, dims=G.shape)
    kz = np.arange(G.shape[2])
    techo = np.where(sup.any(2), (sup * kz).max(2), -1)
    # y por encima de su borde más bajo (el margen): la corona de biblioteca baja más que el margen y lo de abajo no es
    # muñón (la prueba de la esfera lo agarraba entero: 5,1 mm del centro en vez de 3,6)
    piso_z = np.floor((float(mu[:, 2].min()) - s.origen[2]) / paso)
    munon = (kz[None, None, :] <= techo[:, :, None]) & (kz[None, None, :] >= piso_z) & G
    if not munon.any():
        raise ValueError("el muñón no cae adentro de la corona: revisar el margen y la colocación.")

    if piso_mm is not None and not (0.0 < piso_mm < 3.0):
        raise ValueError(f"piso de {piso_mm} mm (cemento + espesor mínimo): fuera de rango.")
    if cofia and piso_mm is None:
        raise ValueError("la cofia necesita el espacio de cemento y el espesor mínimo del material: sin ellos sería el "
                         "muñón mismo.")
    piso = np.zeros_like(G)
    if piso_mm is not None:
        # a menos del piso del muñón, medido desde su cara (el vóxel de afuera más cercano), sin pasarse de la anatómica
        # (y como el muñón, nada por debajo del margen: el piso crecía para abajo desde su borde)
        piso = ((ndimage.distance_transform_edt(~munon, sampling=(paso,) * 3) - paso / 2 <= piso_mm) & G
                & (kz[None, None, :] >= piso_z))
    if cofia:
        g = munon | piso
    else:
        # la distancia de cada vóxel al primero de afuera, de centro a centro: la superficie está medio vóxel antes
        # (sin restarlo, la esfera reducida 1,0 mm salía 0,048 mm más grande)
        adentro = ndimage.distance_transform_edt(G, sampling=(paso,) * 3) - paso / 2
        g = (adentro > reduccion_mm) | munon | piso
    etq, n = ndimage.label(g)
    if n > 1:
        g = etq == (np.argmax(np.bincount(etq.ravel())[1:]) + 1)
    v, f = a_malla(Solido(grilla=g, origen=s.origen, paso=paso))

    # lo medido: cuánto se separa la cara de afuera de la anatómica, lejos del cuello (por encima del techo del muñón
    # menos 1 mm, donde la estructura no puede ser el muñón mismo)
    import trimesh
    est = trimesh.Trimesh(v, f, process=False)
    A = loc(corona_V)
    zt = float(mu[:, 2].max())
    arriba = A[A[:, 2] > zt - 1.0]
    d = mas_cercano(est, arriba[:: max(1, len(arriba) // 3000)])[1] if len(arriba) else np.zeros(0)
    medidas = {"tipo": "cofia" if cofia else "reducida", "reduccion_pedida_mm": None if cofia else float(reduccion_mm),
               "fuente": "" if cofia else str(fuente), "piso_mm": piso_mm,
               "volumen_anatomica_mm3": round(float(G.sum()) * paso ** 3, 2),
               "volumen_estructura_mm3": round(float(g.sum()) * paso ** 3, 2),
               "paso_mm": paso}
    if len(d):
        medidas["separacion_de_la_anatomica_mm"] = {"mediana": round(float(np.median(d)), 3),
                                                    "p5": round(float(np.percentile(d, 5)), 3),
                                                    "p95": round(float(np.percentile(d, 95)), 3)}
    return {"V": v @ R + c, "F": f, "medidas": medidas}
