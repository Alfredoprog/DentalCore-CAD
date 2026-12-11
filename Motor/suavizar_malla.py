"""Suavizado de la MALLA, no de la mascara.

Hay dos formas de suavizar una superficie sacada de un volumen y no dan lo mismo:

1. Difuminar la mascara binaria antes de marching cubes (lo que hacia `exportar_stl._suavizar`).
   Es una operacion de VOLUMEN: encoge. Una placa osea de 0,5 mm difuminada con sigma de
   1 mm y reumbralizada a 0,5 desaparece. Y las que sobreviven adelgazan.
2. Suavizar la malla ya extraida moviendo sus vertices. No toca el volumen encerrado si se
   hace bien.

Taubin es la forma de hacer (2) bien. El suavizado laplaciano comun encoge sin parar —una
esfera termina en un punto—. Taubin alterna un paso hacia adentro con factor lambda y uno
hacia afuera con factor mu ligeramente mayor en magnitud, y el encogimiento se cancela.

Con lambda=0.5 y mu=-0.53 el volumen se conserva dentro de decimas de porciento, y eso lo
verifica `pruebas/suavizar_malla.py` contra una esfera de volumen conocido.
"""

from __future__ import annotations

import numpy as np


def _laplaciano(vertices: np.ndarray, vecinos_idx: np.ndarray, vecinos_ptr: np.ndarray) -> np.ndarray:
    """Desplazamiento hacia el promedio de los vecinos, por vertice."""
    n = len(vertices)
    suma = np.zeros((n, 3))
    np.add.at(suma, vecinos_ptr, vertices[vecinos_idx])
    cuenta = np.bincount(vecinos_ptr, minlength=n).reshape(-1, 1)
    cuenta[cuenta == 0] = 1
    return suma / cuenta - vertices


def _aristas(caras: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Lista de adyacencia como dos arrays paralelos (origen, destino)."""
    a = np.concatenate([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]])
    a = np.concatenate([a, a[:, ::-1]])
    orden = np.lexsort((a[:, 1], a[:, 0]))
    a = a[orden]
    unico = np.ones(len(a), bool)
    unico[1:] = (a[1:] != a[:-1]).any(axis=1)
    a = a[unico]
    return a[:, 1], a[:, 0]


def taubin(
    vertices: np.ndarray,
    caras: np.ndarray,
    iteraciones: int = 12,
    lam: float = 0.5,
    mu: float = -0.53,
) -> np.ndarray:
    """Suaviza los vertices sin encoger. Devuelve vertices nuevos; las caras no cambian.

    `mu` tiene que ser mayor en magnitud que `lam` y de signo opuesto: es lo que compensa
    el encogimiento. Si se pone mu = -lam la malla se infla.
    """
    v = np.array(vertices, dtype=np.float64, copy=True)
    idx, ptr = _aristas(np.asarray(caras), len(v))
    for i in range(iteraciones):
        v += (lam if i % 2 == 0 else mu) * _laplaciano(v, idx, ptr)
    return v


def volumen_encerrado(vertices: np.ndarray, caras: np.ndarray) -> float:
    """Volumen de la malla cerrada, por el teorema de la divergencia. En mm3."""
    tri = np.asarray(vertices)[np.asarray(caras)]
    return float(np.abs(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()) / 6)


def superficie_desde_grises(
    grises: np.ndarray,
    iso: float,
    espaciado: tuple[float, float, float],
    mascara: np.ndarray | None = None,
    relleno: float | None = None,
):
    """Marching cubes sobre los GRISES, no sobre la mascara binaria.

    La diferencia es sub-voxel. Sobre una mascara binaria el algoritmo solo puede poner la
    superficie a mitad de camino entre dos voxeles, y de ahi salen las terrazas. Sobre los
    grises interpola entre los valores reales y coloca cada vertice donde la densidad cruza
    el iso-valor, que es donde de verdad esta el borde del hueso.

    `mascara` limita a una region ya elegida (por ejemplo la componente conexa que importa):
    lo de afuera se hunde a `relleno`, por debajo del iso, para que no genere superficie.
    """
    from skimage import measure

    g = np.asarray(grises, dtype=np.float32)
    if mascara is not None:
        piso = relleno if relleno is not None else float(g.min())
        g = np.where(mascara, g, piso).astype(np.float32)
    if g.min() >= iso or g.max() <= iso:
        raise ValueError("El iso-valor queda fuera del rango del volumen")
    verts, caras, _, _ = measure.marching_cubes(g, level=iso, spacing=espaciado)
    return verts[:, ::-1], caras          # (z,y,x) → (x,y,z), como exportar_stl


def soldar(vertices: np.ndarray, caras: np.ndarray, decimales: int = 5):
    """Funde vertices coincidentes. Necesario despues de unir bloques.

    Sin soldar, la malla queda partida en las costuras: Taubin no ve a los vecinos del otro
    lado y deja una linea sin suavizar justo donde se unieron los bloques.
    """
    v = np.asarray(vertices)
    clave = np.round(v, decimales)
    _, primero, inverso = np.unique(clave, axis=0, return_index=True, return_inverse=True)
    nuevos = v[primero]
    nc = inverso[np.asarray(caras)]
    # Fuera los triangulos degenerados que puede dejar la fusion.
    ok = (nc[:, 0] != nc[:, 1]) & (nc[:, 1] != nc[:, 2]) & (nc[:, 0] != nc[:, 2])
    return nuevos, nc[ok]


def superficie_por_bloques(
    grises: np.ndarray,
    iso: float,
    espaciado: tuple[float, float, float],
    mascara: np.ndarray | None = None,
    relleno: float | None = None,
    bloque: int = 48,
):
    """Isosuperficie de un volumen que no entra en memoria, por bloques en Z.

    Marching cubes a 0,25 mm sobre un CBCT entero pide varios gigabytes de float32 de una
    sola vez; en una maquina de 16 GB eso termina en swap y no vuelve mas. Cortando en
    losas de `bloque` cortes se procesa lo mismo con una fraccion de la memoria.

    Cada losa se solapa un corte con la siguiente para que los cubos que cruzan el limite se
    calculen una sola vez y la superficie salga continua; despues se sueldan los vertices,
    porque los del plano compartido los genera cada losa por su lado.
    """
    from skimage import measure

    nz = grises.shape[0]
    piso = relleno if relleno is not None else float(np.asarray(grises).min())
    vs, fs, base = [], [], 0
    for a in range(0, nz - 1, bloque):
        b = min(nz, a + bloque + 1)          # +1: el ultimo corte se comparte
        g = np.asarray(grises[a:b], dtype=np.float32)
        if mascara is not None:
            g = np.where(mascara[a:b], g, piso).astype(np.float32)
        if g.min() >= iso or g.max() <= iso:
            continue
        v, f, _, _ = measure.marching_cubes(g, level=iso, spacing=espaciado)
        v[:, 0] += a * espaciado[0]          # la losa arranca en su Z real
        vs.append(v)
        fs.append(f + base)
        base += len(v)
    if not vs:
        raise ValueError("El iso-valor queda fuera del rango del volumen")
    v = np.concatenate(vs)
    f = np.concatenate(fs)
    v, f = soldar(v, f)
    return v[:, ::-1], f                     # (z,y,x) -> (x,y,z)
