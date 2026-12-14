"""DE LA CORONA ADAPTADA AL SÓLIDO FABRICABLE: voxelizar y recortar por el margen.

POR QUÉ SOBRE VÓXELES Y NO CON BOOLEANAS DE MALLAS. Es la misma razón que ya está escrita en
`guia_quirurgica.py`: las booleanas de mallas fallan justo donde hay superficies casi
tangentes ―y el contacto entre una corona y su preparación es tangente en todo el margen― y
producen agujeros o autointersecciones que después la impresora no puede imprimir. En una
grilla, recortar, engrosar y unir son operaciones exactas sobre conjuntos, sin casos
degenerados. Se malla una sola vez, al final.

POR QUÉ 0,05 mm, MEDIDO. La objeción evidente a los vóxeles es la resolución: el margen tiene
una tolerancia de 200 µm y una grilla suena gruesa. Se midió el viaje de ida y vuelta
―voxelizar y volver a mallar― sobre la corona 16:

    paso      grilla          memoria   medio    p95      MÁXIMO   volumen
    0,100 mm  (111,120,98)      1,3 MB   69 µm   151 µm   202 µm   +4,2 %   ← SE PASA
    0,075 mm  (147,157,129)     3,0 MB   51 µm   114 µm   152 µm   +3,1 %
    0,050 mm  (217,232,189)     9,5 MB   34 µm    76 µm   101 µm   +2,1 %   ← el elegido
    0,040 mm  (268,288,235)    18,1 MB   27 µm    60 µm    81 µm   +1,7 %

**El primer plan decía 0,1 mm y estaba mal.** Ahí el peor punto llega a 202 µm, o sea que la
grilla sola se come el presupuesto entero y no queda nada para el suavizado, la
simplificación ni la impresora. A 0,05 mm el máximo es 101 µm ―la mitad― y cuesta 9,5 MB,
que no es nada.

**La resolución deja de ser un problema porque la grilla es LOCAL**: una corona se diseña
pieza por pieza, no por arcada. Un cubo de 12 mm a 0,05 mm son 9,5 millones de vóxeles.

EL SENTIDO DE LAS CARAS, QUE NO ES COSMÉTICO. `marching_cubes` devuelve las caras con las
normales hacia ADENTRO. `exportar_stl.py` lo arregla invirtiendo el ORDEN DE LOS EJES ―porque
allá el volumen viene en (z,y,x) y hay que pasarlo a (x,y,z), y esa permutación además
cambia la mano―. Acá la grilla ya está en (x,y,z), así que esa vuelta no aplica y hay que
invertir el GIRO de las caras. Un sólido con las normales hacia adentro tiene volumen
negativo, y un laminador lo interpreta como el complemento: imprime todo menos la corona.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

#: Paso por defecto. Ver la tabla de arriba: es el más grueso que deja el error MÁXIMO por
#: debajo de la mitad del presupuesto clínico. No es el más grueso que "entra": entrar justo
#: significa no dejarle nada a las etapas que vienen después.
PASO_MM = 0.05

#: Margen de aire alrededor de la pieza, en vóxeles. Sin él, marching cubes deja la superficie
#: cortada contra la pared de la grilla y el sólido no cierra.
BORDE_VOX = 3

#: Sectores angulares para leer la altura del margen. El mismo criterio que `adaptar_corona`.
SECTORES = 72


@dataclass
class Solido:
    grilla: np.ndarray                 #: booleano (nx, ny, nz)
    origen: np.ndarray                 #: mm, la esquina del vóxel [0,0,0]
    paso: float
    procedencia: dict = field(default_factory=dict)

    @property
    def volumen_mm3(self) -> float:
        return float(self.grilla.sum()) * self.paso ** 3


#: Cuántas muestras por vóxel se tiran sobre cada triángulo al rasterizar. **No es un
#: parámetro de calidad: es el que decide si la cáscara tiene fugas.** Medido sobre la corona
#: 16 a 0,05 mm:
#:
#:     sobremuestreo   vóxeles de cáscara   volumen tras rellenar
#:      3                    191.740          24,0 mm³   ← FUGA: el relleno se escapa
#:      8                    213.246         636,8 mm³   ← correcto (malla: 623,4)
#:     16                    219.487         637,2 mm³   ← igual, sólo más lento
#:
#: Con 3, la superficie queda con huecos de un vóxel, el interior se conecta con el exterior
#: y `binary_fill_holes` no rellena nada. Y el resultado **no se ve mal**: devuelve una
#: cáscara hueca que en un corte parece un sólido.
SOBREMUESTREO = 8.0

#: Cuánto puede diferir el volumen rellenado del de la malla antes de considerarlo una fuga.
#: El relleno siempre sale un poco más grande ―marching cubes contra vóxeles da +2%―, así que
#: el margen es generoso hacia arriba y estricto hacia abajo, que es por donde falla.
TOLERANCIA_VOLUMEN = 0.20


def rasterizar(vertices: np.ndarray, caras: np.ndarray, origen: np.ndarray, paso: float,
               salida: np.ndarray | None = None,
               dims: tuple | None = None) -> np.ndarray:
    """Marca los vóxeles que la SUPERFICIE toca. No rellena: eso es de quien llame.

    Se sacó de adentro de `voxelizar()` porque hay un segundo interesado: `cortar_antagonista`
    necesita meter la arcada opuesta ―que es una cáscara ABIERTA y no se puede rellenar― en la
    grilla que ya tiene la corona. Duplicar el muestreo habría sido peor: `SOBREMUESTREO` no
    es un parámetro de calidad sino el que decide si la cáscara tiene fugas (ver su
    comentario), y dos copias se separan en la primera corrección.

    Los triángulos que caen del todo fuera de la grilla se descartan antes: la arcada opuesta
    entera contra la grilla local de UNA pieza es casi todo descarte.
    """
    V, F = np.asarray(vertices, float), np.asarray(caras)
    g = salida if salida is not None else np.zeros(tuple(dims), bool)
    d = np.asarray(g.shape, int)
    lo = np.asarray(origen, float)
    hi = lo + d * paso

    T = V[F]                                   # (n, 3, 3)
    caja_lo, caja_hi = T.min(1), T.max(1)
    dentro = np.all(caja_hi >= lo, 1) & np.all(caja_lo <= hi, 1)
    if not dentro.any():
        return g
    A, B, C = T[dentro, 0], T[dentro, 1], T[dentro, 2]

    # LAS ASTILLAS SE SUBDIVIDEN, NO SE MUESTREAN MÁS FINO.
    #
    # `sqrt(area)` describe un triángulo sólo si es más o menos equilátero. Las muestras van
    # sobre una malla k×k en baricéntricas, así que el espaciado a lo largo de la arista MÁS
    # LARGA es `arista/n`: en una astilla ese espaciado se dispara y la cáscara queda con
    # huecos por los que el relleno se escapa.
    #
    # Encontrado el 30/08/2026 armando la base de un modelo: cortinas de 0,2 × 20 mm daban
    # espaciado 0,53 sobre una grilla de 0,30 y el modelo salía con 2,8 cm³ en vez de 40. La
    # prueba de `voxelizar` no lo veía ni podía: marching cubes da triángulos parejos.
    #
    # EL PRIMER ARREGLO FUE SUBIR `n` PARA TODOS, y costó 44,9 GB de pico en `grabar_id`.
    # Subir `n` isótropamente gasta n² muestras cuando la astilla necesita muchas A LO LARGO y
    # dos a lo ancho. Subdividir la arista larga en abanico desde el vértice opuesto deja
    # sub-triángulos de proporción 2:1 y **el total de muestras no cambia**: m·(√(A/m)·S/paso)²
    # no depende de m. Misma cobertura, mismo costo, sin astillas.
    lados = np.stack([np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1),
                      np.linalg.norm(A - C, axis=1)], 1)
    cual = lados.argmax(1)
    # Se reordena cada triángulo para que la arista más larga sea (a,b) y el opuesto sea c.
    P0 = np.where(cual[:, None] == 0, A, np.where(cual[:, None] == 1, B, C))
    P1 = np.where(cual[:, None] == 0, B, np.where(cual[:, None] == 1, C, A))
    P2 = np.where(cual[:, None] == 0, C, np.where(cual[:, None] == 1, A, B))
    area = 0.5 * np.linalg.norm(np.cross(P1 - P0, P2 - P0), axis=1)
    vive = area > 0
    P0, P1, P2, area = P0[vive], P1[vive], P2[vive], area[vive]
    if not len(area):
        return g
    largo = np.linalg.norm(P1 - P0, axis=1)
    altura = 2.0 * area / largo                      # altura sobre la arista más larga
    m = np.clip(np.ceil(largo / (2.0 * altura)), 1, 4096).astype(int)

    trozos_a, trozos_b, trozos_c = [], [], []
    for mm in np.unique(m):
        sel = m == mm
        t = np.linspace(0.0, 1.0, mm + 1)
        a0, a1, ac = P0[sel], P1[sel], P2[sel]
        for q in range(mm):
            trozos_a.append(a0 + (a1 - a0) * t[q])
            trozos_b.append(a0 + (a1 - a0) * t[q + 1])
            trozos_c.append(ac)
    A = np.concatenate(trozos_a)
    B = np.concatenate(trozos_b)
    C = np.concatenate(trozos_c)

    area = 0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1)
    n = np.maximum(2, np.ceil(np.sqrt(area) / paso * SOBREMUESTREO).astype(int))

    for k in np.unique(n):
        sel = n == k
        u, v = np.meshgrid(np.linspace(0, 1, k), np.linspace(0, 1, k), indexing="ij")
        u, v = u.ravel(), v.ravel()
        d_in = (u + v) <= 1.0
        u, v = u[d_in], v[d_in]
        P = (A[sel][:, None, :] * (1 - u - v)[None, :, None]
             + B[sel][:, None, :] * u[None, :, None]
             + C[sel][:, None, :] * v[None, :, None]).reshape(-1, 3)
        idx = np.floor((P - lo) / paso).astype(int)
        # Los puntos de FUERA de la grilla se descartan, NO se recortan al borde: recortarlos
        # ―que es lo que hacía la versión de adentro de `voxelizar`, donde no podía pasar
        # porque la grilla se construía alrededor de la propia malla― pegaría la arcada opuesta
        # contra la pared de la grilla y el corte saldría de ahí.
        ok = np.all((idx >= 0) & (idx < d), axis=1)
        idx = idx[ok]
        g[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    return g


def voxelizar(vertices: np.ndarray, caras: np.ndarray, paso: float = PASO_MM) -> Solido:
    """Rellena el sólido en una grilla local. La grilla NO cubre la arcada: sólo esta pieza.

    POR QUÉ NO SE USA `trimesh.voxelized().fill()`. Funciona, pero su voxelizador subdivide la
    malla recursivamente y **para una corona a 0,05 mm pedía 2,79 GB y 7 segundos**. En un
    producto de escritorio que abre una pieza tras otra, eso no es viable. Rasterizando los
    triángulos y rellenando con `binary_fill_holes`: **0,23 GB y 0,5 s**, doce veces menos
    memoria, con el mismo volumen.

    Y SE COMPRUEBA QUE NO HAYA FUGA. Si la cáscara rasterizada queda con un hueco de un vóxel,
    el interior se conecta con el exterior y el relleno no rellena nada ―devuelve la cáscara
    hueca, que en un corte se ve igual que un sólido―. Acá se compara el volumen rellenado
    contra el de la malla y se rechaza si no cierran.
    """
    import trimesh
    from scipy import ndimage

    V = np.asarray(vertices, float)
    F = np.asarray(caras)
    m = trimesh.Trimesh(V, F, process=False)
    if not m.is_watertight:
        raise ValueError(
            "la malla no es estanca, así que no divide el espacio en adentro y afuera y no "
            "se puede rellenar. Repararla es paso previo, no se adivina acá.")

    paso = float(paso)
    lo = V.min(0) - BORDE_VOX * paso
    hi = V.max(0) + BORDE_VOX * paso
    dims = np.ceil((hi - lo) / paso).astype(int) + 1
    g = np.zeros(tuple(dims), bool)

    rasterizar(V, F, lo, paso, salida=g)
    lleno = ndimage.binary_fill_holes(g)
    vol = float(lleno.sum()) * paso ** 3
    if abs(vol / max(m.volume, 1e-9) - 1.0) > TOLERANCIA_VOLUMEN:
        raise ValueError(
            f"el relleno dio {vol:.1f} mm³ contra {m.volume:.1f} de la malla. La cáscara "
            f"rasterizada tiene una fuga y el interior se conectó con el exterior. NO se "
            f"devuelve una cáscara hueca disfrazada de sólido.")

    return Solido(grilla=lleno, origen=lo, paso=paso,
                  procedencia={"paso_mm": paso, "dims": list(lleno.shape),
                               "sobremuestreo": SOBREMUESTREO,
                               "volumen_mm3": round(vol, 2),
                               "volumen_malla_mm3": round(float(m.volume), 2),
                               "vertices_origen": int(len(V))})


def _centros(s: Solido):
    ix, iy, iz = np.nonzero(s.grilla)
    P = s.origen + np.column_stack([ix, iy, iz]) * s.paso + s.paso / 2.0
    return (ix, iy, iz), P


def _altura_margen_por_sector(margen: np.ndarray, centro_xy: np.ndarray) -> np.ndarray:
    Q = np.asarray(margen, float)[:, :2] - centro_xy
    th = np.arctan2(Q[:, 1], Q[:, 0])
    z = np.asarray(margen, float)[:, 2]
    b = ((th + np.pi) / (2 * np.pi) * SECTORES).astype(int) % SECTORES
    tabla = np.full(SECTORES, np.nan)
    for k in range(SECTORES):
        sel = b == k
        if sel.any():
            tabla[k] = z[sel].mean()
    lleno = ~np.isnan(tabla)
    if lleno.sum() < SECTORES // 2:
        raise ValueError(
            f"el margen sólo cubre {int(lleno.sum())} de {SECTORES} sectores: no da la vuelta "
            f"al diente, así que no define un corte cerrado.")
    idx = np.arange(SECTORES)
    return np.interp(idx, idx[lleno], tabla[lleno], period=SECTORES)


def recortar_por_margen(s: Solido, margen: np.ndarray) -> Solido:
    """Saca todo lo que queda por debajo del margen. El corte sigue la ONDULACIÓN de la curva.

    No es un plano: un margen sube y baja alrededor del diente ―más alto por vestibular, más
    bajo por interproximal― y cortarlo con un plano dejaría la corona corta de un lado y
    sobreextendida del otro. Acá, para cada sector angular, el corte va a la altura que tiene
    la curva EN ESE SECTOR.
    """
    M = np.asarray(margen, float)
    if len(M) < 8:
        raise ValueError("la curva de margen tiene muy pocos puntos para definir el corte.")
    centro_xy = M[:, :2].mean(0)
    # La tabla de sectores se usa SÓLO para comprobar que el margen da la vuelta entera.
    _altura_margen_por_sector(M, centro_xy)

    # La altura del corte se interpola DIRECTO de la curva, no de la tabla. Promediar dentro
    # de un sector de 5° pierde la variación del margen ahí adentro, y sobre un margen que
    # sube y baja 0,8 mm eso son 83 µm de error medidos ―el 40% del presupuesto clínico
    # regalado por una discretización que no hacía falta―.
    th_m = np.arctan2(M[:, 1] - centro_xy[1], M[:, 0] - centro_xy[0])
    orden = np.argsort(th_m)
    th_ord, z_ord = th_m[orden], M[orden, 2]
    # Se extiende una vuelta para cada lado para que la interpolación cierre en ±π.
    th_ext = np.concatenate([th_ord - 2 * np.pi, th_ord, th_ord + 2 * np.pi])
    z_ext = np.concatenate([z_ord, z_ord, z_ord])

    (ix, iy, iz), P = _centros(s)
    th = np.arctan2(P[:, 1] - centro_xy[1], P[:, 0] - centro_xy[0])
    z_corte = np.interp(th, th_ext, z_ext)

    queda = P[:, 2] >= z_corte
    g = np.zeros_like(s.grilla)
    g[ix[queda], iy[queda], iz[queda]] = True
    proc = dict(s.procedencia)
    proc.update(recorte={"altura": "interpolada de la curva, no por sectores",
                         "puntos_margen": int(len(M)),
                         "voxeles_antes": int(s.grilla.sum()),
                         "voxeles_despues": int(g.sum())})
    return Solido(grilla=g, origen=s.origen, paso=s.paso, procedencia=proc)


def sin_restos(m, paso: float):
    """Saca de la malla de `a_malla` las partes de volumen menor a un vóxel: marching cubes deja a veces pares de
    triángulos encimados sueltos (volumen cero) en una configuración ambigua, y la pieza salía «en 3 partes» y «no
    cerrada» sin que nada lo explicara (puente adhesivo real, 14/12). Devuelve la malla limpia."""
    import trimesh
    partes = m.split(only_watertight=False)
    if len(partes) <= 1:
        return m
    grandes = [x for x in partes if abs(x.volume) >= paso ** 3]
    return trimesh.util.concatenate(grandes) if grandes else m


def avisos_de_cierre(m) -> list[str]:
    """Lo que impide fabricar la malla, dicho: si no está cerrada o quedó en más de una parte. Sin esto `aprueba`
    salía falso sin ningún aviso."""
    out = []
    if not m.is_watertight:
        out.append("la pieza no quedó cerrada: así no se puede fabricar. Revisar los datos de entrada.")
    n = len(m.split(only_watertight=False))
    if n != 1:
        out.append(f"la pieza quedó en {n} partes separadas: tiene que salir de una sola.")
    return out


def a_malla(s: Solido) -> tuple[np.ndarray, np.ndarray]:
    """De vuelta a malla, con las normales HACIA AFUERA.

    Ver la nota de cabecera: `marching_cubes` las devuelve hacia adentro y acá la grilla ya
    está en (x,y,z), así que se invierte el giro de las caras. Se verifica contra una esfera
    en `pruebas/solido_corona.py`, donde el volumen tiene signo conocido.
    """
    from skimage import measure

    if not s.grilla.any():
        raise ValueError("la grilla está vacía: no hay sólido que mallar.")
    v, f, _, _ = measure.marching_cubes(s.grilla.astype(np.float32), level=0.5,
                                        spacing=(s.paso,) * 3)
    return v + s.origen, f[:, ::-1]
