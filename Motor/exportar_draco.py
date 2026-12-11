"""Compresion de mallas con Draco, con la perdida MEDIDA.

Draco no es compresion sin perdida: **cuantiza las posiciones**. Con N bits reparte el
volumen envolvente en 2^N pasos por eje, y cada vertice se corre al paso mas cercano. Para
un maxilar de 100 mm y 14 bits eso es 100/16384 = 0,006 mm, despreciable. Con 10 bits es
0,1 mm, que es exactamente toda la tolerancia del conducto dentario.

O sea: elegir mal los bits de cuantizacion tira por la borda el trabajo de
`simplificar_malla.py`. La malla se simplifico cuidando 0,1 mm y despues el compresor la
mueve 0,1 mm mas, en silencio y sin que nadie lo informe.

Por eso aca no se fija una cantidad de bits: se pide una tolerancia en milimetros, se prueba
de menos a mas bits, se DECODIFICA y se mide el error real contra la malla original, y se
devuelve el primero que entra. El error medido incluye lo que aporto Draco.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Comprimida:
    datos: bytes
    bits: int
    #: Error total medido contra la malla que se le paso, en mm (incluye la cuantizacion).
    error_max_mm: float
    error_p95_mm: float
    bytes_original_stl: int

    @property
    def factor(self) -> float:
        return self.bytes_original_stl / max(1, len(self.datos))


def codificar(
    vertices: np.ndarray,
    caras: np.ndarray,
    tolerancia_mm: float,
    bits_candidatos: tuple[int, ...] = (10, 11, 12, 14, 16),
    muestras: int = 6000,
    referencia: tuple[np.ndarray, np.ndarray] | None = None,
    colores: np.ndarray | None = None,
) -> Comprimida:
    """Comprime con la menor cantidad de bits que respete `tolerancia_mm`.

    Se prueba de menos a mas: el primero que entra gana, porque menos bits es menos bytes.
    Si ninguno entra —no deberia pasar, 16 bits da micrones— se devuelve el de mas bits y el
    error medido, para que quien llame decida.

    `referencia` es contra que se mide. Lo normal es pasarle la malla ORIGINAL, la que salio
    de marching cubes antes de simplificar, para que el error informado sea el TOTAL de la
    cadena: simplificacion mas cuantizacion. Los errores se acumulan, y presupuestarlos por
    separado deja pasar el doble de lo que se creia.

    `colores` (uint8, N×3, uno por vertice) viaja como atributo de color: es para ver, no se mide.
    """
    import DracoPy

    from simplificar_malla import error_contra

    v = np.ascontiguousarray(vertices, dtype=np.float32)
    f = np.ascontiguousarray(caras, dtype=np.uint32)
    stl_bytes = 84 + len(f) * 50

    ultimo = None
    for bits in bits_candidatos:
        datos = DracoPy.encode(v, f, quantization_bits=bits, compression_level=10,
                               colors=None if colores is None else np.ascontiguousarray(colores[:, :3], np.uint8))
        m = DracoPy.decode(datos)
        dv = np.asarray(m.points, dtype=np.float64)
        df = np.asarray(m.faces, dtype=np.int64)
        rv, rf = referencia if referencia is not None else (vertices, caras)
        mx, p95, _ = error_contra(rv, rf, dv, df, muestras)
        ultimo = Comprimida(datos, bits, mx, p95, stl_bytes)
        if mx <= tolerancia_mm:
            return ultimo
    assert ultimo is not None
    return ultimo
