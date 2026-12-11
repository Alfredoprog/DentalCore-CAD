"""AHUECAR LA CORONA: espaciador de cemento, espesor de pared y bloqueo de retenciones.

QUÉ FALTA DESPUÉS DE RECORTAR. `solido_corona.py` deja un diente macizo cortado al margen.
Una corona es una CÁSCARA: su cara externa es la anatomía y su cara interna copia la
preparación, separada de ella por el espacio del cemento.

    cáscara = corona_recortada − (preparación ⊕ espaciador)

Sobre vóxeles, esa dilatación y esa resta son exactas. Con booleanas de mallas, la resta se
hace justo donde las dos superficies son casi paralelas —toda la pared del muñón— que es
donde fallan.

LOS TRES NÚMEROS QUE NO SON NUESTROS.

    · el ESPACIADOR de cemento,
    · el ESPESOR MÍNIMO de pared,
    · y ambos dependen del MATERIAL.

Van por material (disilicato, zirconia, porcelana): cada uno lleva su espaciador y su espesor
mínimo, y los valores los publica el fabricante del material.

Y no se inventan. Una corona de zirconia y una de disilicato no llevan el mismo espesor
mínimo, y una constante única está mal para dos de los tres materiales. Así que acá el
material es un dato con **procedencia obligatoria**, igual que la escala en
`procedencia.py`: si no se declara de dónde salió el número, no se ahueca.

Es el mismo patrón de `PEDIDO_FABRICANTES.md`: los valores se le piden a quien responde por
ellos.

EL BLOQUEO DE RETENCIONES no se reimplementa. `via_insercion.py` ya lo resuelve con la
definición geométrica exacta —el barrido del modelo a lo largo de la vía de inserción— y
transfiere tal cual: bloquear retenciones en una preparación es el mismo problema que en una
férula.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


#: Ancho de la BANDA CERVICAL: la franja, medida desde el margen hacia oclusal, donde el
#: espacio de cemento vale CERO y la corona apoya directo contra el muñón.
#:
#: NO ES UN DETALLE DE ACABADO. Una corona tiene que ASENTAR sobre la línea de terminación:
#: es su tope. Si hay cemento ahí, no hay tope ―la corona flota, el ajuste marginal se pierde
#: y la brecha queda expuesta al medio bucal―. Por eso el espacio arranca medio a un
#: milímetro por encima del margen y esa banda va a cero.
#:
#: Los CAD de laboratorio lo parametrizan igual: inicio del espaciador, fin y espesor
#: por separado. La primera versión de este módulo dilataba UNIFORME y ponía cemento hasta el
#: borde mismo del margen; el defecto no lo detectaba ninguna de las 52 pruebas, porque el
#: espesor de pared, la topología y el presupuesto de error daban todos bien.
BANDA_CERVICAL_MM = 0.7

#: Sobre cuánto se pasa de cero al espaciador completo. Un escalón en el intradós concentra
#: tensión y además una fresa no lo puede reproducir: la transición tiene que ser rampa.
RAMPA_MM = 0.5


@dataclass(frozen=True)
class Material:
    """Un material de restauración con sus cotas y de dónde salieron.

    `fuente` NO es documentación: es un requisito. `ahuecar()` se niega a trabajar con un
    material cuya fuente esté vacía o diga que es supuesta. Un espesor mínimo inventado
    produce una corona que se ve perfecta y se fractura en boca.
    """
    nombre: str
    espaciador_mm: float
    espesor_minimo_mm: float
    fuente: str
    #: Dónde empieza el espacio de cemento, medido desde el margen. Ver `BANDA_CERVICAL_MM`.
    banda_cervical_mm: float = BANDA_CERVICAL_MM
    rampa_mm: float = RAMPA_MM

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                f"el material «{self.nombre}» no declara de dónde salen su espaciador "
                f"({self.espaciador_mm} mm) ni su espesor mínimo ({self.espesor_minimo_mm} mm). "
                f"Esos dos números deciden si la corona asienta y si aguanta, y no se "
                f"suponen: se le piden al fabricante del material. Ver PEDIDO_FABRICANTES.md.")
        if not (0.0 < self.espaciador_mm < 0.5):
            raise ValueError(
                f"espaciador de {self.espaciador_mm} mm: fuera de todo rango de cementado.")
        if not (0.1 < self.espesor_minimo_mm < 3.0):
            raise ValueError(
                f"espesor mínimo de {self.espesor_minimo_mm} mm: fuera de rango.")
        if not (0.0 <= self.banda_cervical_mm < 3.0):
            raise ValueError(
                f"banda cervical de {self.banda_cervical_mm} mm: fuera de rango.")
        if self.banda_cervical_mm == 0.0:
            raise ValueError(
                "banda cervical de 0 mm: el espacio de cemento llegaría hasta el margen y la "
                "corona no tendría dónde asentar. Si de verdad se quiere eso, hay que "
                "declararlo con un valor chico y su fuente, no con cero.")


def mascara_intrados(corona: "Solido", preparacion: np.ndarray,  # noqa: F821
                     material: Material,
                     margen: np.ndarray | None = None) -> tuple[np.ndarray, str | None]:
    """La CAVIDAD: la preparación más el espacio de cemento, en la grilla de la corona.

    Se saca aparte de `ahuecar()` porque hay más de un interesado. El otro es `fresado.py`:
    la validación de fabricabilidad sólo tiene sentido **sobre el intradós** ―una fresadora
    redondea los surcos oclusales y eso es normal y aceptado; lo que no puede redondear es la
    cara que asienta sobre el muñón―. Sin la máscara habría que recalcularla allá y las dos
    copias se separarían en la primera corrección.

    Devuelve `(mascara, aviso)`.
    """
    from scipy import ndimage

    material.verificar()
    P = np.asarray(preparacion, bool)
    if P.shape != corona.grilla.shape:
        raise ValueError(
            f"la preparación está en una grilla de {P.shape} y la corona en una de "
            f"{corona.grilla.shape}. No se remuestrea a ciegas: las dos tienen que venir "
            f"de la misma grilla local.")
    if not P.any():
        raise ValueError("la máscara de la preparación está vacía.")

    # EL ESPACIADOR TIENE QUE CABER EN LA GRILLA.
    #
    # La transformada de distancia sobre vóxeles devuelve múltiplos del paso: si el espaciador
    # es más chico que un vóxel, `d <= espaciador` no marca NINGUNO y la dilatación agrega
    # CERO. La cáscara sale sin espacio de cemento y eso no se ve: la corona se ve perfecta y
    # no entra ―o entra a presión y fractura el muñón―.
    #
    # Pasó de verdad el 29/08/2026, y de la peor manera: la prueba se había adelgazado de
    # 0,05 a 0,10 mm para que corriera rápido, el espaciador de 80 µm dejó de caber, y la
    # prueba siguió en verde afirmando que el espaciador estaba.
    minimo = corona.paso * 1.5
    if material.espaciador_mm < minimo:
        raise ValueError(
            f"el espaciador de {material.espaciador_mm*1000:.0f} µm no cabe en una grilla de "
            f"{corona.paso*1000:.0f} µm: hacen falta al menos {minimo*1000:.0f} µm para "
            f"representarlo. Con un paso más grueso la dilatación agrega CERO vóxeles y la "
            f"corona sale sin espacio de cemento, que se ve idéntica y no entra. Bajar el "
            f"paso de la grilla o declarar un espaciador mayor.")

    # Dilatar = todo lo que esté a menos del espaciador de la preparación. Con la transformada
    # de distancia es exacto y no depende de la forma del elemento estructurante, que es lo
    # que pasa con una dilatación binaria iterada.
    d = ndimage.distance_transform_edt(~P, sampling=(corona.paso,) * 3)

    if margen is None:
        aviso = ("SIN MARGEN: el espaciador sale uniforme y llega hasta la terminación. La "
                 "corona no tendría dónde asentar. Sólo válido en banco de prueba.")
        umbral = np.full(d.shape, material.espaciador_mm, np.float32)
    else:
        aviso = None
        # Altura de cada vóxel SOBRE el margen, sector por sector. Se interpola directo de la
        # curva, igual que en `solido_corona.recortar_por_margen` y por la misma razón:
        # promediar por sectores perdía 83 µm.
        M = np.asarray(margen, float)
        if len(M) < 8:
            raise ValueError("la curva de margen tiene muy pocos puntos.")
        cxy = M[:, :2].mean(0)
        th_m = np.arctan2(M[:, 1] - cxy[1], M[:, 0] - cxy[0])
        o = np.argsort(th_m)
        th_e = np.concatenate([th_m[o] - 2 * np.pi, th_m[o], th_m[o] + 2 * np.pi])
        z_e = np.concatenate([M[o, 2]] * 3)

        gx, gy, gz = [corona.origen[k] + np.arange(corona.grilla.shape[k]) * corona.paso
                      + corona.paso / 2 for k in range(3)]
        th = np.arctan2((gy - cxy[1])[None, :, None] * np.ones_like(d),
                        (gx - cxy[0])[:, None, None] * np.ones_like(d))
        alt = gz[None, None, :] - np.interp(th, th_e, z_e)

        # Rampa: 0 en la banda cervical, el espaciador completo de `banda+rampa` para arriba.
        t = np.clip((alt - material.banda_cervical_mm) / max(material.rampa_mm, 1e-6), 0.0, 1.0)
        umbral = (material.espaciador_mm * (0.5 - 0.5 * np.cos(np.pi * t))).astype(np.float32)

    return P | (d <= umbral), aviso


def ahuecar(corona: "Solido", preparacion: np.ndarray, material: Material,  # noqa: F821
            margen: np.ndarray | None = None) -> "Solido":
    """La cáscara: la corona menos la preparación dilatada por el espaciador.

    `preparacion` es una máscara booleana EN LA MISMA GRILLA que la corona. Ponerla ahí ―
    voxelizar el muñón del escaneo en la grilla local de la pieza― es trabajo de la colocación.

    `margen` es la curva de terminación. **Sin ella el espaciador sale uniforme y llega hasta
    el margen**, que es el defecto que este módulo tenía: la corona queda sin tope y no
    asienta. Se acepta `None` sólo para bancos de prueba de geometría, y avisa.
    """
    from solido_corona import Solido

    intrados, aviso = mascara_intrados(corona, preparacion, material, margen)

    g = corona.grilla & ~intrados
    if not g.any():
        raise ValueError(
            "la cáscara quedó vacía: la preparación dilatada se come toda la corona. O el "
            "muñón es más grande que el diente, o están mal colocados uno respecto del otro.")

    proc = dict(corona.procedencia)
    proc.update(ahuecado={"material": material.nombre,
                          "espaciador_mm": material.espaciador_mm,
                          "banda_cervical_mm": material.banda_cervical_mm,
                          "rampa_mm": material.rampa_mm,
                          "aviso": aviso,
                          "espesor_minimo_mm": material.espesor_minimo_mm,
                          "fuente": material.fuente,
                          "voxeles_corona": int(corona.grilla.sum()),
                          "voxeles_cascara": int(g.sum())})
    return Solido(grilla=g, origen=corona.origen, paso=corona.paso, procedencia=proc)


def verificar_espesor(cascara: "Solido", material: Material,  # noqa: F821
                      percentil: float = 1.0, paso_mm: float | None = None) -> dict:
    """¿Aguanta la pared? Espesor local por esfera inscrita, no por rayos.

    Se reusa `validar_malla.espesor_local`, que ya implementa Hildebrand-Rüegsegger. La razón
    de no medir con rayos está escrita allá y vale igual acá: en una arista cóncava el rayo
    cruza a la pared de al lado y devuelve un número que no es un espesor ―sobre el caso 105
    esa diferencia era de casi tres veces―.

    **Se informa un percentil bajo y no el mínimo absoluto.** El mínimo de una máscara de
    vóxeles siempre encuentra un vóxel aislado en un borde y da un número pesimista que no
    representa la pared. El p1 sí.

    OJO CON EL PASO DE `espesor_local`. Su valor por defecto es 0,25 mm, y como el espesor
    sale como `2·R`, eso lo **cuantiza en escalones de 0,5 mm**. Para hueso ―que es para lo
    que se escribió― da igual; para una pared de corona es inservible: todo el rango que
    importa va de 0,5 a 1,5 mm, o sea dos escalones. Medido: una cáscara de 1,42 mm daba
    1,000 mm, y cambiar el espaciador de 80 a 300 µm **no movía el número**.

    Acá el paso se ata al vóxel: la mitad del paso de la grilla. No tiene sentido pedirle más
    resolución que la que tiene el sólido.
    """
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from validar_malla import espesor_local

    material.verificar()
    paso = float(paso_mm) if paso_mm else cascara.paso / 2.0
    e = espesor_local(cascara.grilla, (cascara.paso,) * 3, paso_mm=paso)
    v = e[cascara.grilla]
    if v.size == 0:
        raise ValueError("la cáscara está vacía: no hay pared que medir.")
    p = float(np.percentile(v, percentil))
    fino = float((v < material.espesor_minimo_mm).mean())
    return {"p1_mm": p, "mediana_mm": float(np.median(v)), "max_mm": float(v.max()),
            "paso_medicion_mm": paso,
            "fraccion_bajo_minimo": fino,
            "minimo_exigido_mm": material.espesor_minimo_mm,
            "aprueba": bool(p >= material.espesor_minimo_mm),
            "material": material.nombre, "fuente": material.fuente}
