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

Lo medido: cuánto del cuello cubre la encía en cada unidad, la separación real al reborde (mínima y mediana, en la cara
de abajo), el área que apoya, y si la encía salió en una pieza. `cubre_mm` y `separacion_mm` los pone quien diseña, con
su fuente: dependen de la línea de la sonrisa, del material y de cómo se va a higienizar.

Lo que NO hace: el festoneado anatómico (papilas modeladas, eminencias de las raíces), la cara de abajo convexa para el
hilo dental (copia el reborde a la separación) ni la línea de transición escondida bajo el labio. Ver
docs/general-deuda.md.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from distancia import mas_cercano

import ferula
from esqueletico import ESQUIRLA_MM3, _bajo_el_tejido

#: la encía de cada unidad baja hasta esto por debajo de lo más bajo del reborde debajo de ella (después se corta)
BAJAR_MM = 2.0
#: radio en planta (mm) alrededor de cada unidad donde se busca el reborde que tiene debajo
RADIO_REBORDE_MM = 6.0
#: un vértice está «sobre» otra superficie a menos de esto (mm)
SOBRE_MM = 0.02


@dataclass
class CotasEncia:
    cubre_mm: float
    separacion_mm: float
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip()
        if not f or "supuest" in f.lower():
            raise ValueError("Falta la fuente de las cotas de la encía (cuánto del cuello cubre y la separación al "
                             "reborde). Sin fuente no hay encía.")
        for nombre, v, lo, hi in (("encía sobre el cuello", self.cubre_mm, 0.5, 8.0),
                                  ("separación al reborde", self.separacion_mm, 0.0, 3.0)):
            if not np.isfinite(v) or not lo <= v <= hi:
                raise ValueError(f"{nombre} de {v} mm: fuera de rango ({lo} a {hi}).")


def _lugar(fdi: int) -> tuple[int, int]:
    """(arcada, lugar a lo largo de ella): los vecinos en la boca tienen lugares consecutivos (el 11 y el 21 también)."""
    q, u = divmod(int(fdi), 10)
    if q not in (1, 2, 3, 4) or not 1 <= u <= 8:
        raise ValueError(f"pieza {fdi}: no es un número de pieza permanente.")
    return (0 if q in (1, 2) else 1), (1 - u if q in (1, 4) else u)


def _solido(Vs, Fs):
    import manifold3d as mf
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(Vs, np.float32), tri_verts=np.asarray(Fs, np.uint32)))


def _malla(m):
    s = m.to_mesh()
    return np.asarray(s.vert_properties)[:, :3].astype(float), np.asarray(s.tri_verts).astype(np.int64)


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

    franjas, capsulas, minimos = {}, [], {}
    for fdi, pz in piezas.items():
        Vp = np.asarray(pz["V"], float)
        Lp = Vp @ R.T
        cerca = arbol.query_ball_point(Lp[:, :2].mean(0), RADIO_REBORDE_MM)
        if not cerca:
            raise ValueError(f"la {fdi} no está sobre el reborde.")
        hasta = float(L[cerca, 2].min()) - BAJAR_MM
        h = Lp[:, 2]
        minimos[fdi] = float(h.min())
        franja = Lp[h <= h.min() + cotas.cubre_mm]
        abajo = franja.copy()
        abajo[:, 2] = hasta
        franjas[int(fdi)] = np.vstack([franja, abajo])
        capsulas.append(franjas[int(fdi)])
    orden = sorted(franjas, key=_lugar)
    pares = [(a, b) for a, b in zip(orden, orden[1:])
             if _lugar(a)[0] == _lugar(b)[0] and _lugar(b)[1] - _lugar(a)[1] == 1]
    for a, b in pares:
        capsulas.append(np.vstack([franjas[a], franjas[b]]))

    encia = None
    for P in capsulas:
        c = trimesh.convex.convex_hull(P @ R)
        s = _solido(c.vertices, c.faces)
        encia = s if encia is None else encia + s

    # por abajo: el reborde más la separación, en planta donde está la encía
    todo = np.vstack(capsulas)[:, :2]
    contorno = todo[ConvexHull(todo).vertices]
    contorno = contorno + (contorno - contorno.mean(0)) / np.linalg.norm(contorno - contorno.mean(0), axis=1)[:, None] * 1.0
    tejido = _bajo_el_tejido(escaneo, R, contorno, cotas.separacion_mm, paso_mm, redondo=True)
    if tejido is None:
        raise ValueError("debajo de las unidades no hay reborde escaneado.")
    encia = encia - _solido(*tejido)
    dientes = None
    for pz in piezas.values():
        s = _solido(pz["V"], pz["F"])
        dientes = s if dientes is None else dientes + s
    llena = encia                                       # sin los dientes restados: el puente entero se arma con ésta
    encia = encia - dientes
    pedazos = sorted((p for p in encia.decompose() if p.volume() > ESQUIRLA_MM3), key=lambda p: -p.volume())
    if not pedazos:
        raise ValueError("no queda encía: las unidades apoyan en el reborde.")
    avisos = []
    if len(pedazos) > 1:
        avisos.append(f"la encía salió en {len(pedazos)} pedazos ({', '.join(f'{p.volume():.0f}' for p in pedazos)} "
                      f"mm³): entre unidades que no son vecinas en la arcada no se une. Si es un solo puente, falta "
                      f"una unidad en el medio.")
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
        cubre = float(h[en_encia].max() - h.min()) if en_encia.any() else 0.0
        al = float(mas_cercano(escaneo, Vp[h <= h.min() + 1.0])[1].min())
        medido[int(fdi)] = {"encia_sobre_el_cuello_mm": round(cubre, 3), "al_reborde_mm": round(al, 3)}
        if cubre < cotas.cubre_mm - 0.1:
            avisos.append(f"en la {fdi} la encía cubre {cubre:.2f} mm del cuello, menos que lo pedido "
                          f"({cotas.cubre_mm} mm): la unidad está muy cerca del reborde y la separación se lo come."
                          .replace(".", ",", 1))
        if al < cotas.separacion_mm:
            avisos.append(f"la {fdi} queda a {al:.2f} mm del reborde, menos que la separación pedida: el diente mismo "
                          f"está más cerca que la encía. Subirlo o desgastarlo por cervical.".replace(".", ",", 1))
    ok = bool(me.is_watertight and len(pedazos) == 1 and separacion is not None
              and separacion["min_mm"] >= cotas.separacion_mm - paso_mm / 2
              and all(m["encia_sobre_el_cuello_mm"] >= cotas.cubre_mm - 0.1 and m["al_reborde_mm"] >= cotas.separacion_mm
                      for m in medido.values()))
    return {"aprueba": ok, "avisos": avisos, "vertices": Ve, "caras": Fe, "entera": (Vt, Ft),
            "estanca": bool(me.is_watertight), "entera_estanca": bool(mt.is_watertight),
            "volumen_mm3": round(float(me.volume), 1) if me.is_watertight else None,
            "medido": {"piezas": medido, "separacion": separacion, "apoya_mm2": round(apoya, 1),
                       "pedazos": len(pedazos), "troneras": [[int(a), int(b)] for a, b in pares]},
            "cotas": cotas}
