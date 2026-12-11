"""LOS PINES DEL TROQUEL: lo que lo fija en una posición y en una sola.

QUÉ SON, Y NO ES LO QUE PARECE POR EL NOMBRE. «Support pin» suena a soporte de impresión —esas
columnitas que sostienen la pieza sobre la plataforma—. No lo es.

Son los **pines del troquel**: los postes que salen de su cara inferior y entran en agujeros de
la base. Es el sistema Pindex de toda la vida, impreso.

TRES COSAS DEFINEN EL DISEÑO:

1. **Dos mallas entran, VARIOS pines salen.** Las dos mallas son el troquel y su alojamiento;
   el resultado es un vector. No es un pin: son los que hagan falta.

2. **La altura del pin SE CALCULA**, y puede salir negativa. No es
   un parámetro que uno declara: es cuánta base hay debajo del troquel. Si el troquel atraviesa
   el modelo entero, ese número es cero o negativo y **no hay dónde poner un pin**. Por eso
   `troquel.Troquel.dejar_base_mm` existe: sin base debajo, esto no tiene sentido.

3. Y la razón de ser del pin:

DOS PINES IGUALES NO INDEXAN NUNCA, Y SEPARARLOS NO ARREGLA NADA. Es el error clásico del
Pindex y es geometría pura, más dura de lo que parece:

    **dos círculos iguales son simétricos a 180° respecto de su propio punto medio.**

O sea que da igual a qué distancia se pongan del centro del troquel: dos pines del mismo
diámetro siempre dejan entrar la pieza al revés, y encaja perfecto. Yo lo tenía mal: la
primera versión los proponía a distancias distintas ―0,55 y 0,30 del semieje― creyendo que eso
rompía la simetría. La prueba lo agarró: **100 % de coincidencia al girar 180°**, exactamente
igual que ponerlos simétricos.

Lo que sí lo rompe, medido:

    dos pines iguales, separación simétrica      100,0 %  → entra al revés
    dos pines iguales, separación asimétrica     100,0 %  → entra al revés IGUAL
    dos pines de diámetro distinto                44,4 %  → indexa

Por eso el segundo pin sale más chico por defecto, y no por gusto: es la única de las tres que
funciona con dos pines. Con tres o más, un patrón escaleno alcanza aunque sean iguales.

Y la corona que se pruebe sobre un troquel entrado al revés queda girada media vuelta respecto
de las vecinas, sin que en el modelo se vea nada raro. Por eso acá **se comprueba** en vez de
confiar en la colocación.

LO QUE ESTE MÓDULO NO DECIDE. Dónde va cada pin dentro del troquel: lo propone a lo largo del
eje principal de la huella y lo verifica, pero un técnico que quiera moverlos los mueve. Lo que
no se negocia es la comprobación: pinchen donde pinchen, el patrón tiene que indexar.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Pin:
    """Las cotas del pin, con de dónde salieron.

    `holgura_mm` va aparte de la del troquel: el pin es un cilindro que entra en un agujero y
    su ajuste es más fino que el del troquel entero, que apoya sobre caras planas.
    """
    diametro_mm: float
    holgura_mm: float
    fuente: str
    #: Cuánta pared de troquel tiene que quedar entre el pin y el borde de la huella.
    pared_mm: float = 1.0
    #: Cuántos pines. Dos es lo habitual, y por eso mismo es donde aparece la simetría de 180°.
    cantidad: int = 2
    #: El segundo pin, como fracción del primero. **No es cosmético**: con dos pines es lo
    #: ÚNICO que rompe la simetría de 180°, porque dos círculos iguales son simétricos
    #: respecto de su punto medio pónganse donde se pongan. Ver el encabezado.
    relacion_segundo: float = 0.65
    #: LAS RANURAS: anillos donde el pin se angosta `ranura_profundidad_mm`, de `ranura_alto_mm` de alto, repartidos
    #: a lo largo del pin. El agujero no cambia: queda lugar para el pegamento (o la cera) y el pin no se traba con el
    #: polvo de resina. 0 = sin ranuras.
    ranuras: int = 0
    ranura_profundidad_mm: float = 0.0
    ranura_alto_mm: float = 0.0

    def verificar(self) -> None:
        f = (self.fuente or "").strip().lower()
        if not f or "supuest" in f or "inventad" in f or f in {"?", "-", "n/a"}:
            raise ValueError(
                "el pin no declara de dónde salen su diámetro ni su holgura. Los dos dependen "
                "de la impresora: cuánto engorda al curar decide si el pin entra o si baila.")
        if not (0.5 <= self.diametro_mm <= 5.0):
            raise ValueError(f"diámetro de pin de {self.diametro_mm} mm: fuera de rango.")
        if not (0.0 < self.holgura_mm < 0.5):
            raise ValueError(f"holgura de pin de {self.holgura_mm} mm: fuera de rango.")
        if not (0.3 <= self.relacion_segundo <= 1.0):
            raise ValueError(
                f"relación del segundo pin de {self.relacion_segundo}: fuera de rango. Con 1 "
                f"los dos pines son iguales y el troquel entra al revés.")
        if self.ranuras:
            if not (1 <= self.ranuras <= 4):
                raise ValueError(f"{self.ranuras} ranuras: fuera de rango (1 a 4).")
            r_min = self.diametro_mm * min(1.0, self.relacion_segundo) / 2
            if not (0 < self.ranura_profundidad_mm <= 0.4 * r_min):
                raise ValueError(f"ranura de {self.ranura_profundidad_mm} mm de profundidad: con el pin más chico de "
                                 f"Ø{2 * r_min:.2f} mm tiene que ser mayor que 0 y hasta {0.4 * r_min:.2f} (el 40 % del radio): "
                                 f"más honda y el pin se parte en la ranura.")
            if self.ranura_alto_mm <= 0:
                raise ValueError("la ranura necesita un alto mayor que 0.")
        if not (1 <= self.cantidad <= 4):
            raise ValueError(
                f"{self.cantidad} pines: con ninguno el troquel gira y con más de cuatro no "
                f"entra por tolerancias acumuladas.")


def _huella(mascara, origen, paso, u):
    """Los puntos de la huella del troquel proyectados al plano perpendicular a `u`.

    Devuelve `(puntos_2d, e1, e2)`. Se muestrea la máscara, no se malla: alcanza para el eje
    principal y para saber si un pin cabe.
    """
    from troquel import _marco

    e1, e2 = _marco(u)
    ix, iy, iz = np.nonzero(mascara)
    if len(ix) == 0:
        raise ValueError("el troquel está vacío: no hay huella donde poner pines.")
    P = origen + np.column_stack([ix, iy, iz]) * paso + paso / 2.0
    return np.column_stack([P @ e1, P @ e2]), e1, e2


def _indexa_patron(centros_2d, radios, grados=15.0) -> dict:
    """¿El patrón de pines entra de una sola manera?

    Se dibujan los discos sobre una grilla, se rotan sobre el centroide del patrón y se mide
    el solapamiento. Dos discos iguales y simétricos coinciden **al 100 % girando 180°**: es
    exactamente el caso que hay que rechazar, y el que uno pone sin pensarlo.
    """
    C = np.asarray(centros_2d, float)
    R = np.asarray(radios, float)
    c = C.mean(0)
    lim = float(np.abs(C - c).max() + R.max()) * 1.25
    n = 240
    ejes = np.linspace(-lim, lim, n)
    gx, gy = np.meshgrid(ejes, ejes, indexing="ij")

    def discos(centros):
        m = np.zeros(gx.shape, bool)
        for (a, b), r in zip(centros, R):
            m |= (gx - a) ** 2 + (gy - b) ** 2 <= r ** 2
        return m

    base = discos(C - c)
    peor, cual = 0.0, None
    for gr in (grados, -grados, 90.0, 180.0):
        a = np.radians(gr)
        M = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        rot = discos((C - c) @ M.T)
        j = float((base & rot).sum()) / max(float((base | rot).sum()), 1.0)
        if j > peor:
            peor, cual = j, gr
    return {"coincidencia_al_girar": round(peor, 4), "peor_giro_grados": cual,
            "indexa": bool(peor < 0.97)}


#: Dónde se proponen los pines a lo largo del eje principal de la huella, como fracción del
#: semieje. Con tres o más, escaleno: un patrón escaleno indexa aunque los pines sean iguales.
#: Con dos, la separación NO alcanza y lo que indexa es el diámetro distinto —ver el
#: encabezado—.
POSICIONES = (0.55, -0.55, 0.85, -0.20)


def colocar(troquel_solido, alojamiento, direccion_extraccion, pin: Pin,
            base_bajo_troquel_mm: float) -> dict:
    """Agrega los pines al troquel y sus agujeros al alojamiento.

    `base_bajo_troquel_mm` es lo que `troquel.cortar` dejó de base debajo — es la altura
    disponible, y si es cero o negativa **no hay dónde poner un pin**.
    """
    from scipy import ndimage

    from solido_corona import Solido

    pin.verificar()
    u = np.asarray(direccion_extraccion, float)
    if u.shape != (3,) or np.linalg.norm(u) < 1e-9:
        raise ValueError("`direccion_extraccion` tiene que ser un vector de 3 no nulo.")
    u = u / np.linalg.norm(u)
    paso = float(troquel_solido.paso)

    if pin.holgura_mm < paso * 1.5:
        raise ValueError(
            f"una holgura de pin de {pin.holgura_mm*1000:.0f} µm no cabe en una grilla de "
            f"{paso*1000:.0f} µm: el pin y su agujero saldrían pegados.")
    if pin.diametro_mm < paso * 3.0:
        raise ValueError(
            f"un pin de {pin.diametro_mm} mm no se representa en una grilla de {paso} mm: "
            f"saldría de tres vóxeles y su forma no sería un cilindro.")

    altura = float(base_bajo_troquel_mm)
    if altura <= 2.0 * paso:
        raise ValueError(
            f"la altura disponible para el pin es {altura:.2f} mm: no hay dónde ponerlo. Es "
            f"el caso de altura negativa del pin, y pasa cuando el troquel "
            f"atraviesa el modelo entero. Para llevar pines hay que cortar el troquel con "
            f"`Troquel(dejar_base_mm=...)`, que deja una plancha de base debajo — o no usar "
            f"pines y empujar el troquel desde abajo, que es el otro diseño y también sirve.")

    H2, e1, e2 = _huella(troquel_solido.grilla, troquel_solido.origen, paso, u)
    c2 = H2.mean(0)
    # Eje principal de la huella: es la dirección en la que hay lugar para separar los pines.
    _, _, V2 = np.linalg.svd(H2 - c2, full_matrices=False)
    eje = V2[0]
    t = (H2 - c2) @ eje
    semieje = float(max(abs(t.min()), abs(t.max())))

    # ¿ENTRA EL PIN? Se mide sobre la huella, no se estima.
    #
    # La primera versión miraba cuántos puntos de la huella caían cerca y en cuántas
    # direcciones, y aceptaba un pin de Ø5 con 2 mm de pared en una huella de 10 mm. La
    # pregunta es exacta y hay una forma exacta de contestarla: se rasteriza la huella, se le
    # saca la transformada de distancia, y un pin de radio R con pared P entra en un punto si
    # ese punto está a **R + P o más del borde de la huella**.
    lo2 = H2.min(0) - paso
    hi2 = H2.max(0) + paso
    n2 = np.maximum(np.ceil((hi2 - lo2) / paso).astype(int) + 1, 3)
    huella = np.zeros(tuple(n2), bool)
    # `rint` y no `floor`. Los puntos de la huella son centros de vóxel, o sea que caen JUSTO
    # sobre el borde de la celda, y ahí `floor` se decide por el error de coma flotante: un
    # (5,7 − 4,9)/0,2 que da 3,99999 cae en la celda 3 y deja la 4 vacía. La máscara sale
    # RAYADA —columnas vacías que la parten— y eso no se ve mirando el área, que da bien.
    #
    # Medido: con `floor`, el radio inscrito de una huella en D de 7,8 mm daba **2,20 mm** en
    # vez de 3,90, y el módulo rechazaba pines que entraban de sobra.
    ij = np.rint((H2 - lo2) / paso).astype(int)
    np.clip(ij, 0, n2 - 1, out=ij)
    huella[ij[:, 0], ij[:, 1]] = True
    huella = ndimage.binary_fill_holes(huella)
    margen = ndimage.distance_transform_edt(huella, sampling=(paso, paso))

    def cabe(p2, radio):
        k = np.floor((p2 - lo2) / paso).astype(int)
        if np.any(k < 0) or np.any(k >= n2):
            return False
        return float(margen[k[0], k[1]]) >= radio + pin.pared_mm

    # El segundo pin va más chico: es lo único que rompe la simetría de 180° con dos pines.
    diametros = [pin.diametro_mm] + [pin.diametro_mm * pin.relacion_segundo] \
        + [pin.diametro_mm] * 2
    centros, radios = [], []
    for pos_i, frac in enumerate(POSICIONES[:pin.cantidad]):
        r = diametros[pos_i] / 2.0
        for k in np.linspace(1.0, 0.0, 21):
            p2 = c2 + eje * (frac * semieje * k)
            if cabe(p2, r):
                centros.append(p2)
                radios.append(r)
                break
        else:
            raise ValueError(
                f"el pin de Ø{2*r:.2f} mm con {pin.pared_mm} mm de pared no entra en la "
                f"huella del troquel en ninguna posición del eje: haría falta un punto a "
                f"{r + pin.pared_mm:.2f} mm del borde y el más holgado de la huella está a "
                f"{float(margen.max()):.2f}. O el pin es muy gordo, o el contorno del troquel "
                f"es muy chico.")

    idx = _indexa_patron(centros, radios)
    if not idx["indexa"]:
        raise ValueError(
            f"el patrón de {pin.cantidad} pin(es) NO indexa: girado {idx['peor_giro_grados']:.0f}° "
            f"coincide consigo mismo en un {idx['coincidencia_al_girar']*100:.1f} % de su "
            f"área. El troquel entra en más de una posición y encaja perfecto en todas; la "
            f"corona probada encima queda girada respecto de las vecinas. Hay que romper la "
            f"simetría: distancias distintas al centro, o diámetros distintos.")

    # LOS CILINDROS. Se construyen sobre la grilla del alojamiento, que es la que tiene la base.
    dims = alojamiento.grilla.shape
    ejes3 = [alojamiento.origen[k] + np.arange(dims[k]) * paso + paso / 2.0 for k in range(3)]
    X = ejes3[0][:, None, None]
    Y = ejes3[1][None, :, None]
    Z = ejes3[2][None, None, :]
    a1 = X * e1[0] + Y * e1[1] + Z * e1[2]
    a2 = X * e2[0] + Y * e2[1] + Z * e2[2]
    h = X * u[0] + Y * u[1] + Z * u[2]

    base_troquel = float(h[troquel_solido.grilla].min())
    fondo = base_troquel - altura
    franja = (h < base_troquel) & (h >= fondo)

    postes = np.zeros(dims, bool)
    for (a, b), rr in zip(centros, radios):
        postes |= ((a1 - a) ** 2 + (a2 - b) ** 2 <= rr ** 2) & franja
    if not postes.any():
        raise ValueError("los pines quedaron vacíos: la franja de base no toca sus cilindros.")
    # las ranuras: bandas repartidas a lo largo del pin (en k/(n+1) de su alto) donde el radio baja la profundidad
    angosto = np.zeros(dims, bool)
    if pin.ranuras:
        if pin.ranuras * pin.ranura_alto_mm >= 0.6 * altura:
            raise ValueError(f"{pin.ranuras} ranuras de {pin.ranura_alto_mm} mm no entran en un pin de {altura:.2f} mm: "
                             f"tienen que ocupar menos del 60 % del largo.")
        if pin.ranura_alto_mm < 2 * paso or pin.ranura_profundidad_mm < paso:
            raise ValueError(f"una ranura de {pin.ranura_alto_mm} × {pin.ranura_profundidad_mm} mm no se representa en una "
                             f"grilla de {paso} mm.")
        bandas = np.zeros(dims, bool)
        for k in range(1, pin.ranuras + 1):
            hc = fondo + altura * k / (pin.ranuras + 1)
            bandas |= np.abs(h - hc) <= pin.ranura_alto_mm / 2
        for (a, b), rr in zip(centros, radios):
            r2 = (a1 - a) ** 2 + (a2 - b) ** 2
            angosto |= bandas & (r2 <= rr ** 2) & (r2 > (rr - pin.ranura_profundidad_mm) ** 2) & franja

    # El pin es material del troquel; su agujero sale del alojamiento, con holgura.
    d = ndimage.distance_transform_edt(~postes, sampling=(paso,) * 3)
    agujero = d <= pin.holgura_mm

    # EL PIN CRUZA LA HOLGURA DEL TROQUEL. Recortarlo sólo contra el alojamiento lo dejaba empezando una holgura más abajo
    # del troquel: medido sobre el modelo del antagonista de 001_16 (0,3 mm, holgura 0,5), el troquel salía en TRES
    # pedazos —él y dos pines sueltos de 8,2 y 3,5 mm³—. Lo que se suma es el cilindro donde había modelo: el
    # alojamiento o la capa de holgura que rodea al troquel.
    _it = (troquel_solido.procedencia or {}).get("troquel", {})
    h_t = max(float(_it.get("holgura_mm", 0.0)), float(_it.get("holgura_vertical_mm") or 0.0))
    capa = (ndimage.distance_transform_edt(~troquel_solido.grilla, sampling=(paso,) * 3) <= h_t + paso) & ~alojamiento.grilla
    pin_mat = postes & (alojamiento.grilla | capa) & ~angosto
    nuevo_troquel = troquel_solido.grilla | pin_mat
    nuevo_aloj = alojamiento.grilla & ~agujero & ~postes

    info = {
        "cantidad": len(centros),
        "diametros_mm": [round(2 * x, 2) for x in radios],
        "altura_mm": round(altura, 3),
        "holgura_mm": pin.holgura_mm,
        "fuente": pin.fuente,
        "indexa": idx,
        "volumen_pines_mm3": round(float(pin_mat.sum()) * paso ** 3, 2),
        "ranuras": ({"cantidad": pin.ranuras, "profundidad_mm": pin.ranura_profundidad_mm, "alto_mm": pin.ranura_alto_mm,
                     "volumen_mm3": round(float((angosto & postes & (alojamiento.grilla | capa)).sum()) * paso ** 3, 3)}
                    if pin.ranuras else None),
        "troquel_en_una_pieza": bool(ndimage.label(nuevo_troquel)[1] == 1),
        "posiciones_en_el_plano": [[round(float(a), 2), round(float(b), 2)]
                                   for a, b in centros],
    }
    return {
        "troquel": Solido(grilla=nuevo_troquel, origen=troquel_solido.origen, paso=paso,
                          procedencia={"pines": info}),
        "alojamiento": Solido(grilla=nuevo_aloj, origen=alojamiento.origen, paso=paso,
                              procedencia={"pines": info}),
        "info": info,
    }
