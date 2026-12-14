"""Cubeta individual: la cubeta de impresión hecha sobre el modelo del paciente.

Es una cáscara sobre la arcada con los socavados bloqueados a lo largo de la vía de salida (`eje`), separada del tejido
por el **espaciador** (el lugar del material de impresión) y con su **espesor** de pared: la misma cáscara de la férula
(`ferula.disenar`, en planta), con un separador de milímetros en vez de décimas. Encima:

- los **topes**: columnas que atraviesan el espaciador y apoyan en el diente (puntas de cúspide, bordes incisales), para
  que la cubeta asiente siempre a la misma distancia;
- el **mango**: una placa con las esquinas redondeadas que sale hacia afuera de la arcada desde el punto elegido, a la
  altura del techo de la cubeta y sin bajar del tejido más el espaciador; con `mango_alto_mm`, en L: en la punta sube un
  brazo a lo largo de la vía de salida, para tomarla por fuera de los labios;
- los **apoyos para los dedos**: discos sobre el techo (en premolares, típicamente) donde se aprieta con los dedos para
  asentar la cubeta pareja; arriba son planos, a `apoyo_alto_mm` por encima del punto más alto del techo debajo;
- las **perforaciones**: agujeros perpendiculares a la superficie (la retención del material), repartidos parejo sobre
  el tejido; sólo donde la pared está a la distancia esperada y el agujero la atraviesa entera;
- las **ventanas** de la cubeta abierta para implantes: un agujero por la vía de salida sobre cada transferente, para
  que su tornillo salga por arriba y se desatornille antes de retirar la impresión.

El borde se dibuja en planta, se propone (la huella del escaneo achicada lo declarado) o sale del FONDO DEL SURCO
marcado sobre el escaneo (`borde_desde_el_surco`): cada punto sube por la pendiente hasta quedar lo declarado más arriba,
que es lo que en el yeso es dibujar la cubeta unos milímetros antes del fondo del surco. Todas las medidas —espaciador, pared, el mínimo del material, el
diámetro del tope, el mango y las perforaciones— son del profesional con su fuente: la literatura no se pone de acuerdo
(de 1 a 5 mm de material según el estudio) y el mínimo de pared es del fabricante de la resina.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from distancia import mas_cercano
import trimesh

import ferula
from esqueletico import _bajo_el_tejido, _fuente, _prisma, ESQUIRLA_MM3

LADOS_CILINDRO = 24


@dataclass
class CotasCubeta:
    espaciador_mm: float          # el lugar del material de impresión, del tejido al intradós
    espesor_mm: float             # la pared
    espesor_minimo_mm: float      # el mínimo del material (fabricante de la resina)
    fuente: str
    tope_mm: float = 0.0          # diámetro de cada tope (0 = sin topes)
    mango_largo_mm: float = 0.0   # 0 = sin mango
    mango_ancho_mm: float = 0.0
    mango_espesor_mm: float = 0.0
    mango_alto_mm: float = 0.0    # el brazo que sube en la punta del mango (0 = placa plana)
    apoyo_mm: float = 0.0         # diámetro de cada apoyo para los dedos (0 = sin apoyos)
    apoyo_alto_mm: float = 0.0    # cuánto sobresale del techo
    perforacion_mm: float = 0.0   # diámetro de cada agujero (0 = sin perforar)
    perforacion_paso_mm: float = 0.0   # de centro a centro
    ventana_mm: float = 0.0       # diámetro de la ventana sobre cada transferente (0 = cubeta cerrada)

    def verificar(self):
        _fuente(self.fuente)
        if not 0.5 <= self.espaciador_mm <= 6.0:
            raise ValueError("el espaciador va de 0,5 a 6 mm")
        if not 0.5 <= self.espesor_minimo_mm <= self.espesor_mm <= 6.0:
            raise ValueError("la pared va de 0,5 a 6 mm, y no menos que el mínimo del material")
        if self.tope_mm and not 1.0 <= self.tope_mm <= 6.0:
            raise ValueError("el tope va de 1 a 6 mm de diámetro")
        if self.mango_largo_mm and not (3 <= self.mango_largo_mm <= 30 and 3 <= self.mango_ancho_mm <= 30
                                        and self.espesor_minimo_mm <= self.mango_espesor_mm <= 8):
            raise ValueError("el mango: largo y ancho de 3 a 30 mm, espesor del mínimo del material a 8 mm")
        if self.mango_alto_mm and not (self.mango_largo_mm and 2 <= self.mango_alto_mm <= 30
                                       and self.mango_largo_mm >= 2 * self.mango_espesor_mm):
            raise ValueError("el brazo del mango sube de 2 a 30 mm, y pide un mango de al menos el doble de largo que "
                             "de espesor")
        if self.apoyo_mm and not (4 <= self.apoyo_mm <= 20 and 1 <= self.apoyo_alto_mm <= 10):
            raise ValueError("los apoyos para los dedos: de 4 a 20 mm de diámetro y de 1 a 10 mm de alto")
        if self.perforacion_mm and not (0.8 <= self.perforacion_mm <= 4 and self.perforacion_mm + 1 <= self.perforacion_paso_mm <= 20):
            raise ValueError("las perforaciones: de 0,8 a 4 mm, separadas al menos 1 mm (paso hasta 20 mm)")
        if self.ventana_mm and not 3.0 <= self.ventana_mm <= 20.0:
            raise ValueError("la ventana va de 3 a 20 mm de diámetro")


class _CotasCascara(ferula.CotasFerula):
    """La cáscara de la férula con el separador de una cubeta (milímetros). Las cotas ya las verificó `CotasCubeta`."""

    def verificar(self) -> None:
        pass


def _solido(Vs, Fs):
    import manifold3d as mf
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(Vs, np.float32), tri_verts=np.asarray(Fs, np.uint32)))


def _alturas(escaneo, R, P_local):
    """La altura (marco local) del tejido más alto en la vertical de cada punto en planta; nan si no hay tejido."""
    from distancia import lo_mas_alto
    z = lo_mas_alto(escaneo.vertices, escaneo.faces, R, np.asarray(P_local)[:, :2], escaneo)
    z[~np.isfinite(z)] = np.nan
    return z


def borde_propuesto(V, F, eje, retiro_mm: float, paso_mm: float = 0.3) -> np.ndarray:
    """La huella del escaneo en planta (perpendicular al eje), achicada `retiro_mm` desde su borde: el contorno de la
    cubeta, en el mundo, apoyado sobre el tejido. El hueco de la lengua de una inferior queda abierto (no es un agujero
    cerrado); los agujeros cerrados del escaneo se rellenan."""
    from scipy import ndimage
    from skimage.measure import find_contours

    if not 0.0 <= retiro_mm <= 10.0:
        raise ValueError("el retiro del borde va de 0 a 10 mm")
    R = ferula.marco(np.asarray(eje, float))
    escaneo = trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=False)
    n = int(np.clip(escaneo.area / (paso_mm / 2) ** 2, 1000, 400000))
    P = np.vstack([escaneo.vertices, trimesh.sample.sample_surface(escaneo, n, seed=0)[0]]) @ R.T
    x0 = P[:, :2].min(0) - 3 * paso_mm
    ij = np.floor((P[:, :2] - x0) / paso_mm).astype(int)
    M = np.zeros(ij.max(0) + 4, bool)
    M[ij[:, 0], ij[:, 1]] = True
    M = ndimage.binary_closing(M, iterations=2, border_value=0)
    M = ndimage.binary_fill_holes(M)
    if retiro_mm > 0:
        M = ndimage.distance_transform_edt(M, sampling=paso_mm) > retiro_mm
    etiquetas, k = ndimage.label(M)
    if k == 0:
        raise ValueError(f"con {retiro_mm} mm de retiro no queda cubeta: la arcada es más angosta que eso")
    M = etiquetas == (np.bincount(etiquetas.ravel())[1:].argmax() + 1)
    C = max(find_contours(np.pad(M, 1).astype(float), 0.5), key=len) - 1
    xy = x0 + (C + 0.5) * paso_mm
    # cada ~1 mm
    largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    t = np.arange(0, largo[-1], 1.0)
    xy = np.c_[np.interp(t, largo, xy[:, 0]), np.interp(t, largo, xy[:, 1])]
    z = _alturas(escaneo, R, np.c_[xy, np.zeros(len(xy))])
    z[np.isnan(z)] = np.nanmin(z) if np.isfinite(z).any() else 0.0
    return np.c_[xy, z] @ R


def borde_desde_el_surco(V, F, eje, surco, corto_mm: float, fuente: str, paso_mm: float = 0.1,
                         hasta_mm: float = 8.0) -> dict:
    """El borde de la cubeta desde el FONDO DEL SURCO marcado sobre el escaneo (`surco`: puntos 3D, en orden): cada
    punto sube por la pendiente del tejido hasta quedar `corto_mm` más arriba a lo largo de la vía de salida, como se
    dibuja en el yeso la línea unos milímetros antes del fondo del surco (para el recortado muscular). Sube por la
    pendiente de lo más alto del escaneo (la cáscara es en planta: lo que mira es lo que ve la vía de salida), con la
    dirección del gradiente medida a 0,3, 1 y 2 mm (la menor que no dé plano: al pie de una pared, la pared), de a
    `paso_mm`, y el último tramo por bisección. Donde no hay pendiente en `hasta_mm` (el paladar, la línea de vibración)
    el punto queda donde se marcó; donde una pared vertical no deja parar a esa altura, queda arriba de la pared. Las dos
    cosas se dicen. Devuelve el borde (puntos sobre el escaneo) y lo medido por punto."""
    from distancia import lo_mas_alto
    _fuente(fuente)
    if not (np.isfinite(corto_mm) and 0.5 <= corto_mm <= 5.0):
        raise ValueError("lo que el borde queda antes del fondo del surco va de 0,5 a 5 mm")
    Sm = np.asarray(surco, float)
    if Sm.ndim != 2 or len(Sm) < 3:
        raise ValueError("el fondo del surco necesita al menos tres puntos")
    V, F = np.asarray(V, float), np.asarray(F)
    R = ferula.marco(np.asarray(eje, float))
    malla = trimesh.Trimesh(V, F, process=False)
    S = Sm @ R.T

    def h(P):
        return lo_mas_alto(V, F, R, np.asarray(P, float), malla)

    meta = S[:, 2] + corto_mm
    pos = S[:, :2].copy()
    hp = h(pos)
    n = len(S)
    estado = np.where(hp >= meta, 1, 0)                  # 0 subiendo, 1 llegó, 2 sin pendiente, 3 sin escaneo
    andado = np.zeros(n)
    for _ in range(int(np.ceil(hasta_mm / paso_mm))):
        act = np.flatnonzero(estado == 0)
        if not len(act):
            break
        g = np.zeros((len(act), 2))
        for d in (0.3, 1.0, 2.0):
            falta = np.linalg.norm(g, axis=1) < 1e-9
            if not falta.any():
                break
            P = pos[act[falta]]
            q = h(np.vstack([P + [d, 0], P - [d, 0], P + [0, d], P - [0, d]]))
            q = np.where(np.isfinite(q), q, -1e9).reshape(4, -1)
            gx, gy = (q[0] - q[1]) / (2 * d), (q[2] - q[3]) / (2 * d)
            gg = np.c_[gx, gy]
            gg[np.linalg.norm(gg, axis=1) < 1e-6] = 0.0
            g[falta] = gg
        plano = np.linalg.norm(g, axis=1) < 1e-9
        estado[act[plano]] = 2
        act, g = act[~plano], g[~plano]
        if not len(act):
            continue
        nueva = pos[act] + paso_mm * g / np.linalg.norm(g, axis=1)[:, None]
        hn = h(nueva)
        sin = ~np.isfinite(hn)
        estado[act[sin]] = 3
        cruza = ~sin & (hn >= meta[act])
        ic = act[cruza]
        a_, b_ = pos[ic].copy(), nueva[cruza].copy()
        for _ in range(12):                              # bisección: el primer punto del tramo a la altura pedida
            m = (a_ + b_) / 2
            arriba = h(m) >= meta[ic]
            b_[arriba], a_[~arriba] = m[arriba], m[~arriba]
        pos[ic] = b_
        estado[ic] = 1
        sigue = act[~sin & ~cruza]
        pos[sigue] = nueva[~sin & ~cruza]
        andado[act[~sin]] += paso_mm
    hf = h(pos)
    hf = np.where(np.isfinite(hf), hf, S[:, 2])
    borde = np.c_[pos, hf] @ R
    subio = hf - S[:, 2]
    corrido = np.linalg.norm(pos - S[:, :2], axis=1)
    avisos = []
    plano = np.flatnonzero(estado == 2)
    if len(plano):
        avisos.append(f"en {len(plano)} punto(s) el tejido no sube a menos de {hasta_mm:g} mm (el paladar, la línea de "
                      f"vibración): el borde queda donde se marcó".replace(".", ","))
    alto = np.flatnonzero((estado == 1) & (subio > corto_mm + 0.1))
    if len(alto):
        avisos.append(f"en {len(alto)} punto(s) una pared vertical no deja parar a {corto_mm:g} mm: el borde queda arriba "
                      f"de la pared, hasta {subio[alto].max():.1f} mm del fondo".replace(".", ","))
    lejos = np.flatnonzero(estado == 0)
    if len(lejos):
        avisos.append(f"en {len(lejos)} punto(s) la pendiente sigue después de {hasta_mm:g} mm sin llegar a la altura: "
                      f"el borde queda ahí; revisar que esos puntos estén en el fondo del surco".replace(".", ","))
    if (estado == 3).any():
        avisos.append(f"en {int((estado == 3).sum())} punto(s) el camino sale del escaneo: el borde queda en su orilla")
    return {"borde": borde, "subio_mm": subio, "corrido_mm": corrido, "estado": estado, "avisos": avisos,
            "procedencia": {"metodo": "fondo del surco + corto por la pendiente (cubeta.borde_desde_el_surco)",
                            "corto_mm": float(corto_mm), "fuente": fuente}}


def _parejo(escaneo, paso_mm):
    """Puntos sobre la superficie a no menos de `paso_mm` entre sí, repartidos parejo: muchos al azar y, en orden, se
    queda cada uno que no tenga uno ya elegido más cerca que el paso."""
    from scipy.spatial import cKDTree
    n = int(np.clip(escaneo.area / paso_mm ** 2 * 12, 500, 60000))
    P = trimesh.sample.sample_surface(escaneo, n, seed=0)[0]
    arbol = cKDTree(P)
    libre = np.ones(len(P), bool)
    elegidos = []
    for i in range(len(P)):
        if libre[i]:
            elegidos.append(i)
            libre[arbol.query_ball_point(P[i], paso_mm)] = False
    return P[elegidos]


def _al_borde(Pxy, Bxy):
    """La distancia en planta de cada punto al contorno cerrado `Bxy`."""
    d = np.full(len(Pxy), np.inf)
    for a_, b_ in zip(Bxy, np.roll(Bxy, -1, 0)):
        v = b_ - a_
        t = np.clip(((Pxy - a_) @ v) / max(v @ v, 1e-12), 0, 1)
        d = np.minimum(d, np.linalg.norm(Pxy - (a_ + t[:, None] * v), axis=1))
    return d


def _circulo_adentro(Bl, centro_xy, radio):
    """Si el círculo de `radio` alrededor de `centro_xy` queda entero adentro del contorno en planta `Bl`."""
    from matplotlib.path import Path
    return bool(Path(np.asarray(Bl)[:, :2]).contains_point(centro_xy)
                and _al_borde(np.asarray(centro_xy, float)[None], np.asarray(Bl)[:, :2])[0] >= radio)


def _cilindro(mf, centro_xy, radio, z0, z1, T):
    c = mf.Manifold.cylinder(z1 - z0, radio, radio, LADOS_CILINDRO)
    return c.translate([float(centro_xy[0]), float(centro_xy[1]), float(z0)]).transform(T)


def disenar(V, F, eje, borde, cotas: CotasCubeta, topes=(), mango=None, ventanas=(), apoyos=(), paso_mm: float = 0.3) -> dict:
    """La cubeta sobre la arcada `V, F` (escaneo abierto) con la vía de salida `eje` (de los dientes hacia la cubeta) y
    el `borde` en planta (puntos, ≥ 3). `topes`: puntos sobre el tejido donde apoya cada tope. `mango`: un punto sobre el
    tejido (adelante, en el borde incisal): de ahí sale la placa hacia afuera de la arcada. `ventanas`: un punto sobre cada
    transferente (cubeta abierta): ahí se abre un agujero de `ventana_mm` por la vía de salida, de lado a lado.
    `apoyos`: un punto sobre el tejido por cada apoyo para los dedos. Devuelve la malla, lo medido y los avisos."""
    import manifold3d as mf

    cotas.verificar()
    R = ferula.marco(np.asarray(eje, float))
    T = np.eye(4)[:3]
    T[:, :3] = R.T                                          # local → mundo
    escaneo = trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=False)
    B = np.asarray(borde, float)
    if len(B) < 3:
        raise ValueError("el borde de la cubeta necesita al menos tres puntos")
    Bl = B @ R.T
    s, w = cotas.espaciador_mm, cotas.espesor_mm

    cf = _CotasCascara(separador_mm=s, retencion_mm=0.0, espesor_oclusal_mm=w, espesor_periferico_mm=w, impronta_mm=0.0,
                       espesor_minimo_mm=cotas.espesor_minimo_mm, fuente=cotas.fuente)
    r = ferula.disenar(V, F, eje, B, cf, paso_mm=paso_mm, solo_en_planta=True)
    if "vertices" not in r:
        raise ValueError("con ese borde no queda cubeta: " + "; ".join(r["avisos"]))
    # el espesor que mide la férula incluye el filo donde la corta el borde: la pared se mide abajo, lejos de él
    # los pedazos que la cáscara deja aparte se descartan: se dice cuántos y de qué tamaño (la férula los cuenta como falla)
    avisos = [a.replace("férula", "cubeta") for a in r["avisos"]
              if not a.startswith("el espesor de la férula baja") and not a.startswith("quedaron")]
    if r["sueltas_area_mm2"]:
        avisos.append(f"la cáscara dejó {len(r['sueltas_area_mm2'])} pedazo(s) aparte, de "
                      f"{', '.join(f'{x:.1f}'.replace('.', ',') for x in r['sueltas_area_mm2'])} mm² de superficie: no son parte "
                      f"de la cubeta y se descartaron (si alguno es grande, el borde cortó la cubeta: revisarlo)")
    cubeta = _solido(r["vertices"], r["caras"]) ^ _prisma(mf, Bl, T)
    medido = {"espaciador": r["separador"], "retencion_entra_mm": r["retencion"]["entra_mm"],
              "descartado_mm2": r["sueltas_area_mm2"]}

    # los topes: del diente al techo, a través del espaciador
    tope_info, tope_solidos = [], []
    if len(topes):
        if not cotas.tope_mm:
            raise ValueError("hay topes marcados pero falta su diámetro")
        rad = cotas.tope_mm / 2
        for P in np.asarray(topes, float):
            p = P @ R.T
            z = _alturas(escaneo, R, p[None])[0]
            if np.isnan(z):
                raise ValueError("un tope cae fuera del escaneo")
            col = _cilindro(mf, p, rad, z - 2.0, z + s + w / 2, T)
            cuad = np.array([[p[0] - rad - 1, p[1] - rad - 1], [p[0] + rad + 1, p[1] - rad - 1],
                             [p[0] + rad + 1, p[1] + rad + 1], [p[0] - rad - 1, p[1] + rad + 1]])
            diente = _bajo_el_tejido(escaneo, R, np.c_[cuad, np.zeros(4)], 0.0, min(paso_mm, 0.1))
            col = col - _solido(*diente) if diente is not None else col
            tope_solidos.append(col)
            mt = col.to_mesh()
            Vt = np.asarray(mt.vert_properties)[:, :3].astype(float)
            d = mas_cercano(escaneo, Vt)[1] if len(Vt) else np.array([np.inf])
            toca_techo = (col ^ cubeta).volume() > 1e-3
            tope_info.append({"apoya_mm": round(float(d.min()), 3), "toca_la_cubeta": bool(toca_techo),
                              "alto_mm": round(float(s), 3)})
            if not toca_techo:
                avisos.append("un tope no llega al techo de la cubeta (el bloqueo la subió ahí): moverlo a una cúspide")
        cubeta = cubeta + mf.Manifold.batch_boolean(tope_solidos, mf.OpType.Add)
    medido["topes"] = tope_info

    # el mango: hacia afuera de la arcada, a la altura del techo, sin bajar del tejido más el espaciador
    mango_info = None
    huella_mango = None
    if mango is not None:
        if not cotas.mango_largo_mm:
            raise ValueError("hay un punto de mango pero faltan sus medidas")
        p = np.asarray(mango, float) @ R.T
        z = _alturas(escaneo, R, p[None])[0]
        if np.isnan(z):
            raise ValueError("el punto del mango cae fuera del escaneo")
        hacia = p[:2] - Bl[:, :2].mean(0)
        hacia /= max(np.linalg.norm(hacia), 1e-9)
        lado = np.array([-hacia[1], hacia[0]])
        a0, a1, h, em = -3.0, cotas.mango_largo_mm, cotas.mango_ancho_mm / 2, cotas.mango_espesor_mm

        def rectangulo(desde, hasta):
            q = np.array([p[:2] + hacia * desde - lado * h, p[:2] + hacia * hasta - lado * h,
                          p[:2] + hacia * hasta + lado * h, p[:2] + hacia * desde + lado * h])
            return q[::-1] if (q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum() < 0 else q

        def redondeado(q, r):
            # las esquinas redondeadas (no lastiman el labio ni la mano): se achica y se vuelve a agrandar con arcos
            return mf.CrossSection([q]).offset(-r, mf.JoinType.Miter).offset(r, mf.JoinType.Round, quality=48)

        Q = rectangulo(a0, a1)
        r_esq = min(2.0, h / 2, em / 2) if cotas.mango_alto_mm else min(2.0, h / 2)
        z_techo = z + s + w
        placa = mf.Manifold.extrude(redondeado(Q, r_esq), em).translate([0.0, 0.0, z_techo - em])
        if cotas.mango_alto_mm:
            # el brazo: en la punta, del espesor del mango, sube a lo largo de la vía de salida
            brazo = mf.Manifold.extrude(redondeado(rectangulo(a1 - em, a1), min(r_esq, em / 2 - 0.05)),
                                        em + cotas.mango_alto_mm).translate([0.0, 0.0, z_techo - em])
            placa = placa + brazo
        placa = placa.transform(T)
        libre = _bajo_el_tejido(escaneo, R, np.c_[Q, np.zeros(4)], s, min(paso_mm, 0.2), redondo=True)
        if libre is not None:
            placa = placa - _solido(*libre)
        cubeta = cubeta + placa
        huella_mango = Q
        mp = placa.to_mesh()
        Vp = np.asarray(mp.vert_properties)[:, :3].astype(float)
        d = mas_cercano(escaneo, Vp)[1]
        Lp = Vp @ R.T
        mango_info = {"largo_mm": cotas.mango_largo_mm, "ancho_mm": cotas.mango_ancho_mm,
                      "espesor_mm": cotas.mango_espesor_mm, "al_tejido_min_mm": round(float(d.min()), 3),
                      # medidos sobre la malla: lo que sube por encima del techo y hasta dónde llega hacia afuera
                      "sube_mm": round(float(Lp[:, 2].max() - z_techo), 3),
                      "sale_mm": round(float(((Lp[:, :2] - p[:2]) @ hacia).max()), 3),
                      "esquinas_mm": round(float(r_esq), 3)}
    medido["mango"] = mango_info

    # los apoyos para los dedos: un disco por punto, plano arriba, a `apoyo_alto_mm` por encima de lo más alto del techo
    # debajo; desde el intradós (no llena el espaciador) y adentro del borde
    apoyo_info, huellas_apoyo = [], []
    if len(apoyos):
        if not cotas.apoyo_mm:
            raise ValueError("hay apoyos para los dedos marcados pero falta su diámetro")
        from distancia import columnas
        ra = cotas.apoyo_mm / 2
        ang = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        mc = cubeta.to_mesh()
        Vc, Fc = np.asarray(mc.vert_properties)[:, :3].astype(float), np.asarray(mc.tri_verts).astype(np.int64)
        for P in np.asarray(apoyos, float).reshape(-1, 3):
            p = P @ R.T
            huella = np.vstack([p[:2]] + [p[:2] + f * ra * np.c_[np.cos(ang), np.sin(ang)] for f in (0.5, 1.0)])
            zt = _alturas(escaneo, R, np.c_[huella, np.zeros(len(huella))])
            if np.isnan(zt[0]):
                raise ValueError("un apoyo para los dedos cae fuera del escaneo")
            # el techo debajo: lo más alto de la cubeta en la huella
            ic, zc = columnas(Vc, Fc, R, huella)
            techo_bajo = float(zc.max()) if len(zc) else float(np.nanmax(zt)) + s + w
            z_arriba = techo_bajo + cotas.apoyo_alto_mm
            disco = _cilindro(mf, p, ra, float(np.nanmin(zt)) + s - 1.0, z_arriba, T)
            cuad = np.array([[p[0] - ra - 1, p[1] - ra - 1], [p[0] + ra + 1, p[1] - ra - 1],
                             [p[0] + ra + 1, p[1] + ra + 1], [p[0] - ra - 1, p[1] + ra + 1]])
            libre = _bajo_el_tejido(escaneo, R, np.c_[cuad, np.zeros(4)], s, min(paso_mm, 0.2), redondo=True)
            if libre is not None:
                disco = disco - _solido(*libre)
            disco = disco ^ _prisma(mf, Bl, T)
            toca = (disco ^ cubeta).volume() > 1e-3
            cubeta = cubeta + disco
            huellas_apoyo.append(p[:2])
            md = disco.to_mesh()
            Vd = np.asarray(md.vert_properties)[:, :3].astype(float)
            da = mas_cercano(escaneo, Vd)[1] if len(Vd) else np.array([np.inf])
            apoyo_info.append({"diametro_mm": cotas.apoyo_mm, "sobre_el_techo_mm": round(z_arriba - techo_bajo, 3),
                               "al_tejido_min_mm": round(float(da.min()), 3), "toca_la_cubeta": bool(toca),
                               "entero": bool(_circulo_adentro(Bl, p[:2], ra))})
            if not toca:
                avisos.append("un apoyo para los dedos no toca la cubeta: moverlo adentro del borde")
            elif not apoyo_info[-1]["entero"]:
                avisos.append("un apoyo para los dedos queda cortado por el borde de la cubeta: correrlo hacia adentro")
    medido["apoyos"] = apoyo_info

    # las ventanas: un cilindro por la vía de salida sobre cada transferente, desde debajo del tejido hasta arriba de todo
    Wl = np.asarray(ventanas, float).reshape(-1, 3) @ R.T
    if len(Wl):
        if not cotas.ventana_mm:
            raise ValueError("hay ventanas marcadas pero falta su diámetro")
        zv = _alturas(escaneo, R, Wl)
        if np.isnan(zv).any():
            raise ValueError("una ventana cae fuera del escaneo")
        rv = cotas.ventana_mm / 2
        if len(topes):
            tl = np.asarray(topes, float) @ R.T
            if (np.linalg.norm(Wl[:, None, :2] - tl[None, :, :2], axis=2) < rv + cotas.tope_mm / 2).any():
                raise ValueError("un tope cae adentro de una ventana: moverlo")
        techo = float((escaneo.vertices @ R.T)[:, 2].max()) + s + w + 5.0
        cubeta = cubeta - mf.Manifold.batch_boolean(
            [_cilindro(mf, p, rv, z - 5.0, techo, T) for p, z in zip(Wl, zv)], mf.OpType.Add)

    # las perforaciones: perpendiculares a la superficie, como se fresan. Cada una sale de un punto del tejido repartido
    # parejo (a `perforacion_paso_mm`), por la normal alisada, y se hace sólo si la cáscara está ahí y la atraviesa
    # entera dentro del largo del agujero (donde el bloqueo la subió, quedaría una muesca); lejos del borde, de los topes
    # y del mango
    perf = {"candidatos": 0, "hechas": 0, "atraviesan": 0}
    agujeros = []
    if cotas.perforacion_mm:
        from matplotlib.path import Path
        from scipy.spatial import cKDTree
        rp = cotas.perforacion_mm / 2
        P = _parejo(escaneo, cotas.perforacion_paso_mm)
        Pl = P @ R.T
        camino = Path(Bl[:, :2])
        al_borde = _al_borde(Pl[:, :2], Bl[:, :2])
        sirve = camino.contains_points(Pl[:, :2]) & (al_borde > rp + 1.0)
        if len(topes):
            tl = np.asarray(topes, float) @ R.T
            sirve &= np.linalg.norm(Pl[:, None, :2] - tl[None, :, :2], axis=2).min(1) > cotas.tope_mm / 2 + rp + 1.0
        if huella_mango is not None:
            sirve &= ~Path(huella_mango).contains_points(Pl[:, :2], radius=-2 * (rp + 1.0))
        if huellas_apoyo:
            sirve &= np.linalg.norm(Pl[:, None, :2] - np.asarray(huellas_apoyo)[None], axis=2).min(1) > cotas.apoyo_mm / 2 + rp + 1.0
        if len(Wl):
            sirve &= np.linalg.norm(Pl[:, None, :2] - Wl[None, :, :2], axis=2).min(1) > cotas.ventana_mm / 2 + rp + 1.0
        P = P[sirve]
        perf["candidatos"] = int(len(P))
        if len(P):
            # la normal alisada: el promedio de las caras a 1,5 mm (la del triángulo solo es ruido del escáner)
            arbol = cKDTree(escaneo.triangles_center)
            N = np.array([(escaneo.face_normals[k] * escaneo.area_faces[k, None]).sum(0) for k in arbol.query_ball_point(P, 1.5)])
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
            largo = s + w + 2.0
            o = P + N * (s / 2)
            mc = cubeta.to_mesh()
            caparazon = trimesh.Trimesh(np.asarray(mc.vert_properties)[:, :3], np.asarray(mc.tri_verts), process=False)
            loc, rayo, _ = caparazon.ray.intersects_location(o, N, multiple_hits=True)
            t = np.einsum("ij,ij->i", loc - o[rayo], N[rayo])
            for k in range(len(P)):
                tk = np.sort(t[rayo == k])
                # entra a la pared y sale antes de la punta del agujero, sin otra pared detrás (un diente vecino)
                if len(tk) >= 2 and tk[0] > 0 and tk[1] < largo - s / 2 - 0.3 and (len(tk) == 2 or tk[2] > largo):
                    agujeros.append((o[k], N[k]))
            if agujeros:
                cil = []
                for c, n in agujeros:
                    c0 = mf.Manifold.cylinder(largo - s / 2, rp, rp, LADOS_CILINDRO)
                    z = n
                    x = np.cross(z, [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0])
                    x /= np.linalg.norm(x)
                    y = np.cross(z, x)
                    M = np.eye(4)[:3]
                    M[:, 0], M[:, 1], M[:, 2], M[:, 3] = x, y, z, c
                    cil.append(c0.transform(M))
                cubeta = cubeta - mf.Manifold.batch_boolean(cil, mf.OpType.Add)
            perf["hechas"] = len(agujeros)

    partes = cubeta.decompose()
    grandes = [x for x in partes if x.volume() >= ESQUIRLA_MM3]
    cubeta = mf.Manifold.batch_boolean(grandes, mf.OpType.Add) if len(grandes) > 1 else grandes[0]
    m = cubeta.to_mesh()
    Vt = np.asarray(m.vert_properties)[:, :3].astype(float)
    Ft = np.asarray(m.tri_verts).astype(np.int64)
    tm = trimesh.Trimesh(Vt, Ft, process=False)

    if agujeros:
        # atraviesa: un rayo por el eje del agujero, desde adentro del espaciador, no toca la cubeta en todo su largo
        o = np.array([c for c, _ in agujeros])
        d = np.array([n for _, n in agujeros])
        loc, rayo, _ = tm.ray.intersects_location(o, d, multiple_hits=True)
        t = np.einsum("ij,ij->i", loc - o[rayo], d[rayo])
        tapados = set(rayo[t < s + w + 2.0 - s / 2].tolist())
        perf["atraviesan"] = int(len(agujeros) - len(tapados))
        if perf["atraviesan"] < perf["hechas"]:
            avisos.append(f"{perf['hechas'] - perf['atraviesan']} perforación(es) no atraviesan la pared: quedan como muescas")
    medido["perforaciones"] = perf

    # la pared: desde la cara de afuera hasta la de adentro, lejos del borde (ahí la corta: es el filo), de los agujeros,
    # de los topes y del mango
    from matplotlib.path import Path
    # sólo se compara contra s + 0.75·w y s + 0.3: más lejos que eso alcanza con saber que está lejos (sale infinito)
    dv = ferula.mas_cercano(escaneo, Vt, hasta=s + w + 1.0)[1]
    Vl = Vt @ R.T
    lejos = (dv > s + 0.75 * w) & (_al_borde(Vl[:, :2], Bl[:, :2]) > w)
    for c, n in agujeros:
        q = Vt - c
        lejos &= np.linalg.norm(q - np.outer(q @ n, n), axis=1) > cotas.perforacion_mm / 2 + w
    if len(topes):
        tl = np.asarray(topes, float) @ R.T
        lejos &= np.linalg.norm(Vl[:, None, :2] - tl[None, :, :2], axis=2).min(1) > cotas.tope_mm / 2 + w
    if huella_mango is not None:
        lejos &= ~Path(huella_mango).contains_points(Vl[:, :2], radius=-2 * w)
    if huellas_apoyo:
        lejos &= np.linalg.norm(Vl[:, None, :2] - np.asarray(huellas_apoyo)[None], axis=2).min(1) > cotas.apoyo_mm / 2 + w
    if len(Wl):
        lejos &= np.linalg.norm(Vl[:, None, :2] - Wl[None, :, :2], axis=2).min(1) > cotas.ventana_mm / 2 + w
    adentro = (dv < s + min(0.3, w / 4))[Ft].all(1)
    pared = {"min_mm": None, "mediana_mm": None, "minimo_mm": cotas.espesor_minimo_mm, "medidos": 0,
             "borde_min_mm": r["espesor"]["min_mm"]}
    bajo = False
    ie = np.nonzero(lejos)[0]
    if len(ie) and adentro.any():
        if len(ie) > 6000:
            ie = np.random.default_rng(0).choice(ie, 6000, replace=False)
        e = ferula.mas_cercano(trimesh.Trimesh(Vt, Ft[adentro], process=False), Vt[ie])[1]
        finos = int((e < cotas.espesor_minimo_mm - 0.02).sum())
        pared.update(min_mm=round(float(e.min()), 3), mediana_mm=round(float(np.median(e)), 3), medidos=int(len(ie)))
        if finos:
            bajo = True
            avisos.append(f"la pared baja a {e.min():.2f} mm en {finos} puntos (de {len(ie)} medidos), por debajo del "
                          f"mínimo del material ({cotas.espesor_minimo_mm} mm): se rompe ahí")
    medido["pared"] = pared

    vent_info = []
    if len(Wl):
        from distancia import columnas
        rv = cotas.ventana_mm / 2
        ang = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        for j, p in enumerate(Wl):
            adentro_v = np.vstack([p[:2]] + [p[:2] + f * rv * np.c_[np.cos(ang), np.sin(ang)] for f in (0.5, 0.9)])
            # a un mínimo del material del canto: más cerca del borde, el puente que queda entre la ventana y el borde se rompe
            alrededor = p[:2] + (rv + cotas.espesor_minimo_mm) * np.c_[np.cos(ang), np.sin(ang)]
            # el anillo, sin los puntos que caen en otra ventana (dos transferentes vecinos: ahí no hay pared a propósito)
            otras = np.delete(Wl[:, :2], j, axis=0)
            if len(otras):
                alrededor = alrededor[np.linalg.norm(alrededor[:, None] - otras[None], axis=2).min(1) > rv]
            iv, _ = columnas(Vt, Ft, R, adentro_v)
            ia, _ = columnas(Vt, Ft, R, alrededor)
            libre = len(iv) == 0
            rodea = float(len(np.unique(ia)) / len(alrededor)) if len(alrededor) else 1.0
            vent_info.append({"libre": bool(libre), "rodeada": round(rodea, 3)})
            if not libre:
                avisos.append("una ventana no quedó abierta de lado a lado: revisar el punto")
            if rodea < 1.0:
                avisos.append(f"una ventana corta el borde de la cubeta (la pared la rodea en el {100 * rodea:.0f} %): "
                              f"la impresión se rasga ahí; acercar el borde o achicar la ventana")
    medido["ventanas"] = vent_info

    cuerpos = len(grandes)
    if cuerpos > 1:
        avisos.append(f"la cubeta quedó en {cuerpos} partes: revisar el borde, los topes, el mango y los apoyos")
    if not tm.is_watertight:
        avisos.append("la cubeta NO es estanca: no se puede imprimir")
    return {"aprueba": bool(tm.is_watertight and cuerpos == 1 and not bajo
                            and all(t["toca_la_cubeta"] for t in tope_info)
                            and all(x["toca_la_cubeta"] and x["entero"] for x in apoyo_info)
                            and all(v["libre"] and v["rodeada"] == 1.0 for v in vent_info)
                            and not (r["separador"] and r["separador"]["adentro_del_diente"])),
            "avisos": avisos, "vertices": Vt, "caras": Ft, "estanca": bool(tm.is_watertight),
            "volumen_mm3": float(cubeta.volume()), "cuerpos": cuerpos, "medido": medido, "fuente": cotas.fuente}
