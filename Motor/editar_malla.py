"""EDITAR LA MALLA A MANO: seleccionar, borrar, quedarse con una parte, separarla, cerrar agujeros, rellenar con un puente y alisar.

PARA QUÉ EXISTE. `sanear_escaneo` repara lo que se puede decidir solo (migas, caras degeneradas, orientación). Lo que
queda es del técnico: un pedazo de lengua o de mejilla pegado al escaneo, una zona que no sirve, un agujero que hay que
cerrar para poder cortar un troquel. Es el editor de mallas que trae todo CAD de laboratorio; el enfoque (seleccionar
por polígono o por pedazo, y después actuar) sale del estudio de flujos de laboratorio, sin sus valores.

LA SELECCIÓN VIAJA COMO POLÍGONO, NO COMO CARAS. Lo que el navegador dibuja es la copia Draco, que reordena vértices y
caras: un índice de allá no es el mismo triángulo acá. Viaja el polígono en coordenadas de pantalla normalizadas
(−1..1) y la matriz que lleva la malla de trabajo a esa pantalla (proyección × vista × mundo), y la selección se hace
sobre la malla de trabajo.

LO QUE SE SELECCIONA ES LO QUE SE VE. Un polígono dibujado sobre la cara vestibular no puede llevarse la lingual de
atrás: borrar eso se descubre recién al imprimir. Por eso, con `solo_visible`, entra una cara si (a) mira hacia la
cámara y (b) no está tapada: se proyectan los vértices a una grilla y en cada celda se queda la profundidad más cercana
(un z-buffer por puntos); un vértice más de `tolerancia` atrás de esa profundidad está tapado. La celda mide dos
aristas medias proyectadas: más chica deja celdas sin vértice y algo tapado se cuela; más grande junta paredes
distintas.

EL BORDE DEL ESCANEO NO SE CIERRA. Como en `reparar_malla.tapar_agujeros`: el lazo de borde más largo es hasta dónde
llegó el escáner, y cerrarlo inventa superficie que nadie midió.
"""
from __future__ import annotations

import numpy as np

from reparar_malla import _lazos_de_borde, _orejas


def _proyectar(V: np.ndarray, matriz) -> tuple[np.ndarray, np.ndarray]:
    """Los vértices en pantalla normalizada (x, y en −1..1) y su profundidad (w de la cámara: mayor = más lejos).
    `matriz`: 4×4 en el orden de three.js (`Matrix4.elements`, por columnas) o como lista de filas si es 4×4 anidada."""
    M = np.asarray(matriz, float)
    M = M.reshape(4, 4).T if M.ndim == 1 else M
    h = np.c_[V, np.ones(len(V))] @ M.T
    w = h[:, 3]
    return h[:, :2] / np.where(np.abs(w) < 1e-12, 1e-12, w)[:, None], w


def _adentro(P: np.ndarray, poligono: np.ndarray) -> np.ndarray:
    """Puntos 2D dentro del polígono cerrado, por paridad de cruces."""
    a, b = poligono, np.roll(poligono, -1, axis=0)
    adentro = np.zeros(len(P), bool)
    for (x1, y1), (x2, y2) in zip(a, b):
        cruza = (y1 > P[:, 1]) != (y2 > P[:, 1])
        xc = x1 + (P[:, 1] - y1) * (x2 - x1) / ((y2 - y1) if y2 != y1 else 1e-12)
        adentro ^= cruza & (P[:, 0] < xc)
    return adentro


def seleccionar_poligono(V, F, poligono, matriz, solo_visible: bool = True, tolerancia_mm: float = 0.3) -> np.ndarray:
    """Máscara de caras dentro del polígono. Una cara entra si sus tres vértices caen adentro y, con `solo_visible`,
    si mira a la cámara y no la tapa otra superficie (ver el encabezado)."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    poligono = np.asarray(poligono, float)
    if len(poligono) < 3:
        raise ValueError("el polígono necesita al menos tres puntos")
    P, w = _proyectar(V, matriz)
    delante = w > 0
    dentro_v = delante & _adentro(P, poligono)
    if solo_visible and dentro_v.any():
        # (b) el z-buffer por puntos, sólo sobre lo que cae en el polígono
        M = np.asarray(matriz, float)
        M = M.reshape(4, 4).T if M.ndim == 1 else M
        e = np.linalg.norm(V[F[:, 1]] - V[F[:, 0]], axis=1)
        arista = float(np.median(e))
        # cuánto mide una arista en pantalla normalizada a la profundidad típica: la escala de x (M[0,0..2]) / w
        escala = float(np.linalg.norm(M[0, :3]))
        idx = np.nonzero(dentro_v)[0]
        celda = max(2.0 * arista * escala / float(np.median(w[idx])), 1e-6)
        ij = np.floor(P[idx] / celda).astype(np.int64)
        ij -= ij.min(0)
        clave = ij[:, 0] * (int(ij[:, 1].max()) + 1) + ij[:, 1]
        cerca = np.full(int(clave.max()) + 1, np.inf)
        np.minimum.at(cerca, clave, w[idx])
        # La misma superficie inclinada respecto de la vista cambia de profundidad dentro de una celda: celda × tan θ
        # (θ entre la normal y el eje de la vista). Sin eso, cerca del horizonte de una esfera la mitad de lo visible
        # salía «tapado» (20 % del área contra 44 %). La inclinación se acota en 84° (tan ≤ 10).
        Nf = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        Nv = np.zeros_like(V)
        for k in range(3):
            np.add.at(Nv, F[:, k], Nf)
        Nv /= np.maximum(np.linalg.norm(Nv, axis=1, keepdims=True), 1e-12)
        eje = M[3, :3] / max(np.linalg.norm(M[3, :3]), 1e-12)
        cos = np.clip(np.abs(Nv[idx] @ eje), 0.1, 1.0)
        holgura = tolerancia_mm + 2.0 * arista * np.sqrt(1 - cos ** 2) / cos
        # `tolerancia_mm` en la profundidad de la cámara: w es distancia a lo largo del eje de la vista, en mm
        tapado = w[idx] > cerca[clave] + holgura
        dentro_v[idx[tapado]] = False
    sel = dentro_v[F].all(1)
    if solo_visible:
        # (a) mira a la cámara: la normal de la cara contra la dirección hacia la cámara. En pantalla, el área con signo
        # de la cara proyectada es positiva si va antihoraria vista desde la cámara (three.js: frente = antihoraria)
        A, B, C = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
        area = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
        sel &= area > 0
    return sel


def _componentes(F: np.ndarray, n: int) -> np.ndarray:
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    return connected_components(g, directed=False)[1]


def seleccionar_componente(V, F, punto) -> np.ndarray:
    """Máscara de las caras del pedazo suelto al que pertenece el vértice más cercano a `punto` (una isla de un clic)."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    etiqueta = _componentes(F, len(V))
    usados = np.unique(F)
    k = usados[int(np.argmin(np.linalg.norm(V[usados] - np.asarray(punto, float), axis=1)))]
    return etiqueta[F[:, 0]] == etiqueta[k]


def pedazos_chicos(V, F, max_caras: int) -> np.ndarray:
    """Máscara de las caras de los pedazos sueltos de menos de `max_caras` triángulos. El pedazo más grande nunca entra
    (es la arcada). Sirve para lo que deja un polígono sobre una zona con retenciones: las paredes que no miraban a la
    cámara no se marcan y quedan como islas."""
    F = np.asarray(F, np.int64)
    etiqueta = _componentes(F, len(V))[F[:, 0]]
    cuenta = np.bincount(etiqueta)
    chico = cuenta < max_caras
    chico[int(np.argmax(cuenta))] = False
    return chico[etiqueta]


def _compactar(V, F):
    usados = np.unique(F)
    nuevo = np.full(len(V), -1, np.int64)
    nuevo[usados] = np.arange(len(usados))
    return V[usados], nuevo[F]


def quedarse(V, F, mascara) -> tuple[np.ndarray, np.ndarray]:
    """Las caras de `mascara`, sin los vértices que quedaron sueltos."""
    m = np.asarray(mascara, bool)
    if not m.any():
        raise ValueError("no queda ninguna cara")
    return _compactar(np.asarray(V, float), np.asarray(F, np.int64)[m])


def alisar(V, F, mascara, iteraciones: int) -> tuple[np.ndarray, dict]:
    """Taubin (`suavizar_malla`) sólo sobre lo marcado: el pincel de alisar del editor.

    Se mueven los vértices cuyas caras están TODAS marcadas; los del contorno de la selección y los del borde del
    escaneo quedan quietos, así lo alisado empalma con lo de alrededor sin escalón y el borde no se encoge. Taubin y no
    laplaciano: el laplaciano achica lo que alisa (una esfera termina en un punto) y el técnico vería la zona hundirse.
    Devuelve los vértices nuevos (las caras no cambian) y cuánto se movió lo que se movió."""
    from suavizar_malla import _aristas, _laplaciano

    if not 1 <= int(iteraciones) <= 100:
        raise ValueError("las pasadas de alisado van de 1 a 100")
    V = np.asarray(V, float); F = np.asarray(F, np.int64); m = np.asarray(mascara, bool)
    if not m.any():
        raise ValueError("la selección está vacía: no se tocó nada")
    quieto = np.zeros(len(V), bool)
    quieto[F[~m].ravel()] = True
    for lazo in _lazos_de_borde(F, len(V)):
        quieto[lazo] = True
    mover = np.zeros(len(V), bool)
    mover[F[m].ravel()] = True
    mover &= ~quieto
    if not mover.any():
        raise ValueError("la selección es tan angosta que no tiene vértices adentro: marcá una zona más ancha")
    # el laplaciano sobre las caras marcadas: un vértice de adentro sólo tiene vecinos de la selección
    idx, ptr = _aristas(F[m], len(V))
    v = V.copy()
    for i in range(int(iteraciones)):
        d = _laplaciano(v, idx, ptr)
        v[mover] += (0.5 if i % 2 == 0 else -0.53) * d[mover]
    dist = np.linalg.norm(v[mover] - V[mover], axis=1)
    return v, {"vertices_movidos": int(mover.sum()), "movimiento_max_mm": round(float(dist.max()), 4),
               "movimiento_medio_mm": round(float(dist.mean()), 4), "pasadas": int(iteraciones)}


#: un clic tiene que caer a esta distancia del borde para engancharse a él (lo que está más lejos no es un borde)
ENGANCHE_MM = 1.0


def puente(V, F, punto_a, punto_b, curva=None) -> tuple[np.ndarray, np.ndarray, dict]:
    """Rellenar un hueco con un puente: dos clics sobre el MISMO borde (el del escaneo o un agujero) y se cierra el
    tramo más corto entre ellos con la cuerda recta como borde nuevo, o con la `curva` dibujada (puntos de A hacia B,
    sin A ni B): sus puntos se suman a la malla y quedan como el borde nuevo. Para lo que `cerrar_agujeros` no hace por
    diseño: una muesca o una mordida en el borde del escaneo (cerrar el borde entero inventaría superficie), o un
    agujero grande que conviene cerrar de a partes. El resto del borde queda abierto."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    lazos = _lazos_de_borde(F, len(V))
    if not lazos:
        raise ValueError("la malla no tiene bordes: no hay hueco que rellenar")
    de_lazo = np.concatenate([np.full(len(l), i) for i, l in enumerate(lazos)])
    vert = np.concatenate([np.asarray(l, np.int64) for l in lazos])
    elegidos = []
    for p in (punto_a, punto_b):
        d = np.linalg.norm(V[vert] - np.asarray(p, float), axis=1)
        k = int(np.argmin(d))
        if d[k] > ENGANCHE_MM:
            raise ValueError(f"un clic quedó a {d[k]:.2f} mm del borde más cercano (más de {ENGANCHE_MM} mm): "
                             "el puente va de un punto del borde a otro")
        elegidos.append((int(de_lazo[k]), int(vert[k]), float(d[k])))
    (la, va, da), (lb, vb, db) = elegidos
    if la != lb:
        raise ValueError("los dos clics caen en bordes distintos: el puente une dos puntos del mismo borde")
    if va == vb:
        raise ValueError("los dos clics se engancharon al mismo punto del borde")
    lazo = [int(x) for x in lazos[la]]
    i, j = lazo.index(va), lazo.index(vb)
    tramos = [lazo[i:j + 1] if i < j else lazo[i:] + lazo[:j + 1],
              lazo[j:i + 1] if j < i else lazo[j:] + lazo[:i + 1]]
    largo = lambda t: float(np.linalg.norm(np.diff(V[t], axis=0), axis=1).sum())
    tramo = min(tramos, key=largo)
    if len(tramo) < 3:
        raise ValueError("los dos puntos son vecinos en el borde: no hay hueco entre ellos")
    nuevos = np.zeros((0, 3))
    if curva is not None and len(curva):
        nuevos = np.asarray(curva, float).reshape(-1, 3)
        if np.linalg.norm(V[tramo] - nuevos[:, None], axis=2).min() < 1e-6:
            raise ValueError("un punto de la curva cae sobre el borde: la curva va por el hueco, entre A y B")
        # el lazo del parche: el tramo de borde y la curva de vuelta, de su último vértice al primero
        idx_n = list(range(len(V), len(V) + len(nuevos)))
        V = np.vstack([V, nuevos])
        tramo = tramo + (idx_n[::-1] if tramo[0] == va else idx_n)
    parche = np.asarray(_orejas(V, F, tramo), np.int64)
    # orientado como la malla (como en `cerrar_agujeros`): la arista de borde (a, b) va en el sentido de su cara y el
    # parche tiene que recorrerla al revés
    n = len(V)
    dirigidas = set((F[:, [0, 1, 2]] * n + F[:, [1, 2, 0]]).ravel().tolist())
    a_, b_ = (tramo[0], tramo[1]) if tramo[0] * n + tramo[1] in dirigidas else (tramo[1], tramo[0])
    if a_ * n + b_ in set((parche[:, [0, 1, 2]] * n + parche[:, [1, 2, 0]]).ravel().tolist()):
        parche = parche[:, ::-1]
    A, B, C = V[parche[:, 0]], V[parche[:, 1]], V[parche[:, 2]]
    F2 = np.vstack([F, parche])
    return V, F2, {"tramo_vertices": len(tramo) - len(nuevos), "curva_puntos": len(nuevos),
                   "tramo_mm": round(largo(tramo[:len(tramo) - len(nuevos)]), 3),
                   "cuerda_mm": round(float(np.linalg.norm(V[va] - V[vb])), 3),
                   "area_parche_mm2": round(float(0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1).sum()), 4),
                   "enganche_mm": [round(da, 3), round(db, 3)],
                   "lazos_antes": len(lazos), "lazos_despues": len(_lazos_de_borde(F2, len(V)))}


def _resumen_lazo(V, lazo) -> dict:
    Q = V[lazo]
    c = Q.mean(0)
    return {"vertices": len(lazo), "perimetro_mm": float(np.linalg.norm(Q - np.roll(Q, -1, 0), axis=1).sum()),
            "diametro_mm": float(2 * np.linalg.norm(Q - c, axis=1).max()), "centro": c.tolist()}


def cerrar_agujeros(V, F, mascara=None, max_diametro_mm: float | None = None) -> tuple[np.ndarray, np.ndarray, dict]:
    """Cierra agujeros con un parche por orejas (`reparar_malla._orejas`), nunca el borde del escaneo (el lazo más
    largo). Con `mascara`: los agujeros cuyo borde cae en lo seleccionado (al menos la mitad de sus vértices). Sin ella:
    los de diámetro hasta `max_diametro_mm`, que entonces es obligatorio: qué es «un agujero chico» lo decide quien
    edita, no un valor por defecto."""
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    if mascara is None and (max_diametro_mm is None or max_diametro_mm <= 0):
        raise ValueError("sin selección hace falta el diámetro máximo de los agujeros a cerrar (mm)")
    lazos = _lazos_de_borde(F, len(V))
    if not lazos:
        return V, F, {"cerrados": [], "no_cerrados": [], "lazos_antes": 0, "lazos_despues": 0}
    mayor = max(range(len(lazos)), key=lambda i: len(lazos[i]))
    marcados = np.zeros(len(V), bool)
    if mascara is not None:
        marcados[np.unique(F[np.asarray(mascara, bool)])] = True
    nuevas, cerrados, quedan = [], [], []
    dirigidas = set((F[:, [0, 1, 2]] * len(V) + F[:, [1, 2, 0]]).ravel().tolist())
    for i, lazo in enumerate(lazos):
        r = _resumen_lazo(V, lazo)
        if i == mayor:
            r["motivo"] = "es el borde del escaneo (el lazo más largo): cerrarlo inventa superficie"
            quedan.append(r)
            continue
        elige = marcados[lazo].mean() >= 0.5 if mascara is not None else r["diametro_mm"] <= max_diametro_mm
        if not elige:
            r["motivo"] = "fuera de la selección" if mascara is not None else "más grande que el diámetro pedido"
            quedan.append(r)
            continue
        parche = np.asarray(_orejas(V, F, lazo), np.int64)
        # orientado como la malla: la arista de borde (a, b) va en el sentido de su cara; el parche la recorre al revés
        n = len(V)
        a_, b_ = (lazo[0], lazo[1]) if lazo[0] * n + lazo[1] in dirigidas else (lazo[1], lazo[0])
        del_parche = set((parche[:, [0, 1, 2]] * n + parche[:, [1, 2, 0]]).ravel().tolist())
        if a_ * n + b_ in del_parche:
            parche = parche[:, ::-1]
        A, B, C = V[parche[:, 0]], V[parche[:, 1]], V[parche[:, 2]]
        r["area_parche_mm2"] = float(0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1).sum())
        nuevas.append(parche)
        cerrados.append(r)
    if nuevas:
        F = np.vstack([F, *nuevas])
    return V, F, {"cerrados": cerrados, "no_cerrados": quedan, "lazos_antes": len(lazos),
                  "lazos_despues": len(_lazos_de_borde(F, len(V)))}
