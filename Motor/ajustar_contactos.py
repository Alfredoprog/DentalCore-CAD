"""AJUSTAR LOS CONTACTOS: llevar la corona a la distancia buscada del antagonista y de cada vecino, sin perder la forma.

`contactos.py` MIDE; esto CORRIGE. En el banco (26/10) la corona colocada y adaptada penetra al antagonista 0,30 mm
de mediana (el diente original, 0) y los contactos proximales quedan donde los dejó la escala MD. Es el resto de la
etapa 9 del plan (`Desktop/SAAS/DENTALCORE_CAD_BASE_SOLIDA.md` §4 y §4.4).

EL ORDEN, QUE ES LO QUE SE TOMA DEL ESTUDIO (§4.4, doc 10: enfoques y orden, NO sus valores de fábrica):

    1. adaptación que CONSERVA LA FORMA: la superficie se corre entera, con un falloff de radio `radio_mm`, en vez
       de aplanarse contra el obstáculo. Así la cúspide sigue siendo cúspide, sólo que más abajo;
    2. RECORTAR LO QUE QUEDE: los vértices que todavía violan la distancia se llevan, en la MISMA dirección, a la
       superficie buscada. Unidireccional; con radio 0 es la proyección exacta vértice por vértice (que pliega la
       malla donde la superficie es paralela a la dirección), y si no, un campo de radio mínimo que no pliega;
    3. espesor mínimo — ETAPA 10, NO ESTÁ ACÁ. Va después de cada paso (el estudio lo re-evalúa al final de CADA
       paso, no una vez). El resultado lo deja anotado en `pendiente` para que nadie lo dé por hecho.

DIRECCIONES. Marco de la pieza (Z = oclusal = eje de inserción, el de `caso.marco_pieza`):
  · OCLUSAL: la corona baja en −Z. Nunca sube: si no llega al antagonista, se informa (sin contacto oclusal), no se
    estira hacia arriba (eso es la colocación);
  · PROXIMAL: cada vecino trae `hacia`, la dirección de la corona al vecino (⟂ Z). Si no hay contacto, la cara
    proximal se TIRA hacia el vecino con falloff hasta meterse `entrada_vecino_mm`, y después se recorta a la
    distancia buscada: queda un contacto de ÁREA (una faceta), no de punto. Si penetra, se corre para atrás.

EL VECINO SE BLOQUEA EN RETENCIONES ANTES DE ADAPTAR. La corona entra bajando por el eje de inserción; un punto de la
corona choca al entrar si, subiendo en +Z desde él, se encuentra con el vecino. Lo que queda debajo del ecuador del
vecino ―su «sombra»― no se puede llenar aunque esté vacío. Visto desde la corona a lo largo de `hacia`, el vecino es
una pared s(x, z) (cuánto hay hasta él en cada fila x y altura z); la pared bloqueada es

    s_B(x, z) = min_{z' ≥ z} s(x, z')

y la corona tiene que quedar del lado de acá de s_B. Se rasteriza la malla del vecino en una grilla (x, z) con
interpolación baricéntrica (exacta en los nodos: no hay rayos que se escapen entre triángulos) y el mínimo de arriba
hacia abajo es un `minimum.accumulate`. La pared resultante es una malla abierta y se mide con el mismo número de giro
de `contactos.py`.

LA ZONA PROTEGIDA. Lo que `adaptar_franja_cervical` dejó junto al margen no se toca: el peso vale 0 hasta
`zona_protegida_mm` sobre el margen (por defecto, la franja entera que esa función deforma) y sube con un coseno alzado
en `TRANSICION_MM`. Si lo que viola cae ahí, NO se corrige: se informa cuánto queda («quedan n mm»).

LOS NÚMEROS. Las distancias buscadas (al antagonista, al vecino, cuánto entrar antes de recortar) deciden si la pieza
se puede morder y si impacta comida: van en `Objetivos`, con `fuente` obligatoria, y sin ella se niega. Los del
estudio NO se usan (regla de salidas de terceros). El radio del falloff y la transición son criterio geométrico
propio, declarado como tal y A VALIDAR.

LA APROBACIÓN, EN CUATRO NIVELES (§4.4): A bloqueo duro · B bloqueo según la edición (consultorio más estricto que
laboratorio) · C «a tu riesgo», con confirmación · D aviso y seguir. Cada hallazgo sale con su nivel; `aprueba` se
deduce de la política, no lo decide la pantalla. Las zonas donde el signo no es confiable (`cerca_de_borde`,
`signo_debil` de `contactos.py`) **están PENDIENTES de decisión de Alfredo**: por defecto son D, se pueden configurar y
el resultado lo dice.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from adaptar_corona import FRANJA_CERVICAL_MM, MESETA_MM, _tabla_margen
from contactos import ALCANCE_MM, CONTACTO_MM, DistanciaAbierta, _areas_por_vertice

#: Radio del falloff de la adaptación que conserva la forma. VALOR PROPIO (diseño), A VALIDAR: del orden del ancho de
#: una vertiente cuspídea, para que la cúspide se corra entera (meseta de radio/2) y no se aplane. Se agranda solo si
#: con él la malla se plegaría (aviso «radio corregido»). Con radio 0 no hay adaptación: es un corte puro.
RADIO_MM = 2.0
#: Lo que no se mueve junto al margen: la franja que deforma `adaptar_franja_cervical` (meseta + franja).
ZONA_PROTEGIDA_MM = MESETA_MM + FRANJA_CERVICAL_MM
#: Transición del peso de 0 a 1 por encima de la zona protegida. VALOR PROPIO (diseño): el gradiente del campo por la
#: transición es D·π/(2·TRANSICION_MM) a lo largo de Z; sólo lo usan los vecinos (se mueven en horizontal, donde ese
#: gradiente no pliega) y el recorte. Contra el antagonista manda la rampa de `_campo_columna`.
TRANSICION_MM = 1.0
#: Lo que la búsqueda deja sin resolver por su propia resolución. NUMÉRICO, no clínico.
TOLERANCIA_MM = 0.005
#: Paso de la grilla de la pared del vecino (bloqueo de retenciones). Numérico: la pared es exacta en los nodos.
PASO_MURO_MM = 0.1
#: Más allá de esto (desde el vértice más cercano del obstáculo) no se calcula la distancia con signo: el punto se
#: informa afuera, a la distancia de ese vértice. Es el parche del número de giro de `contactos.py`: hasta ahí el signo
#: se decide (la distancia exacta, sólo hasta su alcance; más lejos es una cota y sale barata). Una penetración de más
#: de 3,5 mm ―un punto adentro del antagonista y a más de 3,5 mm de todo vértice suyo― no se vería; la colocación no
#: deja nada así (en el banco, p90 de 0,66 mm).
CERCA_MM = 3.5
#: Las caras del obstáculo se parten a esto, para que «distancia al vértice más cercano» acote bien la distancia a la
#: superficie en el filtro de `CERCA_MM` (la pared del vecino tiene triángulos largos donde s salta).
ARISTA_OBSTACULO_MM = 0.5
#: La faceta de contacto: vértices a menos de esto de la distancia buscada.
FACETA_MM = 0.01


@dataclass(frozen=True)
class Objetivos:
    """A qué distancia tiene que quedar la corona de cada cosa, en mm, y de dónde salió el número.

    `antagonista_mm` y `vecino_mm`: la distancia buscada (0 = contacto justo; > 0 holgura; < 0 interferencia
    deliberada). `entrada_vecino_mm`: cuánto se mete la cara proximal en el vecino al tirarla, antes de recortar; es
    lo que da el área del contacto (con 0 queda un punto). Sin `fuente`, `ajustar` se niega.
    """
    antagonista_mm: float
    vecino_mm: float
    entrada_vecino_mm: float
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                f"las distancias buscadas (antagonista {self.antagonista_mm} mm, vecino {self.vecino_mm} mm, entrada "
                f"{self.entrada_vecino_mm} mm) no declaran de dónde salen. Deciden si la corona se puede morder y si "
                f"impacta comida: se le piden al profesional o salen de un protocolo escrito, no se suponen.")
        if not (-0.3 <= self.antagonista_mm <= 1.0):
            raise ValueError(f"distancia al antagonista de {self.antagonista_mm} mm: fuera de rango (−0,3 a 1,0).")
        if not (-0.3 <= self.vecino_mm <= 0.5):
            raise ValueError(f"distancia al vecino de {self.vecino_mm} mm: fuera de rango (−0,3 a 0,5).")
        if not (0.0 <= self.entrada_vecino_mm <= 0.5):
            raise ValueError(f"entrada al vecino de {self.entrada_vecino_mm} mm: fuera de rango (0 a 0,5).")


# ══ POLÍTICA DE APROBACIÓN ═══════════════════════════════════════════════════════════════════════════════════════
# Vive acá porque es su único consumidor; cuando la use otra etapa (la 10, el espesor) se muda a su propio módulo.

NIVELES = {"A": "bloqueo duro", "B": "bloqueo según la edición", "C": "a tu riesgo (pide confirmación)",
           "D": "aviso"}
#: Si un hallazgo de nivel B bloquea, por edición. Es la ESTRUCTURA del estudio (§4.4: más estricto en consultorio,
#: donde no hay técnico que lo revise antes de fresar); qué hallazgo es B lo decidimos nosotros, abajo.
B_BLOQUEA = {"laboratorio": False, "consultorio": True}
#: El nivel de cada hallazgo que emite este módulo.
NIVEL_HALLAZGO = {
    # una malla con caras dadas vuelta o NaN no la lee el CAM: no hay opción
    "malla_invalida": "A",
    # lo que el corte no pudo sacar (cae en la zona protegida): la corona queda alta o no entra
    "penetracion_antagonista": "B",
    "penetracion_vecino": "B",
    # la corona ocupa la sombra del vecino: no se puede insertar por el eje
    "sombra_vecino": "B",
    # falta un contacto: se ve y se corrige a mano (el estudio lo trata como aviso)
    "sin_contacto_vecino": "D",
    "sin_contacto_oclusal": "D",
    # el sistema corrigió un parámetro para no plegar la malla: «corregido dentro de límites»
    "radio_corregido": "D",
    "rampa_corregida": "D",
    # un paso se hizo con más radio, o a medias, para no plegar la malla (lo que falta queda medido aparte)
    "pliegue_evitado": "D",
    # PENDIENTE (Alfredo): zonas donde el signo no es confiable. Por defecto aviso; `Politica.signo_no_confiable`.
    "signo_no_confiable": "D",
}


@dataclass(frozen=True)
class Politica:
    """Con qué edición se aprueba, y los niveles que se cambian respecto de `NIVEL_HALLAZGO`.

    `signo_no_confiable` es la decisión PENDIENTE de Alfredo (¿una zona con el signo dudoso bloquea?): D por defecto.
    `aceptados_a_riesgo`: los códigos de nivel C que el profesional aceptó en el diálogo; quedan anotados.
    """
    edicion: str = "laboratorio"
    signo_no_confiable: str = "D"
    niveles: dict = field(default_factory=dict)
    aceptados_a_riesgo: frozenset = frozenset()

    def nivel(self, codigo: str) -> str:
        if codigo == "signo_no_confiable":
            return self.signo_no_confiable
        return self.niveles.get(codigo, NIVEL_HALLAZGO[codigo])

    def verificar(self) -> None:
        if self.edicion not in B_BLOQUEA:
            raise ValueError(f"edición «{self.edicion}»: tiene que ser una de {', '.join(B_BLOQUEA)}.")
        for c, n in list(self.niveles.items()) + [("signo_no_confiable", self.signo_no_confiable)]:
            if n not in NIVELES:
                raise ValueError(f"nivel «{n}» para «{c}»: tiene que ser A, B, C o D.")

    def bloquea(self, hallazgo: dict) -> bool:
        n = hallazgo["nivel"]
        return (n == "A" or (n == "B" and B_BLOQUEA[self.edicion])
                or (n == "C" and hallazgo["codigo"] not in self.aceptados_a_riesgo))


def _hallazgo(politica: Politica, codigo: str, mensaje: str, **datos) -> dict:
    n = politica.nivel(codigo)
    h = {"codigo": codigo, "nivel": n, "que_es": NIVELES[n], "mensaje": mensaje} | datos
    if codigo == "signo_no_confiable":
        h["pendiente"] = "decisión de Alfredo: si una zona con el signo dudoso bloquea la aprobación"
    h["bloquea"] = politica.bloquea(h)
    return h


# ══ GEOMETRÍA ════════════════════════════════════════════════════════════════════════════════════════════════════

def altura_sobre_margen(P: np.ndarray, margen: np.ndarray) -> np.ndarray:
    """Altura de cada punto sobre el margen, con la altura del margen leída en su ángulo (tabla de 0,5°)."""
    M = np.asarray(margen, float)
    centro = M.mean(0)
    t, _, z_m = _tabla_margen(M, centro)
    P = np.asarray(P, float)
    n = len(t)
    x = (np.arctan2(P[:, 1] - centro[1], P[:, 0] - centro[0]) + np.pi) / (2 * np.pi) * n
    return P[:, 2] - np.interp(x, np.arange(n + 1), np.r_[z_m, z_m[:1]])


def vecinos_en_arcada(arcada: np.ndarray, caras: np.ndarray, margen: np.ndarray, mesial,
                      huella_mm: float = 0.3, sobre_margen_mm: float = 0.5, cerca_mm: float = 3.0,
                      minimo: int = 20) -> dict:
    """Las caras de cada vecino en la arcada preparada de un caso REAL (sin la preparación suelta ni el diente
    original que tiene el banco): {'mesial'|'distal': (caras, hacia)}, en el marco de la pieza (Z oclusal).

    Fuera queda el muñón: las caras con algún vértice dentro de la huella del margen (radio del margen en su ángulo
    + `huella_mm`), o por debajo de margen + `sobre_margen_mm`. Lo que sobra se parte en dos por el eje MD. Un lado
    entra si tiene al menos `minimo` caras a menos de `cerca_mm` del margen en planta. Como `medir_banco.vecinos_banco`,
    NO se recorta la encía de la vecina: eso dejaría un borde artificial justo en el contacto.
    """
    from scipy.spatial import cKDTree

    P = np.asarray(arcada, float)
    F = np.asarray(caras)
    M = np.asarray(margen, float)
    c = M.mean(0)
    t, r_m, _ = _tabla_margen(M, c)
    n = len(t)
    x = (np.arctan2(P[:, 1] - c[1], P[:, 0] - c[0]) + np.pi) / (2 * np.pi) * n
    r_borde = np.interp(x, np.arange(n + 1), np.r_[r_m, r_m[:1]]) + huella_mm
    afuera = (np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) > r_borde) & (altura_sobre_margen(P, M) > sobre_margen_mm)
    sel = afuera[F].all(1)
    G = P[F].mean(1)
    m = np.asarray(mesial, float).copy(); m[2] = 0; m /= np.linalg.norm(m)
    lado = (G - c) @ m
    cerca = cKDTree(M[:, :2]).query(G[:, :2], distance_upper_bound=cerca_mm)[0] < cerca_mm
    out = {}
    for nombre, signo in (("mesial", 1.0), ("distal", -1.0)):
        s = sel & (signo * lado > 0)
        if (s & cerca).sum() >= minimo:
            out[nombre] = (F[s], signo * m)
    return out


def peso_protegido(h: np.ndarray, zona_mm: float, transicion_mm: float = TRANSICION_MM) -> np.ndarray:
    """0 hasta `zona_mm` sobre el margen, 1 desde `zona_mm + transicion_mm`, coseno alzado en el medio."""
    u = np.clip((np.asarray(h, float) - zona_mm) / transicion_mm, 0.0, 1.0)
    return 0.5 * (1.0 - np.cos(np.pi * u))


def _distancia(Q: np.ndarray, dist: DistanciaAbierta, arbol) -> np.ndarray:
    """Distancia con signo (negativo = adentro) de cada punto al obstáculo abierto; sólo se calcula donde puede
    violar algo (a menos de `CERCA_MM` de sus vértices): el resto se informa con la distancia al vértice."""
    d = arbol.query(Q)[0]
    cerca = d <= CERCA_MM
    if cerca.any():
        d[cerca] = dist(Q[cerca])["d"]
    return d


def _avance(P: np.ndarray, hueco, u: np.ndarray, meta: float, t_max: float = 4.0):
    """Para cada punto con hueco(P) < meta, el t ≥ 0 tal que hueco(P + t·u) = meta (u: la dirección en que el hueco
    crece). Regula falsi con la variante de Illinois: se acota y se cierra, y se devuelve el extremo del lado que
    CUMPLE (hueco ≥ meta), así que lo que se corrige nunca queda corto. Devuelve (t, resuelto)."""
    f_lo = hueco(P) - meta
    lo = np.zeros(len(P))
    hi = np.minimum(np.maximum(-f_lo, 1e-3) * 1.05, t_max)
    f_hi = hueco(P + hi[:, None] * u) - meta
    for _ in range(4):                                     # acotar: si con pendiente 1 no alcanza, se duplica
        falta = f_hi < 0
        if not falta.any():
            break
        lo[falta], f_lo[falta] = hi[falta], f_hi[falta]
        hi[falta] = np.minimum(hi[falta] * 2.0, t_max)
        f_hi[falta] = hueco(P[falta] + hi[falta, None] * u) - meta
    lado = np.zeros(len(P), int)
    for _ in range(12):
        act = (f_hi >= 0) & (f_hi > TOLERANCIA_MM / 5) & ((hi - lo) > 1e-5)
        if not act.any():
            break
        t = hi[act] - f_hi[act] * (hi[act] - lo[act]) / np.maximum(f_hi[act] - f_lo[act], 1e-12)
        t = np.clip(t, lo[act] + 1e-6, hi[act] - 1e-6)
        f = hueco(P[act] + t[:, None] * u) - meta
        i = np.nonzero(act)[0]
        arriba = f >= 0
        # Illinois: si el mismo extremo se queda dos veces, se le parte el valor al otro
        a, b = i[arriba], i[~arriba]
        f_lo[a] = np.where(lado[a] == 1, f_lo[a] / 2, f_lo[a])
        hi[a], f_hi[a], lado[a] = t[arriba], f[arriba], 1
        f_hi[b] = np.where(lado[b] == -1, f_hi[b] / 2, f_hi[b])
        lo[b], f_lo[b], lado[b] = t[~arriba], f[~arriba], -1
    return hi, f_hi >= 0


def _campo(P: np.ndarray, centros: np.ndarray, t: np.ndarray, radio: float) -> np.ndarray:
    """D(p) = máx_i t_i·φ(|p − c_i| / radio), con φ = 1 hasta la mitad del radio y un coseno alzado hasta 0 en el radio.

    El máximo y no la suma: cada centro recibe por lo menos su t (φ(0) = 1), nada lejos de los centros se mueve, y
    dos centros vecinos no se suman (eso hundiría el medio). LA MESETA ES LO QUE CONSERVA LA FORMA: con un coseno alzado
    desde el centro el campo se curva más que la cúspide (t·π²/4r² contra 1/2ρ) y la cúspide se aplana igual ―medido:
    en el domo de radio 5 bajo 0,30 mm, el último medio milímetro bajaba entre 0,07 y 0,30 y quedaba 1 mm² de faceta―;
    con la meseta, lo que está a menos de r/2 del punto más hundido baja como un bloque.
    Los centros se diezman a un vóxel de 0,1 mm quedándose con el t mayor (dentro de la meseta no cambia nada).
    """
    from scipy.spatial import cKDTree

    D = np.zeros(len(P))
    if not len(centros):
        return D
    clave = np.floor(centros / 0.1).astype(np.int64)
    orden = np.lexsort((-t,) + tuple(clave.T))
    _, primero = np.unique(clave[orden], axis=0, return_index=True)
    c, tc = centros[orden[primero]], t[orden[primero]]
    arbol = cKDTree(P)
    for i in range(0, len(c), 400):
        vec = arbol.query_ball_point(c[i:i + 400], radio)
        n = np.fromiter((len(v) for v in vec), int, len(vec))
        if not n.sum():
            continue
        j = np.concatenate([np.asarray(v, int) for v in vec])
        k = np.repeat(np.arange(len(n)) + i, n)
        r = np.linalg.norm(P[j] - c[k], axis=1)
        np.maximum.at(D, j, tc[k] * 0.5 * (1.0 + np.cos(np.pi * np.clip(2.0 * r / radio - 1.0, 0.0, 1.0))))
    return D


@dataclass
class Muro:
    """El vecino visto desde la corona a lo largo de `hacia`: la pared s(x, z) y la bloqueada s_B (inf = no hay)."""
    origen: np.ndarray
    ejes: np.ndarray            #: columnas (x, hacia, z)
    xs: np.ndarray
    zs: np.ndarray
    s: np.ndarray               #: (len(xs), len(zs)) la pared del vecino tal cual
    s_bloqueada: np.ndarray     #: min de arriba hacia abajo: la que la corona no puede pasar al entrar
    vertices: np.ndarray        #: la pared bloqueada como malla abierta, normales hacia la corona
    caras: np.ndarray

    def local(self, P):
        return (np.asarray(P, float) - self.origen) @ self.ejes

    def leer(self, P, cual: str = "s_bloqueada") -> np.ndarray:
        """s en (x, z) de cada punto, bilineal; inf si algún nodo de la celda no tiene pared."""
        S = getattr(self, cual)
        L = self.local(P)
        paso = self.xs[1] - self.xs[0]
        fx, fz = (L[:, 0] - self.xs[0]) / paso, (L[:, 2] - self.zs[0]) / paso
        i, k = np.floor(fx).astype(int), np.floor(fz).astype(int)
        dentro = (i >= 0) & (i < len(self.xs) - 1) & (k >= 0) & (k < len(self.zs) - 1)
        out = np.full(len(L), np.inf)
        i, k, a, b = i[dentro], k[dentro], (fx - np.floor(fx))[dentro], (fz - np.floor(fz))[dentro]
        with np.errstate(invalid="ignore"):
            v = (S[i, k] * (1 - a) * (1 - b) + S[i + 1, k] * a * (1 - b)
                 + S[i, k + 1] * (1 - a) * b + S[i + 1, k + 1] * a * b)
        out[dentro] = np.where(np.isfinite(v), v, np.inf)
        return out

    def en_sombra(self, P, tol: float = 0.0) -> np.ndarray:
        """¿El punto queda más allá de la pared bloqueada? Es decir: subiendo en +Z desde él se choca al vecino."""
        return self.local(P)[:, 1] > self.leer(P) + tol


def bloquear_retenciones(Vn: np.ndarray, Fn: np.ndarray, origen: np.ndarray, hacia: np.ndarray,
                         rango_x: tuple, rango_z: tuple, paso: float = PASO_MURO_MM) -> Muro:
    """La pared del vecino bloqueada en retenciones respecto de +Z (el eje de inserción del marco de la pieza).

    `hacia`: de la corona al vecino (se proyecta ⟂ Z). `rango_x`: el ancho a cubrir, en la coordenada x del muro
    (perpendicular a `hacia` y a Z) relativa a `origen`; `rango_z`: desde dónde. Hacia arriba se cubre hasta lo más
    alto del vecino, porque lo que bloquea puede estar por encima de la corona.

    Rasterizado: cada triángulo del vecino, proyectado al plano (x, z), da s por interpolación baricéntrica en los
    nodos que cubre; en cada nodo queda el s más chico (la cara de acá del vecino). Exacto en los nodos.
    """
    ez = np.array([0.0, 0.0, 1.0])
    h = np.asarray(hacia, float) - float(np.asarray(hacia, float) @ ez) * ez
    if np.linalg.norm(h) < 1e-9:
        raise ValueError("`hacia` es paralelo al eje de inserción: un vecino tiene que estar al costado.")
    h /= np.linalg.norm(h)
    ex = np.cross(h, ez)
    E = np.column_stack([ex, h, ez])
    L = (np.asarray(Vn, float) - origen) @ E
    T = L[np.asarray(Fn)]
    x0, x1 = rango_x
    sel = (T[:, :, 0].max(1) >= x0) & (T[:, :, 0].min(1) <= x1) & (T[:, :, 2].max(1) >= rango_z[0])
    T = T[sel]
    z1 = max(float(rango_z[1]), float(T[:, :, 2].max()) if len(T) else rango_z[1])
    xs = np.arange(x0, x1 + paso / 2, paso)
    zs = np.arange(rango_z[0], z1 + paso / 2, paso)
    S = np.full((len(xs), len(zs)), np.inf)
    if len(T):
        a, z = T[:, :, 0], T[:, :, 2]
        i0 = np.clip(np.ceil((a.min(1) - xs[0]) / paso - 1e-9).astype(int), 0, len(xs))
        i1 = np.clip(np.floor((a.max(1) - xs[0]) / paso + 1e-9).astype(int), -1, len(xs) - 1)
        k0 = np.clip(np.ceil((z.min(1) - zs[0]) / paso - 1e-9).astype(int), 0, len(zs))
        k1 = np.clip(np.floor((z.max(1) - zs[0]) / paso + 1e-9).astype(int), -1, len(zs) - 1)
        ni, nk = np.maximum(i1 - i0 + 1, 0), np.maximum(k1 - k0 + 1, 0)
        n = ni * nk
        tri = np.repeat(np.arange(len(T)), n)
        loc = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        gi = i0[tri] + loc // np.maximum(nk[tri], 1)
        gk = k0[tri] + loc % np.maximum(nk[tri], 1)
        q = np.c_[xs[gi], zs[gk]]
        p0, p1, p2 = (T[tri, j][:, [0, 2]] for j in range(3))
        v0, v1, v2 = p1 - p0, p2 - p0, q - p0
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        ok = np.abs(den) > 1e-12                       # las caras vistas de canto no tapan nada (sus vecinas sí)
        den = np.where(ok, den, 1.0)
        b1 = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
        b2 = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
        ok &= (b1 >= -1e-9) & (b2 >= -1e-9) & (b1 + b2 <= 1 + 1e-9)
        s = (1 - b1 - b2) * T[tri, 0, 1] + b1 * T[tri, 1, 1] + b2 * T[tri, 2, 1]
        np.minimum.at(S, (gi[ok], gk[ok]), s[ok])
    SB = np.minimum.accumulate(S[:, ::-1], axis=1)[:, ::-1]

    # la pared bloqueada como malla: un quad por celda con los cuatro nodos con pared
    I, K = np.meshgrid(np.arange(len(xs)), np.arange(len(zs)), indexing="ij")
    Vm = origen + np.c_[xs[I.ravel()], np.where(np.isfinite(SB), SB, 0).ravel(), zs[K.ravel()]] @ E.T
    nz = len(zs)
    fin = np.isfinite(SB)
    c = fin[:-1, :-1] & fin[1:, :-1] & fin[:-1, 1:] & fin[1:, 1:]
    ii, kk = np.nonzero(c)
    a00, a10, a01, a11 = ii * nz + kk, (ii + 1) * nz + kk, ii * nz + kk + 1, (ii + 1) * nz + kk + 1
    Fm = np.r_[np.c_[a00, a10, a11], np.c_[a00, a11, a01]]
    if len(Fm):
        nrm = np.cross(Vm[Fm[:, 1]] - Vm[Fm[:, 0]], Vm[Fm[:, 2]] - Vm[Fm[:, 0]])
        if float((nrm @ h).sum()) > 0:              # las normales tienen que mirar a la corona (−hacia)
            Fm = Fm[:, ::-1]
    usados, Fl = np.unique(Fm, return_inverse=True)
    return Muro(origen=np.asarray(origen, float), ejes=E, xs=xs, zs=zs, s=S, s_bloqueada=SB,
                vertices=Vm[usados], caras=Fl.reshape(-1, 3))


def distancia_al_muro(muro: Muro, corona: np.ndarray):
    """La función puntos → distancia con signo a la pared BLOQUEADA del vecino (negativo = del otro lado: adentro del
    vecino o en su sombra). La distancia sale del número de giro sobre la pared; dentro de la sombra es adentro aunque
    el número de giro no lo decida (al borde de la pared, o vista de canto).

    Es la medida que sirve para el contacto proximal. La del vecino CRUDO (`contactos.medir`) se equivoca de signo en
    la tronera: un punto en el hueco entre el vecino y la encía ve un bolsillo de escaneo abierto que lo envuelve
    (número de giro 0,12–0,16, arriba del umbral) y lo informa «adentro» a 1,4 mm. Medido en el banco (26/10): el
    diente ORIGINAL «penetraba» 0,11–0,20 mm y la corona diseñada 1,4–1,5 mm; contra la pared, ninguno."""
    dist = _obstaculo_malla(muro.vertices, muro.caras, corona)
    return lambda Q: (lambda d: np.where(muro.en_sombra(Q), -np.abs(d), d))(dist(Q))


# ══ EL AJUSTE ════════════════════════════════════════════════════════════════════════════════════════════════════

@dataclass
class _Obstaculo:
    nombre: str
    tipo: str                    #: "antagonista" o "vecino"
    u: np.ndarray                #: dirección en que la corona se ALEJA (el hueco crece)
    meta: float
    hueco: object                #: función puntos → distancia con signo a lo que hay que respetar
    muro: Muro | None = None
    _V: np.ndarray | None = None
    _d: np.ndarray | None = None

    def corona(self, V: np.ndarray) -> np.ndarray:
        """La distancia de TODOS los vértices de la corona, recalculando sólo los que se movieron desde la última vez
        (el obstáculo no se mueve). Cada paso del ajuste mueve una zona chica: recalcular la corona entera era 2/3
        del tiempo."""
        if self._V is None or self._V.shape != V.shape:
            self._d = self.hueco(V)
        else:
            mov = np.any(V != self._V, axis=1)
            if mov.any():
                self._d = self._d.copy()
                self._d[mov] = self.hueco(V[mov])
        self._V = V.copy()
        return self._d


#: Cuánto puede llegar a moverse la corona en el ajuste, para recortar el obstáculo una sola vez (ver abajo).
MOVIMIENTO_MAX_MM = 3.0


def _obstaculo_malla(V, F, corona):
    """La función de distancia con signo a un obstáculo, con el obstáculo RECORTADO a lo que puede importar: las caras
    a menos de parche + `CERCA_MM` + `MOVIMIENTO_MAX_MM` de la corona. Con la arcada entera (270 k caras) eran 0,8 s
    por llamada y 45 s por caso. El número de giro sale del parche alrededor de cada punto, que queda adentro del
    recorte; lo único que cambia son los bordes que se informan, y esto no los usa. Y la distancia es PERSISTENTE
    (`contactos.DistanciaAbierta`): el ajuste la llama ~55 veces contra el mismo obstáculo, y rehacer sus árboles y
    bordes en cada una era el 95 % de sus 13 s (26/10)."""
    from scipy.spatial import cKDTree

    from contactos import PARCHE_MM

    V, F = np.asarray(V, float), np.asarray(F)
    T = V[F]
    arista = np.linalg.norm(T - T[:, [1, 2, 0]], axis=2).max(1)
    alcance = PARCHE_MM + CERCA_MM + MOVIMIENTO_MAX_MM
    dv = np.full(len(V), np.inf)
    usados = np.unique(F)
    dv[usados] = cKDTree(np.asarray(corona, float)).query(V[usados], distance_upper_bound=alcance + arista.max())[0]
    F = F[dv[F].min(1) <= alcance + arista]
    usados, Fl = np.unique(F, return_inverse=True)
    V, F = V[usados], Fl.reshape(-1, 3)
    if not len(F):
        return lambda Q: np.full(len(Q), np.inf)
    if np.linalg.norm(V[F] - V[F][:, [1, 2, 0]], axis=2).max() > ARISTA_OBSTACULO_MM:
        import trimesh
        V, F = trimesh.remesh.subdivide_to_size(V, F, max_edge=ARISTA_OBSTACULO_MM, max_iter=12)
        V, F = np.asarray(V, float), np.asarray(F)
    arbol = cKDTree(V)
    dist = DistanciaAbierta(V, F)
    return lambda Q: _distancia(np.asarray(Q, float), dist, arbol)


def _radio_sin_pliegue(radio, t, nombre, avisos):
    """|∂D| ≤ t·π/r a lo largo de u (el coseno cae en media radio): con r < π·t una superficie paralela a u se daría
    vuelta. Se agranda el radio (con margen 1,25) y se avisa: «corregido dentro de límites»."""
    r_min = 1.25 * np.pi * float(t)
    if radio >= r_min:
        return radio
    avisos.append(("radio_corregido",
                   f"{nombre}: para correr {t:.2f} mm sin plegar la malla el radio del falloff se agrandó de "
                   f"{radio:.2f} a {r_min:.2f} mm (corregido dentro de límites).",
                   {"radio_pedido_mm": radio, "radio_usado_mm": round(r_min, 3)}))
    return r_min


def _campo_columna(P, h, centros, h_c, t, radio, zona, avisos):
    """El campo oclusal: D(p) = máx_i t_i·φ(ρ_i/radio)·ψ_i(h), con ρ_i la distancia EN PLANTA (⟂ Z) al centro y ψ_i
    una rampa (coseno alzado) que vale 0 en la zona protegida y 1 a la altura del centro.

    Por qué en columna y no en bola. Bajar la cara oclusal mientras el borde queda quieto es COMPRIMIR la pared axial,
    y la malla se pliega donde esa compresión supera 1 (∂D/∂z ≥ 1). Con una bola de radio r y el peso de la zona
    protegida, la compresión se juntaba en r/2 + la transición: medido en 001_16 (26/10), 391 caras dadas vuelta a
    2,0–2,5 mm del margen bajando 0,76 mm. En columna, los desplazamientos en planta no pliegan nada (son un corte
    paralelo a Z: det = 1 − ∂D/∂z) y la pared se comprime parejo en toda su altura: ∂D/∂z ≤ t·π/(2H), con H la altura
    del centro sobre la zona protegida. Si H no alcanza para bajar t sin plegar (H < 1,25·π·t/2), la rampa se estira
    por encima del centro: no llega a bajarlo entero y el resto lo saca el recorte. Se avisa.
    """
    from scipy.spatial import cKDTree

    D = np.zeros(len(P))
    if not len(centros):
        return D
    clave = np.floor(centros / 0.1).astype(np.int64)
    orden = np.lexsort((-t,) + tuple(clave.T))
    _, primero = np.unique(clave[orden], axis=0, return_index=True)
    sel = orden[primero]
    c, hc, tc = centros[sel], h_c[sel], t[sel]
    H = np.maximum(hc - zona, 1e-6)
    H_min = 1.25 * np.pi / 2 * tc
    if (H < H_min).any():
        k = int(np.argmax(H_min - H))
        avisos.append(("rampa_corregida",
                       f"antagonista: hay que bajar {tc[k]:.2f} mm un punto que está a {H[k]:.2f} mm de la zona "
                       f"protegida; para no plegar la pared, la adaptación lo baja sólo en parte y el resto lo recorta "
                       f"(queda una faceta ahí).", {"bajar_mm": round(float(tc[k]), 3), "altura_mm": round(float(H[k]), 3)}))
    H = np.maximum(H, H_min)
    arbol = cKDTree(P[:, :2])
    for i in range(0, len(c), 400):
        vec = arbol.query_ball_point(c[i:i + 400, :2], radio)
        n = np.fromiter((len(v) for v in vec), int, len(vec))
        if not n.sum():
            continue
        j = np.concatenate([np.asarray(v, int) for v in vec])
        k = np.repeat(np.arange(len(n)) + i, n)
        rho = np.linalg.norm(P[j, :2] - c[k, :2], axis=1)
        phi = 0.5 * (1.0 + np.cos(np.pi * np.clip(2.0 * rho / radio - 1.0, 0.0, 1.0)))
        psi = 0.5 * (1.0 - np.cos(np.pi * np.clip((h[j] - zona) / H[k], 0.0, 1.0)))
        np.maximum.at(D, j, tc[k] * phi * psi)
    return D


def _volteadas(V0, V1, F) -> int:
    """Cuántas caras (con área) quedan con la orientación dada vuelta al pasar de V0 a V1."""
    a = np.cross(V0[F[:, 1]] - V0[F[:, 0]], V0[F[:, 2]] - V0[F[:, 0]])
    b = np.cross(V1[F[:, 1]] - V1[F[:, 0]], V1[F[:, 2]] - V1[F[:, 0]])
    return int((((a * b).sum(1) <= 0) & (np.einsum('ij,ij->i', a, a) > 1e-16)).sum())


def _sin_pliegue(V, malla, desplazar, que: str, avisos) -> tuple:
    """Aplica `desplazar(f)` (el desplazamiento con el radio ×f) SÓLO si no da vuelta ninguna cara.

    La cota de `_radio_sin_pliegue` es la del campo solo; en la malla real se suma el peso de la zona protegida, que
    depende de la altura sobre el margen y el margen sube y baja con el ángulo: moverse en horizontal cambia esa altura.
    Medido en el banco (26/10): tirones proximales de 1,1–1,5 mm en un incisivo festoneado (012_21) daban vuelta 588
    caras con la cota cumplida. Así que se verifica: radio ×1, ×2, ×4; y si ni así, el mismo campo a la mitad, un
    cuarto… Lo que no se mueve queda medido (quedan n mm, o sin contacto) y se avisa.
    La orientación se compara contra la corona ORIGINAL (`malla` = (caras, vértices de entrada)), no contra el paso
    anterior: pasos que giran una cara 60° cada uno la terminan dando vuelta entre los dos, y cada uno pasaba.
    Devuelve (V, fracción aplicada)."""
    F, V0 = malla
    for f in (1.0, 2.0, 4.0):
        D = desplazar(f)
        if not _volteadas(V0, V + D, F):
            if f > 1:
                avisos.append(("pliegue_evitado", f"{que}: con el radio pedido la malla se plegaba; se hizo con el "
                                                  f"radio ×{f:.0f}.", {"factor_radio": f}))
            return V + D, 1.0
    for k in range(1, 6):
        e = 0.5 ** k
        if not _volteadas(V0, V + e * D, F):
            avisos.append(("pliegue_evitado", f"{que}: ni con el radio ×4 se podía mover entero sin plegar la malla; "
                                              f"se movió el {100 * e:.0f} % y lo que falta queda medido.",
                           {"factor_radio": 4.0, "fraccion": e}))
            return V + e * D, e
    avisos.append(("pliegue_evitado", f"{que}: no se pudo mover sin plegar la malla; quedó como estaba.",
                   {"fraccion": 0.0}))
    return V, 0.0


def _empujar(V, malla, ob: _Obstaculo, w, h, radio, zona, avisos):
    """Adaptación que conserva la forma: los que violan la meta fijan cuánto alejarse, y el campo con falloff lleva
    la superficie entera. Oclusal: en columna con rampa hasta la zona protegida (`_campo_columna`). Proximal: en bola,
    con el peso de la zona protegida (moverse en horizontal no comprime la pared en Z)."""
    d = ob.corona(V)
    viol = (d < ob.meta - TOLERANCIA_MM / 5) & (w > 0)
    if not viol.any():
        return V, 0.0
    t, _ = _avance(V[viol], ob.hueco, ob.u, ob.meta)
    if ob.tipo == "antagonista":
        def desplazar(f):
            # la columna lleva su propia rampa (la zona protegida); los `fijos` (w = 0 fuera de ella: el intradós de una
            # cáscara) no los mueve nadie. Sin esto, bajar la cara oclusal arrastraba el intradós (0,2 mm en la prueba)
            return (_campo_columna(V, h, V[viol], h[viol], t, radio * f, zona, avisos if f == 1 else []) * (w > 0))[:, None] * ob.u
    else:
        r0 = _radio_sin_pliegue(radio, t.max(), ob.nombre, avisos)

        def desplazar(f):
            return (_campo(V, V[viol], t, r0 * f) * w)[:, None] * ob.u
    V, e = _sin_pliegue(V, malla, desplazar, f"{ob.nombre} (adaptación)", avisos)
    return V, float(t.max()) * e


def _tirar(V, malla, ob: _Obstaculo, w, radio, entrada, avisos):
    """Sin contacto: la cara proximal se tira hacia el vecino desde su punto más cercano, con falloff, hasta meterse
    `entrada` más allá de la meta (el recorte de después deja la faceta). Devuelve (V, cuánto se tiró, hueco antes)."""
    d_todos = ob.corona(V)
    # el centro del tirón, donde el peso es pleno: tirar desde la transición dejaría el contacto a medias
    d = np.where(w > 0.999, d_todos, np.inf)
    k = int(np.argmin(d))
    if not np.isfinite(d[k]) or d[k] <= ob.meta + TOLERANCIA_MM:
        return V, 0.0, float(d[k])
    if d[k] > ALCANCE_MM:
        return V, 0.0, float(d[k])                         # no hay vecino al alcance: no se inventa el contacto
    meta = ob.meta - entrada
    s, ok = _avance(V[k:k + 1], lambda Q: -ob.hueco(Q), -ob.u, -meta)
    s = float(s[0])
    r0 = _radio_sin_pliegue(radio, s, ob.nombre, avisos)
    forma = _campo(V, V[k:k + 1], np.ones(1), r0) * w
    # El tirón se calcula para el punto más cercano, pero la cara que se acerca es ancha: con una pared oblicua otros
    # puntos entran más que la entrada pedida (en 001_16, 0,88 mm de tirón por 0,26 de hueco) y el recorte de después
    # se vuelve hondo, que es justo donde la proyección pliega la malla. Se ajusta s (bisección) para que lo MÁS hondo
    # entre la entrada pedida, no más.
    # sólo los que PUEDEN llegar a la meta: tirando x·forma, la distancia baja a lo sumo eso
    mov = (forma > 0) & (d_todos - s * forma < meta + TOLERANCIA_MM)
    hondo = lambda x: float(ob.hueco(V[mov] - x * forma[mov, None] * ob.u).min())  # noqa: E731
    if hondo(s) < meta - TOLERANCIA_MM:
        lo, hi = 0.0, s
        for _ in range(8):
            mid = 0.5 * (lo + hi)
            lo, hi = (lo, mid) if hondo(mid) < meta else (mid, hi)
        s = lo

    def desplazar(f):
        fo = forma if f == 1 else _campo(V, V[k:k + 1], np.ones(1), r0 * f) * w
        return -s * fo[:, None] * ob.u
    V, e = _sin_pliegue(V, malla, desplazar, f"{ob.nombre} (tirar hacia el vecino)", avisos)
    return V, s * e, float(d[k])


def _recortar(V, malla, ob: _Obstaculo, w, puro: bool, avisos):
    """El corte: cada vértice que todavía viola la meta se lleva a ella a lo largo de u. Los de la zona protegida no
    se tocan (quedan para el informe).

    `puro` (radio 0): proyección vértice por vértice. Es el corte exacto, y PLIEGA la malla donde la superficie es
    paralela a u o da la vuelta (la lámina de atrás se proyecta encima de la de adelante): medido en 001_16 (26/10),
    20 caras dadas vuelta cortando 0,7 mm contra el antagonista, y 11 recortando 0,05 mm de entrada proximal sobre el
    techo del reborde marginal. Sin `puro`, el mismo corte con el campo de meseta de radio MÍNIMO sin pliegue
    (1,25·π·t), verificado con `_sin_pliegue`: cada vértice que viola se corre por lo menos lo suyo y lo de alrededor
    acompaña en una décima de milímetro. La faceta sale igual de plana a la resolución de la malla.
    """
    d = ob.corona(V)
    viol = (d < ob.meta - TOLERANCIA_MM / 5) & (w > 0)
    if not viol.any():
        return V, 0
    t, _ = _avance(V[viol], ob.hueco, ob.u, ob.meta)
    if puro:
        V = V.copy()
        V[viol] += t[:, None] * ob.u
        return V, int(viol.sum())
    rc = max(1.25 * np.pi * float(t.max()), 0.05)
    # con el peso de la zona protegida, no con un escalón: el escalón al borde de la zona plegaba la malla en cada
    # recorte junto a ella (banco, 26/10). Lo que cae en la transición se corre a medias y queda medido.
    V, _ = _sin_pliegue(V, malla, lambda f: (_campo(V, V[viol], t, rc * f) * w)[:, None] * ob.u,
                        f"{ob.nombre} (recorte)", avisos)
    return V, int(viol.sum())


@dataclass
class CoronaAjustada:
    vertices: np.ndarray
    caras: np.ndarray
    aprueba: bool
    hallazgos: list
    medidas: dict
    procedencia: dict = field(default_factory=dict)
    #: lo que este paso NO hace y va después, en este orden
    pendiente: dict = field(default_factory=lambda: {
        "espesor_minimo": "etapa 10: va DESPUÉS de la adaptación y del recorte, y se re-evalúa al final de cada paso "
                          "(adaptación → recorte → espesor). Esta corona NO tiene el espesor verificado."})


def ajustar(vertices: np.ndarray, caras: np.ndarray, margen: np.ndarray, objetivos: Objetivos,
            antagonista: tuple | None = None, vecinos: dict | None = None, radio_mm: float = RADIO_MM,
            zona_protegida_mm: float = ZONA_PROTEGIDA_MM, politica: Politica = Politica(),
            bloquear: bool = True, fijos: np.ndarray | None = None) -> CoronaAjustada:
    """Ajusta la corona (marco de la pieza: Z oclusal = eje de inserción) contra el antagonista y los vecinos.

    `antagonista`: (vértices, caras) del escaneo abierto, o una LISTA de ellos (las poses del antagonista en los
    movimientos del articulador: la corona queda a la distancia buscada de todas). `vecinos`: {nombre: (vértices, caras, hacia)}, con `hacia`
    la dirección de la corona a ese vecino. `radio_mm` = 0 es corte puro (sin adaptación que conserve la forma, y sin
    tirar hacia los vecinos). `bloquear=False` adapta contra el vecino crudo, sin bloquear sus retenciones: para una
    corona suelta es la contraprueba, no un modo de trabajo; entre dos pilares contiguos de UN puente es lo correcto
    (entran juntos, de una pieza: no hay sombra que esquivar). `fijos` (máscara por vértice): no se mueven nunca —el
    intradós de una cáscara, cuyo cemento ya se midió—; su peso es 0, como la zona protegida.
    """
    objetivos.verificar()
    politica.verificar()
    if radio_mm < 0:
        raise ValueError(f"radio de {radio_mm} mm: tiene que ser ≥ 0 (0 = corte puro).")
    V0 = np.asarray(vertices, float)
    F = np.asarray(caras)
    if not np.isfinite(V0).all():
        raise ValueError("la corona trae coordenadas no finitas.")
    w = peso_protegido(altura_sobre_margen(V0, margen), zona_protegida_mm)
    if fijos is not None:
        fijos = np.asarray(fijos, bool)
        if fijos.shape != (len(V0),):
            raise ValueError(f"`fijos` trae {fijos.shape} para {len(V0)} vértices.")
        w = np.where(fijos, 0.0, w)
    avisos: list = []

    obst: list[_Obstaculo] = []
    if antagonista is not None:
        # una lista de (V, F) son POSES del antagonista (la impronta dinámica: el antagonista en cada paso de los
        # movimientos del articulador): el hueco es el MÍNIMO de las distancias a cada una —la distancia a la unión—, no
        # la distancia a sus superficies juntas (adentro de una pose y afuera de otra, la superficie más cercana puede
        # ser la de la otra, y la profundidad saldría mal). Las poses que no se acercan a la corona no se miran.
        poses = antagonista if isinstance(antagonista, list) else [antagonista]
        huecos = []
        from scipy.spatial import cKDTree as _kd
        arbol0 = _kd(V0)
        for Va, Fa in poses:
            Va = np.asarray(Va, float)
            if len(poses) > 1 and float(arbol0.query(Va, distance_upper_bound=CERCA_MM + MOVIMIENTO_MAX_MM)[0].min()) == np.inf:
                continue
            huecos.append(_obstaculo_malla(Va, np.asarray(Fa), V0))
        if not huecos:
            huecos = [lambda Q: np.full(len(Q), np.inf)]
        hueco_a = huecos[0] if len(huecos) == 1 else (lambda Q, hs=tuple(huecos): np.min([h_(Q) for h_ in hs], axis=0))
        obst.append(_Obstaculo("antagonista", "antagonista", np.array([0.0, 0.0, -1.0]), objetivos.antagonista_mm, hueco_a))
    for nombre, (Vn, Fn, hacia) in (vecinos or {}).items():
        Vn, Fn = np.asarray(Vn, float), np.asarray(Fn)
        h = np.asarray(hacia, float).copy()
        h[2] = 0.0
        h /= np.linalg.norm(h)
        muro = None
        if bloquear:
            origen = np.r_[np.asarray(margen, float).mean(0)[:2], 0.0]
            ex = np.cross(h, [0.0, 0.0, 1.0])
            xc = (V0 - origen) @ ex
            muro = bloquear_retenciones(Vn, Fn, origen, h, (float(xc.min()) - 0.5, float(xc.max()) + 0.5),
                                        (float(V0[:, 2].min()), float(V0[:, 2].max())))
            hueco = distancia_al_muro(muro, V0)
        else:
            hueco = _obstaculo_malla(Vn, Fn, V0)
        obst.append(_Obstaculo(str(nombre), "vecino", -h, objetivos.vecino_mm, hueco, muro))

    antes = {ob.nombre: float(ob.corona(V0).min()) for ob in obst}
    V = V0
    tirado, movido_max = {}, {}
    # 1) adaptación que conserva la forma: primero los vecinos (tirar o correr), después el antagonista
    if radio_mm > 0:
        for ob in [o for o in obst if o.tipo == "vecino"] + [o for o in obst if o.tipo == "antagonista"]:
            if ob.tipo == "vecino":
                V, s, d0 = _tirar(V, (F, V0), ob, w, radio_mm, objetivos.entrada_vecino_mm, avisos)
                tirado[ob.nombre] = round(s, 4)
                if s > 0:
                    continue        # tirado adentro a propósito: lo que entró lo deja como faceta el recorte
                if d0 > ALCANCE_MM:
                    avisos.append(("sin_contacto_vecino",
                                   f"{ob.nombre}: el vecino está a {d0:.2f} mm, más que el alcance de la medida "
                                   f"({ALCANCE_MM} mm): no se tira la corona hacia él. Diastema, pieza ausente o "
                                   f"colocación corta: marcar el contacto a mano.", {"hueco_mm": round(d0, 3)}))
            V, movido_max[ob.nombre] = _empujar(V, (F, V0), ob, w, altura_sobre_margen(V, margen), radio_mm,
                                                zona_protegida_mm, avisos)
    # 2) recortar lo que quede. Dos vueltas: cortar contra uno puede meter un vértice en otro (bajar en −Z junto al
    #    reborde marginal del vecino)
    cortados = {ob.nombre: 0 for ob in obst}
    for _ in range(2):
        for ob in obst:
            V, n = _recortar(V, (F, V0), ob, w, radio_mm == 0, avisos)
            cortados[ob.nombre] += n

    # ── medidas ──
    area = _areas_por_vertice(V, F)
    desp = np.linalg.norm(V - V0, axis=1)
    banda = w == 0
    medidas: dict = {"desplazamiento_max_mm": round(float(desp.max()), 4),
                     "area_movida_mm2": round(float(area[desp > 1e-3].sum()), 2),
                     "banda_protegida_movida_max_mm": float(desp[banda].max()) if banda.any() else 0.0,
                     "volumen_cambio_mm3": None, "obstaculos": {}}
    import trimesh
    m0, m1 = trimesh.Trimesh(V0, F, process=False), trimesh.Trimesh(V, F, process=False)
    if m0.is_watertight:
        medidas["volumen_cambio_mm3"] = round(float(m1.volume - m0.volume), 3)   # < 0: se quitó material
    hallazgos = []
    volteadas = _volteadas(V0, V, F)
    if volteadas or not np.isfinite(V).all():
        hallazgos.append(_hallazgo(politica, "malla_invalida",
                                   f"el ajuste dio vuelta {volteadas} caras: la malla se plegó y el CAM no la puede "
                                   f"leer. Agrandar el radio del falloff o revisar la colocación.",
                                   caras_volteadas=volteadas))
    for ob in obst:
        d = ob.corona(V)
        dmin = float(d.min())
        queda = max(0.0, ob.meta - dmin)
        o = {"tipo": ob.tipo, "meta_mm": ob.meta, "hueco_min_antes_mm": round(antes[ob.nombre], 4),
             "hueco_min_mm": round(dmin, 4), "queda_mm": round(queda, 4),
             "penetracion_max_mm": round(max(0.0, -dmin), 4),
             "faceta_mm2": round(float(area[np.abs(d - ob.meta) <= FACETA_MM].sum()), 3),
             "contacto_mm2": round(float(area[(d >= ob.meta - TOLERANCIA_MM) & (d <= ob.meta + CONTACTO_MM)].sum()), 2),
             "vertices_cortados": cortados[ob.nombre], "movido_max_mm": round(movido_max.get(ob.nombre, 0.0), 4)}
        if ob.tipo == "vecino":
            o["tirado_mm"] = tirado.get(ob.nombre, 0.0)
            if ob.muro is not None:
                sombra = ob.muro.en_sombra(V, tol=TOLERANCIA_MM)
                o["sombra_mm2"] = round(float(area[sombra].sum()), 3)
                o["bloqueado"] = True
            else:
                o["bloqueado"] = False
        medidas["obstaculos"][ob.nombre] = o
        if queda > TOLERANCIA_MM:
            dentro = d < ob.meta - TOLERANCIA_MM
            codigo = "penetracion_antagonista" if ob.tipo == "antagonista" else "penetracion_vecino"
            zonas = {"protegida": float(area[dentro & (w == 0)].sum()),
                     "transicion": float(area[dentro & (w > 0) & (w < 1)].sum()),
                     "libre": float(area[dentro & (w >= 1)].sum())}
            hallazgos.append(_hallazgo(
                politica, codigo,
                f"{ob.nombre}: quedan {queda:.2f} mm por debajo de la distancia buscada ({ob.meta:.2f} mm) en "
                f"{area[dentro].sum():.2f} mm²: {zonas['protegida']:.2f} en la zona protegida junto al margen (no se "
                f"toca), {zonas['transicion']:.2f} en su transición (se corre a medias) y {zonas['libre']:.2f} donde "
                f"mover plegaba la malla.", queda_mm=round(queda, 4), area_mm2=round(float(area[dentro].sum()), 3),
                por_zona_mm2={k: round(v, 3) for k, v in zonas.items()}))
        if ob.tipo == "vecino" and o.get("sombra_mm2", 0) > 0:
            hallazgos.append(_hallazgo(
                politica, "sombra_vecino",
                f"{ob.nombre}: {o['sombra_mm2']:.2f} mm² de la corona quedan en la sombra del vecino respecto del eje "
                f"de inserción: al bajar, chocan con él. La corona no entra así.", area_mm2=o["sombra_mm2"]))
        if dmin > ob.meta + CONTACTO_MM:
            codigo = "sin_contacto_oclusal" if ob.tipo == "antagonista" else "sin_contacto_vecino"
            if not any(a[0] == codigo and a[1].startswith(ob.nombre) for a in avisos):
                hallazgos.append(_hallazgo(
                    politica, codigo,
                    f"{ob.nombre}: lo más cerca que queda la corona es {dmin:.2f} mm, más que la banda de contacto "
                    f"({CONTACTO_MM} mm sobre la meta): no hay contacto." +
                    (" La corona no se sube hacia el antagonista: eso es la colocación." if ob.tipo == "antagonista"
                     else ""), hueco_mm=round(dmin, 3)))
    for codigo, msg, datos in avisos:
        hallazgos.append(_hallazgo(politica, codigo, msg, **datos))

    return CoronaAjustada(
        vertices=V, caras=F, aprueba=not any(h["bloquea"] for h in hallazgos), hallazgos=hallazgos, medidas=medidas,
        procedencia={"metodo": "adaptación que conserva la forma (máximo de campos con meseta: en columna con rampa "
                               "hacia el margen contra el antagonista, en bola contra los vecinos) → recorte "
                               "unidireccional a la meta a lo largo de la dirección (" +
                               ("proyección por vértice: corte puro" if radio_mm == 0 else
                                "campo de radio mínimo sin pliegue") + ")",
                     "orden": ["vecinos: tirar o correr", "antagonista: correr en −Z", "recortar (2 vueltas)",
                               "espesor mínimo: PENDIENTE (etapa 10)"],
                     "objetivos": {"antagonista_mm": objetivos.antagonista_mm, "vecino_mm": objetivos.vecino_mm,
                                   "entrada_vecino_mm": objetivos.entrada_vecino_mm, "fuente": objetivos.fuente},
                     "radio_mm": radio_mm, "radio_fuente": "propio (diseño), a validar: ver RADIO_MM",
                     "zona_protegida_mm": zona_protegida_mm, "transicion_mm": TRANSICION_MM,
                     "zona_fuente": "la franja que deforma adaptar_franja_cervical (meseta + franja)",
                     "bloqueo_retenciones": bool(bloquear), "eje_insercion": "+Z del marco de la pieza",
                     "politica": {"edicion": politica.edicion, "b_bloquea": B_BLOQUEA[politica.edicion],
                                  "signo_no_confiable": politica.signo_no_confiable,
                                  "signo_no_confiable_pendiente": "decisión de Alfredo (por defecto D, aviso)",
                                  "niveles_cambiados": dict(politica.niveles),
                                  "aceptados_a_riesgo": sorted(politica.aceptados_a_riesgo)},
                     "convencion": "marco de la pieza: +Z oclusal / eje de inserción"},
    )


def hallazgos_de_signo(contacto, nombre: str, politica: Politica = Politica()) -> list:
    """Los hallazgos de signo no confiable de una medida de `contactos.medir` (o de `evaluar_*`): área cerca de un
    borde abierto o con número de giro débil. El nivel lo pone la política (PENDIENTE: D por defecto)."""
    get = (lambda k: contacto[k]) if isinstance(contacto, dict) else (lambda k: getattr(contacto, k))
    borde, debil = float(get("cerca_de_borde_mm2")), float(get("signo_debil_mm2"))
    if borde <= 0 and debil <= 0:
        return []
    return [_hallazgo(politica, "signo_no_confiable",
                      f"{nombre}: {borde:.2f} mm² junto a un borde abierto y {debil:.2f} mm² con número de giro débil: "
                      f"ahí no se sabe si la corona toca o penetra.", cerca_de_borde_mm2=round(borde, 2),
                      signo_debil_mm2=round(debil, 2))]
