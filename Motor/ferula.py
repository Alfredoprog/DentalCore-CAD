"""LA FÉRULA: una placa sobre la arcada, que entra por el eje de inserción y se retiene en lo que se le deja.

El enfoque es el de los CAD de laboratorio (estudio de flujos de laboratorio), sin sus valores: se marca un borde, la base
(intradós) es el modelo con las retenciones bloqueadas según el eje, menos la retención que se le permite, más un
separador; la parte de arriba tiene un espesor oclusal y uno periférico (paredes); y el antagonista deja su impronta.
TODAS las cotas son del profesional, con `fuente`: sin ella no hay férula. Ninguna tiene valor por omisión.

Cómo se construye. En el marco del eje de inserción (Z = de los dientes hacia la férula):
  1. el escaneo, columna por columna: cada triángulo se rasteriza en las columnas que cubre, y bajando por la columna
     una cara que mira a +Z entra en el diente y una que mira a −Z sale (una retención). Es exacto por columna y anda
     sobre un escaneo abierto (no hace falta que encierre volumen).
  2. el bloqueo: todo lo que queda debajo del punto más alto de cada columna (lo que la férula no puede atravesar al
     entrar). La retención permitida `retencion_mm` es cuánto entra la férula en la retención, YA con el separador: el
     bloqueo se come en horizontal retención + separador, capa por capa, sin meterse en el diente.
  3. el separador: la base es la superficie a `separador_mm` del bloqueado (distancia euclídea).
  4. el espesor: la cara de afuera está a `espesor_periferico_mm` en horizontal y `espesor_oclusal_mm` en vertical de
     la base (una dilatación elipsoidal).
  5. el borde: se queda lo que está por encima del borde marcado (en cada columna, la altura del punto del borde más
     cercano en planta) y, en planta, adentro del borde más el separador y la pared.
  6. el antagonista: se corre por el eje hasta que la férula entra `impronta_mm` en él (se abre si el escaneo en
     oclusión no deja lugar, se cierra si sobra), y se resta. Sin montaje es un movimiento VERTICAL PURO; con `arco`
     (el montaje del articulador) gira sobre el eje de los cóndilos, como cierra la boca, hasta ese contacto o hasta la
     apertura incisal pedida. Se informa cuánto (`apertura_mm`, con signo; con arco, la de los incisivos).
La superficie sale de la isosuperficie de un campo con signo (marching cubes): a la resolución de la grilla (`paso_mm`),
que se informa. Se verifica contra un diente analítico con retención conocida (`pruebas/ferula.py`).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from distancia import mas_cercano


#: Hasta dónde, afuera del borde en planta, la férula sigue lo que no baja de su altura (el ecuador de un diente sobre un
#: borde más cervical). Cota de CONSTRUCCIÓN, no clínica: es para cortar lo que se escapa por una encía o un piso de boca
#: que sube por encima del borde (001, arcada inferior: llegaba al límite de la grilla).
ALCANCE_XY_MM = 3.0
#: El borde propuesto cierra las troneras con un disco de este radio. De CONSTRUCCIÓN: el borde se confirma a mano.
# con la sonrisa removible, los puntos del borde a menos de esto (en planta) del encerado bajan hasta su borde cervical:
# el contorno de la franja pasa por el ecuador del encerado en planta (lo más ancho), y su borde cervical queda más
# adentro: en la prueba analítica 1 mm (radio 4,8 contra 3,8), y con 1 mm de alcance el borde no llegaba. 1,5 mm toma
# toda la cara y es menos que medio diente: no agarra el centro del vecino sin encerar
ALCANCE_ENCERADO_MM = 1.5
# y a los costados del encerado vuelve a la profundidad declarada en rampa: 2 mm de altura por mm de borde (9 mm en
# 4,5 mm, menos que el ancho de un incisivo lateral). Es geometría del corte, no un valor clínico
PENDIENTE_BORDE_ENCERADO = 2.0
CIERRE_TRONERAS_MM = 2.0
#: Para el aplanado: una punta de cúspide es lo más alto en este radio (media cúspide de un premolar). De CONSTRUCCIÓN.
RADIO_CUSPIDE_MM = 1.5


@dataclass
class CotasFerula:
    separador_mm: float
    retencion_mm: float
    espesor_oclusal_mm: float
    espesor_periferico_mm: float
    impronta_mm: float
    espesor_minimo_mm: float
    fuente: str
    #: conicidad del bloqueo respecto del eje (0 = paredes paralelas al eje). Con ángulo, debajo de lo más ancho el
    #: bloqueo se abre `tan(ángulo)` por cada mm que baja: la férula entra y sale con menos fricción
    angulo_bloqueo_grados: float = 0.0
    #: alisado por CIERRE MORFOLÓGICO (pasar una bola de ese radio y rellenar donde no entra): sólo agrega. En la base
    #: actúa sobre el modelo bloqueado (la férula deja de entrar en troneras y surcos finos: cambia el asiento, no el
    #: espesor); arriba rellena surcos y valles de la cara oclusal (sólo engrosa). 0 = sin alisar
    suavizado_base_mm: float = 0.0
    suavizado_superior_mm: float = 0.0
    #: COMPENSACIÓN DE LA FRESA (férula fresada): el diámetro de la fresa que talla el intradós. 0 = impresa, sin
    #: compensar. Ver `compensar_fresa`
    fresa_mm: float = 0.0

    def verificar(self) -> None:
        if not self.fuente.strip():
            raise ValueError("Faltan la fuente de las cotas de la férula (separador, retención, espesores, impronta y el "
                             "mínimo del material). Sin fuente no hay férula.")
        for nombre, v, lo, hi in (("separador", self.separador_mm, 0.0, 1.0), ("retención", self.retencion_mm, 0.0, 1.0),
                                  ("espesor oclusal", self.espesor_oclusal_mm, 0.3, 6.0),
                                  ("espesor periférico", self.espesor_periferico_mm, 0.3, 6.0),
                                  ("impronta", self.impronta_mm, -1.0, 1.5),
                                  ("espesor mínimo del material", self.espesor_minimo_mm, 0.1, 6.0),
                                  ("ángulo de bloqueo (grados)", self.angulo_bloqueo_grados, 0.0, 30.0),
                                  ("alisado de la base", self.suavizado_base_mm, 0.0, 5.0),
                                  ("alisado de arriba", self.suavizado_superior_mm, 0.0, 10.0),
                                  ("diámetro de la fresa", self.fresa_mm, 0.0, 3.0)):
            if not np.isfinite(v) or not lo <= v <= hi:
                raise ValueError(f"{nombre} de {v}: fuera de rango ({lo} a {hi}).")
        if min(self.espesor_oclusal_mm, self.espesor_periferico_mm) < self.espesor_minimo_mm:
            raise ValueError(f"el espesor oclusal ({self.espesor_oclusal_mm} mm) y el periférico "
                             f"({self.espesor_periferico_mm} mm) tienen que ser al menos el mínimo del material "
                             f"({self.espesor_minimo_mm} mm).")


#: «Adaptar» la sonrisa contra el antagonista: el ancho del degradé alrededor de lo que baja. Es de la herramienta (cómo
#: se reparte la deformación), no una cota clínica.
ADAPTAR_DEGRADE_MM = 1.5


def marco(eje) -> np.ndarray:
    """Filas: x, y, z del marco de inserción (z = `eje`)."""
    z = np.asarray(eje, float)
    if z.shape != (3,) or np.linalg.norm(z) < 1e-9:
        raise ValueError("el eje de inserción tiene que ser un vector de 3 no nulo.")
    z = z / np.linalg.norm(z)
    x = np.cross(z, [1.0, 0, 0]) if abs(z[0]) < 0.9 else np.cross(z, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    return np.vstack([x, np.cross(z, x), z])


def columnas(V: np.ndarray, F: np.ndarray, x0: np.ndarray, paso: float, nx: int, ny: int):
    """Rasteriza los triángulos (ya en el marco) en las columnas de la grilla. Devuelve (ix, iy, z, sube) por cada
    cruce de la columna con un triángulo; `sube` = la cara mira a +Z."""
    T = V[F]
    n_z = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2]
    T, n_z = T[np.abs(n_z) > 1e-12], n_z[np.abs(n_z) > 1e-12]
    lo = np.floor((T[:, :, :2].min(1) - x0 - paso / 2) / paso).astype(int) + 1
    hi = np.floor((T[:, :, :2].max(1) - x0 - paso / 2) / paso).astype(int)
    # sólo los triángulos que caen en la grilla, y su caja recortada a ella: el resultado es el mismo (afuera de la
    # grilla no se guarda nada), pero un triángulo enorme ya no obliga a recorrer su caja entera
    en = (hi[:, 0] >= 0) & (hi[:, 1] >= 0) & (lo[:, 0] < nx) & (lo[:, 1] < ny)
    T, n_z, lo, hi = T[en], n_z[en], np.maximum(lo[en], 0), np.minimum(hi[en], [nx - 1, ny - 1])
    tam = np.maximum(hi - lo + 1, 0)
    salida = []
    for kx in range(int(tam[:, 0].max(initial=0)) + 1):
        for ky in range(int(tam[:, 1].max(initial=0)) + 1):
            s = (tam[:, 0] > kx) & (tam[:, 1] > ky)
            if not s.any():
                continue
            ix, iy = lo[s, 0] + kx, lo[s, 1] + ky
            px, py = x0[0] + (ix + 0.5) * paso, x0[1] + (iy + 0.5) * paso
            a, b, c = T[s, 0], T[s, 1], T[s, 2]
            # baricéntricas en planta
            d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
            l1 = ((b[:, 1] - c[:, 1]) * (px - c[:, 0]) + (c[:, 0] - b[:, 0]) * (py - c[:, 1])) / d
            l2 = ((c[:, 1] - a[:, 1]) * (px - c[:, 0]) + (a[:, 0] - c[:, 0]) * (py - c[:, 1])) / d
            l3 = 1 - l1 - l2
            dentro = (l1 >= 0) & (l2 >= 0) & (l3 >= 0) & (ix >= 0) & (iy >= 0) & (ix < nx) & (iy < ny)
            z = l1 * a[:, 2] + l2 * b[:, 2] + l3 * c[:, 2]
            salida.append((ix[dentro], iy[dentro], z[dentro], n_z[s][dentro] > 0))
    if not salida:
        return (np.zeros(0, int),) * 2 + (np.zeros(0), np.zeros(0, bool))
    return tuple(np.concatenate([x[k] for x in salida]) for k in range(4))


def ocupacion(ix, iy, z, sube, z0: float, paso: float, dims) -> np.ndarray:
    """El diente por columna: bajando, una cara que sube (mira a +Z) entra y una que baja sale. Un vóxel está lleno si
    el cruce más cercano por encima de su centro es de entrada."""
    nx, ny, nz = dims
    # el vóxel más alto cuyo centro queda debajo del cruce
    e = np.floor((z - z0) / paso - 0.5).astype(int)
    quedan = e >= 0
    ix, iy, e, sube, z = ix[quedan], iy[quedan], np.minimum(e[quedan], nz - 1), sube[quedan], z[quedan]
    orden = np.argsort(-z, kind="stable")      # bajando: con dos cruces en el mismo vóxel gana el de más abajo
    E = np.zeros(dims, np.int8)
    E[ix[orden], iy[orden], e[orden]] = np.where(sube[orden], 1, -1)
    kz = np.arange(nz, dtype=np.int32)[None, None, :]
    cerca = np.where(E != 0, kz, nz).astype(np.int32)
    cerca = np.minimum.accumulate(cerca[:, :, ::-1], axis=2)[:, :, ::-1]   # el índice del cruce más cercano por encima
    hay = cerca < nz
    val = np.take_along_axis(E, np.minimum(cerca, nz - 1).astype(np.int64), axis=2)
    return hay & (val > 0)


def cierre(M: np.ndarray, radio_mm: float, paso_mm: float) -> np.ndarray:
    """Cierre morfológico con una bola de `radio_mm` (dilatar y erosionar, por distancias). Se agranda la grilla en el
    radio antes: si no, la dilatación se corta en el borde de la grilla y la erosión come desde ahí."""
    from scipy import ndimage
    n = int(np.ceil(radio_mm / paso_mm)) + 1
    P = np.pad(M, n, constant_values=False)
    dil = ndimage.distance_transform_edt(~P, sampling=paso_mm) <= radio_mm
    cerrado = ndimage.distance_transform_edt(dil, sampling=paso_mm) > radio_mm
    return cerrado[n:-n, n:-n, n:-n]


def compensar_fresa(adentro_mm: np.ndarray, radio_mm: float, paso_mm: float) -> tuple[np.ndarray, int]:
    """LO QUE LA FRESA NO ALCANZA ADENTRO DEL INTRADÓS, Y EL ALIVIO QUE LO ARREGLA.

    El intradós se fresa con una fresa de punta esférica de radio `radio_mm` que se mueve por el HUECO (donde van los
    dientes, más el separador). `adentro_mm` es la distancia CON SIGNO al borde del hueco (positiva adentro): la de la
    férula, que es exacta por debajo del vóxel cerca del escaneo. La fresa llega a todo punto del hueco que esté dentro
    de una bola de ese radio metida entera en el hueco (la APERTURA morfológica). Lo que queda afuera —la punta de una
    cúspide, un borde incisal, una arista más viva que la fresa— queda con material y la férula no asienta.

    El arreglo es el que hace el fresado de verdad: para cada punto no alcanzado de la superficie del hueco, una bola
    del radio de la fresa que lo toca desde adentro (centrada un radio hacia el interior, por el gradiente de la
    distancia). La unión de esas bolas es el ALIVIO: lo que se le saca de más al intradós alrededor de la punta para que
    la fresa entre. Con una punta de radio ρ < r el hueco queda de radio 2r − ρ ahí (nunca más de un diámetro por fuera
    del intradós); donde el hueco es más ancho que la fresa, nada. Los centros se buscan con medio vóxel de tolerancia:
    sin ella, la escalera de la grilla sale como «aristas vivas» en toda la superficie.
    Devuelve (alivio, cuántos vóxeles del hueco no alcanzaba)."""
    from scipy import ndimage
    n = int(np.ceil(2 * radio_mm / paso_mm)) + 2
    # se agranda repitiendo el borde: el hueco sigue más allá de la grilla (el bloqueado baja hasta su piso); con vacío
    # alrededor, el piso de la grilla sería una arista viva que la fresa "no alcanza" y aliviaría de mentira
    A = np.pad(np.asarray(adentro_mm, float), n, mode="edge")
    H = A > 0
    centros_ok = A >= radio_mm - paso_mm / 2
    alcanza = ndimage.distance_transform_edt(~centros_ok, sampling=paso_mm) <= radio_mm if centros_ok.any() else np.zeros_like(H)
    falta = H & ~alcanza
    if not falta.any():
        return np.zeros(np.shape(adentro_mm), bool), 0
    g = np.stack(np.gradient(A, paso_mm))
    # las bolas salen de los puntos no alcanzados DE LA SUPERFICIE: una bola que toca la superficie desde adentro cubre
    # también lo de atrás (en un pin, el diámetro entero); desde un punto interior se iría más lejos
    idx = np.nonzero(falta & (A <= paso_mm))
    gv = g[(slice(None),) + idx].T
    gv /= np.maximum(np.linalg.norm(gv, axis=1, keepdims=True), 1e-9)
    corre = (radio_mm - A[idx])[:, None]        # el centro, a un radio de la superficie de verdad
    q = np.clip(np.rint(np.c_[idx] + gv * corre / paso_mm).astype(int), 0, np.array(H.shape) - 1)
    centros = np.zeros_like(H)
    centros[tuple(q.T)] = True
    alivio = (ndimage.distance_transform_edt(~centros, sampling=paso_mm) <= radio_mm) & ~H
    return alivio[n:-n, n:-n, n:-n], int(falta[n:-n, n:-n, n:-n].sum())


def disenar(V: np.ndarray, F: np.ndarray, eje, borde: np.ndarray, cotas: CotasFerula, antagonista=None,
            paso_mm: float = 0.2, aplanar: dict | None = None, rampa: dict | None = None, arco: dict | None = None,
            exterior: list | None = None, solo_en_planta: bool = False, contra_antagonista: str = "abrir") -> dict:
    """La férula sobre la arcada `V, F` (escaneo abierto), con el eje de inserción `eje` (de los dientes hacia la
    férula), el `borde` (puntos, ≥ 3, en orden) y las `cotas`. `antagonista`: (V, F) de la arcada de enfrente, en la
    posición del escaneo. `aplanar`: {"puntos": [p1, p2], "hacia": v} aplana la cara de arriba del lado de la recta p1-p2
    hacia donde apunta `v` (el posterior): la sube hasta un plano perpendicular al eje a la altura de su punto más alto
    (rellena, nunca adelgaza). `arco`: {"montaje" (de `articulador.montaje`), "en": «maxilar»|«mandibula»,
    "apertura_incisal_mm" (opcional)}: el antagonista se cierra GIRANDO sobre el eje de los cóndilos en vez de bajar
    recto —hasta que la férula entra `impronta_mm` en él, o hasta la apertura incisal pedida—. `exterior`: lista de
    sólidos cerrados (V, F) —las piezas del encerado— que pasan a ser la cara de afuera donde dejan más que el espesor:
    la SONRISA REMOVIBLE (cáscara estética que entra a presión). Se suman a la cáscara de espesor mínimo antes de los
    cortes (base, borde y huella), así que nunca la adelgazan ni entran al diente. `solo_en_planta`: el borde es un
    contorno en planta (el conector o la silla de un esquelético, dibujados sobre la mucosa) y no una línea de altura
    sobre los dientes: la cáscara queda adentro del polígono, sin el corte por la altura del borde ni lo que sobresale de
    él. `contra_antagonista` (sólo con `exterior`): qué pasa si la sonrisa choca con el antagonista en la mordida
    escaneada. «abrir»: la mordida se abre hasta que entre (y el antagonista marca su impronta). «cortar»: el encerado se
    corta contra el antagonista en la mordida escaneada, sin tocar la cáscara de espesor mínimo; la mordida sólo se abre si
    la cáscara mínima choca igual. «adaptar»: igual, pero en vez de aplanarla la anatomía del encerado baja entera, en
    degradé alrededor. Devuelve la malla, lo medido y los avisos."""
    from scipy import ndimage
    from scipy.spatial import cKDTree
    from skimage.measure import marching_cubes
    import trimesh

    cotas.verificar()
    if contra_antagonista not in ("abrir", "cortar", "adaptar"):
        raise ValueError("contra el antagonista, la sonrisa: «abrir» (abre la mordida), «cortar» (corta el encerado) o "
                         "«adaptar» (baja la anatomía del encerado, en degradé).")
    if not 0.05 <= paso_mm <= 0.5:
        raise ValueError(f"paso de grilla de {paso_mm} mm: fuera de rango (0,05 a 0,5).")
    B = np.asarray(borde, float)
    if len(B) < 3:
        raise ValueError("el borde de la férula necesita al menos tres puntos.")
    R = marco(eje)
    Vl, Bl = np.asarray(V, float) @ R.T, B @ R.T
    F = np.asarray(F, np.int64)
    # el borde como polilínea cerrada, cada 0,25 mm
    seg = np.roll(Bl, -1, 0) - Bl
    Bd = np.vstack([Bl[i] + seg[i] * t[:, None] for i in range(len(Bl))
                    for t in [np.linspace(0, 1, max(2, int(np.linalg.norm(seg[i, :2]) / 0.25) + 1), endpoint=False)]])
    margen_xy = cotas.espesor_periferico_mm + cotas.separador_mm + 3 * paso_mm
    lo_xy, hi_xy = Bd[:, :2].min(0) - margen_xy - 2.0, Bd[:, :2].max(0) + margen_xy + 2.0
    en_xy = np.all((Vl[:, :2] >= lo_xy) & (Vl[:, :2] <= hi_xy), axis=1)
    if not en_xy.any():
        raise ValueError("el borde no cae sobre la arcada.")
    z_lo = float(Bd[:, 2].min()) - cotas.espesor_periferico_mm - 1.0
    if solo_en_planta:                        # la mucosa adentro del contorno puede quedar más abajo que él
        z_lo = min(z_lo, float(Vl[en_xy, 2].min()) - cotas.espesor_periferico_mm - 1.0)
    z_hi = float(Vl[en_xy, 2].max()) + cotas.espesor_oclusal_mm + cotas.separador_mm + max(cotas.impronta_mm, 0) + 1.0
    ext_l = [(np.asarray(Ve, float) @ R.T, np.asarray(Fe, np.int64)) for Ve, Fe in (exterior or [])]
    if ext_l:                                 # un encerado que alarga el borde incisal sube por encima de los dientes
        z_hi = max(z_hi, max(float(v[:, 2].max()) for v, _ in ext_l) + 1.0)
    if rampa is not None:                     # lo que sube la rampa tiene que caber en la grilla
        _pr = np.asarray(rampa.get("puntos", [[0, 0, 0], [0, 0, 0]]), float).reshape(2, 3)
        z_hi += np.tan(np.radians(min(float(rampa.get("angulo_grados") or 0), 60.0))) * float(np.linalg.norm(_pr[1] - _pr[0]))
    x0 = np.array([lo_xy[0], lo_xy[1], z_lo])
    dims = tuple(int(np.ceil(v)) for v in (np.r_[hi_xy, z_hi] - x0) / paso_mm)
    if np.prod(dims) > 40e6:
        raise ValueError(f"la grilla sería de {np.prod(dims) / 1e6:.0f} millones de vóxeles a {paso_mm} mm: subir el paso.")
    gz_ = z_lo + (np.arange(dims[2]) + 0.5) * paso_mm
    ix, iy, zc, sube = columnas(Vl, F, x0[:2], paso_mm, dims[0], dims[1])
    if not len(zc):
        raise ValueError("la arcada no cruza ninguna columna de la grilla.")
    M = ocupacion(ix, iy, zc, sube, z_lo, paso_mm, dims)
    # 2. bloqueo: debajo del vóxel lleno más alto de cada columna
    hay = M.any(2)
    alto = np.where(hay, dims[2] - 1 - np.argmax(M[:, :, ::-1], axis=2), -1)
    kz = np.arange(dims[2])[None, None, :]
    Bq = kz <= alto[:, :, None]
    retentivo = Bq & ~M
    if cotas.angulo_bloqueo_grados > 0:
        # con conicidad: un vóxel queda bloqueado si hay diente más arriba a menos de tan(α)·(lo que sube) en planta.
        # g_k = min(distancia en planta al diente de la capa k, g_{k+1} − tan(α)·paso), de arriba hacia abajo; con
        # α = 0 es el bloqueo por columnas de arriba
        t = np.tan(np.radians(cotas.angulo_bloqueo_grados)) * paso_mm
        g = np.full(dims[:2], np.inf)
        for k in range(dims[2] - 1, -1, -1):
            capa = M[:, :, k]
            d = ndimage.distance_transform_edt(~capa, sampling=paso_mm) if capa.any() else np.full(dims[:2], np.inf)
            g = np.minimum(d, g - t)
            Bq[:, :, k] |= g <= paso_mm / 2
    # la retención permitida: el bloqueo se come `retencion_mm` en horizontal, capa por capa, sin entrar al diente
    if cotas.retencion_mm > 0:
        Br = np.empty_like(Bq)
        for k in range(dims[2]):
            capa = Bq[:, :, k]
            # se come retención + separador: después del separador, la férula entra `retencion_mm` en la retención
            Br[:, :, k] = (ndimage.distance_transform_edt(capa, sampling=paso_mm) > cotas.retencion_mm + cotas.separador_mm) | M[:, :, k] if capa.any() else M[:, :, k]
    else:
        Br = Bq
    if cotas.suavizado_base_mm > 0:
        # cierre del modelo bloqueado: dilatar y erosionar con la misma bola (por distancias); sólo agrega a Br
        Br = Br | cierre(Br, cotas.suavizado_base_mm, paso_mm)
    # 3 y 4: distancias CON SIGNO al bloqueado (afuera − adentro, entre centros de vóxel): su cero cae en la superficie
    # con precisión por debajo del vóxel (con la distancia de afuera sola, el separador de 0,1 a paso 0,2 desaparecía)
    def con_signo(lleno, muestreo):
        return ndimage.distance_transform_edt(~lleno, sampling=muestreo) - ndimage.distance_transform_edt(lleno, sampling=muestreo)
    d_b = con_signo(Br, paso_mm)
    # la altura EXACTA de cada columna (el cruce más alto): la distancia a la superficie no pasa de la vertical a ese
    # punto, que está en ella. Corrige el medio vóxel que pierde la distancia entre centros arriba de los dientes
    z_top = np.full(dims[:2], -np.inf)
    np.maximum.at(z_top, (ix, iy), zc)
    dz = gz_[None, None, :] - z_top[:, :, None]
    arriba = np.isfinite(dz) & (dz > 0)
    d_b = np.where(arriba, np.minimum(d_b, dz), np.where(np.isfinite(dz), np.maximum(d_b, dz), d_b))
    # y en una banda angosta afuera, la distancia EXACTA al escaneo donde el escaneo es la superficie bloqueada (si el
    # escaneo queda más lejos que el bloqueo, hay una retención bloqueada en el medio y manda el bloqueo)
    # sin fresa, sólo importa cerca del intradós (d_b = separador): más adentro el vóxel queda adentro con o sin la
    # corrección, y los campos que usan `separador − d_b` lejos de ahí no cambian de signo. Con un separador de 1 mm la
    # banda entera son decenas de miles de puntos (minutos); ésta, la tercera parte
    piso = 0.0 if cotas.fresa_mm > 0 else max(0.0, cotas.separador_mm - 1.5 * paso_mm)
    banda = (d_b > piso) & (d_b < cotas.separador_mm + 1.5 * paso_mm)
    if banda.any():
        idx = np.nonzero(banda)
        P = x0 + (np.c_[idx] + 0.5) * paso_mm
        # exacta hasta el borde de la banda (más allá no se usa): 4 veces más rápida que contra los triángulos de los 48
        # vértices más cercanos, que además podía dar de más (14/12, base de prótesis: 7,3 → 1,8 s, mismas distancias)
        d_m = mas_cercano((Vl, F), P, hasta=cotas.separador_mm + 2 * paso_mm)[1]
        usar = d_m < d_b[idx] + paso_mm / 2
        d_b[tuple(i[usar] for i in idx)] = d_m[usar]
    S = d_b <= cotas.separador_mm
    # elipsoidal: Z escalada por periférico/oclusal, así una distancia de `espesor_periferico_mm` es `espesor_oclusal_mm`
    # en vertical. La base es el bloqueado + separador: en vertical el separador queda escalado igual (error
    # separador·(1/k − 1): 0,03 mm con 0,1 de separador y k = 0,75)
    k_el = cotas.espesor_periferico_mm / cotas.espesor_oclusal_mm
    d_el = con_signo(Br, (paso_mm, paso_mm, paso_mm * k_el))
    d_el = np.where(arriba, np.minimum(d_el, k_el * dz), np.where(np.isfinite(dz), np.maximum(d_el, k_el * dz), d_el)) - cotas.separador_mm
    # 5. el borde: altura del punto del borde más cercano en planta
    gx = x0[0] + (np.arange(dims[0]) + 0.5) * paso_mm
    gy = x0[1] + (np.arange(dims[1]) + 0.5) * paso_mm
    GX, GY = np.meshgrid(gx, gy, indexing="ij")
    # cada 0,05 mm para la altura: cada columna toma la del punto más cercano, y entre dos puntos la frontera es radial,
    # paralela a las paredes entre dientes; con 0,25 mm un borde que baja rápido (el de la sonrisa removible, 9 mm en
    # pocos mm) dejaba escalones que cortaban esas paredes a lo largo (002: aletas de 0,10 mm entre el 11 y el 21)
    Bz = np.vstack([Bl[i] + seg[i] * t[:, None] for i in range(len(Bl))
                    for t in [np.linspace(0, 1, max(2, int(np.linalg.norm(seg[i, :2]) / 0.05) + 1), endpoint=False)]])
    z_b = Bz[cKDTree(Bz[:, :2]).query(np.c_[GX.ravel(), GY.ravel()])[1], 2].reshape(dims[:2])
    if solo_en_planta:                        # sin corte por la altura del borde: delimita el polígono
        z_b = np.full(dims[:2], z_lo - 1.0)
    gz = z_lo + (np.arange(dims[2]) + 0.5) * paso_mm
    # el campo con signo (negativo adentro): afuera de la base, adentro de la cara externa, arriba del borde
    # la cara externa sale de la distancia al bloqueado BINARIO, que pierde hasta medio vóxel contra la base: medido en
    # 001, 1,34 mm de pared con 1,5 declarados. En una banda angosta alrededor de la cara externa se pone la distancia
    # EXACTA (elipsoidal: euclídea con Z escalada por k) al INTRADÓS mismo, la superficie `d_b = separador` que después
    # saca marching cubes como base. Antes se medía contra el escaneo y, donde había un bloqueo, quedaba la binaria más
    # medio vóxel: en las troneras mandan los dos y quedaba el 0,3 % de la pared hasta 0,1 mm más fina (001: 1,39 con
    # 1,5). Contra el intradós no importa qué lo formó
    pared = cotas.espesor_periferico_mm
    banda = np.abs(d_el - pared) < 2 * paso_mm
    if banda.any():
        idx = np.nonzero(banda)
        esc = np.array([1.0, 1.0, k_el])
        P = (x0 + (np.c_[idx] + 0.5) * paso_mm) * esc
        vi = marching_cubes(np.pad(d_b, 1, constant_values=d_b.max()), level=cotas.separador_mm, spacing=(paso_mm,) * 3)[0]
        vi = vi - paso_mm + x0 + paso_mm / 2
        # y la base que va a quedar: después de marching cubes cada vértice de la base más cerca del escaneo que el
        # separador se empuja hasta él (abajo), unos 0,05 mm hacia afuera en 001. Sin contarlo la pared quedaba 1,45 con
        # 1,5: manda lo más cercano de los dos, el intradós o el escaneo más el separador
        # (al vértice más cercano y no al triángulo: con arista h el error es ≈ h²/8d, 3 µm con 0,2 mm a 1,5 mm; las
        # aristas del escaneo que pasan de 0,4 se parten antes y las de marching cubes no pasan de un vóxel en diagonal)
        h = np.linalg.norm(Vl[F[:, 0]] - Vl[F[:, 1]], axis=1)
        Vd = Vl if np.percentile(h, 99) <= 0.4 else trimesh.remesh.subdivide_to_size(Vl, F, 0.4)[0]
        d_el[idx] = np.minimum(cKDTree(vi * esc).query(P, workers=1)[0],
                               cKDTree(Vd * esc).query(P, workers=1)[0] - cotas.separador_mm)
    campo = np.maximum(d_el - pared, cotas.separador_mm - d_b)
    campo = np.maximum(campo, (z_b[:, :, None] - gz[None, None, :]).astype(campo.dtype))
    # y en planta, adentro del borde más la pared: sin esto la férula sigue por la encía (o el piso de boca) donde la
    # superficie queda por encima de la altura del borde, hasta el límite de la grilla (001, arcada inferior)
    from skimage.draw import polygon as poligono
    dentro = np.zeros(dims[:2], bool)
    rr, cc = poligono((Bd[:, 0] - x0[0]) / paso_mm - 0.5, (Bd[:, 1] - x0[1]) / paso_mm - 0.5, dims[:2])
    dentro[rr, cc] = True
    # lo que sobresale del borde en planta sin bajar de su altura (el ecuador de un diente por encima de un borde más
    # cervical) también es de la férula: las columnas más altas que el borde, conectadas con el interior, hasta
    # ALCANCE_XY_MM afuera (cota de construcción, no clínica: corta lo que se escapa por una encía que sube)
    lejos_poli = ndimage.distance_transform_edt(~dentro, sampling=paso_mm)
    altas = (z_top >= z_b) & (lejos_poli <= ALCANCE_XY_MM)
    et, _ = ndimage.label(altas | dentro)
    huella = dentro if solo_en_planta else np.isin(et, np.unique(et[dentro & (et > 0)]))
    afuera_xy = ndimage.distance_transform_edt(~huella, sampling=paso_mm) - (cotas.separador_mm + cotas.espesor_periferico_mm + paso_mm)
    campo = np.maximum(campo, afuera_xy[:, :, None].astype(campo.dtype))
    # 5a. EL ENCERADO POR FUERA (sonrisa removible): el sólido del encerado se suma a la cáscara de espesor mínimo,
    # recortado igual (afuera de la base, arriba del borde, en planta adentro de la huella más lo que el encerado se
    # sale de ella por vestibular). El campo del encerado es la distancia con signo binaria corregida, en una banda
    # angosta, por la EXACTA a su superficie: así la cara de afuera copia el encerado por debajo del vóxel
    d_w = None
    # la cáscara de espesor mínimo, antes del encerado: el corte contra el antagonista nunca baja de ella
    campo_min = campo.copy() if ext_l and contra_antagonista != "abrir" and antagonista is not None else None
    if ext_l:
        W = np.zeros(dims, bool)
        for Ve, Fe in ext_l:
            jx, jy, zw, sw = columnas(Ve, Fe, x0[:2], paso_mm, dims[0], dims[1])
            if len(zw):
                W |= ocupacion(jx, jy, zw, sw, z_lo, paso_mm, dims)
        if not (W & (gz[None, None, :] >= z_b[:, :, None])).any():
            raise ValueError("el encerado no cae sobre la arcada, arriba del borde: revisar que sea el de esta arcada.")
        d_w = con_signo(W, paso_mm)
        banda = np.abs(d_w) < 2 * paso_mm
        idx = np.nonzero(banda)
        sup_w = trimesh.util.concatenate([trimesh.Trimesh(v, f, process=False) for v, f in ext_l])
        # contra la misma superficie con los triángulos partidos a 2 mm: la encía de la prótesis son cápsulas convexas de
        # triángulos largos, que entran todos en la bola de cada punto (14/12: 117 000 puntos, 8,0 → 3,1 s, mismas
        # distancias a 1e-14). `sup_w` sigue entera abajo, donde se usan sus índices de triángulo
        fina = trimesh.remesh.subdivide_to_size(sup_w.vertices, sup_w.faces, max_edge=2.0)
        dd = mas_cercano(fina, x0 + (np.c_[idx] + 0.5) * paso_mm)[1]
        d_w[idx] = np.where(W[idx], -dd, dd)
        huella_w = huella | W.any(2)
        afuera_w = ndimage.distance_transform_edt(~huella_w, sampling=paso_mm) - (cotas.separador_mm + paso_mm)
        campo_w = np.maximum.reduce([d_w, cotas.separador_mm - d_b,
                                     np.broadcast_to(z_b[:, :, None] - gz[None, None, :], campo.shape),
                                     np.broadcast_to(afuera_w[:, :, None], campo.shape)])
        campo = np.minimum(campo, campo_w.astype(campo.dtype))
    if cotas.suavizado_superior_mm > 0:
        # cierre de la férula: rellena los valles de la cara de arriba donde no entra la bola. Es binario (medio vóxel
        # de error), así que se corre un vóxel hacia adentro: sólo cuenta lo que rellena más que eso. Y después se
        # vuelven a imponer la base, el borde y la huella: la bola también rellenaría el intradós sobre los surcos
        lleno = campo < 0
        cf = con_signo(cierre(lleno, cotas.suavizado_superior_mm, paso_mm) | lleno, paso_mm) + paso_mm
        campo = np.minimum(campo, cf.astype(campo.dtype))
        campo = np.maximum.reduce([campo, (cotas.separador_mm - d_b).astype(campo.dtype),
                                   np.broadcast_to(z_b[:, :, None] - gz[None, None, :], campo.shape).astype(campo.dtype),
                                   np.broadcast_to(afuera_xy[:, :, None], campo.shape).astype(campo.dtype)])
    # 5b. el aplanado del posterior: del lado de la recta hacia `hacia`, la cara de arriba sube hasta el plano de su
    # punto más alto. Sólo agrega: lo nuevo va por encima de la base y del borde, y en planta donde ya había férula
    plano_mm = None
    if aplanar is not None:
        Pa = np.asarray(aplanar["puntos"], float).reshape(2, 3) @ R.T
        hacia = (np.asarray(aplanar["hacia"], float) @ R.T)[:2]
        d_lin = Pa[1, :2] - Pa[0, :2]
        if np.linalg.norm(d_lin) < 1.0 or np.linalg.norm(hacia) < 1e-9:
            raise ValueError("el aplanado necesita dos puntos separados (al menos 1 mm) y hacia qué lado está el posterior.")
        nrm = np.array([-d_lin[1], d_lin[0]]) / np.linalg.norm(d_lin)
        nrm = nrm if nrm @ hacia > 0 else -nrm
        lado = (GX - Pa[0, 0]) * nrm[0] + (GY - Pa[0, 1]) * nrm[1]          # > 0: posterior, en mm
        lleno = campo < 0
        hay_f = lleno.any(2)
        # el techo de cada columna con el cruce por cero interpolado (como lo pone marching cubes), no el centro del vóxel
        kt = np.clip(dims[2] - 1 - np.argmax(lleno[:, :, ::-1], axis=2), 0, dims[2] - 2)
        c0 = np.take_along_axis(campo, kt[:, :, None], 2)[:, :, 0]
        c1 = np.take_along_axis(campo, kt[:, :, None] + 1, 2)[:, :, 0]
        techo_f = np.where(hay_f, gz[kt] + paso_mm * np.clip(-c0 / np.maximum(c1 - c0, 1e-9), 0, 1), -np.inf)
        # La mesa oclusal de cada lado, no todo lo que queda detrás de la recta. Por lado (cada pedazo del posterior):
        # las puntas de cúspide son los máximos locales de la cara de arriba (en RADIO_CUSPIDE_MM); el plano es el que
        # mejor pasa por ellas, subido hasta tocar la más alta (así sólo agrega); y se rellena sólo ADENTRO del polígono
        # de las puntas. Con un plano perpendicular al eje por lo más alto y todo el posterior, en 001 subía 8,4 mm (la
        # curva de Spee y las vertientes) y el antagonista abría 9,5 mm: un bloque, no una férula plana.
        # Con menos de tres puntas que no estén en línea (un diente solo) queda el plano perpendicular al eje por lo más
        # alto, sobre las columnas de los dientes.
        from scipy.spatial import Delaunay
        sobre = hay_f & (z_top > z_b)
        post = sobre & (lado > 0)
        if not post.any():
            raise ValueError("del lado posterior de la recta no hay férula: revisar los puntos del aplanado.")
        rc = max(1, int(round(RADIO_CUSPIDE_MM / paso_mm)))
        disco_c = np.hypot(*np.mgrid[-rc:rc + 1, -rc:rc + 1]) <= rc
        # las puntas se buscan en el DIENTE (el escaneo), no en la cara de arriba de la férula: 2 mm de espesor funden
        # las cúspides en una cresta y las puntas salían en fila (el plano quedaba mal definido, 26° en 001). Y sobre
        # TODAS las columnas de los dientes: en el borde de la recta un punto de la vertiente sería «lo más alto»
        t_sobre = np.where(sobre, z_top, -np.inf)
        puntas = post & (t_sobre >= ndimage.maximum_filter(t_sobre, footprint=disco_c)) & \
            (ndimage.binary_erosion(sobre, structure=disco_c) | ~ndimage.binary_erosion(np.ones_like(sobre), structure=disco_c))
        et, n_et = ndimage.label(post)
        meta = np.full(dims[:2], np.nan)
        lados, subio, plano_mm = [], 0.0, -np.inf
        for jj in range(1, n_et + 1):
            pedazo = et == jj
            if pedazo.sum() * paso_mm ** 2 < 4.0:          # migas de menos de 4 mm²: no son una mesa oclusal
                continue
            k_p = np.nonzero(puntas & pedazo)
            P = np.c_[GX[k_p], GY[k_p], techo_f[k_p]]
            region, coef = pedazo, np.array([0.0, 0.0, float(techo_f[pedazo].max())])
            if len(P) >= 3:
                try:
                    tri = Delaunay(P[:, :2])
                    dentro_p = tri.find_simplex(np.c_[GX.ravel(), GY.ravel()]).reshape(dims[:2]) >= 0
                    A = np.c_[P[:, :2], np.ones(len(P))]
                    coef = np.linalg.lstsq(A, P[:, 2], rcond=None)[0]
                    coef[2] += float((P[:, 2] - A @ coef).max())
                    region = pedazo & dentro_p
                except Exception:                            # puntas en línea: Qhull no arma el polígono
                    pass
            if not region.any():
                continue
            z_p = coef[0] * GX + coef[1] * GY + coef[2]
            meta[region] = z_p[region]
            sube_aca = float((z_p - techo_f)[region].max())
            subio = max(subio, sube_aca)
            plano_mm = max(plano_mm, float(z_p[region].max()))
            lados.append({"puntas": int(len(P)), "inclinacion_grados": float(np.degrees(np.arctan(np.hypot(coef[0], coef[1])))),
                          "subio_max_mm": sube_aca})
        if not lados:
            raise ValueError("del lado posterior no quedó una mesa oclusal que aplanar: revisar los puntos del aplanado.")
        region = np.isfinite(meta)
        # el borde de la mesa no es un escalón: el plano se extiende afuera y baja a 45° (1 mm por mm, de construcción)
        # hasta encontrar la cara de la férula; sólo sobre los dientes y del lado posterior
        d_out, (ii, jj) = ndimage.distance_transform_edt(~region, sampling=paso_mm, return_indices=True)
        tope = meta[ii, jj] - d_out
        en_planta = np.maximum(-lado, ndimage.distance_transform_edt(~sobre, sampling=paso_mm) - paso_mm / 2)
        relleno = np.maximum.reduce([gz[None, None, :] - tope[:, :, None], cotas.separador_mm - d_b,
                                     np.broadcast_to((z_b[:, :, None] - gz[None, None, :]), campo.shape),
                                     np.broadcast_to(en_planta[:, :, None], campo.shape)])
        campo = np.minimum(campo, relleno.astype(campo.dtype))
    # 6. el antagonista: se aleja por el eje hasta que la férula entra `impronta_mm` en él (o, con `arco`, gira sobre el
    #    eje de los cóndilos: hasta ese contacto, o hasta la apertura incisal pedida)
    apertura, imprimir, arco_info = None, None, None
    mordida = None                     # el choque en la mordida escaneada, antes de abrirla (la sonrisa removible lo dice)
    cortado = None                     # lo que se cortó del encerado contra el antagonista («cortar»)
    if antagonista is not None:
        Va_w = np.asarray(antagonista[0], float)
        Fa = np.asarray(antagonista[1], np.int64)
        def techo_de(campo_):
            # lo más alto de la férula en cada columna: el cruce por cero del campo entre el último vóxel lleno y el de
            # arriba (interpolado; el centro del vóxel la dejaba medio paso abajo: el hueco con el antagonista salía 0,05
            # corrido a paso 0,1, 14/12)
            lleno_ = campo_ < 0
            k_ = dims[2] - 1 - np.argmax(lleno_[:, :, ::-1], axis=2)
            k1_ = np.minimum(k_ + 1, dims[2] - 1)
            ix_, iy_ = np.indices(dims[:2])
            c0_, c1_ = campo_[ix_, iy_, k_].astype(float), campo_[ix_, iy_, k1_].astype(float)
            frac = np.where((k1_ > k_) & (c1_ > c0_), np.clip(-c0_ / np.where(c1_ > c0_, c1_ - c0_, 1.0), 0.0, 1.0), 0.0)
            return np.where(lleno_.any(2), gz[k_] + frac * (gz[1] - gz[0]), -np.inf)

        techo = techo_de(campo)

        def piso_de(Vw_):
            jx, jy, za, _ = columnas(Vw_ @ R.T, Fa, x0[:2], paso_mm, dims[0], dims[1])
            p_ = np.full(dims[:2], np.inf)
            np.minimum.at(p_, (jx, jy), za)
            return p_

        # LA SONRISA CORTADA CONTRA EL ANTAGONISTA: en la mordida escaneada, lo que el encerado pasa del antagonista se
        # corta a su altura (columna por columna, en el eje), pero nunca por debajo de la cáscara de espesor mínimo
        if campo_min is not None:
            p_s = piso_de(Va_w)
            c_s = np.isfinite(p_s) & np.isfinite(techo)
            if c_s.any() and float((p_s - techo)[c_s].min()) < 0:
                mordida_antes = {"hueco_min_mm": round(float((p_s - techo)[c_s].min()), 3),
                                 "columnas_que_chocan": int(((p_s - techo)[c_s] < 0).sum()),
                                 "area_que_choca_mm2": round(float(((p_s - techo)[c_s] < 0).sum()) * paso_mm ** 2, 2)}
                antes = techo
                corte = np.where(np.isfinite(p_s), p_s, np.inf)
                if contra_antagonista == "cortar":
                    campo = np.minimum(np.maximum(campo, (gz[None, None, :] - corte[:, :, None]).astype(campo.dtype)), campo_min)
                else:
                    # ADAPTAR: la anatomía baja entera (no se aplana) lo que pasa al antagonista, y alrededor baja en degradé
                    # (`ADAPTAR_DEGRADE_MM`, de la herramienta): la pieza corrida hacia abajo, intersecada con la de antes
                    # (así el intradós no se mueve), y nunca por debajo de la cáscara mínima
                    D = np.where(c_s, np.maximum(0.0, techo - p_s), 0.0)
                    r_px = max(1, int(round(ADAPTAR_DEGRADE_MM / paso_mm)))
                    yy, xx = np.mgrid[-r_px:r_px + 1, -r_px:r_px + 1]
                    D2 = ndimage.gaussian_filter(ndimage.grey_dilation(D, footprint=(xx ** 2 + yy ** 2) <= r_px ** 2),
                                                 sigma=r_px / 2.0)
                    D2 = np.maximum(D2, D)
                    kz = D2 / paso_mm
                    k0 = np.floor(kz).astype(int)
                    fr = (kz - k0)[:, :, None]
                    iz = np.arange(dims[2])[None, None, :] + k0[:, :, None]
                    def tomar(i_):
                        fuera = i_ >= dims[2]
                        v_ = np.take_along_axis(campo, np.clip(i_, 0, dims[2] - 1), axis=2)
                        return np.where(fuera, np.float32(paso_mm), v_)
                    corrido = (1 - fr) * tomar(iz) + fr * tomar(iz + 1)
                    campo = np.minimum(np.maximum(campo, corrido.astype(campo.dtype)), campo_min)
                techo = techo_de(campo)
                bajo_ = np.where(c_s & np.isfinite(techo), antes - techo, 0.0)
                cortado = {"mm_max": round(float(bajo_.max()), 3), "modo": contra_antagonista,
                           "area_mm2": round(float((bajo_ > 1e-6).sum()) * paso_mm ** 2, 2), "en_mordida": mordida_antes}
        del campo_min

        if arco is None:
            piso = piso_de(Va_w)
            cruza = np.isfinite(piso) & np.isfinite(techo)
            if cruza.any():
                hueco = float((piso - techo)[cruza].min())
                mordida = {"hueco_min_mm": round(hueco, 3),
                           "columnas_que_chocan": int(((piso - techo)[cruza] < 0).sum()),
                           "area_que_choca_mm2": round(float(((piso - techo)[cruza] < 0).sum()) * paso_mm ** 2, 2)}
                # con signo: > 0 abre (el escaneo en oclusión deja menos lugar que la férula), < 0 cierra hasta el contacto
                apertura = -cotas.impronta_mm - hueco
                imprimir = piso + apertura
        else:
            from articulador import pose
            mo, en_ = arco["montaje"], arco.get("en")
            if en_ not in ("maxilar", "mandibula"):
                raise ValueError("el cierre por el arco necesita saber en qué arcada va la férula: «maxilar» o «mandibula».")
            L0_, R0_ = np.asarray(mo["condilo_izquierdo"], float), np.asarray(mo["condilo_derecho"], float)
            inc, arr = np.asarray(mo["incisal"], float), np.asarray(mo["arriba"], float)

            def T_de(th):
                T_ = pose(mo, L0_, R0_, th)
                # la férula en la mandíbula: lo que se mueve, visto desde ella, es el maxilar (el movimiento inverso)
                return np.linalg.inv(T_) if en_ == "mandibula" else T_

            def abre(th):          # cuánto se separan los incisivos (en `arriba`), con signo: > 0 abre
                T_ = pose(mo, L0_, R0_, th)
                return -float((T_[:3, :3] @ inc + T_[:3, 3] - inc) @ arr)

            def hueco_de(th):
                T_ = T_de(th)
                p_ = piso_de(Va_w @ T_[:3, :3].T + T_[:3, 3])
                c_ = np.isfinite(p_) & np.isfinite(techo)
                return (float((p_ - techo)[c_].min()) if c_.any() else None), p_

            pedida = arco.get("apertura_incisal_mm")
            a_, b_ = -15.0, 25.0
            if pedida is None:
                # el giro que deja la férula entrando `impronta_mm` en el antagonista (el hueco crece al abrir)
                ha, hb = hueco_de(a_)[0], hueco_de(b_)[0]
                if ha is not None and hb is not None:
                    if not ha <= -cotas.impronta_mm <= hb:
                        raise ValueError(f"girando sobre los cóndilos entre {a_:g}° y {b_:g}° el antagonista no llega al "
                                         f"contacto con la férula (hueco de {ha:.1f} a {hb:.1f} mm): revisar el montaje.")
                    for _ in range(24):
                        c0 = (a_ + b_) / 2
                        h0 = hueco_de(c0)[0]
                        if h0 is not None and h0 < -cotas.impronta_mm:
                            a_ = c0
                        else:
                            b_ = c0
            else:
                pedida = float(pedida)
                if not -2.0 <= pedida <= 15.0:
                    raise ValueError(f"apertura incisal de {pedida} mm: fuera de rango (−2 a 15).")
                if not abre(a_) <= pedida <= abre(b_):
                    raise ValueError(f"una apertura incisal de {pedida} mm no se alcanza girando entre {a_:g}° y {b_:g}°.")
                for _ in range(40):
                    c0 = (a_ + b_) / 2
                    if abre(c0) < pedida:
                        a_ = c0
                    else:
                        b_ = c0
            h0_, p0_ = hueco_de(0.0)          # la mordida escaneada: el montaje sin girar
            if h0_ is not None:
                c0_ = np.isfinite(p0_) & np.isfinite(techo)
                mordida = {"hueco_min_mm": round(h0_, 3), "columnas_que_chocan": int(((p0_ - techo)[c0_] < 0).sum()),
                           "area_que_choca_mm2": round(float(((p0_ - techo)[c0_] < 0).sum()) * paso_mm ** 2, 2)}
            th = b_
            hueco, piso = hueco_de(th)
            if hueco is not None:
                apertura = abre(th)
                imprimir = piso
                arco_info = {"giro_grados": round(th, 4), "apertura_incisal_mm": round(apertura, 3),
                             "apertura_pedida_mm": pedida, "hueco_min_mm": round(hueco, 3),
                             "no_llega_mm": (round(hueco + cotas.impronta_mm, 3)
                                             if pedida is not None and hueco + cotas.impronta_mm > paso_mm / 2 else None),
                             "fuente_montaje": mo.get("fuente")}
        if cortado is not None:
            # lo que choca, antes de cortar; y la mordida se queda como la escaneada salvo que la cáscara mínima choque
            mordida = cortado["en_mordida"]
            p_s = piso_de(Va_w)
            c_s = np.isfinite(p_s) & np.isfinite(techo)
            sigue = float((p_s - techo)[c_s].min()) if c_s.any() else 0.0
            cortado["minimo_choca_mm"] = round(max(0.0, -sigue), 3)
            if sigue >= 0 or arco is None:
                arco_info = None
                apertura = max(0.0, -sigue)
                imprimir = p_s + apertura
        if imprimir is not None:
            campo = np.maximum(campo, (gz[None, None, :] - imprimir[:, :, None]).astype(campo.dtype))

    # 6b. LA RAMPA CANINA: desde `puntos[0]` (un clic sobre la cara de arriba, donde apoya el canino antagonista) hacia
    # `puntos[1]` (el camino del canino en la lateralidad), la cara de arriba sube `tan(angulo)` por mm recorrido en
    # planta, en una franja de `ancho_mm`. Sólo agrega, en planta donde ya hay férula, y nunca por encima de la huella
    # estática del antagonista: la rampa guía la excursión, no abre la mordida (va después del antagonista por eso).
    rampa_info = None
    if rampa is not None:
        if not str(rampa.get("fuente") or "").strip():
            raise ValueError("la rampa canina no declara de dónde sale su inclinación: es la guía de la lateralidad del "
                             "paciente, un dato clínico. Sin fuente no se arma.")
        ang, ancho = float(rampa.get("angulo_grados") or 0), float(rampa.get("ancho_mm") or 0)
        if not (0.0 <= ang <= 60.0) or not (1.0 <= ancho <= 8.0):
            raise ValueError(f"rampa de {ang}° y {ancho} mm de ancho: fuera de rango (0 a 60°, 1 a 8 mm).")
        Pr = np.asarray(rampa["puntos"], float).reshape(2, 3) @ R.T
        d_r = Pr[1, :2] - Pr[0, :2]
        largo = float(np.linalg.norm(d_r))
        if largo < 1.0:
            raise ValueError("la rampa va de un punto a otro separados al menos 1 mm (el camino del canino).")
        d_r /= largo
        s_r = (GX - Pr[0, 0]) * d_r[0] + (GY - Pr[0, 1]) * d_r[1]
        t_r = np.abs(-(GX - Pr[0, 0]) * d_r[1] + (GY - Pr[0, 1]) * d_r[0])
        franja_r = (s_r >= 0) & (s_r <= largo) & (t_r <= ancho / 2)
        z_r = Pr[0, 2] + np.tan(np.radians(ang)) * np.clip(s_r, 0, largo)
        lleno = campo < 0
        hay_f = lleno.any(2)
        if not (franja_r & hay_f).any():
            raise ValueError("la rampa cae afuera de la férula: el primer punto va sobre la cara de arriba, donde apoya el canino.")
        kt = np.clip(dims[2] - 1 - np.argmax(lleno[:, :, ::-1], axis=2), 0, dims[2] - 2)
        c0 = np.take_along_axis(campo, kt[:, :, None], 2)[:, :, 0]
        c1 = np.take_along_axis(campo, kt[:, :, None] + 1, 2)[:, :, 0]
        techo_r = np.where(hay_f, gz[kt] + paso_mm * np.clip(-c0 / np.maximum(c1 - c0, 1e-9), 0, 1), -np.inf)
        # los costados de la franja no son un escalón: bajan a 45° (de construcción) hasta la cara de la férula
        d_out, (ii, jj) = ndimage.distance_transform_edt(~franja_r, sampling=paso_mm, return_indices=True)
        tope = z_r[ii, jj] - d_out
        if imprimir is not None:
            tope = np.minimum(tope, np.where(np.isfinite(imprimir), imprimir, np.inf))
        en_planta = ndimage.distance_transform_edt(~hay_f, sampling=paso_mm) - paso_mm / 2
        antes = int(lleno.sum())
        relleno = np.maximum.reduce([gz[None, None, :] - tope[:, :, None], cotas.separador_mm - d_b,
                                     np.broadcast_to((z_b[:, :, None] - gz[None, None, :]), campo.shape),
                                     np.broadcast_to(en_planta[:, :, None], campo.shape)])
        campo = np.minimum(campo, relleno.astype(campo.dtype))
        sube = (np.minimum(tope, np.inf) - techo_r)[franja_r & hay_f]
        rampa_info = {"angulo_grados": ang, "ancho_mm": ancho, "largo_mm": round(largo, 3), "fuente": rampa["fuente"],
                      "sube_max_mm": round(float(max(sube.max(), 0.0)), 3),
                      "agrega_mm3": round((int((campo < 0).sum()) - antes) * paso_mm ** 3, 3),
                      "topa_con_el_antagonista": bool(imprimir is not None and (np.isfinite(imprimir) & franja_r
                                                                                & (z_r > imprimir)).any())}
    # 6. LA FRESA: el alivio del intradós donde la fresa no llega (va al final: nada de lo anterior lo vuelve a rellenar)
    fresa = None
    if cotas.fresa_mm > 0:
        alivio, no_llega = compensar_fresa(cotas.separador_mm - d_b, cotas.fresa_mm / 2, paso_mm)
        quita = alivio & (campo < 0)
        if quita.any():
            sd = ndimage.distance_transform_edt(~alivio, sampling=paso_mm) - ndimage.distance_transform_edt(alivio, sampling=paso_mm)
            campo = np.maximum(campo, (-sd).astype(campo.dtype))   # férula menos alivio (diferencia por campos)
        fresa = {"diametro_mm": cotas.fresa_mm, "puntos_que_no_alcanzaba": no_llega,
                 "alivio_mm3": round(float(quita.sum()) * paso_mm ** 3, 3),
                 "alivio_max_mm": round(float((d_b[quita] - cotas.separador_mm).max()) + paso_mm / 2, 3) if quita.any() else 0.0}
    if not (campo < 0).any():
        return {"aprueba": False, "avisos": ["con este borde y estas cotas no queda férula: revisar el borde y el eje."]}
    # la superficie
    # las distancias entre centros de vóxel dan ceros EXACTOS (8 × 0,2 = 1,6) y marching cubes, con un vértice justo en
    # el nivel, parte la superficie en pedazos: se corre el nivel una décima de micra
    relleno = np.pad(campo + 1.234e-4, 1, constant_values=campo.max())
    vv, ff, _, _ = marching_cubes(relleno, level=0.0, spacing=(paso_mm,) * 3)
    vv = vv - paso_mm + x0 + paso_mm / 2
    m = trimesh.Trimesh(vv, ff[:, ::-1], process=True)
    partes = sorted(m.split(only_watertight=False), key=lambda p: -len(p.faces))
    sueltas = [p for p in partes[1:] if len(p.faces) > 50]
    if len(partes) > 1:
        m = partes[0]
    if m.is_watertight and m.volume < 0:
        m.invert()          # normales hacia afuera (las usa la medida del espesor oclusal y el STL)
    # LO MEDIDO
    avisos = []
    sol = campo < 0
    cubre = sol.any(2)
    # retenciones: antes del bloqueo (lo retentivo debajo del borde no cuenta), y cuánto entra la férula en ellas
    arriba_borde = gz[None, None, :] >= z_b[:, :, None]
    area_col = paso_mm ** 2
    ret_antes = retentivo & arriba_borde
    prof = np.zeros(dims)
    if cotas.retencion_mm > 0 and (sol & retentivo).any():
        for k in range(dims[2]):
            if (sol[:, :, k] & retentivo[:, :, k]).any():
                prof[:, :, k] = ndimage.distance_transform_edt(Bq[:, :, k], sampling=paso_mm) * (sol[:, :, k] & retentivo[:, :, k])
    # la distancia entre centros pasa medio vóxel de la del borde del bloqueo
    entra = max(0.0, float(prof.max()) - paso_mm / 2) if prof.max() > 0 else 0.0
    ocl = np.zeros(0)
    # LO QUE QUEDÓ, medido sobre la malla y no sobre la grilla: cada vértice es de la base (manda el separador), de la
    # cara externa (manda el espesor) o del borde. La base contra el escaneo (el separador real) y la cara externa contra
    # la base (el espesor real), con el más cercano exacto sobre una muestra de hasta 6000 vértices.
    Vm = m.vertices
    q = ((Vm - x0) / paso_mm - 0.5).T
    t_base = np.abs(ndimage.map_coordinates(cotas.separador_mm - d_b, q, order=1))
    t_ext = np.abs(ndimage.map_coordinates(d_el - pared, q, order=1))
    pos = np.clip(((Vm - x0) / paso_mm).astype(int), 0, np.array(dims) - 1)
    # el corte del borde es la superficie z = z_b(x, y): donde el borde sube empinado (la rampa hacia el cuello del
    # encerado, en la sonrisa removible), la distancia en vertical a ella exagera la real por √(1 + |∇z_b|²). En 002,
    # un vértice de la pared del corte quedaba a 1,7 mm en vertical (0,19 de verdad, con pendiente 8,9) y se medía
    # como cara externa a 0,28 de la base: un espesor que no existe
    gx, gy = np.gradient(np.where(np.isfinite(z_b), z_b, np.nanmin(z_b)), paso_mm)
    inclin = np.sqrt(1.0 + ndimage.map_coordinates(gx, q[:2], order=1) ** 2 + ndimage.map_coordinates(gy, q[:2], order=1) ** 2)
    sobre_corte = (Vm[:, 2] - ndimage.map_coordinates(z_b, q[:2], order=1)) / inclin
    lejos_borde = ((Vm[:, 2] > z_b[pos[:, 0], pos[:, 1]] + cotas.espesor_periferico_mm + 2 * paso_mm)
                   & (sobre_corte > cotas.espesor_periferico_mm + 2 * paso_mm))
    # los cortes (el del borde en altura y el de la huella en planta) también hacen caras: no son ni base ni cara externa
    t_xy = np.abs(ndimage.map_coordinates(afuera_xy, q[:2], order=1))
    t_corte = np.minimum(t_xy, np.abs(sobre_corte))
    es_base = (t_base < t_ext) & (t_base < t_corte) & lejos_borde
    es_ext = (t_ext <= t_base) & (t_ext < t_corte) & lejos_borde
    es_w = np.zeros(len(Vm), bool)
    if d_w is not None:                       # la cara que copia el encerado: ni base ni la cáscara mínima
        t_w = np.abs(ndimage.map_coordinates(d_w, q, order=1))
        # y lejos de la base: donde una pieza del encerado se mete en el diente, su superficie cruza la base y los
        # vértices de la base quedaban contados como «copia el encerado» (en 002, un espesor de 0,06 que no existe:
        # la cáscara mínima está siempre, así que la cara del encerado queda al menos a la pared de la base)
        es_w = (t_w < np.minimum(t_base, t_ext)) & (t_w < t_corte) & lejos_borde & (t_base > pared / 2)
        es_ext &= ~es_w
        es_base &= ~es_w
    es_imp = np.zeros(len(Vm), bool)
    if antagonista is not None and imprimir is not None:
        t_ant = np.abs(Vm[:, 2] - imprimir[pos[:, 0], pos[:, 1]])
        es_imp = (t_ant < np.minimum(t_base, t_ext)) & lejos_borde
        es_ext |= es_imp
        es_base &= ~(t_ant < t_base)
    # EL SEPARADOR, LLEVADO HASTA LO DECLARADO EN LA MALLA: marching cubes deja la base donde el campo cruza en la grilla
    # y en el borde de un agujero del escaneo, o en un detalle más fino que el vóxel, queda más cerca (en 001, 130 de
    # 149 mil vértices a menos de 0,06 con 0,1 declarado). Cada vértice de la base que quedó más cerca del escaneo que el
    # separador se corre desde su punto más cercano hasta el separador, alejándose por donde ya estaba (no por la normal
    # del escaneo: si sus caras vinieran dadas vuelta lo metería en el diente). Lo que está ADENTRO del diente no se toca:
    # eso es que la férula no asienta y se dice.
    escaneo = trimesh.Trimesh(Vl, F, process=False)
    empujados, min_antes = 0, None
    ib_todos = np.nonzero(es_base)[0]
    if len(ib_todos):
        from scipy.spatial import cKDTree
        arista = float(np.linalg.norm(Vl[F[:, 0]] - Vl[F[:, 1]], axis=1).max())
        cand = ib_todos[np.isfinite(cKDTree(Vl).query(Vm[ib_todos], distance_upper_bound=cotas.separador_mm + arista)[0])]
        Vm = np.array(Vm, float)
        for _ in range(2):                 # en un rincón el más cercano puede pasar a ser otra cara: una vuelta más
            if not len(cand):
                break
            cp, dist, _tri = mas_cercano(escaneo, Vm[cand])
            dentro = M[tuple(np.clip(((Vm[cand] - x0) / paso_mm).astype(int), 0, np.array(dims) - 1).T)] & (dist > paso_mm / 2)
            corto = (dist < cotas.separador_mm - 0.005) & ~dentro & (dist > 1e-9)
            if min_antes is None:
                min_antes = float(dist[~dentro].min()) if (~dentro).any() else None
            if not corto.any():
                break
            u = (Vm[cand[corto]] - cp[corto]) / dist[corto, None]
            Vm[cand[corto]] = cp[corto] + u * cotas.separador_mm
            empujados = max(empujados, int(corto.sum()))
            cand = cand[corto]
        m.vertices = Vm
    # EL ESPESOR, LLEVADO HASTA LO DECLARADO EN LA MALLA: lo mismo del lado de afuera. La cara externa sale de la grilla y
    # pierde hasta medio vóxel contra la base (002 a paso 0,2: 0,566 con 0,6 de mínimo). Cada vértice de la cara externa
    # (o del encerado) a menos del mínimo de la base, por MENOS de medio vóxel, se corre desde su punto más cercano de la
    # base hasta el mínimo. Más que eso no es la grilla (se dice, no se tapa); la impronta del antagonista no se toca
    # (correrla lo metería en él).
    engrosados = 0
    ib_caras = np.nonzero(es_base[m.faces].all(1))[0]
    ie_todos = np.nonzero((es_ext | es_w) & ~es_imp)[0]
    if len(ib_caras) and len(ie_todos):
        Vm = np.array(m.vertices, float)
        base_m = trimesh.Trimesh(Vm, m.faces[ib_caras], process=False)
        cand = ie_todos
        for _ in range(2):
            cp, dist, _tri = mas_cercano(base_m, Vm[cand])
            corto = (dist < cotas.espesor_minimo_mm - 0.002) & (dist > cotas.espesor_minimo_mm - paso_mm / 2) & (dist > 1e-9)
            if not corto.any():
                break
            u = (Vm[cand[corto]] - cp[corto]) / dist[corto, None]
            Vm[cand[corto]] = cp[corto] + u * (cotas.espesor_minimo_mm + 0.001)
            engrosados = max(engrosados, int(corto.sum()))
            cand = cand[corto]
        m.vertices = Vm
    # los agujeros del escaneo debajo de la férula (sin el borde del escaneo, el lazo más largo): la base copia su borde
    from reparar_malla import _lazos_de_borde
    perimetro = lambda lz: float(np.linalg.norm(Vl[lz] - Vl[np.roll(lz, -1)], axis=1).sum())  # noqa: E731
    # el borde del escaneo es el de mayor PERÍMETRO (por cantidad de vértices puede empatar); un lazo de largo nulo
    # (vértices repetidos en el mismo lugar) no es un agujero
    lazos = [lz for lz in sorted(_lazos_de_borde(F, len(Vl)), key=perimetro)[:-1] if perimetro(lz) > 1e-6]
    bajo_ferula = []
    for lz in lazos:
        c_lz = Vl[lz].mean(0)
        i_lz, j_lz = np.clip(((c_lz[:2] - x0[:2]) / paso_mm).astype(int), 0, np.array(dims[:2]) - 1)
        if cubre[i_lz, j_lz]:
            bajo_ferula.append(float(2 * np.linalg.norm(Vl[lz] - c_lz, axis=1).max()))
    if bajo_ferula:
        avisos.append(f"el escaneo tiene {len(bajo_ferula)} agujero(s) debajo de la férula (el mayor de "
                      f"{max(bajo_ferula):.1f} mm): ".replace(".", ",") + "ahí la base copia el borde del agujero y no la "
                      "superficie del diente. Cerrarlos con el editor antes de diseñar.")
    rng = np.random.default_rng(0)
    muestra = lambda idx: idx if len(idx) <= 6000 else rng.choice(idx, 6000, replace=False)  # noqa: E731
    sep = None
    ib = muestra(np.nonzero(es_base)[0])
    if len(ib):
        d_sep = mas_cercano(escaneo, Vm[ib])[1]
        # solo donde la base apoya (sobre los dientes, no donde bloqueó una retención)
        apoya = d_sep < cotas.separador_mm + 2 * paso_mm
        # adentro del diente de verdad: en un vóxel lleno Y a más de medio vóxel de la superficie (más cerca es la
        # discretización de la ocupación, no la férula)
        adentro = M[tuple(np.clip(((Vm[ib] - x0) / paso_mm).astype(int), 0, np.array(dims) - 1).T)] & (d_sep > paso_mm / 2)
        sep = {"min_mm": float(d_sep[apoya].min()) if apoya.any() else None,
               "mediana_mm": float(np.median(d_sep[apoya])) if apoya.any() else None,
               "declarado_mm": cotas.separador_mm, "adentro_del_diente": int(adentro.sum()), "muestra": int(len(ib)),
               "min_antes_de_empujar_mm": min_antes, "empujados": empujados, "agujeros_debajo": len(bajo_ferula)}
        if adentro.any():
            avisos.append(f"{int(adentro.sum())} puntos de la base quedan adentro del diente: la férula no asienta.")
    esp_min, bajo, esp_med, donde_bajo = None, 0, None, []
    ie = muestra(np.nonzero(es_ext | es_w)[0])
    caras_base = np.nonzero(es_base[m.faces].all(1))[0]
    if len(ie) and len(caras_base):
        base = trimesh.Trimesh(Vm, m.faces[caras_base], process=False)
        esp = mas_cercano(base, Vm[ie])[1]
        esp_min, esp_med = float(esp.min()), float(np.median(esp))
        # normales de nuevo desde el orden de las caras (las de `m` quedan cacheadas de antes de invertir)
        arriba_n = trimesh.Trimesh(Vm, m.faces, process=False).vertex_normals[ie, 2] > 0.9
        if arriba_n.any():
            ocl = esp[arriba_n]
        fino = esp < cotas.espesor_minimo_mm - 0.02
        bajo = int(fino.sum())
        # dónde: los más finos primero (la pantalla los marca), en el marco del escaneo (mundo = local · R)
        orden = np.argsort(esp[fino])[:50]
        Pw = np.asarray(Vm, float)[ie][fino][orden] @ R
        donde_bajo = [[round(float(x), 3) for x in p_] + [round(float(e_), 3)] for p_, e_ in zip(Pw, esp[fino][orden])]
    if bajo:
        avisos.append(f"el espesor de la férula baja a {esp_min:.2f} mm en {bajo} puntos (de {len(ie)} medidos), por debajo "
                      f"del mínimo del material ({cotas.espesor_minimo_mm} mm): se rompe ahí "
                      + (f"(falta menos de medio vóxel: la superficie se arma sobre una grilla de {paso_mm:g} mm; los puntos, "
                         "en «donde_bajo_minimo»)." if esp_min >= cotas.espesor_minimo_mm - paso_mm / 2
                         else "(la impronta del antagonista es lo que más adelgaza; los puntos, en «donde_bajo_minimo»)."))
    enc = None
    if d_w is not None:
        # cuánto copia el encerado la cara de afuera (donde manda él) y cuánto lo pasa la cáscara mínima (donde el
        # encerado deja menos que el espesor): la distancia exacta a la superficie del encerado
        iw = muestra(np.nonzero(es_w)[0])
        copia = mas_cercano(sup_w, Vm[iw])[1] if len(iw) else np.zeros(0)
        en_w = W.any(2)[pos[:, 0], pos[:, 1]]
        ix_s = muestra(np.nonzero(es_ext & en_w)[0])
        pasa = np.zeros(0)
        if len(ix_s):
            cp_s, d_s, tri_s = mas_cercano(sup_w, Vm[ix_s])
            afuera_s = ((Vm[ix_s] - cp_s) * sup_w.face_normals[tri_s]).sum(1) > 0
            # sólo donde el encerado AGREGA sobre el diente (su punto más cercano está afuera del escaneo): por palatino
            # la pieza de biblioteca queda adentro del diente y la cáscara lo cubre igual; eso no es pasar el encerado
            # (en 002 daba 2,5 mm por el paladar)
            k_cp = np.clip(((cp_s - x0) / paso_mm).astype(int), 0, np.array(dims) - 1)
            agrega = ~M[tuple(k_cp.T)]
            pasa = d_s[afuera_s & agrega]
        enc = {"piezas": len(ext_l), "copia_p95_mm": round(float(np.percentile(copia, 95)), 4) if len(copia) else None,
               "copia_max_mm": round(float(copia.max()), 4) if len(copia) else None,
               "sobresale_max_mm": round(float(pasa.max()), 3) if len(pasa) else 0.0,
               "sobresale_mediana_mm": round(float(np.median(pasa)), 3) if len(pasa) else 0.0}
        if not len(copia):
            avisos.append("el encerado no pasa en ningún lado del espesor mínimo: la cáscara sale como una férula, sin su "
                          "forma (el encerado es más fino que el separador más el espesor).")
        elif len(pasa) and pasa.max() > 2 * paso_mm:
            avisos.append(f"donde el encerado deja menos que el separador más el espesor mínimo, la cáscara lo pasa hasta "
                          f"{pasa.max():.2f} mm (sobre todo en las retenciones bloqueadas, cerca del borde): ahí se ve más "
                          f"gruesa que el encerado.")
    if not m.is_watertight:
        avisos.append("la férula NO es estanca: no se puede fabricar.")
    if sueltas:
        avisos.append(f"quedaron {len(sueltas)} pedazo(s) sueltos de la férula (el borde la corta en partes): revisar el borde.")
    if antagonista is not None and apertura is None:
        avisos.append("el antagonista no queda enfrente de la férula: no hay impronta.")
    if cortado is not None:
        def coma(x):
            return f"{x:.2f}".replace(".", ",")
        avisos.append(f"la sonrisa chocaba con el antagonista en la mordida escaneada: el encerado se {'cortó contra él' if contra_antagonista == 'cortar' else 'bajó en degradé (adaptado)'} hasta "
                      f"{coma(cortado['mm_max'])} mm, en {cortado['area_mm2']:.1f} mm² (revisar la forma en «Encerado»)"
                      .replace(f"{cortado['area_mm2']:.1f}", f"{cortado['area_mm2']:.1f}".replace(".", ","))
                      + (f". La cáscara de espesor mínimo choca igual: la mordida se abre {coma(apertura)} mm"
                         if cortado["minimo_choca_mm"] > 0 and apertura is not None else ""))
    elif ext_l and mordida is not None and mordida["hueco_min_mm"] < 0:
        # la sonrisa removible: lo que agrega (el encerado, y la pared mínima sobre los dientes sin encerar) contra la
        # mordida del escaneo. Para que entre, la mordida se abre (`apertura_mm`) y el antagonista deja su impronta en el
        # encerado: eso cambia la oclusión del paciente y la forma de los dientes, y se dice
        avisos.append(f"la sonrisa choca con el antagonista en la mordida escaneada: entra hasta "
                      f"{-mordida['hueco_min_mm']:.2f} mm, en {mordida['area_que_choca_mm2']:.1f} mm². Para que entre, la "
                      f"mordida se abre {apertura:.2f} mm y el antagonista marca su impronta en el encerado: revisar el "
                      f"encerado contra la mordida (en «Encerado») o aceptar la apertura".replace(".", ",")
                      if apertura is not None else
                      f"la sonrisa choca con el antagonista en la mordida escaneada: entra hasta "
                      f"{-mordida['hueco_min_mm']:.2f} mm".replace(".", ","))
    if arco_info and arco_info["no_llega_mm"] is not None:
        avisos.append(f"con {arco_info['apertura_pedida_mm']} mm de apertura incisal el antagonista no toca la férula: le "
                      f"faltan {arco_info['no_llega_mm']:.2f} mm de espesor oclusal (subirlo, o pedir menos apertura).")
    Vw = m.vertices @ R
    return {
        "aprueba": bool(m.is_watertight and not bajo and not (sep and sep["adentro_del_diente"]) and not sueltas
                        and not (arco_info and arco_info["no_llega_mm"] is not None)),
        "avisos": avisos,
        "vertices": Vw, "caras": np.asarray(m.faces),
        "estanca": bool(m.is_watertight),
        "volumen_mm3": float(m.volume) if m.is_watertight else None,
        "sueltas_area_mm2": [round(float(p.area), 2) for p in sueltas],
        "paso_mm": paso_mm,
        "retencion": {"retentivo_antes_mm3": float(ret_antes.sum() * area_col * paso_mm),
                      "entra_mm": entra, "permitida_mm": cotas.retencion_mm},
        "espesor": {"oclusal_min_mm": float(ocl.min()) if len(ocl) else None,
                    "oclusal_mediana_mm": float(np.median(ocl)) if len(ocl) else None,
                    "min_mm": esp_min, "mediana_mm": esp_med, "bajo_minimo": bajo, "minimo_mm": cotas.espesor_minimo_mm,
                    "donde_bajo_minimo": donde_bajo, "llevados_al_minimo": engrosados},
        "separador": sep,
        "aplanado": None if plano_mm is None else {"plano_mm": plano_mm, "subio_max_mm": subio, "lados": lados},
        "rampa": rampa_info,
        "antagonista": None if apertura is None else {"apertura_mm": apertura, "impronta_mm": cotas.impronta_mm,
                                                      "modo": "arco" if arco_info else "vertical", "arco": arco_info,
                                                      "en_mordida": mordida, "cortado": cortado},
        "fresa": fresa,
        "encerado": enc,
        "fuente": cotas.fuente,
    }


def borde_propuesto(V: np.ndarray, F: np.ndarray, eje, profundidad_mm: float, paso_mm: float = 0.3,
                    radio_cuspides_mm: float = 4.0, encerado: list | None = None) -> dict:
    """Una PROPUESTA de borde, para confirmar: la franja de los dientes desde las cúspides hasta `profundidad_mm` más
    abajo (la declara el profesional), siguiendo la curva de la arcada. Sin segmentación: la envolvente de las cúspides
    es el máximo de la altura en `radio_cuspides_mm` alrededor (un diente entero), suavizado; la franja es lo que queda
    a menos de `profundidad_mm` de ella, la componente más grande, y el borde es su contorno (a la altura de la
    envolvente menos la profundidad). Lo que no es diente (paladar, encía) queda más abajo y afuera.

    `encerado` (las mallas de las piezas, vértices en el marco del escaneo): la SONRISA REMOVIBLE. Una profundidad pareja
    bajo las cúspides no sigue la encía: en el caso 002, con 8 mm la cáscara copiaba la mitad del 11 encerado, y el resto
    quedaba arriba del borde, cortado. Con el encerado, su huella en planta se suma a la franja y, a menos de
    `ALCANCE_ENCERADO_MM` de él (en planta), el borde baja hasta su punto más bajo (su borde cervical); lejos de él sigue
    la profundidad declarada."""
    from scipy import ndimage
    from scipy.spatial import cKDTree
    from skimage.measure import find_contours

    if not 0.5 <= profundidad_mm <= 10:
        raise ValueError(f"profundidad de {profundidad_mm} mm: fuera de rango (0,5 a 10).")
    R = marco(eje)
    Vl = np.asarray(V, float) @ R.T
    lo = Vl[:, :2].min(0) - 1.0
    n = np.ceil((Vl[:, :2].max(0) + 1.0 - lo) / paso_mm).astype(int)
    ix, iy, z, _ = columnas(Vl, np.asarray(F, np.int64), lo, paso_mm, n[0], n[1])
    top = np.full(n, -np.inf)
    np.maximum.at(top, (ix, iy), z)
    hay = np.isfinite(top)
    if hay.sum() < 50:
        raise ValueError("la arcada casi no cruza la grilla: revisar el eje.")
    base = np.where(hay, top, top[hay].min())
    r = max(1, int(round(radio_cuspides_mm / paso_mm)))
    disco = np.hypot(*np.mgrid[-r:r + 1, -r:r + 1]) <= r
    env = ndimage.gaussian_filter(ndimage.maximum_filter(base, footprint=disco), r / 2)
    franja = hay & (top >= env - profundidad_mm)
    # las troneras entre dientes bajan más que la profundidad y parten la franja diente por diente (001): se cierra con
    # un disco de CIERRE_TRONERAS_MM, más ancho que una tronera y más angosto que un diente
    rc = max(1, int(round(CIERRE_TRONERAS_MM / paso_mm)))
    disco_c = np.hypot(*np.mgrid[-rc:rc + 1, -rc:rc + 1]) <= rc
    franja = hay & ndimage.binary_closing(np.pad(franja, rc), structure=disco_c)[rc:-rc, rc:-rc]
    Wl = None
    if encerado:
        Wl = np.vstack([np.asarray(v, float) @ R.T for v in encerado])
        iw = np.clip(((Wl[:, :2] - lo) / paso_mm).astype(int), 0, n - 1)
        hw = np.zeros(n, bool)
        hw[iw[:, 0], iw[:, 1]] = True
        franja |= ndimage.binary_closing(np.pad(hw, 2), iterations=2)[2:-2, 2:-2]
    et, k = ndimage.label(franja)
    if not k:
        raise ValueError("no apareció una franja de dientes con esa profundidad.")
    grande = np.argmax(ndimage.sum(franja, et, range(1, k + 1))) + 1
    franja = ndimage.binary_fill_holes(ndimage.binary_closing(et == grande, iterations=2))
    cs = find_contours(np.pad(franja.astype(float), 1), 0.5)
    c = max(cs, key=len) - 1
    # cada 1 mm, en coordenadas del marco
    xy = lo + (c + 0.5) * paso_mm
    largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    t = np.arange(0, largo[-1], 1.0)
    xy = np.c_[np.interp(t, largo, xy[:, 0]), np.interp(t, largo, xy[:, 1])]
    ii = np.clip(((xy - lo) / paso_mm).astype(int), 0, n - 1)
    zb = env[ii[:, 0], ii[:, 1]] - profundidad_mm
    bajo = 0
    if Wl is not None:
        cerca = cKDTree(Wl[:, :2]).query_ball_point(xy, r=ALCANCE_ENCERADO_MM)
        zl = np.array([Wl[js, 2].min() if js else np.inf for js in cerca])
        bajo = int((zl < zb).sum())
        if bajo:
            # en rampa, no en escalón: a cada lado sube con pendiente PENDIENTE_BORDE_ENCERADO (la menor de las alturas
            # bajadas más la pendiente por la distancia a lo largo del borde, que es cerrado)
            ab = np.abs(t[:, None] - t[None, :])
            ab = np.minimum(ab, t[-1] + 1.0 - ab)
            zb = np.minimum(zb, (zl[None, :] + PENDIENTE_BORDE_ENCERADO * ab).min(1))
    pts = np.c_[xy, zb] @ R
    return {"borde": pts, "largo_mm": float(largo[-1]), "area_franja_mm2": float(franja.sum() * paso_mm ** 2),
            "profundidad_mm": profundidad_mm, "bajados_por_el_encerado": bajo}


def eje_de_la_arcada(V: np.ndarray, F: np.ndarray, antagonista_V: np.ndarray) -> np.ndarray:
    """Una PROPUESTA de eje de inserción, para confirmar: la normal del plano de la arcada (`caso.geometria_arcada`, el de
    menor varianza, sin las migas del escáner) con el signo hacia el antagonista (la mediana de su altura sobre ese
    plano). La diferencia de centroides NO sirve: en 001 salía torcida 30° y la franja cubría media arcada."""
    from caso import geometria_arcada
    g = geometria_arcada(V, F)
    if not g["completa"]:
        raise ValueError(f"esto no es una arcada completa (abertura {g['abertura_mm']:.0f} mm, profundidad "
                         f"{g['profundidad_mm']:.0f} mm): su plano no dice nada del eje. El eje se manda.")
    n = np.asarray(g["normal"], float)
    hacia = float(np.median((np.asarray(antagonista_V, float) - np.asarray(V, float).mean(0)) @ n))
    if abs(hacia) < 1e-6:
        raise ValueError("el antagonista está en el plano de la arcada: el lado oclusal no se deduce, se pide.")
    return n if hacia > 0 else -n


def desoclusion(V_sup, F_sup, V_inf, F_inf, V_fer, F_fer, en: str, rampa: dict | None, m: dict, c: dict,
                recorridos: dict, paso_mm: float = 0.5) -> dict:
    """LA RAMPA CONTRA EL MOVIMIENTO: con la férula puesta (`en` = «mandibula» o «maxilar»), el articulador mueve la
    mandíbula (`articulador.montaje` `m` y `condilos` `c`, con sus fuentes) y en cada paso se mide cuánto se separa del
    antagonista lo que NO es la rampa (la cara de arriba de la férula: los posteriores) y si toca algo fuera de ella.

    Es lo que la rampa promete y su ángulo no garantiza: con la guía condílea del paciente, que en la lateralidad lo
    único que toque sea la rampa. Devuelve, por movimiento, los pasos (separación mínima de lo que no es rampa, contactos
    fuera de la rampa) y desde qué recorrido el resto queda separado. El contacto es el de `mordida.CONTACTO_MM`: el
    mismo con el que el articulador decide que dos dientes se tocan."""
    from articulador import MOVIMIENTOS, _cerrar, _Simulacion, pose, posicion_condilos
    from mordida import CONTACTO_MM, PASO_MM

    if en not in ("mandibula", "maxilar"):
        raise ValueError("la férula va en «mandibula» o «maxilar».")
    for mov in recorridos:
        if mov not in MOVIMIENTOS:
            raise ValueError(f"movimiento «{mov}»: los que hay son {', '.join(MOVIMIENTOS)}.")
    Vf, Ff = np.asarray(V_fer, float), np.asarray(F_fer)
    sim = (_Simulacion(V_sup, F_sup, Vf, Ff, m, PASO_MM) if en == "mandibula"
           else _Simulacion(Vf, Ff, V_inf, F_inf, m, PASO_MM))
    c0, _ = sim.holguras(np.eye(4))
    objetivo = float(c0.min())
    # la cara de la férula que mira al antagonista: los vértices con holgura medida y a menos de 3 mm en céntrica
    h0 = sim.holgura_puntos(Vf, np.eye(4), en)
    cara = np.isfinite(h0) & (h0 - objetivo < 3.0)
    up = np.asarray(m["arriba"], float)
    if rampa is not None:
        P = np.asarray(rampa["puntos"], float).reshape(2, 3)
        q = Vf - P[0]
        d = P[1] - P[0]
        q, d = q - np.outer(q @ up, up), d - (d @ up) * up
        t = np.clip((q @ d) / max(float(d @ d), 1e-12), 0, 1)
        en_rampa = np.linalg.norm(q - np.outer(t, d), axis=1) <= float(rampa["ancho_mm"]) / 2 + 1.0
    else:
        en_rampa = np.zeros(len(Vf), bool)
    resto = cara & ~en_rampa
    if not resto.any():
        raise ValueError("la férula no tiene cara enfrentada al antagonista fuera de la rampa.")
    salida = {}
    for mov, mm in recorridos.items():
        pasos, g = [], None
        for s_ in np.r_[np.arange(0.0, float(mm), paso_mm), float(mm)]:
            L, R = posicion_condilos(m, c, mov, float(s_))
            g, problema = _cerrar(sim, m, L, R, objetivo, cerca=g)
            T = pose(m, L, R, g)
            h = sim.holgura_puntos(Vf, T, en) - objetivo
            hr = h[resto]
            fila = {"s_mm": float(s_), "separacion_resto_mm": float(np.nanmin(hr)) if np.isfinite(hr).any() else None,
                    "contactos_fuera_de_rampa": int((hr <= CONTACTO_MM).sum()),
                    "contactos_en_rampa": int((h[en_rampa] <= CONTACTO_MM).sum())}
            if problema:
                fila["problema"] = problema
            pasos.append(fila)
        separado = None
        for i in range(len(pasos)):
            if pasos[i]["s_mm"] > 0 and all(p["contactos_fuera_de_rampa"] == 0 for p in pasos[i:]):
                separado = pasos[i]["s_mm"]
                break
        salida[mov] = {"pasos": pasos, "resto_separado_desde_mm": separado,
                       "separacion_al_final_mm": pasos[-1]["separacion_resto_mm"]}
    return {"movimientos": salida, "contacto_mm": CONTACTO_MM, "holgura_centrica_mm": objetivo,
            "puntos_cara": int(cara.sum()), "puntos_rampa": int((cara & en_rampa).sum()),
            "montaje": m.get("fuente"), "condilos": c.get("fuente")}


def sobra_que_separa(separa, sobra_mm: float, tope_mm: float = 6.0, resolucion_mm: float = 0.25) -> dict:
    """LOS VECINOS DEL CANINO TAMBIÉN MONTAN LA RAMPA: la sobra declarada puede no alcanzar (001, 3 mm a 45°: con 1 mm
    vuelven a tocar los de atrás a los 2 mm; con 2,5 no). `separa(sobra)` diseña la férula con la rampa de ese largo,
    mueve el articulador y devuelve (separa: bool, detalle: dict). Si la declarada no separa, busca por bisección la
    menor que sí, hasta `tope_mm`, con `resolucion_mm` (es lo que se le PROPONE al usuario; la declarada no se cambia
    sola). Devuelve {declarada: {sobra_mm, separa, ...}, sobra_que_separa_mm (None si ni el tope separa), probadas}."""
    ok0, d0 = separa(float(sobra_mm))
    probadas = [{"sobra_mm": float(sobra_mm), "separa": ok0}]
    out = {"declarada": {"sobra_mm": float(sobra_mm), "separa": ok0, **d0}, "probadas": probadas}
    if ok0:
        return {**out, "sobra_que_separa_mm": float(sobra_mm)}
    ok1, _ = separa(float(tope_mm))
    probadas.append({"sobra_mm": float(tope_mm), "separa": ok1})
    if not ok1:
        return {**out, "sobra_que_separa_mm": None}
    lo, hi = float(sobra_mm), float(tope_mm)
    while hi - lo > resolucion_mm:
        mid = round((lo + hi) / 2, 3)
        ok_, _ = separa(mid)
        probadas.append({"sobra_mm": mid, "separa": ok_})
        lo, hi = (lo, mid) if ok_ else (mid, hi)
    return {**out, "sobra_que_separa_mm": hi}


def rampa_propuesta(V_sup, F_sup, V_inf, F_inf, V_fer, F_fer, en: str, punto, m: dict, c: dict, movimiento: str,
                    recorrido_mm: float, angulo_grados: float, sobra_mm: float, fuente: str, paso_mm: float = 0.5) -> dict:
    """POR DÓNDE VA LA RAMPA: el camino de la punta del canino antagonista sobre la férula en la lateralidad.

    `punto`: donde apoya el canino en céntrica (un clic sobre la férula). Se mueve la mandíbula `recorrido_mm` con el
    articulador y se sigue ese punto del antagonista visto desde la férula, APOYADO EN LA RAMPA de `angulo_grados`: en
    cada paso la mandíbula cierra hasta tocar la férula (como `desoclusion`) y, si así el canino quedaría por debajo de la
    rampa, abre lo justo para que quede sobre ella (en 001 eso casi no cambia el camino en planta: 3,35 mm en los dos). La rampa propuesta va del punto hacia donde termina el camino, con el largo del
    camino en planta más `sobra_mm`. La sobra NO es un detalle: la rampa, recortada por el antagonista en céntrica, la
    montan también los dientes vecinos del canino, que van adelante sobre ella; en 001 (3 mm de lateralidad, 45°) con 1
    mm de sobra a los 2 mm vuelven a tocar los de atrás y con 2,5 no. Por eso la propuesta se comprueba con
    `desoclusion` antes de darla por buena. `sobra_mm` es del protocolo del laboratorio, con `fuente`. Devuelve los dos puntos
    (para `disenar(rampa=...)`), el camino y su largo."""
    from articulador import MOVIMIENTOS, _cerrar, _Simulacion, pose, posicion_condilos
    from mordida import PASO_MM

    if not str(fuente or "").strip():
        raise ValueError("lo que sobra la rampa más allá del camino del canino no declara de dónde sale: sin fuente no se "
                         "propone.")
    if en not in ("mandibula", "maxilar"):
        raise ValueError("la férula va en «mandibula» o «maxilar».")
    if movimiento not in ("lateral_izquierda", "lateral_derecha"):
        raise ValueError("la rampa canina se propone para una lateralidad («lateral_izquierda» o «lateral_derecha»).")
    if not 0.0 < angulo_grados <= 60.0:
        raise ValueError(f"rampa de {angulo_grados}°: fuera de rango (más de 0 y hasta 60).")
    if not 0.5 <= recorrido_mm <= 8.0 or not 0.0 <= sobra_mm <= 6.0:
        raise ValueError(f"recorrido de {recorrido_mm} mm o sobra de {sobra_mm} mm: fuera de rango (0,5 a 8 y 0 a 6).")
    Vf, Ff = np.asarray(V_fer, float), np.asarray(F_fer)
    sim = (_Simulacion(V_sup, F_sup, Vf, Ff, m, PASO_MM) if en == "mandibula"
           else _Simulacion(Vf, Ff, V_inf, F_inf, m, PASO_MM))
    c0, _ = sim.holguras(np.eye(4))
    objetivo = float(c0.min())
    p1 = np.asarray(punto, float).reshape(3)
    up = np.asarray(m["arriba"], float)
    tg = float(np.tan(np.radians(angulo_grados)))
    camino, g = [p1], None
    for s_ in np.r_[np.arange(paso_mm, float(recorrido_mm), paso_mm), float(recorrido_mm)]:
        L, R = posicion_condilos(m, c, movimiento, float(s_))
        g, _ = _cerrar(sim, m, L, R, objetivo, cerca=g)

        def visto(g_):
            # el punto del antagonista visto desde la férula: con la férula abajo, el maxilar se ve con la inversa de la
            # pose de la mandíbula; con la férula arriba, la mandíbula se ve con la pose
            T = pose(m, L, R, g_)
            return (p1 - T[:3, 3]) @ T[:3, :3] if en == "mandibula" else T[:3, :3] @ p1 + T[:3, 3]

        def bajo_la_rampa(g_):          # > 0: el canino queda por debajo de la rampa (hay que abrir más)
            q_ = visto(g_) - p1
            sube_ = float(q_ @ up) * (1.0 if en == "mandibula" else -1.0)
            return tg * float(np.linalg.norm(q_ - (q_ @ up) * up)) - sube_

        if bajo_la_rampa(g) > 0:
            a_, b_ = g, g + 20.0
            for _ in range(40):
                c_ = (a_ + b_) / 2
                if bajo_la_rampa(c_) > 0:
                    a_ = c_
                else:
                    b_ = c_
            g = b_
        camino.append(visto(g))
    C = np.asarray(camino)
    plano = C - np.outer((C - p1) @ up, up)
    largo = float(np.linalg.norm(np.diff(plano, axis=0), axis=1).sum())
    d = plano[-1] - p1
    if np.linalg.norm(d) < 0.3:
        raise ValueError("en ese recorrido el canino casi no se mueve sobre la férula: no hay camino para la rampa.")
    p2 = p1 + (largo + sobra_mm) * d / np.linalg.norm(d)
    return {"puntos": [p1.tolist(), p2.tolist()], "largo_camino_mm": round(largo, 3), "largo_mm": round(largo + sobra_mm, 3),
            "camino": [[round(float(x), 3) for x in q] for q in C], "movimiento": movimiento,
            "recorrido_mm": float(recorrido_mm), "angulo_grados": float(angulo_grados), "sobra_mm": float(sobra_mm), "fuente": fuente,
            "montaje": m.get("fuente"), "condilos": c.get("fuente")}
