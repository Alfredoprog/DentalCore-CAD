"""¿SE PUEDE FABRICAR? La restricción del diámetro de fresa.

EL PROBLEMA. Una fresa es una herramienta con un radio. Un cóncavo de la pieza más cerrado
que ese radio **no se puede fresar**: la herramienta no entra y deja material. La pieza sale
distinta de la diseñada, y en el intradós de una corona eso significa que no asienta.

Nosotros veníamos verificando espesor de pared, topología, retenciones, contactos y
presupuesto de error. Nada de eso ve este defecto: **una corona que pasa todas nuestras
validaciones puede ser infabricable en una fresadora.** El hallazgo sale de leer los
parámetros de los CAD de laboratorio ―`MillingDiameter`, `MillingDiameterEverywhere`,
`AbutmentMillingDiameter`, `CompensatorMillingToolDiameter`― y no encontrar el equivalente
nuestro.

CÓMO SE MIDE, Y POR QUÉ NO ES "BUSCAR CURVATURAS".

La tentación es calcular la curvatura de la malla y marcar dónde el radio cóncavo baja del
radio de la fresa. Es frágil ―la curvatura discreta sobre una malla de marching cubes es
ruido― y además contesta la pregunta equivocada: lo que importa no es la curvatura en un
punto sino **si la bola llega**, que es una propiedad de todo el entorno.

La formulación exacta es morfológica y es la misma en la que ya trabajamos:

    posiciones válidas del centro   C = { c ∈ aire : dist(c, material) ≥ R }
    lo que la fresa barre           B = C ⊕ bola(R)
    material que queda              sobrante = aire − B

`sobrante` es exactamente el material que la fresadora no puede sacar. Sobre vóxeles las dos
operaciones son transformadas de distancia, que es lo que ya usa `ahuecar_corona`. No hay
curvaturas, no hay casos degenerados, y el resultado tiene unidades de volumen y de longitud.

(Es la clausura morfológica: `pieza_fresada = cierre(pieza, bola R)`. La escribo como barrido
porque así se lee la física ―una bola que entra por donde puede― y porque la variante «5 ejes»
o «3 ejes» es un cambio en el conjunto C, no en el resto.)

QUÉ NÚMERO SE INFORMA. Para cada vóxel sobrante, su distancia al material diseñado. El máximo
de eso es **cuánto se levanta la superficie fabricada por encima de la diseñada**, en
milímetros. Tiene tres virtudes: es una longitud comparable con la tolerancia clínica, tiene
valor analítico conocido en formas simples ―ver `pruebas/fresado.py`― y no depende de cómo
esté triangulada la malla.

    · arista cóncava de 90°     →  (1 − 1/√2)·R = 0,293·R
    · hueco esférico de radio r < R  →  r  (queda relleno entero)
    · hueco esférico de radio r > R  →  0

POR QUÉ UN UMBRAL Y NO UN SÍ/NO. Los CAD de laboratorio lo tratan como bandera. Un criterio binario «el radio
cóncavo es menor que la fresa» reprueba geometrías que en la práctica son perfectamente
fabricables: una transición suave con radio apenas menor que la herramienta deja unos pocos
micrones de material, y unos pocos micrones los absorbe el cemento. Lo que importa no es si
sobra material sino **cuánto**. Por eso se informa una longitud y se compara contra una
tolerancia declarada.

DÓNDE SE APLICA. Por defecto, **sólo en el intradós**. Una fresadora redondea los surcos
oclusales de cualquier corona y eso está aceptado desde siempre ―es la razón por la que las
coronas fresadas tienen la anatomía más blanda que las impresas―. Lo que no puede redondear
es la cara que asienta sobre el muñón. `cavidad=None` aplica la restricción a la pieza
entera, que es el `MillingDiameterEverywhere` de ellos.

LO QUE ESTA VALIDACIÓN NO DICE. Que la fresa **llegue** hasta ahí. El conjunto C de arriba
admite cualquier posición del centro, incluso una encerrada; una fresadora real tiene un
número de ejes, un vástago que también choca, y un eje de la pieza en el blank. Esto es la
cota optimista: **lo que reprueba acá es infabricable seguro; lo que aprueba puede todavía
ser inalcanzable por acceso.** Se declara así a propósito y no se disimula.

Y no aplica igual a impresión 3D, donde el límite es otro ―el tamaño de vóxel de la máquina y
los soportes―. Pero un CAD que exporta a un laboratorio no sabe con qué se va a fabricar, así
que el parámetro tiene que existir y ser declarable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

#: Radio mínimo de la fresa, EN VÓXELES, para que la validación pueda ver algo.
#:
#: NO es un número elegido ni copiado: sale de la misma fórmula que la prueba verifica. El
#: cóncavo más cerrado que puede existir es una arista de 90°, y ahí el sobrante mide
#: (1 − 1/√2)·R. Para que ese sobrante ocupe aunque sea UN vóxel hace falta
#:
#:     (1 − 1/√2)·R ≥ paso   →   R ≥ 3,41 · paso
#:
#: Por debajo de eso la validación no ve ni el peor cóncavo que existe: devuelve cero y
#: aprueba. **Aprobar de gratis es la peor forma de fallar** para una validación de
#: fabricabilidad, porque además da confianza.
#:
#: La primera versión copió el 1,5 del espaciador de cemento de `ahuecar_corona`. Estaba mal
#: y la prueba lo agarró: sobre una grilla de 0,32 mm, una fresa de Ø1,2 pasaba esa guarda y
#: aun así devolvía CERO sobrante sobre una arista de 90° que tiene 176 µm. Un umbral copiado
#: de otro módulo no es un umbral: es una coincidencia.
MINIMO_VOXELES_RADIO = 1.0 / (1.0 - 1.0 / math.sqrt(2.0))     # = 3,414


@dataclass(frozen=True)
class Fresa:
    """Una herramienta de fresado con su diámetro y de dónde salió el número.

    `fuente` es un requisito, no documentación, por la misma razón que en `Material`: el
    diámetro de la fresa más chica de un laboratorio es un dato **del laboratorio**, no una
    constante universal. Va de 0,3 mm en fresadoras de disilicato a 1,0 mm o más en equipos
    que sólo hacen zirconia. Poner un valor supuesto acá haría lo peor que puede hacer una
    validación: **aprobar piezas infabricables**, que es peor que no validar, porque encima
    da confianza.

    Es el mismo tipo de dato que los espesores por material, pero el interlocutor es otro:
    aquéllos los responde el fabricante del material, éste el laboratorio que fresa. Lo
    que hay que preguntarle está en `DENTALCORE_CAD.md`, «Lo que hay que pedirle al
    laboratorio».
    """
    nombre: str
    diametro_mm: float
    fuente: str

    @property
    def radio_mm(self) -> float:
        return self.diametro_mm / 2.0

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                f"la fresa «{self.nombre}» no declara de dónde sale su diámetro "
                f"({self.diametro_mm} mm). Ese número decide si la pieza se puede fabricar y "
                f"varía por laboratorio y por material; suponerlo hace que la validación "
                f"apruebe piezas infabricables. Se le pide al laboratorio. Ver "
                f"DENTALCORE_CAD.md.")
        if not (0.1 < self.diametro_mm < 6.0):
            raise ValueError(
                f"diámetro de fresa de {self.diametro_mm} mm: fuera de todo rango de fresado "
                f"dental (0,3 a 3 mm es lo habitual).")


def verificar_fresado(pieza: "Solido", fresa: Fresa,  # noqa: F821
                      cavidad: np.ndarray | None = None,
                      tolerancia_mm: float | None = None) -> dict:
    """Cuánto material deja la fresa que el diseño no pedía.

    `pieza`   el sólido diseñado, en su grilla local.
    `cavidad` dónde se aplica la restricción. Lo normal es el intradós ―
              `ahuecar_corona.mascara_intrados()`―. `None` = la pieza entera
              (`MillingDiameterEverywhere`).
    `tolerancia_mm` cuánto sobrante se acepta. Si no se declara, se usa **un vóxel**, que no
              es un criterio clínico sino el piso de lo que la grilla puede representar: por
              debajo de eso el número es discretización, no geometría. El criterio clínico lo
              pone quien llama ―en una corona, el espaciador de cemento: lo que sobra por
              debajo del espaciador todavía entra―.
    """
    from scipy import ndimage

    fresa.verificar()
    S = np.asarray(pieza.grilla, bool)
    paso = float(pieza.paso)
    R = fresa.radio_mm

    # LA FRESA TIENE QUE CABER EN LA GRILLA. Ver `MINIMO_VOXELES_RADIO`: con la grilla gruesa
    # respecto de la herramienta, el sobrante da CERO y la pieza aprueba siempre.
    if R < paso * MINIMO_VOXELES_RADIO:
        raise ValueError(
            f"la fresa de {fresa.diametro_mm*1000:.0f} µm de diámetro (radio "
            f"{R*1000:.0f} µm) no se puede validar en una grilla de {paso*1000:.0f} µm: "
            f"hacen falta al menos {paso*MINIMO_VOXELES_RADIO*2*1000:.0f} µm de diámetro. "
            f"Por debajo de eso ni el peor cóncavo posible ―una arista de 90°, que deja "
            f"(1−1/√2)·R = {0.293*R*1000:.0f} µm― llega a ocupar un vóxel: el sobrante da "
            f"CERO y la pieza aprueba de gratis. Bajar el paso de la grilla a "
            f"{R/MINIMO_VOXELES_RADIO*1000:.0f} µm o menos.")

    if cavidad is not None:
        cav = np.asarray(cavidad, bool)
        if cav.shape != S.shape:
            raise ValueError(
                f"la cavidad está en una grilla de {cav.shape} y la pieza en una de "
                f"{S.shape}. Tienen que venir de la misma grilla local.")
        if not cav.any():
            raise ValueError("la máscara de la cavidad está vacía.")
    else:
        cav = None

    # HAY QUE ACOLCHAR. La bola tiene que poder estar afuera de la pieza; si el borde de la
    # grilla queda a menos de R, no hay posiciones válidas del centro ahí y el sobrante sale
    # inventado contra la pared de la grilla.
    n = int(math.ceil(R / paso)) + 2
    Sp = np.pad(S, n, constant_values=False)
    m = (slice(n, -n),) * 3

    d_material = ndimage.distance_transform_edt(~Sp, sampling=(paso,) * 3)
    centros = d_material >= R                       # dónde puede estar el centro de la fresa
    if not centros.any():
        raise ValueError(
            "no hay ninguna posición válida para el centro de la fresa: la herramienta es "
            "más grande que todo el aire alrededor de la pieza.")
    # El barrido: todo lo que queda a menos de R de un centro válido.
    barrido = ndimage.distance_transform_edt(~centros, sampling=(paso,) * 3) <= R
    del centros

    sobrante = (~Sp) & (~barrido)
    del barrido, Sp
    sobrante = sobrante[m]
    altura = d_material[m]                          # distancia de cada vóxel al material
    del d_material

    if cav is not None:
        sobrante &= cav

    tol = float(tolerancia_mm) if tolerancia_mm is not None else paso
    n_vox = int(sobrante.sum())
    if n_vox == 0:
        peor, punto, comps = 0.0, None, 0
    else:
        h = altura[sobrante]
        peor = float(h.max())
        i = np.argmax(np.where(sobrante, altura, -1.0))
        punto = (np.asarray(np.unravel_index(i, sobrante.shape), float) * paso
                 + np.asarray(pieza.origen, float) + paso / 2)
        _, comps = ndimage.label(sobrante)

    return {
        "sobrante_mm3": n_vox * paso ** 3,
        "sobrante_voxeles": n_vox,
        "zonas": int(comps),
        "altura_max_mm": peor,
        "punto_peor_mm": None if punto is None else [round(float(x), 3) for x in punto],
        "tolerancia_mm": tol,
        "tolerancia_declarada": tolerancia_mm is not None,
        # La altura se lee de una transformada de distancia sobre vóxeles, así que viene
        # CUANTIZADA en pasos de grilla y SIEMPRE POR DEBAJO del valor real ―medido contra la
        # arista de 90°: analítico − paso < medido ≤ analítico―. El sesgo va hacia el lado
        # peligroso, así que se declara en el resultado y no sólo en la documentación.
        "cuanto_mm": paso,
        "sesgo": "la altura se subestima hasta en un paso de grilla",
        "aprueba": bool(peor <= tol),
        "alcance": "intradós" if cav is not None else "pieza entera",
        "fresa": fresa.nombre, "diametro_mm": fresa.diametro_mm, "fuente": fresa.fuente,
        # Lo que esta validación NO comprueba, escrito en el resultado y no sólo en el
        # docstring, porque el resultado es lo que va a mirar quien decida fabricar.
        "no_verifica": "el acceso de la herramienta: se admite cualquier posición del centro. "
                       "Lo que reprueba acá es infabricable seguro; lo que aprueba puede "
                       "todavía ser inalcanzable por número de ejes o por el vástago.",
    }


def radio_minimo_fresable(pieza: "Solido", fresa_maxima_mm: float,  # noqa: F821
                          cavidad: np.ndarray | None = None,
                          tolerancia_mm: float | None = None,
                          pasos: int = 6) -> dict:
    """La fresa más grande que todavía fabrica esta pieza dentro de la tolerancia.

    Sirve para lo contrario que `verificar_fresado`: en vez de «¿pasa con esta herramienta?»,
    contesta «¿qué herramienta hace falta?», que es el dato que se le manda al laboratorio.

    Busca por bisección sobre el diámetro. Cada evaluación es dos transformadas de distancia,
    así que `pasos` se paga caro; 6 dan una resolución del orden del 2 % del rango.
    """
    marca = "sondeo interno de radio_minimo_fresable, no es un dato de laboratorio"
    lo = 2.0 * MINIMO_VOXELES_RADIO * pieza.paso        # la más chica que la grilla resuelve
    hi = float(fresa_maxima_mm)
    if hi <= lo:
        raise ValueError(
            f"el tope de {hi} mm está por debajo de lo que esta grilla de "
            f"{pieza.paso*1000:.0f} µm puede validar (Ø{lo:.3f} mm). No hay nada que buscar.")
    # Si ni la fresa más chica representable pasa, no hay respuesta y decirlo es mejor que
    # devolver ese piso como si fuera un resultado.
    mejor = verificar_fresado(pieza, Fresa("piso", lo, marca), cavidad, tolerancia_mm)
    if not mejor["aprueba"]:
        return {"diametro_max_mm": None, "medido": mejor,
                "motivo": f"ni la fresa más chica que esta grilla resuelve (Ø{lo:.3f} mm) "
                          f"deja el sobrante por debajo de la tolerancia."}
    for _ in range(int(pasos)):
        d = (lo + hi) / 2
        r = verificar_fresado(pieza, Fresa("sondeo", d, marca), cavidad, tolerancia_mm)
        if r["aprueba"]:
            lo, mejor = d, r
        else:
            hi = d
    return {"diametro_max_mm": round(lo, 3), "medido": mejor}
