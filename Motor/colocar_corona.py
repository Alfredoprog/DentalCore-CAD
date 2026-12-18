"""COLOCAR la corona de biblioteca sobre el margen del paciente.

ES EL ESLABÓN QUE FALTABA. La biblioteca existe (`biblioteca_coronas.py`), la adaptación al
margen existe (`adaptar_corona.py`), la generación del sólido existe (`solido_corona.py`),
pero nadie las unía: había que darle a la adaptación una corona YA puesta en el marco del
paciente, y ponerla ahí es este módulo.

QUÉ DEFINE LA COLOCACIÓN. El margen, y casi nada más:

  · DÓNDE      — el centroide de la curva;
  · CUÁN GRANDE — su radio medio contra el de la corona de biblioteca;
  · EN QUÉ PLANO — el plano de mejor ajuste de la curva.

LO QUE EL MARGEN NO PUEDE DECIR, Y POR ESO SE PIDE. El plano de una curva cerrada tiene DOS
normales, y elegir la equivocada pone la corona **al revés** —oclusal hacia la raíz—. Es la
misma clase de error que el STL espejado o el registro reflejado: se ve como un diente
perfectamente normal, del lado que no es.

Así que `direccion_oclusal` es un **argumento obligatorio**. Hay un ayudante que la deduce del
antagonista ―que por definición está del lado oclusal― y si no hay antagonista, no se adivina.

`colocar` es la versión de una sola escala. `colocar_por_eje` (abajo) escala por eje de la pieza —MD por los
contactos con los vecinos (`contactos_vecinos`), VL por el margen, OG por el antagonista— y es la de la etapa 7.

LA ROTACIÓN ALREDEDOR DEL EJE tampoco sale del margen: una curva cerrada casi circular no
distingue vestibular de lingual. Se toma de `ejes_pieza.py` cuando hay segmentación, o del
vector que se pase. Sin eso la corona queda girada y las cúspides caen donde no van.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import numpy as np
from distancia import mas_cercano

# La biblioteca vive en el front porque es lo que el visor tiene que servir, y el Motor la lee
# desde ahí en vez de tener una segunda copia. Son 14 piezas de 1,1 MB: duplicarlas para que
# cada área tenga la suya es garantizar que un día una esté vieja.
# En la app de escritorio el Motor está congelado y la biblioteca viaja como recurso aparte: la ventana le pasa la
# carpeta por `DENTALCORE_BIBLIOTECA` (`Desktop/src-tauri/src/main.rs`).
BIBLIOTECA = os.environ.get("DENTALCORE_BIBLIOTECA") or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                                     "..", "Frontend", "public", "coronas")


@dataclass
class Colocada:
    vertices: np.ndarray
    caras: np.ndarray
    fdi: int
    #: La escala única de `colocar`; en `colocar_por_eje`, la media geométrica de las tres.
    escala: float
    procedencia: dict = field(default_factory=dict)
    #: Por eje de la pieza ({"md", "vl", "og"}) en `colocar_por_eje`; None en `colocar`.
    escalas: dict | None = None


def mesial_en_y(fdi: int) -> int:
    """+1 si Z × X (oclusal × vestibular) apunta a mesial —cuadrantes 2 y 4—, −1 si apunta a distal —1 y 3—.

    No es una convención elegida: es la anatomía. Con X vestibular y Z oclusal, el 11 y el 21 tienen el MISMO Z × X
    (los dos apuntan al lado izquierdo del paciente) y mesial opuesto. Es la misma regla de `caso.mesial_en_y`.
    """
    q, pieza = divmod(int(fdi), 10)
    if not (1 <= q <= 8 and 1 <= pieza <= 8):
        raise ValueError(f"{fdi} no es una pieza en notación FDI (cuadrante 1–8, pieza 1–8).")
    return 1 if q % 2 == 0 else -1


def ejes_pieza(fdi: int, direccion_oclusal, vestibular) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(vestibular, mesial, oclusal) unitarios y ortogonales. Mesial sale de la regla del cuadrante."""
    z = np.asarray(direccion_oclusal, float)
    if np.linalg.norm(z) < 1e-9:
        raise ValueError("`direccion_oclusal` es el vector nulo: no define una dirección.")
    z = z / np.linalg.norm(z)
    x = np.asarray(vestibular, float)
    x = x - float(x @ z) * z
    if np.linalg.norm(x) < 1e-6:
        raise ValueError("`vestibular` es paralelo a la dirección oclusal: no fija el giro.")
    x = x / np.linalg.norm(x)
    return x, mesial_en_y(fdi) * np.cross(z, x), z


def ejes_biblioteca(fdi: int, carpeta: str = BIBLIOTECA) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(vestibular, mesial, oclusal) de la corona de biblioteca, en SU marco, del manifiesto.

    Se niega si el manifiesto no declara el marco: una corona sin marco se coloca girada y se ve como un diente.
    """
    man = json.load(open(os.path.join(carpeta, "coronas.json"), encoding="utf-8"))
    marco = man.get("marco")
    if not marco or "mesial" not in marco or "oclusal" not in marco:
        raise ValueError(
            "el manifiesto de la biblioteca no declara el marco de sus coronas (mesial, oclusal): sin eso la "
            "corona se coloca girada. Ver `biblioteca_coronas.medir_en_arcada`.")
    m = np.asarray(marco["mesial"], float)
    z = np.asarray(marco["oclusal"], float)
    return mesial_en_y(fdi) * np.cross(m, z), m, z


def carpeta_forma(forma: str | None, carpeta: str = BIBLIOTECA) -> str:
    """La carpeta de una de las formas de la biblioteca (`formas` del manifiesto: la misma pieza con otro contorno);
    sin forma, la de siempre. Se niega con una forma que no está en vez de caer en la de siempre: el diente que se ve
    sería otro que el elegido."""
    if not forma:
        return carpeta
    man = json.load(open(os.path.join(carpeta, "coronas.json"), encoding="utf-8"))
    hay = {f["id"]: f for f in man.get("formas", [])}
    if forma not in hay:
        raise ValueError(f"la biblioteca no tiene la forma «{forma}»: tiene {', '.join(hay) or 'una sola'}.")
    return os.path.normpath(os.path.join(carpeta, hay[forma]["carpeta"]))


def piezas_disponibles(carpeta: str = BIBLIOTECA) -> list[int]:
    manifiesto = os.path.join(carpeta, "coronas.json")
    if not os.path.exists(manifiesto):
        # el repo público y sus instaladores no traen biblioteca (las coronas de laboratorio no se publican)
        raise FileNotFoundError(f"Esta instalación no trae biblioteca de coronas (falta {manifiesto}): copiar ahí "
                                f"corona_<FDI>.drc y coronas.json, o apuntar DENTALCORE_BIBLIOTECA a una carpeta que las tenga.")
    man = json.load(open(manifiesto, encoding="utf-8"))
    return sorted(int(c["fdi"]) for c in man["coronas"])


def cargar(fdi: int, carpeta: str = BIBLIOTECA) -> tuple[np.ndarray, np.ndarray]:
    """La corona de biblioteca para esa pieza, en su marco (+Z oclusal, centrada).

    Se niega si la pieza no está en vez de devolver la más parecida: un molar en el sitio de
    un premolar se ve como un diente y no es el que va.
    """
    import DracoPy

    ruta = os.path.join(carpeta, f"corona_{int(fdi)}.drc")
    if not os.path.exists(ruta):
        hay = piezas_disponibles(carpeta)
        raise FileNotFoundError(
            f"no hay corona de biblioteca para la pieza {fdi}. Hay {len(hay)}: "
            f"{', '.join(str(x) for x in hay)}. NO se sustituye por la más parecida: un molar en el sitio de "
            f"un premolar se ve como un diente y no es el que va.")
    d = DracoPy.decode(open(ruta, "rb").read())
    return np.asarray(d.points, float), np.asarray(d.faces, np.int32)


def plano_del_margen(margen: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Centroide, normal del plano de mejor ajuste, y radio medio de la curva.

    La normal sale del vector singular más chico ―la dirección en la que la curva menos se
    extiende―. **Su signo es arbitrario**: lo resuelve `direccion_oclusal`.
    """
    M = np.asarray(margen, float)
    if len(M) < 8:
        raise ValueError("la curva de margen tiene muy pocos puntos para ajustar un plano.")
    c = M.mean(0)
    _, _, vt = np.linalg.svd(M - c)
    n = vt[2] / np.linalg.norm(vt[2])
    radio = float(np.linalg.norm((M - c) - np.outer((M - c) @ n, n), axis=1).mean())
    return c, n, radio


def oclusal_desde_antagonista(margen: np.ndarray, antagonista: np.ndarray) -> np.ndarray:
    """La dirección oclusal, deducida de dónde está el antagonista.

    Es el único dato que la resuelve sin ambigüedad: el diente de enfrente está, por
    definición, del lado por donde se muerde.

    PERO SÓLO EL DE ENFRENTE. Se mira la parte del antagonista que cae dentro de un cilindro
    alrededor del eje del margen, no el centroide de la arcada entera: desde un incisivo
    superior ese centroide queda detrás ―hacia lingual y hacia apical― y el signo salía al
    revés. Medido en el banco de preparaciones (25/10): **29 de 31 centrales superiores con la
    corona invertida**; premolares y molares, 0 de 68.
    """
    c, n, radio = plano_del_margen(margen)
    A = np.asarray(antagonista, float)
    q = A - c
    al_eje = np.linalg.norm(q - np.outer(q @ n, n), axis=1)
    enfrente = q[al_eje <= max(1.5 * radio, 4.0)]
    if len(enfrente) == 0:
        raise ValueError(
            "no hay antagonista enfrente de esta pieza: la dirección oclusal no se deduce de "
            "otra cosa, se pide.")
    hacia = float(np.median(enfrente @ n))
    if abs(hacia) < 1e-6:
        raise ValueError("el antagonista está en el mismo lugar que el margen.")
    return n if hacia > 0 else -n


def oclusal_desde_preparacion(margen: np.ndarray, arcada: np.ndarray) -> np.ndarray:
    """La dirección oclusal, deducida del MUÑÓN: la superficie del escaneo dentro de la huella del margen.

    El muñón está siempre del lado oclusal de su margen, con cualquier mordida. El antagonista
    no: con sobremordida profunda los incisivos inferiores tocan el paladar del central a la
    altura del margen, y el antagonista «de enfrente» queda del lado apical (caso 001 del banco,
    25/10). Se toma la superficie a menos de 0,8 radios del eje y a menos de 10 mm del plano.
    """
    c, n, radio = plano_del_margen(margen)
    q = np.asarray(arcada, float) - c
    h = q @ n
    al_eje = np.linalg.norm(q - np.outer(h, n), axis=1)
    munon = h[(al_eje <= 0.8 * radio) & (np.abs(h) <= 10.0) & (np.abs(h) > 0.2)]
    if len(munon) < 20:
        raise ValueError("no hay superficie dentro del margen: ¿la curva rodea la preparación?")
    return n if float(np.median(munon)) > 0 else -n


def colocar(fdi: int, margen: np.ndarray, direccion_oclusal: np.ndarray,
            vestibular: np.ndarray | None = None,
            carpeta: str = BIBLIOTECA) -> Colocada:
    """Lleva la corona de biblioteca al marco del paciente.

    `direccion_oclusal` NO tiene valor por defecto a propósito. Ver la nota de cabecera: con
    el signo al revés la corona queda invertida y se ve perfectamente normal.
    """
    V0, F = cargar(fdi, carpeta)
    c_m, _, r_m = plano_del_margen(margen)
    ocl = np.asarray(direccion_oclusal, float)
    if np.linalg.norm(ocl) < 1e-9:
        raise ValueError("`direccion_oclusal` es el vector nulo: no define una dirección.")
    ocl = ocl / np.linalg.norm(ocl)

    # Escala: el radio de la biblioteca a la altura de su cuello contra el del margen.
    z = V0[:, 2]
    cuello = z <= z.min() + 0.20 * (z.max() - z.min())
    r_b = float(np.hypot(V0[cuello, 0], V0[cuello, 1]).mean())
    if r_b < 1e-6:
        raise ValueError(f"la corona {fdi} de biblioteca tiene radio cervical nulo.")
    esc = r_m / r_b
    if not (0.5 < esc < 2.0):
        raise ValueError(
            f"la corona {fdi} habría que escalarla ×{esc:.2f} para calzar en ese margen. "
            f"Fuera de 0,5–2,0 no es un ajuste, es otra pieza: revisar que el margen sea de "
            f"ese diente.")

    # Marco destino: +Z' = oclusal. El vestibular fija el giro; si no se da, se toma cualquier
    # perpendicular Y SE ANOTA, porque una corona girada pone las cúspides donde no van.
    if vestibular is None:
        aux = np.array([1.0, 0.0, 0.0])
        if abs(float(aux @ ocl)) > 0.9:
            aux = np.array([0.0, 1.0, 0.0])
        vestibular = aux - float(aux @ ocl) * ocl
        giro_declarado = False
    else:
        giro_declarado = True
    R = _rotacion(fdi, ocl, vestibular, carpeta)
    V = (V0 * esc) @ R.T + c_m

    # El cuello queda sobre el plano del margen: se corre a lo largo del eje lo que haga falta.
    proy = (V - c_m) @ ocl
    V = V - np.outer(np.full(len(V), float(proy.min())), ocl)

    return Colocada(
        vertices=V, caras=F, fdi=int(fdi), escala=float(esc),
        procedencia={"fdi": int(fdi), "escala": round(float(esc), 4),
                     "radio_margen_mm": round(r_m, 3), "radio_biblioteca_mm": round(r_b, 3),
                     "oclusal": [round(float(x), 4) for x in ocl],
                     "giro_declarado": giro_declarado,
                     "aviso": None if giro_declarado else
                     "el giro alrededor del eje NO se declaró: la corona puede quedar rotada "
                     "y las cúspides caer donde no van"},
    )


def _rotacion(fdi: int, oclusal, vestibular, carpeta: str = BIBLIOTECA) -> np.ndarray:
    """La rotación que lleva el marco de la corona de biblioteca al de la pieza del paciente.

    Los dos marcos tienen la misma lateralidad (la da el cuadrante, en los dos), así que sale una rotación propia y
    no una reflexión: se comprueba igual, porque una reflexión pondría la corona espejada.
    """
    x, m, z = ejes_pieza(fdi, oclusal, vestibular)
    xb, mb, zb = ejes_biblioteca(fdi, carpeta)
    R = np.column_stack([x, m, z]) @ np.column_stack([xb, mb, zb]).T
    if np.linalg.det(R) < 0.99:
        raise ValueError("el marco de la pieza y el de la biblioteca tienen distinta lateralidad: la corona saldría "
                         "espejada.")
    return R


# ══ COLOCACIÓN POR EJE ════════════════════════════════════════════════════════════════════════════════════════════
#
# `colocar` escala igual en los tres ejes por el radio del cuello. Medido en el banco (25/10): ×1,25 de mediana, la
# corona 12,8 mm de ancho contra 9,5 del diente original y 12,5 de alto contra 6,0. El margen no dice el ancho de la
# corona —la corona es más ancha que su cuello, y cuánto depende de la pieza— ni su alto. Cada eje sale de lo que lo
# limita en la boca:
#
#   MD  la distancia entre los CONTACTOS de los dos vecinos (lo que el diente tiene que llenar);
#   VL  el ancho del margen en vestibular-lingual contra el ancho cervical de la biblioteca en ese mismo eje;
#   OG  el espacio hasta el ANTAGONISTA, escalando el alto hasta el primer contacto.
#
# Es escalado anisotrópico por eje (afín), sin deformación por regiones. La forma junto al margen la resuelve después
# la adaptación (`adaptar_corona.adaptar_franja_cervical`).

#: Por dónde se buscan los vecinos. Son criterios de DETECCIÓN, no cotas clínicas: dicen qué superficie del escaneo
#: se acepta como «el vecino», no cuánto espacio dejarle.
#:   · por encima del punto más alto del margen + 0,3 mm (la papila llega a la altura del margen interproximal; el
#:     contacto está arriba) y hasta 12 mm (ninguna corona es más alta);
#:   · fuera de la huella del margen + 0,3 mm (el muñón no es vecino) y a no más de `HUECO_MAX_MM` del margen en
#:     planta: más lejos es un diastema o una pieza ausente, y se avisa;
#:   · el contacto, en el corredor central del lado (± `FRANJA_VL` del ancho VL del margen): el contacto proximal
#:     está en el tercio medio; más ancho, el corredor agarra las esquinas del vecino.
#: EL EJE ANTES DEL CORREDOR. Un corredor sobre un eje inicial errado agarra las esquinas del vecino, y la línea
#: entre esas esquinas gira el eje todavía más (−28° en 004_16, 26/10: el vestibular «desde el centro de la arcada»
#: en un molar viene girado ~25°). Así que primero el eje MD sale de los dos vecinos enteros —la línea entre los
#: centroides de lo que hay a cada lado— y recién ahí se busca el contacto en el corredor.
FRANJA_VL = 0.25
SOBRE_MARGEN_MM = 0.3
ALTO_MAX_MM = 12.0
HUELLA_MM = 0.3
HUECO_MAX_MM = 3.0
#: Más que esto entre el eje inicial y la línea de los vecinos no es un ajuste del giro: algo está mal (un vecino
#: que no es, o el vestibular inicial al revés). No se aplica y se avisa. El vestibular «desde el centro de la
#: arcada» viene girado hasta 35° en los molares del banco (004_16, 006_26): con 30° se rechazaba el giro bueno.
GIRO_MAX_GRADOS = 45.0
#: El sector de cada lado para el eje (± alrededor de ±mesial): con el eje inicial errado 35° el vecino sigue adentro
#: y la encía palatina no.
SECTOR_GRADOS = 60.0
#: Cuánto puede apartarse de ±mesial la normal de una cara proximal. La papila y la tira del banco miran hacia
#: oclusal (normal casi vertical); la cara proximal del vecino, en el contacto, mira a la pieza.
NORMAL_GRADOS = 40.0
#: Rango de cada escala por eje y de la anisotropía (la mayor sobre la menor). Fuera de esto no es «la pieza de
#: biblioteca ajustada», es otra forma: se recorta al borde y se avisa. Criterios propios (no clínicos):
#:   · MD y VL: entre piezas del mismo tipo el MD varía ±20 % y la relación VL/MD ±25 % (Wheeler);
#:   · OG más abajo: la biblioteca es la corona ANATÓMICA de un diseño de laboratorio (13 mm el central) y el alto
#:     que queda hasta el antagonista se mide desde el margen; en el banco la escala OG verdadera va de ×0,46 a ×0,64
#:     (26/10, 14 casos). Con 0,6 de piso se recortaba la buena.
ESCALA_EJE = {"md": (0.6, 1.6), "vl": (0.6, 1.6), "og": (0.4, 1.6)}
ANISOTROPIA_MAX = 2.0
#: LA PIEZA CONTRA EL SITIO. Qué escala (sin acotar) pidió la pieza CORRECTA en el banco, por tipo (unidad del FDI).
#: Medido el 05/12/2026 con `Motor/medir_pieza_sitio.py` sobre 98 preparaciones virtuales hechas sobre escaneos reales
#: (`banco_preparaciones`, figshare 26965903, CC BY 4.0): centrales 32, primeros premolares 29, primeros molares 37. Los
#: tipos sin casos en el banco usan el rango de todos. No es un umbral clínico: es lo que la biblioteca necesitó para
#: el diente verdadero de ese sitio.
REFERENCIA_ESCALA = {1: {"md": (0.720, 1.048), "vl": (0.689, 1.006)},
                     4: {"md": (0.994, 1.407), "vl": (0.794, 1.208)},
                     6: {"md": (0.846, 1.144), "vl": (0.804, 1.091)}}
REFERENCIA_TODAS = {"md": (0.720, 1.407), "vl": (0.689, 1.208)}
#: Cuánto se puede salir del rango antes de decir «es otra pieza». Dejando cada caso afuera, la mayor salida de una
#: pieza correcta fue 12,3 % (006_14): con 15 % no se frena ninguna de las 98, y se frenan los incisivos en sitio de
#: molar (37/37), los molares en sitio de incisivo (32/32) y los incisivos en sitio de premolar (25/29). Entre tipos
#: parecidos (canino y premolar, primer y segundo molar) no distingue: ahí decide el profesional.
TOLERANCIA_REFERENCIA = 0.15
FUENTE_REFERENCIA = "banco de 98 preparaciones sobre escaneos reales (figshare 26965903), Motor/medir_pieza_sitio.py, 05/12/2026"


@dataclass(frozen=True)
class Holguras:
    """Cuánto espacio dejarle a cada vecino y al antagonista, en mm, con su fuente. Negativo = la corona se mete
    (contacto apretado, que después se desgasta); cero = contacto justo.

    `fuente` es requisito, igual que en `ahuecar_corona.Material`: sin ella `colocar_por_eje` se niega.
    """
    proximal_mm: float
    oclusal_mm: float
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                f"las holguras (proximal {self.proximal_mm} mm, oclusal {self.oclusal_mm} mm) no declaran de dónde "
                f"salen. Deciden si la corona entra entre los vecinos y si queda alta: no se suponen.")
        if not (-0.3 <= self.proximal_mm <= 0.5):
            raise ValueError(f"holgura proximal de {self.proximal_mm} mm: fuera de rango (−0,3 a 0,5).")
        if not (-0.3 <= self.oclusal_mm <= 1.0):
            raise ValueError(f"holgura oclusal de {self.oclusal_mm} mm: fuera de rango (−0,3 a 1,0).")


#: Contacto justo con vecinos y antagonista. VALOR PROPIO, para validar contra el banco (donde el diente original
#: toca a sus vecinos): no hay una fuente pública que fije cuánto apretar el contacto de una corona.
CONTACTO_JUSTO = Holguras(0.0, 0.0, "propio: contacto justo (0 mm), para validar contra el banco de preparaciones; "
                                    "no es un valor clínico publicado")


def _local(P, c, x, m, z):
    return (np.asarray(P, float) - c) @ np.column_stack([x, m, z])


def _radio_margen(Ml: np.ndarray):
    """r(θ) del margen alrededor de su centroide, en el plano de la pieza (función de lectura)."""
    th = np.arctan2(Ml[:, 1], Ml[:, 0])
    o = np.argsort(th)
    th, r = th[o], np.hypot(Ml[o, 0], Ml[o, 1])
    return lambda t: np.interp(t, th, r, period=2 * np.pi)


def contactos_vecinos(arcada: np.ndarray, caras: np.ndarray, margen: np.ndarray, fdi: int, direccion_oclusal,
                      vestibular, clic_mesial=None, clic_distal=None) -> dict:
    """Los puntos de contacto en el vecino mesial y en el distal, sobre la arcada preparada.

    Primero el eje: la línea entre los centroides de la superficie de la arcada que hay a cada lado (a altura de
    contacto, fuera de la huella, a menos de `HUECO_MAX_MM` del margen) es el eje MD —el giro deducido—. Después,
    para cada lado, en el corredor central, entre la superficie que MIRA a la pieza (normal a menos de
    `NORMAL_GRADOS` de ±mesial: una cara proximal), el punto más cercano a la pieza A LO LARGO de ese eje.

    Sin el filtro de la normal ganaba la papila: debajo del contacto rellena la tronera y queda más cerca del eje que
    el vecino. En el banco (26/10) el diente original sobresalía 0,3–1,7 mm por lado de esos «contactos» y la corona
    salía 1,1 mm angosta en MD.

    `clic_mesial`/`clic_distal` —los que marca el técnico— reemplazan al deducido de ese lado y quedan anotados.

    Si un lado no tiene vecino a menos de `HUECO_MAX_MM`, ese contacto es None CON SU AVISO: el ancho MD de ese lado
    no sale de un vecino, y la colocación lo tiene que decir.
    """
    from scipy.spatial import cKDTree

    M = np.asarray(margen, float)
    c, _, _ = plano_del_margen(M)
    P = np.asarray(arcada, float)
    import trimesh
    normales = trimesh.Trimesh(P, np.asarray(caras), process=False).vertex_normals
    x, m, z = ejes_pieza(fdi, direccion_oclusal, vestibular)
    avisos = []
    giro = 0.0
    clics = {+1: clic_mesial, -1: clic_distal}
    L, Ml = _local(P, c, x, m, z), _local(M, c, x, m, z)
    r_m = _radio_margen(Ml)
    z_top = float(Ml[:, 2].max())
    cand = (np.hypot(L[:, 0], L[:, 1]) > r_m(np.arctan2(L[:, 1], L[:, 0])) + HUELLA_MM) \
        & (L[:, 2] > z_top + SOBRE_MARGEN_MM) & (L[:, 2] < z_top + ALTO_MAX_MM)
    idx = np.where(cand)[0]
    d_plan = cKDTree(Ml[:, :2]).query(L[idx, :2])[0] if len(idx) else np.zeros(0)
    cerca = idx[d_plan <= HUECO_MAX_MM]
    # el eje MD: de los dos vecinos enteros, cada uno dentro de ± `SECTOR_GRADOS` de su lado (sin el sector entra la
    # encía palatina alta y tira la línea hacia lingual: 004_14). Dos vueltas: la segunda con el eje ya corregido.
    cos_sector = np.cos(np.radians(SECTOR_GRADOS))
    for vuelta in range(2):
        rho = np.maximum(np.hypot(L[cerca, 0], L[cerca, 1]), 1e-9)
        lados = {lado: cerca[lado * L[cerca, 1] >= cos_sector * rho] for lado in (+1, -1)}
        if not (len(lados[+1]) and len(lados[-1])):
            avisos.append("hay vecino de un solo lado: el giro no se deduce, queda el del vestibular declarado.")
            break
        d = L[lados[+1], :2].mean(0) - L[lados[-1], :2].mean(0)
        g = float(np.degrees(np.arctan2(d[0], d[1])))           # positivo: el mesial gira hacia vestibular
        if abs(giro + g) > GIRO_MAX_GRADOS:
            avisos.append(
                f"la línea entre los vecinos gira {giro + g:.0f}° respecto del eje inicial, más que los "
                f"{GIRO_MAX_GRADOS:.0f}° que se aceptan como ajuste: se deja el eje inicial. Revisar el vestibular "
                f"declarado.")
            break
        giro += g
        m = (d[1] * m + d[0] * x) / np.linalg.norm(d)
        x = mesial_en_y(fdi) * np.cross(m, z)
        L, Ml = _local(P, c, x, m, z), _local(M, c, x, m, z)
    r_m = _radio_margen(Ml)                       # el contorno en los ejes finales (el giro lo deja viejo)
    ancho_vl = float(np.ptp(Ml[:, 0]))
    x0 = float(Ml[:, 0].min() + Ml[:, 0].max()) / 2
    puntos, origen, hueco, soldado = {}, {}, {}, {}
    for lado in (+1, -1):
        borde = float((lado * Ml[:, 1]).max())
        if clics[lado] is not None:
            q = np.asarray(clics[lado], float)
            # un clic que no cae del lado de su botón, por fuera del contorno del margen (M sobre el vecino distal, o
            # sobre el muñón) no es un contacto de ese lado: armaría el ancho MD con el diente equivocado. No se pide
            # pasar el `borde`: el contacto deducido tampoco lo pide y en 011_16 queda por dentro (hueco negativo).
            lq = _local(q[None], c, x, m, z)[0]
            if lado * lq[1] > 0 and np.hypot(lq[0], lq[1]) > r_m(np.arctan2(lq[1], lq[0])):
                puntos[lado], origen[lado] = q, "clic"
                continue
            avisos.append(f"el contacto {'mesial' if lado > 0 else 'distal'} marcado no cae del lado "
                          f"{'mesial' if lado > 0 else 'distal'} por fuera del margen: no se usa. Marcarlo sobre ese vecino.")
        # la normal sin signo: un escaneo puede venir con las caras orientadas al revés
        proximal = np.abs(normales[idx] @ m) >= np.cos(np.radians(NORMAL_GRADOS))
        en_corredor = (lado * L[idx, 1] > 0) & (np.abs(L[idx, 0] - x0) <= FRANJA_VL * ancho_vl)
        corredor, s = idx[en_corredor], idx[en_corredor & proximal]
        # superficie del vecino cerca pero ninguna cara que mire a la pieza: el escáner soldó el contacto (012_21 mesial:
        # el 11 a 0,5 mm con |n·m| de 0,13 a 0,56 en la zona que tocaba al diente original, el rango de la papila; ningún
        # umbral de normal la separa). No se adivina: se dice, para que no se lea «no hay vecino».
        if len(corredor):
            cerca_sin_cara = float((lado * L[corredor, 1]).min()) - borde
            if cerca_sin_cara <= HUECO_MAX_MM and (len(s) == 0 or float((lado * L[s, 1]).min()) - borde > HUECO_MAX_MM):
                soldado[lado] = cerca_sin_cara
        if len(s) == 0:
            puntos[lado], origen[lado] = None, None
            continue
        k = s[np.argmin(lado * L[s, 1])]
        hueco[lado] = float(lado * L[k, 1]) - borde
        if hueco[lado] > HUECO_MAX_MM:
            puntos[lado], origen[lado] = None, None
        else:
            puntos[lado], origen[lado] = P[k], "vecino"
    nombres = {+1: "mesial", -1: "distal"}
    for lado in (+1, -1):
        if puntos[lado] is None and lado in soldado:
            avisos.append(
                f"del lado {nombres[lado]} hay superficie del vecino a {soldado[lado]:.1f} mm del margen pero ninguna cara "
                f"que mire a la pieza: el escáner soldó los dientes en el contacto. El ancho MD de ese lado NO sale de un "
                f"contacto; marcarlo a mano ({'M' if lado > 0 else 'D'}) sobre el vecino.")
            continue
        if puntos[lado] is None:
            lejos = f" (lo más cercano está a {hueco[lado]:.1f} mm del margen)" if lado in hueco else ""
            avisos.append(
                f"no hay vecino {nombres[lado]} a menos de {HUECO_MAX_MM:.0f} mm{lejos}: pieza ausente, diastema o "
                f"escaneo cortado. El ancho MD de ese lado NO sale de un contacto; marcarlo a mano si hay vecino.")
    n = sum(p is not None for p in puntos.values())
    return {"mesial": puntos[+1], "distal": puntos[-1],
            "origen": {"mesial": origen[+1], "distal": origen[-1]},
            "ejes": {"vestibular": x, "mesial": m, "oclusal": z},
            "giro_grados": round(giro, 1),
            "hueco_mm": {nombres[k]: round(v, 2) for k, v in hueco.items()},
            "confianza": {2: "dos contactos", 1: "un contacto", 0: "sin contactos"}[n],
            "avisos": avisos}


#: Qué fracción de la mitad oclusal de la corona puede quedar por encima del antagonista al fijar el alto. Con 0
#: (el primer contacto) la corona sale corta: las cúspides de la biblioteca no caen en las fosas de ESTE antagonista
#: y chocan cúspide contra cúspide (−12 % de alto, mediana). Lo que queda por encima es lo que la etapa de oclusión
#: desgasta, y se informa en mm. VALOR PROPIO: ajustado en 14 casos del banco (004, 006, 007, 008: error de alto
#: −3,8 % de mediana contra −12 % del primer contacto) y medido aparte en otros 24 (001, 002, 003, 005).
PENETRACION_OCLUSAL = 0.10


def _alto_hasta_antagonista(Vl: np.ndarray, base: float, antagonista_l: np.ndarray, holgura: float):
    """La escala OG que lleva la corona hasta el antagonista (menos la holgura), con `PENETRACION_OCLUSAL`.

    Para cada vértice de la mitad oclusal de la corona, la superficie del antagonista justo encima (el punto más bajo
    a menos de 0,3 mm en planta) fija cuánto puede crecer: base + s·h ≤ z_antagonista − holgura.
    Devuelve (escala, vértices con antagonista encima, cuánto se mete en el antagonista lo que queda por encima, mm).
    """
    from scipy.spatial import cKDTree

    h = Vl[:, 2] - base
    alto = float(h.max())
    sup = h > 0.5 * alto
    A = antagonista_l[(antagonista_l[:, 2] > base + 0.5) & (antagonista_l[:, 2] < base + 3 * alto)]
    if len(A) == 0 or not sup.any():
        return None, 0, 0.0
    t = cKDTree(A[:, :2])
    vec = t.query_ball_point(Vl[sup, :2], 0.3)
    techo = np.array([A[i, 2].min() - holgura - base if len(i) else np.inf for i in vec])
    hv = h[sup]
    ok = np.isfinite(techo)
    if not ok.any():
        return None, 0, 0.0
    lim = techo[ok] / hv[ok]
    s = float(np.quantile(lim, PENETRACION_OCLUSAL))
    return s, int(ok.sum()), float(max(0.0, (s * hv[ok] - techo[ok]).max()))


def borde_cervical(V: np.ndarray, F: np.ndarray, oclusal) -> np.ndarray:
    """Los vértices del BORDE CERVICAL de la corona de biblioteca: donde la pared se encuentra con la tapa que cierra
    el sólido por abajo.

    No es una franja horizontal: en un incisivo el borde cervical baja hacia vestibular y sube en proximal, y «el
    primer milímetro desde abajo» de la 11 es sólo el labio vestibular (ancho VL de 1,6 mm: la escala salía ×4).
    La tapa son las caras de la mitad inferior que miran hacia apical (normal·oclusal < −0,5); el borde, los vértices
    que comparte con la pared. Las normales se toman en el marco de la malla: en el de la pieza, para el cuadrante 1
    (vestibular, mesial, oclusal) es un marco izquierdo y el producto vectorial las daría vuelta.
    """
    z = np.asarray(oclusal, float)
    T = np.asarray(V, float)[F]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    h = np.asarray(V, float) @ z
    abajo = h.min() + 0.5 * np.ptp(h)
    tapa = (n @ z < -0.5) & (T.mean(1) @ z < abajo)
    en_tapa = np.zeros(len(h), bool)
    en_tapa[F[tapa].ravel()] = True
    en_pared = np.zeros(len(h), bool)
    en_pared[F[~tapa].ravel()] = True
    borde = np.where(en_tapa & en_pared & (h < abajo))[0]
    if len(borde) < 8:
        raise ValueError("la corona de biblioteca no tiene una tapa cervical reconocible: no se puede medir su cuello.")
    return borde


def contactos_biblioteca(fdi: int, V0: np.ndarray, F: np.ndarray, carpeta: str = BIBLIOTECA) -> dict:
    """Los contactos de la corona de biblioteca con sus vecinos en la arcada de origen (manifiesto, medidos por
    `biblioteca_coronas.medir_en_arcada`), llevados a la superficie del `.drc` (el simplificado los deja hasta 0,5 mm
    afuera). La 17 y la 27 no tienen vecino distal: ese lado es el extremo distal de la corona, y queda anotado.
    """
    import trimesh

    man = json.load(open(os.path.join(carpeta, "coronas.json"), encoding="utf-8"))
    e = next(c for c in man["coronas"] if int(c["fdi"]) == int(fdi))
    if "contactos" not in e:
        raise ValueError(f"el manifiesto no trae los contactos de la corona {fdi}: el ancho MD no tiene contra qué "
                         f"medirse. Ver `biblioteca_coronas.medir_en_arcada`.")
    malla = trimesh.Trimesh(V0, F, process=False)
    _, mb, _ = ejes_biblioteca(fdi, carpeta)
    out = {}
    for lado, signo in (("mesial", 1), ("distal", -1)):
        p = e["contactos"].get(lado)
        if p is None:
            out[lado] = V0[np.argmax(signo * (V0 @ mb))]
        else:
            out[lado] = mas_cercano(malla, np.asarray([p], float))[0][0]
    return out


#: EL ALTO DE UN CENTRAL SUPERIOR NO SALE DEL ANTAGONISTA. Con resalte, el incisivo inferior está DETRÁS del borde (en el
#: cíngulo, con sobremordida), no encima: «hasta el antagonista» aplastaba la corona (012_21: ×0,40) o, sin nada encima,
#: le dejaba el alto entero de la biblioteca (10,3 mm sobre el margen contra 5,4 del diente original). El borde va a la
#: altura del borde del central HOMÓLOGO, medida sobre la normal oclusal de la arcada (común a los dos dientes). MEDIDO
#: en el banco (08/12, `banco_preparaciones`, figshare 26965903): los dos centrales originales de una misma arcada
#: difieren 0,31 mm de mediana (máx 1,09; 14 pares) y el borde del homólogo así detectado cae a 0,24 mm del original
#: (sesgo 0,00; p90 0,65; máx 1,08; 32 centrales). La franja donde se busca el homólogo, del lado mesial: de 0,5 mm a
#: 0,5·MD más allá del margen y ±0,5·VL alrededor de su centro (con 0,7 o 1,0·MD y ±0,35·VL el error cambia < 0,05 mm).
#: La exposición del borde contra el labio (la referencia facial) no está en un escaneo intraoral.
HOMOLOGO_FRANJA = {"md": 0.5, "vl": 0.5, "desde_mm": 0.5, "puntos_min": 50}
FUENTE_HOMOLOGO = ("borde del central homólogo, sobre la normal oclusal de la arcada; medido en el banco de "
                   "preparaciones (figshare 26965903, 08/12/2026): centrales originales 0,31 mm de diferencia mediana "
                   "(14 pares), detector 0,24 mm (32 casos)")


def borde_homologo(margen_l: np.ndarray, arcada_l: np.ndarray, normal_l: np.ndarray) -> float | None:
    """La altura (sobre `normal_l`, la normal oclusal de la arcada hacia incisal) del borde incisal del central de al lado:
    el p99 de la arcada en la franja `HOMOLOGO_FRANJA` del lado mesial. La franja se arma en el marco de la ARCADA
    (Z = `normal_l`, X = el vestibular de la pieza, +X local), no en el de la pieza: así se midió. En el de la pieza
    —Z por el muñón, inclinado unos grados— el mismo banco daba sesgo −0,32 mm y máx 1,93 (017). None si ahí no hay
    diente (falta el homólogo, o el escaneo está cortado)."""
    x, _, z = ejes_pieza(11, normal_l, [1.0, 0.0, 0.0])
    m = np.cross(z, x)
    m = m if m[1] > 0 else -m          # el marco de entrada ya tiene Y = mesial: la regla del cuadrante no va otra vez
    Ml, P = _local(margen_l, 0.0, x, m, z), _local(arcada_l, 0.0, x, m, z)
    b, W = float(Ml[:, 1].max()), float(np.ptp(Ml[:, 1]))
    vc, VW = float(Ml[:, 0].mean()), float(np.ptp(Ml[:, 0]))
    h = HOMOLOGO_FRANJA
    s = ((P[:, 1] > b + h["desde_mm"]) & (P[:, 1] < b + h["desde_mm"] + h["md"] * W)
         & (np.abs(P[:, 0] - vc) < h["vl"] * VW) & (P[:, 2] > Ml[:, 2].max()))
    if int(s.sum()) < h["puntos_min"]:
        return None
    return float(np.percentile(P[s, 2], 99))


#: EL LATERAL Y EL CANINO SUPERIORES NO TIENEN UN HOMÓLOGO AL LADO: su contralateral está del otro lado de la arcada. El
#: borde sale del contralateral espejado (`caso.espejo_de_arcada`) adentro del margen, sobre la normal oclusal de la
#: arcada. MEDIDO en las 19 arcadas del banco con dientes segmentados (09/12, `banco_preparaciones/seg`, figshare
#: 26965903), con estas mismas funciones: margen = el borde cervical del diente segmentado, el diente sacado de la arcada
#: antes de espejar, contra el borde del diente verdadero:
#:   lateral  0,40 mm de mediana · p90 0,94 · máx 1,33 (36; en 2 el espejo no dejó diente adentro del borde cervical)
#:   canino   0,50 · 1,06 · 2,13 (38)
#: (el alto desde el antagonista erraba en los centrales 0,74 · 2,05 · 2,93). Sumarle al lateral el desnivel que el
#: espejo deja en el central (una sonrisa inclinada) bajaba la mediana a 0,36 pero subía el máximo a 2,09: no entra. Los
#: dos lados no son iguales: los laterales difieren 0,60 mm de mediana (máx 1,22) y los caninos 0,53 (máx 3,22).
FUENTE_ESPEJO = ("contralateral espejado y registrado sobre la arcada, sobre su normal oclusal; medido en el banco "
                 "(figshare 26965903, 19 arcadas segmentadas, 09/12/2026): {}")
ESPEJO_MEDIDO = {2: "lateral 0,40 mm de mediana, p90 0,94, máx 1,33", 3: "canino 0,50 mm de mediana, p90 1,06, máx 2,13"}


def borde_espejado(margen_l: np.ndarray, espejada_l: np.ndarray, normal_l: np.ndarray) -> float | None:
    """La altura que tiene que alcanzar el borde de un lateral o canino superior (sobre `normal_l`), en el marco de la
    pieza: el p99 de la arcada espejada adentro del margen visto por la normal y por encima de él. None si el espejo no
    deja diente ahí."""
    from munon import _adentro
    x, _, z = ejes_pieza(11, normal_l, [1.0, 0.0, 0.0])
    m = np.cross(z, x)
    Ml, E = _local(margen_l, 0.0, x, m, z), _local(espejada_l, 0.0, x, m, z)
    s = _adentro(E[:, :2], Ml[:, :2]) & (E[:, 2] > Ml[:, 2].max())
    if int(s.sum()) < HOMOLOGO_FRANJA["puntos_min"]:
        return None
    return float(np.percentile(E[s, 2], 99))


def _escala_hasta_borde(L: np.ndarray, base: float, normal_l: np.ndarray, meta: float) -> float:
    """La escala OG (desde `base`, por Z) que lleva el p99 de la corona sobre `normal_l` a `meta`. Bisección: la altura
    sobre la normal crece con la escala mientras la normal no se aleje de Z más de 90°."""
    n = np.asarray(normal_l, float) / np.linalg.norm(normal_l)

    def alto(s):
        X = L.copy()
        X[:, 2] = base + (X[:, 2] - base) * s
        return float(np.percentile(X @ n, 99))

    lo, hi = 0.2, 3.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if alto(mid) < meta else (lo, mid)
    return (lo + hi) / 2


def colocar_por_eje(fdi: int, margen: np.ndarray, direccion_oclusal, vestibular, holguras: Holguras,
                    contactos: dict | None = None, antagonista: np.ndarray | None = None,
                    carpeta: str = BIBLIOTECA, arcada: np.ndarray | None = None,
                    normal_arcada=None, arcada_espejada: np.ndarray | None = None,
                    sobre_implante: bool = False) -> Colocada:
    """La corona de biblioteca escalada por eje de la pieza: MD por los contactos, VL por el margen, OG por el
    antagonista.

    En un central superior (`fdi` unidad 1, cuadrantes 1 y 2) con `arcada` y `normal_arcada` (la normal oclusal de la
    arcada, hacia incisal; las dos en las coordenadas de `margen`), el OG sale del borde del homólogo (`borde_homologo`)
    y no del antagonista. En un lateral o canino superior, con `normal_arcada` y `arcada_espejada` (la arcada por
    `caso.espejo_de_arcada`, en las mismas coordenadas), sale del contralateral espejado (`borde_espejado`).

    `direccion_oclusal` y `vestibular` son obligatorios: sin el giro no se sabe cuál eje es MD. Si `contactos` (de
    `contactos_vecinos`) trae ejes, se usan esos —el giro deducido de la línea de contactos—.
    Lo que no sale de su fuente propia (un vecino que falta, sin antagonista encima) sale de otra Y SE AVISA.

    `sobre_implante`: el margen es el del pilar o ti-base, mucho más angosto que el diente (⌀ 4–5 mm contra 10–11 de un
    molar), y la emergencia se abre desde ahí. Ni el MD ni el VL salen del margen: el MD de los contactos (sin ellos, la
    pieza de biblioteca a su tamaño) y el VL sigue al MD. Se avisa de dónde salió cada uno.
    """
    holguras.verificar()
    V0, F = cargar(fdi, carpeta)
    M = np.asarray(margen, float)
    c, _, _ = plano_del_margen(M)
    if contactos is not None:
        x, m, z = (np.asarray(contactos["ejes"][k], float) for k in ("vestibular", "mesial", "oclusal"))
        if float(z @ ejes_pieza(fdi, direccion_oclusal, vestibular)[2]) < 0.999:
            raise ValueError("los contactos se buscaron con otra dirección oclusal que la que se pasa.")
    else:
        x, m, z = ejes_pieza(fdi, direccion_oclusal, vestibular)
    xb, mb, zb = ejes_biblioteca(fdi, carpeta)
    Lb = V0 @ np.column_stack([xb, mb, zb])
    Ml = _local(M, c, x, m, z)
    cerv = borde_cervical(V0, F, zb)
    vl_b, mdc_b, md_b = float(np.ptp(Lb[cerv, 0])), float(np.ptp(Lb[cerv, 1])), float(np.ptp(Lb[:, 1]))
    vl_m, md_m = float(np.ptp(Ml[:, 0])), float(np.ptp(Ml[:, 1]))
    centro_m = (Ml.min(0) + Ml.max(0)) / 2
    avisos, fuentes = [], {}

    # ── MD: de los contactos, contra los de la biblioteca ──
    # Contacto contra contacto, no contacto contra caja: el contacto de un diente no está en su extremo MD (en la 16
    # de biblioteca, el mesial queda 0,55 mm adentro de la caja) y el ancho entre contactos de la biblioteca es lo que
    # se corresponde con el ancho entre contactos del paciente.
    cb = contactos_biblioteca(fdi, V0, F, carpeta)
    cb_md = {k: (None if p is None else float(p @ mb)) for k, p in cb.items()}
    centro_cerv_b = float(Lb[cerv, 1].min() + Lb[cerv, 1].max()) / 2
    pc = {k: (None if contactos is None or contactos.get(k) is None else _local(contactos[k], c, x, m, z))
          for k in ("mesial", "distal")}
    hp = holguras.proximal_mm
    if pc["mesial"] is not None and pc["distal"] is not None:
        s_md = (float(pc["mesial"][1] - pc["distal"][1]) - 2 * hp) / (cb_md["mesial"] - cb_md["distal"])
        ref_b, ref_p = (cb_md["mesial"] + cb_md["distal"]) / 2, float(pc["mesial"][1] + pc["distal"][1]) / 2
        fuentes["md"] = f"contactos ({contactos['origen']['mesial']}, {contactos['origen']['distal']}) contra los " \
                        f"de la biblioteca"
    elif pc["mesial"] is not None or pc["distal"] is not None:
        k, lado = ("mesial", +1) if pc["mesial"] is not None else ("distal", -1)
        s_md = (lado * (float(pc[k][1]) - float(centro_m[1])) - hp) / (lado * (cb_md[k] - centro_cerv_b))
        ref_b, ref_p = centro_cerv_b, float(centro_m[1])
        fuentes["md"] = f"un contacto ({k}), desde el centro del margen"
        avisos.append(f"el ancho MD sale de UN contacto ({k}), medido desde el centro del margen: el otro lado no "
                      f"tiene vecino. Revisar ese lado antes de dar la corona por buena.")
    elif sobre_implante:
        s_md, ref_b, ref_p = 1.0, centro_cerv_b, float(centro_m[1])
        fuentes["md"] = "la pieza de biblioteca a su tamaño (sobre implante, sin contactos)"
        avisos.append("sobre implante y sin vecinos: el ancho MD es el de la pieza de biblioteca, no el del margen (el "
                      "ti-base es más angosto que el diente). Revisar el tamaño contra el hueco y el arco.")
    else:
        s_md, ref_b, ref_p = md_m / mdc_b, centro_cerv_b, float(centro_m[1])
        fuentes["md"] = "margen (sin contactos)"
        avisos.append("sin contactos, el ancho MD sale del ancho del margen contra el cuello de la biblioteca: la "
                      "corona puede quedar abierta o metida contra los vecinos.")
    if contactos is not None and contactos.get("avisos"):
        avisos.extend(contactos["avisos"])

    # ── VL: del margen (sobre implante, sigue al MD: el margen es el del ti-base) ──
    if sobre_implante:
        s_vl = s_md
        fuentes["vl"] = "igual que el MD (sobre implante: el margen es el del ti-base, no el ancho del diente)"
    else:
        s_vl = vl_m / vl_b
        fuentes["vl"] = "ancho VL del margen contra el cervical de la biblioteca"

    crudas = {"md": s_md, "vl": s_vl}
    for k, s in crudas.items():
        if not (0.5 < s < 2.0):
            raise ValueError(
                f"la corona {fdi} habría que escalarla ×{s:.2f} en {k.upper()} para ese caso. Fuera de 0,5–2,0 no es "
                f"un ajuste, es otra pieza: revisar el margen, los contactos y que la pieza sea la {fdi}.")

    # ¿ES LA PIEZA DE ESTE SITIO? La escala que pide, contra la que pidió la pieza correcta en el banco. SE FRENA SÓLO
    # DONDE EL RANGO ESTÁ MEDIDO PARA ESE TIPO (1, 4 y 6). Para los demás el rango de todos juntos no es una medida de
    # ese tipo: frenaba piezas correctas (el canino real del puente virtual 013 pedía ×0,58 en VL) y no frenaba las
    # parecidas (6←7, 4←3). Ahí se avisa. La biblioteca carga siempre el número del sitio, así que lo que esto agarra es
    # un sitio mal numerado; los CAD de laboratorio ni lo revisan (estudio del paquete, 09/12).
    ref = REFERENCIA_ESCALA.get(fdi % 10)
    de_quien = f"la pieza {fdi % 10} correcta" if ref else "las piezas correctas (sin casos propios de este tipo)"
    for k, s in crudas.items():
        lo, hi = (ref or REFERENCIA_TODAS)[k]
        fuera = not (lo * (1 - TOLERANCIA_REFERENCIA) <= s <= hi * (1 + TOLERANCIA_REFERENCIA))
        if fuera and ref is None:
            avisos.append(f"la corona {fdi} pide ×{s:.2f} en {k.upper()} para este sitio, más de "
                          f"{100 * TOLERANCIA_REFERENCIA:.0f} % fuera de lo que pidieron {de_quien} (×{lo:.2f}–{hi:.2f}, "
                          f"{FUENTE_REFERENCIA}). Para la pieza {fdi % 10} no hay rango medido y no se frena: revisar que "
                          f"el sitio sea el {fdi} y el margen.")
            continue
        if fuera:
            # con un contacto que falta, el MD sale del margen y no del hueco: la causa más común es el escáner, que
            # suelda los dientes en el contacto y deja sin cara proximal (012_21)
            sin_contacto = k == "md" and (contactos is None or contactos.get("confianza") != "dos contactos")
            raise ValueError(
                f"la corona {fdi} pide ×{s:.2f} en {k.upper()} para este sitio; en el banco {de_quien} pidió ×{lo:.2f}–"
                f"{hi:.2f} ({FUENTE_REFERENCIA}). Con más de {100 * TOLERANCIA_REFERENCIA:.0f} % de diferencia no es la "
                f"misma pieza: revisar que el sitio sea el {fdi} y el margen."
                + (" No se encontraron los dos contactos y el ancho MD salió del margen: si el escáner soldó los dientes "
                   "en el contacto, marcalos a mano (botones M y D del paso «Corona»)." if sin_contacto else ""))
        if not (lo <= s <= hi):
            avisos.append(f"la escala {k.upper()} (×{s:.2f}) queda fuera de lo que pidió {de_quien} en el banco "
                          f"(×{lo:.2f}–{hi:.2f}): revisar que la pieza sea la {fdi}.")

    def acotar(k, s):
        lo, hi = ESCALA_EJE[k]
        if lo <= s <= hi:
            return s
        avisos.append(f"la escala {k.upper()} daba ×{s:.2f}, fuera de {lo}–{hi}: se acota a ×{min(max(s, lo), hi):.2f}.")
        return min(max(s, lo), hi)

    s_md, s_vl = acotar("md", s_md), acotar("vl", s_vl)

    # En planta, ya escalada; el alto, todavía el de la biblioteca (OG = 1).
    L = Lb * np.array([s_vl, s_md, 1.0])
    L[:, 0] += centro_m[0] - (L[cerv, 0].min() + L[cerv, 0].max()) / 2
    L[:, 1] += ref_p - ref_b * s_md
    base = float(Ml[:, 2].min())
    L[:, 2] += base - L[:, 2].min()

    # ── OG: en un central superior, del homólogo; si no, del antagonista ──
    s_og, cubiertos, penetra = (None, 0, 0.0)
    homologo = None
    if fdi // 10 in (1, 2) and fdi % 10 == 1 and arcada is not None and normal_arcada is not None:
        n_l = np.asarray(normal_arcada, float) @ np.column_stack([x, m, z])
        homologo = borde_homologo(Ml, _local(arcada, c, x, m, z), n_l)
        if homologo is None:
            avisos.append("no se encontró el borde del central homólogo (falta, o el escaneo está cortado): el alto sale "
                          "del antagonista, que en un incisivo superior con resalte no está encima del borde. Revisar "
                          "el largo de la corona.")
        else:
            s_og = _escala_hasta_borde(L, base, n_l, homologo)
            fuentes["og"] = FUENTE_HOMOLOGO
    espejo = None
    if fdi // 10 in (1, 2) and fdi % 10 in (2, 3) and normal_arcada is not None and arcada_espejada is not None:
        n_l = np.asarray(normal_arcada, float) @ np.column_stack([x, m, z])
        espejo = borde_espejado(Ml, _local(arcada_espejada, c, x, m, z), n_l)
        if espejo is None:
            avisos.append("el espejo de la arcada no deja diente sobre el sitio (falta el contralateral, o el escaneo "
                          "está cortado): el alto sale del antagonista. Revisar el largo de la corona.")
        else:
            s_og = _escala_hasta_borde(L, base, n_l, espejo)
            fuentes["og"] = FUENTE_ESPEJO.format(ESPEJO_MEDIDO[fdi % 10])
            avisos.append(f"el borde se llevó al del contralateral espejado ({espejo:.2f} mm sobre el centro del "
                          f"margen, por la normal de la arcada): los dos lados no son iguales —en el banco los "
                          f"{'laterales' if fdi % 10 == 2 else 'caninos'} difieren hasta "
                          f"{'1,2' if fdi % 10 == 2 else '3,2'} mm—. Confirmarlo mirando la sonrisa"
                          f"{' y la guía canina' if fdi % 10 == 3 else ''}.")
    if s_og is None and antagonista is not None:
        s_og, cubiertos, penetra = _alto_hasta_antagonista(L, base, _local(antagonista, c, x, m, z),
                                                           holguras.oclusal_mm)
    if homologo is not None or espejo is not None:
        pass
    elif s_og is not None:
        fuentes["og"] = (f"antagonista: el {100 * (1 - PENETRACION_OCLUSAL):.0f} % de la cara oclusal por debajo "
                         f"({cubiertos} vértices con antagonista encima)")
        if penetra > 0:
            avisos.append(f"el {100 * PENETRACION_OCLUSAL:.0f} % de la cara oclusal queda hasta {penetra:.2f} mm "
                          f"metido en el antagonista: son las cúspides que no calzan en las fosas de enfrente, y hay "
                          f"que desgastarlas en el ajuste de la oclusión.")
        if not (0.5 < s_og < 2.0):
            avisos.append(f"hasta el antagonista la corona habría que escalarla ×{s_og:.2f} en alto: o la mordida "
                          f"está mal registrada o no hay espacio para una corona.")
    elif s_og is None:
        s_og = float(np.sqrt(s_md * s_vl))
        fuentes["og"] = "proporción de la biblioteca (media geométrica de MD y VL)"
        avisos.append("no hay antagonista sobre la corona: el alto sale de la proporción de la biblioteca, no de la "
                      "mordida. La oclusión queda sin verificar.")
    crudas["og"] = s_og
    s_og = acotar("og", s_og)
    L[:, 2] = base + (L[:, 2] - base) * s_og

    esc = {"md": s_md, "vl": s_vl, "og": s_og}
    if max(esc.values()) / min(esc.values()) > ANISOTROPIA_MAX:
        avisos.append(f"las escalas por eje difieren más de ×{ANISOTROPIA_MAX} entre sí "
                      f"(MD ×{s_md:.2f}, VL ×{s_vl:.2f}, OG ×{s_og:.2f}): la forma de la biblioteca queda deformada. "
                      f"Revisar la pieza elegida y la mordida.")
    V = c + L @ np.column_stack([x, m, z]).T
    return Colocada(
        vertices=V, caras=F, fdi=int(fdi), escala=float(np.prod(list(esc.values())) ** (1 / 3)),
        escalas={k: round(float(v), 4) for k, v in esc.items()},
        procedencia={"fdi": int(fdi), "metodo": "escala por eje de la pieza (MD contactos, VL margen, OG antagonista u homólogo)",
                     "escalas_sin_acotar": {k: round(float(v), 4) for k, v in crudas.items()},
                     "fuentes": fuentes,
                     "holguras": {"proximal_mm": holguras.proximal_mm, "oclusal_mm": holguras.oclusal_mm,
                                  "fuente": holguras.fuente},
                     "biblioteca_mm": {"md_caja": round(md_b, 3), "md_cervical": round(mdc_b, 3),
                                       "vl_cervical": round(vl_b, 3),
                                       "md_entre_contactos": None if None in cb_md.values() else
                                       round(cb_md["mesial"] - cb_md["distal"], 3)},
                     "margen_mm": {"md": round(md_m, 3), "vl": round(vl_m, 3)},
                     "penetracion_oclusal_mm": round(penetra, 3),
                     "borde_homologo_mm": None if homologo is None else round(homologo, 3),
                     "borde_espejado_mm": None if espejo is None else round(espejo, 3),
                     "giro_grados": None if contactos is None else contactos.get("giro_grados"),
                     "oclusal": [round(float(v), 4) for v in z],
                     "vestibular": [round(float(v), 4) for v in x],
                     "giro_declarado": True,
                     "avisos": avisos},
    )


# ── LA PROFUNDIDAD DE LAS CÚSPIDES (18/12) ─────────────────────────────────────────────────────────────────────────
#
# El control «profundas ↔ planas» de los CAD comerciales, para premolares y molares. Es una preferencia de diseño (la
# anatomía que pide el profesional o el antagonista desgastado), no un umbral clínico: no lleva fuente. Lo que sí tiene
# que cumplir es no romper la pieza:
#
#   z' = z + (k − 1) · (z − z_tope) · w(z)        w = smoothstep(z_ec, z_ec + 0,65·(z_tope − z_ec), z)
#
# Las puntas de las cúspides (z_tope) quedan donde estaban; el tercio cervical (debajo de z_ec) no se toca, así que el
# margen y la adaptación cervical no cambian; en el medio, cada punto se acerca (k < 1, más plana) o se aleja (k > 1,
# más profunda) de la altura de las puntas, más cuanto más arriba está. Es una función SÓLO de la altura, y creciente
# para todo k en [0,5; 1,5]: su derivada es 1 + (k − 1)·g, con g = w − (1/0,65 − s)·6s(1 − s) entre −1,35 y 1 (s, la
# posición dentro de la rampa), así que nunca baja de 0,32 — ninguna cara se aplasta a menos de un tercio de su alto.
# Un mapa vertical monótono no puede crear caras que se crucen ni dar vuelta ninguna. Con una rampa más corta el
# efecto crece pero el margen se come (con 0,5 la derivada llega a 0,01); con 0,65 la fosa de un 16 se mueve unos
# ±0,65 mm en los extremos. La pared mínima la sigue juzgando «Sólido».
CUSPIDES_MIN, CUSPIDES_MAX = 0.5, 1.5
#: Desde qué fracción del alto de la corona (medida desde las puntas) empieza a actuar: el tercio oclusal y un poco más.
CUSPIDES_FRACCION = 0.45
#: Sobre qué parte de ese alto sube el peso de 0 a 1 (arriba de la rampa, pleno). Ver la cuenta de arriba.
CUSPIDES_RAMPA = 0.65


def relieve_cuspides(V: np.ndarray, factor: float, oclusal=(0.0, 0.0, 1.0)) -> np.ndarray:
    """La corona con las cúspides más profundas (`factor` > 1) o más planas (< 1). `V` en cualquier marco; `oclusal` es
    la dirección oclusal en ese marco. Con 1 devuelve una copia sin cambios."""
    if not CUSPIDES_MIN <= factor <= CUSPIDES_MAX:
        raise ValueError(f"la profundidad de las cúspides va de {CUSPIDES_MIN:g} a {CUSPIDES_MAX:g} (1 = la de la "
                         f"biblioteca); vino {factor:g}.")
    V = np.asarray(V, float).copy()
    if factor == 1.0:
        return V
    n = np.asarray(oclusal, float)
    n = n / np.linalg.norm(n)
    z = V @ n
    tope, base = float(z.max()), float(z.min())
    ec = tope - CUSPIDES_FRACCION * (tope - base)
    t = np.clip((z - ec) / (CUSPIDES_RAMPA * (tope - ec)), 0.0, 1.0)
    w = t * t * (3.0 - 2.0 * t)
    V += np.outer((factor - 1.0) * (z - tope) * w, n)
    return V
