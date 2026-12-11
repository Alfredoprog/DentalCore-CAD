"""IMPORTAR Y SANEAR UN ESCANEO, CON REPORTE (etapa 3 del plan).

Un escaneo intraoral no llega perfecto y casi todo lo que viene después lo supone: la geodésica del margen no cruza
de un pedazo a otro, la distancia con signo de los contactos se da vuelta con una cara invertida, y un agujero junto
a la terminación es un margen que no se puede trazar. Este módulo mira la malla que entra, arregla lo que se puede
arreglar sin inventar nada, y **dice qué hizo**.

═══ QUÉ SE MIRA (`diagnosticar`) ═══

    no finitos (NaN/Inf) · índices fuera de rango · triángulos · vértices duplicados y sueltos
    caras degeneradas (área cero) y duplicadas
    aristas de borde · no-manifold · con la orientación cruzada · vértices no-manifold («moño»)
    componentes y migas (por % de las caras) · lazos de borde con su perímetro: el BORDE EXTERIOR (el lazo con más
      aristas de cada pedazo: hasta dónde llegó el escáner) y los agujeros
    característica de Euler y las asas que implica (χ = 2c − 2g − b)
    al revés: volumen con signo si el pedazo es cerrado; si es abierto, normales contra la dirección oclusal
    autointersecciones (local, ver `autointersecciones`) · largo de arista · bordes que se podrían coser
    orientación del escaneo: si la dirección oclusal se puede determinar, y hacia qué eje de la malla mira
    y para un PAR superior/inferior (`entre_arcadas`): cuánto se meten una en la otra, con la distancia con signo para
      escaneos abiertos de `contactos` (número de giro generalizado).

═══ QUÉ SE ARREGLA (`sanear`), EN PASOS EXPLÍCITOS Y EN ESTE ORDEN ═══

    1 soldar          vértices en la MISMA posición, exacta (cero de tolerancia: soldar no mueve nada)
    2 degeneradas     quitar caras con un índice repetido y caras duplicadas; las de área cero con tres vértices
                      distintos (alineados, una «astilla») se resuelven partiendo la vecina en el vértice del medio
    3 no-manifold     separar los abanicos de cada vértice «moño» en vértices distintos, en el mismo lugar
    4 orientación     dar vuelta las caras que están al revés que su pedazo (la minoría por área)
    5 migas           quitar los pedazos de menos de `miga_fraccion` de las caras
    6 al revés        dar vuelta un pedazo CERRADO de volumen negativo (en uno abierto sólo se informa)
    7 agujeros        tapar los chicos (perímetro ≤ `agujero_max_mm`) con un abanico desde su centroide

**Ningún paso mueve un vértice que ya estaba.** Soldar une posiciones idénticas; partir, separar y tapar agregan
vértices o caras; quitar saca caras. Se comprueba en cada corrida (`desplazamiento_max_mm`, que tiene que ser 0) y
no se cree: es la condición de «sin erosionar el borde» del plan.

═══ LO QUE NO SE TOCA ═══

· EL BORDE EXTERIOR de cada pedazo. Es el mismo criterio del lazo mayor de `reparar_malla.tapar_agujeros`, que no
  puede divergir: cerrarlo inventaría una superficie que nadie midió.
· LA ZONA DEL MARGEN, si se declaró (`margen`: la curva, en mm). Un agujero o una miga a menos de `radio_margen_mm`
  de la terminación NO se tapa ni se quita a ciegas: se informa con nivel C. Tapar con un abanico plano justo ahí es
  inventar la línea que después se va a trazar encima.
· Lo que NO se puede arreglar sin mover geometría: autointersecciones, bordes casi coincidentes, una malla al revés
  abierta. Se informa cuánto.

═══ LOS NIVELES (política de aprobación del plan, §4.4) ═══

    A  bloqueo duro: la malla no es geometría (NaN/Inf, índices inválidos, vacía). No se repara: sería adivinar.
    B  bloqueo configurable: lo que no se pudo dejar sano (no orientable, quedan degeneradas o no-manifold) y el
       tope de triángulos.
    C  diálogo «a tu riesgo»: lo que el sistema no decide solo (agujero o miga en el margen, autointersecciones,
       escaneo abierto al revés, arcadas que se meten una en la otra más del umbral).
    D  aviso y seguir: lo que se arregló («corregido: n …») y lo que se informa sin consecuencia directa.

`aprueba` es «ni A ni B»; `requiere_confirmacion`, «hay algún C». El motor emite; la pantalla muestra.

═══ LOS UMBRALES ═══

Ninguno es de un tercero. Son del algoritmo, propios y declarados como tales («a validar»), con lo medido que los
sostiene; el que los cambie trae su `fuente` (`umbrales_con_fuente`), igual que toda cota del Motor.
"""
from __future__ import annotations

import os
import time
from dataclasses import asdict, dataclass
from functools import lru_cache

import numpy as np

#: Criterio de «área cero»: |(b − a) × (c − a)| < 1e-12 mm², el MISMO de `validar_malla` para que las dos cuentas de
#: caras degeneradas coincidan.
AREA2_CERO = 1e-12


@dataclass(frozen=True)
class Umbrales:
    #: Un pedazo con menos de esta fracción de las caras es miga del escáner y se quita.
    miga_fraccion: float = 0.001
    #: Un agujero (que no sea el borde exterior) con perímetro hasta acá se tapa; más grande es zona no escaneada.
    agujero_max_mm: float = 10.0
    #: Radio alrededor del margen declarado en el que no se tapa ni se quita nada a ciegas.
    radio_margen_mm: float = 1.0
    #: Más triángulos que esto es un bloqueo B.
    max_triangulos: int = 2_000_000
    #: Vértices de borde a menos de esto de otro vértice de borde: «se podrían coser».
    costura_mm: float = 0.01
    #: Penetración entre arcadas a partir de la cual se pide confirmación (C).
    interseccion_mm: float = 0.3
    #: Orientación: la dispersión en la normal del plano, sobre la del segundo eje, por encima de la cual el escaneo
    #: no es «una arcada plana» y la dirección oclusal no se puede leer.
    planitud_max: float = 0.5
    #: Orientación: cuánto (en desvíos de la malla a lo largo de la normal) tiene que estar el centro de la malla
    #: del lado oclusal de su borde para que el signo cuente.
    evidencia_min: float = 0.3


PROPIO = "propio, a validar"

#: Por qué cada valor por defecto (medido el 26/10 sobre 81 arcadas distintas de figshare —los 61 escaneos superiores
#: de `_rescate_investigacion/scan_ios` y las 20 inferiores de los pares— y las 99 arcadas preparadas del banco).
FUNDAMENTO = {
    "miga_fraccion": "en 81 arcadas reales el segundo pedazo más grande es p90 0,04 % de las caras y máx 0,5 % "
                     "(887 caras); 0,1 % (~200 caras, unos 4 mm²) quita las migas y deja —y avisa— los pedazos de "
                     "varios cientos",
    "agujero_max_mm": "de 72 agujeros en 81 arcadas reales, 56 miden ≤ 10 mm (máx 9,8) y 16 de 10,2 a 129; no hay "
                      "un corte natural. 10 mm (≈3 mm de diámetro) es lo que un abanico plano tapa sin inventar "
                      "anatomía; el borde exterior mide 372–661",
    "radio_margen_mm": "el banco verifica 0 aristas abiertas a 0,5 mm de su margen; 1 mm es el doble",
    "max_triangulos": "la arcada más densa medida trae 0,35 M (81 de figshare, 99 del banco); ×6",
    "costura_mm": "10 µm: la vigésima parte de `linea_margen.TOLERANCIA_MM` (200 µm)",
    "interseccion_mm": "en los 20 pares de figshare la penetración es mediana 0,025 mm; 4 pasan de 0,2 y 3 llegan "
                       "al alcance de 0,5 (002, 012, 020). El recorte lo hace `cortar_antagonista`, no este módulo",
    "planitud_max": "en 180 arcadas reales la razón es ≤ 0,17; un plano da 0 y no decide: lo decide la evidencia",
    "evidencia_min": "en 180 arcadas reales la evidencia es ≥ 0,80; un plano da 0",
}


def umbrales_con_fuente(cambios: dict | None = None) -> tuple[Umbrales, dict]:
    """Los umbrales efectivos y la fuente de cada uno. `cambios`: {nombre: {"valor", "fuente"}}; sin fuente, NO."""
    base = Umbrales()
    fuentes = {k: f"{PROPIO}: {FUNDAMENTO[k]}" for k in asdict(base)}
    valores = asdict(base)
    for k, p in (cambios or {}).items():
        if k not in valores:
            raise ValueError(f"«{k}» no es un umbral del saneado (hay: {', '.join(valores)}).")
        if not isinstance(p, dict) or "valor" not in p or not str(p.get("fuente", "")).strip():
            raise ValueError(
                f"el umbral «{k}» no trae `fuente`. Un número con pinta clínica sin su origen es más peligroso que "
                f"un campo vacío: el saneado no corre así.")
        valores[k] = type(valores[k])(p["valor"])
        fuentes[k] = str(p["fuente"])
    return Umbrales(**valores), fuentes


# ══ LECTURA ═════════════════════════════════════════════════════════════════════════════════════════════════════════

def leer(ruta: str) -> tuple[np.ndarray, np.ndarray]:
    """STL/PLY/OBJ tal cual viene: sin soldar, sin quitar NaN, sin nada. Lo que se arregle, se arregla acá y se dice.

    `process=True` de trimesh quitaría los no-finitos y soldaría EN SILENCIO: justo lo que este módulo informa."""
    import trimesh
    m = trimesh.load(os.path.expanduser(ruta), process=False, force="mesh")
    return np.asarray(m.vertices, np.float64), np.asarray(m.faces, np.int64)


# ══ TOPOLOGÍA ═══════════════════════════════════════════════════════════════════════════════════════════════════════

def _aristas(F: np.ndarray, nV: int) -> dict:
    """Las medias aristas (h = 3·cara + j va de F[c, j] a F[c, j+1]) agrupadas por arista no dirigida."""
    he = np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1).reshape(-1, 2)
    clave = np.minimum(he[:, 0], he[:, 1]) * np.int64(nV) + np.maximum(he[:, 0], he[:, 1])
    _, inv, cuenta = np.unique(clave, return_inverse=True, return_counts=True)
    orden = np.argsort(inv, kind="stable")
    mismo = inv[orden][1:] == inv[orden][:-1]
    # Pares de medias aristas consecutivas de la misma arista: en una de 2 caras, ESE par; en una no-manifold, la cadena.
    h1, h2 = orden[:-1][mismo], orden[1:][mismo]
    return {"he": he, "inv": inv, "cuenta": cuenta, "h1": h1, "h2": h2,
            "dos": cuenta[inv[h1]] == 2}


def _componentes_caras(nF: int, A: dict) -> np.ndarray:
    """Pedazo de cada cara, por aristas compartidas (como `abrir_malla`, no por vértices)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    f1, f2 = A["h1"] // 3, A["h2"] // 3
    g = coo_matrix((np.ones(len(f1)), (f1, f2)), shape=(nF, nF))
    return connected_components(g, directed=False)[1]


def _abanicos(F: np.ndarray, A: dict) -> np.ndarray:
    """Etiqueta de abanico de cada esquina (3·cara + j): dos esquinas del mismo vértice están en el mismo abanico si
    sus caras comparten una arista MANIFOLD que pasa por él. Un vértice con más de un abanico es un «moño»."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    h1, h2 = A["h1"][A["dos"]], A["h2"][A["dos"]]
    he = A["he"]
    s1, e1 = h1, 3 * (h1 // 3) + (h1 % 3 + 1) % 3
    s2, e2 = h2, 3 * (h2 // 3) + (h2 % 3 + 1) % 3
    igual = he[h1, 0] == he[h2, 0]                 # misma dirección (orientación cruzada): inicio con inicio
    a = np.r_[s1, e1]
    b = np.r_[np.where(igual, s2, e2), np.where(igual, e2, s2)]
    n = 3 * len(F)
    return connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)), directed=False)[1]


def _lazos(V: np.ndarray, F: np.ndarray, A: dict, pedazo: np.ndarray) -> list[dict]:
    """Los lazos de borde: componentes del grafo de aristas de borde. Por pedazo, el de MÁS aristas es el borde
    exterior (el criterio del lazo mayor de `reparar_malla.tapar_agujeros`)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    hb = np.nonzero(A["cuenta"][A["inv"]] == 1)[0]
    if not len(hb):
        return []
    e = A["he"][hb]
    nV = len(V)
    _, etq = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(nV, nV)), directed=False)
    lazo_de = etq[e[:, 0]]
    largo = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
    lazos = []
    for k in np.unique(lazo_de):
        sel = hb[lazo_de == k]
        ee = A["he"][sel]
        vs = np.unique(ee)
        sale = np.bincount(ee[:, 0], minlength=nV)[vs]
        entra = np.bincount(ee[:, 1], minlength=nV)[vs]
        lazos.append({"medias_aristas": sel, "vertices": vs, "aristas": int(len(sel)),
                      "perimetro_mm": float(largo[lazo_de == k].sum()),
                      "pedazo": int(pedazo[sel[0] // 3]),
                      # simple: cada vértice con una arista de borde que entra y una que sale
                      "simple": bool((sale == 1).all() and (entra == 1).all())})
    for p in {x["pedazo"] for x in lazos}:
        mios = [x for x in lazos if x["pedazo"] == p]
        mayor = max(mios, key=lambda x: (x["aristas"], x["perimetro_mm"]))
        for x in mios:
            x["exterior"] = x is mayor
    return lazos


def _distancia_al_margen(P: np.ndarray, margen: np.ndarray | None, hasta: float = np.inf) -> np.ndarray:
    """Distancia de cada punto a la polilínea del margen (cerrada), densificada a 20 µm; `inf` más allá de `hasta`
    (todos los usos sólo preguntan «¿a menos del radio?», y acotar la búsqueda la hace ~10 veces más rápida)."""
    if margen is None or not len(P):
        return np.full(len(P), np.inf)
    return _arbol_margen(np.ascontiguousarray(margen, np.float64).tobytes()).query(
        P, distance_upper_bound=hasta * (1 + 1e-9))[0]


@lru_cache(maxsize=4)
def _arbol_margen(clave: bytes):
    from scipy.spatial import cKDTree
    M = np.frombuffer(clave).reshape(-1, 3)
    Q = np.vstack([M, M[:1]])
    pts = [a + np.outer(np.arange(n) / n, b - a) for a, b in zip(Q[:-1], Q[1:])
           for n in [max(1, int(np.ceil(np.linalg.norm(b - a) / 0.02)))]]
    return cKDTree(np.vstack(pts))


# ══ AUTOINTERSECCIONES ══════════════════════════════════════════════════════════════════════════════════════════════

def autointersecciones(V: np.ndarray, F: np.ndarray, bloque: int = 200_000, max_pares: int = 2_000_000) -> dict:
    """Pares de caras que se cruzan, con costo acotado.

    CÓMO, Y POR QUÉ ES LOCAL. Cada cara entra en las celdas de una grilla uniforme que toca su caja (celda = el p99 del
    tamaño de las cajas, así que casi todas tocan de 1 a 8) y sólo se prueban los pares que comparten celda y cuyas
    cajas se tocan (cada par una vez: en la celda de la esquina mínima de la intersección de las cajas): en una arcada son ~20 pares por cara, O(n) y no O(n²); la memoria también queda acotada porque la
    prueba exacta va por bloques de `bloque` pares. Medido en 001_UpperJawScan (210 k caras): 1,9 s, y los mismos
    28.027 pares candidatos que da un R-tree. Cada par se prueba exacto: dos triángulos no coplanares se cortan sí y
    sólo si alguna de sus seis aristas atraviesa al otro (Möller-Trumbore), porque los extremos del segmento de corte
    están sobre aristas.

    EL TOPE. Donde la superficie se pliega sobre sí misma los candidatos se disparan (banco 001_26: 8,8 M y 15 s, en
    la costura del margen). Pasados `max_pares` se prueba una muestra fija (semilla 0) de ese tamaño y `completo`
    dice False: `pares` es entonces una cota de abajo, que para decidir alcanza (ya es un C o un D).

    LO QUE NO MIRA, DECLARADO: pares que comparten un vértice (los vecinos; un pliegue entre caras contiguas no se
    ve) y solapes coplanares. Devuelve `pares`, `caras` (involucradas), `pares_de_caras` (n×2), `pares_revisados`,
    `candidatos`, `completo`, `segundos`.
    """
    t0 = time.time()
    V = np.asarray(V, float)
    F = np.asarray(F, np.int64)
    if len(F) < 2:
        return {"pares": 0, "caras": np.zeros(0, np.int64), "pares_revisados": 0, "candidatos": 0, "completo": True,
                "segundos": 0.0}
    T = V[F]
    lo, hi = T.min(1), T.max(1)
    h = max(float(np.percentile((hi - lo).max(1), 99)), 1e-9)
    o = lo.min(0)
    i0 = np.floor((lo - o) / h).astype(np.int64)
    i1 = np.floor((hi - o) / h).astype(np.int64)
    s = i1 - i0 + 1
    n = s.prod(1)
    cara = np.repeat(np.arange(len(F)), n)
    k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
    sx, sy = s[cara, 0], s[cara, 1]
    M = i1.max(0) + 2
    celda = ((i0[cara, 0] + k % sx) * M[1] + i0[cara, 1] + (k // sx) % sy) * M[2] + i0[cara, 2] + k // (sx * sy)
    orden = np.lexsort((cara, celda))
    celda, cara = celda[orden], cara[orden]
    A, B, d = [], [], 1
    while True:                                          # todos los pares dentro de cada celda
        m = celda[d:] == celda[:-d]
        if not m.any():
            break
        a, b, c = cara[:-d][m], cara[d:][m], celda[:-d][m]
        # Sin repetidos y sin `unique`: un par que comparte varias celdas se queda sólo en la de la esquina mínima de
        # la intersección de sus cajas (y si las cajas no se tocan, en ninguna).
        toca = ((lo[a] <= hi[b]) & (lo[b] <= hi[a])).all(1)
        e = np.floor((np.maximum(lo[a], lo[b]) - o) / h).astype(np.int64)
        propia = toca & ((e[:, 0] * M[1] + e[:, 1]) * M[2] + e[:, 2] == c)
        A.append(a[propia])
        B.append(b[propia])
        d += 1
    a = np.concatenate(A) if A else np.zeros(0, np.int64)
    b = np.concatenate(B) if B else np.zeros(0, np.int64)
    comparten = (F[a][:, :, None] == F[b][:, None, :]).any(axis=(1, 2))
    a, b = a[~comparten], b[~comparten]
    candidatos = len(a)
    if candidatos > max_pares:
        elegidos = np.sort(np.random.default_rng(0).choice(candidatos, max_pares, replace=False))
        a, b = a[elegidos], b[elegidos]

    def cruza(p, q, t):
        """¿El segmento p→q atraviesa el triángulo t (estricto)?"""
        e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        d = q - p
        h = np.cross(d, e2)
        det = np.einsum("ij,ij->i", e1, h)
        # Paralelo RELATIVO al tamaño: con un umbral absoluto (1e-18) dos caras vecinas de un mismo plano inclinado
        # daban det ~1e-17 por redondeo y el cruce salía al azar (170 pares falsos en un plano, 26/10)
        ok = np.abs(det) > 1e-10 * np.linalg.norm(d, axis=1) * np.linalg.norm(np.cross(e1, e2), axis=1)
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        s = p - t[:, 0]
        u = inv * np.einsum("ij,ij->i", s, h)
        qq = np.cross(s, e1)
        v = inv * np.einsum("ij,ij->i", d, qq)
        tt = inv * np.einsum("ij,ij->i", e2, qq)
        eps = 1e-12
        return ok & (u > eps) & (v > eps) & (u + v < 1 - eps) & (tt > eps) & (tt < 1 - eps)

    hits = []
    for i in range(0, len(a), bloque):
        ia, ib = a[i:i + bloque], b[i:i + bloque]
        Ta, Tb = T[ia], T[ib]
        x = np.zeros(len(ia), bool)
        for j in range(3):
            x |= cruza(Ta[:, j], Ta[:, (j + 1) % 3], Tb)
            x |= cruza(Tb[:, j], Tb[:, (j + 1) % 3], Ta)
        hits.append(np.c_[ia[x], ib[x]])
    h = np.vstack(hits) if hits else np.zeros((0, 2), np.int64)
    return {"pares": int(len(h)), "caras": np.unique(h), "pares_de_caras": h, "pares_revisados": int(len(a)),
            "candidatos": int(candidatos), "completo": bool(candidatos <= max_pares),
            "segundos": round(time.time() - t0, 3)}


# ══ ORIENTACIÓN DEL ESCANEO ═════════════════════════════════════════════════════════════════════════════════════════

def orientacion(V: np.ndarray, F: np.ndarray, borde: np.ndarray | None, u: Umbrales = Umbrales()) -> dict:
    """La dirección oclusal de una arcada, SIN suponer el eje del escáner, y si se puede determinar.

    · El plano oclusal: el de menor dispersión de las caras, por área (`planitud` = esa dispersión sobre la del eje
      siguiente; una arcada es una herradura chata).
    · El SIGNO sale del borde, que no depende de las normales: el escáner corta en la encía, así que el borde está del
      lado apical y la malla se extiende hacia oclusal. `evidencia` = (centro de la malla − centro del borde) a lo
      largo de la normal, en desvíos de la malla en esa dirección.
    · Las normales se comparan con eso: la suma de área × normal de una superficie abierta es el «área vectorial» de
      su borde, y en una cáscara con la abertura apical y las normales hacia afuera apunta a oclusal. Si apunta al
      revés, las normales están dadas vuelta (`normales_afuera` False) — el «al revés» de un escaneo abierto.

    `determinada` False = «orientación dudosa»: no hay borde, no es chata, o el borde no está claramente de un lado.
    """
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    cr = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(cr, axis=1)
    if area.sum() <= 0:
        return {"determinada": False, "motivo": "sin área"}
    cen = (a + b + c) / 3
    g = (area[:, None] * cen).sum(0) / area.sum()
    X = cen - g
    C = (X * area[:, None]).T @ X / area.sum()
    lam, ej = np.linalg.eigh(C)
    n = ej[:, 0]
    planitud = float(lam[0] / lam[1]) if lam[1] > 0 else np.inf
    res = {"planitud": round(planitud, 4), "determinada": False}
    if borde is None or not len(borde):
        res["motivo"] = "malla sin borde: una superficie cerrada no tiene lado apical"
        return res
    evid = float((g - V[borde].mean(0)) @ n / np.sqrt(max(lam[0], 1e-12 * lam[2])))
    vect = float((0.5 * cr.sum(0)) @ n / area.sum())
    oclusal = n if evid >= 0 else -n
    eje = int(np.argmax(np.abs(oclusal)))
    res.update({
        "evidencia": round(abs(evid), 4),
        "oclusal": oclusal,
        "eje_cercano": ("+" if oclusal[eje] > 0 else "−") + "XYZ"[eje],
        "angulo_al_eje_grados": round(float(np.degrees(np.arccos(min(1.0, abs(oclusal[eje]))))), 2),
        "area_vectorial": round(vect if evid >= 0 else -vect, 4),
    })
    if planitud > u.planitud_max:
        res["motivo"] = f"no es una arcada chata (planitud {planitud:.2f} > {u.planitud_max})"
    elif abs(evid) < u.evidencia_min:
        res["motivo"] = f"el borde no está claramente de un lado (evidencia {abs(evid):.2f} < {u.evidencia_min})"
    else:
        res["determinada"] = True
        # Con la abertura apical, el área vectorial (normales hacia afuera) apunta a oclusal.
        res["normales_afuera"] = bool(res["area_vectorial"] > 0)
    return res


# ══ DIAGNÓSTICO ═════════════════════════════════════════════════════════════════════════════════════════════════════

def _soldar(V: np.ndarray, F: np.ndarray) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Une vértices en la MISMA posición y descarta los que ninguna cara usa, CONSERVANDO EL ORDEN de aparición.
    Devuelve (V, F, duplicados, sueltos); si no hay nada que hacer, devuelve los mismos arreglos."""
    usado = np.zeros(len(V), bool)
    usado[F.ravel()] = True
    sueltos = int((~usado).sum())
    idx_usados = np.nonzero(usado)[0]
    _, primero, inv = np.unique(V[idx_usados], axis=0, return_index=True, return_inverse=True)
    duplicados = int(len(idx_usados) - len(primero))
    if not duplicados and not sueltos:
        return V, F, 0, 0
    rango = np.empty(len(primero), np.int64)
    rango[np.argsort(primero, kind="stable")] = np.arange(len(primero))
    nuevo = np.full(len(V), -1, np.int64)
    nuevo[idx_usados] = rango[inv.ravel()]
    return V[idx_usados[np.sort(primero)]], nuevo[F], duplicados, sueltos


def diagnosticar(V, F, margen=None, u: Umbrales = Umbrales(), con_autointersecciones: bool = True) -> dict:
    """Todo lo de la lista, sobre la malla TAL CUAL (para la topología se suelda en una copia: un STL sin soldar es
    todo borde). No modifica nada."""
    t0 = time.time()
    V = np.asarray(V, np.float64)
    F = np.asarray(F, np.int64)
    d: dict = {"triangulos": int(len(F)), "vertices": int(len(V))}
    d["indices_invalidos"] = int(((F < 0) | (F >= len(V))).any(1).sum()) if len(F) else 0
    finito = np.isfinite(V).all(1)
    d["no_finitos"] = int((~finito).sum())
    if not len(F) or d["indices_invalidos"] or d["no_finitos"]:
        d["valida"] = False
        return d
    d["valida"] = True
    Vs, Fs, d["vertices_duplicados"], d["vertices_sueltos"] = _soldar(V, F)
    rep = (Fs[:, 0] == Fs[:, 1]) | (Fs[:, 1] == Fs[:, 2]) | (Fs[:, 0] == Fs[:, 2])
    a, b, c = Vs[Fs[:, 0]], Vs[Fs[:, 1]], Vs[Fs[:, 2]]
    area2 = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    d["caras_degeneradas"] = int((rep | (area2 < AREA2_CERO)).sum())
    _, primero = np.unique(np.sort(Fs, 1), axis=0, return_index=True)
    dup = np.ones(len(Fs), bool)
    dup[primero] = False
    d["caras_duplicadas"] = int((dup & ~rep).sum())
    # La topología se cuenta SIN las caras con índice repetido ni las duplicadas, que ya se informaron: una cara
    # (p, p, q) o una repetida sumarían aristas «no-manifold» que no son otra cosa que ellas mismas.
    Fs = Fs[~rep & ~dup]
    if not len(Fs):
        d["valida"] = False
        return d

    A = _aristas(Fs, len(Vs))
    cuenta = A["cuenta"]
    d["aristas"] = int(len(cuenta))
    d["aristas_borde"] = int((cuenta == 1).sum())
    d["aristas_no_manifold"] = int((cuenta > 2).sum())
    he = A["he"]
    dos = A["dos"]
    d["aristas_orientacion_cruzada"] = int((he[A["h1"][dos], 0] == he[A["h2"][dos], 0]).sum())
    fan = _abanicos(Fs, A)
    pares = np.unique(np.c_[Fs.ravel(), fan], axis=0)
    fans_por_v = np.bincount(pares[:, 0], minlength=len(Vs))
    d["vertices_no_manifold"] = int((fans_por_v > 1).sum())

    pedazo = _componentes_caras(len(Fs), A)
    tam = np.bincount(pedazo)
    d["componentes"] = int(len(tam))
    miga = tam < u.miga_fraccion * len(Fs)
    d["migas"] = int(miga.sum())
    d["caras_en_migas"] = int(tam[miga].sum())
    d["caras_pedazo_mayor"] = int(tam.max())

    lazos = _lazos(Vs, Fs, A, pedazo)
    dm = _distancia_al_margen(Vs, margen, u.radio_margen_mm)
    d["lazos"] = [{"aristas": x["aristas"], "perimetro_mm": x["perimetro_mm"], "exterior": x["exterior"],
                   "en_miga": bool(miga[x["pedazo"]]), "simple": x["simple"],
                   "toca_margen": bool((dm[x["vertices"]] <= u.radio_margen_mm).any())} for x in lazos]
    agujeros = [x for x in d["lazos"] if not x["exterior"] and not x["en_miga"]]
    d["bordes_exteriores"] = sum(1 for x in d["lazos"] if x["exterior"] and not x["en_miga"])
    d["agujeros"] = len(agujeros)
    d["agujeros_chicos"] = sum(1 for x in agujeros if x["perimetro_mm"] <= u.agujero_max_mm)
    d["agujeros_en_margen"] = sum(1 for x in agujeros if x["toca_margen"])

    # Euler: χ = V − E + F sobre lo usado; con c pedazos y b lazos, asas g = (2c − b − χ) / 2.
    chi = int(len(np.unique(Fs)) - len(cuenta) + len(Fs))
    d["euler"] = chi
    g2 = 2 * d["componentes"] - len(lazos) - chi
    d["asas"] = g2 // 2 if (g2 % 2 == 0 and not d["aristas_no_manifold"] and not d["vertices_no_manifold"]) else None

    # Al revés: por pedazo cerrado, volumen con signo; la malla abierta, por la orientación.
    cerrados = []
    borde_f = np.zeros(len(Fs), bool)
    borde_f[np.nonzero(cuenta[A["inv"]] == 1)[0] // 3] = True
    abiertos = np.unique(pedazo[borde_f])
    for p in np.setdiff1d(np.arange(len(tam)), abiertos):
        q = Fs[pedazo == p]
        vol = float(np.einsum("ij,ij->i", Vs[q[:, 0]], np.cross(Vs[q[:, 1]], Vs[q[:, 2]])).sum() / 6.0)
        cerrados.append(vol)
    d["pedazos_cerrados"] = len(cerrados)
    d["cerrados_al_reves"] = int(sum(v < 0 for v in cerrados))

    L = np.linalg.norm(Vs[he[:, 0]] - Vs[he[:, 1]], axis=1)
    d["arista_mm"] = {"min": float(L.min()), "mediana": float(np.median(L)), "p99": float(np.percentile(L, 99)),
                      "max": float(L.max())}

    # Bordes que se podrían coser: vértices de borde a menos de `costura_mm` de OTRO vértice de borde.
    vb = np.unique(he[cuenta[A["inv"]] == 1])
    if len(vb) > 1:
        from scipy.spatial import cKDTree
        dd, _ = cKDTree(Vs[vb]).query(Vs[vb], k=2)
        d["vertices_cosibles"] = int((dd[:, 1] <= u.costura_mm).sum())
    else:
        d["vertices_cosibles"] = 0

    mayor = int(np.argmax(tam))
    fm = Fs[pedazo == mayor]
    ext = [x for x in lazos if x["pedazo"] == mayor and x["exterior"]]
    d["orientacion"] = orientacion(Vs, fm, ext[0]["vertices"] if ext else None, u)

    if con_autointersecciones:
        ai = autointersecciones(Vs, Fs)
        d["autointersecciones"] = {"pares": ai["pares"], "caras": int(len(ai["caras"])),
                                   "en_margen": int((dm[Fs[ai["caras"]]].min(1) <= u.radio_margen_mm).sum())
                                   if len(ai["caras"]) else 0,
                                   "pares_revisados": ai["pares_revisados"], "completo": ai["completo"],
                                   "segundos": ai["segundos"]}
    d["segundos"] = round(time.time() - t0, 3)
    return d


# ══ LOS PASOS ═══════════════════════════════════════════════════════════════════════════════════════════════════════

def _compactar(V, F):
    """Descarta los vértices que ninguna cara usa, conservando el orden."""
    usado = np.zeros(len(V), bool)
    usado[F.ravel()] = True
    if usado.all():
        return V, F
    nuevo = np.cumsum(usado) - 1
    return V[usado], nuevo[F]


def _degeneradas(V, F):
    """Quita caras con índice repetido y duplicadas; resuelve las astillas (área cero, tres vértices distintos)
    partiendo la vecina del lado largo en el vértice del medio. Ningún vértice se mueve."""
    rep = (F[:, 0] == F[:, 1]) | (F[:, 1] == F[:, 2]) | (F[:, 0] == F[:, 2])
    _, primero = np.unique(np.sort(F, 1), axis=0, return_index=True)
    dup = np.ones(len(F), bool)
    dup[primero] = False
    quitar = rep | (dup & ~rep)
    info = {"indice_repetido": int(rep.sum()), "duplicadas": int((dup & ~rep).sum()), "astillas": 0,
            "astillas_sin_vecina": 0, "astillas_sin_resolver": 0}
    if quitar.any():
        F = F[~quitar]
    for _ in range(8):                                  # una astilla vecina de otra se resuelve en la vuelta siguiente
        a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        ast = np.nonzero(np.linalg.norm(np.cross(b - a, c - a), axis=1) < AREA2_CERO)[0]
        if not len(ast):
            break
        he = np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1).reshape(-1, 2)
        claves = np.minimum(he[:, 0], he[:, 1]) * np.int64(len(V)) + np.maximum(he[:, 0], he[:, 1])
        son_astilla = set(ast.tolist())
        tocadas, nuevas, borrar = set(), [], set()
        for f in ast:
            if f in tocadas:
                continue
            tri = F[f]
            largos = [np.linalg.norm(V[tri[(j + 1) % 3]] - V[tri[j]]) for j in range(3)]
            j = int(np.argmax(largos))
            pa, pb, m = int(tri[j]), int(tri[(j + 1) % 3]), int(tri[(j + 2) % 3])
            k = min(pa, pb) * np.int64(len(V)) + max(pa, pb)
            vec = [int(h // 3) for h in np.nonzero(claves == k)[0] if h // 3 != f]
            if len(vec) > 1:
                info["astillas_sin_resolver"] += 1
                continue
            if not vec:
                borrar.add(int(f))
                tocadas.add(int(f))
                info["astillas_sin_vecina"] += 1
                continue
            g = vec[0]
            if g in tocadas or g in son_astilla:
                continue
            t = F[g].tolist()
            nuevas.append([m if x == pa else x for x in t])
            nuevas.append([m if x == pb else x for x in t])
            borrar.update((int(f), g))
            tocadas.update((int(f), g))
            info["astillas"] += 1
        if not borrar:
            info["astillas_sin_resolver"] += len(ast)
            break
        keep = np.ones(len(F), bool)
        keep[list(borrar)] = False
        F = np.vstack([F[keep], np.asarray(nuevas, np.int64).reshape(-1, 3)])
    return F, info


def _separar_no_manifold(V, F):
    """Cada abanico de un vértice «moño» (y de los extremos de una arista no-manifold) pasa a tener su vértice, en la
    MISMA posición. El primer abanico (el de la esquina de menor índice) se queda con el vértice original."""
    A = _aristas(F, len(V))
    fan = _abanicos(F, A)
    esquina_v = F.ravel()
    pares, primera = np.unique(np.c_[esquina_v, fan], axis=0, return_index=True)
    fans_por_v = np.bincount(pares[:, 0], minlength=len(V))
    if (fans_por_v <= 1).all():
        return V, F, 0
    # Por vértice, el abanico de la esquina de menor índice conserva el número; los otros, vértices nuevos al final.
    orden = np.lexsort((primera, pares[:, 0]))
    pares, primera = pares[orden], primera[orden]
    es_primero = np.r_[True, pares[1:, 0] != pares[:-1, 0]]
    nuevo_id = np.where(es_primero, pares[:, 0], len(V) + np.cumsum(~es_primero) - 1)
    clave = pares[:, 0] * np.int64(3 * len(F)) + pares[:, 1]
    o = np.argsort(clave)
    pos = o[np.searchsorted(clave[o], esquina_v * np.int64(3 * len(F)) + fan)]
    F2 = nuevo_id[pos].reshape(-1, 3)
    V2 = np.vstack([V, V[pares[~es_primero, 0]]])
    return V2, F2, int((fans_por_v > 1).sum())


def _orientar(V, F):
    """Por pedazo, las caras que recorren sus aristas en el mismo sentido que la vecina se dan vuelta: la minoría POR
    ÁREA. Devuelve (F, dadas_vuelta, pedazos_no_orientables)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    A = _aristas(F, len(V))
    h1, h2 = A["h1"][A["dos"]], A["h2"][A["dos"]]
    f1, f2 = h1 // 3, h2 // 3
    igual = A["he"][h1, 0] == A["he"][h2, 0]
    if not igual.any():
        return F, 0, 0
    n = len(F)
    # nodo (cara, estado): misma dirección → estados opuestos; sentido contrario → mismo estado
    a = np.r_[f1, f1 + n]
    b = np.r_[np.where(igual, f2 + n, f2), np.where(igual, f2, f2 + n)]
    _, etq = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(2 * n, 2 * n)), directed=False)
    no_orient = etq[:n] == etq[n:]
    pedazo = _componentes_caras(n, A)
    area = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    dar_vuelta = np.zeros(n, bool)
    malos = 0
    for p in np.unique(pedazo[np.r_[f1[igual], f2[igual]]]):
        caras = np.nonzero(pedazo == p)[0]
        if no_orient[caras].any():
            malos += 1
            continue
        lado = etq[caras]                               # dos etiquetas: las que van con la primera y las que no
        e0 = lado[0]
        grupo = lado == e0
        if area[caras[grupo]].sum() < area[caras[~grupo]].sum() or (
                area[caras[grupo]].sum() == area[caras[~grupo]].sum() and grupo.sum() < (~grupo).sum()):
            dar_vuelta[caras[grupo]] = True
        else:
            dar_vuelta[caras[~grupo]] = True
    F = F.copy()
    F[dar_vuelta] = F[dar_vuelta][:, ::-1]
    return F, int(dar_vuelta.sum()), malos


def _invertir_cerrados(V, F):
    """Da vuelta los pedazos CERRADOS de volumen negativo (el «al revés» que sí tiene respuesta exacta)."""
    A = _aristas(F, len(V))
    pedazo = _componentes_caras(len(F), A)
    borde_f = np.zeros(len(F), bool)
    borde_f[np.nonzero(A["cuenta"][A["inv"]] == 1)[0] // 3] = True
    abiertos = set(np.unique(pedazo[borde_f]).tolist())
    vuelta = np.zeros(len(F), bool)
    n = 0
    for p in set(range(pedazo.max() + 1)) - abiertos:
        q = pedazo == p
        Fq = F[q]
        vol = np.einsum("ij,ij->i", V[Fq[:, 0]], np.cross(V[Fq[:, 1]], V[Fq[:, 2]])).sum()
        if vol < 0:
            vuelta |= q
            n += 1
    if not n:
        return F, 0
    F = F.copy()
    F[vuelta] = F[vuelta][:, ::-1]
    return F, n


def _quitar_migas(V, F, u: Umbrales, dm: np.ndarray):
    A = _aristas(F, len(V))
    pedazo = _componentes_caras(len(F), A)
    tam = np.bincount(pedazo)
    miga = tam < u.miga_fraccion * len(F)
    en_margen = np.zeros(len(tam), bool)
    cerca = dm[F].min(1) <= u.radio_margen_mm
    en_margen[np.unique(pedazo[cerca])] = True
    quitar = miga & ~en_margen
    info = {"quitadas": int(quitar.sum()), "caras_quitadas": int(tam[quitar].sum()),
            "en_margen_conservadas": int((miga & en_margen).sum())}
    if not quitar.any():
        return V, F, info, np.zeros((0, 3))
    fuera = quitar[pedazo]
    return (*_compactar(V, F[~fuera]), info, V[np.unique(F[fuera])])


def _tapar(V, F, u: Umbrales, dm: np.ndarray):
    """Abanico desde el centroide para cada agujero chico; la cara nueva para la media arista de borde a→b es (b, a, c),
    que deja la orientación del vecino. El borde exterior de cada pedazo no se toca."""
    A = _aristas(F, len(V))
    pedazo = _componentes_caras(len(F), A)
    lazos = _lazos(V, F, A, pedazo)
    nuevos_v, nuevas_f = [], []
    info = {"tapados": 0, "perimetros_tapados_mm": [], "grandes": 0, "en_margen": 0, "en_ocho": 0,
            "bordes_exteriores": sum(x["exterior"] for x in lazos)}
    for x in lazos:
        if x["exterior"]:
            continue
        if (dm[x["vertices"]] <= u.radio_margen_mm).any():
            info["en_margen"] += 1
            continue
        if x["perimetro_mm"] > u.agujero_max_mm:
            info["grandes"] += 1
            continue
        P = V[x["vertices"]]
        # En «ocho» (un vértice que pasa dos veces, o dos copias en el mismo lugar) el centroide puede caer encima
        # del cruce y el abanico sale con caras de área cero: no se tapa a ciegas.
        if not x["simple"] or len(np.unique(P, axis=0)) < len(P):
            info["en_ocho"] += 1
            continue
        c = len(V) + len(nuevos_v)
        nuevos_v.append(P.mean(0))
        e = A["he"][x["medias_aristas"]]
        nuevas_f.append(np.c_[e[:, 1], e[:, 0], np.full(len(e), c)])
        info["tapados"] += 1
        info["perimetros_tapados_mm"].append(round(x["perimetro_mm"], 4))
    if nuevas_f:
        V = np.vstack([V, np.asarray(nuevos_v)])
        F = np.vstack([F, *nuevas_f])
    return V, F, info


# ══ SANEAR ══════════════════════════════════════════════════════════════════════════════════════════════════════════

def _hallazgo(codigo, nivel, cantidad, texto, reparado=False):
    return {"codigo": codigo, "nivel": nivel, "cantidad": cantidad, "texto": texto, "reparado": reparado}


def sanear(V, F, margen=None, umbrales: dict | None = None, con_autointersecciones: bool = True) -> dict:
    """Diagnostica, repara en los pasos de arriba y vuelve a diagnosticar. Devuelve el reporte con `vertices` y
    `caras` de la malla saneada (si no se pudo sanear —nivel A— son los de entrada, sin tocar).

    `margen`: la curva de terminación en mm, si ya se trazó. `umbrales`: {nombre: {"valor", "fuente"}}.
    """
    t0 = time.time()
    u, fuentes = umbrales_con_fuente(umbrales)
    V0 = np.asarray(V, np.float64)
    F0 = np.asarray(F, np.int64)
    # Las autointersecciones se miran UNA vez, sobre la malla saneada: ningún paso las arregla (haría falta mover
    # vértices), los abanicos de los agujeros sí podrían crearlas, y es lo más caro del diagnóstico (~2 s por arcada).
    antes = diagnosticar(V0, F0, margen, u, con_autointersecciones=False)
    hall, pasos = [], []
    rep = {"umbrales": {k: {"valor": getattr(u, k), "fuente": fuentes[k]} for k in fuentes},
           "antes": antes, "pasos": pasos, "hallazgos": hall}

    if not antes["valida"]:
        if not len(F0):
            hall.append(_hallazgo("vacia", "A", 0, "la malla no tiene caras: no hay nada que medir ni fabricar."))
        if antes.get("indices_invalidos"):
            hall.append(_hallazgo("indices_invalidos", "A", antes["indices_invalidos"],
                                  f"{antes['indices_invalidos']} caras apuntan a vértices que no existen: el archivo "
                                  f"está cortado o mal escrito."))
        if antes.get("no_finitos"):
            hall.append(_hallazgo("no_finitos", "A", antes["no_finitos"],
                                  f"{antes['no_finitos']} vértices con NaN o infinito: no son posiciones. No se "
                                  f"reparan (quitarlos sería adivinar qué había) — hay que volver a exportar."))
        rep.update({"aprueba": False, "requiere_confirmacion": False, "vertices": V0, "caras": F0,
                    "despues": antes, "desplazamiento_max_mm": 0.0, "segundos": round(time.time() - t0, 3)})
        return rep

    def paso(nombre, antes_, despues_, **extra):
        pasos.append({"paso": nombre, "caras_antes": int(antes_[1]), "caras_despues": int(despues_[1]),
                      "vertices_antes": int(antes_[0]), "vertices_despues": int(despues_[0]), **extra})

    # 1 · soldar
    Vt, Ft, dup, sueltos = _soldar(V0, F0)
    paso("soldar", (len(V0), len(F0)), (len(Vt), len(Ft)), duplicados=dup, sueltos=sueltos)
    if dup:
        hall.append(_hallazgo("vertices_duplicados", "D", dup, f"corregido: {dup} vértices duplicados soldados "
                                                               f"(posición idéntica, no se movió ninguno).", True))
    if sueltos:
        hall.append(_hallazgo("vertices_sueltos", "D", sueltos,
                              f"corregido: {sueltos} vértices que ninguna cara usaba, descartados.", True))

    # 2 · degeneradas
    n0 = (len(Vt), len(Ft))
    Ft, info = _degeneradas(Vt, Ft)
    # Un vértice que sólo usaban caras degeneradas queda suelto: es un punto, no superficie, y se descarta. Medido en
    # figshare (017, 018, 021): 64 «caras» con los tres vértices en el MISMO punto, lejos de la arcada.
    usado = np.zeros(len(Vt), bool)
    usado[Ft.ravel()] = True
    quitados = [Vt[~usado]]
    Vt, Ft = _compactar(Vt, Ft)
    info["vertices_aislados"] = int((~usado).sum())
    paso("degeneradas", n0, (len(Vt), len(Ft)), **info)
    if info["indice_repetido"] or info["astillas"] or info["astillas_sin_vecina"]:
        k = info["indice_repetido"] + info["astillas"] + info["astillas_sin_vecina"]
        hall.append(_hallazgo("caras_degeneradas", "D", k,
                              f"corregido: {k} caras de área cero ({info['indice_repetido']} con un vértice "
                              f"repetido, quitadas; {info['astillas']} astillas, resueltas partiendo la vecina en su "
                              f"vértice del medio)"
                              + (f"; {info['vertices_aislados']} vértices que sólo usaban ellas, descartados"
                                 if info["vertices_aislados"] else "") + ".", True))
    if info["duplicadas"]:
        hall.append(_hallazgo("caras_duplicadas", "D", info["duplicadas"],
                              f"corregido: {info['duplicadas']} caras repetidas, quitadas.", True))

    # 3 · no-manifold
    n0 = (len(Vt), len(Ft))
    nm_aristas = int((_aristas(Ft, len(Vt))["cuenta"] > 2).sum())
    Vt, Ft, nm = _separar_no_manifold(Vt, Ft)
    paso("no_manifold", n0, (len(Vt), len(Ft)), vertices_separados=nm, aristas_no_manifold=nm_aristas)
    if nm:
        hall.append(_hallazgo("no_manifold", "D", nm,
                              f"corregido: {nm} vértices no-manifold separados en uno por abanico (mismo lugar)"
                              + (f"; las {nm_aristas} aristas no-manifold quedan como borde" if nm_aristas else "")
                              + ".", True))

    # 4 · orientación coherente
    n0 = (len(Vt), len(Ft))
    Ft, vueltas, no_orient = _orientar(Vt, Ft)
    paso("orientacion", n0, (len(Vt), len(Ft)), caras_dadas_vuelta=vueltas, no_orientables=no_orient)
    if vueltas:
        hall.append(_hallazgo("orientacion_incoherente", "D", vueltas,
                              f"corregido: {vueltas} caras al revés que su vecindad, dadas vuelta. Con una cara "
                              f"invertida la distancia con signo cambia de lado justo ahí.", True))
    if no_orient:
        hall.append(_hallazgo("no_orientable", "B", no_orient,
                              f"{no_orient} pedazos no orientables (tipo Möbius): no tienen adentro ni afuera y la "
                              f"distancia con signo no existe sobre ellos."))

    # 5 · migas
    n0 = (len(Vt), len(Ft))
    Vt, Ft, info, de_migas = _quitar_migas(Vt, Ft, u, _distancia_al_margen(Vt, margen, u.radio_margen_mm))
    quitados.append(de_migas)
    paso("migas", n0, (len(Vt), len(Ft)), **info)
    if info["quitadas"]:
        hall.append(_hallazgo("migas", "D", info["quitadas"],
                              f"corregido: {info['quitadas']} migas del escáner quitadas ({info['caras_quitadas']} "
                              f"caras; cada una < {100 * u.miga_fraccion:g} % de la malla).", True))
    if info["en_margen_conservadas"]:
        hall.append(_hallazgo("migas_en_margen", "C", info["en_margen_conservadas"],
                              f"{info['en_margen_conservadas']} migas a menos de {u.radio_margen_mm:g} mm del margen: "
                              f"NO se quitan solas. Puede ser ruido o un pedazo de la terminación; hay que mirarlo."))

    # 6 · cerrados al revés (después de las migas: dar vuelta una miga que se va a quitar sería ruido en el reporte)
    n0 = (len(Vt), len(Ft))
    Ft, invertidos = _invertir_cerrados(Vt, Ft)
    paso("al_reves", n0, (len(Vt), len(Ft)), pedazos_cerrados_invertidos=invertidos)
    if invertidos:
        hall.append(_hallazgo("al_reves", "D", invertidos,
                              f"corregido: {invertidos} pedazos cerrados con volumen negativo (normales hacia "
                              f"adentro), dados vuelta.", True))

    # 7 · agujeros chicos
    n0 = (len(Vt), len(Ft))
    Vt, Ft, info = _tapar(Vt, Ft, u, _distancia_al_margen(Vt, margen, u.radio_margen_mm))
    paso("agujeros", n0, (len(Vt), len(Ft)), **info)
    if info["tapados"]:
        hall.append(_hallazgo("agujeros_tapados", "D", info["tapados"],
                              f"corregido: {info['tapados']} agujeros de hasta {u.agujero_max_mm:g} mm de perímetro "
                              f"tapados con un abanico (los vértices del borde no se mueven).", True))
    if info["en_margen"]:
        hall.append(_hallazgo("agujeros_en_margen", "C", info["en_margen"],
                              f"{info['en_margen']} agujeros a menos de {u.radio_margen_mm:g} mm del margen: NO se "
                              f"tapan a ciegas. Un abanico plano ahí inventa la línea que después se traza encima; "
                              f"conviene re-escanear esa zona."))
    if info["grandes"]:
        hall.append(_hallazgo("agujeros_grandes", "D", info["grandes"],
                              f"{info['grandes']} agujeros de más de {u.agujero_max_mm:g} mm de perímetro: zona que el "
                              f"escáner no vio. No se tapan: sería inventar anatomía."))
    if info["en_ocho"]:
        hall.append(_hallazgo("agujeros_en_ocho", "D", info["en_ocho"],
                              f"{info['en_ocho']} agujeros en «ocho» (el borde pasa dos veces por el mismo punto): no "
                              f"se tapan con un abanico, que saldría con caras de área cero."))

    despues = diagnosticar(Vt, Ft, margen, u, con_autointersecciones)

    # Lo que queda, después de reparar.
    if despues["caras_degeneradas"]:
        hall.append(_hallazgo("degeneradas_restantes", "B", despues["caras_degeneradas"],
                              f"quedan {despues['caras_degeneradas']} caras de área cero que no se pudieron resolver "
                              f"sin mover vértices."))
    if despues["aristas_no_manifold"] or despues["vertices_no_manifold"]:
        hall.append(_hallazgo("no_manifold_restante", "B",
                              despues["aristas_no_manifold"] + despues["vertices_no_manifold"],
                              "quedan aristas o vértices no-manifold: cada programa los lee distinto."))
    if despues["triangulos"] > u.max_triangulos:
        hall.append(_hallazgo("demasiados_triangulos", "B", despues["triangulos"],
                              f"{despues['triangulos']:,} triángulos, más que el tope de {u.max_triangulos:,}: "
                              f"simplificar antes de diseñar."))
    if despues["componentes"] > 1:
        hall.append(_hallazgo("varios_pedazos", "D", despues["componentes"],
                              f"quedan {despues['componentes']} pedazos de más de {100 * u.miga_fraccion:g} % de las "
                              f"caras: entre dos pedazos no hay geodésica, el margen no puede cruzar de uno a otro."))
    if despues.get("asas"):
        hall.append(_hallazgo("asas", "D", despues["asas"],
                              f"la superficie tiene {despues['asas']} asas (característica de Euler {despues['euler']}, "
                              f"con {despues['bordes_exteriores'] + despues['agujeros']} lazos de borde). En una arcada "
                              f"suelen ser túneles bajo un punto de contacto; un troquel o una corona no deberían "
                              f"tener ninguna."))
    if despues["vertices_cosibles"]:
        hall.append(_hallazgo("bordes_cosibles", "D", despues["vertices_cosibles"],
                              f"{despues['vertices_cosibles']} vértices de borde a menos de {u.costura_mm * 1000:g} µm "
                              f"de otro borde: se podrían coser, pero coser mueve vértices y no se hace solo."))
    ai = despues.get("autointersecciones")
    if ai and ai["pares"]:
        hall.append(_hallazgo("autointersecciones", "C" if ai["en_margen"] else "D", ai["pares"],
                              f"{'al menos ' if not ai['completo'] else ''}{ai['pares']} pares de caras que se "
                              f"cruzan ({ai['caras']} caras"
                              + (f", {ai['en_margen']} junto al margen" if ai["en_margen"] else "")
                              + "): no se arreglan sin mover vértices."))
    o = despues["orientacion"]
    if not o.get("determinada"):
        hall.append(_hallazgo("orientacion_dudosa", "D", 0,
                              f"orientación dudosa: {o.get('motivo', '')}. La dirección oclusal no sale de la malla; "
                              f"la da el muñón o el antagonista."))
    elif o.get("normales_afuera") is False:
        hall.append(_hallazgo("abierta_al_reves", "C", 1,
                              "las normales apuntan hacia el tejido (el área vectorial va a apical): el escaneo "
                              "abierto está al revés. Contactos y oclusión saldrían con el signo cambiado; no se da "
                              "vuelta solo porque en una malla abierta esto es una inferencia, no una medida."))

    # LA COMPROBACIÓN QUE SOSTIENE «SIN EROSIONAR EL BORDE»: ningún vértice de entrada se movió ni desapareció, salvo
    # los de las migas quitadas. Se mide, no se supone; con margen, también sólo en la zona del margen.
    from scipy.spatial import cKDTree
    d_todos = cKDTree(Vt).query(V0)[0]
    # Los vértices de las migas y los aislados no están: se excluyen SÓLO si su posición es exactamente la de uno
    # quitado. Cualquier otro que falte, o que esté corrido, aparece acá.
    quitados = np.vstack(quitados)
    quitado = np.zeros(len(V0), bool)
    if len(quitados):
        quitado = (d_todos > 0) & (cKDTree(quitados).query(V0)[0] == 0)
    rep["vertices_quitados"] = int(len(quitados))
    rep["desplazamiento_max_mm"] = float(d_todos[~quitado].max()) if (~quitado).any() else 0.0
    if margen is not None:
        dm0 = _distancia_al_margen(V0, margen, u.radio_margen_mm)
        zona = dm0 <= u.radio_margen_mm
        rep["margen"] = {"vertices_en_zona": int(zona.sum()),
                         "desplazamiento_max_mm": float(d_todos[zona].max()) if zona.any() else 0.0,
                         "radio_mm": u.radio_margen_mm}
    rep.update({
        "aprueba": not any(h["nivel"] in "AB" for h in hall),
        "requiere_confirmacion": any(h["nivel"] == "C" for h in hall),
        "despues": despues, "vertices": Vt, "caras": Ft, "segundos": round(time.time() - t0, 3),
    })
    return rep


# ══ ENTRE ARCADAS ═══════════════════════════════════════════════════════════════════════════════════════════════════

def entre_arcadas(a_v, a_f, b_v, b_f, u: Umbrales = Umbrales(), alcance_mm: float = 0.5) -> dict:
    """Cuánto se mete una arcada en la otra, con la distancia con signo para escaneos ABIERTOS de `contactos`
    (número de giro generalizado sobre un parche; negativo = del lado de adentro de la otra). Se mide en los dos
    sentidos y sólo desde los vértices a menos de `alcance_mm` de un vértice de la otra: un punto metido δ está a δ de
    la superficie, así que con penetraciones más hondas que el alcance el máximo SATURA (`satura`) — y ya es más que el
    umbral. Medido en 002: con 1,6 mm eran 30 k puntos y 12 s por sentido; con 0,5, 10 k.

    LO QUE NO CUENTA COMO PENETRACIÓN: un punto con el pie de la distancia a menos de `contactos.BORDE_MM` del borde
    abierto de la otra. Ahí el signo no se sabe (la superficie termina: no se sabe si seguía por arriba o por abajo) y
    en 002 eran justamente los «0,81 mm» del primer intento, todos con el pie EN el borde y |giro| ≈ 0,1. Se informan
    aparte (`al_borde`), no se suman.

    Necesita las normales hacia afuera en las dos: por eso va DESPUÉS de sanear y de la orientación.
    """
    from scipy.spatial import cKDTree

    from contactos import BORDE_MM, GIRO_DEBIL, distancia_con_signo_abierta

    t0 = time.time()
    res = {}
    for nombre, (Pv, Pf, Ov, Of) in {"primera_en_segunda": (a_v, a_f, b_v, b_f),
                                     "segunda_en_primera": (b_v, b_f, a_v, a_f)}.items():
        Pv, Ov = np.asarray(Pv, float), np.asarray(Ov, float)
        Of, Pf = np.asarray(Of, np.int64), np.asarray(Pf, np.int64)
        idx = np.nonzero(cKDTree(Ov).query(Pv, distance_upper_bound=alcance_mm)[0] < np.inf)[0]
        if not len(idx):
            res[nombre] = {"vertices_medidos": 0, "penetracion_max_mm": 0.0, "distancia_min_mm": None,
                           "vertices_dentro": 0, "area_dentro_mm2": 0.0, "al_borde": 0, "signo_debil": 0}
            continue
        r = distancia_con_signo_abierta(Pv[idx], Ov, Of)
        al_borde = r["borde_mm"] < BORDE_MM
        dentro = (r["d"] < 0) & ~al_borde
        # área por vértice (un tercio de cada cara) para informar mm² y no «cantidad de vértices»
        ar = 0.5 * np.linalg.norm(np.cross(Pv[Pf[:, 1]] - Pv[Pf[:, 0]], Pv[Pf[:, 2]] - Pv[Pf[:, 0]]), axis=1)
        w = np.zeros(len(Pv))
        for k in range(3):
            np.add.at(w, Pf[:, k], ar / 3.0)
        res[nombre] = {"vertices_medidos": int(len(idx)),
                       "penetracion_max_mm": float(-r["d"][dentro].min()) if dentro.any() else 0.0,
                       "distancia_min_mm": float(r["d"][~al_borde].min()) if (~al_borde).any() else None,
                       "vertices_dentro": int(dentro.sum()),
                       "area_dentro_mm2": float(w[idx][dentro].sum()),
                       "al_borde": int(al_borde.sum()),
                       "signo_debil": int((np.abs(r["giro"]) <= GIRO_DEBIL).sum())}
    pen = max(x["penetracion_max_mm"] for x in res.values())
    # Los dos sentidos NO dan lo mismo y está bien: una cúspide fina que atraviesa una superficie lisa mete sus
    # vértices hondo en la otra, pero la otra casi no tiene vértices adentro de la cúspide (002: 0,48 contra 0,02 mm).
    res["penetracion_max_mm"] = pen
    res["satura"] = bool(pen >= 0.9 * alcance_mm)
    res["alcance_mm"] = alcance_mm
    res["nivel"] = "C" if pen > u.interseccion_mm else "D"
    res["texto"] = (f"las arcadas se meten {'al menos ' if res['satura'] else ''}{pen * 1000:.0f} µm una en la otra"
                    + (f", más que los {u.interseccion_mm * 1000:.0f} µm del umbral: revisar el registro de mordida "
                       f"antes de ajustar la oclusión." if pen > u.interseccion_mm else "."))
    res["segundos"] = round(time.time() - t0, 3)
    return res


def enfrentadas(o_a: dict, o_b: dict, a_v, b_v) -> dict:
    """¿La oclusal de cada arcada mira a la otra? Si no, el par está mal registrado o una está espejada."""
    if not (o_a.get("determinada") and o_b.get("determinada")):
        return {"confirma": None, "motivo": "alguna orientación es dudosa"}
    hacia = np.asarray(b_v, float).mean(0) - np.asarray(a_v, float).mean(0)
    hacia /= np.linalg.norm(hacia)
    ca, cb = float(np.asarray(o_a["oclusal"]) @ hacia), float(-np.asarray(o_b["oclusal"]) @ hacia)
    return {"confirma": bool(ca > 0 and cb > 0), "coseno_primera": round(ca, 4), "coseno_segunda": round(cb, 4),
            "oclusales_opuestas": round(float(np.asarray(o_a["oclusal"]) @ np.asarray(o_b["oclusal"])), 4)}
