"""EL TROQUEL Y SU ALOJAMIENTO: el segmento del modelo que se saca y se vuelve a poner.

PARA QUÉ EXISTE. Sobre el modelo impreso, el técnico necesita **sacar el diente preparado**
para ver el margen desde todos lados y para probar el ajuste de la corona. Un modelo de una
sola pieza no deja hacer ninguna de las dos cosas: el margen queda tapado por las vecinas y la
corona sólo se puede mirar por afuera.

Tres cosas definen el troquel y su alojamiento:

    → el alojamiento tiene UN HUECO POR TROQUEL, cada uno con sus opciones. No es un
      parámetro global: un modelo puede llevar varios troqueles y cada uno es distinto.

    → **el troquel tiene que poder SALIR.** Es la propiedad que define la pieza, y la
      única que no se ve mirando la pantalla: un troquel que no sale se descubre con el
      modelo ya impreso.

    → el CONTORNO se extruye. El troquel es un prisma, no un recorte que sigue al diente.

POR QUÉ UN PRISMA, Y NO EL DIENTE RECORTADO. Un prisma barrido a lo largo de la dirección de
extracción **no puede tener retenciones por construcción**: el alojamiento que deja es el mismo
prisma, así que el troquel entra y sale sin trabarse. Recortar siguiendo la forma del diente
daría una pieza más linda que no se puede sacar. Es la misma razón por la que las sierras de
modelo cortan recto.

LO QUE SÍ HAY QUE COMPROBAR, Y NO ES EVIDENTE:

  1. **Que entre de UNA SOLA MANERA.** Un troquel de contorno circular gira en su alojamiento,
     y girado apunta a otro lado: la corona que se pruebe encima queda rotada respecto de las
     vecinas. Se mide rotando el contorno sobre su centroide y viendo si vuelve a encajar.
  2. **Que llegue hasta el fondo**, para poder empujarlo desde abajo. Uno que no llega no se
     saca con los dedos.
  3. **Que el alojamiento siga siendo UNA pieza.** Un corte de lado a lado en el medio de la
     arcada puede partir el modelo en dos, y eso no se ve mirando el troquel: se ve al
     imprimirlo.
  4. **La holgura.** Poca y no asienta; mucha y baila, y una corona probada sobre un troquel
     que baila no dice nada.

Y UNA COMPROBACIÓN DE CONSERVACIÓN: troquel + alojamiento + holgura tiene que dar exactamente
el modelo. Si aparece o desaparece material, algo se cortó dos veces.

UN REQUISITO QUE TUVE QUE SACAR, Y VALE LA PENA DEJARLO ESCRITO. La primera versión exigía
que quedara **pared de modelo todo alrededor** del alojamiento, con un mínimo declarado. Sobre
un bloque de banco daba 0 % de pared faltante y parecía correcto. Sobre el modelo de una arcada
real dio **44 % y reprobó un corte perfectamente normal**.

No era un umbral mal calibrado: el requisito no existe. **Un troquel de arcada llega a las
caras vestibular y lingual del modelo** —se sierra de lado a lado, como con la sierra de
modelos— y ahí no hay pared ni tiene que haberla. Sólo las caras mesial y distal tienen vecino.

Inventar una comprobación que reprueba el caso normal es peor que no tenerla: enseña a ignorar
los avisos. Lo que sí es un requisito real es que el alojamiento **no se parta en dos**, y eso
se mide exacto.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Troquel:
    """Las cotas del troquel, con de dónde salieron.

    `holgura_mm` es el hueco entre el troquel y su alojamiento. Depende de la impresora ―de
    cuánto engorda o adelgaza al curar― y del laboratorio, así que se declara.
    """
    holgura_mm: float
    fuente: str
    #: Cuánta base queda DEBAJO del troquel, sin cortar.
    #:
    #: Con 0 el troquel atraviesa el modelo entero y se empuja desde abajo: lo sostiene el
    #: rozamiento y lo ubica el contorno. Con un valor > 0 el corte se detiene antes del fondo
    #: y queda una plancha de base entera; entonces el troquel **se saca tirando desde arriba**
    #: y hay que fijarlo con pines, que es lo que les da un lugar donde ir.
    #:
    #: Los dos son diseños reales y las comprobaciones no son las mismas: `llega_al_fondo`
    #: sólo se exige en el primero.
    dejar_base_mm: float = 0.0
    #: Cuánto puede girar el contorno y seguir entrando antes de considerarlo simétrico. Ver
    #: `_indexa`: es un criterio de forma, no una cota de fabricación.
    giro_prueba_grados: float = 15.0
    #: LA CONICIDAD DEL EJE: el troquel se angosta hacia abajo, `conicidad_grados` por lado, para que entre guiado y
    #: salga sin rozar todo el largo. Empieza en el «cuello» (lo más bajo de la superficie del modelo sobre el contorno:
    #: por encima está la anatomía y no se toca) y se angosta `conicidad_alto_mm` hacia abajo (0 = hasta el fondo);
    #: después sigue recto.
    conicidad_grados: float = 0.0
    conicidad_alto_mm: float = 0.0
    #: LA HOLGURA QUE CAMBIA CON LA PROFUNDIDAD: `holgura_dinamica_mm` más, en rampa entre `desde` y `hasta` mm por
    #: debajo del cuello. Ajusta arriba (donde importa la posición) y suelta abajo (donde sólo hace falta que entre).
    holgura_dinamica_mm: float = 0.0
    holgura_dinamica_desde_mm: float = 0.0
    holgura_dinamica_hasta_mm: float = 10.0
    #: LA HOLGURA VERTICAL: el hueco entre el piso del troquel y la plancha de base, cuando se deja base
    #: (`dejar_base_mm` > 0). 0 = la misma que la horizontal. Más grande que la horizontal hace que el troquel NO apoye
    #: en el piso —asienta en la repisa—; con base, ahí está la diferencia entre asentar por el piso y por el hombro.
    holgura_vertical_mm: float = 0.0
    #: LA REPISA DE ASIENTO: a `repisa_bajo_cuello_mm` por debajo del cuello el troquel se angosta `repisa_ancho_mm`
    #: de golpe; el alojamiento copia el escalón y el troquel apoya ahí. Es el tope que define a qué altura queda —con
    #: el troquel pasante, el único—. 0 = sin repisa.
    repisa_ancho_mm: float = 0.0
    repisa_bajo_cuello_mm: float = 0.0
    #: LAS BARRAS DE FRICCIÓN: `friccion_barras` franjas verticales del alojamiento, repartidas a lo largo del contorno,
    #: de `friccion_ancho_mm` de ancho, entre `friccion_desde_mm` y `friccion_hasta_mm` por debajo del cuello, donde el
    #: hueco baja de la holgura a `friccion_holgura_mm` (0 = contacto). El resto del troquel conserva su holgura: entra
    #: sin rozar todo el largo y lo que lo sujeta son las barras. 0 = sin barras.
    friccion_barras: int = 0
    friccion_ancho_mm: float = 0.0
    friccion_holgura_mm: float = 0.0
    friccion_desde_mm: float = 0.0
    friccion_hasta_mm: float = 0.0

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                "el troquel no declara de dónde sale su holgura. Depende de cuánto engorda "
                "la impresora al curar y eso es un dato de la máquina, no una constante: con "
                "poca el troquel no entra, con mucha baila y la corona probada encima no dice "
                "nada.")
        if not (0.0 <= self.dejar_base_mm < 20.0):
            raise ValueError(f"base bajo el troquel de {self.dejar_base_mm} mm: fuera de rango.")
        if not (0.0 <= self.conicidad_grados <= 10.0):
            raise ValueError(f"conicidad de {self.conicidad_grados}° por lado: fuera de rango (0 a 10°).")
        if self.conicidad_alto_mm < 0 or self.holgura_dinamica_mm < 0:
            raise ValueError("el alto de la conicidad y la holgura dinámica no pueden ser negativos.")
        if self.holgura_dinamica_mm >= 0.5:
            raise ValueError(f"holgura dinámica de {self.holgura_dinamica_mm} mm más: fuera de rango (menos de 0,5).")
        if self.holgura_dinamica_mm and not (0 <= self.holgura_dinamica_desde_mm < self.holgura_dinamica_hasta_mm):
            raise ValueError("la rampa de la holgura dinámica va de `desde` a `hasta` (mm bajo el cuello), con desde < hasta.")
        if self.holgura_vertical_mm:
            if self.dejar_base_mm <= 0:
                raise ValueError("la holgura vertical es el hueco entre el piso del troquel y la base: con el troquel "
                                 "pasante (sin `dejar_base_mm`) no hay piso, y el número no haría nada.")
            if not (0.0 < self.holgura_vertical_mm < 1.5):
                raise ValueError(f"holgura vertical de {self.holgura_vertical_mm} mm: fuera de rango (más de 0 y menos de 1,5).")
        if self.repisa_ancho_mm:
            if not (0.0 < self.repisa_ancho_mm <= 2.0):
                raise ValueError(f"repisa de {self.repisa_ancho_mm} mm de ancho: fuera de rango (más de 0 y hasta 2).")
            if self.repisa_bajo_cuello_mm <= 0:
                raise ValueError("la repisa va por debajo del cuello: hace falta `repisa_bajo_cuello_mm` mayor que 0 "
                                 "(por encima está la anatomía, que no se toca).")
        if self.friccion_barras:
            if not (2 <= self.friccion_barras <= 12):
                raise ValueError(f"{self.friccion_barras} barras de fricción: fuera de rango (2 a 12; una sola empuja el "
                                 f"troquel contra la pared de enfrente).")
            if not (0.3 <= self.friccion_ancho_mm <= 3.0):
                raise ValueError(f"barras de fricción de {self.friccion_ancho_mm} mm de ancho: fuera de rango (0,3 a 3).")
            if not (0.0 <= self.friccion_holgura_mm < self.holgura_mm):
                raise ValueError(f"el hueco en las barras ({self.friccion_holgura_mm} mm) tiene que ser menor que la "
                                 f"holgura ({self.holgura_mm}): si no, las barras no tocan nada.")
            if not (0.0 <= self.friccion_desde_mm < self.friccion_hasta_mm):
                raise ValueError("las barras de fricción van de `friccion_desde_mm` a `friccion_hasta_mm` bajo el cuello, "
                                 "con desde < hasta.")
        if not (0.0 < self.holgura_mm < 1.0):
            raise ValueError(f"holgura de {self.holgura_mm} mm: fuera de todo rango de "
                             f"troquel. Con cero no entra; con un milímetro baila.")


def _marco(u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Dos direcciones perpendiculares a `u`, para trabajar en el plano del contorno."""
    aux = np.array([1.0, 0.0, 0.0])
    if abs(float(aux @ u)) > 0.9:
        aux = np.array([0.0, 1.0, 0.0])
    e1 = aux - float(aux @ u) * u
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(u, e1)


def _dentro(poly: np.ndarray, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """Punto en polígono, vectorizado, por número de cruces.

    Se escribe acá y no se importa de `matplotlib.path` a propósito: matplotlib no está en el
    stack ―ver `LICENCIAS.md`― y meter una dependencia de dibujo para una prueba geométrica de
    diez líneas es lo que después nadie se anima a sacar.
    """
    n = len(poly)
    d = np.zeros(px.shape, bool)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        cruza = ((yi > py) != (yj > py)) & (px < (xj - xi) * (py - yi) / (yj - yi + 1e-300) + xi)
        d ^= cruza
        j = i
    return d


def _prisma(solido, contorno_2d, u, e1, e2, origen_plano) -> np.ndarray:
    """La máscara del prisma: los vóxeles cuya proyección cae dentro del contorno.

    Se recorta antes a la caja del contorno: el prisma de UN diente sobre la grilla de una
    arcada entera es casi todo descarte, y proyectar 57 millones de vóxeles para tirar el 98 %
    cuesta medio giga de memoria por nada.
    """
    g = solido.grilla
    paso = solido.paso
    dims = g.shape
    ejes = [solido.origen[k] + np.arange(dims[k]) * paso + paso / 2.0 for k in range(3)]

    # Caja del contorno en el espacio, con margen: el prisma es infinito en `u`, así que la
    # caja se arma con el contorno barrido por toda la extensión de la grilla.
    esquinas = np.array([[lo, hi] for lo, hi in
                         zip(solido.origen, solido.origen + np.array(dims) * paso)])
    largo = float(np.linalg.norm(esquinas[:, 1] - esquinas[:, 0]))
    pts = np.array([origen_plano + a * e1 + b * e2 for a, b in contorno_2d])
    caja_lo = pts.min(0) - largo * np.abs(u) - paso
    caja_hi = pts.max(0) + largo * np.abs(u) + paso
    rec = []
    for k in range(3):
        i0 = max(0, int(np.floor((caja_lo[k] - solido.origen[k]) / paso)))
        i1 = min(dims[k], int(np.ceil((caja_hi[k] - solido.origen[k]) / paso)) + 1)
        if i1 <= i0:
            return np.zeros(dims, bool)
        rec.append(slice(i0, i1))
    rec = tuple(rec)

    X = ejes[0][rec[0]][:, None, None]
    Y = ejes[1][rec[1]][None, :, None]
    Z = ejes[2][rec[2]][None, None, :]
    px = ((X - origen_plano[0]) * e1[0] + (Y - origen_plano[1]) * e1[1]
          + (Z - origen_plano[2]) * e1[2])
    py = ((X - origen_plano[0]) * e2[0] + (Y - origen_plano[1]) * e2[1]
          + (Z - origen_plano[2]) * e2[2])
    m = np.zeros(dims, bool)
    m[rec] = _dentro(np.asarray(contorno_2d, float), px, py)
    return m


def _distancia_al_borde(poly: np.ndarray, px: np.ndarray, py: np.ndarray) -> np.ndarray:
    """La distancia de cada punto al borde del polígono (sin signo), arista por arista."""
    d = np.full(px.shape, np.inf)
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ab = b - a
        t = np.clip(((px - a[0]) * ab[0] + (py - a[1]) * ab[1]) / max(float(ab @ ab), 1e-300), 0.0, 1.0)
        d = np.minimum(d, np.hypot(px - a[0] - t * ab[0], py - a[1] - t * ab[1]))
    return d


def _el_mas_grande(m: np.ndarray) -> tuple[np.ndarray, int]:
    """Lo conectado más grande (por caras: lo que el mallado va a dar en una pieza) y cuántos vóxeles quedaron afuera."""
    from scipy import ndimage
    et, n = ndimage.label(m)
    if n <= 1:
        return m, 0
    tam = np.bincount(et.ravel())
    tam[0] = 0
    queda = et == int(np.argmax(tam))
    return queda, int(m.sum() - queda.sum())


def _indexa(contorno_2d: np.ndarray, grados: float) -> dict:
    """¿El contorno entra de una sola manera, o gira?

    Se rota el contorno sobre su centroide y se mide cuánto se solapa con el original. Un
    círculo se solapa entero con cualquier giro: entra rotado y nadie lo nota hasta que la
    corona probada encima queda girada respecto de las vecinas. Un contorno con una plana, una
    muesca o simplemente asimétrico, no.

    Se compara por ÁREA de la diferencia simétrica, sobre una grilla fina del propio contorno.
    """
    P = np.asarray(contorno_2d, float)
    c = P.mean(0)
    r = np.abs(P - c).max()
    n = 240
    ejes = np.linspace(-r * 1.2, r * 1.2, n)
    gx, gy = np.meshgrid(ejes, ejes, indexing="ij")
    base = _dentro(P - c, gx, gy)
    if not base.any():
        raise ValueError("el contorno del troquel no encierra área.")

    peor = 0.0
    for gr in (grados, -grados, 2 * grados, 180.0):
        a = np.radians(gr)
        R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        rot = _dentro((P - c) @ R.T, gx, gy)
        coincide = float((base & rot).sum()) / float((base | rot).sum())
        peor = max(peor, coincide)
    return {"coincidencia_al_girar": peor, "indexa": bool(peor < 0.97)}


def cortar(modelo, contorno_2d, direccion_extraccion, troquel: Troquel,
           origen_plano=None, margen=None, zanja=None) -> dict:
    """Parte el modelo en troquel y alojamiento.

    `contorno_2d` es el contorno del corte, en el plano perpendicular a la extracción, en
    milímetros y relativo a `origen_plano` (por defecto, el centro de la grilla). Es lo que el
    técnico dibuja alrededor del diente preparado; **no se deduce acá**, igual que la línea de
    margen: un contorno automático que agarra media pieza vecina no da ningún error.

    LA ZANJA BAJO EL MARGEN (`zanja` = {"ancho_mm", "profundidad_mm"}, con `margen`: los puntos 3D de la línea de
    margen): se le saca al troquel la franja de `ancho_mm` por FUERA del margen, desde `profundidad_mm` por debajo de
    él hacia arriba. Deja el margen a la vista y que el instrumento llegue; adentro del margen no se toca nada.
    """
    from scipy import ndimage

    from solido_corona import Solido

    troquel.verificar()
    u = np.asarray(direccion_extraccion, float)
    if u.shape != (3,) or np.linalg.norm(u) < 1e-9:
        raise ValueError("`direccion_extraccion` tiene que ser un vector de 3 no nulo.")
    u = u / np.linalg.norm(u)
    P = np.asarray(contorno_2d, float)
    if P.ndim != 2 or P.shape[1] != 2 or len(P) < 3:
        raise ValueError("el contorno tiene que ser una lista de al menos 3 puntos (x, y).")

    paso = float(modelo.paso)
    if troquel.holgura_mm < paso * 1.5:
        raise ValueError(
            f"una holgura de {troquel.holgura_mm*1000:.0f} µm no cabe en una grilla de "
            f"{paso*1000:.0f} µm: la separación entre troquel y alojamiento saldría de cero "
            f"vóxeles y las dos piezas quedarían pegadas.")

    e1, e2 = _marco(u)
    if origen_plano is None:
        origen_plano = modelo.origen + np.array(modelo.grilla.shape) * paso / 2.0
    origen_plano = np.asarray(origen_plano, float)

    idx = _indexa(P, troquel.giro_prueba_grados)
    if not idx["indexa"]:
        raise ValueError(
            f"el contorno es simétrico de giro: rotado {troquel.giro_prueba_grados:.0f}° "
            f"vuelve a encajar en un {idx['coincidencia_al_girar']*100:.1f} % de su área. Un "
            f"troquel así **entra girado** en su alojamiento y nadie lo nota, hasta que la "
            f"corona probada encima queda rotada respecto de las vecinas. Hay que darle una "
            f"plana, una muesca o un contorno asimétrico.")

    prisma = _prisma(modelo, P, u, e1, e2, origen_plano)
    pieza = modelo.grilla & prisma
    if not pieza.any():
        raise ValueError(
            "el contorno no toca el modelo: el prisma pasa por al lado. Revisar el origen del "
            "plano y las unidades del contorno, que van en milímetros.")

    # LA PLANCHA DE BASE QUE QUEDA DEBAJO, si se pidió. El corte se detiene esa altura por
    # encima del fondo y lo de abajo se queda con el alojamiento: es lo que le da lugar a los
    # pines, y lo que hace que la altura del pin de `pines.py` sea un número positivo en vez
    # del error de altura negativa del pin de soporte de los CAD de laboratorio.
    ejes = [modelo.origen[k] + np.arange(modelo.grilla.shape[k]) * paso + paso / 2.0
            for k in range(3)]
    alt = (ejes[0][:, None, None] * u[0] + ejes[1][None, :, None] * u[1]
           + ejes[2][None, None, :] * u[2])
    fondo_modelo = float(alt[modelo.grilla].min())
    if troquel.dejar_base_mm > 0:
        pieza = pieza & (alt >= fondo_modelo + troquel.dejar_base_mm)
        if not pieza.any():
            raise ValueError(
                f"dejar {troquel.dejar_base_mm} mm de base debajo no deja troquel: el modelo "
                f"entero mide menos que eso en esa zona.")

    # EL CUELLO: lo más bajo de la superficie del modelo sobre la línea del corte. Por encima está la anatomía (la
    # conicidad no la toca); por debajo, base. Se mide en la franja del contorno, por sectores: el techo de cada sector
    # y el más bajo de todos.
    rec = np.nonzero(prisma.any(axis=(1, 2)))[0], np.nonzero(prisma.any(axis=(0, 2)))[0], np.nonzero(prisma.any(axis=(0, 1)))[0]
    caja = tuple(slice(int(r_.min()), int(r_.max()) + 1) for r_ in rec)
    Xc, Yc, Zc = np.meshgrid(*[ejes[k][caja[k]] for k in range(3)], indexing="ij")
    px = (Xc - origen_plano[0]) * e1[0] + (Yc - origen_plano[1]) * e1[1] + (Zc - origen_plano[2]) * e1[2]
    py = (Xc - origen_plano[0]) * e2[0] + (Yc - origen_plano[1]) * e2[1] + (Zc - origen_plano[2]) * e2[2]
    al_borde = np.full(modelo.grilla.shape, np.inf)
    al_borde[caja] = _distancia_al_borde(P, px, py)
    franja = modelo.grilla & prisma & (al_borde <= 2 * paso)
    cuello = None
    if franja.any():
        ang = np.arctan2(py[franja[caja]], px[franja[caja]])
        sector = np.floor((ang + np.pi) / (2 * np.pi) * 72).astype(int) % 72
        techos = np.full(72, -np.inf)
        np.maximum.at(techos, sector, alt[caja][franja[caja]])
        cuello = float(techos[np.isfinite(techos)].min())
    bajo_cuello = (cuello - alt) if cuello is not None else np.zeros_like(alt)

    if (troquel.conicidad_grados > 0 or troquel.repisa_ancho_mm > 0 or troquel.friccion_barras) and cuello is None:
        raise ValueError("no se encontró el cuello del troquel (la superficie sobre el contorno): sin él no se sabe desde "
                         "dónde angostarlo (conicidad) ni dónde va la repisa.")
    if troquel.repisa_ancho_mm > 0:
        # el escalón que queda en el alojamiento es la repisa MENOS la holgura a esa profundidad: lo de adentro es el hueco
        # alrededor del troquel angostado, no apoyo
        h_rep = troquel.holgura_mm
        if troquel.holgura_dinamica_mm:
            a0, a1 = troquel.holgura_dinamica_desde_mm, troquel.holgura_dinamica_hasta_mm
            h_rep += troquel.holgura_dinamica_mm * min(max((troquel.repisa_bajo_cuello_mm - a0) / (a1 - a0), 0.0), 1.0)
        if troquel.repisa_ancho_mm - h_rep < 1.5 * paso:
            raise ValueError(
                f"la repisa de {troquel.repisa_ancho_mm} mm no deja asiento: la holgura de {h_rep:.2f} mm a esa profundidad "
                f"se come el escalón (queda {max(troquel.repisa_ancho_mm - h_rep, 0):.2f} mm, menos de un vóxel y medio). "
                f"Ensanchar la repisa o bajar la holgura.")
    if troquel.conicidad_grados > 0 or troquel.repisa_ancho_mm > 0:
        if cuello is None:
            raise ValueError("no se encontró el cuello del troquel (la superficie sobre el contorno): sin él no se sabe desde dónde angostarlo.")
        prof = np.clip(bajo_cuello, 0.0, troquel.conicidad_alto_mm or np.inf)
        retiro = np.tan(np.radians(troquel.conicidad_grados)) * prof
        if troquel.repisa_ancho_mm > 0:
            retiro = retiro + troquel.repisa_ancho_mm * (bajo_cuello > troquel.repisa_bajo_cuello_mm)
        # lo más ancho que se puede retirar sin que el troquel desaparezca: el radio inscripto del contorno
        gx, gy = np.meshgrid(np.linspace(P[:, 0].min(), P[:, 0].max(), 160), np.linspace(P[:, 1].min(), P[:, 1].max(), 160), indexing="ij")
        inscripto = float(np.where(_dentro(P, gx, gy), _distancia_al_borde(P, gx, gy), 0).max())
        retiro_max = float(retiro[pieza].max())
        if retiro_max >= 0.8 * inscripto:
            raise ValueError(
                f"la conicidad ({troquel.conicidad_grados:.1f}°) y la repisa ({troquel.repisa_ancho_mm} mm) le sacan "
                f"{retiro_max:.2f} mm por lado al fondo del troquel y el contorno sólo tiene {inscripto:.2f} de radio adentro: "
                f"el eje se termina antes de llegar abajo. Bajar la conicidad, limitar su alto o angostar la repisa.")
        pieza = pieza & (al_borde >= retiro)
        # lo que la conicidad deja suelto (una lámina del borde que queda colgando) vuelve al modelo: un troquel en
        # pedazos no se imprime
        pieza, sueltos_conicidad = _el_mas_grande(pieza)
    else:
        sueltos_conicidad = 0

    # EL ALOJAMIENTO: el modelo menos el troquel DILATADO por la holgura. La dilatación es lo
    # que hace que la pieza entre; sin ella, las dos mitades comparten superficie y en la
    # impresora salen pegadas. La holgura dinámica la agranda con la profundidad bajo el cuello.
    d = ndimage.distance_transform_edt(~pieza, sampling=(paso,) * 3)
    hueco = troquel.holgura_mm
    if troquel.holgura_dinamica_mm:
        a0, a1 = troquel.holgura_dinamica_desde_mm, troquel.holgura_dinamica_hasta_mm
        hueco = hueco + troquel.holgura_dinamica_mm * np.clip((bajo_cuello - a0) / (a1 - a0), 0.0, 1.0)
    hueco_m = d <= hueco
    if troquel.holgura_vertical_mm:
        # debajo del piso del troquel el hueco es la holgura vertical, en vez de la horizontal: lo de más abajo vuelve al
        # alojamiento y, si la vertical es mayor, se saca la losa bajo la huella del troquel
        piso = float(alt[pieza].min())
        debajo = alt < piso
        hueco_m = (hueco_m & ~(debajo & (alt < piso - troquel.holgura_vertical_mm))) \
            | (prisma & debajo & (alt >= piso - troquel.holgura_vertical_mm))
    alojamiento = modelo.grilla & ~hueco_m
    friccion_info = None
    if troquel.friccion_barras:
        # las barras: del hueco alrededor del troquel, vuelve al alojamiento lo que está a más de `friccion_holgura_mm`
        # del troquel, en N franjas a lo largo del contorno (por longitud de arco, la primera centrada en L/2N) y en la
        # banda de profundidad pedida
        hueco_lat = hueco_m & modelo.grilla & ~pieza
        banda = (bajo_cuello >= troquel.friccion_desde_mm) & (bajo_cuello <= troquel.friccion_hasta_mm)
        cand = hueco_lat & banda & (d > troquel.friccion_holgura_mm)
        # el hueco queda AFUERA del prisma: la caja del prisma agrandada lo que mide el hueco (si no, los lados que
        # coinciden con la caja quedan sin barras)
        ext = int(np.ceil(float(np.max(hueco)) / paso)) + 2
        cajaf = tuple(slice(max(c_.start - ext, 0), min(c_.stop + ext, modelo.grilla.shape[k])) for k, c_ in enumerate(caja))
        Xf, Yf, Zf = np.meshgrid(*[ejes[k][cajaf[k]] for k in range(3)], indexing="ij")
        pxf = (Xf - origen_plano[0]) * e1[0] + (Yf - origen_plano[1]) * e1[1] + (Zf - origen_plano[2]) * e1[2]
        pyf = (Xf - origen_plano[0]) * e2[0] + (Yf - origen_plano[1]) * e2[1] + (Zf - origen_plano[2]) * e2[2]
        cand_c = cand[cajaf]
        Pd = np.concatenate([np.linspace(P[i], P[(i + 1) % len(P)], 24, endpoint=False) for i in range(len(P))])
        seg = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(np.vstack([Pd, Pd[:1]]), axis=0), axis=1))]
        largo = float(seg[-1])
        from scipy.spatial import cKDTree
        _, kk = cKDTree(Pd).query(np.c_[pxf[cand_c], pyf[cand_c]])
        s_arco = seg[kk]
        paso_b = largo / troquel.friccion_barras
        rel = np.mod(s_arco - paso_b / 2 + paso_b / 2, paso_b) - paso_b / 2
        en_barra = np.abs(rel) <= troquel.friccion_ancho_mm / 2
        barras = np.zeros(modelo.grilla.shape, bool)
        bc = np.zeros(cand_c.shape, bool)
        bc[cand_c] = en_barra
        barras[cajaf] = bc
        if not barras.any():
            raise ValueError("las barras de fricción no caen en ningún lado: la banda de profundidad pedida no cruza el "
                             "hueco alrededor del troquel.")
        alojamiento = alojamiento | barras
        # lo medido: la distancia al troquel de lo más cercano de cada barra (centros de vóxel: el hueco real entre las
        # superficies es esto menos un paso) y el volumen
        idb = np.zeros(len(s_arco), int)
        idb[:] = np.floor(np.mod(s_arco, largo) / paso_b).astype(int) % troquel.friccion_barras
        por_barra = np.bincount(idb[en_barra], minlength=troquel.friccion_barras)
        friccion_info = {"barras": troquel.friccion_barras, "ancho_mm": troquel.friccion_ancho_mm,
                         "holgura_pedida_mm": troquel.friccion_holgura_mm,
                         "desde_mm": troquel.friccion_desde_mm, "hasta_mm": troquel.friccion_hasta_mm,
                         "distancia_min_al_troquel_mm": round(float(d[barras].min()), 3),
                         "volumen_mm3": round(int(barras.sum()) * paso ** 3, 3),
                         "barras_con_material": int((por_barra > 0).sum()),
                         "vacias": [int(k) + 1 for k in np.nonzero(por_barra == 0)[0]],
                         "perimetro_mm": round(largo, 2)}
    holgura_vox = int((modelo.grilla & ~pieza & ~alojamiento).sum())

    # LA ZANJA: se saca del troquel ya cortado; el alojamiento no cambia
    zanja_vox, zanja_info = 0, None
    if zanja:
        M = np.asarray(margen if margen is not None else [], float).reshape(-1, 3)
        if len(M) < 3:
            raise ValueError("la zanja va debajo del margen: sin la línea de margen no se sabe dónde.")
        ancho, profundo = float(zanja.get("ancho_mm") or 0), float(zanja.get("profundidad_mm") or 0)
        if not (0 < ancho <= 3 and 0 < profundo <= 5):
            raise ValueError(f"zanja de {ancho} × {profundo} mm: fuera de rango (ancho hasta 3, profundidad hasta 5).")
        # el margen densificado y en el plano del contorno
        Md = np.concatenate([np.linspace(M[i], M[(i + 1) % len(M)], 12, endpoint=False) for i in range(len(M))])
        m2 = np.c_[(Md - origen_plano) @ e1, (Md - origen_plano) @ e2]
        malt = Md @ u
        from scipy.spatial import cKDTree
        sel = pieza[caja]
        q = np.c_[px[sel], py[sel]]
        dist, k = cKDTree(m2).query(q)
        fuera = ~_dentro(m2, q[:, 0], q[:, 1])
        # a medio vóxel del margen no se saca nada: el margen mismo queda entero (y el muñón, que la poligonal del margen
        # corta por la cuerda, también)
        quita = fuera & (dist > paso / 2) & (dist <= ancho) & (alt[caja][sel] >= malt[k] - profundo)
        z = np.zeros(modelo.grilla.shape, bool)
        zc = np.zeros(sel.shape, bool)
        zc[sel] = quita
        z[caja] = zc
        pieza = pieza & ~z
        # LA ENCÍA QUE QUEDA AFUERA DE LA ZANJA: entre la zanja y el borde del contorno puede quedar un aro fino que se
        # suelta del troquel. Suelto no sirve (es un pedazo aparte en la impresora): sale con la zanja, y se dice cuánto
        pieza, n_sueltos = _el_mas_grande(pieza)
        zanja_vox = int(z.sum()) + n_sueltos
        zanja_info = {"ancho_mm": ancho, "profundidad_mm": profundo, "volumen_mm3": round(zanja_vox * paso ** 3, 3),
                      "sueltos_mm3": round(n_sueltos * paso ** 3, 3)}

    # CONSERVACIÓN: las tres partes tienen que sumar el modelo, sin solaparse.
    suma = int(pieza.sum()) + int(alojamiento.sum()) + holgura_vox + zanja_vox
    if suma != int(modelo.grilla.sum()):
        raise ValueError(
            f"las partes no suman el modelo: {suma} vóxeles contra "
            f"{int(modelo.grilla.sum())}. Algo se cortó dos veces o quedó material sin asignar.")

    # ¿LLEGA HASTA EL FONDO? Sólo se exige si NO se dejó base debajo: con base, que no llegue
    # es lo que se pidió, y lo que sostiene al troquel son los pines.
    fondo_pieza = float(alt[pieza].min())
    llega = (fondo_pieza - fondo_modelo <= 2.0 * paso) if troquel.dejar_base_mm == 0 else True

    # ¿QUEDA PARED ALREDEDOR? Se mide el espesor de lo que quedó del modelo, en la franja que
    # rodea al alojamiento. Si el corte pasó cerca del borde, la pared se rompe al primer uso.
    #
    # Se mide como la distancia del contorno del troquel al borde del modelo, sobre la altura
    # donde los dos existen — no sobre el sólido entero, que incluiría el fondo de la base.
    # ¿EL ALOJAMIENTO SIGUE SIENDO UNA PIEZA? Es el requisito real, y es exacto. Un corte de
    # lado a lado en el medio de la arcada, sobre una base que no corre por debajo, parte el
    # modelo en dos; el troquel se ve bien y el modelo se rompe al despegarlo de la plataforma.
    et_al, piezas_aloj = ndimage.label(alojamiento)
    tam = np.bincount(et_al.ravel())[1:] * paso ** 3
    suelto_mm3 = float(tam.sum() - tam.max()) if len(tam) else 0.0
    fraccion_suelta = suelto_mm3 / max(float(tam.sum()), 1e-9)

    # EL VEREDICTO VA SOBRE MATERIAL, NO SOBRE CANTIDAD DE PIEZAS, y el umbral cae en un hueco
    # medido de cuatro órdenes de magnitud:
    #
    #   · migas de discretización — medidas sobre una arcada real: 7 fragmentos de 1 a 4
    #     vóxeles, 0,32 mm³ en total, el **0,001 %** del alojamiento;
    #   · un modelo partido de verdad — por construcción, dos trozos comparables: decenas
    #     por ciento.
    #
    # Contar piezas reprobaba la arcada real por 0,32 mm³ de migas. Los dos números crudos van
    # igual en el resultado, para no tener que creerle al umbral.
    entero = fraccion_suelta <= 0.01

    # Y UN DATO DESCRIPTIVO, sin umbral: cuánto del contorno lateral del troquel apoya contra
    # material del modelo y cuánto contra aire. No decide nada ―un troquel de arcada apoya poco
    # y está bien― pero dice de un vistazo si es un segmento de lado a lado o una isla.
    techo_pieza = float(alt[pieza].max())
    lateral = ((alt > fondo_pieza + paso) & (alt < techo_pieza - paso))
    franja = (d > hueco) & (d <= hueco + paso * 3) & lateral
    con_modelo = int((franja & modelo.grilla).sum()) / max(int(franja.sum()), 1)

    repisa_info = None
    if troquel.repisa_ancho_mm > 0:
        # el área del hombro: lo que tiene el troquel justo arriba del escalón y no tiene justo abajo (una capa de vóxel
        # de cada lado, proyectada sobre el plano del contorno)
        prof_r = troquel.repisa_bajo_cuello_mm
        h_r = cuello - prof_r
        # la última capa entera y la primera angostada (por capas de la grilla: con ventanas de un paso la coma flotante
        # mete dos capas o ninguna)
        sigue, retira = pieza & (bajo_cuello <= prof_r), pieza & (bajo_cuello > prof_r)
        arriba = sigue & (bajo_cuello > bajo_cuello[sigue].max() - paso / 2) if sigue.any() else sigue
        abajo = retira & (bajo_cuello < bajo_cuello[retira].min() + paso / 2) if retira.any() else retira
        area = (int(arriba.sum()) - int(abajo.sum())) * paso ** 2
        repisa_info = {"ancho_mm": troquel.repisa_ancho_mm, "bajo_cuello_mm": troquel.repisa_bajo_cuello_mm,
                       "altura_mm": round(h_r, 3), "hombro_mm2": round(area, 2),
                       "asiento_mm": round(troquel.repisa_ancho_mm - h_rep, 3)}
    info = {
        "holgura_mm": troquel.holgura_mm,
        "holgura_vertical_mm": troquel.holgura_vertical_mm or troquel.holgura_mm,
        "repisa": repisa_info,
        "fuente": troquel.fuente,
        "volumen_troquel_mm3": int(pieza.sum()) * paso ** 3,
        "volumen_alojamiento_mm3": int(alojamiento.sum()) * paso ** 3,
        "volumen_holgura_mm3": holgura_vox * paso ** 3,
        "conserva": True,
        "indexa": idx,
        "llega_al_fondo": bool(llega),
        "base_bajo_troquel_mm": troquel.dejar_base_mm,
        "necesita_pines": bool(troquel.dejar_base_mm > 0),
        "sobresale_del_fondo_mm": round(fondo_pieza - fondo_modelo, 3),
        "piezas_del_alojamiento": int(piezas_aloj),
        "material_suelto_mm3": round(suelto_mm3, 3),
        "fraccion_suelta": round(fraccion_suelta, 6),
        "alojamiento_entero": bool(entero),
        # Descriptivo, no un veredicto: un troquel de arcada se sierra de lado a lado y apoya
        # contra aire en vestibular y lingual. Ver el encabezado del módulo.
        "contorno_contra_modelo": round(con_modelo, 3),
        "cuello_mm": None if cuello is None else round(cuello, 3),
        "conicidad_grados": troquel.conicidad_grados,
        "conicidad_alto_mm": troquel.conicidad_alto_mm,
        "conicidad_sueltos_mm3": round(sueltos_conicidad * paso ** 3, 3),
        "holgura_dinamica_mm": troquel.holgura_dinamica_mm,
        "zanja": zanja_info,
        "friccion": friccion_info,
    }
    avisos = []
    if not llega:
        avisos.append(
            f"el troquel NO llega al fondo del modelo: le faltan "
            f"{fondo_pieza - fondo_modelo:.2f} mm. Así no se puede empujar desde abajo y hay "
            f"que sacarlo haciendo palanca, que rompe el margen que uno quería ver.")
    if not entero:
        avisos.append(
            f"el corte partió el alojamiento: {suelto_mm3:.1f} mm³ ―el "
            f"{fraccion_suelta*100:.0f} %― quedan sueltos en {piezas_aloj-1} trozo(s). El "
            f"modelo se rompe al sacar el troquel. El corte cruza la arcada de lado a lado en "
            f"un punto donde la base no corre por debajo.")
    if friccion_info and friccion_info["vacias"]:
        avisos.append(
            f"la(s) barra(s) de fricción {', '.join(map(str, friccion_info['vacias']))} de {troquel.friccion_barras} no tienen "
            f"pared donde apoyar (en esa profundidad el modelo no rodea al troquel): el troquel queda apretado de un solo "
            f"lado y se corre hacia ahí. Cambiar la banda de profundidad o la cantidad de barras.")
    info["avisos"] = avisos
    info["aprueba"] = not avisos

    return {
        "troquel": Solido(grilla=pieza, origen=modelo.origen, paso=paso,
                          procedencia={"troquel": info}),
        "alojamiento": Solido(grilla=alojamiento, origen=modelo.origen, paso=paso,
                              procedencia={"alojamiento": info}),
        "info": info,
    }


def cortar_varios(modelo, contornos_2d: list, direccion_extraccion, troquel: Troquel, origen_plano=None,
                  margenes: list | None = None, zanja=None) -> dict:
    """VARIOS TROQUELES EN UN MODELO (los pilares de un puente, dos preparaciones en la misma arcada).

    Se cortan de a uno: el segundo sale del alojamiento que dejó el primero, y así. Antes, los contornos se cruzan
    entre sí: si dos prismas comparten material del modelo, ese material sería de los dos troqueles y no se corta
    (se dice cuáles). Si no se pisan pero quedan más cerca que dos holguras, el hueco de uno se come el borde del otro
    y entre ellos no queda pared del modelo: se dice la separación medida, sin negarse (los troqueles de un modelo
    aserrado se tocan por el hueco y está bien, pero el técnico tiene que saberlo).

    `margenes[k]`: la línea de margen del troquel k (o None), para su zanja."""
    from scipy import ndimage

    from solido_corona import Solido

    troquel.verificar()
    u = np.asarray(direccion_extraccion, float)
    u = u / np.linalg.norm(u)
    e1, e2 = _marco(u)
    paso = float(modelo.paso)
    if origen_plano is None:
        origen_plano = modelo.origen + np.array(modelo.grilla.shape) * paso / 2.0
    if len(contornos_2d) < 1:
        raise ValueError("no hay ningún contorno de troquel.")
    prismas = [modelo.grilla & _prisma(modelo, np.asarray(P, float), u, e1, e2, origen_plano) for P in contornos_2d]
    for i in range(len(prismas)):
        for j in range(i + 1, len(prismas)):
            comun = int((prismas[i] & prismas[j]).sum())
            if comun:
                raise ValueError(
                    f"los contornos de los troqueles {i + 1} y {j + 1} se pisan: {comun * paso ** 3:.1f} mm³ del modelo "
                    f"quedarían en los dos. Marcar el corte entre los dos dientes, no encima de uno.")
    separaciones = []
    for i in range(len(prismas)):
        di = ndimage.distance_transform_edt(~prismas[i], sampling=(paso,) * 3)
        for j in range(i + 1, len(prismas)):
            # entre centros de vóxel menos un paso: el hueco entre las caras, que es el material que hay en el medio
            sep = float(di[prismas[j]].min()) - paso if prismas[j].any() else float("inf")
            separaciones.append({"troqueles": [i + 1, j + 1], "separacion_mm": round(sep, 3),
                                 "pared_mm": round(sep - 2 * troquel.holgura_mm, 3)})

    actual, piezas, infos, avisos = modelo, [], [], []
    for k, P in enumerate(contornos_2d):
        m = (margenes or [None] * len(contornos_2d))[k]
        uno = len(contornos_2d) == 1   # con uno solo, sin margen, `cortar` se niega a la zanja (como siempre)
        r = cortar(actual, P, u, troquel, origen_plano=origen_plano, margen=m, zanja=zanja if (m is not None or uno) else None)
        piezas.append(r["troquel"])
        infos.append(r["info"])
        avisos += [(f"troquel {k + 1}: " if len(contornos_2d) > 1 else "") + a for a in r["info"]["avisos"]]
        if zanja and m is None and not uno:
            avisos.append(f"troquel {k + 1}: no tiene margen marcado adentro de su contorno, así que va sin zanja.")
        actual = r["alojamiento"]
    for s in separaciones:
        if s["pared_mm"] < paso:
            avisos.append(
                f"entre los troqueles {s['troqueles'][0]} y {s['troqueles'][1]} hay {s['separacion_mm']:.2f} mm: con "
                f"{troquel.holgura_mm:.2f} mm de holgura a cada lado no queda pared del modelo entre los dos. Se imprimen, "
                f"pero se sostienen sólo por la base y los pines.")
    # conservación del conjunto: troqueles + alojamiento final + lo que se fue en holguras y zanjas = el modelo
    tot = sum(int(p.grilla.sum()) for p in piezas) + int(actual.grilla.sum())
    if tot > int(modelo.grilla.sum()):
        raise ValueError("los troqueles y el alojamiento suman más que el modelo: algo se cortó dos veces.")
    return {"troqueles": piezas, "alojamiento": actual, "infos": infos, "separaciones": separaciones,
            "avisos": avisos, "aprueba": all(i["aprueba"] for i in infos) and not avisos}
