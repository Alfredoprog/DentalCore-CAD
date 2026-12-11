"""CORTAR CONTRA EL ANTAGONISTA — resolver la interferencia oclusal, no sólo informarla.

`contactos.py` MIDE la interferencia y devuelve la pieza. Eso está bien y no alcanza: el que
diseña quiere que se resuelva. Es lo que los CAD de laboratorio llaman cortar contra el antagonista.

CINCO COSAS QUE CONTRADICEN EL DISEÑO INGENUO

1. **El antagonista no tiene una sola posición.** Viene de un registro de mordida, y hay más de
   uno: el corte recibe cada malla CON su matriz 4×4, no mallas ya colocadas.

2. **Los grupos de oclusión van en plural** (primera y segunda mordida, oclusión dinámica). Tiene
   una consecuencia dura:

       Cortar sólo contra la céntrica deja una interferencia en lateralidad. Es la falla
       clínica clásica: la corona «entra bien» y el paciente choca al mover.

   Así que acá se corta contra **todos los grupos a la vez**, no contra uno.

3. **No cualquier antagonista sirve para cortar.** Arcadas registradas, escaneo digital, mordida
   en masilla, escaneo de movimiento: una **mordida en masilla no es el antagonista**: es una oblea
   que registra dónde se tocaron, no una copia de la anatomía de enfrente. Cortar contra ella
   talla la corona con la forma de la oblea. Ver `TIPOS_QUE_CORTAN`.

4. **Distancia al antagonista** — el corte deja una HOLGURA declarada, no toca a cero.

5. **Espesor mínimo, y un mínimo oclusal.** El corte puede adelgazar la pared por debajo del
   mínimo, o perforarla. Ese es el peligro real de esta función y es la razón por la que acá
   **se niega en vez de entregar una corona más fina**.

POR QUÉ LA NEGATIVA ES LA RESPUESTA ÚTIL. Si la corona no se puede bajar sin pasarse del
espesor mínimo, lo que está mal **no es la corona: es la preparación**. Falta reducción
oclusal. Decir cuántos micrones faltan es accionable ―el odontólogo talla eso y reescanea―
mientras que entregar una corona de 0,4 mm de pared no lo es: se fractura a los meses y nadie
sabe por qué.

CÓMO SE CORTA, SOBRE VÓXELES. La arcada opuesta es una **cáscara abierta**: un escaneo no es
un sólido y no se puede rellenar. Así que no se voxeliza como sólido. Por CADA GRUPO se
rasteriza su superficie en la grilla que ya tiene la corona y se etiquetan las dos regiones
que deja; la de «más allá» es la que avanza en la dirección oclusal, que es un dato que este
proyecto ya exige declarado (`colocar_corona.direccion_oclusal`).

    prohibido(g) = más_allá(g)  ∪  { d(superficie de g) ≤ holgura }
    cortada      = corona − ⋃ prohibido(g)

**Se unen las zonas prohibidas, no las superficies**, y eso no es un detalle de
implementación: la primera versión rasterizaba todos los antagonistas en una máscara y
etiquetaba. Dos superficies que se CRUZAN ―que es lo que hacen la céntrica y una excursiva―
parten la caja en tres o cuatro regiones, no en dos, así que el módulo se declaraba incapaz
justo en el caso para el que existe. La prueba lo agarró.

Y si la superficie de un grupo NO parte la grilla en dos ―porque ese escaneo tiene un agujero
encima de la pieza― **no se corta**: no se sabe dónde está el antagonista ahí, y rellenar el
agujero para poder seguir sería inventar la anatomía de enfrente.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

#: Los tipos de antagonista contra los que se puede cortar, y por qué los otros no.
#:
#: Los nombres son los de uso habitual en los CAD de laboratorio. La decisión de cuáles
#: sirven es nuestra y es geométrica: para cortar hace falta una SUPERFICIE que represente la
#: anatomía de enfrente.
TIPOS_QUE_CORTAN = {
    "arcadas_registradas": "RegisteredJaws — las dos arcadas escaneadas y registradas",
    "impresion_digital": "DigitalImpressionScan — impresión digital del antagonista",
}
TIPOS_QUE_NO_CORTAN = {
    "mordida_en_masilla":
        "MushBite — es una OBLEA que registra dónde se tocaron los dientes, no una copia de "
        "la anatomía de enfrente. Cortar contra ella talla la corona con la forma de la "
        "masilla. Sirve para posicionar el antagonista, no para reemplazarlo.",
    "marcador_de_movimiento":
        "MovementMarkerScan — son trayectorias del movimiento mandibular, no una superficie. "
        "Sirven para generar más grupos de oclusión, no para cortar.",
}


@dataclass(frozen=True)
class Antagonista:
    """La arcada opuesta en UN grupo de oclusión.

    `transformacion` es la matriz 4×4 que la coloca. Va aparte de los vértices a propósito, y
    no es formalismo: **el mismo escaneo del antagonista aparece en varios grupos con matrices
    distintas** ―céntrica, lateralidad, protrusiva― y transformarlo de antemano obligaría a
    copiar la malla una vez por grupo.
    """
    vertices: np.ndarray
    caras: np.ndarray
    tipo: str
    grupo: str = "céntrica"
    transformacion: np.ndarray = field(default_factory=lambda: np.eye(4))

    def verificar(self) -> None:
        if self.tipo in TIPOS_QUE_NO_CORTAN:
            raise ValueError(
                f"no se corta contra un antagonista de tipo «{self.tipo}»: "
                f"{TIPOS_QUE_NO_CORTAN[self.tipo]}")
        if self.tipo not in TIPOS_QUE_CORTAN:
            raise ValueError(
                f"«{self.tipo}» no es un tipo de antagonista conocido. Los que sirven para "
                f"cortar: {', '.join(TIPOS_QUE_CORTAN)}. Los que no, y por qué: "
                f"{', '.join(TIPOS_QUE_NO_CORTAN)}.")
        M = np.asarray(self.transformacion, float)
        if M.shape != (4, 4):
            raise ValueError(f"la transformación del grupo «{self.grupo}» no es una 4×4.")

    def colocados(self) -> np.ndarray:
        V = np.asarray(self.vertices, float)
        M = np.asarray(self.transformacion, float)
        return V @ M[:3, :3].T + M[:3, 3]


@dataclass(frozen=True)
class Holgura:
    """Cuánto dejar y hasta dónde se puede bajar, con de dónde salió cada número.

    Los tres son la distancia al antagonista, el espesor mínimo y el mínimo oclusal.

    OJO CON EL TERCERO. Se lo suele expresar como un desplazamiento sobre el mínimo general, sin
    decir si suma o resta. **Acá se declara el mínimo oclusal entero y no un offset**, para no
    codificar una interpretación que no se verificó.
    """
    distancia_antagonista_mm: float
    espesor_minimo_mm: float
    espesor_minimo_oclusal_mm: float
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                "la holgura oclusal no declara de dónde salen sus números. Deciden si la "
                "corona se puede morder y si aguanta; no se suponen.")
        if not (0.0 <= self.distancia_antagonista_mm < 2.0):
            raise ValueError(
                f"holgura al antagonista de {self.distancia_antagonista_mm} mm: fuera de "
                f"rango.")
        for n, v in (("mínimo", self.espesor_minimo_mm),
                     ("mínimo oclusal", self.espesor_minimo_oclusal_mm)):
            if not (0.1 < v < 3.0):
                raise ValueError(f"espesor {n} de {v} mm: fuera de rango.")


def cortar(corona: "Solido", antagonistas: list[Antagonista],  # noqa: F821
           holgura: Holgura, direccion_oclusal: np.ndarray) -> dict:
    """Baja la corona hasta despejar TODOS los grupos de oclusión, o se niega diciendo cuánto.

    Devuelve `{"solido", "aprueba", ...}`. El sólido cortado se devuelve **siempre**, para
    poder verlo; `aprueba` dice si se puede fabricar. Separar las dos cosas es a propósito: un
    corte que reprueba es exactamente lo que hay que mirar en pantalla.
    """
    from scipy import ndimage

    from solido_corona import Solido, rasterizar

    if not antagonistas:
        raise ValueError(
            "no hay ningún grupo de oclusión contra el que cortar. Un caso sin antagonista no "
            "se ajusta a ciegas: se avisa que falta.")
    for a in antagonistas:
        a.verificar()
    holgura.verificar()

    paso = float(corona.paso)
    # LA GUARDA, Y ESTA VEZ CON OTRA FORMA. En `ahuecar_corona` y en `fresado` el mínimo es de
    # 1,5 y 3,41 vóxeles porque ahí el parámetro SIEMPRE tiene que representarse. Acá una
    # holgura de CERO es legítima ―contacto buscado― y además se representa exacta, porque no
    # hay dilatación. Lo que no se puede representar es una holgura chica pero no nula.
    if 0.0 < holgura.distancia_antagonista_mm < paso * 1.5:
        raise ValueError(
            f"una holgura de {holgura.distancia_antagonista_mm*1000:.0f} µm no cabe en una "
            f"grilla de {paso*1000:.0f} µm: la dilatación agregaría cero vóxeles y el corte "
            f"saldría igual que con holgura nula. Poner 0 si se quiere contacto, o bajar el "
            f"paso.")

    u = np.asarray(direccion_oclusal, float)
    if u.shape != (3,) or not np.isfinite(u).all() or np.linalg.norm(u) < 1e-9:
        raise ValueError(
            "`direccion_oclusal` tiene que ser un vector de 3 no nulo. No se deduce acá: la "
            "superficie del antagonista deja dos lados y sin esto no se sabe cuál es el de "
            "afuera. Sale del antagonista, ver `colocar_corona.oclusal_desde_antagonista`.")
    u = u / np.linalg.norm(u)

    dims = corona.grilla.shape
    ix, iy, iz = np.indices(dims)
    P = (corona.origen + np.stack([ix, iy, iz], -1) * paso + paso / 2.0) @ u
    del ix, iy, iz

    # CADA GRUPO SE RESUELVE POR SEPARADO Y SE UNEN LAS ZONAS PROHIBIDAS, no las superficies.
    #
    # La primera versión rasterizaba los dos antagonistas en una sola máscara y etiquetaba las
    # regiones que dejaba. **Está mal y la prueba lo agarró:** dos superficies que se CRUZAN
    # ―que es lo que hacen la céntrica y una excursiva― parten la caja en tres o cuatro
    # regiones, no en dos, así que el módulo se declaraba incapaz y no cortaba nada. Justo en
    # el caso que esta función existe para resolver.
    #
    # Y separado sale mejor de todos modos: el agujero en un escaneo es de ESE grupo, y se
    # puede nombrar.
    prohibido = np.zeros(dims, bool)
    por_grupo = {}
    alcanza = False
    for a in antagonistas:
        sup = rasterizar(a.colocados(), np.asarray(a.caras), corona.origen, paso,
                         salida=np.zeros(dims, bool))
        por_grupo[a.grupo] = {"voxeles_superficie": int(sup.sum())}
        if not sup.any():
            por_grupo[a.grupo]["nota"] = "no llega a la caja de esta pieza"
            continue
        alcanza = True

        # Las dos regiones que deja ESTA superficie. Si no son dos, no parte la caja en un
        # adentro y un afuera: agujero en el escaneo, y no se corta.
        etiquetas, n = ndimage.label(~sup)
        if n != 2:
            return {"solido": corona, "aprueba": False, "corto": False,
                    "motivo": f"la superficie del antagonista del grupo «{a.grupo}» deja {n} "
                              f"regiones en la caja de esta pieza, no 2: no la parte en un "
                              f"adentro y un afuera. Suele ser un agujero en el escaneo justo "
                              f"encima de la pieza. NO se corta: dónde está el antagonista "
                              f"ahí no se sabe.",
                    "voxeles_por_grupo": por_grupo}

        medias = [P[etiquetas == k].mean() for k in (1, 2)]
        mas_alla = etiquetas == (1 + int(np.argmax(medias)))
        p_g = mas_alla | sup
        if holgura.distancia_antagonista_mm > 0:
            d = ndimage.distance_transform_edt(~sup, sampling=(paso,) * 3)
            p_g = p_g | (d <= holgura.distancia_antagonista_mm)
        por_grupo[a.grupo]["voxeles_que_quita"] = int((corona.grilla & p_g).sum())
        prohibido |= p_g

    if not alcanza:
        return {"solido": corona, "aprueba": True, "corto": False,
                "volumen_quitado_mm3": 0.0, "profundidad_corte_mm": 0.0,
                "grupos": [a.grupo for a in antagonistas],
                "motivo": "ningún grupo de oclusión llega a la caja de esta pieza: no hay "
                          "interferencia que resolver.",
                "voxeles_por_grupo": por_grupo}

    antes = corona.grilla
    g = antes & ~prohibido
    quitado = int((antes & ~g).sum())
    if not g.any():
        return {"solido": Solido(grilla=g, origen=corona.origen, paso=paso), "aprueba": False,
                "corto": True, "motivo":
                    "el corte se lleva la corona entera: el antagonista está por debajo del "
                    "margen. O la mordida está mal registrada, o no hay espacio para ninguna "
                    "restauración en esa pieza.",
                "voxeles_por_grupo": por_grupo}

    # ¿SIGUE SIENDO UNA SOLA PIEZA? El corte puede partir la cáscara en dos, y las dos mitades
    # se ven bien por separado.
    _, piezas = ndimage.label(g)

    proc = dict(corona.procedencia)
    proc.update(corte_antagonista={
        "grupos": [a.grupo for a in antagonistas],
        "tipos": sorted({a.tipo for a in antagonistas}),
        "holgura_mm": holgura.distancia_antagonista_mm,
        "fuente": holgura.fuente,
        "voxeles_quitados": quitado})
    cortada = Solido(grilla=g, origen=corona.origen, paso=paso, procedencia=proc)

    # PROFUNDIDAD DEL CORTE: cuánto había que bajar. Es la distancia máxima, dentro de lo que
    # se quitó, al material que quedó. Da el número que el odontólogo necesita: cuánta
    # reducción oclusal falta si esto no cierra.
    if quitado:
        dq = ndimage.distance_transform_edt(~g, sampling=(paso,) * 3)
        profundidad = float(dq[antes & ~g].max())
    else:
        profundidad = 0.0

    return {
        "solido": cortada,
        "corto": bool(quitado),
        "aprueba": piezas == 1,
        "piezas": int(piezas),
        "volumen_quitado_mm3": quitado * paso ** 3,
        "profundidad_corte_mm": profundidad,
        "grupos": [a.grupo for a in antagonistas],
        "voxeles_por_grupo": por_grupo,
        "motivo": None if piezas == 1 else
        f"el corte partió la corona en {piezas} piezas sueltas. La interferencia atravesaba "
        f"la pieza de lado a lado.",
    }


def verificar_tras_corte(res: dict, material_espesor_minimo_mm: float,
                         holgura: Holgura) -> dict:
    """¿La corona cortada AGUANTA? Y si no, cuánta reducción oclusal falta.

    Se mide aparte del corte a propósito. El corte es geometría y siempre se puede hacer; si
    aguanta o no es una pregunta de material, y la respuesta accionable no es «no se puede»
    sino **cuántos micrones de reducción faltan en el muñón**.
    """
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from validar_malla import espesor_local

    s = res["solido"]
    if not s.grilla.any():
        raise ValueError("no hay pieza que medir: el corte la dejó vacía.")
    e = espesor_local(s.grilla, (s.paso,) * 3, paso_mm=s.paso / 2.0)
    v = e[s.grilla]
    p1 = float(np.percentile(v, 1.0))
    exigido = max(float(material_espesor_minimo_mm), holgura.espesor_minimo_oclusal_mm)
    falta = max(exigido - p1, 0.0)
    return {
        "p1_mm": p1,
        "exigido_mm": exigido,
        "aprueba": bool(res.get("aprueba") and falta <= 0.0),
        "reduccion_oclusal_faltante_mm": falta,
        "que_hacer": None if falta <= 0 else
        f"con esta preparación la corona no entra sin quedar por debajo del mínimo: le "
        f"faltan {falta*1000:.0f} µm de pared. **Lo que hay que corregir es el muñón, no la "
        f"corona**: reducir {falta*1000:.0f} µm más en oclusal y volver a escanear. Bajar la "
        f"corona igual entrega una pieza que se fractura a los meses.",
    }
