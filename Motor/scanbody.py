"""EL SCANBODY ALINEADO: la posición del implante sale del modelo del scanbody, no de la superficie de alrededor.

Los CAD de laboratorio, al marcar un implante, alinean el scanbody de su biblioteca contra el escaneo y de ahí sacan la
plataforma, el eje y el giro; sin coincidencia no dejan seguir (doc 24 §7). Acá el STL del scanbody NO viene con el
CAD: los fabricantes los publican para uso propio de quien los baja (ZimVie: no compartir con terceros y sólo con sus
piezas; Neoss: uso personal, no comercial), así que cada laboratorio carga el suyo. Con él declara dónde está la
plataforma del implante en el marco del STL (punto y eje hacia la prótesis) y de dónde sale eso (`fuente`).

Cómo:
  1. Arranque: el eje del scanbody a la normal media del escaneo alrededor del clic (en la punta del scanbody) y su
     punto más alto sobre el clic.
  2. Giro alrededor del eje desconocido: se prueban 12 arranques (cada 30°) y en cada uno se corre ICP punto a plano
     contra los vértices del escaneo cercanos (normales del escaneo). Gana el de menor error.
  3. Sólo cuenta la parte del scanbody por encima de `recorte_mm` desde la plataforma: lo de abajo suele estar tapado
     por la encía o no escaneado.
  4. Se mide la COINCIDENCIA sobre el escaneo: la distancia de cada punto del scanbody alineado (los de arriba del
     recorte) a la superficie escaneada. `tolerancia_mm` (con su fuente) decide si coincide; sin coincidencia no se
     devuelve un implante usable (`aprueba` falso), como en los CAD de laboratorio.
  5. Si el segundo mejor arranque llega a un giro distinto (más de 15°) con casi el mismo error, el giro no está
     determinado (scanbody casi de revolución o la cara plana no escaneada): se avisa. La plataforma y el eje siguen
     valiendo; el giro no.
"""
from __future__ import annotations

import numpy as np
from distancia import mas_cercano
from scipy.spatial import cKDTree

GIROS = 12
ITERACIONES = 40
MUESTRA_ICP = 3000
MUESTRA_MEDIDA = 6000
#: el clic tiene que caer en la punta: si la superficie ahí se aparta más que esto de la normal media de la zona, es el
#: costado del scanbody (o la encía) y el arranque saldría acostado
CLIC_PUNTA_GRADOS = 45.0


def _rot_eje(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """La rotación mínima que lleva el unitario a al unitario b."""
    v, c = np.cross(a, b), float(a @ b)
    if np.linalg.norm(v) < 1e-12:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0]) if abs(a[0]) < 0.9 else np.diag([-1.0, 1.0, -1.0])
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def _rodrigues(eje: np.ndarray, ang: float) -> np.ndarray:
    e = eje / np.linalg.norm(eje)
    K = np.array([[0, -e[2], e[1]], [e[2], 0, -e[0]], [-e[1], e[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


def _normales_vertice(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def _icp(P, R, t, Q, NQ, arbol, corte):
    """Punto a plano, linealizado (ángulos chicos). Devuelve R, t y el error RMS de los pares a menos de `corte`."""
    rms = np.inf
    for _ in range(ITERACIONES):
        X = P @ R.T + t
        d, j = arbol.query(X)
        ok = d < corte
        if ok.sum() < 12:
            return R, t, np.inf
        x, q, n = X[ok], Q[j[ok]], NQ[j[ok]]
        r = ((x - q) * n).sum(1)
        A = np.c_[np.cross(x, n), n]
        dx = np.linalg.lstsq(A, -r, rcond=None)[0]
        dR = _rodrigues(dx[:3], np.linalg.norm(dx[:3])) if np.linalg.norm(dx[:3]) > 1e-12 else np.eye(3)
        R, t = dR @ R, dR @ t + dx[3:]
        u, _, vt = np.linalg.svd(R)
        R = u @ vt
        rms_n = float(np.sqrt((r ** 2).mean()))
        if abs(rms - rms_n) < 1e-7:
            break
        rms = rms_n
    return R, t, rms


def alinear(V_esc, F_esc, V_sb, F_sb, punto, plataforma: dict, tolerancia_mm: float, fuente_tolerancia: str,
            recorte_mm: float = 0.0, radio_normal_mm: float = 2.0) -> dict:
    """El scanbody `V_sb, F_sb` (marco de su STL) alineado sobre el escaneo `V_esc, F_esc` con un clic en su punta.
    `plataforma` {punto, eje, fuente}: el centro de la plataforma del implante y el eje (hacia la prótesis) en el marco
    del STL del scanbody. Devuelve la plataforma y el eje en el escaneo, el giro, la coincidencia y `aprueba`."""
    f_p = str(plataforma.get("fuente") or "").strip()
    if not f_p:
        raise ValueError("falta de dónde sale la plataforma del implante en el STL del scanbody (fuente): sin eso el "
                         "eje sería una suposición.")
    if not str(fuente_tolerancia or "").strip():
        raise ValueError("falta la fuente de la tolerancia de coincidencia del scanbody.")
    if not 0.01 <= tolerancia_mm <= 0.5:
        raise ValueError(f"tolerancia de coincidencia de {tolerancia_mm} mm: fuera de rango (0,01 a 0,5).")
    V_esc, V_sb = np.asarray(V_esc, float), np.asarray(V_sb, float)
    F_esc, F_sb = np.asarray(F_esc, np.int64), np.asarray(F_sb, np.int64)
    p0 = np.asarray(plataforma["punto"], float)
    e0 = np.asarray(plataforma["eje"], float); e0 /= np.linalg.norm(e0)
    alto = (V_sb - p0) @ e0
    if alto.max() < 2.0:
        raise ValueError("el scanbody mide menos de 2 mm sobre la plataforma por el eje declarado: revisar el eje.")
    if not 0 <= recorte_mm < alto.max() - 1.5:
        raise ValueError(f"recorte de {recorte_mm} mm: deja menos de 1,5 mm de scanbody para alinear.")
    P = V_sb[alto >= recorte_mm]                      # lo que se alinea (arriba del recorte)
    # el ICP con una muestra fija (la coincidencia se mide con otra): con los 76.000 puntos eran 2 minutos
    Pm = P[np.random.default_rng(0).choice(len(P), min(len(P), MUESTRA_ICP), replace=False)]
    punta = V_sb[np.argmax(alto)]
    punto = np.asarray(punto, float)

    # el escaneo cerca del clic (lo que puede ser scanbody, con margen)
    radio = float(np.linalg.norm(V_sb - p0, axis=1).max()) + 2.0
    cerca = np.linalg.norm(V_esc - punto, axis=1) <= radio
    if cerca.sum() < 50:
        raise ValueError("el escaneo casi no tiene puntos cerca del clic: ¿el clic está sobre el scanbody?")
    NQ_all = _normales_vertice(V_esc, F_esc)
    Q, NQ = V_esc[cerca], NQ_all[cerca]
    arbol = cKDTree(Q)
    junto = np.linalg.norm(Q - punto, axis=1) <= radio_normal_mm
    n_clic = NQ[junto].mean(0)
    if np.linalg.norm(n_clic) < 1e-6:
        raise ValueError("la superficie alrededor del clic no tiene una normal definida.")
    n_clic /= np.linalg.norm(n_clic)
    # el «arriba» de la zona: la suma de las normales de sus caras pesadas por área. Los costados del scanbody se anulan
    # entre sí y quedan su punta y la encía (el plano de ajuste no sirve: los vértices del costado lo acuestan)
    Fz = F_esc[cerca[F_esc].all(1)]
    n_zona = np.cross(V_esc[Fz[:, 1]] - V_esc[Fz[:, 0]], V_esc[Fz[:, 2]] - V_esc[Fz[:, 0]]).sum(0)
    n_zona /= max(np.linalg.norm(n_zona), 1e-12)
    if np.degrees(np.arccos(np.clip(n_clic @ n_zona, -1, 1))) > CLIC_PUNTA_GRADOS:
        raise ValueError("el clic cayó en el costado del scanbody (o en la encía), no en su punta: la superficie ahí "
                         f"está a {np.degrees(np.arccos(np.clip(n_clic @ n_zona, -1, 1))):.0f}° del «arriba» de la zona. "
                         "Hacé clic arriba del scanbody.")

    corte = max(1.0, 10 * tolerancia_mm)
    pruebas = []
    R0 = _rot_eje(e0, n_clic)
    for k in range(GIROS):
        R = _rodrigues(n_clic, 2 * np.pi * k / GIROS) @ R0
        t = punto - R @ punta
        R, t, rms = _icp(Pm, R, t, Q, NQ, arbol, corte)
        R, t, rms = _icp(Pm, R, t, Q, NQ, arbol, 3 * tolerancia_mm)   # afinado con pares cercanos
        pruebas.append((rms, R, t))
    pruebas.sort(key=lambda x: x[0])
    rms, R, t = pruebas[0]
    if not np.isfinite(rms):
        return {"aprueba": False, "avisos": ["el scanbody no se pudo apoyar sobre el escaneo en ningún arranque."]}

    # la coincidencia, sobre una muestra fija: la distancia exacta a la SUPERFICIE escaneada (contra vértices sumaría
    # el espaciado del escaneo) sólo para lo que queda a menos de 1 mm; lo más lejos ya no coincide y se queda con la
    # distancia al vértice. Con una pose mala, la exacta de 60.000 puntos lejos llenaba la memoria (más de 20 GB).
    import trimesh
    X = (P[np.random.default_rng(1).choice(len(P), min(len(P), MUESTRA_MEDIDA), replace=False)]) @ R.T + t
    d = arbol.query(X)[0]
    cerca_sup = d < 1.0
    if cerca_sup.any():
        sub = trimesh.Trimesh(V_esc, F_esc[cerca[F_esc].all(1)], process=False)
        d[cerca_sup] = mas_cercano(sub, X[cerca_sup])[1]
    plat = R @ p0 + t
    eje = R @ e0
    ref = np.cross(e0, [1.0, 0, 0] if abs(e0[0]) < 0.9 else [0, 1.0, 0]); ref /= np.linalg.norm(ref)
    avisos = []
    # el giro: otro arranque que llegue a un giro distinto con casi el mismo error = giro no determinado
    def giro_relativo(Ra):
        a, b = R @ ref, Ra @ ref
        return float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))
    ambiguo = [p for p in pruebas[1:] if np.isfinite(p[0]) and p[0] <= rms * 1.15 + 0.005 and giro_relativo(p[1]) > 15]
    if ambiguo:
        avisos.append(f"el giro del scanbody no está determinado: otro giro ({giro_relativo(ambiguo[0][1]):.0f}° de "
                      "diferencia) coincide casi igual. La plataforma y el eje valen; el giro (la cara de "
                      "antirrotación) no.")
    p95 = float(np.percentile(d, 95))
    coincide = p95 <= tolerancia_mm
    if not coincide:
        avisos.append(f"el scanbody no coincide con el escaneo: el 95 % de sus puntos queda a {p95:.3f} mm o menos, más "
                      f"que la tolerancia de {tolerancia_mm} mm. ¿Es el scanbody de este implante?")
    return {"aprueba": bool(coincide), "avisos": avisos,
            "plataforma": plat.tolist(), "eje": (eje / np.linalg.norm(eje)).tolist(),
            "matriz": np.r_[np.c_[R, t], [[0, 0, 0, 1]]].tolist(),
            "giro_determinado": not ambiguo,
            "coincidencia": {"rms_mm": round(rms, 4), "p95_mm": round(p95, 4), "max_mm": round(float(d.max()), 4),
                             "puntos": int(len(X)), "tolerancia_mm": tolerancia_mm, "fuente": fuente_tolerancia},
            "procedencia": {"plataforma": f_p, "recorte_mm": recorte_mm, "arranques": GIROS}}
