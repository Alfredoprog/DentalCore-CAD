"""DEL ESCANEO AL MODELO QUE SE IMPRIME: base plana, hueco y drenaje.

UN ESCANEO NO ES UN MODELO. Es una cáscara ABIERTA: tiene la superficie de los dientes y la
encía y nada más. No tiene fondo, no se para, no encierra volumen y ningún laminador la puede
imprimir. Lo que la convierte en un modelo es cerrarla contra un plano.

Las opciones son las de siempre: modelo estanco imprimible, base, modelo hueco, alto mínimo de
base, pared mínima y alto total. Y LAS RESTRICCIONES ESTÁN ACOPLADAS, no son parámetros
independientes:

    alto total ≥ alto del escaneo
    alto mínimo de base ≥ un piso
    pared ≤ lo que hay para dar

SE EXTRUYE EL BORDE, NO LA SUPERFICIE. Lo que se extruye hacia abajo es el **borde
abierto** del escaneo, y un fondo plano lo cierra. La alternativa ingenua ―rellenar cada
columna desde el plano hasta la superficie más alta― **pierde todo lo que quede bajo un
voladizo**: las caras linguales y vestibulares de los dientes, que es justamente lo que un
técnico mira. Acá se hace lo primero.

EL HUECO NO ES UN AHORRO, ES UNA TRAMPA SI SE HACE MAL. Un modelo hueco y CERRADO atrapa la
resina adentro: sale de la impresora pesado, con líquido dentro que después se filtra y
deforma la pieza. Por eso el hueco viene con **drenajes**, y hay una comprobación de que la
cavidad quede conectada con el exterior. Un modelo hueco sin drenaje se ve idéntico a uno con
drenaje en cualquier vista de pantalla.

Con drenajes la malla **sigue siendo estanca**: un túnel que une la cavidad con afuera no abre
la superficie, sólo le sube el género. Se comprueba con `validar_malla`.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

#: Paso por defecto. **Mucho más grueso que el de una corona, y a propósito.** Un modelo de
#: arcada mide 80 mm y a 0,05 mm serían 1.600³ vóxeles: no entra en memoria y no haría falta.
#: Lo que se imprime de un modelo se lee a simple vista; lo que se cementa, no. La tolerancia
#: de una corona es 200 µm sobre el margen, la de un modelo de trabajo es el orden del vóxel
#: de la impresora, que ronda los 50–100 µm en XY y las capas 50.
PASO_MM = 0.15


@dataclass(frozen=True)
class Base:
    """Los parámetros del modelo, con sus restricciones acopladas.

    `verificar()` necesita el alto del escaneo porque **`altura_total_mm` no se puede juzgar
    sola**: es el mismo acople que los CAD de laboratorio exponen en sus mensajes de error. Un total menor que
    el escaneo no es un valor raro, es imposible.
    """
    altura_total_mm: float
    altura_minima_base_mm: float
    fuente: str
    hueco: bool = False
    espesor_pared_mm: float = 3.0
    #: Diámetro de cada drenaje. Sólo se usa si `hueco`.
    #:
    #: El NÚMERO no se declara: sale uno por cada bolsa de cavidad. La cavidad de una arcada
    #: se parte en varias componentes ―una por zona gruesa― y un número fijo dejaría sin
    #: salida a las que sobren. Un parámetro que se declara y no se usa es peor que no
    #: tenerlo: parece que uno controla algo que en realidad decide el código.
    drenaje_mm: float = 3.0

    def verificar(self, alto_escaneo_mm: float) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                "la base del modelo no declara de dónde salen sus medidas. La altura y el "
                "espesor de pared dependen de la impresora y del laboratorio; no se suponen.")
        if self.altura_total_mm < alto_escaneo_mm:
            raise ValueError(
                f"la altura total pedida ({self.altura_total_mm:.1f} mm) es menor que el "
                f"propio escaneo ({alto_escaneo_mm:.1f} mm). No es un valor raro: es "
                f"imposible, el modelo no puede ser más bajo que lo que representa.")
        base = self.altura_total_mm - alto_escaneo_mm
        if base < self.altura_minima_base_mm:
            raise ValueError(
                f"con una altura total de {self.altura_total_mm:.1f} mm sobre un escaneo de "
                f"{alto_escaneo_mm:.1f}, la base queda en {base:.1f} mm y el mínimo declarado "
                f"es {self.altura_minima_base_mm:.1f}. O se sube el total, o se baja el "
                f"mínimo — pero el mínimo existe por algo: una base más fina se pandea al "
                f"despegarla de la plataforma.")
        if not (0.5 <= self.altura_minima_base_mm <= 30.0):
            raise ValueError(f"altura mínima de base de {self.altura_minima_base_mm} mm: "
                             f"fuera de rango.")
        if self.hueco:
            if not (0.5 <= self.espesor_pared_mm <= 15.0):
                raise ValueError(f"espesor de pared de {self.espesor_pared_mm} mm: fuera de "
                                 f"rango.")
            if self.espesor_pared_mm >= base:
                raise ValueError(
                    f"una pared de {self.espesor_pared_mm:.1f} mm no cabe en una base de "
                    f"{base:.1f}: el hueco no dejaría nada de fondo. Es el "
                    f"«Enter the thickness, less than or equal to…» de ellos.")
            if not (1.0 <= self.drenaje_mm <= 10.0):
                raise ValueError(
                    "un modelo hueco necesita drenajes de diámetro razonable. "
                    "Sin drenaje la resina queda adentro: el modelo sale pesado, después se "
                    "filtra y deforma la pieza, y en pantalla se ve idéntico a uno bueno.")


#: hasta dónde se busca la pared alrededor de un alojamiento: más lejos que esto, la pared sobra
PARED_ANALOGO_BUSCA_MM = 8.0


@dataclass
class Analogo:
    """El alojamiento del ANÁLOGO DE IMPLANTE en el modelo impreso: donde el implante está en la boca (la plataforma y el
    eje del scanbody alineado), un agujero para el análogo digital del fabricante.

    El análogo y su alojamiento los define el fabricante del análogo (diámetro, profundidad, holgura para la resina) y
    se declaran con su fuente: sin ella no se agujerea. `canal_tornillo_mm` > 0 abre un canal desde el fondo del
    alojamiento hasta la base, por donde entra el tornillo que lo fija (0 = sin canal). La traba antirrotacional del
    análogo no se dibuja todavía: necesita la forma del fabricante (deuda)."""
    plataforma: tuple
    eje: tuple                     #: hacia la prótesis (el del scanbody)
    diametro_mm: float
    profundidad_mm: float
    holgura_mm: float
    fuente: str
    canal_tornillo_mm: float = 0.0

    def verificar(self) -> None:
        f = str(self.fuente).strip().lower()
        if not f or "supuest" in f:
            raise ValueError("el alojamiento del análogo va con su fuente (el fabricante del análogo): sin ella no se "
                             "agujerea el modelo.")
        if not (1.0 <= self.diametro_mm <= 8.0):
            raise ValueError(f"diámetro del análogo de {self.diametro_mm} mm: fuera de rango (1 a 8 mm).")
        if not (2.0 <= self.profundidad_mm <= 25.0):
            raise ValueError(f"profundidad del alojamiento de {self.profundidad_mm} mm: fuera de rango (2 a 25 mm).")
        if not (0.0 <= self.holgura_mm <= 0.5):
            raise ValueError(f"holgura de {self.holgura_mm} mm: fuera de rango (0 a 0,5 mm).")
        if self.canal_tornillo_mm and not (0.5 <= self.canal_tornillo_mm <= self.diametro_mm):
            raise ValueError(f"canal del tornillo de {self.canal_tornillo_mm} mm: entre 0,5 mm y el diámetro del análogo.")


@dataclass
class MascaraEncia:
    """LA MÁSCARA DE ENCÍA: alrededor de cada implante, la encía del modelo sale como pieza aparte (se imprime en material
    blando y se saca para ver el perfil de emergencia y el asiento del pilar sobre el análogo).

    Es lo que el modelo tiene dentro de `radio_mm` del eje del implante y por encima de `profundidad_mm` bajo la
    plataforma (sin el alojamiento del análogo). El modelo queda con ese bolsillo agrandado `holgura_mm` para que la
    máscara entre y salga. Radio, profundidad y holgura los declara el técnico con su fuente (el material blando y la
    impresora): sin ella no se corta."""
    radio_mm: float
    profundidad_mm: float
    holgura_mm: float
    fuente: str

    def verificar(self) -> None:
        f = str(self.fuente).strip().lower()
        if not f or "supuest" in f:
            raise ValueError("la máscara de encía va con su fuente (material e impresora): sin ella no se corta.")
        if not (2.0 <= self.radio_mm <= 10.0):
            raise ValueError(f"radio de la máscara de {self.radio_mm} mm: fuera de rango (2 a 10 mm).")
        if not (0.5 <= self.profundidad_mm <= 8.0):
            raise ValueError(f"profundidad de la máscara de {self.profundidad_mm} mm: fuera de rango (0,5 a 8 mm).")
        if not (0.0 <= self.holgura_mm <= 0.5):
            raise ValueError(f"holgura de la máscara de {self.holgura_mm} mm: fuera de rango (0 a 0,5 mm).")


def _borde(vertices: np.ndarray, caras: np.ndarray) -> np.ndarray:
    """Las aristas del BORDE abierto: las que pertenecen a una sola cara.

    Es lo que se extruye. Una malla cerrada no tiene ninguna, y eso también hay que decirlo:
    si el escaneo ya viene cerrado, no es un escaneo.
    """
    F = np.asarray(caras)
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    _, inv, cuenta = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    return e[cuenta[inv] == 1]


def _ejes(lo, dims, paso):
    """Los tres ejes de coordenadas de la grilla, por separado.

    **No se construye el arreglo de posiciones (nx,ny,nz,3).** Un modelo de arcada a 0,15 mm
    son ~57 millones de vóxeles y ese arreglo pesa 1,4 GB en float64 — para algo que se puede
    difundir eje por eje. Todo lo que hace falta acá (la altura, la distancia a un eje
    vertical) sale de los tres vectores.
    """
    return [lo[k] + np.arange(dims[k]) * paso + paso / 2.0 for k in range(3)]


def _altura(ejes, u):
    """P·u sobre toda la grilla, en float32."""
    gx, gy, gz = ejes
    return (gx[:, None, None] * np.float32(u[0])
            + gy[None, :, None] * np.float32(u[1])
            + gz[None, None, :] * np.float32(u[2])).astype(np.float32)


def construir(vertices: np.ndarray, caras: np.ndarray, base: Base,
              direccion_arriba: np.ndarray, paso_mm: float = PASO_MM,
              agregados: dict | None = None, quitados: dict | None = None,
              analogos: list | None = None, mascara: "MascaraEncia | None" = None) -> dict:
    """El escaneo cerrado contra un plano: un sólido que se puede imprimir.

    `direccion_arriba` es obligatoria y no se deduce. El plano de la base es perpendicular a
    ella, y con el signo cambiado el modelo se construye hacia el lado equivocado — sale un
    sólido perfectamente válido, del que no se puede sacar nada.

    `agregados`: {nombre: (V, F)} de piezas CERRADAS que se unen al modelo (las del encerado,
    para imprimir la llave del mock-up). Cada una se rasteriza en la misma grilla, se rellena
    sola y se suma antes del ahuecado (las paredes del hueco se miden contra la forma final).
    Una pieza que no encierra volumen se niega: unida, dejaría una cáscara abierta pegada.

    `quitados`: {nombre: (V, F)} piezas CERRADAS que se restan (el scanbody alineado: en el escaneo sale de la encía y
    en el modelo va el análogo). `analogos`: lista de `Analogo`, el alojamiento de cada uno, restado después.
    `mascara`: con análogos, la encía alrededor de cada uno sale como pieza aparte (`MascaraEncia`); vuelve en
    `"mascara"` (un `Solido`) y el modelo queda con el bolsillo.
    """
    from scipy import ndimage

    from solido_corona import BORDE_VOX, Solido, rasterizar

    V = np.asarray(vertices, float)
    F = np.asarray(caras)
    u = np.asarray(direccion_arriba, float)
    if u.shape != (3,) or np.linalg.norm(u) < 1e-9:
        raise ValueError("`direccion_arriba` tiene que ser un vector de 3 no nulo.")
    u = u / np.linalg.norm(u)

    aristas = _borde(V, F)
    if len(aristas) == 0:
        raise ValueError(
            "la malla no tiene borde abierto: ya es un sólido cerrado. Esto convierte un "
            "ESCANEO en modelo; sobre algo ya cerrado no hay nada que cerrar, y extruirle un "
            "borde que no tiene daría cualquier cosa.")

    # UN SOLO LAZO DE BORDE, Y ESTO NO ES UNA FORMALIDAD.
    #
    # Medido el 30/08/2026 sobre un LowerJawScan real de figshare: **3.821 aristas de borde**
    # repartidas en decenas de lazos. Un escaneo intraoral viene lleno de agujeros ―zonas que
    # el escáner no alcanzó― y extruir el contorno de CADA UNO hasta el plano de la base
    # fabrica una cortina por agujero. El resultado salió con 9 y 54 aristas no-manifold y un
    # volumen que ni siquiera convergía al afinar la grilla (4,2 cm3 a 0,3 mm contra 2,8 a
    # 0,2): no era un modelo, era ruido.
    #
    # Tapar los agujeros es un paso previo y YA ESTÁ HECHO: `reparar_malla.tapar_agujeros`, que
    # a propósito **deja el lazo más grande sin tocar** porque ése es el aro exterior. No se
    # llama solo desde acá: reparar por las nuestras una malla que llega rota es la forma de
    # que nadie se entere de que llegó rota.
    from reparar_malla import _lazos_de_borde
    lazos = _lazos_de_borde(F, len(V))
    if len(lazos) > 1:
        tam = sorted((len(x) for x in lazos), reverse=True)
        raise ValueError(
            f"el escaneo tiene {len(lazos)} lazos de borde ({len(aristas)} aristas): el aro "
            f"exterior más {len(lazos)-1} agujeros. Los lazos más grandes miden {tam[:5]} "
            f"vértices. Extruir cada uno hasta la base fabrica una cortina por agujero, y el "
            f"modelo sale no-manifold. Taparlos primero con "
            f"`reparar_malla.tapar_agujeros(malla)`, que deja el aro exterior intacto a "
            f"propósito.")
    borde_ok = set(lazos[0])
    aristas = np.array([e for e in aristas if e[0] in borde_ok and e[1] in borde_ok])

    h = V @ u
    alto_escaneo = float(h.max() - h.min())
    base.verificar(alto_escaneo)
    paso = float(paso_mm)

    # El plano de la base, medido DESDE ARRIBA: así la altura total es la del modelo entero y
    # no depende de dónde estuviera el escaneo en el espacio.
    h_base = float(h.max()) - base.altura_total_mm

    # LA CORTINA: cada arista del borde se extruye hasta el plano. Se arman los dos triángulos
    # del cuadrilátero y se rasterizan como cualquier otra cara.
    # La cortina baja UN POCO MÁS ABAJO del plano final. Ver el piso, más abajo: se necesita
    # que el piso postizo caiga DENTRO del tramo que la cortina cubre, o el relleno se escapa
    # por el costado entre el final de la cortina y el piso.
    h_cortina = h_base - 3.0 * float(paso_mm)
    #
    # Y SE SUBDIVIDE EN FILAS. Un solo cuadrilátero desde el aro hasta el plano son 20 o 30 mm
    # de alto por 0,2 de ancho: una astilla que el rasterizador no puede muestrear (ver la
    # comprobación en `solido_corona.rasterizar`). Con filas de dos vóxeles de alto los
    # triángulos quedan parejos y el problema desaparece.
    A, B = V[aristas[:, 0]], V[aristas[:, 1]]
    caida = float(max((A @ u).max(), (B @ u).max()) - h_cortina)
    filas = max(1, int(np.ceil(caida / (2.0 * paso))))
    t = np.linspace(0.0, 1.0, filas + 1)

    # Punto de cada arista a la altura de cada fila: interpolación lineal entre el aro y el
    # plano, hecha sobre la componente paralela a `u` para que las filas sean horizontales.
    def bajar(P, frac):
        return P + u * ((h_cortina - (P @ u)) * frac)[:, None]

    caps_v, caps_f, base_idx = [], [], 0
    m = len(A)
    for k in range(filas):
        v = np.concatenate([bajar(A, t[k]), bajar(B, t[k]),
                            bajar(A, t[k + 1]), bajar(B, t[k + 1])])
        i = np.arange(m) + base_idx
        caps_f.append(np.concatenate([np.column_stack([i, i + m, i + 2 * m]),
                                      np.column_stack([i + m, i + 3 * m, i + 2 * m])]))
        caps_v.append(v)
        base_idx += 4 * m
    Vc = np.concatenate(caps_v)
    Fc = np.concatenate(caps_f)

    agregados = agregados or {}
    quitados = quitados or {}
    analogos = analogos or []
    for an in analogos:
        an.verificar()
    todo = np.concatenate([V, Vc] + [np.asarray(x[0], float) for x in agregados.values()]
                          + [np.asarray(x[0], float) for x in quitados.values()])
    lo = todo.min(0) - BORDE_VOX * paso
    hi = todo.max(0) + BORDE_VOX * paso
    dims = tuple(int(x) for x in np.ceil((hi - lo) / paso).astype(int) + 1)
    if float(np.prod(dims)) > 120e6:
        raise ValueError(
            f"la grilla saldría de {dims} = {np.prod(dims)/1e6:.0f} millones de vóxeles, y "
            f"la transformada de distancia del ahuecado pide float64 sobre eso. Subir "
            f"`paso_mm`: un modelo no se lee con la resolución de una corona.")

    g = np.zeros(dims, bool)
    rasterizar(V, F, lo, paso, salida=g)
    rasterizar(Vc, Fc, lo, paso, salida=g)

    ejes = _ejes(lo, dims, paso)
    altura = _altura(ejes, u)

    # EL FONDO. La cortina cierra los costados pero abajo queda abierto, así que el relleno se
    # escaparía. Se pone un PISO POSTIZO que cruza la grilla entera, un par de vóxeles por
    # debajo del plano final: con eso la copa queda cerrada, se rellena, y después se corta al
    # plano — que es lo que deja la base perfectamente plana.
    #
    # El primer intento tapaba sólo la capa del plano y le corría `binary_fill_holes`. No
    # funciona y vale anotarlo: sobre una losa de dos vóxeles no hay ningún hueco 3D
    # encerrado, el interior se comunica por arriba y por abajo, y la función no rellena nada.
    # `binary_fill_holes` es tridimensional; una silueta es un problema 2D.
    piso = np.abs(altura - np.float32(h_base - 2.0 * paso)) <= np.float32(paso * 0.75)
    cascara = g.copy()
    g |= piso

    relleno = ndimage.binary_fill_holes(g)
    if relleno.sum() <= cascara.sum() * 1.05:
        raise ValueError(
            "el relleno no cerró: la cáscara del escaneo más la cortina tiene una fuga y el "
            "interior se conectó con el exterior. Suele ser un agujero del escaneo más grande "
            "que el paso de la grilla. NO se devuelve una cáscara hueca disfrazada de modelo.")

    # Y se corta al plano pedido, que descarta el piso postizo y el sobrante de la cortina.
    lleno = relleno & (altura >= np.float32(h_base))
    if not lleno.any():
        raise ValueError("el corte al plano de la base dejó el modelo vacío.")

    sumado = {}
    for k, (Va, Fa) in agregados.items():
        ga = np.zeros(dims, bool)
        rasterizar(np.asarray(Va, float), np.asarray(Fa), lo, paso, salida=ga)
        llena = ndimage.binary_fill_holes(ga)
        if llena.sum() <= ga.sum() * 1.05:
            raise ValueError(f"la pieza {k} no encierra volumen (el relleno no cerró): unida al modelo dejaría una "
                             f"cáscara abierta. Tiene que ser estanca.")
        nuevo = llena & ~lleno & (altura >= np.float32(h_base))
        sumado[str(k)] = round(float(nuevo.sum()) * paso ** 3, 2)
        lleno |= llena & (altura >= np.float32(h_base))

    restado = {}
    abierto = np.zeros(dims, bool)      # lo que se sacó a propósito: no es «afuera» para medir la pared del análogo
    for k, (Vq, Fq) in quitados.items():
        gq = np.zeros(dims, bool)
        rasterizar(np.asarray(Vq, float), np.asarray(Fq), lo, paso, salida=gq)
        llena = ndimage.binary_fill_holes(gq)
        if llena.sum() <= gq.sum() * 1.05:
            raise ValueError(f"la pieza {k} no encierra volumen: no se puede restar del modelo. Tiene que ser estanca.")
        # crecida un vóxel: la superficie escaneada de la pieza cae hasta un vóxel afuera de la pieza rellena (12/12:
        # sin esto, del scanbody quedaban 70 astillas sueltas pegadas al modelo, de hasta 9,6 mm)
        # (con los 26 vecinos: con los 6 de las caras quedaba un vóxel suelto en la esquina del borde de arriba)
        llena = ndimage.binary_dilation(llena, structure=np.ones((3, 3, 3), bool))
        restado[str(k)] = round(float((llena & lleno).sum()) * paso ** 3, 2)
        lleno &= ~llena
        abierto |= llena

    # LOS ANÁLOGOS: por cada uno, el cilindro del alojamiento a lo largo de su eje, de la plataforma hacia abajo, más el
    # canal del tornillo hasta la base. Se mide sobre la grilla lo que quedó: el diámetro y la profundidad del agujero,
    # y la pared más fina alrededor (si el implante está cerca del borde del modelo, el alojamiento se rompe)
    medidos_an = []
    if mascara is not None:
        if not analogos:
            raise ValueError("la máscara de encía va alrededor de los análogos: sin análogos no hay dónde cortarla.")
        mascara.verificar()
    zona_masc = np.zeros(dims, bool) if mascara is not None else None
    zona_hueco = np.zeros(dims, bool) if mascara is not None else None
    if analogos:
        X = [ejes[0][:, None, None].astype(np.float32), ejes[1][None, :, None].astype(np.float32),
             ejes[2][None, None, :].astype(np.float32)]
        for an in analogos:
            o, e = np.asarray(an.plataforma, float), np.asarray(an.eje, float)
            e = e / np.linalg.norm(e)
            sa = (X[0] - o[0]) * e[0] + (X[1] - o[1]) * e[1] + (X[2] - o[2]) * e[2]
            r2 = sum((X[i] - o[i] - sa * e[i]) ** 2 for i in range(3))
            radio = an.diametro_mm / 2 + an.holgura_mm
            aloj = (sa <= paso) & (sa >= -an.profundidad_mm) & (r2 <= radio ** 2)
            canal = np.zeros_like(aloj)
            if an.canal_tornillo_mm:
                canal = (sa < -an.profundidad_mm + paso) & (r2 <= (an.canal_tornillo_mm / 2) ** 2)
            if mascara is not None:
                # la encía alrededor: dentro del radio y por encima de la profundidad; el hueco, lo mismo agrandado
                zona_masc |= (r2 <= mascara.radio_mm ** 2) & (sa >= -mascara.profundidad_mm) & ~aloj
                rh = mascara.radio_mm + mascara.holgura_mm
                zona_hueco |= (r2 <= rh ** 2) & (sa >= -mascara.profundidad_mm - mascara.holgura_mm)
            antes = lleno.copy()
            lleno &= ~(aloj | canal)
            hecho = antes & aloj
            # la pared: del borde del alojamiento al exterior del modelo (lo que no es modelo ni el agujero), en una caja
            # alrededor del alojamiento (la transformada de distancia sobre el modelo entero son cientos de MB)
            pared = None
            if aloj.any():
                k = int(np.ceil(PARED_ANALOGO_BUSCA_MM / paso))
                ix = [np.nonzero(aloj.any(axis=tuple(j for j in range(3) if j != i)))[0] for i in range(3)]
                cj = tuple(slice(max(0, w.min() - k), min(dims[i], w.max() + k + 1)) for i, w in enumerate(ix))
                Lc, Ac, Cc, Sc = lleno[cj], aloj[cj], canal[cj], np.broadcast_to(sa, dims)[cj]
                Oc = abierto[cj]
                borde_aloj = ndimage.binary_dilation(Ac, iterations=1) & Lc & (Sc >= -an.profundidad_mm) & (Sc <= -paso)
                # (el aire por encima de la plataforma no cuenta: el alojamiento se abre ahí a propósito; tampoco el hueco
                # del scanbody, que crecido un vóxel baja hasta 0,15 mm de la plataforma: medida contra él, la «pared»
                # daba 0,15 en los tres análogos del video)
                exterior = ~Lc & ~Ac & ~Cc & ~Oc & (Sc < -paso)
                if borde_aloj.any() and exterior.any():
                    d_ext = ndimage.distance_transform_edt(~exterior, sampling=(paso,) * 3)
                    pared = float(d_ext[borde_aloj].min())
            # lo MEDIDO sobre lo que se sacó: la profundidad desde la plataforma, y el diámetro por el área de la sección
            # (volumen del tramo / su largo: el punto más lejano lo exagera en medio vóxel)
            prof_med = float(-sa[hecho].min() + paso / 2) if hecho.any() else None
            tramo = hecho & (sa <= -paso) & (sa >= -an.profundidad_mm + paso)
            largo = an.profundidad_mm - 2 * paso
            diam_med = float(2 * np.sqrt(tramo.sum() * paso ** 3 / largo / np.pi)) if tramo.any() and largo > 0 else None
            fondo_atraviesa = bool((canal & antes).any()) and bool((canal & (altura <= np.float32(h_base + paso))).any())
            medidos_an.append({"diametro_pedido_mm": round(2 * radio, 3), "profundidad_pedida_mm": an.profundidad_mm,
                               "diametro_mm": None if diam_med is None else round(diam_med, 3),
                               "profundidad_mm": None if prof_med is None else round(prof_med, 3),
                               "vol_quitado_mm3": round(float(hecho.sum()) * paso ** 3, 2),
                               "lleno_antes_pct": round(100 * float(hecho.sum()) / max(1, int(aloj.sum())), 1),
                               "pared_min_mm": None if pared is None else round(pared, 2),
                               "canal_hasta_la_base": fondo_atraviesa if an.canal_tornillo_mm else None,
                               "fuente": an.fuente})

    masc_solido, masc_info = None, None
    if mascara is not None:
        # la máscara es el modelo dentro de la zona (encía, y lo que haya: si un diente cae adentro, sale con él y se
        # dice); el modelo pierde la zona agrandada por la holgura, menos lo que la holgura comería del alojamiento
        mz = lleno & zona_masc
        lab, n = ndimage.label(mz)
        lleno &= ~zona_hueco
        masc_solido = Solido(grilla=mz, origen=lo, paso=paso)
        masc_info = {"volumen_mm3": round(float(mz.sum()) * paso ** 3, 2), "piezas": int(n),
                     "radio_mm": mascara.radio_mm, "profundidad_mm": mascara.profundidad_mm,
                     "holgura_mm": mascara.holgura_mm, "fuente": mascara.fuente,
                     "alto_mm": round(float((altura[mz].max() - altura[mz].min())) + paso, 2) if mz.any() else 0.0}

    macizo = lleno.copy()
    info = {"quitados_mm3": restado, "analogos": medidos_an, "mascara": masc_info,"alto_escaneo_mm": alto_escaneo, "altura_total_mm": base.altura_total_mm,
            "altura_base_mm": base.altura_total_mm - alto_escaneo,
            "paso_mm": paso, "dims": list(dims),
            "volumen_macizo_mm3": float(macizo.sum()) * paso ** 3,
            "aristas_de_borde_extruidas": int(len(aristas)),
            "hueco": bool(base.hueco), "fuente": base.fuente,
            "agregados_mm3": sumado,
            "altura_final_mm": round(float(altura[lleno].max() - h_base) + paso / 2, 3)}

    if base.hueco:
        lleno, hi_info = _ahuecar(lleno, ejes, altura, h_base, u, base, paso)
        info.update(hi_info)
        info["volumen_hueco_mm3"] = float(lleno.sum()) * paso ** 3
        info["ahorro_pct"] = round(
            100 * (1 - info["volumen_hueco_mm3"] / info["volumen_macizo_mm3"]), 1)

    return {"solido": Solido(grilla=lleno, origen=lo, paso=paso, procedencia=info), "mascara": masc_solido,
            "macizo": Solido(grilla=macizo, origen=lo, paso=paso),
            "info": info}


def _ahuecar(lleno, ejes, altura, h_base, u, base: Base, paso):
    """Vacía el interior dejando la pared, y conecta cada bolsa con el exterior.

    EL DRENAJE VA POR EL FONDO y no por un costado: es la cara que nadie mira y la que queda
    contra la plataforma de la impresora, así que los agujeros no marcan nada que el técnico
    use.

    UN DRENAJE POR BOLSA, no uno por modelo. La cavidad de una arcada se parte en varias
    componentes ―una por cada zona gruesa― y con un solo agujero las demás quedan llenas de
    resina. Eso no se ve: el modelo pesa de más y meses después la pieza está deformada.
    """
    from scipy import ndimage

    d = ndimage.distance_transform_edt(lleno, sampling=(paso,) * 3)
    cavidad = lleno & (d > base.espesor_pared_mm)
    del d
    if not cavidad.any():
        raise ValueError(
            f"con una pared de {base.espesor_pared_mm} mm no queda cavidad: el modelo no da "
            f"para dos paredes. Ahuecarlo no ahorra nada y sólo agrega riesgo.")

    # EL DIÁMETRO DECLARADO TIENE QUE CABER EN LA GRILLA.
    #
    # Y acá el modo de fallar es distinto del de `ahuecar_corona`, donde un espaciador chico
    # daba CERO. Medido el 30/08/2026: con un drenaje de 0,02 mm sobre una grilla de 0,1, el
    # canal igual perfora, porque el eje pasa por centros de vóxel y siempre marca al menos
    # una columna. O sea que el agujero sale de UN VÓXEL en vez de lo pedido: la validación de
    # resina atrapada pasa, y el número declarado no es el que se fabricó.
    #
    # No es peligroso ―el agujero sale más grande, no más chico― pero sigue siendo un
    # parámetro que dice una cosa y hace otra, que es lo que este proyecto no deja pasar.
    if base.drenaje_mm < paso * 1.5:
        raise ValueError(
            f"un drenaje de {base.drenaje_mm*1000:.0f} µm no se puede representar en una "
            f"grilla de {paso*1000:.0f} µm: el canal saldría de un vóxel de ancho "
            f"({paso*1000:.0f} µm) sin importar lo que se haya pedido. Bajar el paso o "
            f"declarar un drenaje de al menos {paso*1.5:.2f} mm.")

    etiquetas, ncav = ndimage.label(cavidad)
    centros = ndimage.center_of_mass(cavidad, etiquetas, range(1, ncav + 1))
    gx, gy, gz = ejes
    r = base.drenaje_mm / 2.0
    canales = np.zeros_like(lleno)

    for c in centros:
        cx, cy, cz = (gx[int(round(c[0]))], gy[int(round(c[1]))], gz[int(round(c[2]))])
        centro = np.array([cx, cy, cz])
        # Distancia al eje vertical que pasa por el centro de la bolsa. Con `rel` el vector al
        # centro y `u` unitario:   d_perp² = |rel|² − (rel·u)²
        r2 = ((gx - cx) ** 2)[:, None, None] + ((gy - cy) ** 2)[None, :, None] \
            + ((gz - cz) ** 2)[None, None, :]
        par = altura - np.float32(centro @ u)
        canales |= (r2 - par.astype(np.float64) ** 2 <= r ** 2) & (par <= 0)
        del r2, par

    hueco = lleno & ~cavidad & ~canales

    # ¿DE VERDAD DRENA? La comprobación que importa, y no es cosmética: se mira si el aire de
    # la cavidad quedó conectado con el aire de afuera. Un modelo hueco sin salida se ve
    # idéntico en pantalla y sale de la impresora con resina adentro.
    aire = ~hueco
    et_aire, _ = ndimage.label(aire)
    fuera = et_aire[0, 0, 0]
    encerrado = int((aire & (et_aire != fuera)).sum())
    if encerrado:
        raise ValueError(
            f"quedaron {encerrado} vóxeles de cavidad SIN salida al exterior "
            f"({encerrado * paso**3:.1f} mm³): ese hueco atrapa resina. Subir el diámetro de "
            f"drenaje o el número de drenajes.")

    return hueco, {"bolsas_de_cavidad": int(ncav), "drenajes_perforados": int(len(centros)),
                   "drenaje_mm": base.drenaje_mm,
                   "espesor_pared_mm": base.espesor_pared_mm}
