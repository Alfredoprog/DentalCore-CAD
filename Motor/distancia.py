"""El punto más cercano de una malla, EXACTO y rápido: lo mismo que `trimesh.proximity.closest_point` (punto, distancia,
triángulo), sin su bucle en Python por punto.

Por qué existe: `closest_point` arma los candidatos de cada punto con un árbol R y los ordena uno por uno (125 000
`argsort` en una sola encía del puente); el 82 % del tiempo de `encia_puente.disenar` era eso (13/12).

Cómo: los triángulos se ordenan en un árbol KD por su baricentro. Para cada punto, la distancia exacta a los triángulos
de sus 8 baricentros más cercanos da una cota d (regiones de Voronoi del triángulo, vectorizado). Un triángulo cuyo
baricentro está a más de d + ρ (ρ: lo más lejos que un vértice queda de su baricentro) está a más de d: se miran todos
los que están adentro de esa bola, y nada más. Los triángulos van en clases de tamaño, cada una con su árbol y su ρ: si no, un solo triángulo largo (un parche
por orejas, una zona rala del escaneo, un plano de la encía) aflojaría la cota de todos.

Si está compilado el núcleo Rust (`Geometria`, `cargo build --release --lib`), el triángulo lo elige su árbol de cajas
(14/12): descarta grupos enteros por su caja; la distancia del que elige es la cota, y todos los triángulos cuya caja
cae adentro se miden exactos en doble precisión (ahí mismo, en Rust, en varios hilos). Sin la biblioteca (o con
`DC_SIN_NATIVO`), el camino de abajo, en Python."""
import numpy as np

K_INICIAL = 8
TANDA = 5000
LIMITE_PARES = 2_000_000


def punto_en_triangulo(P, A, B, C):
    """El punto más cercano de cada triángulo (A, B, C) a su P (filas parejas): proyección al plano y recorte contra las
    siete regiones (cara, tres aristas, tres vértices). Ericson, «Real-Time Collision Detection», 5.1.5."""
    ab, ac, ap = B - A, C - A, P - A
    d1, d2 = np.einsum("ij,ij->i", ab, ap), np.einsum("ij,ij->i", ac, ap)
    bp = P - B
    d3, d4 = np.einsum("ij,ij->i", ab, bp), np.einsum("ij,ij->i", ac, bp)
    cp = P - C
    d5, d6 = np.einsum("ij,ij->i", ab, cp), np.einsum("ij,ij->i", ac, cp)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    den = np.where(np.abs(va + vb + vc) > 1e-30, va + vb + vc, 1e-30)
    Q = A + ab * (vb / den)[:, None] + ac * (vc / den)[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        e = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
        Q = np.where(e[:, None], A + ab * (d1 / (d1 - d3))[:, None], Q)
        e = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
        Q = np.where(e[:, None], A + ac * (d2 / (d2 - d6))[:, None], Q)
        e = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
        Q = np.where(e[:, None], B + (C - B) * ((d4 - d3) / ((d4 - d3) + (d5 - d6)))[:, None], Q)
    Q = np.where(((d1 <= 0) & (d2 <= 0))[:, None], A, Q)
    Q = np.where(((d3 >= 0) & (d4 <= d3))[:, None], B, Q)
    Q = np.where(((d6 >= 0) & (d5 <= d6))[:, None], C, Q)
    return Q


def _arboles(V, F):
    """Los triángulos partidos por tamaño, cada clase con su árbol de baricentros y su ρ por triángulo."""
    from scipy.spatial import cKDTree
    T = V[F]
    c = T.mean(axis=1)
    r = np.sqrt(((T - c[:, None]) ** 2).sum(axis=2).max(axis=1))
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.linalg.norm(n, axis=1)
    n = np.where(ln[:, None] > 1e-30, n / np.maximum(ln, 1e-30)[:, None], 0.0)
    # clases de tamaño: hasta 1,5 × la mediana, y de ahí cada una 1,5 veces la anterior (una malla de la encía mezcla
    # triángulos de 0,1 mm con planos de 10: con un solo ρ, la bola de cada punto abarcaba media malla). Con ×3 la bola
    # de un punto a 2 mm de un escaneo denso traía ~240 baricentros; con ×1,5, ~145 (la cubeta del 469, 14/12)
    med = max(float(np.median(r)), 1e-12)
    clase = np.maximum(0, np.ceil(np.log(np.maximum(r, 1e-300) / (1.5 * med)) / np.log(1.5))).astype(int)
    grupos = []
    for k in np.unique(clase):
        sel = np.nonzero(clase == k)[0]
        grupos.append((sel, cKDTree(c[sel]), c[sel], r[sel], n[sel]))
    return grupos


def _exacta(V, F, P, ip, t):
    """El punto y la distancia de cada P[ip] a su triángulo t (pares)."""
    Q = punto_en_triangulo(P[ip], V[F[t, 0]], V[F[t, 1]], V[F[t, 2]])
    return Q, np.linalg.norm(P[ip] - Q, axis=1)


def _en_grupo(V, F, P, sel, arbol, c, r, nrm, hasta, cota):
    """Primero una cota: la distancia a los triángulos de los K_INICIAL baricentros más cercanos (exacta para esos, así
    que nunca menor que la verdadera). Después, todos los baricentros a menos de cota + ρ máx (los únicos que pueden
    estar más cerca), filtrados por el ρ de cada uno antes de la cuenta exacta. Con `hasta`, la bola no pasa de
    hasta + ρ máx y no hace falta la cota: exacta para los que están a menos de `hasta`; los demás quedan en infinito."""
    n = len(sel)
    rmax = float(r.max())
    d = cota.copy()                                            # lo mejor de las clases anteriores
    afuera = np.isfinite(cota)
    q = np.zeros((len(P), 3))
    t = np.zeros(len(P), np.int64)
    k = min(K_INICIAL, n)
    for i in range(0, len(P), TANDA):
        ip = np.arange(i, min(i + TANDA, len(P)))
        if not afuera[ip].all() or k == n:
            # la cota: la distancia a los triángulos de los k baricentros más cercanos. Una cota floja agranda la bola
            # de abajo con el cuadrado: con `hasta` sin cota, a 2 mm de un escaneo de 900 000 triángulos cada punto
            # miraba ~3 000 (86 s la banda del separador de una cubeta, 14/12). Entonces: primero aproximada (lejos de la
            # malla la exacta recorre medio árbol: 0,16 s contra 0,01 para 5 000 puntos adentro de una esfera), y con eso
            # de tope, la exacta, que poda y sale barata; con `hasta`, el tope es hasta + ρ máx (más lejos no importa)
            if np.isfinite(hasta):
                tope = np.full(len(ip), hasta + rmax)
            elif k == n:
                # la clase entera entra en la cuenta exacta y después no hay bola: sin tope. Con el tope del baricentro
                # más cercano, un triángulo grande con el baricentro lejos quedaba afuera aunque el punto estuviera
                # ENCIMA (la tapa del corte de una corona: 1,4 mm en vez de 0, 14/12)
                tope = np.full(len(ip), np.inf)
            else:
                da, _ = arbol.query(P[ip], k=1, eps=1.0)
                # el tope redondeado para arriba a una potencia de 2^¼: pocas consultas por tanda, a lo sumo 19 % más floja
                tope = 2.0 ** (np.ceil(4 * np.log2(np.maximum(np.asarray(da).reshape(len(ip)), 1e-9) * (1 + 1e-9))) / 4)
            ik = np.full((len(ip), k), n, np.int64)
            for u in np.unique(tope):
                mu = tope == u
                _, iu = arbol.query(P[ip[mu]], k=k, distance_upper_bound=float(u))
                ik[mu] = np.asarray(iu).reshape(int(mu.sum()), k)
            hay = ik < n                                       # sin vecino adentro del tope: queda como estaba
            ik = np.where(hay, ik, 0)
            rep = np.repeat(ip, k)
            Q, dd = _exacta(V, F, P, rep, sel[ik.ravel()])
            dd = np.where(hay, dd.reshape(len(ip), k), np.inf)
            j = np.argmin(dd, axis=1)
            dj = dd[np.arange(len(ip)), j]
            m = dj < d[ip]
            a = ip[m]
            d[a] = dj[m]
            q[a] = Q.reshape(len(ip), k, 3)[np.nonzero(m)[0], j[m]]
            t[a] = sel[ik[np.nonzero(m)[0], j[m]]]
            if k == n:
                continue
        bolas = arbol.query_ball_point(P[ip], np.minimum(d[ip], hasta) + rmax, return_sorted=False)
        largo = np.fromiter((len(b) for b in bolas), np.int64, len(bolas))
        # de a LIMITE_PARES pares punto-triángulo: lejos de la malla, la bola de un punto tiene miles (5 000 puntos a
        # 10 mm de un escaneo pedían 6,7 GB)
        corte = np.searchsorted(np.cumsum(largo), np.arange(LIMITE_PARES, largo.sum() + LIMITE_PARES, LIMITE_PARES))
        desde = 0
        for hasta_i in np.unique(np.r_[np.minimum(np.maximum(corte, 1), len(ip)), len(ip)]):
            ib = np.arange(desde, hasta_i)
            desde = hasta_i
            if not len(ib) or not largo[ib].sum():
                continue
            cand = np.concatenate([np.asarray(bolas[j], np.int64) for j in ib])
            rep = np.repeat(ip[ib], largo[ib])
            # la cota de cada triángulo: está en su plano y a menos de ρ de su baricentro, así que su distancia es al
            # menos √(h² + max(0, s − ρ)²) (h: al plano, s: del pie del punto en el plano al baricentro). Lejos de una
            # superficie casi plana, |P − c| − ρ deja pasar todo el disco de √(2·d·ρ) alrededor del pie; ésta, casi
            # nada (14/12: la cubeta del 469 pasaba 100 triángulos por punto a la cuenta exacta)
            w = P[rep] - c[cand]
            h = np.einsum("ij,ij->i", w, nrm[cand])
            s2 = np.maximum(np.einsum("ij,ij->i", w, w) - h * h, 0.0)
            g = np.maximum(np.sqrt(s2) - r[cand], 0.0)
            lim = np.minimum(d[rep], hasta)
            sirve = h * h + g * g < lim * lim
            rep, cand = rep[sirve], cand[sirve]
            if not len(rep):
                continue
            Q, dd = _exacta(V, F, P, rep, sel[cand])
            orden = np.lexsort((dd, rep))                      # por punto, la menor primero
            prim = orden[np.r_[True, rep[orden][1:] != rep[orden][:-1]]]
            a = rep[prim]
            mejor = dd[prim] < d[a]
            a, prim = a[mejor], prim[mejor]
            d[a], q[a], t[a] = dd[prim], Q[prim], sel[cand[prim]]
    return q, d, t


_LIB = None


def _nativo():
    """La biblioteca del núcleo Rust (`Geometria/src/ffi.rs`, `cargo build --release --lib`), o None si no está compilada
    (o si `DC_SIN_NATIVO` está puesto, para comparar): entonces se usa el camino en Python de abajo."""
    global _LIB
    if _LIB is None:
        import ctypes
        import os
        import sys
        _LIB = False
        nombre = {"darwin": "libdentalcore_cad_geometria.dylib", "win32": "dentalcore_cad_geometria.dll"}.get(
            sys.platform, "libdentalcore_cad_geometria.so")
        # en el repo, lo que deja `cargo build`; en la app de escritorio, al lado del Motor congelado (`Desktop/motor.spec`)
        lugares = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Geometria", "target", "release"),
                   getattr(sys, "_MEIPASS", ""), os.path.dirname(sys.executable)]
        ruta = next((os.path.join(d, nombre) for d in lugares if d and os.path.exists(os.path.join(d, nombre))), "")
        if ruta:
            try:
                lib = ctypes.CDLL(ruta)
                vp, sz = ctypes.c_void_p, ctypes.c_size_t
                lib.dc_arbol_nuevo.restype, lib.dc_arbol_nuevo.argtypes = vp, [vp, sz, vp, sz, ctypes.c_int]
                lib.dc_arbol_liberar.restype, lib.dc_arbol_liberar.argtypes = None, [vp]
                lib.dc_arbol_cercanos.restype, lib.dc_arbol_cercanos.argtypes = None, [vp, vp, sz, vp, vp, vp]
                _LIB = lib
            except (OSError, AttributeError):
                _LIB = False
    import os
    return None if (not _LIB or os.environ.get("DC_SIN_NATIVO")) else _LIB


class _ArbolNativo:
    """El árbol de cajas de una malla en el núcleo Rust, en coordenadas centradas (así las cajas en simple precisión
    pierden lo menos posible)."""

    def __init__(self, lib, V, F, cerrada=False):
        self.lib, self.c = lib, V.mean(axis=0)
        Vc = np.ascontiguousarray(V - self.c, np.float64)
        Fc = np.ascontiguousarray(F, np.int64)
        self.h = lib.dc_arbol_nuevo(Vc.ctypes.data, len(Vc), Fc.ctypes.data, len(Fc), int(bool(cerrada)))

    def cercanos(self, P):
        """(puntos, distancias, triángulos), exactos en doble precisión (ver `Geometria/src/ffi.rs`)."""
        Pc = np.ascontiguousarray(P - self.c, np.float64)
        q, d, t = np.zeros((len(Pc), 3)), np.zeros(len(Pc)), np.zeros(len(Pc), np.int64)
        self.lib.dc_arbol_cercanos(self.h, Pc.ctypes.data, len(Pc), q.ctypes.data, d.ctypes.data, t.ctypes.data)
        return q + self.c, d, t

    def __del__(self):
        if getattr(self, "h", None):
            self.lib.dc_arbol_liberar(self.h)
            self.h = None


def mas_cercano(malla, P, hasta: float = np.inf):
    """(puntos, distancias, triángulos) de cada punto de `P` a la malla: un `trimesh.Trimesh` o un par (V, F). Con un
    Trimesh, los árboles quedan en su caché (se invalidan solos si la geometría cambia). `hasta`: cuando sólo importa
    si un punto está a menos de eso (los que quedan más lejos salen a distancia infinita, sin punto ni triángulo)."""
    P = np.atleast_2d(np.asarray(P, float))
    lib = _nativo()
    if lib is not None and len(P):
        # EL ÁRBOL DE CAJAS del núcleo Rust (14/12), exacto en doble precisión. Con un Trimesh queda en su caché como
        # los árboles de abajo.
        if hasattr(malla, "vertices"):
            V, F = np.asarray(malla.vertices, float), np.asarray(malla.faces, np.int64)
            arbol = malla._cache["_distancia_nativo"] if "_distancia_nativo" in malla._cache else None
            if arbol is None:
                arbol = _ArbolNativo(lib, V, F)
                malla._cache["_distancia_nativo"] = arbol
        else:
            V, F = np.asarray(malla[0], float), np.asarray(malla[1], np.int64)
            arbol = _ArbolNativo(lib, V, F)
        if arbol.h and len(F):
            q, d, t = arbol.cercanos(P)
            lejos = d > hasta
            if lejos.any():
                q[lejos], d[lejos], t[lejos] = 0.0, np.inf, 0
            return q, d, t
    if hasattr(malla, "vertices"):
        V, F = np.asarray(malla.vertices, float), np.asarray(malla.faces, np.int64)
        grupos = malla._cache["_distancia_arboles"] if "_distancia_arboles" in malla._cache else None
        if grupos is None:
            grupos = _arboles(V, F)
            malla._cache["_distancia_arboles"] = grupos
    else:
        V, F = np.asarray(malla[0], float), np.asarray(malla[1], np.int64)
        grupos = _arboles(V, F)
    if len(P) == 0:
        return np.zeros((0, 3)), np.zeros(0), np.zeros(0, np.int64)
    q, d, t = np.zeros((len(P), 3)), np.full(len(P), np.inf), np.zeros(len(P), np.int64)
    for g in sorted(grupos, key=lambda g: -len(g[0])):        # la clase más grande primero: da la cota a las demás
        q2, d2, t2 = _en_grupo(V, F, P, *g, hasta, d)
        m = d2 < d
        q[m], d[m], t[m] = q2[m], d2[m], t2[m]
    return q, d, t


def con_signo(malla, P):
    """La distancia con signo de cada punto de `P` a la malla `malla` (un Trimesh), POSITIVA ADENTRO: lo mismo que
    `trimesh.proximity.signed_distance`. Con el núcleo Rust y la malla cerrada, por la pseudonormal ponderada por ángulo
    del lugar donde cae el punto más cercano (Bærentzen y Aanæs 2005; exacto en doble precisión, sin rayos); si no, la
    de trimesh (rayos)."""
    import trimesh
    P = np.atleast_2d(np.asarray(P, float))
    lib = _nativo()
    if lib is None or not len(P) or not malla.is_watertight:
        return trimesh.proximity.signed_distance(malla, P)
    arbol = malla._cache["_distancia_nativo_cerrada"] if "_distancia_nativo_cerrada" in malla._cache else None
    if arbol is None:
        arbol = _ArbolNativo(lib, np.asarray(malla.vertices, float), np.asarray(malla.faces, np.int64), cerrada=True)
        malla._cache["_distancia_nativo_cerrada"] = arbol
    if not arbol.h:
        return trimesh.proximity.signed_distance(malla, P)
    return arbol.cercanos(P)[1]


def columnas(V, F, R, Pxy, malla=None):
    """Cada cruce de la vertical de los puntos en planta `Pxy` (x, y en el marco de la matriz `R`: local = mundo @ R.T)
    con la malla: (índice del punto, z local del cruce). Es lo mismo que `ray.intersects_location` con rayos a lo largo
    del eje del marco y `multiple_hits`, sin el árbol R de un rayo por vez (en la grilla de alturas de un esquelético,
    3 s de los 7 de la encía del puente, 13/12). Cómo: los triángulos proyectados, por clases de tamaño, en un árbol 2D
    de baricentros; los candidatos de un punto son los de la bola de radio ρ de su clase; el cruce, por coordenadas
    baricéntricas (los bordes cuentan para los dos triángulos que los comparten). Los triángulos de canto (área
    proyectada < 1e-12 mm²) no cruzan: la vertical los roza. `malla`: un Trimesh para guardar los árboles en su caché."""
    from scipy.spatial import cKDTree
    Pxy = np.asarray(Pxy, float)[:, :2]
    clave = "_distancia_columnas"
    if malla is not None and clave in malla._cache and np.array_equal(malla._cache[clave][0], R):
        L, grupos = malla._cache[clave][1]
    else:
        L = np.asarray(V, float) @ np.asarray(R, float).T
        T = L[np.asarray(F, np.int64)]
        c = T[:, :, :2].mean(axis=1)
        r = np.sqrt(((T[:, :, :2] - c[:, None]) ** 2).sum(axis=2).max(axis=1))
        a2 = ((T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 2, 0] - T[:, 0, 0]) * (T[:, 1, 1] - T[:, 0, 1]))
        vale = np.abs(a2) > 2e-12
        med = max(float(np.median(r[vale])) if vale.any() else 1.0, 1e-12)
        clase = np.maximum(0, np.ceil(np.log(np.maximum(r, 1e-300) / (3.0 * med)) / np.log(3.0))).astype(int)
        grupos = []
        for k in np.unique(clase[vale]):
            sel = np.nonzero(vale & (clase == k))[0]
            grupos.append((sel, cKDTree(c[sel]), float(r[sel].max()), T[sel], a2[sel]))
        if malla is not None:
            malla._cache[clave] = (np.array(R, float), (L, grupos))
    ips, zs = [], []
    for sel, arbol, rmax, T, a2 in grupos:
        for i in range(0, len(Pxy), TANDA):
            ip = np.arange(i, min(i + TANDA, len(Pxy)))
            bolas = arbol.query_ball_point(Pxy[ip], rmax * (1 + 1e-9) + 1e-12, return_sorted=False)
            largo = np.fromiter((len(b) for b in bolas), np.int64, len(bolas))
            if not largo.sum():
                continue
            cand = np.concatenate([np.asarray(b, np.int64) for b in bolas])
            rep = np.repeat(ip, largo)
            t3 = T[cand]
            x, y = Pxy[rep, 0], Pxy[rep, 1]
            # coordenadas baricéntricas (áreas con signo, divididas por la del triángulo)
            w0 = ((t3[:, 1, 0] - x) * (t3[:, 2, 1] - y) - (t3[:, 2, 0] - x) * (t3[:, 1, 1] - y)) / a2[cand]
            w1 = ((t3[:, 2, 0] - x) * (t3[:, 0, 1] - y) - (t3[:, 0, 0] - x) * (t3[:, 2, 1] - y)) / a2[cand]
            w2 = 1.0 - w0 - w1
            adentro = (w0 >= -1e-12) & (w1 >= -1e-12) & (w2 >= -1e-12)
            if adentro.any():
                ips.append(rep[adentro])
                zs.append((w0 * t3[:, 0, 2] + w1 * t3[:, 1, 2] + w2 * t3[:, 2, 2])[adentro])
    if not ips:
        return np.zeros(0, np.int64), np.zeros(0)
    return np.concatenate(ips), np.concatenate(zs)


def lo_mas_alto(V, F, R, Pxy, malla=None):
    """La z local más alta de la malla en la vertical de cada punto en planta (−inf donde no hay malla)."""
    ip, z = columnas(V, F, R, Pxy, malla)
    out = np.full(len(Pxy), -np.inf)
    np.maximum.at(out, ip, z)
    return out
