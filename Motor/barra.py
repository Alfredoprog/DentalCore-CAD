"""LA BARRA SOBRE IMPLANTES: pilares sobre cada implante unidos por un segmento de sección conocida.

El enfoque es el de los CAD de laboratorio (estudio de flujos de laboratorio), SIN SUS VALORES: el pilar asienta en la
interfaz del implante (o de la base de titanio) y el segmento es un perfil de sección a lo largo de una curva central,
con la base que sigue a la encía a una separación mínima. La sección, la separación y el área mínima del conector son
del fabricante de la barra o del material, o de la literatura, con `fuente`: sin ella no hay barra. Ninguna tiene valor
por omisión (los de fábrica de un programa comercial no son evidencia).

Cómo se construye, en el marco del EJE COMÚN (z = la media de los ejes de los implantes: la barra entra de una pieza):
  1. la curva central, en planta, pasa por los implantes en orden (Catmull-Rom centrípeta: no hace lazos), cada 0,2 mm;
  2. en cada punto de la curva, la base del segmento queda a `separacion_encia_mm` por encima de lo MÁS ALTO de la encía
     debajo de su huella (el ancho de la sección a cada lado más medio paso): así la separación vale en toda la huella,
     no sólo en el centro;
  3. el segmento: un rectángulo de `ancho_mm` × `alto_mm` con esquinas de `radio_esquina_mm`, perpendicular a la curva;
  4. el pilar: un cilindro de `diametro_pilar_mm` desde la plataforma de cada implante, por el eje común, hasta el techo
     del segmento en ese punto;
  5. la unión de los dos campos con signo, y la superficie por marching cubes a `paso_mm`.
  6. con `encerado` (el encerado diagnóstico de los dientes, en las coordenadas del escaneo, y el espacio del
     recubrimiento con su fuente): la REDUCCIÓN DESDE EL ENCERADO, para que la barra deje lugar a los dientes y su
     base. La superficie de arriba del encerado se proyecta exacta sobre las columnas de la grilla
     (`ferula.columnas`); con `forma` «plano» el techo de cada punto de la curva es lo MÁS BAJO de esa superficie en la
     huella menos el espacio (un corte plano que respeta el espacio en todo el ancho: con lo más alto, un encerado
     inclinado de costado dejaba menos espacio del lado bajo); con «anatomica» el techo sigue la superficie, celda por
     celda. Donde el encerado no está encima, la sección queda entera.
LO MEDIDO sale de la malla terminada, no de lo pedido: la separación real a la encía (distancia de cada vértice del
segmento al escaneo), el área de la sección en cada corte perpendicular a la curva entre los pilares (lo que manda en
un conector), si es estanca y el volumen. Se verifica contra una encía plana y una curva conocidas (`pruebas/barra.py`).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ferula import marco


@dataclass
class CotasBarra:
    alto_mm: float
    ancho_mm: float
    radio_esquina_mm: float
    separacion_encia_mm: float
    area_conector_mm2: float
    diametro_pilar_mm: float
    fuente: str = ""
    #: la forma de la sección (las medidas siguen siendo las de arriba, del catálogo del fabricante):
    #: «rectangular» (fresada), «redondo» (Ø = ancho = alto), «ovalado» (elipse de ancho × alto, tipo Dolder) y «hader»
    #: (cabeza redonda de Ø = ancho sobre un alma de `alma_mm` de ancho hasta la base, alto total = alto)
    perfil: str = "rectangular"
    alma_mm: float = 0.0
    #: con `perfil` «puntos»: la sección EXACTA del fabricante, como lista de puntos [lateral, vertical] en mm (el
    #: contorno, en orden, sin repetir el primero) copiada de su catálogo. Ancho y alto se siguen declarando y tienen
    #: que coincidir con la caja de los puntos: es la contraprueba de un error al copiarlos.
    puntos: list | None = None

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError("las cotas de la barra no declaran de dónde salen: la sección y el área del conector son del "
                             "fabricante de la barra o del material, la separación a la encía de la literatura o del "
                             "protocolo del laboratorio. Sin fuente no hay barra.")
        for nombre, v, lo, hi in (("alto de la sección", self.alto_mm, 1.0, 15.0),
                                  ("ancho de la sección", self.ancho_mm, 1.0, 15.0),
                                  ("diámetro del pilar", self.diametro_pilar_mm, 2.0, 8.0),
                                  ("área mínima del conector", self.area_conector_mm2, 1.0, 40.0),
                                  ("separación a la encía", self.separacion_encia_mm, -1.0, 3.0)):
            if not lo <= v <= hi:
                raise ValueError(f"{nombre} de {v}: fuera de rango ({lo} a {hi}).")
        if not 0 <= self.radio_esquina_mm <= min(self.alto_mm, self.ancho_mm) / 2:
            raise ValueError(f"radio de esquina de {self.radio_esquina_mm} mm: entre 0 y la mitad del lado más corto.")
        if self.perfil not in PERFILES:
            raise ValueError(f"perfil «{self.perfil}»: los que hay son {', '.join(PERFILES)}.")
        if self.perfil != "rectangular" and self.radio_esquina_mm:
            raise ValueError("el radio de esquina es del perfil rectangular: los otros ya son redondos.")
        if self.perfil == "redondo" and abs(self.alto_mm - self.ancho_mm) > 1e-9:
            raise ValueError("la barra redonda tiene un solo diámetro: alto y ancho iguales.")
        if self.perfil == "hader":
            if not 0.5 <= self.alma_mm < self.ancho_mm:
                raise ValueError(f"el alma de la barra Hader de {self.alma_mm} mm: entre 0,5 y menos que la cabeza ({self.ancho_mm}).")
            if self.alto_mm <= self.ancho_mm:
                raise ValueError("la barra Hader es más alta que su cabeza (el alma baja de la cabeza a la base).")
        elif self.alma_mm:
            raise ValueError("el alma es de la barra Hader.")
        if self.perfil == "puntos":
            P = np.asarray(self.puntos if self.puntos is not None else [], float)
            if P.ndim != 2 or P.shape[1] != 2 or not 3 <= len(P) <= 500 or not np.isfinite(P).all():
                raise ValueError("la sección por puntos necesita de 3 a 500 puntos [lateral, vertical] en mm.")
            ancho, alto = float(np.ptp(P[:, 0])), float(np.ptp(P[:, 1]))
            if abs(ancho - self.ancho_mm) > 0.05 or abs(alto - self.alto_mm) > 0.05:
                raise ValueError(f"los puntos de la sección miden {ancho:.2f} × {alto:.2f} mm y las cotas dicen "
                                 f"{self.ancho_mm} × {self.alto_mm}: revisar lo copiado del catálogo.")
            if _cruzado(P):
                raise ValueError("el contorno de la sección se cruza a sí mismo: los puntos van en orden, de una vuelta.")
            if abs(_area_poligono(P)) < 0.5:
                raise ValueError("la sección por puntos casi no tiene área: revisar las unidades (mm).")
        elif self.puntos is not None:
            raise ValueError("los puntos son de la sección «puntos».")


PERFILES = ("rectangular", "redondo", "ovalado", "hader", "puntos")


def _area_poligono(P: np.ndarray) -> float:
    x, y = P[:, 0], P[:, 1]
    return float(0.5 * (x * np.roll(y, -1) - np.roll(x, -1) * y).sum())


def _cruzado(P: np.ndarray) -> bool:
    """Si dos lados no contiguos del contorno se cortan."""
    n = len(P)
    A, B = P, np.roll(P, -1, axis=0)
    def lado(p, q, r):
        return (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
    for i in range(n):
        j = np.arange(i + 2, n)
        if i == 0:
            j = j[j != n - 1]
        if not len(j):
            continue
        d1, d2 = lado(A[i], B[i], A[j]), lado(A[i], B[i], B[j])
        d3, d4 = lado(A[j], B[j], A[i][None]), lado(A[j], B[j], B[i][None])
        if np.any((d1 * d2 < 0) & (d3 * d4 < 0)):
            return True
    return False


def _distancia_poligono(x: np.ndarray, y: np.ndarray, P: np.ndarray) -> np.ndarray:
    """Distancia con signo (negativa adentro) al contorno P: la menor a sus lados, el signo por la regla par-impar.
    Lado por lado, para no armar una matriz puntos × lados."""
    d2 = np.full(x.shape, np.inf)
    adentro = np.zeros(x.shape, bool)
    for (x0, y0), (x1, y1) in zip(P, np.roll(P, -1, axis=0)):
        ex, ey = x1 - x0, y1 - y0
        t = np.clip(((x - x0) * ex + (y - y0) * ey) / max(ex * ex + ey * ey, 1e-12), 0.0, 1.0)
        d2 = np.minimum(d2, (x - x0 - t * ex) ** 2 + (y - y0 - t * ey) ** 2)
        cruza = (y0 > y) != (y1 > y)
        xc = x0 + (y - y0) * ex / np.where(abs(ey) > 1e-12, ey, 1e-12)
        adentro ^= cruza & (x < xc)
    return np.where(adentro, -1.0, 1.0) * np.sqrt(d2)


def _seccion(x: np.ndarray, y: np.ndarray, c: "CotasBarra") -> np.ndarray:
    """Distancia con signo (≈, negativa adentro) a la sección centrada en (0, 0): `x` lateral, `y` vertical."""
    a, b = c.ancho_mm / 2, c.alto_mm / 2
    if c.perfil == "puntos":
        P = np.asarray(c.puntos, float)
        return _distancia_poligono(x, y, P - (P.min(0) + P.max(0)) / 2)   # centrada en su caja, como las otras
    if c.perfil == "rectangular":
        return _rect_redondeado(x, y, a, b, c.radio_esquina_mm)
    if c.perfil == "redondo":
        return np.hypot(x, y) - a
    if c.perfil == "ovalado":
        # la elipse por su función implícita normalizada por el gradiente (cerca del borde es la distancia)
        f = np.hypot(x / a, y / b) - 1.0
        g = np.hypot(x / a ** 2, y / b ** 2) / np.maximum(np.hypot(x / a, y / b), 1e-9)
        return f / np.maximum(g, 1e-9)
    # hader: la cabeza arriba (centro en b − a) y el alma de abajo hasta el centro de la cabeza
    cabeza = np.hypot(x, y - (b - a)) - a
    h = (b + (b - a)) / 2
    alma = _rect_redondeado(x, y - (-b + h), c.alma_mm / 2, h, 0.0)
    return np.minimum(cabeza, alma)


def area_seccion(c: "CotasBarra") -> float:
    """El área analítica de la sección (para comparar con la medida)."""
    a, b = c.ancho_mm / 2, c.alto_mm / 2
    if c.perfil == "puntos":
        return abs(_area_poligono(np.asarray(c.puntos, float)))
    if c.perfil == "rectangular":
        r = c.radio_esquina_mm
        return 4 * a * b - (4 - np.pi) * r * r
    if c.perfil in ("redondo", "ovalado"):
        return float(np.pi * a * b)
    h = c.alma_mm / 2
    solape = h * np.sqrt(a * a - h * h) + a * a * np.arcsin(h / a)
    return float(np.pi * a * a + c.alma_mm * (2 * b - a) - solape)


def curva_central(P: np.ndarray, paso: float = 0.2) -> np.ndarray:
    """Catmull-Rom centrípeta (α = 0,5) por los puntos `P` (N × 2, en orden), muestreada cada ~`paso` mm."""
    P = np.asarray(P, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1:i + 3]
        t0 = 0.0
        t1 = t0 + np.linalg.norm(p1 - p0) ** 0.5
        t2 = t1 + np.linalg.norm(p2 - p1) ** 0.5
        t3 = t2 + np.linalg.norm(p3 - p2) ** 0.5
        n = max(2, int(np.ceil(np.linalg.norm(p2 - p1) / paso)))
        for t in np.linspace(t1, t2, n, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out.append(P[-1])
    return np.asarray(out)


def _rect_redondeado(x: np.ndarray, y: np.ndarray, a: float, b: float, r: float) -> np.ndarray:
    """Distancia con signo a un rectángulo de semilados a × b con esquinas de radio r (negativa adentro)."""
    qx, qy = np.abs(x) - (a - r), np.abs(y) - (b - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def disenar(V: np.ndarray, F: np.ndarray, implantes: list[dict], cotas: CotasBarra, paso_mm: float = 0.15,
            secundaria: dict | None = None, encerado: dict | None = None) -> dict:
    """La barra sobre la encía `V, F` (escaneo abierto) y los `implantes` en orden de la arcada: [{punto, eje}] con
    `punto` = el centro de la plataforma (donde asienta el pilar) y `eje` = del implante hacia la prótesis."""
    from scipy.spatial import cKDTree
    from skimage.measure import marching_cubes
    import trimesh

    cotas.verificar()
    if secundaria is not None:
        if not str(secundaria.get("fuente") or "").strip():
            raise ValueError("la estructura secundaria no declara de dónde salen su holgura y su espesor (del sistema de "
                             "fricción o del material, o del protocolo del laboratorio). Sin fuente no se arma.")
        hol_s, esp_s = float(secundaria.get("holgura_mm") or 0), float(secundaria.get("espesor_mm") or 0)
        if not (0.0 < hol_s <= 1.0) or not (0.3 <= esp_s <= 4.0):
            raise ValueError(f"secundaria con holgura {hol_s} y espesor {esp_s} mm: fuera de rango (holgura más de 0 y "
                             f"hasta 1; espesor 0,3 a 4).")
        if hol_s < 1.5 * paso_mm:
            raise ValueError(f"la holgura de la secundaria ({hol_s} mm) es menos de 1,5 pasos de grilla ({paso_mm}): no se "
                             f"puede medir; bajar el paso.")
    if encerado is not None:
        if not str(encerado.get("fuente") or "").strip():
            raise ValueError("el espacio entre la barra y el encerado (lo que ocupan los dientes y su base) no declara de "
                             "dónde sale: del sistema de dientes, del material o del protocolo del laboratorio. Sin "
                             "fuente no se reduce.")
        esp_e = float(encerado.get("espacio_mm") or 0)
        if not 0.3 <= esp_e <= 6.0:
            raise ValueError(f"espacio al encerado de {esp_e} mm: fuera de rango (0,3 a 6).")
        forma_e = str(encerado.get("forma") or "plano")
        if forma_e not in ("plano", "anatomica"):
            raise ValueError(f"la reducción desde el encerado es «plano» o «anatomica», no «{forma_e}».")
    if not 0.05 <= paso_mm <= 0.4:
        raise ValueError(f"paso de grilla de {paso_mm} mm: fuera de rango (0,05 a 0,4).")
    if len(implantes) < 2:
        raise ValueError("una barra une dos implantes o más.")
    Pw = np.array([i["punto"] for i in implantes], float)
    Ew = np.array([np.asarray(i["eje"], float) / np.linalg.norm(i["eje"]) for i in implantes])
    e = Ew.sum(0)
    if np.linalg.norm(e) < 1e-6:
        raise ValueError("los ejes de los implantes se anulan: no hay un eje común.")
    e /= np.linalg.norm(e)
    divergencia = [round(float(np.degrees(np.arccos(np.clip(x @ e, -1, 1)))), 1) for x in Ew]
    R = marco(e)
    P = Pw @ R.T
    Vl = np.asarray(V, float) @ R.T
    F = np.asarray(F, np.int64)
    if np.min(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1)) < cotas.diametro_pilar_mm:
        raise ValueError("dos implantes seguidos están más cerca que el diámetro del pilar: los pilares se pisan.")

    C = curva_central(P[:, :2], 0.2)
    T = np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    N = np.c_[-T[:, 1], T[:, 0]]
    a, b, r = cotas.ancho_mm / 2, cotas.alto_mm / 2, cotas.radio_esquina_mm
    # 2. la base: lo más alto de la encía bajo la huella de cada punto de la curva
    huella = a + paso_mm / 2
    arbol_v = cKDTree(Vl[:, :2])
    base = np.empty(len(C))
    for k, c in enumerate(C):
        idx = arbol_v.query_ball_point(c, huella + 0.3)
        cerca = [i for i in idx if abs((Vl[i, :2] - c) @ T[k]) <= 0.3 and abs((Vl[i, :2] - c) @ N[k]) <= huella]
        if not cerca:
            raise ValueError(f"la encía no cubre la barra a {k * 0.2:.1f} mm de la curva: el escaneo no llega ahí.")
        base[k] = Vl[cerca, 2].max() + cotas.separacion_encia_mm
    zc = base + b                                    # centro de la sección
    techo_lim = np.full(len(C), np.inf)              # 6. el techo del encerado: se calcula sobre la grilla

    # el techo en cada implante: el del segmento en el punto de la curva más cercano
    arbol_c = cKDTree(C)
    k_impl = arbol_c.query(P[:, :2])[1]
    techo_impl = np.minimum(zc[k_impl] + b, techo_lim[k_impl])
    if np.any(techo_impl - P[:, 2] < 0.5):
        raise ValueError("una plataforma queda por encima del techo del segmento: la barra no tiene dónde apoyarse.")

    rp = cotas.diametro_pilar_mm / 2
    lo = np.r_[np.minimum(C.min(0) - a, P[:, :2].min(0) - rp) - 1.0, min(P[:, 2].min(), base.min()) - 1.0]
    hi = np.r_[np.maximum(C.max(0) + a, P[:, :2].max(0) + rp) + 1.0, max(techo_impl.max(), zc.max() + b) + 1.0]
    dims = tuple(int(np.ceil(v)) for v in (hi - lo) / paso_mm)
    if np.prod(dims) > 30e6:
        raise ValueError(f"la grilla sería de {np.prod(dims) / 1e6:.0f} millones de vóxeles a {paso_mm} mm: subir el paso.")
    gx, gy, gz = (lo[i] + (np.arange(dims[i]) + 0.5) * paso_mm for i in range(3))
    X, Y = np.meshgrid(gx, gy, indexing="ij")
    XY = np.c_[X.ravel(), Y.ravel()]
    d_c, k_c = arbol_c.query(XY)
    rel = XY - C[k_c]
    lat = np.einsum("ij,ij->i", rel, N[k_c])
    lon = np.einsum("ij,ij->i", rel, T[k_c])
    # pasado el final de la curva, la distancia a lo largo cuenta (tapa plana en cada punta)
    # (lejos de las puntas no cuenta: −∞, para no achatar el interior en el máximo)
    fuera = np.where(k_c == 0, -lon, np.where(k_c == len(C) - 1, lon, -np.inf))
    techo_xy, env = None, None
    if encerado is not None:
        from ferula import columnas
        Ve = np.asarray(encerado["V"], float) @ R.T
        ix_e, iy_e, z_e, _ = columnas(Ve, np.asarray(encerado["F"], np.int64), lo[:2], paso_mm, dims[0], dims[1])
        env = np.full(dims[:2], -np.inf)
        np.maximum.at(env, (ix_e, iy_e), z_e)          # la superficie de arriba del encerado, columna por columna
        tope = np.where(np.isfinite(env.ravel()), env.ravel() - esp_e, np.inf)
        en_huella = (np.abs(lat) <= a) & (fuera <= 0)
        np.minimum.at(techo_lim, k_c[en_huella], tope[en_huella])
        cubierto = np.isfinite(techo_lim)
        if cubierto.any() and np.min(techo_lim[cubierto] - base[cubierto]) < 0.5:
            k_ = int(np.argmin(np.where(cubierto, techo_lim - base, np.inf)))
            raise ValueError(f"el encerado no deja lugar para la barra a {k_ * 0.2:.1f} mm de la curva: entre la base "
                             f"(a la separación de la encía) y el encerado menos el espacio quedan "
                             f"{techo_lim[k_] - base[k_]:.2f} mm. Revisar el encerado, la separación o el espacio.")
        techo_impl = np.minimum(zc[k_impl] + b, techo_lim[k_impl])
        if np.any(techo_impl - P[:, 2] < 0.5):
            raise ValueError("el encerado baja el techo por debajo de una plataforma: la barra no tiene dónde apoyarse.")
        if forma_e == "anatomica":
            techo_xy = tope
    campo = np.empty(dims, np.float32)
    zcc = zc[k_c]
    for kz, z in enumerate(gz):
        s_seg = np.maximum(np.maximum(_seccion(lat, z - zcc, cotas), fuera),
                           z - (techo_xy if techo_xy is not None else techo_lim[k_c]))
        s = s_seg
        for p, t in zip(P, techo_impl):
            s_pil = np.maximum(np.hypot(XY[:, 0] - p[0], XY[:, 1] - p[1]) - rp, np.maximum(p[2] - z, z - t))
            s = np.minimum(s, s_pil)
        if techo_xy is not None:
            s = np.maximum(s, z - techo_xy)            # el anatómico también recorta los pilares
        campo[:, :, kz] = s.reshape(dims[0], dims[1])

    relleno = np.pad(campo + 1.234e-4, 1, constant_values=float(campo.max()) + 1.0)
    vv, ff, _, _ = marching_cubes(relleno, level=0.0, spacing=(paso_mm,) * 3)
    vv = vv - paso_mm + lo + paso_mm / 2
    m = trimesh.Trimesh(vv, ff[:, ::-1], process=True)
    partes = sorted(m.split(only_watertight=False), key=lambda q: -len(q.faces))
    if len(partes) > 1:
        m = partes[0]
    if m.is_watertight and m.volume < 0:
        m.invert()

    # LO MEDIDO, sobre la malla
    avisos = []
    Vm = np.asarray(m.vertices)
    d_impl = np.min(np.linalg.norm(Vm[:, None, :2] - P[None, :, :2], axis=2), axis=1)
    segmento = d_impl > rp + 0.5
    # separación real: de los vértices del segmento a la encía (lo más cercano exacto, sobre la encía de la zona)
    zona = np.all((Vl[:, :2] >= lo[:2]) & (Vl[:, :2] <= hi[:2]), axis=1)
    caras_zona = zona[F].any(1)
    encia = trimesh.Trimesh(Vl, F[caras_zona], process=False)
    abajo = segmento & (Vm[:, 2] < zc[arbol_c.query(Vm[:, :2])[1]])
    if abajo.any():
        muestra = np.nonzero(abajo)[0]
        if len(muestra) > 6000:
            muestra = muestra[np.linspace(0, len(muestra) - 1, 6000).astype(int)]
        _, dist, _ = trimesh.proximity.closest_point(encia, Vm[muestra])
        sep_min = float(dist.min())
    else:
        sep_min = None
    # la sección: cortes perpendiculares a la curva, cada 0,5 mm, lejos de los pilares
    areas, donde = [], []
    zm = (base + np.minimum(zc + b, techo_lim)) / 2   # el centro de lo que queda (con el encerado, el techo puede bajar)
    paso_corte = max(1, int(round(0.5 / 0.2)))
    for k in range(0, len(C), paso_corte):
        if np.min(np.linalg.norm(P[:, :2] - C[k], axis=1)) < rp + 1.0:
            continue
        sec = m.section(plane_origin=np.r_[C[k], zm[k]], plane_normal=np.r_[T[k], 0.0])
        if sec is None:
            continue
        # cada lazo del corte en las coordenadas del plano (lateral, vertical) y su área por la fórmula del polígono;
        # se queda el lazo que rodea al centro de la sección
        mejor = None
        for lazo in sec.discrete:
            if len(lazo) < 4 or np.linalg.norm(lazo[0] - lazo[-1]) > 1e-6:
                continue
            u = (lazo[:, :2] - C[k]) @ N[k]
            w = lazo[:, 2] - zm[k]
            area = 0.5 * abs(np.dot(u[:-1], w[1:]) - np.dot(u[1:], w[:-1]))
            if u.min() < 0 < u.max() and w.min() < 0 < w.max() and (mejor is None or area > mejor):
                mejor = area
        if mejor is not None:
            areas.append(float(mejor))
            donde.append(round(k * 0.2, 1))
    if not areas:
        avisos.append("no quedó tramo de segmento entre los pilares para medir la sección (los implantes están muy juntos).")
    area_min = min(areas) if areas else None
    estanca = bool(m.is_watertight)
    if not estanca:
        avisos.append("la barra no salió estanca: no se puede fabricar así.")
    if area_min is not None and area_min < cotas.area_conector_mm2:
        avisos.append(f"la sección del segmento baja a {area_min:.2f} mm² (a {donde[int(np.argmin(areas))]} mm de la curva), "
                      f"menos que los {cotas.area_conector_mm2} mm² del conector: la barra se puede romper ahí. Agrandar "
                      f"la sección.")
    if sep_min is not None and sep_min < cotas.separacion_encia_mm - paso_mm:
        avisos.append(f"el segmento queda a {sep_min:.2f} mm de la encía, menos que los {cotas.separacion_encia_mm} mm "
                      f"pedidos: la encía sube entre los cortes medidos.")
    if max(divergencia) > 0:
        avisos.append(f"los implantes se apartan del eje común {', '.join(f'{d:.1f}°' for d in divergencia)}: los pilares "
                      f"se arman por el eje común (la barra entra de una pieza); cada tornillo sigue el eje de su implante.")
    red = None
    if encerado is not None:
        # el espacio REAL: de la superficie del encerado en la columna de cada vértice al vértice, sólo adentro de lo
        # cubierto (en el borde, el escalón vertical del recorte cae sobre columnas cubiertas)
        from scipy.ndimage import binary_erosion
        ixv = np.clip(np.floor((Vm[:, 0] - lo[0]) / paso_mm).astype(int), 0, dims[0] - 1)
        iyv = np.clip(np.floor((Vm[:, 1] - lo[1]) / paso_mm).astype(int), 0, dims[1] - 1)
        adentro_c = binary_erosion(np.isfinite(env), iterations=int(np.ceil((paso_mm + 0.3) / paso_mm)))
        cub = adentro_c[ixv, iyv] & segmento
        reducido = np.isfinite(techo_lim) & (techo_lim < zc + b)
        esp_min = float(np.min(env[ixv[cub], iyv[cub]] - Vm[cub, 2])) if cub.any() else None
        red = {"forma": forma_e, "espacio_pedido_mm": esp_e, "espacio_min_mm": None if esp_min is None else round(esp_min, 3),
               "cubierto_mm": round(float(np.isfinite(techo_lim).sum() * 0.2), 1),
               "reducido_mm": round(float(reducido.sum() * 0.2), 1),
               "alto_min_mm": round(float(np.min(np.minimum(techo_lim, zc + b) - base)), 3), "fuente": encerado["fuente"]}
        if esp_min is not None and esp_min < esp_e - paso_mm:
            avisos.append(f"la barra queda a {esp_min:.2f} mm del encerado, menos que los {esp_e} mm pedidos.")
        if not cub.any():
            avisos.append("el encerado no pasa por encima de la barra en ningún punto: no se redujo nada.")
    Vw = Vm @ R                                       # de vuelta a las coordenadas del escaneo
    sec = None
    if secundaria is not None:
        sec = _secundaria(campo, lo, paso_mm, C, base, zc, b, a, P, rp, m, hol_s, esp_s, secundaria["fuente"], cotas)
        if sec["vertices"] is not None:
            sec["vertices"] = sec["vertices"] @ R
        avisos += sec["avisos"]
    return {
        "aprueba": bool(estanca and area_min is not None and area_min >= cotas.area_conector_mm2
                        and (sep_min is None or sep_min >= cotas.separacion_encia_mm - paso_mm)
                        and (sec is None or sec["aprueba"])
                        and (red is None or red["espacio_min_mm"] is None or red["espacio_min_mm"] >= red["espacio_pedido_mm"] - paso_mm)),
        "secundaria": sec,
        "encerado": red,
        "perfil": cotas.perfil,
        "area_analitica_mm2": round(area_seccion(cotas), 3),
        "avisos": avisos,
        "vertices": Vw, "caras": np.asarray(m.faces),
        "estanca": estanca,
        "volumen_mm3": round(float(abs(m.volume)), 2) if estanca else None,
        "eje_comun": e.tolist(),
        "divergencia_grados": divergencia,
        "largo_mm": round(float(np.sum(np.linalg.norm(np.diff(C, axis=0), axis=1))), 2),
        "seccion": {"area_min_mm2": None if area_min is None else round(area_min, 3),
                    "area_mediana_mm2": None if not areas else round(float(np.median(areas)), 3),
                    "cortes": len(areas), "requerida_mm2": cotas.area_conector_mm2},
        "separacion": {"min_mm": None if sep_min is None else round(sep_min, 3), "pedida_mm": cotas.separacion_encia_mm},
        "paso_mm": paso_mm,
        "fuente": cotas.fuente,
    }



def _secundaria(campo, lo, paso, C, base, zc, b, a, P, rp, barra, hol, esp, fuente, cotas) -> dict:
    """LA ESTRUCTURA SECUNDARIA: la que calza sobre la barra (la del sobredentado), sin retenciones por el eje común.

    El hueco no es la barra agrandada: es el BARRIDO hacia abajo de la barra (todo lo que queda debajo de su techo, en
    cada columna) agrandado `hol`. Un conjunto cerrado hacia abajo sigue cerrado hacia abajo al agrandarlo, así que la
    secundaria, que queda afuera del hueco, sale hacia arriba sin tocar la barra: lo que en la barra es retención (la
    cabeza de una Hader) en la secundaria queda hueco. Afuera, `esp` de material; abajo, termina a la altura de la base
    de la barra en ese punto (la encía queda con la misma separación que la barra).
    Se mide sobre la malla: la holgura real a la barra, el espesor arriba y que ningún vértice tenga barra encima."""
    from scipy import ndimage
    from scipy.spatial import cKDTree
    from skimage.measure import marching_cubes
    import trimesh

    n = int(np.ceil((hol + esp) / paso)) + 3
    lleno = np.pad(campo < 0, ((n, n), (n, n), (0, n)), constant_values=False)
    lo2 = lo - np.array([n, n, 0]) * paso
    dims = lleno.shape
    hay = lleno.any(2)
    ktop = np.where(hay, dims[2] - 1 - np.argmax(lleno[:, :, ::-1], axis=2), -1)
    barrido = np.arange(dims[2])[None, None, :] <= ktop[:, :, None]
    gx, gy, gz = (lo2[i] + (np.arange(dims[i]) + 0.5) * paso for i in range(3))
    # el techo de cada columna entre vóxeles (donde el campo cruza el cero), no en el centro del último lleno: si no, el
    # hueco arranca hasta un paso más abajo y la holgura sale corta
    cp = np.pad(campo, ((n, n), (n, n), (0, n)), constant_values=float(campo.max()) + 1.0)
    kt = np.clip(ktop, 0, dims[2] - 2)
    c0 = np.take_along_axis(cp, kt[:, :, None], 2)[:, :, 0]
    c1 = np.take_along_axis(cp, kt[:, :, None] + 1, 2)[:, :, 0]
    techo = np.where(hay, gz[kt] + paso * np.clip(-c0 / np.maximum(c1 - c0, 1e-9), 0, 1), -np.inf)
    # la distancia al barrido: la columna más cercana la da el EDT; la parte vertical se mide contra su techo continuo
    _, (ii, jj, _kk) = ndimage.distance_transform_edt(~barrido, sampling=paso, return_indices=True)
    dxy2 = ((ii - np.arange(dims[0])[:, None, None]) ** 2 + (jj - np.arange(dims[1])[None, :, None]) ** 2) * paso ** 2
    dz = np.maximum(gz[None, None, :] - techo[ii, jj], 0.0)
    d = np.sqrt(dxy2 + dz * dz).astype(np.float32)
    del ii, jj, _kk, dxy2, dz
    # y donde la barra está cerca, su propio campo (≈ la distancia a su superficie, sin el redondeo a la columna): el
    # barrido contiene a la barra, así que la distancia al barrido nunca es mayor que a la barra
    d = np.minimum(d, np.where(cp > 0, cp, 0.0))
    X, Y = np.meshgrid(gx, gy, indexing="ij")
    k_c = cKDTree(C).query(np.c_[X.ravel(), Y.ravel()])[1].reshape(X.shape)
    z_bajo = base[k_c]
    campo_s = np.maximum.reduce([d - (hol + esp), hol - d, z_bajo[:, :, None] - gz[None, None, :]]).astype(np.float32)
    relleno = np.pad(campo_s + 1.234e-4, 1, constant_values=float(campo_s.max()) + 1.0)
    avisos = []
    if relleno.min() >= 0:
        return {"aprueba": False, "avisos": ["la secundaria quedó vacía."], "vertices": None, "caras": None}
    vv, ff, _, _ = marching_cubes(relleno, level=0.0, spacing=(paso,) * 3)
    vv = vv - paso + lo2 + paso / 2
    m = trimesh.Trimesh(vv, ff[:, ::-1], process=True)
    partes = sorted(m.split(only_watertight=False), key=lambda q: -len(q.faces))
    if len(partes) > 1:
        m = partes[0]
    if m.is_watertight and m.volume < 0:
        m.invert()
    Vs = np.asarray(m.vertices)
    # la holgura real: de los vértices de la secundaria a la barra
    mu = np.arange(len(Vs)) if len(Vs) <= 8000 else np.linspace(0, len(Vs) - 1, 8000).astype(int)
    _, dist, _ = trimesh.proximity.closest_point(barra, Vs[mu])
    hol_min = float(dist.min())
    # que salga hacia arriba: ningún vértice de la secundaria con barra encima (en su columna)
    Vb = np.asarray(barra.vertices)
    arbol_b = cKDTree(Vb[:, :2])
    encima = 0
    for i, cerca in enumerate(arbol_b.query_ball_point(Vs[:, :2], paso / 2)):
        if cerca and Vb[cerca, 2].max() > Vs[i, 2] + paso:
            encima += 1
    # el espesor y la holgura arriba, en los puntos de la curva lejos de los pilares
    arbol_s = cKDTree(Vs[:, :2])
    esp_m, hol_arriba = [], []
    for k in range(0, len(C), 5):
        if np.min(np.linalg.norm(P[:, :2] - C[k], axis=1)) < rp + 1.0:
            continue
        cerca = arbol_s.query_ball_point(C[k], 0.6 * paso)
        if len(cerca) < 2:
            continue
        zs = Vs[cerca, 2]
        esp_m.append(float(zs.max() - zs.min()))
        hol_arriba.append(float(zs.min() - (zc[k] + b)))
    estanca = bool(m.is_watertight)
    if not estanca:
        avisos.append("la estructura secundaria no salió estanca: no se puede fabricar así.")
    if hol_min < hol - paso:
        avisos.append(f"la secundaria queda a {hol_min:.2f} mm de la barra, menos que la holgura pedida ({hol} mm).")
    if encima:
        avisos.append(f"{encima} puntos de la secundaria tienen barra encima: no saldría por el eje común.")
    e_med = float(np.median(esp_m)) if esp_m else None
    if e_med is not None and e_med < esp - paso:
        avisos.append(f"el espesor de la secundaria arriba es {e_med:.2f} mm, menos que los {esp} pedidos.")
    return {"aprueba": bool(estanca and hol_min >= hol - paso and not encima and (e_med is None or e_med >= esp - paso)),
            "avisos": avisos, "vertices": Vs, "caras": np.asarray(m.faces), "estanca": estanca,
            "volumen_mm3": round(float(abs(m.volume)), 2) if estanca else None,
            "holgura": {"min_mm": round(hol_min, 3), "arriba_mediana_mm": None if not hol_arriba else round(float(np.median(hol_arriba)), 3),
                        "pedida_mm": hol},
            "espesor": {"arriba_mediana_mm": None if e_med is None else round(e_med, 3), "pedido_mm": esp},
            "puntos_con_barra_encima": encima, "fuente": fuente}
