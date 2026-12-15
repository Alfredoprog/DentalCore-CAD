"""MIRAR: una imagen de lo que hay, para quien no tiene la pantalla (el asistente del chat).

Proyección ortográfica —sin perspectiva, así un milímetro mide lo mismo en toda la imagen y `mm_por_px` vale para
medir a ojo— de una o varias mallas, cada una con su color, y líneas encima (un margen). Sólo numpy: el Motor
congelado no lleva OpenGL ni una ventana.

Cómo se pinta: cada triángulo se muestrea con una grilla regular a lo largo de los dos lados que salen de su ángulo
mayor (≥ 60°), cada uno dividido en pasos de menos de medio píxel en pantalla: la celda mide menos de un píxel, y un
triángulo largo y fino cuesta puntos en proporción a su área, no a su largo al cuadrado. El tercer lado se muestrea
aparte, con el mismo paso: la grilla puede quedarse a un paso de él. De cada píxel queda el punto más cercano a quien
mira. Al azar no alcanza: con tres puntos por píxel, uno de cada veinte queda sin un punto
de la cara de adelante (e⁻³) y lo pinta la de atrás, un moteado que en un triángulo grande se ve. Las caras se
iluminan por las dos caras: un escaneo no siempre trae el bobinado bien, y una cara negra por eso mentiría sobre la
forma.

Es para mirar, no para medir: ninguna decisión sale de acá. Lo medido lo dicen las operaciones del Motor.
"""
from __future__ import annotations

import struct
import zlib

import numpy as np

FONDO = (23, 42, 85)
COLORES = {
    "escaneo": (200, 196, 188),
    "pieza": (243, 236, 223),
    "antagonista": (150, 170, 205),
    "linea": (250, 200, 60),
}
PASOS_POR_PX = 2.0
TAPADA_MM = 0.3  # una línea más de esto detrás de lo que se ve en su píxel (más 2 px) va apagada: un margen está SOBRE la
# superficie, y en una pared casi de canto la profundidad cambia mucho dentro de un mismo píxel
MAX_MUESTRAS = 8_000_000


def _unitario(v) -> np.ndarray:
    v = np.asarray(v, float).reshape(3)
    n = float(np.linalg.norm(v))
    if not np.isfinite(n) or n < 1e-9:
        raise ValueError(f"la dirección {v.tolist()} no sirve: tiene que ser un vector no nulo")
    return v / n


def base_de_vista(desde, arriba=None) -> np.ndarray:
    """Filas: derecha, arriba y hacia quien mira (`desde`). Si `arriba` no se da o es paralelo a `desde`, se toma el
    eje del mundo menos alineado con la vista."""
    z = _unitario(desde)
    if arriba is not None:
        y0 = np.asarray(arriba, float).reshape(3)
        if np.linalg.norm(np.cross(y0, z)) < 1e-6 * max(1e-9, float(np.linalg.norm(y0))):
            arriba = None
    if arriba is None:
        y0 = np.eye(3)[int(np.argmin(np.abs(z)))]
    x = np.cross(y0, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.vstack([x, y, z])


def pintar(capas, desde, arriba=None, lineas=(), encuadre=None, px: int = 768, margen_px: int = 24) -> dict:
    """`capas`: [(V, F, rgb)]. `lineas`: [(puntos (n, 3), rgb)], encima de todo. `encuadre`: puntos (m, 3) que
    tienen que entrar en la imagen (si falta, todas las capas). Devuelve la imagen (alto, ancho, 3) uint8 y
    `mm_por_px`, `centro` y la base de la vista."""
    if not capas:
        raise ValueError("no hay nada para mirar: hace falta al menos una malla")
    px = int(px)
    if not 64 <= px <= 2048:
        raise ValueError(f"tamaño {px} px fuera de 64–2048")
    B = base_de_vista(desde, arriba)
    todos = np.vstack([np.asarray(V, float) for V, _, _ in capas])
    caja = np.asarray(encuadre, float).reshape(-1, 3) if encuadre is not None else todos
    q = caja @ B[:2].T
    centro2 = (q.min(0) + q.max(0)) / 2
    lado = float(max(np.ptp(q[:, 0]), np.ptp(q[:, 1]), 1e-3))
    escala = (px - 2 * margen_px) / lado  # px por mm
    centro = centro2[0] * B[0] + centro2[1] * B[1] + float((caja @ B[2]).mean()) * B[2]

    def a_pantalla(P):
        R = (np.asarray(P, float) - centro) @ B.T
        return np.c_[px / 2 + R[:, 0] * escala, px / 2 - R[:, 1] * escala, R[:, 2]]

    luz = _unitario([0.35, 0.5, 1.0])
    xs, ys, zs, cols = [], [], [], []
    pantallas = []
    for V, F, rgb in capas:
        V = np.asarray(V, float)
        F = np.asarray(F, np.int64)
        if len(F) == 0:
            continue
        n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        nn = np.linalg.norm(n, axis=1)
        sana = nn > 1e-12  # una cara de área cero no tiene superficie ni normal: pintada saldría una raya oscura
        F, n, nn = F[sana], n[sana], nn[sana]
        if len(F) == 0:
            continue
        S = a_pantalla(V)
        T = S[F]  # (caras, 3, 3)
        # el vértice del ángulo mayor (el opuesto al lado más largo) va primero
        largo = np.stack([np.hypot(*(T[:, 2] - T[:, 1])[:, :2].T), np.hypot(*(T[:, 0] - T[:, 2])[:, :2].T),
                          np.hypot(*(T[:, 1] - T[:, 0])[:, :2].T)], axis=1)
        k = np.argmax(largo, axis=1)
        orden = np.stack([k, (k + 1) % 3, (k + 2) % 3], axis=1)
        T = np.take_along_axis(T, orden[:, :, None], axis=1)
        n = (n @ B.T) / nn[:, None]
        tono = 0.22 + 0.5 * np.abs(n @ luz) + 0.28 * np.abs(n[:, 2])
        d1 = np.ceil(np.hypot(*(T[:, 1] - T[:, 0])[:, :2].T) * PASOS_POR_PX)
        d2 = np.ceil(np.hypot(*(T[:, 2] - T[:, 0])[:, :2].T) * PASOS_POR_PX)
        pantallas.append((T, d1, d2, np.clip(tono, 0, 1)[:, None] * np.asarray(rgb, float)))
    total = sum(float(((d1 + 1) * (d2 + 1) / 2 + d1 + d2).sum()) for _, d1, d2, _ in pantallas)
    reduccion = min(1.0, float(np.sqrt(MAX_MUESTRAS / max(total, 1.0))))
    for T, d1, d2, color in pantallas:
        d1 = np.maximum(1, np.floor(d1 * reduccion)).astype(np.int64)
        d2 = np.maximum(1, np.floor(d2 * reduccion)).astype(np.int64)
        # que d2 sea el menor: se recorre j = 0…d2 y, para cada j, i = 0…d1·(1 − j/d2), todo el lote junto
        cambio = d2 > d1
        T[cambio] = T[cambio][:, [0, 2, 1]]
        d1, d2 = np.where(cambio, d2, d1), np.where(cambio, d1, d2)
        u, w = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
        for jj in range(int(d2.max()) + 1):
            sel = np.flatnonzero(d2 >= jj)
            cuenta = np.floor(d1[sel] * (1 - jj / d2[sel]) + 1e-9).astype(np.int64) + 1
            cara = np.repeat(sel, cuenta)
            ii = np.arange(len(cara)) - np.repeat(np.cumsum(cuenta) - cuenta, cuenta)
            P = T[cara, 0] + (ii / d1[cara])[:, None] * u[cara] + (jj / d2[cara])[:, None] * w[cara]
            xs.append(P[:, 0]); ys.append(P[:, 1]); zs.append(P[:, 2]); cols.append(color[cara])
        # el lado largo (b–c) también: la grilla puede quedarse a un paso de él, y entre dos agujas vecinas eso abre
        # una rendija por donde se ve lo de atrás
        d3 = np.maximum(1, np.ceil(np.hypot(*(T[:, 2] - T[:, 1])[:, :2].T) * PASOS_POR_PX * reduccion)).astype(np.int64)
        cara = np.repeat(np.arange(len(T)), d3 + 1)
        t = (np.arange(len(cara)) - np.repeat(np.cumsum(d3 + 1) - (d3 + 1), d3 + 1)) / d3[cara]
        P = T[cara, 1] + t[:, None] * (T[cara, 2] - T[cara, 1])
        xs.append(P[:, 0]); ys.append(P[:, 1]); zs.append(P[:, 2]); cols.append(color[cara])
    x = np.floor(np.concatenate(xs)).astype(np.int64)
    y = np.floor(np.concatenate(ys)).astype(np.int64)
    z = np.concatenate(zs)
    col = np.concatenate(cols)
    dentro = (x >= 0) & (x < px) & (y >= 0) & (y < px)
    idx = (y * px + x)[dentro]
    z, col = z[dentro], col[dentro]
    orden = np.lexsort((-z, idx))  # por píxel, el más cercano primero
    idx, col, z = idx[orden], col[orden], z[orden]
    primero = np.r_[True, idx[1:] != idx[:-1]]
    img = np.empty((px * px, 3), float)
    img[:] = FONDO
    lleno = np.zeros(px * px, bool)
    img[idx[primero]] = col[primero]
    lleno[idx[primero]] = True
    hondo = np.full(px * px, -np.inf)  # la profundidad de lo que se ve en cada píxel (mayor = más cerca)
    hondo[idx[primero]] = z[primero]
    img, lleno = _tapar_agujeros(img.reshape(px, px, 3), lleno.reshape(px, px))
    for puntos, rgb in lineas:
        _linea(img, a_pantalla(np.asarray(puntos, float).reshape(-1, 3)), rgb, px, hondo.reshape(px, px),
               TAPADA_MM + 2 / escala)
    return {"imagen": np.clip(img, 0, 255).astype(np.uint8), "mm_por_px": 1.0 / escala, "centro": centro.tolist(),
            "derecha": B[0].tolist(), "arriba": B[1].tolist(), "desde": B[2].tolist(),
            "cubierto": float(lleno.mean())}


def _tapar_agujeros(img, lleno):
    """Un píxel vacío rodeado de llenos (6 de 8 vecinos) es un hueco del muestreo, no del objeto: toma el promedio."""
    px = img.shape[0]
    suma = np.zeros_like(img)
    cuenta = np.zeros(lleno.shape, int)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == dy == 0:
                continue
            m = np.zeros_like(lleno)
            m[max(0, dy):px + min(0, dy), max(0, dx):px + min(0, dx)] = lleno[max(0, -dy):px + min(0, -dy), max(0, -dx):px + min(0, -dx)]
            s = np.zeros_like(img)
            s[max(0, dy):px + min(0, dy), max(0, dx):px + min(0, dx)] = img[max(0, -dy):px + min(0, -dy), max(0, -dx):px + min(0, -dx)]
            suma += s * m[..., None]
            cuenta += m
    hueco = ~lleno & (cuenta >= 6)
    img = img.copy()
    img[hueco] = suma[hueco] / cuenta[hueco][:, None]
    return img, lleno | hueco


def _linea(img, S, rgb, px, hondo, tolerancia_mm, grosor=1):
    """La línea encima de todo, pero lo que pasa por detrás de una superficie va apagado: un margen que rodea la pieza
    no se ve entero desde ningún lado, y dibujado parejo diría que sí. Se marca primero y se pinta una vez: mezclar en
    cada pasada acumularía la mezcla hasta el color pleno."""
    if len(S) < 2:
        return
    vista = np.zeros(img.shape[:2], bool)
    tapada_px = np.zeros(img.shape[:2], bool)
    for p, q in zip(S[:-1], S[1:]):
        n = int(np.ceil(np.hypot(*(q[:2] - p[:2])) * 2)) + 1
        Q = p + np.linspace(0, 1, n)[:, None] * (q - p)
        x0 = np.floor(Q[:, 0]).astype(int)
        y0 = np.floor(Q[:, 1]).astype(int)
        ok0 = (x0 >= 0) & (x0 < px) & (y0 >= 0) & (y0 < px)
        tapada = np.zeros(len(Q), bool)
        tapada[ok0] = Q[ok0, 2] < hondo[y0[ok0], x0[ok0]] - tolerancia_mm
        for dx in range(-grosor, grosor + 1):
            for dy in range(-grosor, grosor + 1):
                x, y = x0 + dx, y0 + dy
                ok = (x >= 0) & (x < px) & (y >= 0) & (y < px)
                vista[y[ok & ~tapada], x[ok & ~tapada]] = True
                tapada_px[y[ok & tapada], x[ok & tapada]] = True
    rgb = np.asarray(rgb, float)
    solo_tapada = tapada_px & ~vista
    img[solo_tapada] = 0.65 * img[solo_tapada] + 0.35 * rgb
    img[vista] = rgb


def png(img: np.ndarray) -> bytes:
    """PNG RGB de 8 bits, con la librería estándar."""
    alto, ancho, _ = img.shape
    filas = b"".join(b"\x00" + img[i].tobytes() for i in range(alto))

    def trozo(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
            + trozo(b"IDAT", zlib.compress(filas, 6)) + trozo(b"IEND", b""))
