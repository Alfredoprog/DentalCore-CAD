"""
PREPARACIONES VIRTUALES: el banco de casos con la respuesta conocida.

No hay casos clínicos de preparaciones con la corona del laboratorio. Así que se FABRICAN, desde arcadas naturales
(figshare, CC BY 4.0, con antagonista y mordida): a un diente sano se le talla una preparación por software, con las
medidas de la literatura, y queda un caso con dos verdades exactas:

  · el MARGEN — lo definimos nosotros: es el borde gingival del diente (terminación yuxtagingival);
  · la CORONA IDEAL — el diente original: calza con sus vecinos y con su antagonista porque es el que estaba ahí.

Cada etapa del CAD (margen, eje, intradós, colocación, contactos, espesor) se mide contra eso, y no contra formas que
inventamos. Y los pares preparación → diente original son, más adelante, datos para la corona con IA.

── Cómo se talla (marco de la pieza: Z = eje de inserción) ─────────────────────────────────────────────────────────
0. El EJE: mitad normal oclusal del arco, mitad dirección propia de la pieza, y después la vía de menor retención en
   un cono de 20° (`eje_de_menor_retencion`).
1. El diente como SÓLIDO: el parche de corona del escaneo, cerrado hacia apical (el borde gingival extruido a lo
   largo del eje y tapado). Se voxeliza localmente.
2. La profundidad de cada vóxel = su distancia a la superficie del diente (transformada de distancia).
3. Lo que queda: los vóxeles más hondos que la reducción pedida, que depende de la altura sobre el margen `h`:
     · terminación en CHAMFER: un cuarto de círculo de radio = reducción axial que arranca EN el margen
       (profundidad 0 en h = 0, llega a la reducción axial en h = r);
     · arriba, la reducción axial;
     · la oclusal sigue la anatomía: por columna, el techo del diente bajado la reducción oclusal.
4. SIN RETENCIONES y con CONVERGENCIA: de abajo hacia arriba, cada corte queda contenido en el de abajo, erosionado
   un vóxel cada `m` cortes (m = 1 / tan(semiángulo)). Así ninguna pared se socava respecto del eje.
5. La superficie (marching cubes) por encima del margen reemplaza al diente en la arcada y se cose al borde REAL
   del hueco con una tira por ángulo (`coser_lazos`); donde la tira se cruza con algo, se pela el borde ahí
   (`coser_al_hueco`). El margen es el borde final del muñón.

Limitación declarada: la altura del margen se interpola por ángulo alrededor del eje (coordenadas cilíndricas). Para
generar preparaciones de prueba alcanza; NO es un criterio para el motor de diseño (ver DENTALCORE_CAD_BASE_SOLIDA).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from distancia import mas_cercano
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree

GOODACRE = ('Goodacre CJ, Campagni WV, Aquilino SA. Tooth preparations for complete crowns: an art form based on '
            'scientific principles. J Prosthet Dent 2001;85(4):363-376')


@dataclass
class Parametros:
    """Medidas de la preparación. Cada una con su fuente (regla del Motor: sin fuente no se trabaja)."""
    reduccion_axial_mm: float = 1.2           # cerámica sin metal: 1,0–1,5 mm
    reduccion_oclusal_mm: float = 1.8         # cerámica sin metal: 1,5–2,0 mm
    convergencia_total_grados: float = 10.0   # recomendada 10–20° de convergencia oclusal total
    paso_mm: float = 0.08                     # vóxel del tallado (no es clínica: resolución del generador)
    fuente: str = GOODACRE


def _contar_aristas(aristas: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Las aristas distintas (pares de índices, n×2) y cuántas veces aparece cada una. Por clave entera: `unique`
    por filas ordena registros y en una arcada costaba ~0,3 s por llamada (26/10)."""
    n = int(aristas.max()) + 1 if len(aristas) else 1
    u, c = np.unique(aristas[:, 0].astype(np.int64) * n + aristas[:, 1], return_counts=True)
    return np.stack([u // n, u % n], 1), c


def _bordes_ordenados(caras: np.ndarray) -> list[np.ndarray]:
    """Los lazos de borde de un conjunto de caras (índices de vértice), ordenados; de mayor a menor."""
    aristas = np.sort(np.vstack([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]]), axis=1)
    u, c = _contar_aristas(aristas)
    borde = u[c == 1]
    vecinos: dict[int, list[int]] = {}
    for a, b in borde:
        vecinos.setdefault(a, []).append(b); vecinos.setdefault(b, []).append(a)
    lazos, visto = [], set()
    for inicio in vecinos:
        if inicio in visto:
            continue
        lazo, prev, act = [inicio], None, inicio
        visto.add(inicio)
        while True:
            sig = [v for v in vecinos[act] if v != prev and (v not in visto or (v == inicio and len(lazo) > 2))]
            if not sig:
                break
            prev, act = act, sig[0]
            if act == inicio:
                break
            lazo.append(act); visto.add(act)
        lazos.append(np.array(lazo))
    return sorted(lazos, key=len, reverse=True)


def remuestrear_lazo(p: np.ndarray, n: int) -> np.ndarray:
    """Un lazo cerrado remuestreado a `n` puntos equiespaciados por longitud de arco."""
    q = np.vstack([p, p[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, q[:, k]) for k in range(3)], 1)


def coser_lazos(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Caras que unen dos lazos cerrados alrededor de Z (puntos ordenados, largos distintos), como cremallera.

    Devuelve índices sobre `vstack([a, b])`. Los vértices son LOS DE LOS LAZOS, no un remuestreo: así la tira
    comparte vértices con las dos mallas que une y la arcada queda cerrada. Con lazos remuestreados quedaban rendijas
    en el margen y vértices en dos bordes, y la geodésica del margen se negaba a correr (25/10).

    La cremallera avanza POR ÁNGULO alrededor del centro de `b`, no por distancia: las dos puntas de cada cara quedan
    siempre a la misma altura angular. La de distancia (avanzar el lazo cuya próxima arista queda más corta) se
    desfasaba donde el hueco sube hasta el contacto: en 001_26, 814 de 936 caras unían puntos a más de 20° y hasta
    180°, y esas cuerdas atravesaban el muñón (1.787 pares cruzados) y a la propia tira (386), 26/10. Un lazo que
    retrocede en ángulo avanza con el ángulo acumulado máximo; los cruces que eso deja los resuelve `coser_al_hueco`.
    """
    def ccw(p):
        x, y = p[:, 0], p[:, 1]
        return p if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() > 0 else p[::-1]
    ia = np.arange(len(a)) if ccw(a) is a else np.arange(len(a))[::-1]
    ib = np.arange(len(b)) if ccw(b) is b else np.arange(len(b))[::-1]
    c = b[:, :2].mean(0)
    ang = lambda p: np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0])  # noqa: E731
    t0 = ang(a[ia[:1]])[0]
    ib = np.roll(ib, -int(np.argmin((ang(b[ib]) - t0) % (2 * np.pi))))

    def parametro(p: np.ndarray) -> np.ndarray:
        """Ángulo desde `t0`, acumulado a lo largo del lazo y sin retroceder: en [0, 2π]."""
        d = np.diff(np.unwrap(ang(p)))
        t = ((ang(p[:1])[0] - t0) % (2 * np.pi)) + np.r_[0, np.cumsum(d)]
        return np.minimum(np.maximum.accumulate(t), 2 * np.pi)
    ta, tb = np.r_[parametro(a[ia]), 2 * np.pi], np.r_[parametro(b[ib]), 2 * np.pi + parametro(b[ib])[0]]
    n, m = len(ia), len(ib)
    caras, i, j = [], 0, 0
    while i < n or j < m:
        if j >= m or (i < n and ta[i + 1] <= tb[j + 1]):
            caras.append([ia[i % n], ia[(i + 1) % n], len(a) + ib[j % m]]); i += 1
        else:
            caras.append([ia[i % n], len(a) + ib[(j + 1) % m], len(a) + ib[j % m]]); j += 1
    return np.array(caras)


def _sentido(caras: np.ndarray, u: int, v: int) -> int:
    """+1 si alguna cara recorre la arista u→v, −1 si la recorre v→u, 0 si no la tiene."""
    for k in range(3):
        a, b = caras[:, k], caras[:, (k + 1) % 3]
        if ((a == u) & (b == v)).any():
            return 1
        if ((a == v) & (b == u)).any():
            return -1
    return 0


def tapar_agujeros_chicos(caras: np.ndarray, max_vertices: int = 40, elegir=None) -> np.ndarray:
    """Tapa con un abanico cada lazo de borde menos el mayor (hasta `max_vertices`, y si `elegir(lazo)` lo acepta),
    con el sentido de la malla."""
    nuevas = []
    for lazo in _bordes_ordenados(caras)[1:]:
        if not 3 <= len(lazo) <= max_vertices or (elegir is not None and not elegir(lazo)):
            continue
        f = np.stack([np.full(len(lazo) - 2, lazo[0]), lazo[1:-1], lazo[2:]], 1)
        # la malla recorre el borde en un sentido; la tapa tiene que recorrerlo en el otro
        if _sentido(caras, lazo[0], lazo[1]) == 1:
            f = f[:, ::-1]
        nuevas.append(f)
    return np.vstack([caras] + nuevas) if nuevas else caras


def normal_oclusal(arco: trimesh.Trimesh) -> np.ndarray:
    """La normal del plano oclusal de la arcada: el eje de menor varianza de sus puntos (sin signo)."""
    p = arco.vertices[:: max(1, len(arco.vertices) // 20000)]
    w, e = np.linalg.eigh(np.cov((p - p.mean(0)).T))
    return e[:, 0]


def marco_pieza(v_parche: np.ndarray, margen: np.ndarray, n_arco: np.ndarray | None = None) -> np.ndarray:
    """Matriz 4×4 mundo → pieza. Origen en el centroide del margen; Z = eje de inserción (del margen hacia la corona).

    El eje sale mitad de la normal oclusal de la arcada (la vía de inserción de los posteriores es casi perpendicular
    al plano oclusal) y mitad de la dirección propia de la pieza (margen → corona), que conserva la inclinación de los
    anteriores. Con sólo la dirección propia, un borde gingival visible de un lado más que del otro tumbaba el eje y
    el margen quedaba 8 mm más alto de un lado (25/10).
    """
    c = margen.mean(0)
    z = v_parche.mean(0) - c
    z /= np.linalg.norm(z)
    if n_arco is not None:
        n = n_arco if n_arco @ z > 0 else -n_arco
        z = z + n
        z /= np.linalg.norm(z)
    return _marco(z, c)


def _marco(z: np.ndarray, c: np.ndarray) -> np.ndarray:
    a = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = np.cross(a, z); x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.stack([x, y, z])
    M = np.eye(4); M[:3, :3] = R; M[:3, 3] = -R @ c
    return M


def retencion(normales: np.ndarray, areas: np.ndarray, eje: np.ndarray) -> float:
    """Área retentiva de la corona respecto de `eje`: la que mira hacia apical, pesada por cuánto (mm²).

    Para una corona convexa por encima del margen, una cara se ve desde oclusal a lo largo del eje sii su normal
    tiene componente positiva sobre él: las que miran hacia apical son exactamente las socavadas.
    """
    return float((areas * np.clip(-(normales @ eje), 0, None)).sum())


def eje_de_menor_retencion(normales: np.ndarray, areas: np.ndarray, z0: np.ndarray, cono_grados: float = 20.0,
                           paso_grados: float = 2.0, tolerancia_mm2: float = 0.5) -> np.ndarray:
    """El eje de inserción dentro de un cono alrededor de `z0` que deja menos área retentiva (la vía de inserción que
    elige el odontólogo: inclinar la fresa para no tallar de más un lado). Búsqueda en grilla polar.

    De los ejes que quedan a menos de `tolerancia_mm2` de la retención mínima gana EL DE MENOR GIRO: la corona
    clínica casi no tiene retenciones en un rango amplio de ejes, y quedarse con el primero que mejoraba un poco
    llevaba el eje al borde del cono (20° en 016_26 por 1,2 mm² de 170) y tumbaba la preparación (25/10).

    Sin esto, un incisivo vestibularizado o un molar mesializado respecto del eje del arco se tallaba en cuña: para
    no dejar retenciones, el barrido se comía una pared entera (mediana de reducción 2,9 mm contra 1,2 pedido, 25/10).
    No mira a los vecinos: un eje muy inclinado puede chocar con el contacto proximal.
    """
    z0 = z0 / np.linalg.norm(z0)
    a = np.array([1.0, 0, 0]) if abs(z0[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(a, z0); u /= np.linalg.norm(u); v = np.cross(z0, u)
    ejes, giros = [z0], [0.0]
    for t in np.radians(np.arange(paso_grados, cono_grados + 1e-9, paso_grados)):
        for f in np.linspace(0, 2 * np.pi, max(8, int(round(2 * np.pi * np.degrees(t) / paso_grados))), endpoint=False):
            ejes.append(np.cos(t) * z0 + np.sin(t) * (np.cos(f) * u + np.sin(f) * v)); giros.append(t)
    ejes = np.array(ejes)
    ret = (areas[:, None] * np.clip(-(normales @ ejes.T), 0, None)).sum(0)
    aceptables = np.where(ret <= ret.min() + tolerancia_mm2)[0]
    return ejes[aceptables[np.argmin(np.array(giros)[aceptables])]]


def mayor_componente(m: trimesh.Trimesh) -> trimesh.Trimesh:
    """La componente conexa (por caras) de mayor área. Con scipy: `split` de trimesh pide networkx."""
    comps = trimesh.graph.connected_components(m.face_adjacency, nodes=np.arange(len(m.faces)), engine='scipy')
    if len(comps) <= 1:
        return m
    mejor = max(comps, key=lambda c: m.area_faces[c].sum())
    sub = m.copy(); keep = np.zeros(len(m.faces), bool); keep[mejor] = True
    sub.update_faces(keep); sub.remove_unreferenced_vertices()
    return sub


def _sin_pellizcos(m: trimesh.Trimesh, zona=None, vueltas: int = 6) -> trimesh.Trimesh:
    """Saca las caras de los vértices donde el borde se toca a sí mismo (un «ocho»: el vértice está en dos lazos)
    hasta que no quede ninguno; `zona(vertices) -> máscara` lo limita a una región."""
    for _ in range(vueltas):
        ar = np.sort(m.faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
        u, cuenta = _contar_aristas(ar)
        pellizco = np.bincount(u[cuenta == 1].ravel(), minlength=len(m.vertices)) > 2
        if zona is not None:
            pellizco &= zona(m.vertices)
        if not pellizco.any():
            break
        m = trimesh.Trimesh(m.vertices, m.faces[~pellizco[m.faces].any(1)], process=False)
        m.remove_unreferenced_vertices()
    return m


def _pelar(m: trimesh.Trimesh, vertices: np.ndarray, zona=None) -> trimesh.Trimesh:
    """`m` sin las caras que tocan esos vértices, sin los pellizcos que eso deje y con su componente mayor."""
    fuera = np.zeros(len(m.vertices), bool)
    fuera[vertices] = True
    m = trimesh.Trimesh(m.vertices, m.faces[~fuera[m.faces].any(1)], process=False)
    m.remove_unreferenced_vertices()
    return mayor_componente(_sin_pellizcos(m, zona))


def cruces_junto_al_margen(V: np.ndarray, F: np.ndarray, margen: np.ndarray, radio_mm: float = 1.0) -> int:
    """Pares de caras que se cruzan con al menos una de las dos a ≤ `radio_mm` del margen (por su vértice más
    cercano, como `sanear_escaneo.diagnosticar`). Se buscan entre las caras a ≤ radio + 0,5 mm: una cara que cruza a
    otra está pegada a ella."""
    from sanear_escaneo import _distancia_al_margen, autointersecciones
    dm = _distancia_al_margen(np.asarray(V, float), margen, radio_mm + 0.5)[F].min(1)
    cerca = np.where(dm <= radio_mm + 0.5)[0]
    pares = cerca[autointersecciones(V, F[cerca])['pares_de_caras']]
    return int((dm[pares] <= radio_mm).any(1).sum()) if len(pares) else 0


def coser_al_hueco(resto: trimesh.Trimesh, pm: trimesh.Trimesh, M: np.ndarray, zona_resto=None,
                   vueltas: int = 12) -> tuple[trimesh.Trimesh, trimesh.Trimesh, np.ndarray, dict]:
    """La arcada preparada: `resto` (la arcada sin la pieza, en el mundo) + `pm` (el muñón, en el marco `M`) + la tira
    que une el lazo del hueco con el borde del muñón. Devuelve (preparada en el mundo, muñón final, su borde en el
    marco, lo hecho).

    SIN PLIEGUES. Aun con la cremallera por ángulo, el borde del muñón sale de marching cubes en escalones de medio
    vóxel y, donde el margen sube o baja, RETROCEDE en ángulo: la tira se dobla sobre sí misma o sobre la primera
    fila del muñón (5 a 24 pares cruzados por caso, de 1–50 µm, 26/10). Por eso, después de coser, se buscan los
    cruces a ≤ 1,5 mm del borde y se PELA ahí: las caras del muñón que tocan los vértices culpables (el borde se
    corre hacia adentro un vóxel en ese punto: el margen sigue siendo el borde del muñón, sobre la malla), o las del
    escaneo si el culpable es el lazo del hueco. Se repite hasta que no quede ninguno. Ningún vértice se mueve.
    Un cruce del escaneo consigo mismo no se toca: queda contado en `pares_del_escaneo`.
    """
    from sanear_escaneo import autointersecciones
    Mi = np.linalg.inv(M)
    hecho = {'vueltas': 0, 'vertices_pelados_muñon': 0, 'vertices_pelados_escaneo': 0, 'pares_del_escaneo': 0}
    for vuelta in range(vueltas + 1):
        lazo_prep = _bordes_ordenados(pm.faces)[0]
        c = _a_marco(Mi, pm.vertices[lazo_prep].mean(0))
        hueco = min(_bordes_ordenados(resto.faces)[:20], key=lambda l: np.linalg.norm(resto.vertices[l].mean(0) - c))
        Vr = _a_marco(M, resto.vertices)
        a = Vr[hueco]
        tf = coser_lazos(a, pm.vertices[lazo_prep])
        # SENTIDO DE LAS CARAS: la tira tiene que recorrer cada arista compartida al revés que la malla vecina. Se
        # mira una arista del hueco y una del muñón (`fix_winding` sobre la arcada entera llevaba la pieza de 2 a 9 s)
        f0 = next(f for f in tf if f[0] < len(a) and f[1] < len(a))
        if _sentido(resto.faces, hueco[f0[0]], hueco[f0[1]]) == 1:
            tf = tf[:, ::-1]
        fb = next(f for f in tf if (f >= len(a)).sum() == 2)
        ub, vb = [x - len(a) for x in fb if x >= len(a)][:2] if fb[1] >= len(a) else (fb[2] - len(a), fb[0] - len(a))
        caras_pm = pm.faces
        if _sentido(caras_pm, lazo_prep[ub], lazo_prep[vb]) == _sentido(tf, len(a) + ub, len(a) + vb):
            caras_pm = caras_pm[:, ::-1]
        # la malla compuesta, en el marco, con los vértices compartidos (los pares vecinos no cuentan como cruce)
        nr = len(resto.vertices)
        tira = np.r_[hueco, nr + lazo_prep][tf]
        V = np.vstack([Vr, pm.vertices])
        F = np.vstack([resto.faces, caras_pm + nr, tira])
        fuente = np.r_[np.zeros(len(resto.faces), int), np.ones(len(caras_pm), int), np.full(len(tira), 2)]
        d = cKDTree(pm.vertices[lazo_prep]).query(V, distance_upper_bound=1.5)[0]
        cerca = np.where(np.isfinite(d[F]).any(1))[0]
        pares = cerca[autointersecciones(V, F[cerca])['pares_de_caras']]
        hecho['pares_del_escaneo'] = int((fuente[pares] == 0).all(1).sum()) if len(pares) else 0
        if vuelta == vueltas or not len(pares) or (fuente[pares] == 0).all():
            break
        en_lazo = np.zeros(len(V), bool)
        en_lazo[tira.ravel()] = True
        culpables = []
        for f, g in pares:
            if fuente[f] > fuente[g]:
                f, g = g, f
            if fuente[f] == 0 and fuente[g] == 0:
                continue
            if fuente[g] == 2 and fuente[f] < 2:
                # una cara del escaneo o del muñón cruzada por la tira: se pela donde toca el lazo (si no lo toca, la
                # tira entró hondo: se pela el lado del muñón de esa cara de la tira)
                v = F[f][en_lazo[F[f]]]
                culpables.append(v if len(v) else F[g][F[g] >= nr])
            elif fuente[g] == 2:
                # dos caras de la tira: cada una tiene una arista sobre un lazo, el que retrocede en ángulo
                for t in (f, g):
                    lado = F[t] >= nr
                    culpables.append(F[t][lado] if lado.sum() == 2 else F[t][~lado])
            else:
                # el muñón contra el escaneo (sin la tira de por medio): se pela el muñón, que es nuestro
                culpables.append(F[g] if fuente[g] == 1 else F[f])
        culpables = np.unique(np.concatenate(culpables))
        del_munon, del_resto = culpables[culpables >= nr] - nr, culpables[culpables < nr]
        if len(del_munon):
            pm = _pelar(pm, del_munon)
            pm = trimesh.Trimesh(pm.vertices, tapar_agujeros_chicos(pm.faces), process=False)
        if len(del_resto):
            resto = _pelar(resto, del_resto, zona_resto)
        hecho['vueltas'] = vuelta + 1
        hecho['vertices_pelados_muñon'] += int(len(del_munon))
        hecho['vertices_pelados_escaneo'] += int(len(del_resto))
    hecho['pares_restantes'] = int(len(pares))
    preparada = trimesh.util.concatenate([resto, trimesh.Trimesh(_a_marco(Mi, pm.vertices), caras_pm, process=False),
                                          trimesh.Trimesh(_a_marco(Mi, np.vstack([a, pm.vertices[lazo_prep]])), tf,
                                                          process=False)])
    preparada.merge_vertices(digits_vertex=4)
    return preparada, pm, pm.vertices[lazo_prep], hecho


def _a_marco(M: np.ndarray, p: np.ndarray) -> np.ndarray:
    return p @ M[:3, :3].T + M[:3, 3]


def tallar(ocupado: np.ndarray, h: np.ndarray, paso: float, par: Parametros) -> np.ndarray:
    """La preparación sobre la grilla del diente (`ocupado`, ejes x,y,z con z = eje) dada la altura sobre el margen."""
    prof = ndimage.distance_transform_edt(ocupado) * paso            # distancia a la superficie, mm
    r = par.reduccion_axial_mm
    # chamfer: cuarto de círculo que arranca en el margen
    req = np.where(h <= 0, 0.0, np.where(h >= r, r, np.sqrt(np.clip(r * r - (r - h) ** 2, 0, None))))
    q = ocupado & ((prof > req) | (h <= 0))
    # oclusal anatómica: por columna, el techo del diente menos la reducción oclusal
    kz = np.arange(ocupado.shape[2])
    techo = np.where(ocupado.any(2), (ocupado * kz).max(2), -1)
    q &= kz[None, None, :] <= (techo - par.reduccion_oclusal_mm / paso)[:, :, None]
    # sin retenciones + convergencia: cada corte contenido en el de abajo, erosionado cada m cortes
    m = max(1, int(round(1 / np.tan(np.radians(par.convergencia_total_grados / 2)))))
    hz = np.where(ocupado, h, np.inf).min(axis=(0, 1))                # altura mínima sobre el margen por corte
    # el primer corte con diente que ya está todo por encima del margen (los cortes vacíos dan inf: no cuentan; con
    # ellos el barrido arrancaba en un corte vacío y la preparación entera quedaba en cero)
    validos = np.isfinite(hz) & (hz > -paso)
    inicio = int(np.argmax(validos)) if validos.any() else ocupado.shape[2]
    p = q.copy()
    cruz = ndimage.generate_binary_structure(2, 1)
    for k in range(inicio + 1, ocupado.shape[2]):
        abajo = p[:, :, k - 1]
        if (k - inicio) % m == 0:
            abajo = ndimage.binary_erosion(abajo, cruz)
        p[:, :, k] &= abajo
    return p


def bajar_margen(alt: np.ndarray, cen: np.ndarray, cervical: np.ndarray, contorno, vecino: np.ndarray, minimo_mm: float,
                 paso_mm: float = 0.2, vueltas: int = 25):
    """Baja el margen (altura por sector `alt`, radio `cervical`) donde queda a menos de `minimo_mm` de los puntos `vecino`
    (todo en el marco de la pieza): de a `paso_mm`, con un sector a cada lado, sin bajar del margen más bajo de la pieza.
    `contorno(alt)` devuelve el radio cervical a esas alturas. Devuelve (alt, cuánto bajó cada sector, cervical)."""
    arbol = cKDTree(vecino)
    piso = float(alt.min())
    bajado = np.zeros(len(alt))
    for _ in range(vueltas):
        corto = arbol.query(np.stack([cervical * np.cos(cen), cervical * np.sin(cen), alt], 1))[0] < minimo_mm
        baja = (corto | np.roll(corto, 1) | np.roll(corto, -1)) & (alt > piso + 1e-9)
        if not corto.any() or not baja.any():
            break
        nuevo = np.where(baja, np.maximum(alt - paso_mm, piso), alt)
        bajado += alt - nuevo
        alt = nuevo
        cervical = contorno(alt)
    return alt, bajado, cervical


def restos_adentro(p: np.ndarray, cen: np.ndarray, cervical: np.ndarray, zm_xy) -> np.ndarray:
    """Los puntos (marco de la pieza) adentro del contorno cervical —0,1 mm hacia adentro: el vecino, en el contacto, está
    por fuera— y a más de 0,3 mm sobre el margen (`zm_xy`): son de esta pieza aunque la segmentación diga otra cosa."""
    radio = np.interp(np.arctan2(p[:, 1], p[:, 0]), cen, cervical, period=2 * np.pi)
    return (np.hypot(p[:, 0], p[:, 1]) < radio - 0.1) & (p[:, 2] - zm_xy(p[:, :2]) > 0.3)


def _pieza(arco: trimesh.Trimesh, etiquetas: np.ndarray, fdi: int):
    """El parche de la pieza, los índices de su borde gingival y su marco inicial."""
    sel = etiquetas == fdi
    if sel.sum() < 200:
        raise ValueError(f'la pieza {fdi} no está (o es un resto de {sel.sum()} caras)')
    # el parche de la pieza: su componente mayor
    parche = mayor_componente(arco.submesh([np.where(sel)[0]], append=True))
    borde = _bordes_ordenados(parche.faces)[0]
    # EL MARGEN: sólo el tramo del borde que linda con la ENCÍA. Donde el diente toca a sus vecinos, el borde de la
    # segmentación sube hasta el punto de contacto (llegaba a 6 mm de altura): ahí la altura del margen se interpola
    # entre vestibular y lingual, como la papila.
    _, iv = cKDTree(arco.vertices).query(parche.vertices)
    toca_encia = np.zeros(len(arco.vertices), bool)
    toca_encia[arco.faces[etiquetas == 0].ravel()] = True
    gin = borde[toca_encia[iv[borde]]]
    if len(gin) < 20:
        raise ValueError('la pieza no tiene borde gingival a la vista')
    M = marco_pieza(parche.vertices, parche.vertices[gin], normal_oclusal(arco))
    return parche, gin, M


def eje_propio(arco: trimesh.Trimesh, etiquetas: np.ndarray, fdi: int) -> np.ndarray:
    """La vía de inserción que `preparar` elegiría sola para la pieza: la de menor retención cerca de su eje."""
    parche, _, M = _pieza(arco, etiquetas, fdi)
    return eje_de_menor_retencion(parche.face_normals, parche.area_faces, M[2, :3])


def preparar(arco: trimesh.Trimesh, etiquetas: np.ndarray, fdi: int, par: Parametros = Parametros(),
             eje: np.ndarray | None = None, sin_restos: bool = False,
             vecino_puntos: np.ndarray | None = None, vecino_minimo_mm: float = 0.0, tallado=None) -> dict:
    """Talla la pieza `fdi` de la arcada. `etiquetas`: FDI por cara (0 = encía). Devuelve las mallas y la verdad.

    `eje`: la vía de inserción impuesta (los pilares de un puente se tallan paralelos, por un eje común); sin él, la de
    menor retención de la pieza (`eje_propio`). `sin_restos`: también sale la superficie del escaneo que queda
    ADENTRO del contorno cervical por encima del margen aunque la segmentación no la marque de esta pieza (ver abajo).
    `vecino_puntos` (mundo) y `vecino_minimo_mm`: el margen de un pilar contiguo ya tallado, o la superficie del diente
    contiguo todavía sin tallar (su margen va a caer sobre ella); donde el de esta pieza queda más cerca que eso, se baja.
    `tallado`: otra forma de tallar sobre la misma rejilla, `tallado(ocupado, h, paso, lo, M) -> máscara` (la usa
    `incrustacion_virtual.py`: saca sólo la cavidad); sin él, la corona completa de `tallar`."""
    parche, gin, M = _pieza(arco, etiquetas, fdi)
    sel = etiquetas == fdi
    borde = _bordes_ordenados(parche.faces)[0]
    # la vía de inserción: el eje de menor retención cerca del inicial (la pieza puede estar inclinada en el arco)
    z_ins = eje_de_menor_retencion(parche.face_normals, parche.area_faces, M[2, :3]) if eje is None \
        else np.asarray(eje, float) / np.linalg.norm(eje)
    M = _marco(z_ins, parche.vertices[gin].mean(0))
    Mi = np.linalg.inv(M)
    vl, gl = _a_marco(M, parche.vertices), _a_marco(M, parche.vertices[gin])
    # altura del margen por ángulo: mediana por sector, huecos interpolados (periódico) y suavizado circular
    sectores = 72
    ang_g = np.arctan2(gl[:, 1], gl[:, 0])
    k_g = ((ang_g + np.pi) / (2 * np.pi) * sectores).astype(int) % sectores
    # percentil bajo por sector: en la tronera, la segmentación etiqueta como encía caras que llegan hasta el contacto
    alt = np.array([np.percentile(gl[k_g == k, 2], 20) if (k_g == k).any() else np.nan for k in range(sectores)])
    # festoneado máximo: la papila sube respecto del margen vestibular ~1–2 mm en posteriores y ~3 mm en anteriores
    # (anatomía gingival). Sin el tope, esos restos subían el margen casi hasta la oclusal en un molar (25/10).
    tope = 3.0 if fdi % 10 <= 3 else 1.5
    alt = np.minimum(alt, np.nanmin(alt) + tope)
    cen = -np.pi + (np.arange(sectores) + 0.5) * 2 * np.pi / sectores
    ok_s = ~np.isnan(alt)
    alt = np.interp(cen, cen[ok_s], alt[ok_s], period=2 * np.pi)
    alt = np.convolve(np.r_[alt[-2:], alt, alt[:2]], np.ones(5) / 5, mode='valid')
    zm_de = lambda th: np.interp(th, cen, alt, period=2 * np.pi)  # noqa: E731

    # EL DIENTE COMO SÓLIDO. El parche de la segmentación trae restos de encía etiquetados como diente: primero se
    # mide la HUELLA de la corona (por ángulo, hasta dónde llega por encima del margen) y se descarta lo que cae
    # afuera. Después se rellena POR COLUMNA a lo largo del eje, entre el punto más bajo y el más alto de cada una
    # (una corona cortada a lo largo de su eje da un solo tramo por columna), y se prolonga hacia apical dentro de la
    # huella cervical (la raíz bajo la encía). La envolvente convexa por corte, que se probó antes, rellenaba esos
    # restos como un triángulo fuera del diente (25/10).
    paso = par.paso_mm
    mp = trimesh.Trimesh(vl, parche.faces, process=False)
    s = np.vstack([trimesh.sample.sample_surface_even(mp, int(mp.area / (paso * paso) * 2) + 1000, seed=0)[0], vl])
    th_s = np.arctan2(s[:, 1], s[:, 0]); r_s = np.hypot(s[:, 0], s[:, 1]); h_s = s[:, 2] - zm_de(th_s)
    k_s = ((th_s + np.pi) / (2 * np.pi) * sectores).astype(int) % sectores

    def radio_por_sector(mascara: np.ndarray) -> np.ndarray:
        rad = np.array([np.percentile(r_s[mascara & (k_s == k)], 98) if (mascara & (k_s == k)).sum() > 5 else np.nan
                        for k in range(sectores)])
        bien = ~np.isnan(rad)
        rad = np.interp(cen, cen[bien], rad[bien], period=2 * np.pi)
        return np.convolve(np.r_[rad[-2:], rad, rad[:2]], np.ones(5) / 5, mode='valid')

    huella = radio_por_sector(h_s > 1.0) + 0.3                       # la corona por encima del margen
    s = s[r_s <= np.interp(th_s, cen, huella, period=2 * np.pi)]
    th_s = np.arctan2(s[:, 1], s[:, 0]); r_s = np.hypot(s[:, 0], s[:, 1]); h_s = s[:, 2] - zm_de(th_s)
    k_s = ((th_s + np.pi) / (2 * np.pi) * sectores).astype(int) % sectores
    cervical = radio_por_sector(np.abs(h_s) < 0.6)                   # el contorno del diente a la altura del margen
    # EL MARGEN EN LA TRONERA DE DOS PILARES CONTIGUOS: el borde de la encía de la segmentación trepa hasta el contacto, y
    # con el tope del festoneado los dos márgenes quedaban a 0,22–0,63 mm (la distancia interdental en el límite
    # amelocementario es ~2 mm: `puente_virtual.SEPARACION_INTERDENTAL`). Donde queda más cerca del margen del vecino que
    # el mínimo, se baja de a 0,2 mm (con un sector a cada lado) —el diente se angosta hacia cervical— hasta llegar o hasta
    # el nivel del margen más bajo de la pieza. Lo que no llega lo ve `puente_virtual.margenes_contiguos`.
    bajado = np.zeros(sectores)
    if vecino_puntos is not None and vecino_minimo_mm > 0:
        def contorno(alt_n):
            nonlocal h_s
            alt[:] = alt_n                                # `zm_de` lee `alt` al llamarse
            h_s = s[:, 2] - zm_de(th_s)
            return radio_por_sector(np.abs(h_s) < 0.6)
        alt_n, bajado, cervical = bajar_margen(alt.copy(), cen, cervical, contorno,
                                               _a_marco(M, np.asarray(vecino_puntos, float)), vecino_minimo_mm)
    # el tamaño de la corona segmentada (ejes principales de su huella y alto sobre el margen): con esto el banco
    # descarta las piezas que la segmentación fundió con un vecino o con encía
    cor = s[h_s > 0]
    xy = cor[:, :2] - cor[:, :2].mean(0)
    _, _, ejes = np.linalg.svd(xy[:: max(1, len(xy) // 5000)], full_matrices=False)
    anchos = np.sort([np.ptp(np.percentile(xy @ e, [1, 99])) for e in ejes])
    alto_corona = float(np.percentile(h_s[h_s > 0], 99.5))

    piso = alt.min() - 2.0
    lo = np.r_[s[:, :2].min(0), piso] - 3 * paso
    dims = np.ceil((np.r_[s[:, :2].max(0), s[:, 2].max()] + 3 * paso - lo) / paso).astype(int) + 1
    idx = np.clip(np.round((s - lo) / paso).astype(int), 0, dims - 1)
    alto_c = np.full(dims[:2], -1); bajo_c = np.full(dims[:2], dims[2])
    np.maximum.at(alto_c, (idx[:, 0], idx[:, 1]), idx[:, 2])
    np.minimum.at(bajo_c, (idx[:, 0], idx[:, 1]), idx[:, 2])
    # columnas sin muestra adentro de la huella (agujeros del muestreo): se cierran
    tiene = alto_c >= 0
    lleno = ndimage.binary_closing(tiene, iterations=2) & ~tiene
    if lleno.any():
        alto_c = np.where(lleno, ndimage.grey_dilation(np.where(tiene, alto_c, -1), size=5), alto_c)
        bajo_c = np.where(lleno, ndimage.grey_erosion(np.where(tiene, bajo_c, dims[2]), size=5), bajo_c)
    gx, gy = np.meshgrid(np.arange(dims[0]), np.arange(dims[1]), indexing='ij')
    px, py = gx * paso + lo[0], gy * paso + lo[1]
    dentro_cerv = np.hypot(px, py) <= np.interp(np.arctan2(py, px), cen, cervical, period=2 * np.pi)
    piso_k = int(round((piso - lo[2]) / paso))
    bajo_c = np.where(dentro_cerv, np.minimum(bajo_c, piso_k), bajo_c)
    gz = np.arange(dims[2])[None, None, :]
    ocupado = (gz >= bajo_c[:, :, None]) & (gz <= alto_c[:, :, None])

    # EL MARGEN DE VERDAD, en 3D: a cada ángulo, la altura del margen sobre el contorno del diente a esa altura. En
    # vestibular y lingual coincide con la línea de la encía; entre dientes, con la curva de la papila interpolada.
    n = 240
    tt = np.linspace(-np.pi, np.pi, n, endpoint=False)
    rr = np.interp(tt, cen, cervical, period=2 * np.pi)
    margen_l = np.stack([rr * np.cos(tt), rr * np.sin(tt), zm_de(tt)], 1)

    # ALTURA SOBRE EL MARGEN: la del margen interpolada en el plano por distancia inversa a sus puntos (suave en
    # todo el diente). Por ángulo alrededor del eje saltaba en el centro, donde el ángulo no está definido, y partía
    # la oclusal de la preparación en pedazos (25/10).
    arbol_m = cKDTree(margen_l[:, :2])

    def zm_xy(xy: np.ndarray) -> np.ndarray:
        d, i = arbol_m.query(xy, k=24)
        w = 1.0 / np.maximum(d, 1e-3) ** 2
        return (w * margen_l[i, 2]).sum(1) / w.sum(1)

    plano = np.stack([gx.ravel() * paso + lo[0], gy.ravel() * paso + lo[1]], 1)
    h = gz * paso + lo[2] - zm_xy(plano).reshape(dims[:2])[:, :, None]

    prep = tallar(ocupado, h, paso, par) if tallado is None else tallado(ocupado, h, paso, lo, M)
    from skimage.measure import marching_cubes
    vv, ff, _, _ = marching_cubes(np.pad(prep, 1).astype(np.float32), 0.5, spacing=(paso,) * 3)
    vv = vv - paso + lo
    pm = trimesh.Trimesh(vv, ff, process=True)
    # sólo por encima del margen
    hv = pm.vertices[:, 2] - zm_xy(pm.vertices[:, :2])
    arriba = hv[pm.faces].min(1) > 0.5 * paso
    pm.update_faces(arriba); pm.remove_unreferenced_vertices()
    pm = mayor_componente(pm)
    # el recorte por altura deja a veces un agujerito de pocos vértices junto al borde: se tapa (si no, la arcada
    # preparada queda abierta en el margen, 25/10)
    pm = trimesh.Trimesh(pm.vertices, tapar_agujeros_chicos(pm.faces), process=False)

    # la arcada preparada: sin la pieza, con la preparación cosida al borde REAL del hueco
    quitar = np.zeros(len(arco.faces), bool)
    # las caras de la pieza que forman su parche mayor (los restos chicos de otra etiqueta quedan)
    clave = cKDTree(parche.vertices)
    d, _ = clave.query(arco.triangles_center[sel])
    quitar[np.where(sel)[0][d < 0.6]] = True
    if sin_restos:
        # LOS RESTOS DEL CONTACTO: en la tronera la segmentación marca caras de esta pieza como encía o como islas sueltas, y
        # ésas quedaban como una aleta de esmalte sin tallar entre dos pilares contiguos (015, 26-27: 75 vértices del
        # escaneo original a 3,6 mm sobre el margen y 0,19 mm del antagonista; la cáscara del 27 los cubría y se metía
        # 510 µm en el antagonista, 11/12). Todo lo que cae adentro del contorno cervical (0,1 mm hacia adentro) y por
        # encima del margen es de esta pieza: el vecino, en el contacto, está por fuera de ese contorno
        cerca_p = cKDTree(parche.vertices).query(arco.triangles_center, distance_upper_bound=3.0)[0] < 3.0
        quitar |= cerca_p & restos_adentro(_a_marco(M, arco.triangles_center), cen, cervical, zm_xy)
    resto = arco.copy(); resto.update_faces(~quitar); resto.remove_unreferenced_vertices()
    # El hueco tiene que ser UN lazo simple. A veces se toca a sí mismo en un vértice (un ocho) y sale partido en dos
    # lazos: se cosía uno y el otro quedaba abierto en el margen (003_26, 25/10). Se sacan las caras de los vértices
    # pellizcados cerca del diente hasta que no quede ninguno, y las islas sueltas de la segmentación.
    c_borde = parche.vertices[borde].mean(0)
    cerca_diente = lambda v: np.linalg.norm(v - c_borde, axis=1) < 12.0  # noqa: E731
    resto = mayor_componente(_sin_pellizcos(resto, cerca_diente))
    preparada, pm, borde_prep, costura = coser_al_hueco(resto, pm, M, cerca_diente)
    # EL MARGEN QUE SE GUARDA es el borde del muñón: está sobre la malla por construcción. El contorno cervical por
    # ángulo (`margen_l`, percentil 98 del radio) quedaba 0,4–0,5 mm por fuera y hasta 1,4 mm despegado de la
    # arcada: la colocación lo leía como un diente un 34 % más ancho (25/10). `margen_l` sigue sirviendo para la
    # altura sobre el margen del tallado, que no necesita estar sobre la superficie.
    margen = _a_marco(Mi, remuestrear_lazo(borde_prep, n))
    # restos de pocos vértices que la costura deja abiertos pegados al margen (pellizcos del escaneo, aristas
    # degeneradas del muñón): se tapan. Sólo los de al lado del margen; el resto del escaneo no se toca
    arbol_margen = cKDTree(margen)
    preparada = trimesh.Trimesh(preparada.vertices, tapar_agujeros_chicos(
        preparada.faces, elegir=lambda l: arbol_margen.query(preparada.vertices[l])[0].min() < 1.0), process=False)
    # la verificación del margen: tiene que estar SOBRE la arcada preparada (es lo que el CAD va a ver)
    despegue = mas_cercano(preparada, margen)[1]
    # y la arcada tiene que quedar CERRADA en la costura: ninguna arista de borde cerca del margen
    # (ni aristas recorridas dos veces en el mismo sentido: caras con la orientación cruzada)
    dirigidas = preparada.faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    ud, cd = _contar_aristas(dirigidas)
    u, cuenta = _contar_aristas(np.sort(dirigidas, axis=1))
    malas = np.vstack([u[cuenta == 1], ud[cd > 1]])
    rendijas = int((arbol_margen.query(preparada.vertices[malas].mean(1))[0] < 0.5).sum()) if len(malas) else 0
    # y SIN PLIEGUES: ningún par de caras que se cruce a ≤ 1 mm del margen (las etapas 5, 6 y 8 miden contra él)
    cruces = cruces_junto_al_margen(preparada.vertices, preparada.faces, margen)

    # medida de lo tallado: distancia de la corona ideal a la preparación, sobre el tercio medio (h > r)
    alto = vl[:, 2] - zm_xy(vl[:, :2])
    medio = vl[(alto > 2 * par.reduccion_axial_mm)]
    dist = mas_cercano(pm, medio[:: max(1, len(medio) // 3000)])[1] if len(medio) else np.array([np.nan])
    return {
        'preparada': preparada,
        'corona_ideal': parche,                                     # en el mundo
        'preparacion': trimesh.Trimesh(_a_marco(Mi, pm.vertices), pm.faces, process=False),
        'margen': margen,                                           # en el mundo, ordenado por ángulo
        'marco': M,
        'medidas': {'margen_bajado_max_mm': round(float(bajado.max()), 3), 'reduccion_mediana_mm': float(np.nanmedian(dist)), 'reduccion_p10_mm': float(np.nanpercentile(dist, 10)),
                    'reduccion_p90_mm': float(np.nanpercentile(dist, 90)), 'vox_preparacion': int(prep.sum()),
                    'vox_diente': int(ocupado.sum()), 'puntos_margen': int(len(margen)),
                    'corona_ancho_menor_mm': float(anchos[0]), 'corona_ancho_mayor_mm': float(anchos[1]),
                    'corona_alto_mm': alto_corona, 'margen_a_malla_max_mm': float(despegue.max()),
                    'aristas_de_borde_en_el_margen': rendijas, 'autointersecciones_en_el_margen': cruces,
                    'costura': costura},
        'parametros': asdict(par),
        '_rejilla': (ocupado, prep, h, lo, paso),                  # para depurar; no se guarda
    }


def guardar_caso(res: dict, antagonista: Path, carpeta: Path, origen: dict) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    res['preparada'].export(carpeta / 'arcada_preparada.stl')
    res['corona_ideal'].export(carpeta / 'corona_ideal.stl')
    res['preparacion'].export(carpeta / 'preparacion.stl')
    # el muñón como SÓLIDO cerrado (con la raíz bajo el margen): lo que el ahuecado necesita para restarlo
    from skimage.measure import marching_cubes
    _, prep, _, lo, paso = res['_rejilla']
    vv, ff, _, _ = marching_cubes(np.pad(prep, 1).astype(np.float32), 0.5, spacing=(paso,) * 3)
    solida = trimesh.Trimesh(_a_marco(np.linalg.inv(res['marco']), vv - paso + lo), ff)
    if solida.volume < 0:          # marching cubes sobre la máscara deja las caras hacia adentro
        solida.invert()
    solida.export(carpeta / 'preparacion_solida.stl')
    trimesh.load(antagonista).export(carpeta / 'antagonista.stl')
    json.dump({'margen_mm': np.round(res['margen'], 4).tolist(), 'marco_mundo_a_pieza': np.round(res['marco'], 6).tolist(),
               'medidas': res['medidas'], 'parametros': res['parametros'], 'origen': origen},
              open(carpeta / 'verdad.json', 'w'), indent=1, ensure_ascii=False)
