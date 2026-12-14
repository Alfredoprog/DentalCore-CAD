"""REGISTRO DEL PRE-OP CONTRA LA ARCADA TALLADA: de dónde sale la forma de la carilla.

Los CAD del mercado hacen la carilla copiando el escaneo de ANTES de tallar (Pre-Op) o el encerado: la cara vestibular
del paciente, que calza con sus vecinos y su antagonista. Una corona de biblioteca colocada no sirve (deuda,
06/12: 34,8 mm³ contra 17,8 del diente real). Pero el Pre-Op es otra cita: otro sistema de coordenadas y otra
triangulación. Hay que llevarlo encima de la arcada tallada.

═══ POR LO QUE NO SE TALLÓ ═══

Las dos arcadas son iguales en todo menos en la ventana: ahí el tallado le sacó ~0,5 mm. Se pide el MARGEN y la zona
tallada (la esfera que lo contiene, con 1 mm de más) no entra al emparejamiento. Medido (`pruebas/registro_preop.py`,
parte 2): sin excluirla el registro también vuelve (0,7 µm contra 0,25), porque el recorte del ICP fino (hasta 0,1 mm)
ya deja afuera una cara corrida 0,5 mm. La exclusión queda como resguardo para un tallado más fino que el recorte, y la
zona hace falta igual para la consistencia del punto 3.

═══ CÓMO ═══

1. GRUESO (`_grueso`): como `registro_ios._grueso` de dentalcore-dx — ejes principales con las cuatro reflexiones por
   doce giros alrededor del eje oclusal, más la identidad (dos escaneos del mismo escáner suelen venir casi en el mismo
   marco), cada uno con ICP punto a punto recortado al 60 %. Se elige por COBERTURA DE LA TALLADA (qué fracción de lo
   no tallado tiene Pre-Op a < 0,5 mm), medida desde la tallada: medida desde el Pre-Op la eligen los puntos que ya
   encajaron (la trampa que dx documenta: 0,14 mm de mediana cubriendo el 45 % de la arcada).
2. FINO (`icp_plano`, copia de `dentalcore-dx/ml/registro_pieza.py`): punto a plano recortado, contra las normales de
   la tallada, con el recorte bajando a 0,1 mm.
3. MEDIDA: desde la tallada (fuera de la zona) hacia la SUPERFICIE del Pre-Op (distancia al plano tangente del vértice
   más cercano, no al vértice: entre vértices de un escaneo hay 0,1–0,2 mm y eso no es error del registro). Y una
   consistencia que no depende del recorte: dentro de la ventana el Pre-Op tiene que quedar POR FUERA del tallado.

Lo que decide si aprueba son los umbrales de `ACEPTACION`, medidos en el banco de carillas con su contraprueba.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

#: Banco de carillas, 08/12 (`Motor/preop_virtual.py`: Pre-Op movido, remallado y con ruido de 10 µm; `medir_preop.py`):
#: los 39 propios dan mediana ≤ 7,7 µm, ≥ 99,9 % bajo 0,1 mm, cobertura ≥ 99,95 %, adentro ≤ 2,5 %; los 37 ajenos (otro
#: paciente) mediana ≥ 472 µm, ≤ 12,9 % bajo 0,1 mm, cobertura ≤ 51 %. Los cortes van en el medio, con margen hacia los
#: propios porque un escáner real tiene más ruido que 10 µm: SIN probar en escaneos reales (deuda).
ACEPTACION = {
    'mediana_mm': 0.03,        # distancia mediana tallada → Pre-Op fuera de la zona tallada
    'bajo_01': 0.90,           # fracción de esa zona a < 0,1 mm
    'cobertura': 0.80,         # fracción de lo no tallado con Pre-Op a < 0,5 mm (un Pre-Op parcial baja acá)
    'adentro_ventana': 0.05,   # fracción de la ventana con el Pre-Op > 50 µm ADENTRO del tallado
    'fuente': 'medido en el banco de carillas (39 casos, Pre-Op virtual) con contraprueba de Pre-Op de otro paciente',
}
ZONA_MAS_MM = 1.0


def _rot(w):
    th = float(np.linalg.norm(w))
    if th < 1e-12:
        return np.eye(3)
    k = w / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K


def aplicar(M, P):
    return np.asarray(P) @ M[:3, :3].T + M[:3, 3]


def icp_plano(src, dst, nrm, iters=60, umbrales=(1.0, 0.5, 0.25, 0.1), arbol=None):
    """Punto a plano recortado: `src` sobre `dst` (con normales). → 4 × 4. Copia de dentalcore-dx (sin `rigidez`)."""
    arbol = arbol or cKDTree(dst)
    c = src.mean(0)
    R, t = np.eye(3), np.zeros(3)
    etapa = max(1, iters // len(umbrales))
    for it in range(iters):
        thr = umbrales[min(it // etapa, len(umbrales) - 1)]
        P = (src - c) @ R.T + c + t
        d, j = arbol.query(P, workers=-1)
        r = np.einsum('ij,ij->i', P - dst[j], nrm[j])
        ok = (d < 2 * thr) & (np.abs(r) < thr)
        if ok.sum() < 30:
            break
        n, p = nrm[j][ok], P[ok] - c
        A, b = np.c_[np.cross(p, n), n], -r[ok]
        x = np.linalg.solve(A.T @ A, A.T @ b)
        dR = _rot(x[:3])
        R, t = dR @ R, dR @ t + x[3:]
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = c - R @ c + t
    return M


def _procrustes(A, B):
    """Rígida (sin escala ni reflexión) que lleva A sobre B."""
    ca, cb = A.mean(0), B.mean(0)
    U, _, Wt = np.linalg.svd((A - ca).T @ (B - cb))
    D = np.diag([1, 1, np.sign(np.linalg.det(Wt.T @ U.T))])
    R = Wt.T @ D @ U.T
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = cb - R @ ca
    return M


def _cobertura(Q, ref, tol=0.5):
    return float((cKDTree(Q).query(ref)[0] < tol).mean())


def _grueso(src, dst, arbol, ref, giros=12):
    def ejes(P):
        c = P.mean(0)
        return c, np.linalg.svd(P - c, full_matrices=False)[2]

    cd, Wd = ejes(dst)
    cf, Wf = ejes(src)
    arranques = [np.eye(4)]
    e3 = Wd[2]
    K = np.array([[0, -e3[2], e3[1]], [e3[2], 0, -e3[0]], [-e3[1], e3[0], 0]])
    for sx in (1, -1):
        for sy in (1, -1):
            base = Wd.T @ np.diag([sx, sy, sx * sy]) @ Wf
            if np.linalg.det(base) < 0:
                base = Wd.T @ np.diag([sx, sy, -sx * sy]) @ Wf
            for g in range(giros):
                th = 2 * np.pi * g / giros
                R = (np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K) @ base
                T = np.eye(4)
                T[:3, :3] = R
                T[:3, 3] = cd - R @ cf
                arranques.append(T)
    def icp(T, P, n):
        Q = aplicar(T, P)
        for _ in range(n):
            d, j = arbol.query(Q, workers=-1)
            m = d <= np.quantile(d, 0.6)
            M = _procrustes(Q[m], dst[j[m]])
            Q = aplicar(M, Q)
            T = M @ T
        return T, _cobertura(Q, ref)

    # todos los arranques con pocos puntos y pocas vueltas; los tres mejores, con todos y hasta converger
    chico = src[:: max(1, len(src) // 1500)]
    primeros = sorted((icp(T, chico, 6) for T in arranques), key=lambda x: -x[1])[:3]
    return max((icp(T, src, 20) for T, _ in primeros), key=lambda x: x[1])


def _normales_vertice(V, F):
    import trimesh
    return np.asarray(trimesh.Trimesh(V, F, process=False).vertex_normals)


def registrar(preop_V, preop_F, tall_V, tall_F, margen, semilla=0, muestras=40000):
    """Pre-Op → arcada tallada. Devuelve la matriz, lo medido, `aprueba` y `avisos`.

    `margen`: la curva de terminación (N × 3, en el marco de la tallada). Sin margen no se registra: no hay cómo saber
    qué parte NO se tocó."""
    margen = np.asarray(margen, float)
    if margen.ndim != 2 or len(margen) < 8:
        raise ValueError('sin el margen no se sabe qué parte de la arcada se talló, y esa no puede entrar al registro')
    tall_V, preop_V = np.asarray(tall_V, float), np.asarray(preop_V, float)
    rng = np.random.default_rng(semilla)
    centro = margen.mean(0)
    radio = float(np.linalg.norm(margen - centro, axis=1).max()) + ZONA_MAS_MM
    nt = _normales_vertice(tall_V, tall_F)
    fuera = np.linalg.norm(tall_V - centro, axis=1) > radio
    idx = np.flatnonzero(fuera)
    idx = idx[rng.permutation(len(idx))[:muestras]]
    dst, nrm = tall_V[idx], nt[idx]
    arbol = cKDTree(dst)
    ref = dst[::5]

    src_g = preop_V[rng.choice(len(preop_V), min(6000, len(preop_V)), replace=False)]
    T0, cob0 = _grueso(src_g, dst, arbol, ref)
    src = preop_V[rng.choice(len(preop_V), min(muestras, len(preop_V)), replace=False)]
    T = icp_plano(aplicar(T0, src), dst, nrm, arbol=arbol) @ T0

    # medida, desde la tallada hacia la superficie del Pre-Op
    Vp = aplicar(T, preop_V)
    npre = _normales_vertice(Vp, preop_F)
    ap = cKDTree(Vp)
    d, j = ap.query(dst)
    plano = np.abs(np.einsum('ij,ij->i', dst - Vp[j], npre[j]))
    dist = np.where(d < 0.5, plano, d)      # lejos, la distancia al vértice (no hay plano que valga)
    # la ventana: lo tallado de la zona, dentro de la esfera del margen; el Pre-Op tiene que quedar por fuera
    dentro = np.flatnonzero(np.linalg.norm(tall_V - centro, axis=1) <= radio - ZONA_MAS_MM)
    dv, jv = ap.query(tall_V[dentro])
    cerca = dv < 1.0
    firmado = np.einsum('ij,ij->i', Vp[jv[cerca]] - tall_V[dentro][cerca], nt[dentro][cerca])  # > 0: Pre-Op afuera
    medido = {
        'mediana_mm': float(np.median(dist)),
        'p95_mm': float(np.percentile(dist, 95)),
        'bajo_01': float((dist < 0.1).mean()),
        'cobertura': float((d < 0.5).mean()),
        'cobertura_grueso': cob0,
        'adentro_ventana': float((firmado < -0.05).mean()) if len(firmado) else 1.0,
        'ventana_mediana_mm': float(np.median(firmado)) if len(firmado) else None,
        'puntos_medidos': int(len(dst)),
        'zona_excluida_radio_mm': radio,
    }
    avisos = []
    A = ACEPTACION
    if medido['cobertura'] < A['cobertura']:
        avisos.append(f"el Pre-Op cubre el {medido['cobertura']:.0%} de lo no tallado (mínimo {A['cobertura']:.0%}): "
                      "es otra arcada, otro paciente o un escaneo parcial. No se usa.")
    if medido['mediana_mm'] > A['mediana_mm'] or medido['bajo_01'] < A['bajo_01']:
        avisos.append(f"lo no tallado no coincide: mediana {medido['mediana_mm'] * 1000:.0f} µm, "
                      f"{medido['bajo_01']:.0%} a menos de 0,1 mm (pide ≤ {A['mediana_mm'] * 1000:.0f} µm y "
                      f"≥ {A['bajo_01']:.0%}). Si la boca cambió entre las dos citas ningún registro rígido calza.")
    if medido['adentro_ventana'] > A['adentro_ventana']:
        avisos.append(f"en la ventana el Pre-Op queda adentro del tallado en el {medido['adentro_ventana']:.0%} de los "
                      "puntos: con ese registro la carilla saldría sin espesor. No se usa.")
    return {'T': T, 'medido': medido, 'aprueba': not avisos, 'avisos': avisos, 'aceptacion': ACEPTACION}


def pieza_de(preop_V, preop_F, T, margen, mas_mm=2.5):
    """La parte del Pre-Op registrado que hace de pieza para la carilla: las caras a < (radio del margen + `mas_mm`)
    de su centro. Ya en el marco de la tallada."""
    margen = np.asarray(margen, float)
    V = aplicar(T, preop_V)
    F = np.asarray(preop_F)
    c = margen.mean(0)
    r = float(np.linalg.norm(margen - c, axis=1).max()) + mas_mm
    sel = np.linalg.norm(V[F].mean(1) - c, axis=1) < r
    Fs = F[sel]
    usados, inv = np.unique(Fs, return_inverse=True)
    return V[usados], inv.reshape(-1, 3)
