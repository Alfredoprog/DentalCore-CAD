"""PUENTE: ¿el conector tiene el área que se declaró?

El conector de un puente es una cintura entre dos unidades, y es por donde se rompe: la resistencia a la flexión crece
con el área de su sección transversal. El área MÍNIMA la pide el material (y la declara quien diseña, con su fuente);
el CAD de Apex arma el conector apuntando a esa área (`BridgeConnectorConfig::for_pair_and_area`), pero lo que queda
después de fusionar, suavizar las costuras y ajustar las unidades no es lo que se apuntó. Acá se MIDE.

LA MEDIDA. Se corta la malla con planos perpendiculares al eje del conector, cada 0,1 mm, ±`BARRIDO_MM` alrededor de
su centro, y en cada plano se toma el lazo que contiene al eje (sin el resto del puente que el plano pueda cortar),
mientras el eje siga adentro del material. El área que importa es la MÍNIMA de ese tramo: ahí es donde se rompe. Se
verifica contra un cilindro de radio conocido (πr²), una cintura de revolución con la mínima en un lugar sabido, y un
conector entre dos piezas por donde el eje sale del material en las puntas (`pruebas/puente.py`).
"""
import numpy as np
from distancia import mas_cercano
import trimesh

BARRIDO_MM = 1.5
PASO_MM = 0.1


def _area(l: np.ndarray) -> float:
    return 0.5 * abs(float(np.dot(l[:, 0], np.roll(l[:, 1], 1)) - np.dot(l[:, 1], np.roll(l[:, 0], 1))))


def _contiene(l: np.ndarray, p: np.ndarray) -> bool:
    a, b = l, np.roll(l, -1, 0)
    cruza = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    dy = np.where(b[:, 1] == a[:, 1], 1e-12, b[:, 1] - a[:, 1])
    xc = a[:, 0] + (p[1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / dy
    return bool((cruza & (xc > p[0])).sum() % 2)


def area_conector(malla: trimesh.Trimesh, centro, eje, barrido_mm: float = BARRIDO_MM) -> dict:
    """La sección mínima perpendicular a `eje` en el TRAMO CONTINUO alrededor de `centro` (hasta ±`barrido_mm`):
    `minima_mm2`, dónde (`en_mm`), el tramo medido (`tramo_mm`) y cuántas secciones. Más allá de donde el eje sale del
    material ya no es el conector sino la tronera de la corona (medido en el banco: los planos sin el eje adentro
    aparecen siempre contiguos desde las puntas del barrido); si el eje no está adentro EN EL CENTRO, el conector está
    `cortado`."""
    centro, eje = np.asarray(centro, float), np.asarray(eje, float)
    eje = eje / np.linalg.norm(eje)
    ss = np.round(np.arange(-barrido_mm, barrido_mm + 1e-9, PASO_MM), 6)
    areas = []
    for s in ss:
        o = centro + s * eje
        sec = malla.section(plane_origin=o, plane_normal=eje)
        a = None
        if sec is not None:
            plano, T = sec.to_2D()
            p = trimesh.transform_points([o], np.linalg.inv(T))[0][:2]
            con = [l for l in plano.discrete if len(l) >= 3 and _contiene(l, p)]
            # el lazo más chico que contiene al eje es el contorno del conector (uno más grande sería el de otra unidad)
            a = min(_area(l) for l in con) if con else None
        areas.append(a)
    i0 = int(np.argmin(np.abs(ss)))
    if areas[i0] is None:
        return {"cortado": True, "secciones": 0}
    lo = hi = i0
    while lo > 0 and areas[lo - 1] is not None:
        lo -= 1
    while hi < len(ss) - 1 and areas[hi + 1] is not None:
        hi += 1
    k = min(range(lo, hi + 1), key=lambda i: areas[i])
    return {"minima_mm2": float(areas[k]), "en_mm": float(ss[k]), "tramo_mm": [float(ss[lo]), float(ss[hi])],
            "secciones": hi - lo + 1, "cortado": False}


def medir_conectores(malla: trimesh.Trimesh, conectores: list) -> tuple[list, list]:
    """Cada conector `{par, centro, eje, area_declarada_mm2}` medido. Devuelve (medidas, avisos). Un conector más
    angosto que lo declarado, o cortado, es un aviso que no aprueba: el puente se rompe ahí."""
    medidas, avisos = [], []
    for c in conectores:
        m = area_conector(malla, c["centro"], c["eje"])
        dec = float(c["area_declarada_mm2"])
        m = {"par": list(c["par"]), "declarada_mm2": dec, **m}
        nombre = f"{c['par'][0]}-{c['par'][1]}"
        if m["cortado"]:
            avisos.append(f"el conector {nombre} está cortado: las dos unidades no quedaron unidas por ahí.")
        elif m["minima_mm2"] < dec:
            avisos.append(f"el conector {nombre} mide {m['minima_mm2']:.1f} mm² en su parte más angosta, menos que los "
                          f"{dec:.1f} mm² declarados: el puente se puede romper ahí. Agrandar el conector.")
        medidas.append(m)
    return medidas, avisos


# (caída a lo largo del eje pasado el tramo, mm; desde cuántos radios equivalentes empieza a caer lejos del eje; en
# cuántos más llega a 0). Se prueba el primero y, si deja caras dadas vuelta que no había, los más suaves. Medido en el
# puente virtual 013 14-15-16 (conector 15-16, 7,80 → 9,09 mm²): con 0,4 queda una rendija; con 0,8, ninguna
PERFILES = ((0.4, 1.6, 0.9), (0.8, 1.6, 1.9), (1.5, 1.6, 0.9), (1.5, 2.5, 2.5))


def agrandar_conector(malla: trimesh.Trimesh, centro, eje, area_mm2: float, barrido_mm: float = BARRIDO_MM,
                      iteraciones: int = 8, fijos=None, oclusal=None) -> dict:
    """AGRANDAR EL CONECTOR hasta `area_mm2` en su parte más angosta, sin tocar el resto de las unidades.

    Cómo. Cada vértice cerca del eje del conector se aleja del eje (en el plano perpendicular: la sección crece por
    homotecia, que multiplica el área por k²) con un factor que vale k en todo el tramo que se mide como conector
    (±`barrido_mm` del centro, el mismo de `area_conector`), cae con un coseno a 1 a lo largo del eje y lejos del eje
    (`PERFILES`): lo que es cuerpo de las coronas no se mueve. Como la caída lejos del eje puede dejar la más angosta en
    otro lado, se MIDE otra vez (`area_conector`) y se corrige k (k ← k·√(objetivo/medida)·1,005); si una vuelta no
    agranda nada, se para. Si el perfil deja caras dadas vuelta que no había (`plegadas`: una rendija que la fresa no
    copia), se prueba el siguiente, más suave; queda el primero que llega sin plegadas nuevas o, si ninguno, el que llega
    con menos (y se ve en `plegadas`).

    Devuelve los vértices nuevos (mismas caras) y lo medido: antes, después, el factor, el perfil, cuánto se movió lo
    que más se movió y las plegadas antes y después. Si ya llega, no toca nada. Lo que el agrandado le hace al
    antagonista o a la encía se mide después, con lo de siempre (`antagonista_por_conector`, `base_sobre_encia`).
    `fijos`: máscara de vértices que no se mueven nunca (el intradós de los pilares: el cemento que midió «Sólido» es el
    de ese intradós). `oclusal`: si viene, el conector crece HACIA GINGIVAL: cada sección se agranda por k alrededor de
    su centro y a la vez baja r_eq·(k − 1) en la dirección gingival (perpendicular al eje), así el techo —lo que mira al
    antagonista— queda donde estaba (en un círculo, exacto) y lo que se agrega va abajo, donde la encía tiene la tronera."""
    centro, e = np.asarray(centro, float), np.asarray(eje, float)
    e = e / np.linalg.norm(e)
    if not area_mm2 > 0:
        raise ValueError("el área a la que agrandar el conector tiene que ser mayor que 0.")
    m0 = area_conector(malla, centro, e, barrido_mm)
    if m0["cortado"]:
        raise ValueError("el conector está cortado (las dos unidades no se tocan ahí): no hay sección que agrandar.")
    V0 = np.asarray(malla.vertices, float)
    F = np.asarray(malla.faces)
    pleg0 = len(plegadas(malla))
    if m0["minima_mm2"] >= area_mm2:
        return {"vertices": V0, "caras": F, "antes_mm2": m0["minima_mm2"], "despues_mm2": m0["minima_mm2"], "factor": 1.0,
                "movido_max_mm": 0.0, "plegadas": pleg0, "plegadas_antes": pleg0, "llega": True, "iteraciones": 0,
                "perfil": None}
    rel = V0 - centro
    s_ = rel @ e
    radial = rel - np.outer(s_, e)
    r = np.linalg.norm(radial, axis=1)
    r_eq = float(np.sqrt(m0["minima_mm2"] / np.pi))
    fijo = np.asarray(fijos, bool) if fijos is not None and len(fijos) == len(V0) else np.zeros(len(V0), bool)
    abajo = np.zeros(3)
    if oclusal is not None:
        o = np.asarray(oclusal, float)
        o = o - (o @ e) * e
        if np.linalg.norm(o) > 1e-6:
            abajo = -o / np.linalg.norm(o)
    mejor = None
    for perfil in PERFILES:
        caida, r_in, r_ancho = perfil
        w_s = 0.5 * (1 + np.cos(np.pi * np.clip((np.abs(s_) - barrido_mm) / caida, 0, 1)))
        w_r = np.where(r <= r_in * r_eq, 1.0,
                       0.5 * (1 + np.cos(np.pi * np.clip((r - r_in * r_eq) / (r_ancho * r_eq), 0, 1))))
        w = np.where(fijo, 0.0, w_s * w_r)
        k = float(np.sqrt(area_mm2 / m0["minima_mm2"])) * 1.005
        medida, V, n_it, previa = m0, V0, 0, m0["minima_mm2"]
        for n_it in range(1, iteraciones + 1):
            V = centro + np.outer(s_, e) + radial * (1.0 + (k - 1.0) * w)[:, None] + np.outer((k - 1.0) * r_eq * w, abajo)
            medida = area_conector(trimesh.Trimesh(V, F, process=False), centro, e, barrido_mm)
            if medida["cortado"] or medida["minima_mm2"] >= area_mm2 or medida["minima_mm2"] <= previa * 1.001:
                break
            previa = medida["minima_mm2"]
            k *= float(np.sqrt(area_mm2 / medida["minima_mm2"])) * 1.005
        llega = bool(not medida["cortado"] and medida["minima_mm2"] >= area_mm2)
        pl = len(plegadas(trimesh.Trimesh(V, F, process=False)))
        r_ = {"vertices": V, "caras": F, "antes_mm2": m0["minima_mm2"],
              "despues_mm2": None if medida["cortado"] else medida["minima_mm2"], "factor": round(k, 4),
              "movido_max_mm": float(np.linalg.norm(V - V0, axis=1).max()), "plegadas": pl, "plegadas_antes": pleg0,
              "llega": llega, "iteraciones": n_it, "perfil": list(perfil)}
        if llega and pl <= pleg0:
            return r_
        if mejor is None or (llega, -pl) > (mejor["llega"], -mejor["plegadas"]):
            mejor = r_
    return mejor


RADIO_CONECTOR_MM = 3.0


def antagonista_por_conector(V: np.ndarray, distancias_mm: np.ndarray, conectores: list,
                             radio_mm: float = RADIO_CONECTOR_MM) -> list:
    """Cuánto se mete en el antagonista la zona de cada conector: el peor vértice a menos de `radio_mm` de su centro
    (`distancias_mm` con signo, por vértice, de `contactos.medir`; negativo = adentro). Es lo que hay que bajarlo:
    el conector se mueve entero por el eje (`center_offset`), así que su techo baja lo mismo."""
    out = []
    for c in conectores:
        cerca = np.linalg.norm(np.asarray(V, float) - np.asarray(c["centro"], float), axis=1) < radio_mm
        out.append(float(max(0.0, -float(np.min(distancias_mm[cerca])))) if cerca.any() else 0.0)
    return out


PLEGADA_COS = -0.965   # caras a más de ~165°: el `folded_edges` de la auditoría de Apex (`inspect_cam`)
EN_LA_SUPERFICIE_MM = 0.03


def plegadas(malla: trimesh.Trimesh) -> np.ndarray:
    """El punto medio de cada arista plegada: dos caras vecinas casi opuestas, una rendija que la fresa no copia."""
    adj = malla.face_adjacency
    if not len(adj):
        return np.zeros((0, 3))
    n = malla.face_normals
    k = np.einsum("ij,ij->i", n[adj[:, 0]], n[adj[:, 1]]) < PLEGADA_COS
    return malla.vertices[malla.face_adjacency_edges[k]].mean(axis=1)


def rendijas_por_conector(malla: trimesh.Trimesh, conectores: list, pilares: tuple = (),
                          radio_mm: float = RADIO_CONECTOR_MM) -> list:
    """Las rendijas a menos de `radio_mm` del centro de cada conector, separadas por origen: `nuevas` (las agregó la
    fusión) y `de_pilares` (están sobre la superficie de la cáscara de un pilar, a menos de `EN_LA_SUPERFICIE_MM`: las
    traía de «Sólido»; medido en 012, las 17 del puente estaban sobre la cáscara del 14 y ninguna en el tubo)."""
    pts = plegadas(malla)
    heredada = np.zeros(len(pts), bool)
    if len(pts):
        for p in pilares:
            heredada |= mas_cercano(p, pts, hasta=EN_LA_SUPERFICIE_MM)[1] < EN_LA_SUPERFICIE_MM
    out = []
    for c in conectores:
        cerca = np.linalg.norm(pts - np.asarray(c["centro"], float), axis=1) < radio_mm
        out.append({"nuevas": int((cerca & ~heredada).sum()), "de_pilares": int((cerca & heredada).sum()),
                    # dónde: para marcarlas en la pantalla (y para saber si caen en el tubo, en el intradós o en el borde)
                    "puntos_nuevas": np.round(pts[cerca & ~heredada][:20], 3).tolist()})
    return out


def base_sobre_encia(V: np.ndarray, F: np.ndarray, encia_v: np.ndarray, encia_f: np.ndarray, eje, centro,
                     hueco_mm: float, separacion_mm: float, margen_vecino_mm: float = 1.5) -> tuple[dict, list]:
    """La base del póntico contra la encía: los vértices a más de `margen_vecino_mm` de los vecinos (por la arcada, desde
    `centro`) y que miran a la encía (normal·eje < −0,2). Distancia con signo de `contactos.medir` (sabe medir contra un
    escaneo abierto; negativo = adentro). Lo demás del póntico (el contorno contra el vecino) es de «Oclusión».
    Devuelve (medidas, avisos): se mete más de lo que se pidió comprimir (+50 µm) → aviso; la separación mediana lejos
    de la pedida (±50 µm) → aviso."""
    from contactos import medir

    m = trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=False)
    eje = np.asarray(eje, float) / np.linalg.norm(eje)
    P = m.vertices - np.asarray(centro, float)
    lat = P - np.outer(P @ eje, eje)
    base = (np.linalg.norm(lat, axis=1) < hueco_mm / 2 - margen_vecino_mm) & (m.vertex_normals @ eje < -0.2)
    if not base.any():
        return {"vertices_base": 0}, ["no se encontró la base del póntico mirando a la encía: ¿el eje está al revés?"]
    d = np.asarray(medir(m.vertices, m.faces, encia_v, encia_f).distancias_mm)
    cerca = base & (np.abs(d) < 1.5)
    med = {"vertices_base": int(base.sum()), "penetracion_max_mm": float(max(0.0, -d[base].min())),
           "adentro_pct": float(100 * (d[base] < -max(0.0, -separacion_mm) - 0.05).mean()),
           "separacion_mediana_mm": float(np.median(d[cerca])) if cerca.any() else None,
           "separacion_p10_mm": float(np.percentile(d[cerca], 10)) if cerca.any() else None,
           "separacion_declarada_mm": float(separacion_mm)}
    avisos = []
    tope = max(0.0, -separacion_mm) + 0.05
    if med["penetracion_max_mm"] > tope:
        avisos.append(f"la base del póntico se mete {1000 * med['penetracion_max_mm']:.0f} µm en la encía "
                      f"({med['adentro_pct']:.1f} % de la base), más que los {1000 * max(0.0, -separacion_mm):.0f} µm "
                      f"que se pidió comprimir: isquemia del tejido. Volver a adaptar o retocar ahí.")
    if med["separacion_mediana_mm"] is None:
        avisos.append("la base del póntico no quedó cerca de la encía (a más de 1,5 mm): no apoya.")
    elif abs(med["separacion_mediana_mm"] - separacion_mm) > 0.05:
        avisos.append(f"la base quedó a {1000 * med['separacion_mediana_mm']:.0f} µm de la encía (mediana), no a los "
                      f"{1000 * separacion_mm:.0f} µm pedidos.")
    return med, avisos


def adaptar_base(V: np.ndarray, F: np.ndarray, encia_v: np.ndarray, encia_f: np.ndarray, eje, centro, hueco_mm: float,
                 separacion_mm: float, banda_mm: float = 2.0, margen_vecino_mm: float = 1.5, vueltas: int = 20) -> np.ndarray:
    """La base del póntico llevada a `separacion_mm` de la encía (negativo = la comprime: el póntico ovoide, que se mete
    en el reborde preparado). La base es la misma que mide `base_sobre_encia` (lejos de los vecinos, mirando a la encía);
    cada vértice se mueve a lo largo del eje lo que le falta según su distancia con signo a la encía (el signo, por la
    normal del triángulo más cercano: la encía mira hacia la boca), en varias vueltas (en un reborde inclinado la distancia no es vertical). Lo demás se mueve con la base y se desvanece: hacia
    oclusal en `banda_mm` y hacia los vecinos en `margen_vecino_mm` (el contacto y la cara oclusal no se tocan).
    Devuelve los vértices nuevos (las caras no cambian)."""
    from scipy.spatial import cKDTree

    V = np.asarray(V, float).copy()
    F = np.asarray(F, np.int64)
    eje = np.asarray(eje, float) / np.linalg.norm(eje)
    m = trimesh.Trimesh(V, F, process=False)
    P = V - np.asarray(centro, float)
    lat = np.linalg.norm(P - np.outer(P @ eje, eje), axis=1)
    base = (lat < hueco_mm / 2 - margen_vecino_mm) & (m.vertex_normals @ eje < -0.2)
    if not base.any():
        raise ValueError("no se encontró la base del póntico mirando a la encía: ¿el eje está al revés?")
    h = V @ eje
    plano = np.linalg.svd(np.eye(3) - np.outer(eje, eje))[0][:, :2]
    ib = np.flatnonzero(base)
    arbol = cKDTree(V[ib] @ plano)
    banda = h <= h[ib].max() + banda_mm
    k = min(8, len(ib))
    dd, jj = arbol.query(V[banda] @ plano, k=k)
    dd, jj = np.atleast_2d(dd), np.atleast_2d(jj)
    peso = 1.0 / np.maximum(dd, 0.05) ** 2
    peso /= peso.sum(1, keepdims=True)
    # cuánto sigue a la base: 1 en la base, 0 a `banda_mm` por encima de su base más cercana y junto a los vecinos
    sobre = h[banda] - (h[ib][jj] * peso).sum(1)
    w = np.clip(1 - sobre / banda_mm, 0, 1)
    wl = np.clip((hueco_mm / 2 - lat[banda]) / margen_vecino_mm, 0, 1)
    w = w * w * (3 - 2 * w) * (wl * wl * (3 - 2 * wl))
    w[np.isin(np.flatnonzero(banda), ib)] = 1.0
    encia = trimesh.Trimesh(np.asarray(encia_v, float), np.asarray(encia_f), process=False)
    V0 = V.copy()
    en_banda = np.flatnonzero(banda)
    propia = np.searchsorted(ib, en_banda)
    es_base = np.isin(en_banda, ib)
    delta = np.zeros(len(ib))
    for _ in range(vueltas):
        q, d, tri = mas_cercano(encia, V[ib])
        nt = encia.face_normals[tri]
        d = d * np.sign(np.einsum("ij,ij->i", V[ib] - q, nt) + 1e-12)   # < 0: adentro
        falta = d - separacion_mm                     # > 0: está lejos, hay que bajarla
        if np.abs(falta).max() < 0.01:
            break
        # moverse a lo largo del eje cambia la distancia en |n·eje| (en la vertiente, poco): el paso lo compensa, con tope
        delta += np.clip(falta / np.maximum(np.abs(nt @ eje), 0.3), -1.0, 1.0)
        mueve = (delta[jj] * peso).sum(1)
        mueve[es_base] = delta[propia[es_base]]
        V[banda] = V0[banda] - eje * (w * mueve)[:, None]
    return V


def espesor_del_puente(V: np.ndarray, pilares: list, espesor_minimo_mm: float, rampa_mm: float, oclusal=None,
                       incremento_oclusal_mm: float = 0.0, nombres=None) -> tuple[dict, list]:
    """El espesor del puente FUSIONADO: de cada vértice de su cara externa al intradós más cercano de cualquier pilar.

    Entre dos pilares contiguos, separarlos (`contacto_pilares`) adelgaza la pared que mira al vecino, y esa pared
    queda adentro del conector cuando se fusiona: medida pilar por pilar no aprueba (013 virtual, 16-17 con 1,0 mm:
    894 µm en 62 puntos) aunque el puente no la tenga. Medido sobre el fusionado, lo que quedó adentro ya no es cara.
    `pilares`: [(posiciones, externos, indices)] de cada cáscara; su intradós son las caras con los tres vértices
    internos y su borde es el margen; `nombres`, cómo se llama cada pilar en los avisos (el fdi). Igual que `medir_solido`: lejos del margen (rampa + 0,5 mm) y, si se da `oclusal`,
    `incremento_oclusal_mm` más en el tercio oclusal de cada pilar. Los vértices del propio intradós no cuentan."""
    from scipy.spatial import cKDTree

    PV, PF, marg, dueno, off = [], [], [], [], 0
    for k, (P, ext, Fp) in enumerate(pilares):
        P, ext, Fp = np.asarray(P, float), np.asarray(ext, bool), np.asarray(Fp, np.int64).reshape(-1, 3)
        Fi = Fp[(~ext)[Fp].all(1)]
        if not len(Fi):
            continue
        e = np.sort(np.vstack([Fi[:, [0, 1]], Fi[:, [1, 2]], Fi[:, [2, 0]]]), axis=1)
        u, c = np.unique(e, axis=0, return_counts=True)
        marg.append(P[np.unique(u[c == 1])])
        PV.append(P); PF.append(Fi + off); dueno.append(np.full(len(Fi), k)); off += len(P)
    if not PV:
        return {"no_corre": "los pilares llegaron sin intradós marcado"}, []
    nombre = (lambda k: nombres[k]) if nombres and len(nombres) == len(pilares) else (lambda k: k + 1)
    intra = trimesh.Trimesh(np.vstack(PV), np.vstack(PF), process=False)
    dueno, M = np.concatenate(dueno), np.vstack(marg)
    V = np.asarray(V, float)
    req_max = espesor_minimo_mm + incremento_oclusal_mm
    # el más cercano exacto sólo donde puede quedar por debajo: la distancia a un vértice acota la exacta por arriba
    d_v = cKDTree(intra.vertices[np.unique(intra.faces)]).query(V)[0]
    lejos = cKDTree(M).query(V)[0] > rampa_mm + 0.5
    cand = np.nonzero(lejos & (d_v > 1e-3) & (d_v < req_max + 0.5))[0]
    if not len(cand):
        return {"declarado_mm": espesor_minimo_mm, "min_mm": None, "bajo_minimo": 0, "puntos": 0}, []
    _, d, tri = mas_cercano(intra, V[cand])
    quedan = d > 1e-3
    cand, d, k_de = cand[quedan], d[quedan], dueno[tri[quedan]]
    req = np.full(len(cand), espesor_minimo_mm)
    if oclusal is not None and incremento_oclusal_mm > 0:
        ax = np.asarray(oclusal, float) / np.linalg.norm(oclusal)
        z = V[cand] @ ax
        for k in np.unique(k_de):
            s = k_de == k
            z0, z1 = float((marg[k] @ ax).mean()), float(z[s].max())
            req[s] += incremento_oclusal_mm * (z[s] > z0 + 2 * (z1 - z0) / 3)
    bajo = d < req - 0.01
    cotas = {"declarado_mm": espesor_minimo_mm, "incremento_oclusal_mm": incremento_oclusal_mm,
             "min_mm": float(d.min()), "bajo_minimo": int(bajo.sum()), "puntos": int(len(cand)),
             "por_pilar": [{"pilar": nombre(int(k)), "min_mm": float(d[k_de == k].min()), "bajo_minimo": int(bajo[k_de == k].sum())}
                           for k in np.unique(k_de)]}
    if bajo.any():
        # dónde (hasta 20): para marcarlos y saber si es el conector, la tronera o una pared, y a qué distancia del margen
        ib = np.nonzero(bajo)[0][np.argsort(d[bajo])][:20]
        cotas["bajo_donde"] = {"puntos": np.round(V[cand[ib]], 3).tolist(), "espesor_mm": np.round(d[ib], 3).tolist(),
                               "al_margen_mm": np.round(cKDTree(M).query(V[cand[ib]])[0], 2).tolist(),
                               "pilar": [nombre(int(k)) for k in k_de[ib]]}
    avisos = [f"el espesor del puente baja a {1000 * d[k_de == k].min():.0f} µm en {int(bajo[k_de == k].sum())} puntos "
              f"junto al pilar {nombre(int(k))}, por debajo del mínimo del material: se rompe o no se puede fresar ahí."
              for k in np.unique(k_de) if bajo[k_de == k].any()]
    return cotas, avisos


INTRADOS_QUIETO_MM = 0.005   # lo mismo que `medir_puente` le exige a la fusión: el cemento que midió «Sólido» sigue valiendo


def cavidad_del_pilar(V, F, E):
    """El hueco del muñón de un pilar: su intradós (las caras con los tres vértices en el intradós, `E` = 0) dado vuelta
    (las normales miran al material) y cerrado en el borde con un abanico por cada lazo. Es el lugar del diente tallado:
    ninguna corona vecina puede ocuparlo."""
    E = np.asarray(E, bool)
    Fi = np.asarray(F, np.int64)[~E[F].any(1)][:, ::-1]
    if not len(Fi):
        return None
    dirigidas = np.concatenate([Fi[:, [0, 1]], Fi[:, [1, 2]], Fi[:, [2, 0]]])
    ordenadas = np.sort(dirigidas, 1)
    _, inv, cuenta = np.unique(ordenadas, axis=0, return_inverse=True, return_counts=True)
    borde = dirigidas[cuenta[inv.ravel()] == 1]
    usados = np.unique(np.r_[Fi.ravel(), borde.ravel()])
    nuevo = -np.ones(len(V), np.int64); nuevo[usados] = np.arange(len(usados))
    P, Fi, borde = np.asarray(V, float)[usados], nuevo[Fi], nuevo[borde]
    if len(borde):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        n = len(P)
        _, lazo = connected_components(coo_matrix((np.ones(len(borde)), (borde[:, 0], borde[:, 1])), shape=(n, n)), directed=False)
        tapas, centros = [], []
        for k, l in enumerate(np.unique(lazo[borde[:, 0]])):
            e = borde[lazo[borde[:, 0]] == l]
            centros.append(P[np.unique(e)].mean(0))
            tapas.append(np.c_[e[:, 1], e[:, 0], np.full(len(e), n + k)])
        P, Fi = np.r_[P, np.asarray(centros)], np.r_[Fi, np.concatenate(tapas)]
    return P, Fi


SOLDADURA_FUSION_MM = 1e-4   # la fusión del puente suelda vértices más cerca que esto: 1e-4 al abrir el disco del conector,
                             # 1e-5 en la costura (`weld_vertices_preserve_watertight` en connector.rs)


def separar_coincidentes(V, F, tol=SOLDADURA_FUSION_MM):
    """Una unión booleana deja, donde las dos superficies se tocan en un punto (pellizco), dos vértices DISTINTOS en el
    mismo lugar: la malla es correcta, pero la fusión del puente suelda todo lo que está a menos de `tol` y ahí arma
    aristas no-manifold (015 anatómico: 17 pares a 0 µm → 15 aristas no-manifold en la costura del conector 15-16, la
    fusión cae a vóxeles; separados sólo 0,05 µm, el disco del conector —que suelda a 0,1 µm— no se podía abrir).
    La soldadura agrupa por celdas de `tol`, así que dos puntos hasta √3·`tol` aparte pueden caer juntos: se separan
    hasta que ningún par quede a menos de 3·`tol`. Cada copia de un par se corre alejándose de la otra, en la dirección
    que va del centro del anillo de vecinos de la otra al de la suya (cada una sobre su hoja; corriendo cada una hacia
    su propio anillo, 015 quedaba con una arista de 4 caras). Devuelve las posiciones nuevas, cuántos vértices se
    corrieron, lo máximo que se corrió uno (mm) y cuántos pares quedan."""
    from scipy.spatial import cKDTree
    V = np.array(V, float)
    F = np.asarray(F, np.int64)
    nb = [[] for _ in range(len(V))]
    for a_, b_ in np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]):
        nb[a_].append(b_); nb[b_].append(a_)
    original = V.copy()
    lejos = 3 * tol
    corridos = set()
    for _ in range(6):
        pares = cKDTree(V).query_pairs(lejos, output_type="ndarray")
        if not len(pares):
            break
        for i, j in pares:
            d = V[nb[i]].mean(0) - V[nb[j]].mean(0)
            n = np.linalg.norm(d)
            if n < 1e-12:
                d = V[i] - V[j]; n = np.linalg.norm(d)
            if n < 1e-12:
                continue
            V[i] += d / n * lejos
            V[j] -= d / n * lejos
            corridos.update((int(i), int(j)))
    quedan = len(cKDTree(V).query_pairs(lejos, output_type="ndarray"))
    movido = float(np.linalg.norm(V - original, axis=1).max()) if corridos else 0.0
    return V, len(corridos), movido, quedan


def unir_pilares(Va, Fa, Ea, Vb, Fb, Eb, fresa_mm=None) -> dict:
    """Une dos pilares contiguos que se meten uno en el otro (unión booleana exacta, `manifold3d`, Apache-2.0).

    Por qué: cuando los márgenes de dos pilares contiguos quedan más cerca que dos espesores del material, sus cáscaras
    se solapan DENTRO de la rampa (013 virtual, 14-16-17 con 1,0 mm: 577 µm en 16,5 mm²). Separarlas ahí movería el
    cierre, y la fusión de puente no une volúmenes metidos uno en otro (cae a vóxeles y mueve el intradós 153–490 µm).
    La unión booleana sí: lo que no toca la intersección queda con sus mismos vértices.

    Con los márgenes tan cerca, la rampa de uno puede entrar en el hueco del muñón del otro (013 virtual: el 17 en el 16,
    319 µm): ahí está el diente tallado, así que a la unión se le restan los dos huecos (`cavidad_del_pilar`) y la pared
    del vecino queda recortada justo donde chocaba (`recortado_mm3`). Si los dos huecos se tocan (dos muñones en el
    mismo lugar) se niega.

    Se mide, no se cree: cada vértice del intradós de los dos (`E` = 0) se busca en la unión; si alguno se movió más de
    INTRADOS_QUIETO_MM se niega. Sin solape no hay nada que unir: es el camino del conector. Devuelve la unión con sus `externos` (0 = vértice de un intradós), estanca, el
    volumen del solape y el conector entre los dos para medirlo como cualquier otro (`medir_conectores`): centro = el de
    la intersección, eje = de un centroide al otro.
    """
    import manifold3d as mf
    from scipy.spatial import cKDTree

    def solido(V, F, cual):
        try:
            return mf.Manifold(mf.Mesh(vert_properties=np.ascontiguousarray(V, np.float32),
                                       tri_verts=np.ascontiguousarray(F, np.uint32)))
        except mf.ManifoldError as e:
            raise ValueError(f"el pilar {cual} no es un sólido cerrado y orientado ({e}): no se puede unir.") from None

    A, B = solido(Va, Fa, "de un lado"), solido(Vb, Fb, "del otro")
    inter = A ^ B
    solape = float(inter.volume())
    if inter.is_empty() or solape < 1e-6:
        return {"aprueba": False, "solape_mm3": 0.0,
                "avisos": ["los dos pilares no se solapan: no hay nada que unir, va el conector entre ellos."]}
    huecos = []
    for cual, (V_, F_, E_) in (("primero", (Va, Fa, Ea)), ("segundo", (Vb, Fb, Eb))):
        c = cavidad_del_pilar(V_, F_, E_)
        if c is not None:
            huecos.append(solido(*c, f"(el hueco del muñón del {cual})"))
    if len(huecos) == 2 and (huecos[0] ^ huecos[1]).volume() > 1e-6:
        return {"aprueba": False, "solape_mm3": solape,
                "avisos": ["los huecos de los dos muñones se tocan: los dos dientes tallados ocupan el mismo lugar; "
                           "revisar los márgenes y el escaneo, no se puede unir."]}
    juntos = A + B
    union = juntos
    for h in huecos:
        union = union - h
    recortado = float(juntos.volume() - union.volume())
    u = union.to_mesh()
    V = np.asarray(u.vert_properties, float)[:, :3]
    F = np.asarray(u.tri_verts, np.int64).reshape(-1, 3)
    V, separados, separado_mm, quedan = separar_coincidentes(V, F)
    unida = trimesh.Trimesh(V, F, process=False)
    # migas: donde las dos superficies casi se tocan la booleana deja sólidos sueltos de milésimas de mm³ (015 anatómico:
    # 404 mm³ + cuatro ≤ 0,003). Ninguna fresa talla algo más chico que su propia punta: con la fresa declarada (su
    # diámetro viene con la fuente del material) se descarta todo sólido suelto de menos volumen que la esfera de ese
    # diámetro, y se informa. Sin fresa no se descarta nada (y más de un pedazo se niega abajo).
    descartado = []
    if fresa_mm:
        etiqueta = trimesh.graph.connected_component_labels(unida.face_adjacency, node_count=len(F))
        minimo = np.pi / 6 * float(fresa_mm) ** 3
        principal = None
        vol = {}
        for k in np.unique(etiqueta):
            vol[k] = float(trimesh.Trimesh(V, F[etiqueta == k], process=False).volume)
        principal = max(vol, key=vol.get)
        tirar = [k for k, v in vol.items() if 0 < v < minimo and k != principal]
        if tirar:
            descartado = sorted((vol[k] for k in tirar), reverse=True)
            F = F[~np.isin(etiqueta, tirar)]
            usados = np.unique(F)
            nuevo = -np.ones(len(V), np.int64); nuevo[usados] = np.arange(len(usados))
            V, F = V[usados], nuevo[F]
            unida = trimesh.Trimesh(V, F, process=False)
    arbol = cKDTree(V)
    intrados, avisos = [], []
    externos = np.ones(len(V), bool)
    for cual, (P, E) in (("primero", (Va, Ea)), ("segundo", (Vb, Eb))):
        Q = np.asarray(P, float)[~np.asarray(E, bool)]
        if not len(Q):
            intrados.append({"pilar": cual, "no_corre": "llegó sin intradós marcado"}); avisos.append(
                f"el pilar {cual} llegó sin intradós marcado: no se puede verificar que la unión no lo toque."); continue
        d, i = arbol.query(Q)
        externos[i[d <= INTRADOS_QUIETO_MM]] = False
        intrados.append({"pilar": cual, "movido_max_mm": float(d.max()), "conservado_pct": float(100 * (d < 1e-5).mean())})
        if d.max() > INTRADOS_QUIETO_MM:
            avisos.append(f"la unión movió el intradós del pilar {cual} hasta {1000 * d.max():.0f} µm: el cemento que "
                          f"midió «Sólido» ya no vale. No unir: revisar los dos pilares.")
    if not unida.is_watertight:
        avisos.append("la unión no quedó estanca: no se puede fabricar.")
    # pedazos = superficies cerradas con volumen positivo; una con volumen negativo es un hueco adentro de otra (la
    # cáscara analítica: esfera + cavidad), no un pedazo suelto
    piezas = [x for x in unida.split(only_watertight=False) if float(x.volume) > 0]
    if len(piezas) > 1:
        vols = sorted((float(x.volume) for x in piezas), reverse=True)
        avisos.append(f"la unión quedó en {len(piezas)} pedazos ({', '.join(f'{v:.3f}' for v in vols[:4])} mm³): el puente "
                      f"saldría con piezas sueltas.")
    if quedan:
        avisos.append(f"quedan {quedan} pares de vértices de la unión a menos de {3 * SOLDADURA_FUSION_MM * 1000:.2f} µm: la "
                      f"fusión del puente los soldaría y armaría aristas no-manifold.")
    vi = np.asarray(inter.to_mesh().vert_properties, float)[:, :3]
    ca, cb = trimesh.Trimesh(Va, Fa, process=False).center_mass, trimesh.Trimesh(Vb, Fb, process=False).center_mass
    eje = (cb - ca) / (np.linalg.norm(cb - ca) + 1e-12)
    return {"aprueba": not avisos, "avisos": avisos, "posiciones": V.ravel().tolist(), "indices": F.ravel().tolist(),
            "externos": externos.astype(int).tolist(), "estanca": bool(unida.is_watertight), "solape_mm3": solape,
            "recortado_mm3": recortado, "pedazos": len(piezas),
            "migas": {"descartadas": len(descartado), "mm3": descartado[:6], "fresa_mm": fresa_mm}, "separados": {"vertices": separados, "max_mm": separado_mm},
            "intrados": intrados, "conector": {"centro": vi.mean(0).tolist(), "eje": eje.tolist()},
            "procedencia": {"modulo": "Motor/puente.py · unir_pilares", "union": "manifold3d (Apache-2.0)",
                            "intrados_quieto_mm": INTRADOS_QUIETO_MM}}
