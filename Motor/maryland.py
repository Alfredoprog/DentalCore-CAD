"""El puente adhesivo (Maryland): el póntico del encerado pegado por un ala a la cara lingual (o palatina) del vecino,
sin tallarlo o casi.

· **La superficie de adhesión**: desde un clic sobre la cara lingual del vecino, las caras del escaneo conectadas a ese
  punto que quedan dentro del radio declarado y que no se doblan más de `ANGULO_ALA_GRADOS` respecto de la cara del clic.
  El ángulo frena el ala en el borde incisal y en las caras proximales, donde la superficie gira.
· **El ala**: la cáscara entre el cemento y el cemento + el espesor declarado, por el lado de afuera de esa superficie;
  el borde, perpendicular a la superficie (los vóxeles cuyo punto más cercano es el borde de la superficie no entran).
· **El conector**: una sección circular del área declarada, barrida del ala al póntico por un eje que rodea el ángulo del
  diente a radio + cemento de él (por palatino del punto de contacto): la recta pasaría por adentro del diente.
· Todo se recorta contra el diente vecino + el cemento: nada se mete en el diente.

Lo medido: el área de adhesión, el espesor del ala, el cemento real (lo más cerca que queda del diente), la sección más
chica del conector entre el ala y el póntico, y si la pieza es una sola y cerrada.

Valores con fuente (sin fuente no se arma): espesor del ala, cemento y radio, del fabricante del material o la
literatura; área del conector, ídem.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

#: Lo que el recorte deja suelto y se descarta, por encima de lo cual se avisa. No es un valor clínico: separa el polvo que
#: el recorte levanta sobre la superficie rugosa del escaneo (0,009 mm³ en el primer caso real, el pedazo más grande de
#: 41 vóxeles) de un ala que quedó separada del póntico (15 a 20 mm³).
SUELTOS_AVISO_MM3 = 0.1

#: Cuánto puede girar la superficie del ala respecto de la cara del clic antes de cortarse (borde incisal, proximales).
ANGULO_ALA_GRADOS = 55.0


def _fuente_ok(f):
    f = str(f or "").strip().lower()
    return bool(f) and "supuest" not in f


@dataclass
class Ala:
    radio_mm: float
    espesor_mm: float
    cemento_mm: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("el ala (espesor, cemento, extensión) va con su fuente: el fabricante del material o la "
                             "literatura. Sin ella no se arma.")
        if not (1.5 <= self.radio_mm <= 7.0):
            raise ValueError(f"radio del ala de {self.radio_mm} mm: fuera de rango (1,5 a 7 mm).")
        if not (0.3 <= self.espesor_mm <= 1.5):
            raise ValueError(f"espesor del ala de {self.espesor_mm} mm: fuera de rango (0,3 a 1,5 mm).")
        if not (0.0 <= self.cemento_mm <= 0.15):
            raise ValueError(f"cemento de {self.cemento_mm} mm: fuera de rango (0 a 0,15 mm).")


@dataclass
class Conector:
    area_mm2: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("el área del conector va con su fuente (fabricante del material, literatura).")
        if not (2.0 <= self.area_mm2 <= 40.0):
            raise ValueError(f"área del conector de {self.area_mm2} mm²: fuera de rango (2 a 40 mm²).")


def superficie_ala(V, F, clic, radio_mm, angulo_grados=ANGULO_ALA_GRADOS):
    """Las caras de la superficie de adhesión: conectadas a la del clic, dentro del radio y sin girar más del ángulo.
    Devuelve (índices de caras, normal de referencia)."""
    import trimesh
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    m = trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=False)
    c = np.asarray(clic, float)
    cen = m.triangles_center
    d = np.linalg.norm(cen - c, axis=1)
    cerca = d < 1.0
    if not cerca.any():
        raise ValueError("el clic no cae sobre el escaneo.")
    n0 = (m.face_normals[cerca] * m.area_faces[cerca, None]).sum(0)
    n0 /= np.linalg.norm(n0)
    ok = (d <= radio_mm) & (m.face_normals @ n0 >= np.cos(np.radians(angulo_grados)))
    adj = m.face_adjacency
    adj = adj[ok[adj[:, 0]] & ok[adj[:, 1]]]
    n = len(F)
    g = coo_matrix((np.ones(len(adj)), (adj[:, 0], adj[:, 1])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    semilla = int(np.argmin(np.where(ok, d, np.inf)))
    caras = np.nonzero(ok & (lab == lab[semilla]))[0]
    if len(caras) < 20:
        raise ValueError("la superficie del ala sale casi vacía: el clic tiene que caer sobre la cara lingual del vecino.")
    return caras, n0


def eje_conector(pW, pP, va, na, despeje, paso=0.05, arbol=None):
    """El eje del conector, de pW (sobre el ala) a pP (sobre el póntico), a `despeje` (radio + cemento) del diente.

    La recta no sirve: sobre un cuerpo convexo el segmento entre dos puntos de su superficie pasa por adentro, así que una
    barra recta del ala palatina al póntico atraviesa el ángulo del diente y el recorte se la come entera (pasó en el
    primer caso real). Se empuja cada punto del eje hacia afuera por la normal de la superficie más cercana hasta el
    despeje, y se suaviza; la punta del póntico no se mueve. Devuelve los puntos del eje (N×3)."""
    from scipy.spatial import cKDTree

    arbol = arbol or cKDTree(va)
    n = max(8, int(np.linalg.norm(pP - pW) / (paso * 4)))
    t = np.linspace(0, 1, n)[:, None]
    P = pW * (1 - t) + pP * t
    for it in range(60):
        _, j = arbol.query(P)
        falta = despeje - np.einsum("ij,ij->i", P - va[j], na[j])
        mover = falta > paso / 5
        mover[-1] = False
        if not mover.any():
            break
        P[mover] += na[j[mover]] * falta[mover, None]
        if it < 40:
            P[1:-1] = 0.5 * P[1:-1] + 0.25 * (P[:-2] + P[2:])
    return P


def disenar(V, F, clic, pontico, ala: Ala, conector: Conector, paso=0.05):
    import trimesh
    from scipy import ndimage
    from scipy.spatial import cKDTree

    from solido_corona import Solido, a_malla, rasterizar

    ala.verificar()
    conector.verificar()
    V = np.asarray(V, float)
    F = np.asarray(F)
    caras, n0 = superficie_ala(V, F, clic, ala.radio_mm)
    arco = trimesh.Trimesh(V, F, process=False)
    parche = arco.submesh([caras], append=True)
    area = float(parche.area)
    # muestras densas de la superficie, con su normal y si están junto al borde
    pts, fi = trimesh.sample.sample_surface(parche, 4 * int(max(2000, area / (paso * 0.6) ** 2)), seed=0)
    pts = np.vstack([pts, parche.vertices])
    nor = np.vstack([parche.face_normals[fi], parche.vertex_normals])
    bordes = parche.edges[trimesh.grouping.group_rows(parche.edges_sorted, require_count=1)]
    t = np.linspace(0, 1, 12)[:, None, None]
    pb = (parche.vertices[bordes[:, 0]] * (1 - t) + parche.vertices[bordes[:, 1]] * t).reshape(-1, 3)
    junto_al_borde = cKDTree(pb).query(pts)[0] < paso * 1.5
    arbol = cKDTree(pts)

    Vp, Fp = (np.asarray(x, float) for x in pontico)
    Fp = Fp.astype(int)
    pm = trimesh.Trimesh(Vp, Fp, process=False)
    if not pm.is_watertight:
        raise ValueError("el póntico no es una pieza cerrada.")
    # el conector: del punto del ala más cerca del póntico al punto del póntico más cerca de ése
    r_con = float(np.sqrt(conector.area_mm2 / np.pi))
    afuera = ala.cemento_mm + ala.espesor_mm / 2
    medio_ala = pts[~junto_al_borde] + nor[~junto_al_borde] * afuera
    # (vecino más cercano sobre una muestra densa del póntico: `closest_point` de trimesh pedía 3 GB acá)
    mp = np.vstack([Vp, trimesh.sample.sample_surface(pm, 4 * int(min(400_000, pm.area / paso ** 2)), seed=0)[0]])
    dp, kp = cKDTree(mp).query(medio_ala)
    k = int(np.argmin(dp))
    pW, pP = medio_ala[k], mp[kp[k]]

    # la superficie de la arcada alrededor (muestra densa con su normal): para rodear el diente con el conector y para
    # recortar contra él. Contra la SUPERFICIE, no contra los vértices: entre vértices separados 0,25 mm un vóxel pegado
    # al diente parecía estar al cemento
    a0, b0 = np.minimum(pts.min(0), Vp.min(0)) - 3, np.maximum(pts.max(0), Vp.max(0)) + 3
    zona = np.all((arco.triangles_center >= a0) & (arco.triangles_center <= b0), axis=1)
    sub = arco.submesh([np.nonzero(zona)[0]], append=True)
    va, fa = trimesh.sample.sample_surface(sub, 4 * int(min(1_500_000, sub.area / (paso * 0.7) ** 2)), seed=1)
    va, na = np.vstack([va, sub.vertices]), np.vstack([sub.face_normals[fa], sub.vertex_normals])
    arbol_arco = cKDTree(va)
    eje = eje_conector(pW, pP, va, na, r_con + ala.cemento_mm, paso, arbol_arco)
    largo = float(np.linalg.norm(np.diff(eje, axis=0), axis=1).sum())

    lo = np.min([pts.min(0) - (ala.cemento_mm + ala.espesor_mm), Vp.min(0), eje.min(0)], axis=0) - r_con - 4 * paso
    hi = np.max([pts.max(0) + (ala.cemento_mm + ala.espesor_mm), Vp.max(0), eje.max(0)], axis=0) + r_con + 4 * paso
    lo = np.floor(lo / paso) * paso
    dims = tuple(np.ceil((hi - lo) / paso).astype(int) + 1)

    def caja(a, b):
        """Los índices y centros de los vóxeles de la sub-caja [a, b] (no se arma la grilla entera en coordenadas)."""
        i0 = np.clip(np.floor((a - lo) / paso).astype(int), 0, np.array(dims) - 1)
        i1 = np.clip(np.ceil((b - lo) / paso).astype(int), 0, np.array(dims) - 1)
        ix = np.stack(np.meshgrid(*[np.arange(i0[k], i1[k] + 1) for k in range(3)], indexing="ij"), -1).reshape(-1, 3)
        return ix, lo + ix * paso

    g = np.zeros(dims, bool)
    # el ala
    banda = ala.cemento_mm + ala.espesor_mm + 2 * paso
    ixa, Ca = caja(pts.min(0) - banda, pts.max(0) + banda)
    d, j = arbol.query(Ca, distance_upper_bound=banda)
    hay = np.isfinite(d)
    lado = np.zeros(len(Ca))
    lado[hay] = np.einsum("ij,ij->i", Ca[hay] - pts[j[hay]], nor[j[hay]])
    # el lado seguro de cada cara con la cuantización del vóxel: la de adentro nunca más cerca del diente que el cemento
    # (centros desde cemento + medio vóxel), la de afuera nunca más adentro que cemento + espesor
    en_ala = hay & (lado > 0) & (d >= ala.cemento_mm + paso / 2) & (d <= ala.cemento_mm + ala.espesor_mm + paso / 2)
    en_ala[hay] &= ~junto_al_borde[j[hay]]
    g_ala = np.zeros(dims, bool)
    g_ala[tuple(ixa[en_ala].T)] = True
    dist_ala = np.full(dims, np.nan, np.float32)
    dist_ala[tuple(ixa[en_ala].T)] = d[en_ala]
    g |= g_ala
    # el póntico
    gp = np.zeros(dims, bool)
    rasterizar(Vp, Fp, lo, paso, salida=gp, dims=dims)
    gp = ndimage.binary_fill_holes(gp)
    g |= gp
    # el conector: la sección barrida por el eje (esferas en las puntas: se meten en el ala y en el póntico)
    for a, b in zip(eje[:-1], eje[1:]):
        ixs, Cs = caja(np.minimum(a, b) - r_con, np.maximum(a, b) + r_con)
        ab = b - a
        tt = np.clip(((Cs - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        dentro = np.linalg.norm(Cs - a - tt[:, None] * ab, axis=1) <= r_con
        g[tuple(ixs[dentro].T)] = True
    # recorte contra el diente + cemento: lo que queda del lado de adentro de la arcada, o a menos del cemento de ella.
    # El póntico no se recorta acá: lo dejó así el encerado
    ixg = np.argwhere(g & ~gp)
    Cg = lo + ixg * paso
    # Cerca de la superficie, contra la muestra fina con una cota chica (ahí importa el cemento); lejos, sólo el lado
    # (adentro o afuera), contra una muestra 25 veces más rala: un punto lejos de una nube densa y casi plana hace que el
    # árbol recorra miles de hojas (la barra en el aire tardaba minutos)
    cota = ala.cemento_mm + 3 * paso
    da, ja = arbol_arco.query(Cg, distance_upper_bound=cota)
    cerca = np.isfinite(da)
    adentro = np.zeros(len(Cg), bool)
    adentro[cerca] = (np.einsum("ij,ij->i", Cg[cerca] - va[ja[cerca]], na[ja[cerca]]) < 0) | (da[cerca] < ala.cemento_mm + paso / 2)
    if (~cerca).any():
        vr, nr = va[::25], na[::25]
        _, jr = cKDTree(vr).query(Cg[~cerca])
        adentro[~cerca] = np.einsum("ij,ij->i", Cg[~cerca] - vr[jr], nr[jr]) < 0
    g[tuple(ixg[adentro].T)] = False
    lab, n = ndimage.label(g)
    sueltos_mm3 = 0.0
    if n > 1:
        tam = np.bincount(lab.ravel())[1:]
        g = lab == (1 + int(np.argmax(tam)))
        sueltos_mm3 = float(tam.sum() - tam.max()) * paso ** 3
    # huecos cerrados de un vóxel donde el recorte del conector roza el diente: salían como una segunda cáscara
    g = ndimage.binary_fill_holes(g)

    # lo medido
    avisos = []
    dd = dist_ala[g & g_ala]
    espesor_med = float(dd.max() - dd.min() + paso) if dd.size else 0.0
    cemento_real = float(dd.min() - paso / 2) if dd.size else 0.0   # la superficie, medio vóxel antes del centro
    # la sección del conector: cortes perpendiculares al eje en su tramo del medio (25 % a 75 % del largo), contando los
    # vóxeles de la pieza final dentro del radio
    acum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(eje, axis=0), axis=1))])
    cortes = []
    for f in np.linspace(0.25, 0.75, 9):
        i = int(np.clip(np.searchsorted(acum, f * largo), 1, len(eje) - 2))
        a, tg = eje[i], eje[i + 1] - eje[i - 1]
        tg /= np.linalg.norm(tg)
        ixs, Cs = caja(a - r_con - paso, a + r_con + paso)
        en = g[tuple(ixs.T)] & (np.abs((Cs - a) @ tg) <= paso / 2) & (np.linalg.norm(Cs - a, axis=1) <= r_con + paso / 4)
        cortes.append(float(en.sum()) * paso ** 2)
    seccion_min = min(cortes) if largo > 2 * paso else None
    if seccion_min is not None and seccion_min < conector.area_mm2 * 0.9:
        avisos.append(f"el conector queda en {seccion_min:.1f} mm² en su parte más angosta, menos que los "
                      f"{conector.area_mm2} mm² pedidos: el diente o el cemento le comen sección.")
    if sueltos_mm3 > SUELTOS_AVISO_MM3:
        avisos.append(f"quedaron {sueltos_mm3:.1f} mm³ sueltos y se descartaron: el ala y el póntico tienen que unirse "
                      f"por el conector. Revisar el clic.")
    sol = Solido(grilla=g, origen=lo, paso=paso)
    Vm, Fm = a_malla(sol)
    mm = trimesh.Trimesh(Vm, Fm, process=True)
    medidas = {
        "area_adhesion_mm2": round(area, 1), "espesor_ala_mm": round(espesor_med, 3), "cemento_minimo_mm": round(cemento_real, 3),
        "conector_seccion_min_mm2": None if seccion_min is None else round(seccion_min, 2),
        "conector_pedido_mm2": conector.area_mm2, "conector_largo_mm": round(largo, 2),
        "volumen_mm3": round(float(g.sum()) * paso ** 3, 1), "sueltos_descartados_mm3": round(sueltos_mm3, 4), "cerrada": bool(mm.is_watertight),
        "piezas": int(len(mm.split(only_watertight=False))),
        "fuentes": {"ala": ala.fuente, "conector": conector.fuente},
        "angulo_ala_grados": ANGULO_ALA_GRADOS,
    }
    return {"aprueba": not avisos and mm.is_watertight, "avisos": avisos, "V": np.asarray(mm.vertices),
            "F": np.asarray(mm.faces), "caras_ala": caras, "medidas": medidas}
