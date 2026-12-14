"""El puente adhesivo (Maryland): el póntico del encerado pegado por un ala a la cara lingual (o palatina) del vecino,
sin tallarlo o casi.

· **La superficie de adhesión**: desde un clic sobre la cara lingual del vecino, las caras del escaneo conectadas a ese
  punto que quedan dentro del radio declarado y que no se doblan más de `ANGULO_ALA_GRADOS` respecto de la cara del clic.
  El ángulo frena el ala en el borde incisal y en las caras proximales, donde la superficie gira.
· **El ala**: la cáscara entre el cemento y el cemento + el espesor declarado, por el lado de afuera de esa superficie;
  el borde, perpendicular a la superficie (los vóxeles cuyo punto más cercano es el borde de la superficie no entran).
· **El conector**: una sección barrida del ala al póntico por un eje que rodea el ángulo del diente a la mitad de la
  sección + cemento de él (por palatino del punto de contacto): la recta pasaría por adentro del diente. La sección es
  circular del área declarada, o elíptica de alto × ancho (como la dan los fabricantes): el alto en sentido
  ocluso-gingival (perpendicular al eje y a la cara del ala), el ancho en vestíbulo-lingual.
· **Dos alas** (dos retenedores): con un clic sobre cada vecino, cada uno con su ala y su conector al mismo póntico.
· Todo se recorta contra el diente vecino + el cemento: nada se mete en el diente.

Lo medido: el área de adhesión, el espesor del ala, el cemento real (lo más cerca que queda del diente), la sección más
chica del conector entre el ala y el póntico, y si la pieza es una sola y cerrada.

Valores con fuente (sin fuente no se arma): espesor del ala, cemento y radio, del fabricante del material o la
literatura; área del conector, ídem.
"""
from __future__ import annotations

from dataclasses import dataclass

import os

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
    """La sección del conector: un área (círculo) o alto × ancho (elipse de esos ejes, área π·alto·ancho/4)."""
    area_mm2: float | None
    fuente: str
    alto_mm: float | None = None
    ancho_mm: float | None = None

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("la sección del conector va con su fuente (fabricante del material, literatura).")
        if self.alto_mm is not None or self.ancho_mm is not None:
            for nombre, v in (("alto", self.alto_mm), ("ancho", self.ancho_mm)):
                if v is None or not np.isfinite(v):
                    raise ValueError("el conector por alto × ancho necesita las dos medidas.")
                if not (1.0 <= v <= 7.0):
                    raise ValueError(f"{nombre} del conector de {v} mm: fuera de rango (1 a 7 mm).")
            self.area_mm2 = float(np.pi * self.alto_mm * self.ancho_mm / 4)
        if self.area_mm2 is None or not (2.0 <= self.area_mm2 <= 40.0):
            raise ValueError(f"área del conector de {self.area_mm2} mm²: fuera de rango (2 a 40 mm²).")

    def semiejes(self):
        """(medio alto, medio ancho): iguales para el círculo."""
        if self.alto_mm is not None:
            return self.alto_mm / 2, self.ancho_mm / 2
        r = float(np.sqrt(self.area_mm2 / np.pi))
        return r, r


#: Con el contorno dibujado a mano, qué cara todavía es del ala: hasta 100° contra la normal del clic (las paredes de
#: una caja o un surco tallados son verticales, ~90°); lo que mira para atrás (la cara vestibular, ~180°) no. Es de la
#: herramienta (separar caras de enfrente de las de atrás), no una cota clínica.
CONTORNO_ANGULO_MAX_GRADOS = 100.0


def superficie_ala(V, F, clic, radio_mm, angulo_grados=ANGULO_ALA_GRADOS, incluir_tallado=True, contorno=None):
    """Las caras de la superficie de adhesión: conectadas a la del clic, dentro del radio y sin girar más del ángulo.
    Con `incluir_tallado`, además, lo que el odontólogo talló ADENTRO del contorno del ala (un surco, una caja, un apoyo
    en el cíngulo): sus paredes giran más que el ángulo y quedaban afuera, y el ala dejaba un agujero ahí. Se suma todo
    pedazo de superficie que queda encerrado por el ala (sus caras no tocan otra cosa que el ala, ni un borde abierto del
    escaneo, no salen del radio y quedan hundidos debajo del ala que los rodea): el ala copia lo tallado, como un retenedor copia la preparación. Lo tallado que sale
    al borde del contorno no queda encerrado y no se suma: para eso, `contorno`.
    `contorno` (n × 3, n ≥ 3, cerrado): el borde del ala DIBUJADO A MANO sobre el diente. Entonces el ala es lo conectado
    al clic que, mirado por la normal del clic, cae adentro del contorno (sin el radio ni el ángulo: las paredes de lo
    tallado entran aunque lleguen al borde), salvo lo que mira para atrás (`CONTORNO_ANGULO_MAX_GRADOS`).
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
    if contorno is not None:
        from matplotlib.path import Path
        K = np.asarray(contorno, float)
        if K.ndim != 2 or K.shape[1] != 3 or len(K) < 3:
            raise ValueError("el contorno del ala va con tres puntos o más sobre el diente.")
        u = np.cross(n0, [1.0, 0, 0] if abs(n0[0]) < 0.9 else [0, 1.0, 0])
        u /= np.linalg.norm(u)
        w = np.cross(n0, u)
        plano = lambda X: np.c_[(X - c) @ u, (X - c) @ w]
        camino = Path(plano(K))
        if not camino.contains_point(plano(c[None])[0]):
            raise ValueError("el clic del ala cae fuera del contorno dibujado: va adentro.")
        radio_mm = float(np.linalg.norm(K - c, axis=1).max()) + 0.5       # lo encerrado no pasa de ahí
        ok = camino.contains_points(plano(cen)) & (d <= radio_mm) & (
            m.face_normals @ n0 >= np.cos(np.radians(CONTORNO_ANGULO_MAX_GRADOS)))
    else:
        ok = (d <= radio_mm) & (m.face_normals @ n0 >= np.cos(np.radians(angulo_grados)))
    adj = m.face_adjacency
    adj = adj[ok[adj[:, 0]] & ok[adj[:, 1]]]
    n = len(F)
    g = coo_matrix((np.ones(len(adj)), (adj[:, 0], adj[:, 1])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    semilla = int(np.argmin(np.where(ok, d, np.inf)))
    dentro = ok & (lab == lab[semilla])
    if incluir_tallado:
        # los pedazos del resto (lo que no es ala) que quedan encerrados por el ala
        resto = ~dentro
        adj_t = m.face_adjacency
        ar = adj_t[resto[adj_t[:, 0]] & resto[adj_t[:, 1]]]
        _, lr = connected_components(coo_matrix((np.ones(len(ar)), (ar[:, 0], ar[:, 1])), shape=(n, n)), directed=False)
        # un pedazo no está encerrado si llega más allá del radio o toca un borde abierto del escaneo
        abiertos = np.zeros(n, bool)
        aristas_borde = trimesh.grouping.group_rows(m.edges_sorted, require_count=1)
        abiertos[m.edges_face[aristas_borde]] = True
        afuera = np.zeros(lr.max() + 1, bool)
        np.logical_or.at(afuera, lr[resto], (d[resto] > radio_mm) | abiertos[resto])
        # y tiene que tocar el ala (si no, es otra parte del escaneo)
        toca = np.zeros(lr.max() + 1, bool)
        for x, y in ((0, 1), (1, 0)):
            e = adj_t[resto[adj_t[:, x]] & dentro[adj_t[:, y]]]
            toca[lr[e[:, x]]] = True
        # y tiene que estar HUNDIDO: lo tallado queda por debajo del ala que lo rodea (el plano de su anillo, con la
        # normal hacia afuera); un islote de la rugosidad del escaneo o una lomita junto al borde incisal no lo está
        cand = np.unique(lr[resto & ~afuera[lr] & toca[lr]])
        for c_ in cand:
            isla = resto & (lr == c_)
            e = adj_t[(isla[adj_t[:, 0]] & dentro[adj_t[:, 1]]) | (isla[adj_t[:, 1]] & dentro[adj_t[:, 0]])]
            anillo = np.unique(np.where(isla[e[:, 0]], e[:, 1], e[:, 0]))
            pa = cen[anillo]
            if len(pa) < 3:
                continue
            o = pa.mean(0)
            nn = np.linalg.svd(pa - o, full_matrices=False)[2][-1]
            nn = nn if nn @ n0 >= 0 else -nn
            if float(((cen[isla] - o) @ nn).mean()) < 0:
                dentro |= isla
    caras = np.nonzero(dentro)[0]
    if len(caras) < 20:
        raise ValueError("la superficie del ala sale casi vacía: el clic tiene que caer sobre la cara lingual del vecino.")
    return caras, n0


def _marco_seccion(tg, n_ala):
    """Por cada tangente del eje, la dirección del alto (perpendicular a la tangente y a la cara del ala: ocluso-gingival)
    y la del ancho."""
    u = np.cross(tg, n_ala)
    malo = np.linalg.norm(u, axis=1) < 1e-6                    # tangente paralela a la cara: cualquier perpendicular
    if malo.any():
        u[malo] = np.cross(tg[malo], np.array([1.0, 0.0, 0.0]) if abs(n_ala[0]) < 0.9 else np.array([0.0, 1.0, 0.0]))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    w = np.cross(tg, u)
    return u, w


def _tangentes(P):
    tg = np.gradient(P, axis=0)
    return tg / np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-12)


def eje_conector(pW, pP, va, na, despeje, paso=0.05, arbol=None, elipse=None):
    """El eje del conector, de pW (sobre el ala) a pP (sobre el póntico), a `despeje` (radio + cemento) del diente.

    La recta no sirve: sobre un cuerpo convexo el segmento entre dos puntos de su superficie pasa por adentro, así que una
    barra recta del ala palatina al póntico atraviesa el ángulo del diente y el recorte se la come entera (pasó en el
    primer caso real). Se empuja cada punto del eje hacia afuera por la normal de la superficie más cercana hasta el
    despeje, y se suaviza; la punta del póntico no se mueve. Con `elipse` = (medio alto, medio ancho, normal del ala,
    cemento), el despeje de cada punto es lo que la elipse se extiende hacia la superficie (√((a·n·u)² + (b·n·w)²)) más el
    cemento, en vez del número fijo. Devuelve los puntos del eje (N×3)."""
    from scipy.spatial import cKDTree

    arbol = arbol or cKDTree(va)
    n = max(8, int(np.linalg.norm(pP - pW) / (paso * 4)))
    t = np.linspace(0, 1, n)[:, None]
    P = pW * (1 - t) + pP * t
    for it in range(60):
        _, j = arbol.query(P)
        if elipse is not None:
            sa, sw, n_ala, cem = elipse
            u, w = _marco_seccion(_tangentes(P), n_ala)
            nn = na[j]
            despeje = np.hypot(sa * np.einsum("ij,ij->i", nn, u), sw * np.einsum("ij,ij->i", nn, w)) + cem
        falta = despeje - np.einsum("ij,ij->i", P - va[j], na[j])
        mover = falta > paso / 5
        mover[-1] = False
        if not mover.any():
            break
        P[mover] += na[j[mover]] * falta[mover, None]
        if it < 40:
            P[1:-1] = 0.5 * P[1:-1] + 0.25 * (P[:-2] + P[2:])
    return P


def disenar(V, F, clic, pontico, ala: Ala, conector: Conector, paso=0.05, oclusal=None, contornos=None):
    """`clic`: un punto sobre la cara lingual del vecino, o una lista de dos (uno por vecino: dos alas). `oclusal`: la
    dirección oclusal (la del encerado); con ella el ala se mira de frente en horizontal (sin ella, por su normal).
    `contornos`: uno por clic (o None), el borde del ala dibujado a mano (ver `superficie_ala`)."""
    import trimesh
    from scipy import ndimage
    from scipy.spatial import cKDTree

    from solido_corona import Solido, a_malla, avisos_de_cierre, rasterizar, sin_restos

    ala.verificar()
    conector.verificar()
    V = np.asarray(V, float)
    F = np.asarray(F)
    clics = np.asarray(clic, float)
    clics = clics[None] if clics.ndim == 1 else clics
    if clics.ndim != 2 or clics.shape[1] != 3 or not 1 <= len(clics) <= 2:
        raise ValueError("el ala va con un clic sobre la cara lingual del vecino, o dos (uno por vecino).")
    if len(clics) == 2 and np.linalg.norm(clics[0] - clics[1]) < 2 * ala.radio_mm:
        raise ValueError("los dos clics caen sobre el mismo diente: el segundo va en el otro vecino del póntico.")
    arco = trimesh.Trimesh(V, F, process=False)
    sa, sw = conector.semiejes()
    smax = max(sa, sw)

    Vp, Fp = (np.asarray(x, float) for x in pontico)
    Fp = Fp.astype(int)
    pm = trimesh.Trimesh(Vp, Fp, process=False)
    if not pm.is_watertight:
        raise ValueError("el póntico no es una pieza cerrada.")
    # (vecino más cercano sobre una muestra densa del póntico: `closest_point` de trimesh pedía 3 GB acá)
    mp = np.vstack([Vp, trimesh.sample.sample_surface(pm, 4 * int(min(400_000, pm.area / paso ** 2)), seed=0)[0]])
    arbol_p = cKDTree(mp)

    contornos = [None] * len(clics) if contornos is None else list(contornos)
    if len(contornos) != len(clics):
        raise ValueError("va un contorno por ala (o ninguno).")
    alas = []
    for c, k_ in zip(clics, contornos):
        caras, n0 = superficie_ala(V, F, c, ala.radio_mm, contorno=k_)
        parche = arco.submesh([caras], append=True)
        area = float(parche.area)
        # muestras densas de la superficie, con su normal y si están junto al borde
        pts, fi = trimesh.sample.sample_surface(parche, 4 * int(max(2000, area / (paso * 0.6) ** 2)), seed=0)
        pts = np.vstack([pts, parche.vertices])
        nor = np.vstack([parche.face_normals[fi], parche.vertex_normals])
        bordes = parche.edges[trimesh.grouping.group_rows(parche.edges_sorted, require_count=1)]
        t = np.linspace(0, 1, 12)[:, None, None]
        pb = (parche.vertices[bordes[:, 0]] * (1 - t) + parche.vertices[bordes[:, 1]] * t).reshape(-1, 3)
        junto = cKDTree(pb).query(pts)[0] < paso * 1.5
        # el conector: del punto del ala más cerca del póntico al punto del póntico más cerca de ése
        medio_ala = pts[~junto] + nor[~junto] * (ala.cemento_mm + ala.espesor_mm / 2)
        dp, kp = arbol_p.query(medio_ala)
        k = int(np.argmin(dp))
        alas.append({"caras": caras, "n0": n0, "area": area, "pts": pts, "nor": nor, "junto": junto,
                     "arbol": cKDTree(pts), "pW": medio_ala[k], "pP": mp[kp[k]]})
    if len(alas) == 2 and np.intersect1d(alas[0]["caras"], alas[1]["caras"]).size:
        raise ValueError("las dos alas se pisan: el segundo clic va en el otro vecino del póntico.")

    # la superficie de la arcada alrededor (muestra densa con su normal): para rodear el diente con el conector y para
    # recortar contra él. Contra la SUPERFICIE, no contra los vértices: entre vértices separados 0,25 mm un vóxel pegado
    # al diente parecía estar al cemento
    todos = np.vstack([a["pts"] for a in alas])
    a0, b0 = np.minimum(todos.min(0), Vp.min(0)) - 3, np.maximum(todos.max(0), Vp.max(0)) + 3
    zona = np.all((arco.triangles_center >= a0) & (arco.triangles_center <= b0), axis=1)
    sub = arco.submesh([np.nonzero(zona)[0]], append=True)
    va, fa = trimesh.sample.sample_surface(sub, 4 * int(min(1_500_000, sub.area / (paso * 0.7) ** 2)), seed=1)
    va, na = np.vstack([va, sub.vertices]), np.vstack([sub.face_normals[fa], sub.vertex_normals])
    arbol_arco = cKDTree(va)
    for a in alas:
        a["eje"] = eje_conector(a["pW"], a["pP"], va, na, smax + ala.cemento_mm, paso, arbol_arco,
                                elipse=(sa, sw, a["n0"], ala.cemento_mm))
        a["largo"] = float(np.linalg.norm(np.diff(a["eje"], axis=0), axis=1).sum())
        a["u"], a["w"] = _marco_seccion(_tangentes(a["eje"]), a["n0"])

    ejes = np.vstack([a["eje"] for a in alas])
    banda = ala.cemento_mm + ala.espesor_mm
    lo = np.min([todos.min(0) - banda, Vp.min(0), ejes.min(0)], axis=0) - smax - 4 * paso
    hi = np.max([todos.max(0) + banda, Vp.max(0), ejes.max(0)], axis=0) + smax + 4 * paso
    lo = np.floor(lo / paso) * paso
    dims = tuple(np.ceil((hi - lo) / paso).astype(int) + 1)

    def caja(a, b):
        """Los índices y centros de los vóxeles de la sub-caja [a, b] (no se arma la grilla entera en coordenadas)."""
        i0 = np.clip(np.floor((a - lo) / paso).astype(int), 0, np.array(dims) - 1)
        i1 = np.clip(np.ceil((b - lo) / paso).astype(int), 0, np.array(dims) - 1)
        ix = np.stack(np.meshgrid(*[np.arange(i0[k], i1[k] + 1) for k in range(3)], indexing="ij"), -1).reshape(-1, 3)
        return ix, lo + ix * paso

    g = np.zeros(dims, bool)
    g_ala = np.zeros(dims, bool)
    dist_ala = np.full(dims, np.nan, np.float32)
    for n_ala, a in enumerate(alas):
        # el ala: el lado seguro de cada cara con la cuantización del vóxel (la de adentro nunca más cerca del diente que
        # el cemento: centros desde cemento + medio vóxel; la de afuera nunca más adentro que cemento + espesor)
        pts, nor = a["pts"], a["nor"]
        ixa, Ca = caja(pts.min(0) - banda - 2 * paso, pts.max(0) + banda + 2 * paso)
        d, j = a["arbol"].query(Ca, distance_upper_bound=banda + 2 * paso)
        hay = np.isfinite(d)
        lado = np.zeros(len(Ca))
        lado[hay] = np.einsum("ij,ij->i", Ca[hay] - pts[j[hay]], nor[j[hay]])
        en_ala = hay & (lado > 0) & (d >= ala.cemento_mm + paso / 2) & (d <= ala.cemento_mm + ala.espesor_mm + paso / 2)
        en_ala[hay] &= ~a["junto"][j[hay]]
        g_ala[tuple(ixa[en_ala].T)] = True
        dist_ala[tuple(ixa[en_ala].T)] = d[en_ala]
        a["vox_ala"] = ixa[en_ala]
        # el conector: la sección barrida por el eje (las puntas se meten en el ala y en el póntico)
        eje = a["eje"]
        for i in range(len(eje) - 1):
            p0, p1 = eje[i], eje[i + 1]
            ixs, Cs = caja(np.minimum(p0, p1) - smax, np.maximum(p0, p1) + smax)
            ab = p1 - p0
            tt = np.clip(((Cs - p0) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            e = Cs - p0 - tt[:, None] * ab
            u = a["u"][i] * (1 - tt[:, None]) + a["u"][i + 1] * tt[:, None]
            w = a["w"][i] * (1 - tt[:, None]) + a["w"][i + 1] * tt[:, None]
            dentro = (np.einsum("ij,ij->i", e, u) / sa) ** 2 + (np.einsum("ij,ij->i", e, w) / sw) ** 2 <= 1.0
            g[tuple(ixs[dentro].T)] = True
    g |= g_ala
    # el póntico
    gp = np.zeros(dims, bool)
    rasterizar(Vp, Fp, lo, paso, salida=gp, dims=dims)
    gp = ndimage.binary_fill_holes(gp)
    g |= gp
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

    # lo medido, por ala
    avisos = []
    nombres = ["el ala"] if len(alas) == 1 else ["la primera ala", "la segunda ala"]
    por_ala = []
    for nombre, a in zip(nombres, alas):
        vox = a["vox_ala"]
        quedan = g[tuple(vox.T)] if len(vox) else np.zeros(0, bool)
        dd = dist_ala[tuple(vox[quedan].T)] if quedan.any() else np.zeros(0)
        espesor_med = float(dd.max() - dd.min() + paso) if dd.size else 0.0
        cemento_real = float(dd.min() - paso / 2) if dd.size else 0.0   # la superficie, medio vóxel antes del centro
        # la sección del conector: cortes perpendiculares al eje en su tramo del medio (25 % a 75 % del largo), contando
        # los vóxeles de la pieza final dentro de la sección (y su alto y ancho, a lo largo de u y w)
        eje, largo = a["eje"], a["largo"]
        acum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(eje, axis=0), axis=1))])
        cortes, altos, anchos = [], [], []
        for f in np.linspace(0.25, 0.75, 9):
            i = int(np.clip(np.searchsorted(acum, f * largo), 1, len(eje) - 2))
            c0, tg = eje[i], eje[i + 1] - eje[i - 1]
            tg /= np.linalg.norm(tg)
            u, w = a["u"][i], a["w"][i]
            ixs, Cs = caja(c0 - smax - paso, c0 + smax + paso)
            e = Cs - c0
            eu, ew = e @ u, e @ w
            en = (g[tuple(ixs.T)] & (np.abs(e @ tg) <= paso / 2)
                  & ((eu / (sa + paso / 4)) ** 2 + (ew / (sw + paso / 4)) ** 2 <= 1.0))
            cortes.append(float(en.sum()) * paso ** 2)
            if en.any():
                altos.append(float(eu[en].max() - eu[en].min()) + paso)
                anchos.append(float(ew[en].max() - ew[en].min()) + paso)
        seccion_min = min(cortes) if largo > 2 * paso else None
        if seccion_min is not None and seccion_min < conector.area_mm2 * 0.9:
            avisos.append(f"el conector de {nombre} queda en {seccion_min:.1f} mm² en su parte más angosta, menos que los "
                          f"{conector.area_mm2:.1f} mm² pedidos: el diente o el cemento le comen sección.")
        por_ala.append({"area_adhesion_mm2": round(a["area"], 1), "espesor_ala_mm": round(espesor_med, 3),
                        "cemento_minimo_mm": round(cemento_real, 3),
                        "conector_seccion_min_mm2": None if seccion_min is None else round(seccion_min, 2),
                        "conector_alto_mm": round(float(np.median(altos)), 2) if altos else None,
                        "conector_ancho_mm": round(float(np.median(anchos)), 2) if anchos else None,
                        "conector_largo_mm": round(a["largo"], 2)})
    if sueltos_mm3 > SUELTOS_AVISO_MM3:
        avisos.append(f"quedaron {sueltos_mm3:.1f} mm³ sueltos y se descartaron: el ala y el póntico tienen que unirse "
                      f"por el conector. Revisar el clic.")
    sol = Solido(grilla=g, origen=lo, paso=paso)
    Vm, Fm = a_malla(sol)
    mm = trimesh.Trimesh(Vm, Fm, process=True)
    mm = sin_restos(mm, paso)
    # el ala que se ve desde vestibular (el criterio de diseño: el ala no se tiene que ver de frente). Donde la cara de
    # adentro llega al borde sin girar 55° (la punta del canino, una cara palatina inclinada) el espesor sobresale: se ve
    # y entra en la mordida; junto al póntico, se ve por la tronera. Mirando desde vestibular (la normal del ala
    # dada vuelta; horizontal si se conoce la oclusal, como la mira el odontólogo), un vóxel del ala está escondido si
    # el rayo hacia el que mira cruza el diente o el póntico; lo que no, se ve. Se mide el área que se ve, proyectada.
    # (Probado y descartado: comparar con lo más oclusal del diente alrededor —en una bola la arista en pendiente de la
    # cúspide daba la mitad; en franjas de frente se mezclaban el hueco y el diente de al lado—)
    from distancia import columnas
    # contra la arcada ENTERA: con el pedazo de alrededor de las alas (la caja ± 3 mm) faltaban triángulos en el borde de
    # la caja y el rayo se escapaba por ahí (el 23 de un caso «se veía» 0,4 mm² con la extensión en 2)
    Vz = np.vstack([np.asarray(arco.vertices), Vp])
    Fz = np.vstack([np.asarray(arco.faces), Fp + len(arco.vertices)])
    for nombre, x, a in zip(nombres, por_ala, alas):
        mira = -np.asarray(a["n0"], float)
        if oclusal is not None:
            zo = np.asarray(oclusal, float) / np.linalg.norm(oclusal)
            mira = mira - (mira @ zo) * zo
        mira /= np.linalg.norm(mira)
        e1 = np.cross(mira, [1.0, 0, 0] if abs(mira[0]) < 0.9 else [0, 1.0, 0])
        e1 /= np.linalg.norm(e1)
        Rm = np.vstack([e1, np.cross(mira, e1), mira])          # local: x, y en la vista; z hacia el que mira
        vox = a["vox_ala"]
        vox = vox[g[tuple(vox.T)]] if len(vox) else vox
        if not len(vox):
            x["se_ve_de_frente_mm2"] = 0.0
            continue
        # la unión con el conector no cuenta: ahí el conector se ve igual por la tronera (es el diseño, no el ala)
        Pv = lo + vox * paso
        vox = vox[cKDTree(a["eje"]).query(Pv)[0] > smax + ala.espesor_mm + ala.cemento_mm]
        if not len(vox):
            x["se_ve_de_frente_mm2"] = 0.0
            continue
        L = (lo + vox * paso) @ Rm.T
        ip, zc = columnas(Vz, Fz, Rm, L[:, :2])
        tapado = np.zeros(len(L), bool)
        tapado[ip[zc > L[ip, 2] + paso]] = True
        # la imagen de lo que se ve, en celdas de un vóxel; sin las tiras de una o dos celdas (el ala vista por la rendija
        # entre el póntico y el diente: eso no es pasar el borde) con una apertura de 3 × 3
        cel = np.round(L[~tapado, :2] / paso).astype(np.int64)   # round: mirando a lo largo de la grilla los centros
        # caen justo en el borde de la celda y floor los reparte salteados (la apertura después los borraba)
        n_cel = 0
        if len(cel):
            cel -= cel.min(0) - 2
            img = np.zeros(cel.max(0) + 3, bool)
            img[cel[:, 0], cel[:, 1]] = True
            n_cel = int(ndimage.binary_opening(img, np.ones((3, 3), bool)).sum())
        se_ve = float(n_cel) * paso ** 2
        x["se_ve_de_frente_mm2"] = round(se_ve, 2)
        if n_cel > 20:                                        # 20 celdas de un vóxel: la cuantización
            avisos.append(f"{nombre} se ve desde vestibular: {se_ve:.1f} mm² quedan a la vista, por encima del borde (el "
                          f"espesor lo pasa y entra en la mordida) o por la tronera junto al póntico. Marcá el clic más lejos "
                          f"del borde y del póntico, o achicá la extensión.")
    secciones = [x["conector_seccion_min_mm2"] for x in por_ala if x["conector_seccion_min_mm2"] is not None]
    medidas = {
        "area_adhesion_mm2": round(sum(a["area"] for a in alas), 1),
        "espesor_ala_mm": min(x["espesor_ala_mm"] for x in por_ala),
        "cemento_minimo_mm": min(x["cemento_minimo_mm"] for x in por_ala),
        "conector_seccion_min_mm2": min(secciones) if secciones else None,
        "conector_pedido_mm2": round(conector.area_mm2, 2),
        "conector_pedido_alto_ancho_mm": None if conector.alto_mm is None else [conector.alto_mm, conector.ancho_mm],
        "conector_largo_mm": max(x["conector_largo_mm"] for x in por_ala),
        "se_ve_de_frente_mm2": round(sum(x["se_ve_de_frente_mm2"] for x in por_ala), 2),
        "alas": por_ala,
        "volumen_mm3": round(float(g.sum()) * paso ** 3, 1), "sueltos_descartados_mm3": round(sueltos_mm3, 4), "cerrada": bool(mm.is_watertight),
        "piezas": int(len(mm.split(only_watertight=False))),
        "fuentes": {"ala": ala.fuente, "conector": conector.fuente},
        "angulo_ala_grados": ANGULO_ALA_GRADOS,
    }
    avisos += avisos_de_cierre(mm)
    return {"aprueba": not avisos and mm.is_watertight, "avisos": avisos, "V": np.asarray(mm.vertices),
            "F": np.asarray(mm.faces), "caras_ala": np.concatenate([a["caras"] for a in alas]), "medidas": medidas}
