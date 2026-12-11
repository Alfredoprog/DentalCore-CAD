"""EL CANAL DEL TORNILLO DE UNA CORONA SOBRE IMPLANTE, MEDIDO.

La chimenea la abre `Geometria` (`perforate_implant_screw_channel_watertight`, de Apex DentalCraft v0.6.6) en el
navegador. Acá se mide lo que dejó, sobre la malla que se va a fabricar:

  · si **atraviesa**: un rayo por el eje, en el centro y a 0,8 del radio en ocho direcciones, no toca la corona. Si toca,
    el destornillador no pasa;
  · el **radio** que quedó (el vértice de la pared más cercano al eje);
  · la **pared** alrededor del canal: desde cada vértice de la pared, la distancia hacia afuera (perpendicular al eje)
    hasta la cara EXTERNA de la corona, cuando esa cara es AXIAL (su normal a más de 45° del eje). Contra la cara
    oclusal que rodea la boca del canal, y contra el techo del intradós donde el canal lo corta, la distancia radial
    tiende a cero por construcción, y no es la pared que se fractura (el techo lo mide el espesor de «Sólido»). Con
    `externos` (1 por vértice de la cara externa, como lo manda la cáscara) el intradós no cuenta; sin él, toda cara. Un canal pegado a una pared la deja delgada, y ahí se fractura; se compara con el espesor mínimo
    del material, el mismo que pide «Sólido»;
  · por dónde **sale**: el punto más alto de la pared a lo largo del eje, y el ángulo entre el eje del canal y el eje de
    inserción de la corona (un canal que sale por vestibular se ve).

El diámetro del canal es del fabricante del implante (el del destornillador y la cabeza del tornillo): sin fuente, no.
"""
from __future__ import annotations

import numpy as np

#: una tolerancia geométrica, no clínica: cuánto puede quedar el canal por debajo del radio pedido por la discretización
#: de la pared (la chimenea de Apex parte el cilindro en segmentos; la cuerda de 48 segmentos sobre r = 1,15 se mete
#: r·(1 − cos(π/48)) ≈ 2,5 µm).
TOLERANCIA_RADIO_MM = 0.01


def en_canal(V, origen, eje, diametro_mm: float) -> np.ndarray:
    """Los vértices de la pared del canal (a la tolerancia de la discretización, más 0,05 mm de la malla)."""
    V = np.asarray(V, float)
    w = np.asarray(eje, float) / np.linalg.norm(eje)
    rel = V - np.asarray(origen, float)
    return np.linalg.norm(rel - np.outer(rel @ w, w), axis=1) < diametro_mm / 2.0 + 0.06


def caras_de_intrados(F, externos, canal_v=None) -> np.ndarray:
    """Las caras del intradós para medir el espesor: las que tienen todos sus vértices marcados como no externos, MENOS
    las de la pared del canal. La chimenea de Apex marca esa pared como intradós (`out_ext.push(false)`, para que las
    herramientas no la toquen), y contra ella el espesor de la boca del canal daba 84 µm en una corona que sin el canal
    tenía 999 (ti-base de banco, 11/12). La pared del canal la mide `medir`, hacia la cara axial."""
    F = np.asarray(F)
    intra = ~np.asarray(externos, bool)
    sel = intra[F].all(1)
    if canal_v is not None:
        sel &= ~np.asarray(canal_v, bool)[F].any(1)
    return F[sel]


def medir(V, F, origen, eje, diametro_mm: float, espesor_minimo_mm: float | None = None, oclusal=None,
          externos=None) -> dict:
    import trimesh

    V, F = np.asarray(V, float), np.asarray(F)
    o = np.asarray(origen, float)
    w = np.asarray(eje, float)
    w = w / np.linalg.norm(w)
    r = diametro_mm / 2.0
    m = trimesh.Trimesh(V, F, process=False)
    from trimesh.ray.ray_triangle import RayMeshIntersector
    rayos = RayMeshIntersector(m)
    u = np.cross(w, [1.0, 0, 0]) if abs(w[0]) < 0.9 else np.cross(w, [0, 1.0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(w, u)
    largo = float(np.ptp(V @ w)) + 20.0
    base = o - w * (largo / 2 + abs((V.mean(0) - o) @ w))
    ang = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    desde = np.vstack([base, base + 0.8 * r * (np.outer(np.cos(ang), u) + np.outer(np.sin(ang), v))])
    toques = rayos.intersects_any(desde, np.tile(w, (len(desde), 1)))
    atraviesa = not bool(toques.any())

    rel = V - o
    a = rel @ w
    rho = np.linalg.norm(rel - np.outer(a, w), axis=1)
    pared_v = np.abs(rho - r) <= 0.06
    avisos: list[str] = []
    res = {"atraviesa": atraviesa, "rayos_que_tocan": int(toques.sum()), "diametro_pedido_mm": diametro_mm}
    if not atraviesa:
        avisos.append("el canal no atraviesa la corona: el destornillador no llega al tornillo. Revisar la posición y el "
                      "eje (tienen que ser los del implante).")
    if not pared_v.any():
        avisos.append("no hay pared de canal a ese radio alrededor del eje: la corona no está perforada ahí.")
        return {**res, "aprueba": False, "avisos": avisos}
    cerca = rho < r + 0.5
    res["radio_min_mm"] = float(rho[cerca].min())
    if res["radio_min_mm"] < r - TOLERANCIA_RADIO_MM:
        avisos.append(f"el canal quedó más angosto que lo pedido: {2 * res['radio_min_mm']:.2f} mm contra {diametro_mm:.2f}.")
    # la pared: hacia afuera desde cada vértice de la pared, perpendicular al eje
    P = V[pared_v]
    radial = (P - o) - np.outer((P - o) @ w, w)
    radial /= np.linalg.norm(radial, axis=1, keepdims=True)
    loc, idx_ray, idx_tri = rayos.intersects_location(P + radial * 1e-3, radial, multiple_hits=True)
    d = np.full(len(P), np.inf)
    if len(loc):
        dist = np.linalg.norm(loc - P[idx_ray], axis=1)
        axial = np.abs(m.face_normals[idx_tri] @ w) < np.cos(np.radians(45))
        ok = (dist > 2e-3) & axial
        ext = np.asarray(externos if externos is not None else [], bool)
        if len(ext) == len(V):
            ok &= ext[F[idx_tri]].all(1)
        np.minimum.at(d, idx_ray[ok], dist[ok])
    fin = np.isfinite(d)
    if fin.any():
        k = int(np.argmin(np.where(fin, d, np.inf)))
        res["pared_min_mm"] = float(d[k])
        res["pared_min_en"] = P[k].tolist()
        if espesor_minimo_mm is not None and d[k] < espesor_minimo_mm:
            avisos.append(f"la pared alrededor del canal baja a {d[k]:.2f} mm y el material pide {espesor_minimo_mm:.2f}: "
                          f"ahí se fractura. Correr el canal hacia el centro o inclinarlo, si el sistema del implante "
                          f"lo permite.")
    alto = P @ w
    res["salida"] = P[int(np.argmax(alto))].tolist()
    if oclusal is not None:
        c = np.asarray(oclusal, float)
        res["angulo_con_insercion_grados"] = float(np.degrees(np.arccos(np.clip(abs(c @ w) / np.linalg.norm(c), 0, 1))))
    res["aprueba"] = bool(atraviesa and not avisos)
    res["avisos"] = avisos
    res["procedencia"] = {"modulo": "Motor/canal_tornillo.py",
                          "chimenea": "Geometria perforate_implant_screw_channel_watertight (Apex DentalCraft v0.6.6, GPL-3.0)"}
    return res
