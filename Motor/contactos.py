"""CONTACTOS: ¿la corona toca donde tiene que tocar, y no toca donde no?

DOS COSAS DISTINTAS, Y LAS DOS DEVUELVEN LA PIEZA SI ESTÁN MAL.

  · OCLUSALES — contra el antagonista. Si sobran, el paciente muerde primero ahí y duele; si
    faltan, la pieza no trabaja y las vecinas se sobrecargan.
  · INTERPROXIMALES — contra las vecinas. Si el punto de contacto falta, se impacta comida y
    a los meses hay caries interproximal; si sobra, no entra o desplaza la vecina.

EL CRITERIO, QUE NO ES NUESTRO. La literatura de CAD dental mide **distancia con signo** por
vértice y colorea en tres bandas:

    d < 0            solapamiento   → rojo
    0 ≤ d ≤ 0,45 mm  contacto       → verde
    d > 0,45 mm      sin contacto

Es una consulta al vecino más cercano sobre un BVH: no es un problema abierto, es geometría
resuelta. **Lo que no está resuelto por la consulta es el SIGNO.**

LOS ESCANEOS NUNCA SON ESTANCOS. El antagonista y las vecinas salen de un intraoral: una
cáscara abierta, cortada en la encía o en la base. `signed_distance` de trimesh decide el
signo con «¿está adentro del sólido?», y sin sólido no hay adentro: en el banco de 96 casos
la oclusión corría en 0. Para la malla estanca se sigue usando eso, igual que antes.

Para la abierta, el signo sale del **número de giro generalizado** (Jacobson, Kavan y
Sorkine-Hornung 2013, «Robust Inside-Outside Segmentation using Generalized Winding
Numbers», ACM TOG 32(4)): la suma de los ángulos sólidos de los triángulos vistos desde el
punto, dividida por 4π. Cruzar la superficie lo hace saltar en 1, esté cerrada o no.

  · SE CALCULA SOBRE UN PARCHE: las caras a menos de `PARCHE_MM` de la corona. No es sólo
    velocidad, es el UMBRAL. Sobre el escaneo entero el valor de cada lado depende de cuánto
    envuelva el escaneo (una arcada abierta en la base da ≈ −0,5 afuera y ≈ +0,5 adentro, no
    0 y 1), así que el 0,5 de Jacobson no corta en ningún lado fijo: en un plano abierto
    clasifica TODO como afuera (la prueba lo muestra). Sobre un parche que rodea al pie de la
    distancia, el salto queda centrado en 0: un disco de radio R visto a altura h da
    ±½·(1 − h/√(h²+R²)), que no cambia de signo a ninguna distancia. **Umbral 0, con una
    zona muerta de ±`GIRO_DEBIL`**: adentro sólo si w > 0,1; entre −0,1 y 0,1 no se decide.
  · Y DE PASO DICE CUÁNTO CREERLE. El parche más chico posible ―el de un punto solo― es un
    disco de radio √(R² − h²), que da |w| = ½·(1 − h/R): con R = 3,5 mm vale 0,44 en el borde
    de la banda de contacto (0,45 mm) y recién baja de `GIRO_DEBIL` (0,1) a 2,8 mm. Más
    cerca, un |w| así quiere decir otra cosa ―el pie cae en el borde del escaneo, un pliegue,
    el costado de una vecina visto de canto―: se informa del lado de afuera y se avisa con el
    área, en vez de inventarle un signo.
  · LO CERCANO SE SUMA EXACTO Y LO LEJANO POR DIPOLOS, que es la versión rápida de Barill,
    Dickson, Schmidt, Levin y Jacobson 2018 («Fast Winding Numbers for Soups and Clouds»,
    ACM TOG 37(4)) en un solo nivel: las caras se agrupan en celdas y una celda lejana
    (distancia > `BETA`·su radio) aporta como un dipolo Σ a·n. Exacto, 6 k puntos contra 13 k
    caras son ~6 s; así, 0,3 s, con 0,012 de error máximo en w (medido en 001_16).

Por qué no «distancia sin signo + lado por la normal del triángulo más cercano», la otra
opción del plan: da lo mismo en el interior de una superficie limpia, pero decide con UN
triángulo. En una arista o un vértice convexo la normal de la cara elegida puede apuntar
para el otro lado (hace falta la pseudonormal de Bærentzen y Aanæs 2005), y un triángulo
invertido o una astilla del escaneo justo en el pie dan vuelta el signo entero del punto. El
número de giro integra todo el parche y no tiene ese modo de falla. Al borde de un escaneo
plano los dos dicen lo mismo (el lado del plano prolongado) y ninguno es confiable: por eso
el aviso.

CERCA DE UN BORDE ABIERTO EL SIGNO NO SE SABE. Si el pie de la distancia cae a menos de
`BORDE_MM` del borde del escaneo, el punto está «más allá» de donde termina la superficie:
no se sabe si la anatomía de enfrente seguía por arriba o por abajo. No se rellena para
poder seguir (sería inventarla): se mide igual y se avisa con el área afectada.

ANTERIORES Y POSTERIORES NO LLEVAN EL MISMO UMBRAL, y eso sí es criterio clínico. Un molar
soporta contacto en máxima intercuspidación; un incisivo en oclusión céntrica idealmente
tiene contacto ligero o nulo, porque la guía anterior actúa en los movimientos, no en
céntrica. Por eso el umbral va por separado para anteriores y posteriores, y los VALORES
salen de la literatura o del laboratorio, con su fuente.

LO QUE NO SE INVENTA. Igual que el espesor y el espaciador en `ahuecar_corona.py`, los
umbrales llevan **procedencia obligatoria**. Un umbral de oclusión inventado produce una
corona que se ve perfecta y que el paciente no puede morder.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from distancia import mas_cercano

#: Hasta dónde se considera que dos superficies están «en contacto». De la literatura de CAD
#: dental, donde es la banda que se pinta verde.
CONTACTO_MM = 0.45

#: Radio del parche de la otra malla sobre el que se calcula el número de giro. Es criterio
#: geométrico nuestro, no clínico: tiene que ser bastante más que la banda de contacto, porque
#: el |número de giro| cae como ½·(1 − h/R) con la altura h (ver el encabezado).
PARCHE_MM = 3.5
#: Hasta dónde la distancia es exacta (punto–triángulo). Más allá se informa una cota de
#: arriba que la sobrestima a lo sumo en MUESTRA_MM: ahí no hay contacto posible, y una
#: penetración de más de esto se informa MÁS profunda, nunca menos.
#: Es lo que cuesta el tiempo: la consulta exacta de los puntos lejanos era el 80 %.
ALCANCE_MM = 1.5
#: Las caras con aristas más largas que esto se muestrean para acotar la distancia (ver
#: `distancia_con_signo_abierta`): es lo más que se sobrestima un punto más allá del alcance.
MUESTRA_MM = 0.5
#: Lado de las celdas que agrupan caras para la parte lejana (dipolos) del número de giro.
CELDA_MM = 0.5
#: Una celda se suma por dipolo si el punto está a más de BETA veces su radio (Barill 2018).
BETA = 2.0
#: Por debajo de esto el número de giro no decide con confianza (ver el encabezado).
GIRO_DEBIL = 0.1
#: Si el pie de la distancia cae a menos de esto de un borde abierto, el signo no se sabe.
BORDE_MM = 0.5


def es_anterior(fdi: int) -> bool:
    """Incisivos y caninos: posición 1 a 3 del cuadrante. Molares y premolares, 4 a 8."""
    return 1 <= int(fdi) % 10 <= 3


@dataclass(frozen=True)
class UmbralesOclusion:
    """Cuánto solapamiento se admite, por sector, y de dónde salió el número.

    `fuente` no es documentación: `evaluar()` se niega si está vacía o dice que es supuesta.
    """
    anterior_mm: float
    posterior_mm: float
    fuente: str

    def para(self, fdi: int) -> float:
        return self.anterior_mm if es_anterior(fdi) else self.posterior_mm

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                "los umbrales de oclusión no declaran de dónde salen. Un umbral inventado "
                "produce una corona que se ve perfecta y que el paciente no puede morder. "
                "Se le piden al profesional o salen de un protocolo escrito, no se suponen.")
        for n, v in (("anterior", self.anterior_mm), ("posterior", self.posterior_mm)):
            if not (0.0 <= v < 1.0):
                raise ValueError(f"umbral {n} de {v} mm: fuera de todo rango de oclusión.")


@dataclass(frozen=True)
class UmbralesInterproximal:
    """Cuánto contacto se exige con cada vecina y cuánta penetración se admite, y de dónde salió.

    Antes eran 0,5 mm² y 0,05 mm fijos en el código y sin fuente (26/10): la misma clase de número con pinta clínica
    que la regla del Motor prohíbe. Igual que `UmbralesOclusion`, sin `fuente` no se evalúa.
    """
    contacto_minimo_mm2: float
    penetracion_max_mm: float
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                "los umbrales interproximales no declaran de dónde salen. Un contacto mínimo inventado "
                "aprueba una corona que impacta comida, o rechaza una buena. Se le piden al profesional "
                "o salen de un protocolo escrito, no se suponen.")
        if not (0.0 < self.contacto_minimo_mm2 < 20.0):
            raise ValueError(f"contacto mínimo de {self.contacto_minimo_mm2} mm²: fuera de rango.")
        if not (0.0 <= self.penetracion_max_mm < 1.0):
            raise ValueError(f"penetración admitida de {self.penetracion_max_mm} mm: fuera de rango.")


@dataclass
class Contacto:
    """El mapa de contacto entre la corona y otra superficie."""
    distancias_mm: np.ndarray      #: con signo, por vértice de la corona
    contacto_mm2: float            #: área de la corona dentro de la banda de contacto
    solapamiento_mm2: float        #: área con distancia negativa
    penetracion_max_mm: float      #: cuánto se mete en el peor punto (0 si no se mete)
    n_islas: int                   #: cuántas zonas de contacto separadas
    metodo: str = "signed_distance (malla estanca)"   #: de dónde sale el signo
    cerca_de_borde_mm2: float = 0.0  #: a menos de ALCANCE_MM, con el pie junto a un borde abierto
    signo_debil_mm2: float = 0.0     #: a menos de ALCANCE_MM, con |número de giro| ≤ GIRO_DEBIL
    avisos: list = field(default_factory=list)

    @property
    def hay_contacto(self) -> bool:
        return self.contacto_mm2 > 0.0


def _areas_por_vertice(vertices, caras) -> np.ndarray:
    """Un tercio del área de cada cara, repartida a sus tres vértices.

    Hace falta para poder informar el contacto en mm² y no en «cantidad de vértices», que
    depende de lo fina que esté la malla y no significa nada clínicamente.
    """
    V = np.asarray(vertices, float)
    F = np.asarray(caras)
    a = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    w = np.zeros(len(V))
    for k in range(3):
        np.add.at(w, F[:, k], a / 3.0)
    return w


def _angulo_solido(p, a, b, c) -> np.ndarray:
    """Ángulo sólido CON SIGNO del triángulo (a, b, c) visto desde p, por par (Van Oosterom y
    Strackee 1983, «The solid angle of a plane triangle», IEEE Trans Biomed Eng 30(2)):

        tan(Ω/2) = a·(b×c) / (|a||b||c| + (a·b)|c| + (b·c)|a| + (c·a)|b|)

    con a, b, c relativos a p. Positivo si p ve la cara de ATRÁS (el lado al que no apunta la
    normal): adentro de una malla cerrada la suma da 4π.
    """
    a, b, c = a - p, b - p, c - p
    la, lb, lc = (np.sqrt(np.einsum('ij,ij->i', x, x)) for x in (a, b, c))
    det = np.einsum('ij,ij->i', a, np.cross(b, c))
    den = (la * lb * lc + np.einsum('ij,ij->i', a, b) * lc
           + np.einsum('ij,ij->i', b, c) * la + np.einsum('ij,ij->i', c, a) * lb)
    return 2.0 * np.arctan2(det, den)


def numero_de_giro(puntos, vertices, caras, celda_mm: float = CELDA_MM,
                   beta: float = BETA, exacto: bool = False) -> np.ndarray:
    """Número de giro generalizado de la malla (abierta o no) en cada punto: ΣΩ/4π.

    Con `exacto` suma todos los triángulos. Si no, en un nivel de Barill 2018: las caras se
    agrupan en celdas de `celda_mm`; las celdas a más de `beta`·radio del punto aportan como un
    dipolo (Σ a·n)·(c − p)/|c − p|³ y las cercanas, triángulo por triángulo.
    """
    P = np.asarray(puntos, float)
    T = np.asarray(vertices, float)[np.asarray(caras)]
    out = np.zeros(len(P))
    if not len(T) or not len(P):
        return out
    if exacto:
        m = max(1, 2_000_000 // len(T))
        for i in range(0, len(P), m):
            q = P[i:i + m]
            ii = np.repeat(np.arange(len(q)), len(T))
            om = _angulo_solido(q[ii], *(np.tile(T[:, k], (len(q), 1)) for k in range(3)))
            out[i:i + m] = np.bincount(ii, om, minlength=len(q))
        return out / (4 * np.pi)

    return _giro_por_celdas(P, T, *_caras_para_giro(T, celda_mm), beta)


def _caras_para_giro(T: np.ndarray, celda_mm: float = CELDA_MM) -> tuple:
    """Lo que el número de giro rápido necesita de cada cara, que no depende del punto: normal × área, área,
    centroide y la CLAVE de su celda (entero que ordena igual que (celda x, y, z, clase de tamaño)). Con clave entera
    y no `unique` por filas: es lo que una distancia persistente (`DistanciaAbierta`) guarda y recorta por llamada."""
    an = 0.5 * np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])      # normal × área
    area = np.linalg.norm(an, axis=1)
    g = T.mean(1)
    # La celda va también por TAMAÑO de cara (potencias de 2 de `celda_mm`): un triángulo de
    # 12 mm (la tira de costura del banco) le da su radio a la celda y obliga a sumar exacto, para
    # todo punto a 24 mm, a cada cara chica que comparta celda con él.
    largo = np.linalg.norm(T - T[:, [1, 2, 0]], axis=2).max(1)
    clase = np.maximum(0, np.ceil(np.log2(np.maximum(largo, 1e-12) / celda_mm))).astype(np.int64)
    k = np.c_[np.floor(g / (celda_mm * 2.0 ** clase[:, None])).astype(np.int64), clase]
    if not len(k):
        return an, area, g, np.zeros(0, np.int64)
    k -= k.min(0)
    n = k.max(0) + 1
    return an, area, g, ((k[:, 0] * n[1] + k[:, 1]) * n[2] + k[:, 2]) * n[3] + k[:, 3]


def _giro_por_celdas(P, T, an, area, g, clave, beta: float = BETA) -> np.ndarray:
    """El número de giro en un nivel de Barill 2018 para las caras `T` (con lo de `_caras_para_giro`)."""
    out = np.zeros(len(P))
    if not len(T) or not len(P):
        return out
    _, celda = np.unique(clave, return_inverse=True)
    celda = celda.ravel()
    nc = int(celda.max()) + 1
    orden = np.argsort(celda, kind='stable')
    cuantas = np.bincount(celda, minlength=nc)
    inicio = np.cumsum(cuantas) - cuantas
    dip = np.stack([np.bincount(celda, an[:, k], nc) for k in range(3)], 1)
    peso = np.bincount(celda, area, nc)
    cen = np.stack([np.bincount(celda, area * g[:, k], nc) for k in range(3)], 1)
    sin_area = peso <= 0
    cen[~sin_area] /= peso[~sin_area, None]
    if sin_area.any():
        cen[sin_area] = np.stack([np.bincount(celda, g[:, k], nc) for k in range(3)], 1)[sin_area] \
            / cuantas[sin_area, None]
    radio = np.zeros(nc)
    for k in range(3):
        np.maximum.at(radio, celda, np.linalg.norm(T[:, k] - cen[celda], axis=1))

    # De a pocos puntos: los pares cercanos crecen con puntos × caras cercanas, y una celda con
    # triángulos largos (la costura del banco) es «cercana» para todos.
    m = max(1, min(256, 3_000_000 // nc))
    for i in range(0, len(P), m):
        q = P[i:i + m]
        dif = cen[None] - q[:, None]                                  # (m, nc, 3)
        dist = np.linalg.norm(dif, axis=2)
        lejos = dist > beta * radio[None]
        dd = np.where(lejos, dist, 1.0)
        om = np.where(lejos, np.einsum('mcj,cj->mc', dif, dip) / dd ** 3, 0.0).sum(1)
        pi, pc = np.nonzero(~lejos)
        n = cuantas[pc]
        idx = (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + np.repeat(inicio[pc], n))
        fi = orden[idx]
        qi = np.repeat(pi, n)
        for j in range(0, len(fi), 2_000_000):
            s = slice(j, j + 2_000_000)
            om += np.bincount(qi[s], _angulo_solido(q[qi[s]], T[fi[s], 0], T[fi[s], 1], T[fi[s], 2]),
                              minlength=len(q))
        out[i:i + m] = om
    return out / (4 * np.pi)


def _bordes_abiertos(V, F) -> np.ndarray:
    """Las aristas que tienen UNA sola cara, como pares de puntos (n, 2, 3).

    Si la malla viene suelta ―un STL sin fusionar trae cada triángulo con sus propios
    vértices: tres por cara en vez de ~media― los vértices se unifican por posición antes de
    contar; si no, todo sería borde.
    """
    if len(V) >= 1.5 * len(F):
        _, uid = np.unique(np.round(V, 6), axis=0, return_inverse=True)
        Fu = uid.ravel()[F]
    else:
        Fu = F
    orig = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.sort(np.vstack([Fu[:, [0, 1]], Fu[:, [1, 2]], Fu[:, [2, 0]]]), axis=1).astype(np.int64)
    _, inv, cuenta = np.unique(e[:, 0] * (int(e.max()) + 1) + e[:, 1], return_inverse=True,
                               return_counts=True)
    return V[orig[cuenta[inv] == 1]]


def distancia_con_signo_abierta(puntos, otra_v, otra_f, radio_mm: float = PARCHE_MM) -> dict:
    """Distancia de cada punto a una superficie ABIERTA, con el signo del número de giro.

    Negativo = del lado de adentro de la otra superficie (el lado opuesto a sus normales).
    Devuelve `d` (mm), `giro` (número de giro del parche), `borde_mm` (del pie de la
    distancia al borde abierto más cercano; inf si no hay), `exacta` (si la distancia es
    exacta o la cota del vértice más cercano: más allá de `ALCANCE_MM`) y `caras_parche`.
    Para muchas consultas contra la misma superficie, `DistanciaAbierta`: da lo mismo.
    """
    return DistanciaAbierta(otra_v, otra_f, radio_mm)(puntos)


class DistanciaAbierta:
    """`distancia_con_signo_abierta` contra UNA superficie, para muchas consultas: lo que no depende de los puntos se
    arma una vez.

    POR QUÉ. El ajuste (`ajustar_contactos`) la llama ~55 veces por caso contra el mismo obstáculo, y cada llamada
    rehacía el árbol de las muestras, las aristas de borde de la superficie entera, la partición de las caras largas,
    el R-tree del parche y la clave de celda de cada cara: ~95 % de los 13 s del ajuste (26/10).

    QUÉ SE GUARDA Y POR QUÉ DA LO MISMO. Se guarda lo que es de la superficie: el árbol de vértices + muestras de las
    caras largas, los bordes abiertos, la clave de celda de cada cara. Lo que es de la CONSULTA se rehace igual que
    antes: el parche (caras a menos de `radio_mm` de algún punto) y, con él, el número de giro, que se calcula sobre
    ESE parche (es su umbral: ver el encabezado) y no sobre uno más grande. La consulta exacta (punto–triángulo) va
    contra un parche CACHEADO que se agranda cuando una consulta lo pide: un superconjunto da la misma distancia,
    porque todo punto que se consulta exacto (a menos de `ALCANCE_MM` + una muestra) tiene su pie en una cara a menos
    de 2 mm, que está en el parche de esa llamada. Verificado en `pruebas/contactos.py` contra el camino de antes.
    """

    def __init__(self, otra_v, otra_f, radio_mm: float = PARCHE_MM):
        from scipy.spatial import cKDTree

        self.radio = float(radio_mm)
        # Sólo los vértices que usa alguna cara. Pasar la arcada entera con las caras de UNA vecina
        # es lo natural, y sin esto el vértice más cercano podía ser uno del muñón, que no está.
        usados, Fl = np.unique(np.asarray(otra_f), return_inverse=True)
        self.V = V = np.asarray(otra_v, float)[usados]
        self.F = F = Fl.reshape(-1, 3)
        # Una cara está a menos de R de un punto sólo si algún vértice suyo está a menos de R + su
        # arista más larga. Con «algún vértice a menos de R» a secas, los triángulos largos (la tira
        # de costura del banco, de 2–3 mm) quedaban afuera del parche estando pegados a la corona.
        self.T = T = V[F]
        self.arista = arista = np.linalg.norm(T - T[:, [1, 2, 0]], axis=2).max(1) if len(F) else np.zeros(0)
        # Cota de arriba de la distancia, barata: al vértice más cercano, con las caras largas
        # muestreadas cada MUESTRA_MM. Sobrestima a lo sumo en MUESTRA_MM (o en la arista, si es
        # más corta); con la arista más larga como margen, una tira de 3 mm hacía exacto a todo
        # punto a 4,5 mm y la consulta exacta se iba a 7 s y 2,4 GB.
        larga = arista > MUESTRA_MM
        pts = [V]
        for n in np.unique(np.ceil(arista[larga] / MUESTRA_MM).astype(int)):
            i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
            b = np.c_[i.ravel(), j.ravel()][(i + j).ravel() <= n] / n
            Tn = T[larga][np.ceil(arista[larga] / MUESTRA_MM).astype(int) == n]
            pts.append((Tn[:, None, 0] * (1 - b.sum(1))[None, :, None] + Tn[:, None, 1] * b[None, :, 0, None]
                        + Tn[:, None, 2] * b[None, :, 1, None]).reshape(-1, 3))
        self.arbol_muestras = cKDTree(np.vstack(pts))
        self.giro_caras = _caras_para_giro(T) if len(F) else None
        self._bordes = None
        self._parche_caras = np.zeros(len(F), bool)
        self._parche = None

    def _bordes_y_puntos(self):
        """Los bordes abiertos (pares de puntos) y, por posición, a qué vértices tocan; una vez."""
        if self._bordes is None:
            b = _bordes_abiertos(self.V, self.F)
            # «toca el parche» se decidía por POSICIÓN (vértice del parche a < 1e-9): un STL suelto trae el mismo
            # punto con varios índices. Acá, la posición de cada extremo como índice de posición única.
            _, pos = np.unique(np.r_[self.V, b.reshape(-1, 3)], axis=0, return_inverse=True)
            pos = pos.ravel()
            self._bordes = (b, pos[:len(self.V)], pos[len(self.V):].reshape(-1, 2))
        return self._bordes

    def _parche_exacto(self, caras: np.ndarray):
        """La malla para la consulta punto–triángulo: el parche cacheado, agrandado si estas caras no están."""
        import trimesh

        if self._parche is None or not self._parche_caras[caras].all():
            self._parche_caras[caras] = True
            Fp = self.F[self._parche_caras]
            usados, Fl = np.unique(Fp, return_inverse=True)
            Vq, Fq = self.V[usados], Fl.reshape(-1, 3)
            if self.arista[self._parche_caras].max() > MUESTRA_MM:
                # Para la consulta exacta, las caras largas partidas (es la misma superficie): cada una
                # de 12 mm era candidata de todos los puntos y la consulta llegaba a 2,4 GB.
                Vq, Fq = trimesh.remesh.subdivide_to_size(Vq, Fq, max_edge=MUESTRA_MM, max_iter=12)
            self._parche = trimesh.Trimesh(Vq, Fq, process=False)
        return self._parche

    def __call__(self, puntos) -> dict:
        import trimesh
        from scipy.spatial import cKDTree

        P = np.asarray(puntos, float)
        V, F, arista = self.V, self.F, self.arista
        out = {'d': self.arbol_muestras.query(P)[0], 'giro': np.zeros(len(P)), 'borde_mm': np.full(len(P), np.inf),
               'exacta': np.zeros(len(P), bool), 'caras_parche': 0}
        if not len(F) or not len(P):
            return out
        dv, _ = cKDTree(P).query(V, distance_upper_bound=self.radio + arista.max())
        caras = np.nonzero(dv[F].min(1) <= self.radio + arista)[0]
        out['caras_parche'] = int(len(caras))
        if not len(caras):
            return out                     # nada a menos de radio_mm: todo afuera y lejos
        d_vert = out['d'].copy()
        # Exacta para todo punto que PUEDA estar a menos del alcance.
        cerca = d_vert <= ALCANCE_MM + min(MUESTRA_MM, float(arista.max()))
        if cerca.any():
            parche = self._parche_exacto(caras)
            # De a 1000 puntos: trimesh arma la lista de candidatos de todos a la vez, y contra la
            # arcada entera (el muñón a 1,5 mm de cada punto de la corona) eran 2,5 GB.
            Q = P[cerca]
            pie, du = np.empty_like(Q), np.empty(len(Q))
            for i in range(0, len(Q), 1000):
                pie[i:i + 1000], du[i:i + 1000], _ = mas_cercano(parche, Q[i:i + 1000])
            out['d'][cerca] = du
            out['exacta'][cerca] = True
            bordes, pos_v, pos_b = self._bordes_y_puntos()
            if len(bordes):
                # Sólo los bordes que tocan el parche de ESTA consulta; densificados a 0,05 mm (la
                # resolución del aviso, no de la distancia).
                en_parche = np.zeros(int(max(pos_v.max(), pos_b.max())) + 1, bool)
                en_parche[pos_v[np.unique(F[caras])]] = True
                b = bordes[en_parche[pos_b].any(1)]
                if len(b):
                    n = np.maximum(1, np.ceil(np.linalg.norm(b[:, 1] - b[:, 0], axis=1) / 0.05)).astype(int)
                    t = np.concatenate([np.arange(k + 1) / k for k in n])
                    a0 = np.repeat(b[:, 0], n + 1, axis=0)
                    a1 = np.repeat(b[:, 1], n + 1, axis=0)
                    out['borde_mm'][cerca] = cKDTree(a0 + t[:, None] * (a1 - a0)).query(pie)[0]
        an, area, g, clave = self.giro_caras
        w = out['giro'] = _giro_por_celdas(P, self.T[caras], an[caras], area[caras], g[caras], clave[caras])
        # Adentro sólo si el número de giro lo dice con claridad (w > GIRO_DEBIL); entre −0,1 y
        # +0,1 el signo no está decidido y el punto se informa del lado de afuera, CON aviso
        # (`medir`). Sobre un parche sano eso no pasa a menos de 2,8 mm (|w| ≥ ½(1 − h/R)); en el
        # banco pasaba al pie de un borde abierto y visto de costado desde 4–5 mm, donde el lado de
        # una vecina curva muestra caras de frente y de espalda que se cancelan (|w| ≈ 0,01). Con
        # umbral 0 pelado eso eran «penetraciones» de 1,5 y de 5 mm en dientes que estaban ahí.
        out['d'] = np.where(w > GIRO_DEBIL, -out['d'], out['d'])
        return out


def medir(corona_v, corona_f, otra_v, otra_f, banda_mm: float = CONTACTO_MM,
          distancia: DistanciaAbierta | None = None) -> Contacto:
    """Distancia con signo de cada vértice de la corona a la otra superficie.

    Si la otra malla es estanca, el signo lo da `signed_distance` de trimesh (positivo adentro
    del otro sólido, así que se invierte). Si es abierta ―un escaneo―, el número de giro de un
    parche local (`distancia_con_signo_abierta`). En los dos, **negativo significa
    solapamiento**, que es la convención de la literatura y la que se pinta en rojo.
    `distancia`: la de la otra malla ya armada (abierta), para medir varias coronas contra ella; entonces
    `otra_v`/`otra_f` no se usan.
    """
    import trimesh
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    V = np.asarray(corona_v, float)
    F = np.asarray(corona_f)
    otra = None if distancia is not None else trimesh.Trimesh(np.asarray(otra_v, float), np.asarray(otra_f),
                                                               process=False)
    w = _areas_por_vertice(V, F)
    avisos: list[str] = []
    if otra is not None and otra.is_watertight:
        from distancia import con_signo
        dentro = con_signo(otra, V)                             # >0 adentro de `otra`
        d = -np.asarray(dentro, float)                          # <0 = solapamiento
        metodo = "signed_distance (malla estanca)"
        borde = debil = np.zeros(len(V), bool)
    else:
        r = (distancia or DistanciaAbierta(otra.vertices, otra.faces))(V)
        d = r['d']
        metodo = (f"número de giro generalizado sobre un parche de {PARCHE_MM} mm "
                  f"({r['caras_parche']} caras; Jacobson 2013, Barill 2018) — malla abierta")
        # Cerca de un borde o con número de giro débil, el signo no se sabe: importa todo punto
        # al que un signo cambiado volvería contacto o penetración, o sea hasta el alcance.
        importa = np.abs(d) <= ALCANCE_MM
        borde = importa & (r['borde_mm'] < BORDE_MM)
        debil = importa & (np.abs(r['giro']) <= GIRO_DEBIL)
        if borde.any():
            avisos.append(
                f"{w[borde].sum():.2f} mm² a menos de {ALCANCE_MM} mm del otro escaneo tienen el "
                f"punto más cercano a menos de {BORDE_MM} mm de un borde abierto: ahí no se sabe si la "
                "superficie seguía por arriba o por abajo, así que el SIGNO (contacto o "
                "penetración) no es confiable. Hace falta un escaneo que cubra esa zona.")
        if debil.any():
            avisos.append(
                f"{w[debil].sum():.2f} mm² a menos de {ALCANCE_MM} mm del otro escaneo tienen número "
                f"de giro de módulo menor a {GIRO_DEBIL}: el escaneo se pliega o termina cerca, "
                "el signo no está decidido y se informaron del lado de afuera. Si ahí hubiera "
                "penetración, este número no la muestra.")

    en_contacto = (d >= 0) & (d <= banda_mm)
    solapa = d < 0

    # Cuántas zonas separadas. Un molar sano tiene varias; un solo punto gigante suele ser una
    # interferencia, no un contacto. Componentes conexas del subgrafo de vértices en contacto:
    # con la matriz densa de antes sólo se contaban hasta 2000 vértices y una corona real
    # informaba 0 islas.
    islas = 0
    if en_contacto.any():
        e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        e = e[en_contacto[e[:, 0]] & en_contacto[e[:, 1]]]
        A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(V), len(V)))
        _, lab = connected_components(A, directed=False)
        islas = int(len(np.unique(lab[en_contacto])))

    return Contacto(
        distancias_mm=d,
        contacto_mm2=float(w[en_contacto].sum()),
        solapamiento_mm2=float(w[solapa].sum()),
        # `.min()`, no `.max()`: las distancias de solapamiento son NEGATIVAS, así que la
        # penetración más profunda es la MÁS negativa. Con `.max()` se informaba la penetración
        # más superficial ―23 µm sobre un solapamiento real de 300― y una interferencia grave
        # pasaba por rasguño.
        penetracion_max_mm=float(-d[solapa].min()) if solapa.any() else 0.0,
        n_islas=islas,
        metodo=metodo,
        cerca_de_borde_mm2=float(w[borde].sum()),
        signo_debil_mm2=float(w[debil].sum()),
        avisos=avisos,
    )


def evaluar_oclusion(corona_v, corona_f, antagonista_v, antagonista_f, fdi: int,
                     umbrales: UmbralesOclusion, distancia: DistanciaAbierta | None = None) -> dict:
    """Veredicto oclusal para una pieza, con el umbral de SU sector (`distancia`: ver `medir`)."""
    umbrales.verificar()
    c = medir(corona_v, corona_f, antagonista_v, antagonista_f, distancia=distancia)
    tope = umbrales.para(fdi)
    return {
        "fdi": int(fdi), "sector": "anterior" if es_anterior(fdi) else "posterior",
        "umbral_mm": tope, "fuente": umbrales.fuente,
        "contacto_mm2": round(c.contacto_mm2, 2),
        "solapamiento_mm2": round(c.solapamiento_mm2, 2),
        "penetracion_max_mm": round(c.penetracion_max_mm, 3),
        "islas": c.n_islas,
        "metodo": c.metodo,
        "cerca_de_borde_mm2": round(c.cerca_de_borde_mm2, 2),
        "signo_debil_mm2": round(c.signo_debil_mm2, 2),
        "avisos": c.avisos,
        "aprueba": bool(c.penetracion_max_mm <= tope),
    }


def evaluar_interproximal(corona_v, corona_f, vecinas: dict, umbrales: UmbralesInterproximal) -> dict:
    """Veredicto interproximal: tiene que haber contacto con CADA vecina presente.

    `vecinas` es `{fdi: (vertices, caras)}`. Que FALTE un contacto es tan defecto como que
    sobre: sin punto de contacto se impacta comida y a los meses hay caries interproximal.
    Por eso acá se exige un área mínima, no sólo ausencia de penetración.
    """
    umbrales.verificar()
    out, aprueba = {}, True
    for fdi, (vv, ff) in vecinas.items():
        c = medir(corona_v, corona_f, vv, ff)
        ok = c.contacto_mm2 >= umbrales.contacto_minimo_mm2 and c.penetracion_max_mm <= umbrales.penetracion_max_mm
        aprueba &= ok
        out[int(fdi)] = {"contacto_mm2": round(c.contacto_mm2, 2),
                         "penetracion_max_mm": round(c.penetracion_max_mm, 3),
                         "metodo": c.metodo,
                         "cerca_de_borde_mm2": round(c.cerca_de_borde_mm2, 2),
                         "signo_debil_mm2": round(c.signo_debil_mm2, 2),
                         "avisos": c.avisos,
                         "aprueba": bool(ok)}
    if not vecinas:
        return {"vecinas": {}, "aprueba": True,
                "aviso": "sin vecinas declaradas: no se verificó el contacto interproximal"}
    return {"vecinas": out, "minimo_mm2": umbrales.contacto_minimo_mm2,
            "penetracion_admitida_mm": umbrales.penetracion_max_mm, "fuente": umbrales.fuente,
            "aprueba": bool(aprueba)}


def contacto_con_parche(corona_v, corona_f, triangulos, banda_mm: float = CONTACTO_MM) -> dict:
    """Cuánto de la corona queda a menos de la banda de contacto de un PARCHE inventado (un agujero grande del escaneo
    tapado para imprimir el modelo, `reparar_malla.tapar_agujeros(grandes=True)`).

    POR QUÉ. Los contactos de «Oclusión» se miden contra el escaneo, donde el agujero es agujero. El modelo impreso lleva
    ahí un parche plano que la boca no tiene: si la corona lo toca, en el articulador va a parecer alta (o tocar) sin
    estarlo. Distancia sin signo a los triángulos del parche: el parche es superficie inventada y su lado no importa.
    """
    import trimesh

    T = np.asarray(triangulos, float).reshape(-1, 3, 3)
    if not len(T):
        return {"contacto_mm2": 0.0, "vertices": 0, "distancia_min_mm": None}
    parche = trimesh.Trimesh(T.reshape(-1, 3), np.arange(len(T) * 3).reshape(-1, 3), process=False)
    V = np.asarray(corona_v, float)
    d = mas_cercano(parche, V)[1]
    w = _areas_por_vertice(V, np.asarray(corona_f))
    toca = d <= banda_mm
    return {"contacto_mm2": float(w[toca].sum()), "vertices": int(toca.sum()), "distancia_min_mm": float(d.min())}
