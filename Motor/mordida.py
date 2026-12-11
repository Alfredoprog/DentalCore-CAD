"""LA MORDIDA ENTRE LAS DOS ARCADAS: cuánto se meten una en la otra, dónde tocan, y apoyarla.

EL PROBLEMA. El escáner registra la mordida con un error: las arcadas vienen metidas una en la otra unas décimas, o
separadas, o apoyadas de un solo lado. Diseñar contra esa mordida es diseñar una corona alta o baja, y una férula con
la impronta corrida.

DE DÓNDE SALE. La idea de asentar la arcada móvil hasta el contacto es de Apex DentalCraft (`src/geometry/occlusion.rs`,
v0.6.6). Su método NO se copia: busca la posición que maximiza un puntaje con pesos afinados a mano (14 izquierda/
derecha, 5 adelante/atrás, 0,06 de regularización…) y toma «Z es oclusal». Acá es un modelo físico sin pesos:

  · **Bajar** (`modo="bajar"`): la arcada móvil se corre por el eje de cierre hasta que la holgura mínima vale lo pedido.
    Quita la interpenetración (o cierra la separación) sin girar nada: confía en la mordida escaneada.
  · **Apoyar** (`modo="apoyar"`): lo que haría la arcada si se la soltara con la fuerza de cierre en su centro de carga.
    Baja hasta el primer contacto; gira sobre él (hacia donde la carga la hace caer) hasta el segundo; gira sobre la
    línea de los dos hasta el tercero. Si el centro de carga queda dentro del triángulo de contactos, está apoyada; si
    no, rueda sobre el borde del triángulo que la carga cruza, y sigue.

El eje de cierre lo da quien llama (la propuesta es `ferula.eje_de_la_arcada`). Las distancias se miden POR EL EJE
(como la holgura oclusal que se mide en la boca), en los dos sentidos: cada punto de la cara de abajo del antagonista
contra la cara de arriba de la arcada, y cada punto de la cara de arriba de la arcada contra la de abajo del antagonista.
Las dos caras se rasterizan una vez como mapas de alturas en el marco del eje; mover el antagonista es transformar
puntos e interpolar, no rehacer la malla.
"""

from __future__ import annotations

import numpy as np

from ferula import columnas, marco

#: paso del mapa de alturas. Los escaneos intraorales tienen sus vértices a 0,1–0,2 mm; con 0,1 la interpolación bilineal
#: sobre una cúspide de radio ~1 mm se aparta ~1 µm (r − √(r² − (paso/2)²)).
PASO_MM = 0.1
#: una holgura hasta esto se cuenta como contacto: el papel de articular de 40 µm, el más usado en clínica para marcar
#: contactos oclusales, no marca lo que queda más separado.
CONTACTO_MM = 0.04
#: rango de búsqueda del giro al apoyar (suma de todos los giros). No es un umbral clínico: si para apoyar haría falta
#: girar más, la mordida escaneada no es una mordida cerrada y se dice en vez de inventar una.
GIRO_MAX_GRADOS = 5.0


#: tolerancia numérica para decir que un punto «toca» al buscar el apoyo (no es el contacto clínico de arriba).
TOCA_MM = 0.005


def _pivote(xy: np.ndarray, L: np.ndarray):
    """Sobre qué gira la arcada: `None` si la carga `L` cae dentro de la envolvente de los puntos que tocan (apoyada);
    si no, el punto de la envolvente más cercano a la carga y el eje de giro (el borde, o perpendicular a la carga si es
    un vértice), y si es una línea."""
    from scipy.spatial import ConvexHull, QhullError
    xy = np.unique(np.round(xy, 4), axis=0)
    if len(xy) >= 3:
        try:
            h = ConvexHull(xy)
            if np.all(h.equations[:, :2] @ L + h.equations[:, 2] <= 1e-9):
                return None
            poly = xy[h.vertices]
        except QhullError:
            poly = xy[[np.argmin(xy @ (xy[-1] - xy[0])), np.argmax(xy @ (xy[-1] - xy[0]))]]
    else:
        poly = xy
    if len(poly) == 1:
        d = L - poly[0]
        return poly[0], np.array([-d[1], d[0]]) / max(np.linalg.norm(d), 1e-12), False
    mejor = None
    n = len(poly)
    for i in range(n if n > 2 else 1):
        a, b = poly[i], poly[(i + 1) % n]
        ab = b - a
        u = np.clip((L - a) @ ab / (ab @ ab), 0.0, 1.0)
        q = a + u * ab
        dist = np.linalg.norm(L - q)
        if mejor is None or dist < mejor[0]:
            mejor = (dist, q, ab, 0.0 < u < 1.0)
    _, q, ab, en_borde = mejor
    if en_borde:
        return q, ab / np.linalg.norm(ab), True
    d = L - q
    return q, np.array([-d[1], d[0]]) / max(np.linalg.norm(d), 1e-12), False


def _alturas(Vl: np.ndarray, F: np.ndarray, x0: np.ndarray, paso: float, nx: int, ny: int, arriba: bool) -> np.ndarray:
    ix, iy, z, _ = columnas(Vl, F, x0, paso, nx, ny)
    H = np.full((nx, ny), -np.inf if arriba else np.inf)
    (np.maximum if arriba else np.minimum).at(H, (ix, iy), z)
    H[~np.isfinite(H)] = np.nan
    return H


def _interp(H: np.ndarray, x0: np.ndarray, paso: float, xy: np.ndarray) -> np.ndarray:
    """Bilineal entre los centros de celda; NaN si falta alguna de las cuatro."""
    u = (xy[:, 0] - x0[0]) / paso - 0.5
    v = (xy[:, 1] - x0[1]) / paso - 0.5
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i, v - j
    nx, ny = H.shape
    ok = (i >= 0) & (j >= 0) & (i + 1 < nx) & (j + 1 < ny)
    out = np.full(len(xy), np.nan)
    i, j, fu, fv = i[ok], j[ok], fu[ok], fv[ok]
    out[ok] = (H[i, j] * (1 - fu) * (1 - fv) + H[i + 1, j] * fu * (1 - fv) + H[i, j + 1] * (1 - fu) * fv
               + H[i + 1, j + 1] * fu * fv)
    return out


def _rot(eje: np.ndarray, ang: float) -> np.ndarray:
    k = eje / np.linalg.norm(eje)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


class _Escena:
    """Las dos caras en el marco del eje (z = de la arcada hacia el antagonista) y la pose del antagonista: p' = R p + t."""

    def __init__(self, Vf, Ff, Va, Fa, eje, paso):
        self.M = marco(eje)
        Vfl, Val = np.asarray(Vf, float) @ self.M.T, np.asarray(Va, float) @ self.M.T
        lo = np.minimum(Vfl[:, :2].min(0), Val[:, :2].min(0)) - 2 * paso
        hi = np.maximum(Vfl[:, :2].max(0), Val[:, :2].max(0)) + 2 * paso
        self.x0, self.paso = lo, paso
        nx, ny = (np.ceil((hi - lo) / paso).astype(int) + 1)
        self.Hf = _alturas(Vfl, np.asarray(Ff), lo, paso, nx, ny, arriba=True)    # cara de arriba de la arcada
        self.Ha = _alturas(Val, np.asarray(Fa), lo, paso, nx, ny, arriba=False)   # cara de abajo del antagonista
        cx, cy = np.meshgrid(lo[0] + (np.arange(nx) + 0.5) * paso, lo[1] + (np.arange(ny) + 0.5) * paso, indexing="ij")
        # sólo donde las dos caras se enfrentan (más un margen de 1 mm para lo que se acerque al girar)
        enfrentadas = np.isfinite(self.Hf) & np.isfinite(self.Ha)
        from scipy import ndimage
        cerca = ndimage.binary_dilation(enfrentadas, iterations=int(np.ceil(1.0 / paso)))
        a, f = cerca & np.isfinite(self.Ha), cerca & np.isfinite(self.Hf)
        self.Pa = np.c_[cx[a], cy[a], self.Ha[a]]
        self.Pf = np.c_[cx[f], cy[f], self.Hf[f]]
        self.enfrentadas = int(enfrentadas.sum())

    def holguras(self, R, t):
        """Holgura por el eje en cada punto de las dos caras, con el antagonista en la pose (R, t); y dónde está cada
        punto (en el marco de la arcada)."""
        qa = self.Pa @ R.T + t
        ca = qa[:, 2] - _interp(self.Hf, self.x0, self.paso, qa)
        qf = (self.Pf - t) @ R                     # la arcada vista desde el antagonista
        cf = _interp(self.Ha, self.x0, self.paso, qf) - qf[:, 2]
        c = np.r_[ca, cf]
        pos = np.r_[qa, self.Pf]
        ok = np.isfinite(c)
        return c[ok], pos[ok]


def _resumen(c, pos, objetivo, lateral):
    contacto = c <= CONTACTO_MM
    lados = {}
    if lateral is not None and contacto.any():
        s = pos[contacto] @ lateral[0] - lateral[1]
        lados = {"izquierda": int((s > 0).sum()), "derecha": int((s < 0).sum())}
    return {"holgura_min_mm": float(c.min()), "penetracion_max_mm": float(max(0.0, -c.min())),
            "puntos_en_contacto": int(contacto.sum()), "por_lado": lados}


def asentar(Vf, Ff, Va, Fa, eje, modo: str = "bajar", objetivo_mm: float = 0.0, paso_mm: float = PASO_MM,
            carga=None, lateral=None) -> dict:
    """La pose del antagonista (`Va`, `Fa`) sobre la arcada (`Vf`, `Ff`). `eje`: de la arcada hacia el antagonista.
    `carga`: el centro de carga (por defecto, el centro de la zona donde las caras se enfrentan). `lateral`: un vector
    (en el mundo) que apunta a la izquierda del paciente, para contar los contactos por lado.

    Devuelve la matriz 4×4 (mundo) que lleva el antagonista a la pose, lo medido antes y después, y los contactos."""
    if modo not in ("bajar", "apoyar"):
        raise ValueError("modo: «bajar» (sólo por el eje) o «apoyar» (baja y gira hasta tres contactos).")
    if not (-1.0 <= objetivo_mm <= 1.0):
        raise ValueError("la holgura objetivo va de −1 a 1 mm (negativa = que se metan).")
    e = _Escena(Vf, Ff, Va, Fa, eje, paso_mm)
    avisos: list[str] = []
    if e.enfrentadas < 50:
        return {"aprueba": False, "avisos": ["las dos arcadas casi no se enfrentan por este eje: revisá el eje o que "
                                             "el antagonista sea el de esta arcada."]}
    lat = None
    if lateral is not None:
        l_loc = e.M @ np.asarray(lateral, float)
        l_loc[2] = 0
        if np.linalg.norm(l_loc) > 1e-9:
            l_loc /= np.linalg.norm(l_loc)
            centro = np.nanmean(e.Pf[:, :2], axis=0)
            lat = (np.r_[l_loc[:2], 0.0], float(np.r_[centro, 0.0] @ np.r_[l_loc[:2], 0.0]))
    R, t = np.eye(3), np.zeros(3)
    c0, pos0 = e.holguras(R, t)
    antes = _resumen(c0, pos0, objetivo_mm, lat)

    # 1. bajar (o subir) por el eje hasta la holgura pedida
    t = t + np.array([0, 0, objetivo_mm - c0.min()])
    giro_total = 0.0
    contactos: list[np.ndarray] = []
    if modo == "apoyar":
        L = (np.asarray(carga, float) @ e.M.T)[:2] if carga is not None else \
            np.mean(np.r_[e.Pa[:, :2], e.Pf[:, :2]], axis=0)
        estable = False
        for _ in range(20):
            c, pos = e.holguras(R, t)
            toca = pos[c - objetivo_mm <= TOCA_MM]
            contactos = list(toca)
            pivote = _pivote(toca[:, :2], L)
            if pivote is None:
                estable = True                      # la carga cae dentro de lo que toca: apoyada
                break
            p2, k2, linea = pivote
            p = np.r_[p2, toca[:, 2].mean()]
            k = np.r_[k2, 0.0]
            # el sentido: girando +θ alrededor de k (por p), la carga se mueve con k × (L − p); tiene que BAJAR
            if np.cross(k, np.r_[L, p[2]] - p)[2] > 0:
                k = -k

            def libre(theta):
                Rg = _rot(k, theta)
                Rn, tn = Rg @ R, Rg @ (t - p) + p
                cc, pp = e.holguras(Rn, tn)
                # los que están sobre el eje de giro siguen tocando: el contacto NUEVO es lejos de él
                rel = pp[:, :2] - p2
                dist = np.abs(rel @ np.array([-k2[1], k2[0]])) if linea else np.linalg.norm(rel, axis=1)
                lejos = dist > 0.5
                return (cc[lejos].min() if lejos.any() else np.inf) - objetivo_mm, Rn, tn

            hasta = np.radians(GIRO_MAX_GRADOS) - giro_total
            th, f = min(np.radians(0.005), hasta), None
            while hasta > 0:
                f = libre(th)[0]
                if f <= 0 or th >= hasta:
                    break
                th = min(th * 2.0, hasta)
            if f is None or f > 0:
                avisos.append(f"para apoyar haría falta girar más de {GIRO_MAX_GRADOS:g}° sin encontrar otro contacto: "
                              f"la mordida escaneada no es una mordida cerrada (o el eje no es el de cierre). Quedó "
                              f"apoyada sin estabilidad.")
                break
            a, b = (th / 2.0 if th > np.radians(0.005) else 0.0), th   # (la última duplicación pudo recortarse a `hasta`)
            for _ in range(24):
                m = (a + b) / 2
                if libre(m)[0] > 0:
                    a = m
                else:
                    b = m
            _, R, t = libre(b)
            giro_total += b
            # lo que se haya corrido por la curvatura, por el eje
            c, pos = e.holguras(R, t)
            t = t + np.array([0, 0, objetivo_mm - c.min()])
        if not estable and not avisos:
            avisos.append("no quedó apoyada de forma estable en las vueltas previstas.")
    c, pos = e.holguras(R, t)
    despues = _resumen(c, pos, objetivo_mm, lat)
    # la pose en el mundo: x_mundo' = Mᵀ (R (M x) + t)
    Rm = e.M.T @ R @ e.M
    tm = e.M.T @ t
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = Rm, tm
    return {
        "aprueba": not avisos and despues["penetracion_max_mm"] <= max(0.0, -objetivo_mm) + 0.005,
        "avisos": avisos, "modo": modo, "objetivo_mm": objetivo_mm, "matriz": T.tolist(),
        "subio_mm": float(t[2]), "giro_grados": float(np.degrees(giro_total)),
        "contactos": [(e.M.T @ p).tolist() for p in (contactos[:: max(1, len(contactos) // 200)] if len(contactos) else [])],
        "antes": antes, "despues": despues, "paso_mm": paso_mm,
        "procedencia": {"modulo": "mordida.asentar", "distancia": "por el eje de cierre, en los dos sentidos",
                        "contacto": f"holgura ≤ {CONTACTO_MM} mm (papel de articular de 40 µm)"},
    }
