"""
DentalCore — Exportación de máscaras 3D a STL
═══════════════════════════════════════════════════════════════════════════

Convierte una segmentación de CBCT en mallas STL, que es lo que el laboratorio
necesita para diseñar y fabricar.

POR QUÉ NO HACE FALTA UN MODELO NUEVO
La malla sale de la máscara con **marching cubes** — un algoritmo clásico, no una
red. Una vez que hay segmentación (DentalSegmentator ya da dientes, mandíbula,
maxilar y conducto dentario, con pesos CC-BY de uso comercial), el STL es geometría.

Es la feature de mejor relación valor/esfuerzo de todo el relevamiento: habilita el
flujo de laboratorio completo sin entrenar nada.

QUÉ SE EXPORTA
Una malla por estructura, no una sola. El laboratorio necesita el diente separado
del hueso, y el conducto dentario aparte para poder verlo dentro del maxilar.

Dependencias: numpy, scikit-image (marching cubes), y opcionalmente scipy para el
suavizado.

Uso:
    from exportar_stl import mascara_a_stl, exportar_estructuras

    stl = mascara_a_stl(mascara_booleana, espaciado=(0.2, 0.2, 0.2))
    open("diente_16.stl", "wb").write(stl)
"""

from __future__ import annotations

import io
import struct
from typing import Iterable, Optional


def _suavizar(mascara, iteraciones: int = 2):
    """Suaviza los escalones del vóxel antes de mallar.

    Sin esto la malla sale con la textura de una escalera: marching cubes es fiel a
    la máscara, y una máscara binaria de 0,2 mm tiene bordes cuadrados. El
    laboratorio necesita una superficie que se pueda fresar o imprimir.

    Se hace con un desenfoque gaussiano suave y un reumbral en 0,5 — barato y no
    encoge el volumen como haría una erosión.
    """
    try:
        from scipy.ndimage import gaussian_filter
    except ImportError:
        return mascara.astype(float)
    a = mascara.astype(float)
    for _ in range(max(0, iteraciones)):
        a = gaussian_filter(a, sigma=0.8)
    return a


def escribir_stl(vertices, caras, nombre: str = "dentalcore") -> bytes:
    """Vértices y caras YA en coordenadas físicas (x, y, z) → STL binario.

    Único punto de escritura del formato. Lo usan tanto `mascara_a_stl` como cualquier
    pipeline que ya tenga la malla (por ejemplo después de simplificar): si hubiera dos
    escritores, uno de los dos se olvidaría del orden de ejes tarde o temprano.
    """
    import numpy as np

    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(caras, dtype=np.int64)
    tri = v[f]                                           # (N, 3, 3)
    v0, v1, v2 = tri[:, 0], tri[:, 1], tri[:, 2]
    normales = np.cross(v1 - v0, v2 - v0)
    largo = np.linalg.norm(normales, axis=1, keepdims=True)
    normales = np.divide(normales, largo, out=np.zeros_like(normales), where=largo > 0)

    buf = io.BytesIO()
    buf.write(nombre.encode("ascii", "ignore")[:80].ljust(80, b"\0"))
    buf.write(struct.pack("<I", len(f)))
    datos = np.hstack([normales, v0, v1, v2]).astype("<f4")
    for fila in datos:
        buf.write(fila.tobytes())
        buf.write(b"\0\0")                               # attribute byte count
    return buf.getvalue()


def mascara_a_stl(
    mascara,
    espaciado: tuple[float, float, float] = (1.0, 1.0, 1.0),
    suavizado: int = 2,
    nombre: str = "dentalcore",
) -> bytes:
    """Máscara booleana 3D → STL binario.

    `espaciado` en mm por vóxel (dz, dy, dx) — sale del DICOM. Sin el espaciado
    correcto la malla sale con las proporciones mal y el laboratorio fabrica una
    pieza del tamaño equivocado, que es peor que no entregar nada.
    """
    import numpy as np
    from skimage import measure

    vol = _suavizar(np.asarray(mascara), suavizado)
    if not vol.any():
        raise ValueError("La máscara está vacía")

    # `spacing` hace que los vértices salgan ya en milímetros.
    verts, faces, _, _ = measure.marching_cubes(vol, level=0.5, spacing=espaciado)

    # ORDEN DE EJES — no es cosmético.
    #
    # marching_cubes devuelve cada vértice en el orden de los ejes del array, que para un
    # volumen DICOM es (z, y, x). Un visor o un CAM lo lee como (x, y, z). Escribirlo tal
    # cual aplica la permutación (x,y,z)→(z,y,x), cuyo determinante es −1: es una REFLEXIÓN,
    # no un giro. El modelo sale ESPEJADO, con izquierda y derecha cambiadas.
    #
    # En un archivo que se manda a fresar o sobre el que se planifica una cirugía, eso
    # significa la pieza 36 donde va la 46. Y no se nota mirando: una arcada espejada se ve
    # como una arcada perfectamente normal.
    # El sentido de giro NO se toca. Medido (ver pruebas/exportar_stl.py): skimage devuelve
    # las caras con las normales apuntando hacia ADENTRO en el marco (z,y,x); al invertir las
    # componentes cambia la mano del sistema y quedan apuntando hacia afuera, que es lo
    # correcto. Invertir además las caras las devolvía hacia adentro.
    verts = verts[:, ::-1]        # (z, y, x) → (x, y, z)

    return escribir_stl(verts, faces, nombre)


def exportar_estructuras(
    etiquetas,
    espaciado: tuple[float, float, float],
    clases: dict[int, str],
    solo: Optional[Iterable[int]] = None,
) -> dict[str, bytes]:
    """Un STL por estructura, a partir de un volumen de etiquetas.

    `etiquetas` es el volumen que devuelve la segmentación (0 = fondo, 1..N = clases).
    `clases` mapea el número de clase a un nombre de archivo.

    Se exporta por separado y no todo junto porque el laboratorio necesita las piezas
    sueltas: el diente para diseñar la corona, la mandíbula para la guía, y el conducto
    dentario aparte para poder verlo DENTRO del hueso sin que quede oculto.
    """
    import numpy as np

    et = np.asarray(etiquetas)
    salida: dict[str, bytes] = {}
    for valor, nombre in clases.items():
        if solo is not None and valor not in solo:
            continue
        m = et == valor
        if not m.any():
            continue
        try:
            salida[f"{nombre}.stl"] = mascara_a_stl(m, espaciado, nombre=nombre)
        except ValueError:
            continue
    return salida


# Clases de DentalSegmentator (pesos CC-BY 4.0, uso comercial permitido).
# Confirmar el orden contra el modelo antes de usar en producción.
CLASES_DENTALSEGMENTATOR = {
    1: "maxilar_superior",
    2: "mandibula",
    3: "dientes_superiores",
    4: "dientes_inferiores",
    5: "conducto_dentario",
}


def stl_por_pieza(etiquetas_dientes, espaciado, piezas: dict[int, int]) -> dict[str, bytes]:
    """Un STL por diente, cuando hay segmentación POR INSTANCIA.

    `piezas` mapea el valor de la etiqueta al número FDI. Es lo que habilita el modelo
    combinado de una sola pieza — el caso del laboratorio que diseña una corona.
    """
    return exportar_estructuras(
        etiquetas_dientes,
        espaciado,
        {valor: f"pieza_{fdi}" for valor, fdi in piezas.items()},
    )
