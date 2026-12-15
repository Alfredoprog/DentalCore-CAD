"""ENCÍA EN EL PUENTE: la encía artificial (rosa) de un puente que repone también tejido perdido.

Cuando se perdió hueso y encía (un puente sobre implantes, una arcada completa atornillada), los dientes del puente
quedarían largos y con espacios negros: se les agrega una encía artificial —cerámica o resina rosa sobre el puente, o
el puente entero en circonio coloreado— que llega hasta el reborde.

1. La encía de cada unidad: la cápsula convexa de su franja cervical (desde lo más cervical hasta `cubre_mm` más arriba,
   a lo largo del eje) y de esa franja bajada hasta debajo del reborde; la misma que la base de la prótesis total
   (`protesis_total.encia`).
2. Entre dos unidades vecinas (números de pieza consecutivos en la arcada), la cápsula de las dos franjas: llena la
   tronera, donde iría la papila.
3. Por abajo, la encía se corta a `separacion_mm` del reborde en cualquier dirección (el sólido debajo del tejido más la
   separación, `esqueletico._bajo_el_tejido` redondo): con 0 apoya, con más queda el espacio para higienizar.
4. Se le restan los dientes: sale la encía sola (para estratificar en rosa) y el puente entero con su encía (en una
   pieza, para fresar monolítico).

Lo medido: cuánto del cuello cubre la encía en cada unidad (en el medio del diente) y cuánto más sube en la papila, la separación real al reborde (mínima y mediana, en la cara
de abajo), el área que apoya, y si la encía salió en una pieza. `cubre_mm` y `separacion_mm` los pone quien diseña, con
su fuente: dependen de la línea de la sonrisa, del material y de cómo se va a higienizar.

5. El **festoneado** (con `papila_mm`): la línea de la encía sobre cada diente no es recta sino un arco, como en la
   boca: en el medio del diente (mirado a lo largo de la arcada) cubre `cubre_mm` del cuello y hacia los costados sube en
   parábola hasta `cubre_mm + papila_mm` donde se toca con el vecino: la papila. La encía se recorta debajo de esa
   superficie (el mínimo de las parábolas de todas las unidades; entre dos vecinas se cruzan en la punta de la papila).
   La dirección de la arcada en cada unidad sale de sus vecinas; el ancho, de su franja cervical.

6. Las **eminencias de las raíces** (con `eminencia_mm`): sobre la cara vestibular de cada unidad, un abultamiento a lo
   largo de la raíz, del ancho del cuello del diente, que nace en la línea de la encía (en el medio del diente), sobresale
   `eminencia_mm` de la cara a mitad de camino hasta el reborde y se desvanece hacia los dos extremos (perfil 4t(1−t)).
   Va antes del festoneado y de la separación: los dos lo recortan como al resto. La dirección vestibular es la del marco
   de cada pieza (el encerado y el montaje la traen).

7. Las **depresiones entre las raíces** (con `depresion_mm`): en la tronera vestibular de cada par de vecinas, un
   canal de sección circular a lo largo de la raíz (radio: un cuarto de la distancia entre los centros de los dos
   cuellos, así no llega a las eminencias) que se hunde `depresion_mm` adentro de la cara que había, medido sobre la
   línea de la tronera, con el mismo perfil 4t(1−t): nada en la línea de la encía ni en el reborde. Va después de las
   eminencias y antes del festoneado.

8. La **cara de abajo convexa** (con `base_convexa`): en vez de bajar la franja de cada unidad hasta debajo del reborde
   (y recortarla a la separación, que deja la cara de abajo cóncava copiando el reborde), cada fila de vecinas es un
   barrido: un corte vestíbulo-lingual cada 0,5 mm, perpendicular al mesial de cada diente (girando de uno al otro), y en
   cada corte la parábola que va del borde lingual de la franja al vestibular (a la altura del cuello) y baja hasta
   tocar el reborde corrido la separación: toca en la cresta y sube hacia los dos lados, como un póntico ovoide o de
   silla modificada, y el hilo pasa. Es lo que pide la guía de diseño protésico contra la periimplantitis: superficie
   interna lisa, pulida y convexa, sin concavidades, en contacto leve con el tejido (CDEWorld, curso 23201 «Prosthetic
   Design to Reduce the Risk of Peri-Implantitis», que retoma el 1.er Consenso Global de guías clínicas, grupo 4, Clin
   Oral Implants Res 2026). La guía no da una curvatura: no hay cota nueva, la forma sale del cuello y del reborde. Se
   mide cuánto se aparta la cara de abajo de su envolvente convexa en cortes de 0,1 mm (`base.concavidad_max_mm`), y
   dónde el reborde queda por encima de la cuerda entre los dos bordes (`base.falta_mm`: ahí ninguna cara convexa entra).

Lo que NO hace: la línea de transición escondida bajo el labio (depende de la línea de la sonrisa del paciente, que
sale de una foto, no del escaneo: hoy la pone quien diseña con `cubre_mm`). Ver docs/general-deuda.md.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from distancia import mas_cercano

import ferula
from esqueletico import _bajo_el_tejido

#: la encía de cada unidad baja hasta esto por debajo de lo más bajo del reborde debajo de ella (después se corta)
BAJAR_MM = 2.0
#: radio en planta (mm) alrededor de cada unidad donde se busca el reborde que tiene debajo
RADIO_REBORDE_MM = 6.0
#: LO QUE QUEDA SUELTO después de restar el reborde y los dientes y pesa menos que esto (un cubo de 0,8 mm) es una lámina
#: del recorte, no encía: no se fresa ni se estratifica. Se saca de la malla y se cuenta (`medido.laminas_mm3`). Medido:
#: una de 0,079 mm³ en el extremo distal del 17 de la herradura con la cara de abajo convexa.
LAMINA_MM3 = 0.5
#: Un rayo que no pega en el escaneo debajo de la encía (un agujero chico de la malla) toma lo más alto del escaneo a esta
#: distancia, no de la arcada entera (`esqueletico._bajo_el_tejido`): medido en el reborde de Mendeley, 4 mm de más.
RELLENO_MM = 1.0
#: un vértice está «sobre» otra superficie a menos de esto (mm)
SOBRE_MM = 0.02


@dataclass
class CotasEncia:
    cubre_mm: float
    separacion_mm: float
    fuente: str
    papila_mm: float = 0.0      # 0 = la línea recta de antes; > 0, el festoneado
    eminencia_mm: float = 0.0   # 0 = sin eminencias; > 0, cuánto sobresale cada raíz por vestibular
    depresion_mm: float = 0.0   # 0 = sin depresiones; > 0, cuánto se hunde la tronera vestibular entre dos raíces
    base_convexa: bool = False  # la cara de abajo convexa, tocando sólo la cresta (punto 8 del docstring)

    def verificar(self) -> None:
        f = (self.fuente or "").strip()
        if not f or "supuest" in f.lower():
            raise ValueError("Falta la fuente de las cotas de la encía (cuánto del cuello cubre y la separación al "
                             "reborde). Sin fuente no hay encía.")
        for nombre, v, lo, hi in (("encía sobre el cuello", self.cubre_mm, 0.5, 8.0),
                                  ("separación al reborde", self.separacion_mm, 0.0, 3.0)):
            if not np.isfinite(v) or not lo <= v <= hi:
                raise ValueError(f"{nombre} de {v} mm: fuera de rango ({lo} a {hi}).")
        if self.papila_mm and not (np.isfinite(self.papila_mm) and 0.5 <= self.papila_mm <= 5.0):
            raise ValueError(f"papila de {self.papila_mm} mm: fuera de rango (0,5 a 5).")
        if self.eminencia_mm and not (np.isfinite(self.eminencia_mm) and 0.2 <= self.eminencia_mm <= 3.0):
            raise ValueError(f"eminencia de {self.eminencia_mm} mm: fuera de rango (0,2 a 3).")
        if self.depresion_mm and not (np.isfinite(self.depresion_mm) and 0.2 <= self.depresion_mm <= 2.0):
            raise ValueError(f"depresión de {self.depresion_mm} mm: fuera de rango (0,2 a 2).")
        if self.base_convexa and self.eminencia_mm:
            raise ValueError("la cara de abajo convexa y las eminencias no se combinan: la eminencia baja hasta el "
                             "reborde por vestibular y colgaría debajo de la cara convexa. Elegir una de las dos.")


def concavidad(Vm: np.ndarray, Fm: np.ndarray, n: np.ndarray, R, planta: np.ndarray, mesial, reborde=None,
               hasta_mm: float = 0.0, tramo_mm: float = 0.1) -> float | None:
    """Cuánto se hunde la cara de abajo (normal·eje < −0,2) debajo de UNA unidad (en planta, adentro de su franja
    `planta`) respecto de su envolvente convexa EN EL CORTE vestíbulo-lingual: por tramos de `tramo_mm` a lo largo de
    `mesial`, la envolvente en el plano (vestibular, oclusal) de lo de abajo y el techo de la encía; 0 si es convexa. Es el
    perfil que recorre el hilo al pasar por debajo (el de un póntico de silla); a lo largo de la arcada, la unión de las
    cápsulas de las vecinas deja un pliegue que no es eso (medido en los anteriores de la herradura). La cara de abajo se
    muestrea (un corte plano deja triángulos grandes, y con sus pocos vértices la envolvente pasaría por ellos: daba 0
    sobre una cara cóncava). Con `reborde`, sólo la cara interna, a menos de `hasta_mm` de él (la pared que abraza el
    cuello del diente también mira un poco hacia abajo, porque el diente se angosta hacia cervical: 1,39 mm en el 26)."""
    import trimesh
    from scipy.spatial import ConvexHull, Delaunay
    m = trimesh.Trimesh(Vm, Fm, process=False)
    zona = Delaunay(planta)
    mw = np.asarray(mesial, float) - float(np.asarray(mesial, float) @ n) * n
    mw = mw / np.linalg.norm(mw)
    # las caras que miran a mesial o distal (los extremos de la unidad) no son el perfil vestíbulo-lingual: en un tramo
    # su pendiente a lo largo de la arcada se vería como una nube y daría una concavidad falsa (0,56 en el analítico)
    abajo = ((m.face_normals @ n) < -0.2) & (np.abs(m.face_normals @ mw) < 0.5)
    if not abajo.any():
        return None
    sub = m.submesh([np.flatnonzero(abajo)], append=True)
    Q, _ = trimesh.sample.sample_surface(sub, int(np.clip(sub.area / 0.02, 500, 40000)), seed=0)
    Q = Q[zona.find_simplex((Q @ R.T)[:, :2]) >= 0]
    if reborde is not None and len(Q):
        Q = Q[mas_cercano(reborde, Q)[1] <= hasta_mm]
    if len(Q) < 8:
        return None
    techo = float((Vm[zona.find_simplex((Vm @ R.T)[:, :2]) >= 0] @ n).max())
    ml = np.asarray(R @ mw)[:2]
    ml = ml / np.linalg.norm(ml)
    vl = np.array([-ml[1], ml[0]])
    L = Q @ R.T
    s_, t_, z_ = L[:, :2] @ ml, L[:, :2] @ vl, Q @ n
    peor = 0.0
    for k in np.unique(np.floor(s_ / tramo_mm)):
        e = np.floor(s_ / tramo_mm) == k
        if e.sum() < 4 or np.ptp(t_[e]) < 0.5:
            continue
        P2 = np.c_[t_[e], z_[e]]
        P2 = np.vstack([P2, [[t_[e].min(), techo], [t_[e].max(), techo]]])
        h = ConvexHull(P2)
        d = -(h.equations[:, :2] @ P2[:-2].T + h.equations[:, 2:3])   # adentro: positivo
        peor = max(peor, float(np.clip(d.min(0), 0, None).max()))
    return peor


#: Hasta dónde llega un corte de la cara de abajo desde la línea de centros (la mitad del ancho de un molar es ~6 mm; el
#: diente del otro lado de la arcada está a más de 25)
CORTE_MM = 9.0


def base_por_cortes(bandas: list, Lo: np.ndarray, R, mesiales: list, paso_mm: float = 0.5, n_perfil: int = 24):
    """La encía de una fila de unidades vecinas con la cara de abajo convexa en cada corte vestíbulo-lingual (el que
    recorre el hilo): a lo largo de la línea que une sus centros, un corte cada `paso_mm`; en cada uno el perfil es la
    parábola que va del borde lingual de la franja al vestibular y baja hasta tocar `Lo` (el reborde ya dilatado por la
    separación, en el marco local), y arriba la cierra lo más alto de la franja. `bandas`: [(fdi, franja local)] en orden
    de arcada; `mesiales`: el mesial de cada una (local): los cortes van perpendiculares a él en cada diente y giran de
    uno al otro entre dos vecinos (perpendiculares a la línea de centros, en la curva de los molares el corte cruzaba en
    diagonal 11 mm de franja y medía 1,3 mm de concavidad donde no la había en el corte del diente). Devuelve (V mundo, F, falta por unidad): lo que el reborde queda por
    encima de la cuerda entre los dos bordes, donde ninguna cara convexa entra (0 si entra)."""
    from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
    puntos = np.vstack([b for _, b in bandas])
    dueno = np.concatenate([[f] * len(b) for f, b in bandas])
    cs = [b[:, :2].mean(0) for _, b in bandas]
    if len(cs) == 1:
        d = np.asarray(mesiales[0], float)[:2]
        d = d / np.linalg.norm(d)
        pr = (bandas[0][1][:, :2] - cs[0]) @ d
        linea = [cs[0] + d * pr.min(), cs[0] + d * pr.max()]
    else:
        d0, d1 = cs[1] - cs[0], cs[-1] - cs[-2]
        d0, d1 = d0 / np.linalg.norm(d0), d1 / np.linalg.norm(d1)
        linea = ([cs[0] + d0 * float(((bandas[0][1][:, :2] - cs[0]) @ d0).min())] + cs
                 + [cs[-1] + d1 * float(((bandas[-1][1][:, :2] - cs[-1]) @ d1).max())])
    linea = np.asarray(linea)
    largo = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(linea, axis=0), axis=1))]
    s = np.arange(0.0, largo[-1] + 1e-9, paso_mm)
    S = np.c_[np.interp(s, largo, linea[:, 0]), np.interp(s, largo, linea[:, 1])]
    T = np.gradient(S, axis=0)
    T = T / np.linalg.norm(T, axis=1)[:, None]
    # el mesial de cada diente, dado vuelta para que vaya como la línea, e interpolado entre centros
    pos = largo[1:-1] if len(cs) > 1 else np.array([largo[-1] / 2])
    M = []
    for i, m in enumerate(mesiales):
        m = np.asarray(m, float)[:2]
        m = m / np.linalg.norm(m)
        t_ = T[np.argmin(np.abs(s - pos[i]))]
        M.append(m if m @ t_ >= 0 else -m)
    M = np.asarray(M)
    T = np.c_[np.interp(s, pos, M[:, 0]), np.interp(s, pos, M[:, 1])]
    T = T / np.linalg.norm(T, axis=1)[:, None]
    Vt = np.c_[-T[:, 1], T[:, 0]]
    ancho = paso_mm * 0.6
    n = len(S)
    ta, za, tb, zb, top = (np.full(n, np.nan) for _ in range(5))
    quien = np.zeros(n, int)
    for i in range(n):
        q = puntos[:, :2] - S[i]
        # sólo la franja de acá: la recta del corte, larga, cruza el paladar y toma los dientes del otro lado
        e = (np.abs(q @ T[i]) < ancho) & (np.linalg.norm(q, axis=1) < CORTE_MM)
        if e.sum() < 3:
            continue
        t, z = q[e] @ Vt[i], puntos[e, 2]
        # el borde: lo más lingual y lo más vestibular de la franja, a la altura más baja ahí (el cuello, no la corona)
        ta[i], tb[i] = t.min(), t.max()
        za[i], zb[i], top[i] = z[t < ta[i] + 0.3].min(), z[t > tb[i] - 0.3].min(), z.max()
        quien[i] = dueno[np.flatnonzero(e)[np.argmin(np.abs(q[e] @ T[i]))]]
    hay = np.isfinite(ta)
    if hay.sum() < 2:
        raise ValueError("la franja de las unidades no alcanza para los cortes de la cara de abajo.")
    for x in (ta, za, tb, zb, top):
        x[~hay] = np.interp(np.flatnonzero(~hay), np.flatnonzero(hay), x[hay])
    for i in np.flatnonzero(~hay):
        quien[i] = quien[np.flatnonzero(hay)[np.argmin(np.abs(np.flatnonzero(hay) - i))]]
    w = max(1, int(round(1.5 / paso_mm)))
    za, zb = (uniform_filter1d(x, size=w, mode="nearest") for x in (za, zb))
    ta, tb = minimum_filter1d(ta, size=w, mode="nearest"), maximum_filter1d(tb, size=w, mode="nearest")   # promediados, entraban en el diente
    top = np.maximum(maximum_filter1d(top, size=w, mode="nearest"), np.maximum(za, zb)) + 0.3   # promediado, cubría menos
    k = np.full(n, np.inf)
    falta = np.zeros(n)
    for i in range(n):
        q = Lo[:, :2] - S[i]
        e = np.abs(q @ T[i]) < ancho
        t, zo = q[e] @ Vt[i], Lo[e, 2]
        adentro = (t > ta[i]) & (t < tb[i])
        if not adentro.any():
            continue
        t, zo = t[adentro], zo[adentro]
        cuerda = za[i] + (zb[i] - za[i]) * (t - ta[i]) / (tb[i] - ta[i])
        kk = (cuerda - zo) / ((t - ta[i]) * (tb[i] - t))
        k[i] = max(float(kk.min()), 0.0)
        falta[i] = max(float((zo - cuerda).max()), 0.0)
    if not np.isfinite(k).any():
        raise ValueError("debajo de las unidades no hay reborde escaneado para la cara de abajo.")
    fin = np.isfinite(k)
    k[~fin] = np.interp(np.flatnonzero(~fin), np.flatnonzero(fin), k[fin])
    k = minimum_filter1d(k, size=3, mode="nearest")      # entre dos cortes, la más alta de los dos: no entra en el reborde
    u = (1 - np.cos(np.linspace(0, np.pi, n_perfil))) / 2         # más puntos cerca de los bordes, donde curva más
    anillos = []
    for i in range(n):
        t = ta[i] + (tb[i] - ta[i]) * u
        z = za[i] + (zb[i] - za[i]) * u + k[i] * (t - ta[i]) * (t - tb[i])
        tt, zz = np.r_[t, tb[i], ta[i]], np.r_[z, top[i], top[i]]
        xy = S[i] + tt[:, None] * Vt[i]
        anillos.append(np.c_[xy, zz] @ R)
    m = n_perfil + 2
    V = np.vstack(anillos)
    caras = []
    for i in range(n - 1):
        for j in range(m):
            a, b, c, d = i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j
            caras += [[a, b, c], [a, c, d]]
    for i, sentido in ((0, 1), (n - 1, -1)):
        for j in range(1, m - 1):
            tri = [i * m, i * m + j, i * m + j + 1]
            caras.append(tri if sentido > 0 else tri[::-1])
    import trimesh
    malla = trimesh.Trimesh(V, np.asarray(caras), process=False)
    trimesh.repair.fix_winding(malla)
    if malla.volume < 0:
        malla.invert()
    por = {}
    for f, x in zip(quien, falta):
        por[int(f)] = max(por.get(int(f), 0.0), round(float(x), 3))
    return np.asarray(malla.vertices), np.asarray(malla.faces), por


def _lugar(fdi: int) -> tuple[int, int]:
    """(arcada, lugar a lo largo de ella): los vecinos en la boca tienen lugares consecutivos (el 11 y el 21 también)."""
    q, u = divmod(int(fdi), 10)
    if q not in (1, 2, 3, 4) or not 1 <= u <= 8:
        raise ValueError(f"pieza {fdi}: no es un número de pieza permanente.")
    return (0 if q in (1, 2) else 1), (1 - u if q in (1, 4) else u)


def _debajo_de(X, Y, Z, R, piso):
    """El sólido debajo de la grilla de alturas `Z` (marco local, en la grilla X, Y) hasta `piso`, en el mundo."""
    import trimesh
    nx, ny = X.shape
    Vh = np.vstack([np.c_[X.ravel(), Y.ravel(), Z.ravel()], np.c_[X.ravel(), Y.ravel(), np.full(X.size, piso)]])
    idx = np.arange(nx * ny).reshape(nx, ny)
    a, b, c, e = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
    caras = [np.c_[a, b, c], np.c_[a, c, e], np.c_[a, c, b] + nx * ny, np.c_[a, e, c] + nx * ny]
    for borde in (idx[:, 0], idx[-1, :], idx[::-1, -1], idx[0, ::-1]):
        p, q = borde[:-1], borde[1:]
        caras += [np.c_[p, p + nx * ny, q], np.c_[q, p + nx * ny, q + nx * ny]]
    m = trimesh.Trimesh(Vh @ R, np.vstack(caras), process=False)
    if m.volume < 0:
        m.invert()
    return np.asarray(m.vertices), np.asarray(m.faces)


def _solido(Vs, Fs):
    import manifold3d as mf
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(Vs, np.float32), tri_verts=np.asarray(Fs, np.uint32)))


def _malla(m):
    s = m.to_mesh()
    return np.asarray(s.vert_properties)[:, :3].astype(float), np.asarray(s.tri_verts).astype(np.int64)


def festoneado(piezas: dict, R, alto_mm: float) -> dict:
    """Lo que hace falta para festonear la encía de una fila de dientes (`piezas` {fdi: {V, F}}) en el marco `R` (z local
    hacia oclusal): por cada diente, lo más cervical, su centro en planta, la dirección de la arcada (hacia sus vecinas,
    números de pieza consecutivos) y hasta dónde llega de cada lado a lo largo de ella —hasta su propia cara en el punto
    de contacto con la vecina, o el borde de su franja cervical de `alto_mm` si no tiene—; y el punto de contacto de
    cada par de vecinas."""
    from scipy.spatial import cKDTree
    loc = {int(f): np.asarray(p["V"], float) @ R.T for f, p in piezas.items()}
    orden = sorted(loc, key=_lugar)
    pares = [(a, b) for a, b in zip(orden, orden[1:])
             if _lugar(a)[0] == _lugar(b)[0] and _lugar(b)[1] - _lugar(a)[1] == 1]
    minimos = {f: float(L[:, 2].min()) for f, L in loc.items()}
    franjas = {f: L[L[:, 2] <= minimos[f] + alto_mm][:, :2] for f, L in loc.items()}
    contactos = {}         # (a, b): (el punto de contacto, lo más cerca de a, lo más cerca de b) en el marco local
    for a_f, b_f in pares:
        d_, i_ = cKDTree(loc[b_f]).query(loc[a_f])
        # lo más cerca; si hay empate (dos caras paralelas), lo más oclusal de lo que está a la distancia mínima
        cand = np.flatnonzero(d_ <= d_.min() + 0.05)
        k_ = int(cand[np.argmax(loc[a_f][cand, 2])])
        pa, pb = loc[a_f][k_], loc[b_f][i_[k_]]
        contactos[(a_f, b_f)] = ((pa + pb) / 2, pa, pb)
    marcos = {}
    for fdi in orden:
        c_ = loc[fdi][:, :2].mean(0)
        vec = [f for f in orden if _lugar(f)[0] == _lugar(fdi)[0] and abs(_lugar(f)[1] - _lugar(fdi)[1]) == 1]
        if vec:
            cs = [loc[f][:, :2].mean(0) for f in vec]
            tg = (cs[-1] - cs[0]) if len(cs) == 2 else (cs[0] - c_)
        else:
            q = franjas[fdi] - c_
            tg = np.linalg.eigh(q.T @ q)[1][:, -1]
        tg = tg / max(np.linalg.norm(tg), 1e-12)
        s_ = (franjas[fdi] - c_) @ tg
        w_ = float(np.abs((franjas[fdi] - c_) @ np.array([-tg[1], tg[0]])).max())
        lados = [float(-s_.min()), float(s_.max())]
        for (a_f, b_f), (_, pa, pb) in contactos.items():
            if fdi in (a_f, b_f):
                t_ = float(((pa if fdi == a_f else pb)[:2] - c_) @ tg)       # hasta su propia cara en el contacto
                lados[1 if t_ > 0 else 0] = max(abs(t_), 0.5)
        marcos[fdi] = (c_, tg, lados, w_)
    return {"minimos": minimos, "marcos": marcos, "contactos": contactos, "pares": pares}


def u_festoneado(f: dict, fdi: int, P2, recortar: bool = True):
    """Dónde cae cada punto en planta a lo largo del diente: 0 en su centro, 1 en su contacto (de cada lado)."""
    c_, tg, (a0, a1), _ = f["marcos"][fdi]
    t_ = (np.asarray(P2) - c_) @ tg
    u_ = np.where(t_ < 0, -t_ / a0, t_ / a1)
    return np.clip(u_, 0.0, 1.0) if recortar else u_


def debajo_festoneado(f: dict, cubre_mm: float, papila_mm: float, paso_mm: float, lo, hi, piso: float, techo: float, R):
    """El sólido (en el mundo) debajo de la línea festoneada, en la grilla de `lo` a `hi` (en planta, marco local): sobre
    cada diente, una parábola a lo largo de la arcada que cubre `cubre_mm` en el medio y sube `papila_mm` en cada
    contacto; donde se pisan dos, la más baja. Cada parábola manda sólo en la zona de su diente (hasta media vez más allá
    del contacto, 2 mm afuera de su ancho); fuera de toda zona el sólido llega a `techo` (no recorta)."""
    X, Y = np.meshgrid(np.arange(lo[0], hi[0] + paso_mm, paso_mm), np.arange(lo[1], hi[1] + paso_mm, paso_mm),
                       indexing="ij")
    P2 = np.c_[X.ravel(), Y.ravel()]
    Zt = np.full(len(P2), np.inf)
    for fdi, (c_, tg, _, w_) in f["marcos"].items():
        z_ = f["minimos"][fdi] + cubre_mm + papila_mm * u_festoneado(f, fdi, P2) ** 2
        suya = (u_festoneado(f, fdi, P2, False) <= 1.5) & (np.abs((P2 - c_) @ np.array([-tg[1], tg[0]])) <= w_ + 2.0)
        Zt = np.where(suya, np.minimum(Zt, z_), Zt)
    Zt = np.minimum(Zt, techo)
    return _debajo_de(X, Y, Zt.reshape(X.shape), R, piso)


def marcos_del_puente(piezas: dict, eje, geo: dict | None) -> None:
    """El marco (vestibular, mesial, oclusal) de cada unidad de un puente que llega sin él (la pantalla del puente): el
    mesial sale de la vecina del puente hacia la línea media (la de número anterior; en los centrales, el contralateral),
    o desde la distal si ésa no está; el vestibular, con la misma regla que el encerado (marco derecho con el mesial
    según el lado, `caso.mesial_en_y`). La normal del contorno de la arcada (`geo`) sólo para una unidad sin vecinas: en
    el extremo de un contorno abierto se tuerce hasta 90° (medido en el 17 y el 27 de la herradura)."""
    from caso import mesial_en_y, vestibular_desde_arcada
    z = np.asarray(eje, float)
    z = z / np.linalg.norm(z)
    cen = {f: np.asarray(q["V"], float).mean(0) for f, q in piezas.items()}

    def hacia_la_media(f):
        c, d = divmod(f, 10)
        return (c * 10 + d - 1) if d > 1 else {1: 21, 2: 11, 3: 41, 4: 31}.get(c)

    def hacia_afuera(f):
        c, d = divmod(f, 10)
        return c * 10 + d + 1 if d < 8 else None

    for f, q in piezas.items():
        fm, fd = hacia_la_media(f), hacia_afuera(f)
        if fm in cen:
            m = cen[fm] - cen[f]
        elif fd in cen:
            m = cen[f] - cen[fd]
        elif geo is not None:
            v = vestibular_desde_arcada(geo, cen[f])[0]
            v = v - float(v @ z) * z
            v = v / np.linalg.norm(v)
            q["marco"] = np.column_stack([v, mesial_en_y(f) * np.cross(z, v), z])
            continue
        else:
            raise ValueError(f"la {f} no tiene vecinas en el puente ni arcada de la que sacar el vestibular.")
        m = m - float(m @ z) * z
        m = m / np.linalg.norm(m)
        v = mesial_en_y(f) * np.cross(m, z)
        q["marco"] = np.column_stack([v, mesial_en_y(f) * np.cross(z, v), z])


def vestibular(pieza: dict, R) -> np.ndarray:
    """La dirección vestibular de la pieza en el plano de la arcada (columna 0 de su marco: vestibular, mesial, oclusal)."""
    if pieza.get("marco") is None:
        raise ValueError("la pieza no trae su marco (vestibular, mesial, oclusal): volver a colocarla.")
    v = np.asarray(pieza["marco"], float)[:, 0]
    v = v - float(v @ R[2]) * R[2]
    return v / np.linalg.norm(v)


def eminencia(Vp, R, v, z_arriba: float, z_abajo: float, sobresale_mm: float, anillos: int = 13, lados: int = 24):
    """El sólido de la eminencia de una raíz (en el mundo): la sección es media elipse hacia vestibular (`v`) con el ancho
    mesio-distal del cuello del diente `Vp`, cerrada por detrás adentro de la encía; su punta vestibular está en la cara
    del cuello + `sobresale_mm`·4t(1−t), con t de 0 en `z_arriba` (la línea de la encía) a 1 en `z_abajo` (el reborde),
    alturas en el marco R. Devuelve (vértices, caras) de la cápsula convexa, o None si no hay largo.
    El perfil por el medio es exacto en la cápsula: 4t(1−t) es cóncava."""
    import trimesh
    if z_arriba - z_abajo < 0.5:
        return None
    L = np.asarray(Vp, float) @ R.T
    h = L[:, 2]
    cuello = L[h <= h.min() + 1.0]
    vl = R @ v                                          # en el marco: (x, y, 0)
    ml = np.array([-vl[1], vl[0], 0.0])
    c = cuello[:, :2].mean(0)
    rel = cuello[:, :2] - c
    a = max(0.5, float(np.ptp(rel @ ml[:2])) / 2)        # medio ancho del cuello, mesio-distal
    b0 = float((rel @ vl[:2]).max())                    # hasta la cara vestibular del cuello
    th = np.linspace(-np.pi / 2, np.pi / 2, lados)
    P = []
    for t in np.linspace(0, 1, anillos):
        z = z_arriba + (z_abajo - z_arriba) * t
        b = b0 + sobresale_mm * 4 * t * (1 - t)
        x, y = b * np.cos(th), a * np.sin(th)
        x = np.r_[x, -0.5 * b0, -0.5 * b0]
        y = np.r_[y, a, -a]
        xy = c + np.outer(x, vl[:2]) + np.outer(y, ml[:2])
        P.append(np.c_[xy, np.full(len(xy), z)])
    hull = trimesh.convex.convex_hull(np.vstack(P) @ R)
    return np.asarray(hull.vertices), np.asarray(hull.faces)


def tronera_vestibular(pa: dict, pb: dict, R):
    """La tronera vestibular entre dos vecinas, en el marco R: el punto en planta (el medio de las caras vestibulares de
    los dos cuellos), la dirección vestibular ahí (la suma de las dos), el radio del canal (un cuarto de la distancia
    entre los centros de los cuellos) y la altura del cuello más bajo."""
    out = []
    for pz in (pa, pb):
        Lp = np.asarray(pz["V"], float) @ R.T
        cu = Lp[Lp[:, 2] <= Lp[:, 2].min() + 1.0]
        c = cu[:, :2].mean(0)
        vl = (R @ vestibular(pz, R))[:2]
        out.append((c, vl, c + vl * float(((cu[:, :2] - c) @ vl).max()), float(Lp[:, 2].min())))
    (ca, va, pa_, ha), (cb, vb, pb_, hb) = out
    v = va + vb
    return (pa_ + pb_) / 2, v / np.linalg.norm(v), float(np.linalg.norm(ca - cb)) / 4, min(ha, hb)


def cara_por_vestibular(Ve, Fe, R, c, v, zs) -> np.ndarray:
    """Hasta dónde llega la malla (Ve, Fe) por vestibular sobre la recta vertical que pasa por `c` (planta del marco R),
    en cada altura `zs`: la distancia desde `c` a lo largo de `v` del cruce más vestibular (−inf si no hay malla)."""
    from distancia import lo_mas_alto
    e3 = R.T @ np.r_[v, 0.0]                          # vestibular, en el mundo
    e2 = R[2]                                         # la vertical de la arcada
    e1 = np.cross(e2, e3)
    R2 = np.vstack([e1, e2, e3])
    P = np.c_[np.tile(c, (len(zs), 1)), zs] @ R       # los puntos de la recta, en el mundo
    alto = lo_mas_alto(Ve, Fe, R2, np.c_[P @ e1, P @ e2])
    return alto - float(np.r_[c, 0.0] @ R @ e3)


def alturas_de_la_tronera(Ve, Fe, R, c, v, radio: float, z_arriba: float, z_abajo: float, anillos: int = 13):
    """Las alturas del canal y la cara de antes en cada una (`cara_por_vestibular`): de `z_abajo` hacia arriba mientras
    haya encía o base en la tronera (a menos de `radio` detrás del punto de la tronera; más atrás es el otro lado de la
    arcada, o nada), hasta `z_arriba`. Sin papila, la tronera de la base de una prótesis queda abierta arriba de los
    cuellos y el canal empieza más abajo. Devuelve (zs, bs) o None si quedan menos de 0,5 mm."""
    fino = np.arange(z_abajo, z_arriba, np.sign(z_arriba - z_abajo) * 0.1)
    b = cara_por_vestibular(Ve, Fe, R, c, v, fino)
    malo = ~(b > -radio)
    hasta = fino[np.argmax(malo) - 1] if malo.any() else z_arriba
    if malo.any() and np.argmax(malo) == 0 or abs(hasta - z_abajo) < 0.5:
        return None
    zs = np.linspace(hasta, z_abajo, anillos)
    bs = cara_por_vestibular(Ve, Fe, R, c, v, zs)
    return (zs, bs) if (bs > -radio).all() else None


def canal(c, v, radio: float, zs, bs, hunde_mm: float, R, lados: int = 32):
    """El sólido que se resta para la depresión entre dos raíces (en el mundo): un tubo de sección circular de `radio`
    a lo largo de la tronera, con su punto más hondo `hunde_mm`·4t(1−t) adentro de la cara de antes (`bs`, de
    `cara_por_vestibular`, en cada altura `zs`; t de 0 en la primera a 1 en la última). Anillos de la misma cantidad de
    puntos unidos de a cuadriláteros y tapados en las puntas: cerrado."""
    import trimesh
    m = np.array([-v[1], v[0]])
    th = np.linspace(0, 2 * np.pi, lados, endpoint=False)
    n = len(zs)
    P = []
    for i, (z, b) in enumerate(zip(zs, bs)):
        t = i / (n - 1)
        centro = c + v * (b - hunde_mm * 4 * t * (1 - t) + radio)
        xy = centro + np.outer(radio * np.cos(th), v) + np.outer(radio * np.sin(th), m)
        P.append(np.c_[xy, np.full(lados, z)])
    P = np.vstack(P + [np.r_[P[0][:, :2].mean(0), zs[0]][None], np.r_[P[-1][:, :2].mean(0), zs[-1]][None]])
    F = []
    for i in range(n - 1):
        for k in range(lados):
            a, b_ = i * lados + k, i * lados + (k + 1) % lados
            F += [[a, b_, b_ + lados], [a, b_ + lados, a + lados]]
    arriba, abajo = n * lados, n * lados + 1
    for k in range(lados):
        F += [[arriba, (k + 1) % lados, k], [abajo, (n - 1) * lados + k, (n - 1) * lados + (k + 1) % lados]]
    t_ = trimesh.Trimesh(P @ R, np.asarray(F), process=True)
    if t_.volume < 0:
        t_.invert()
    return np.asarray(t_.vertices), np.asarray(t_.faces)


def medir_eminencia(Le, Lp, vl, z_arriba: float, z_abajo: float) -> float | None:
    """Cuánto sobresale la encía `Le` (en el marco R) por vestibular de la cara del cuello del diente `Lp`, a mitad de
    camino entre la línea de la encía y el reborde, sobre la línea del medio del diente."""
    h = Lp[:, 2]
    cuello = Lp[h <= h.min() + 1.0]
    c = cuello[:, :2].mean(0)
    b0 = float(((cuello[:, :2] - c) @ vl[:2]).max())
    zm = (z_arriba + z_abajo) / 2
    rel = Le[:, :2] - c
    ml = np.array([-vl[1], vl[0]])
    sel = (np.abs(Le[:, 2] - zm) < 0.6) & (np.abs(rel @ ml) < 0.6) & (rel @ vl[:2] > 0)
    return float((rel[sel] @ vl[:2]).max() - b0) if sel.any() else None


def medir_papilas(f: dict, Le, cubre_mm: float, papila_mm: float):
    """La punta de cada papila en la encía terminada (`Le`: sus vértices en el marco local): lo más alto cerca del
    punto de contacto, sobre el cuello más bajo de las dos más lo que cubre. Si los dientes se tocan más abajo que la
    punta pedida, la papila llega hasta el contacto: se avisa. Devuelve (papilas, avisos)."""
    papilas, avisos = [], []
    pedida = f"{papila_mm:g}".replace(".", ",")
    for (a_f, b_f), (pc, _, _) in f["contactos"].items():
        base = min(f["minimos"][a_f], f["minimos"][b_f]) + cubre_mm
        cerca_ = np.linalg.norm(Le[:, :2] - pc[:2], axis=1) < 1.5
        pico = float(Le[cerca_, 2].max()) - base if cerca_.any() else 0.0
        al_contacto = float(pc[2]) - base
        papilas.append({"entre": [int(a_f), int(b_f)], "sube_mm": round(pico, 3), "contacto_mm": round(al_contacto, 3)})
        if pico < min(papila_mm, al_contacto) - 0.2:
            avisos.append(f"la papila entre la {a_f} y la {b_f} sube {pico:.2f} mm, menos que lo pedido "
                          f"({pedida} mm).".replace(".", ",", 1))
        elif al_contacto < papila_mm - 0.2:
            avisos.append(f"entre la {a_f} y la {b_f} los dientes se tocan a {al_contacto:.2f} mm sobre la línea de "
                          f"la encía: la papila llega hasta el contacto, no a los {pedida} mm pedidos.".replace(".", ",", 1))
    return papilas, avisos


def disenar(V: np.ndarray, F: np.ndarray, eje, piezas: dict, cotas: CotasEncia, paso_mm: float = 0.2) -> dict:
    """La encía (ver el docstring del módulo). `V, F`: el escaneo del reborde; `eje`: del reborde hacia la boca;
    `piezas`: {fdi: {V, F}} (las unidades del puente, del encerado)."""
    import trimesh
    from scipy.spatial import ConvexHull, cKDTree

    cotas.verificar()
    if not piezas:
        raise ValueError("no hay unidades: la encía va debajo de los dientes del puente.")
    n = np.asarray(eje, float)
    n = n / np.linalg.norm(n)
    R = ferula.marco(n)
    V, F = np.asarray(V, float), np.asarray(F, np.int64)
    escaneo = trimesh.Trimesh(V, F, process=False)
    L = V @ R.T
    arbol = cKDTree(L[:, :2])

    if cotas.base_convexa and any(pz.get("marco") is None for pz in piezas.values()):
        marcos_del_puente(piezas, n, None)
    franjas, capsulas, minimos, bandas = {}, [], {}, {}
    for fdi, pz in piezas.items():
        Vp = np.asarray(pz["V"], float)
        Lp = Vp @ R.T
        cerca = arbol.query_ball_point(Lp[:, :2].mean(0), RADIO_REBORDE_MM)
        if not cerca:
            raise ValueError(f"la {fdi} no está sobre el reborde.")
        hasta = float(L[cerca, 2].min()) - BAJAR_MM
        h = Lp[:, 2]
        minimos[fdi] = float(h.min())
        franja = Lp[h <= h.min() + cotas.cubre_mm + cotas.papila_mm]
        if cotas.base_convexa:
            bandas[int(fdi)] = franjas[int(fdi)] = franja
            continue
        abajo = franja.copy()
        abajo[:, 2] = hasta
        franjas[int(fdi)] = np.vstack([franja, abajo])
        capsulas.append(franjas[int(fdi)])
    orden = sorted(franjas, key=_lugar)
    pares = [(a, b) for a, b in zip(orden, orden[1:])
             if _lugar(a)[0] == _lugar(b)[0] and _lugar(b)[1] - _lugar(a)[1] == 1]
    falta = {}
    encia = None
    if cotas.base_convexa:
        # el obstáculo es el mismo que el recorte de abajo: el reborde más la separación en cualquier dirección (no sólo
        # en vertical, que en una pendiente o un bulto del escaneo queda más cerca)
        todo0 = np.vstack(list(bandas.values()))[:, :2]
        c0 = todo0[ConvexHull(todo0).vertices]
        c0 = c0 + (c0 - c0.mean(0)) / np.linalg.norm(c0 - c0.mean(0), axis=1)[:, None] * 1.0
        t0 = _bajo_el_tejido(escaneo, R, c0, cotas.separacion_mm, paso_mm, redondo=True, relleno_mm=RELLENO_MM)
        if t0 is None:
            raise ValueError("debajo de las unidades no hay reborde escaneado.")
        Lo = np.asarray(t0[0], float) @ R.T
        Lo = Lo[Lo[:, 2] > Lo[:, 2].min() + 1.0]                    # sin el piso del sólido
        filas, fila = [], [orden[0]]
        for a, b in zip(orden, orden[1:]):
            if (a, b) in pares:
                fila.append(b)
            else:
                filas.append(fila)
                fila = [b]
        filas.append(fila)
        for fila in filas:
            mes = [R @ np.asarray(piezas[f]["marco"], float)[:, 1] for f in fila]
            Vc, Fc, fl = base_por_cortes([(f, bandas[f]) for f in fila], Lo, R, mes)
            falta.update(fl)
            capsulas.append(Vc @ R.T)
            s_ = _solido(Vc, Fc)
            encia = s_ if encia is None else encia + s_
    else:
        for a, b in pares:
            capsulas.append(np.vstack([franjas[a], franjas[b]]))
        for P in capsulas:
            c = trimesh.convex.convex_hull(P @ R)
            s_ = _solido(c.vertices, c.faces)
            encia = s_ if encia is None else encia + s_

    raices = {}
    if cotas.eminencia_mm:
        for fdi, pz in piezas.items():
            Lp = np.asarray(pz["V"], float) @ R.T
            v = vestibular(pz, R)
            vl = R @ v
            cuello = Lp[Lp[:, 2] <= Lp[:, 2].min() + 1.0]
            pv = cuello[:, :2].mean(0) + vl[:2] * float(((cuello[:, :2] - cuello[:, :2].mean(0)) @ vl[:2]).max())
            bajo = arbol.query_ball_point(pv, 1.5)
            if not bajo:
                raise ValueError(f"debajo de la cara vestibular de la {fdi} no hay reborde escaneado para la eminencia.")
            z_arriba = float(Lp[:, 2].min()) + cotas.cubre_mm
            z_abajo = float(L[bajo, 2].max()) + cotas.separacion_mm
            em = eminencia(pz["V"], R, v, z_arriba, z_abajo, cotas.eminencia_mm)
            if em is not None:
                encia = encia + _solido(*em)
                raices[int(fdi)] = (vl, z_arriba, z_abajo)

    troneras = {}
    if cotas.depresion_mm:
        Ve0, Fe0 = _malla(encia)
        for a, b in pares:
            c, v, radio, h0 = tronera_vestibular(piezas[a], piezas[b], R)
            bajo = arbol.query_ball_point(c, 1.5)
            if not bajo:
                raise ValueError(f"debajo de la tronera {a}-{b} no hay reborde escaneado para la depresión.")
            zb = alturas_de_la_tronera(Ve0, Fe0, R, c, v, radio, h0 + cotas.cubre_mm,
                                       float(L[bajo, 2].max()) + cotas.separacion_mm)
            if zb is None:
                continue
            zs, bs = zb
            encia = encia - _solido(*canal(c, v, radio, zs, bs, cotas.depresion_mm, R))
            troneras[(int(a), int(b))] = (c, v, zs, bs)

    fest = festoneado(piezas, R, cotas.cubre_mm + cotas.papila_mm)
    if cotas.papila_mm:
        todo = np.vstack(capsulas)
        Vb, Fb = debajo_festoneado(fest, cotas.cubre_mm, cotas.papila_mm, paso_mm, todo[:, :2].min(0) - 2.0,
                                   todo[:, :2].max(0) + 2.0, float(todo[:, 2].min()) - 5.0,
                                   float(todo[:, 2].max()) + 5.0, R)
        encia = encia ^ _solido(Vb, Fb)

    # por abajo: el reborde más la separación, en planta donde está la encía
    todo = np.vstack(capsulas)[:, :2]
    contorno = todo[ConvexHull(todo).vertices]
    contorno = contorno + (contorno - contorno.mean(0)) / np.linalg.norm(contorno - contorno.mean(0), axis=1)[:, None] * 1.0
    tejido = _bajo_el_tejido(escaneo, R, contorno, cotas.separacion_mm, paso_mm, redondo=True, relleno_mm=RELLENO_MM)
    if tejido is None:
        raise ValueError("debajo de las unidades no hay reborde escaneado.")
    encia = encia - _solido(*tejido)
    dientes = None
    for pz in piezas.values():
        s = _solido(pz["V"], pz["F"])
        dientes = s if dientes is None else dientes + s
    llena = encia                                       # sin los dientes restados: el puente entero se arma con ésta
    encia = encia - dientes
    todos = encia.decompose()
    laminas = [p.volume() for p in todos if p.volume() <= LAMINA_MM3]
    pedazos = sorted((p for p in todos if p.volume() > LAMINA_MM3), key=lambda p: -p.volume())
    if laminas and pedazos:
        import manifold3d as mf
        encia = mf.Manifold.batch_boolean(pedazos, mf.OpType.Add)
    if not pedazos:
        raise ValueError("no queda encía: las unidades apoyan en el reborde.")
    avisos = []
    if len(pedazos) > 1:
        vols = ', '.join(f'{p.volume():.0f}' for p in pedazos)
        if len(pares) == len(orden) - 1:     # todas vecinas: la cortó el reborde, no un hueco entre unidades
            avisos.append(f"la encía salió en {len(pedazos)} pedazos ({vols} mm³) aunque las unidades son vecinas: el "
                          f"reborde más la separación la corta (las unidades apoyan en él o casi).")
        else:
            avisos.append(f"la encía salió en {len(pedazos)} pedazos ({vols} mm³): entre unidades que no son vecinas en "
                          f"la arcada no se une. Si es un solo puente, falta una unidad en el medio.")
    Ve, Fe = _malla(encia)
    me = trimesh.Trimesh(Ve, Fe, process=False)
    # con la encía ya sin los dientes, la unión los dejaría tocándose cara contra cara y salen dos cáscaras: se une la llena
    entera = llena + dientes
    Vt, Ft = _malla(entera)
    mt = trimesh.Trimesh(Vt, Ft, process=False)

    # la cara de abajo: lo que mira al reborde (normal·eje < −0,2) y está a menos de 3 mm de él
    centros = me.triangles_center
    abajo = (me.face_normals @ n) < -0.2
    d = mas_cercano(escaneo, centros[abajo])[1] if abajo.any() else np.zeros(0)
    cerca = d < cotas.separacion_mm + 3.0
    separacion = ({"min_mm": round(float(d[cerca].min()), 3), "mediana_mm": round(float(np.median(d[cerca])), 3),
                   "caras": int(cerca.sum())} if cerca.any() else None)
    if separacion is not None and cotas.base_convexa:
        # convexa, toca sólo en la línea de la cresta: lo más cerca está en los vértices, no en el centro de una cara
        dv = mas_cercano(escaneo, me.vertices[np.unique(me.faces[abajo].ravel())])[1]
        separacion["min_mm"] = round(float(min(separacion["min_mm"], dv.min())), 3)
    apoya = float(me.area_faces[np.flatnonzero(abajo)[d < SOBRE_MM + 0.05]].sum()) if abajo.any() else 0.0
    if separacion is None:
        avisos.append("la encía no llega al reborde (a más de 3 mm más la separación): revisar el eje.")
    elif separacion["min_mm"] < cotas.separacion_mm - paso_mm / 2:
        avisos.append(f"la encía queda a {separacion['min_mm']:.2f} mm del reborde, menos que la separación pedida "
                      f"({cotas.separacion_mm} mm).".replace(".", ",", 1))

    medido = {}
    for fdi, pz in piezas.items():
        Vp = np.asarray(pz["V"], float)
        h = Vp @ n
        en_encia = mas_cercano(me, Vp, hasta=SOBRE_MM)[1] < SOBRE_MM
        u = u_festoneado(fest, int(fdi), (Vp @ R.T)[:, :2])
        medio = en_encia & (u < 0.15)
        cubre = float(h[medio].max() - h.min()) if medio.any() else (float(h[en_encia].max() - h.min()) if en_encia.any() else 0.0)
        sube = float(h[en_encia].max() - h.min()) - cubre if en_encia.any() else 0.0
        al = float(mas_cercano(escaneo, Vp[h <= h.min() + 1.0])[1].min())
        medido[int(fdi)] = {"encia_sobre_el_cuello_mm": round(cubre, 3), "sube_sobre_el_diente_mm": round(sube, 3),
                            "al_reborde_mm": round(al, 3)}
        if cubre < cotas.cubre_mm - 0.1:
            avisos.append(f"en la {fdi} la encía cubre {cubre:.2f} mm del cuello, menos que lo pedido "
                          f"({cotas.cubre_mm} mm): la unidad está muy cerca del reborde y la separación se lo come."
                          .replace(".", ",", 1))
        if al < cotas.separacion_mm:
            avisos.append(f"la {fdi} queda a {al:.2f} mm del reborde, menos que la separación pedida: el diente mismo "
                          f"está más cerca que la encía. Subirlo o desgastarlo por cervical.".replace(".", ",", 1))
    if raices:
        Le = np.asarray(me.vertices) @ R.T
        for fdi, (vl, za, zb) in raices.items():
            e = medir_eminencia(Le, np.asarray(piezas[fdi]["V"], float) @ R.T, vl, za, zb)
            medido[fdi]["eminencia_mm"] = None if e is None else round(e, 3)
            if e is None or e < cotas.eminencia_mm - 0.15:
                avisos.append(f"en la {fdi} la eminencia sobresale {0 if e is None else e:.2f} mm, menos que lo pedido "
                              f"({cotas.eminencia_mm:g} mm): el reborde está muy cerca de la línea de la encía o el "
                              f"festoneado se la come.".replace(".", ",", 1).replace(f"{cotas.eminencia_mm:g}", f"{cotas.eminencia_mm:g}".replace(".", ",")))
    depresiones = {}
    for (a, b), (c, v, zs, bs) in troneras.items():
        i = len(zs) // 2
        ahora = float(cara_por_vestibular(Ve, Fe, R, c, v, zs[i:i + 1])[0])
        hunde = float(bs[i] - ahora) if np.isfinite(ahora) else None
        depresiones[f"{a}-{b}"] = None if hunde is None else round(hunde, 3)
        if hunde is None or abs(hunde - cotas.depresion_mm) > 0.15:
            avisos.append(f"entre la {a} y la {b} la depresión se hunde {0 if hunde is None else hunde:.2f} mm, no lo "
                          f"pedido ({cotas.depresion_mm:g} mm): el festoneado o el reborde la cortan.".replace(".", ","))
    papilas = []
    if cotas.papila_mm:
        papilas, av = medir_papilas(fest, np.asarray(me.vertices) @ R.T, cotas.cubre_mm, cotas.papila_mm)
        avisos += av
    base = None
    if cotas.base_convexa:
        conc = {int(f): concavidad(Ve, Fe, n, R, franjas[int(f)][:, :2], np.asarray(piezas[f]["marco"], float)[:, 1], escaneo,
                                   cotas.separacion_mm + 2.0) for f in piezas}
        medidas = [x for x in conc.values() if x is not None]
        base = {"convexa": True, "concavidad_max_mm": round(max(medidas), 3) if medidas else None, "falta_mm": falta,
                "por_unidad": {f: None if x is None else round(x, 3) for f, x in conc.items()}}
        for f, x in conc.items():
            if x is None:
                lejos = f"{cotas.separacion_mm + 2.0:g}".replace(".", ",")
                avisos.append(f"debajo de la {f} la cara de abajo no se acerca al reborde (queda a más de {lejos} mm): "
                              f"convexa desde el cuello no llega a la cresta y queda un hueco. Bajar la unidad hacia el "
                              f"reborde, o aceptar el hueco.")
        if medidas and max(medidas) > paso_mm:
            peor = max((f for f in conc if conc[f] is not None), key=lambda f: conc[f])
            avisos.append(f"debajo de la {peor} la cara de abajo se hunde {max(medidas):.2f} mm adentro de su envolvente "
                          f"convexa: el reborde la recortó. Ahí no pasa el hilo; "
                          f"subir la separación o revisar el eje.".replace(".", ",", 1))
    ok = bool(me.is_watertight and len(pedazos) == 1 and separacion is not None
              and (base is None or base["concavidad_max_mm"] is None or base["concavidad_max_mm"] <= paso_mm)
              and separacion["min_mm"] >= cotas.separacion_mm - paso_mm / 2
              and all(m["encia_sobre_el_cuello_mm"] >= cotas.cubre_mm - 0.1 and m["al_reborde_mm"] >= cotas.separacion_mm
                      for m in medido.values()))
    return {"aprueba": ok, "avisos": avisos, "vertices": Ve, "caras": Fe, "entera": (Vt, Ft),
            "estanca": bool(me.is_watertight), "entera_estanca": bool(mt.is_watertight),
            "volumen_mm3": round(float(me.volume), 1) if me.is_watertight else None,
            "medido": {"piezas": medido, "separacion": separacion, "apoya_mm2": round(apoya, 1),
                       "pedazos": len(pedazos), "troneras": [[int(a), int(b)] for a, b in pares],
                       "papilas": papilas, "depresiones": depresiones, "base": base,
                       "laminas_mm3": [round(float(x), 4) for x in laminas]},
            "cotas": cotas}
