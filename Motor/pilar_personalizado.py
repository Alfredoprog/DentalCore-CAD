"""El pilar personalizado sobre base de titanio (ti-base): la pieza a medida entre el implante y la corona.

Se arma en el marco del implante (z = su eje, origen = la plataforma), en vóxeles, con tres partes:

· **La emergencia**, de la plataforma al margen: arranca en el cuello que rodea a la ti-base (su radio + el cemento + la
  pared mínima) y sube hasta el margen: recta, o con la curvatura declarada a media altura (− cóncava, + convexa).
  El margen, ángulo por ángulo, es la **altura de la encía** medida en el
  escaneo alrededor del scanbody (donde la encía lo toca) menos la profundidad subgingival declarada; su ancho, la
  elipse MD × VL declarada (MD a lo largo de la arcada).
· **El muñón**, del margen para arriba: la misma elipse menos el hombro (el lugar de la corona en el margen), con la
  convergencia declarada, hasta una tapa plana a la altura declarada sobre el punto más alto del margen.
· **Menos** el alojamiento de la ti-base (Ø + cemento, la altura del fabricante: entra por abajo) y el canal del tornillo.

Lo medido: el ángulo de emergencia en cada dirección (aviso por encima de 30°: más periimplantitis en la revisión de
Soulami 2022; es el de la cuerda plataforma–margen, la tangente media con que se midió) y la tangente más empinada del
perfil, la pared más fina alrededor de la ti-base contra la mínima declarada, el margen (para la corona encima),
el alto del muñón y si la malla es cerrada.

Valores con fuente: los de la ti-base salen del fabricante; la pared mínima, del fabricante del material; la profundidad
subgingival, el hombro, la convergencia, el alto y la curvatura, del protocolo que se siga. Sin fuente no se arma.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

#: Por encima de este ángulo de emergencia, más periimplantitis (implantes a nivel óseo).
ANGULO_EMERGENCIA_MAX_GRADOS = 30.0
FUENTE_ANGULO = ("Soulami S, Slot DE, van der Weijden F. Implant-abutment emergence angle and profile in relation to "
                 "peri-implantitis: a systematic review. Clin Exp Dent Res. 2022;8(4):795-806. doi:10.1002/cre2.594")
#: Direcciones alrededor del eje en las que se mide la encía y se arma el margen.
SECTORES = 72


def _fuente_ok(f: str) -> bool:
    f = str(f or "").strip().lower()
    return bool(f) and "supuest" not in f


@dataclass
class TiBase:
    diametro_mm: float
    alto_mm: float
    holgura_mm: float
    canal_tornillo_mm: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("las medidas de la base de titanio van con su fuente (el fabricante): sin ella no hay pilar.")
        if not (2.0 <= self.diametro_mm <= 6.0):
            raise ValueError(f"Ø de la ti-base de {self.diametro_mm} mm: fuera de rango (2 a 6 mm).")
        if not (2.0 <= self.alto_mm <= 8.0):
            raise ValueError(f"alto de la ti-base de {self.alto_mm} mm: fuera de rango (2 a 8 mm).")
        if not (0.0 <= self.holgura_mm <= 0.15):
            raise ValueError(f"espacio de cemento de {self.holgura_mm} mm: fuera de rango (0 a 0,15 mm).")
        if not (1.0 <= self.canal_tornillo_mm < self.diametro_mm):
            raise ValueError(f"canal del tornillo de {self.canal_tornillo_mm} mm: entre 1 mm y el Ø de la ti-base.")


@dataclass
class Pilar:
    ancho_md_mm: float
    ancho_vl_mm: float
    subgingival_mm: float
    hombro_mm: float
    alto_munon_mm: float
    convergencia_grados: float
    pared_minima_mm: float
    fuente: str
    #: Cuánto se aparta el perfil de emergencia de la recta a media altura, en mm: − cóncavo, + convexo, 0 recto.
    curvatura_emergencia_mm: float = 0.0

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("la forma del pilar (margen subgingival, hombro, alto, convergencia, pared mínima) va con su "
                             "fuente: el protocolo y el fabricante del material. Sin ella no hay pilar.")
        for nombre, v, lo, hi in (("ancho MD", self.ancho_md_mm, 3.0, 14.0), ("ancho VL", self.ancho_vl_mm, 3.0, 14.0),
                                  ("margen subgingival", self.subgingival_mm, 0.0, 3.0),
                                  ("hombro", self.hombro_mm, 0.2, 1.5), ("alto del muñón", self.alto_munon_mm, 2.0, 9.0),
                                  ("convergencia", self.convergencia_grados, 0.0, 30.0),
                                  ("pared mínima", self.pared_minima_mm, 0.2, 2.0),
                                  ("curvatura de la emergencia", self.curvatura_emergencia_mm, -1.5, 1.5)):
            if not (lo <= v <= hi):
                raise ValueError(f"{nombre} de {v}: fuera de rango ({lo} a {hi}).")


def marco(eje, md=None, cerca=None):
    """Los ejes del implante: z = el eje; x = la dirección mesiodistal (la pedida, o la de más largo de la arcada cerca
    del implante: el eje principal de `cerca` proyectado al plano), y = z × x."""
    z = np.asarray(eje, float)
    z = z / np.linalg.norm(z)
    if md is None:
        if cerca is None or len(cerca) < 10:
            raise ValueError("sin dirección mesiodistal ni arcada alrededor para medirla.")
        q = cerca - cerca.mean(0)
        q = q - np.outer(q @ z, z)
        md = np.linalg.eigh(q.T @ q)[1][:, -1]
    x = np.asarray(md, float) - (np.asarray(md, float) @ z) * z
    if np.linalg.norm(x) < 1e-6:
        raise ValueError("la dirección mesiodistal es paralela al eje del implante.")
    x = x / np.linalg.norm(x)
    return np.vstack([x, np.cross(z, x), z])


def distancia_al_scanbody(Vs, Fs, P, separacion_mm=0.05):
    """La distancia de cada punto de `P` a la superficie del scanbody, por vecino más cercano sobre una muestra densa de
    su superficie (los vértices + puntos repartidos cada ~`separacion_mm`). El error es menor que esa separación; el
    cálculo exacto triángulo por triángulo tarda ~4 ms por punto contra un scanbody de fabricante (120 mil caras): minutos
    con un escaneo entero."""
    import trimesh
    from scipy.spatial import cKDTree
    sb = trimesh.Trimesh(np.asarray(Vs, float), np.asarray(Fs), process=False)
    n = int(min(2_000_000, max(1000, sb.area / separacion_mm ** 2)))
    muestra = np.vstack([sb.vertices, trimesh.sample.sample_surface_even(sb, n, radius=separacion_mm * 0.7, seed=0)[0]])
    return cKDTree(muestra).query(np.asarray(P, float))[0]


def altura_encia(V, plataforma, R, scanbody=None, radio_busca_mm=6.0, cerca_mm=0.3):
    """La altura de la encía alrededor del implante, en cada sector: entre los puntos del escaneo que NO son del
    scanbody, los más cercanos al eje (los que lo tocan) y su altura sobre la plataforma. Devuelve (alturas por sector,
    sectores medidos)."""
    L = (np.asarray(V, float) - plataforma) @ R.T
    r = np.hypot(L[:, 0], L[:, 1])
    sel = (r <= radio_busca_mm) & (L[:, 2] > -1.0) & (L[:, 2] < 12.0)
    if scanbody is not None:
        cand = np.nonzero(sel)[0]
        d = distancia_al_scanbody(*scanbody, np.asarray(V, float)[cand])
        sel[cand[d < 0.15]] = False
    L, r = L[sel], r[sel]
    th = np.mod(np.arctan2(L[:, 1], L[:, 0]), 2 * np.pi)
    k = np.minimum((th / (2 * np.pi) * SECTORES).astype(int), SECTORES - 1)
    h = np.full(SECTORES, np.nan)
    for s in range(SECTORES):
        en = k == s
        if en.sum() < 3:
            continue
        rs = r[en]
        h[s] = float(np.median(L[en, 2][rs <= rs.min() + cerca_mm]))
    medidos = int(np.isfinite(h).sum())
    if medidos < 0.7 * SECTORES:
        raise ValueError(f"la encía alrededor del implante se ve en {medidos} de {SECTORES} direcciones: hace falta el "
                         f"escaneo con el scanbody alineado y la encía alrededor.")
    i = np.arange(SECTORES)
    ok = np.isfinite(h)
    h = np.interp(i, i[ok], h[ok], period=SECTORES)
    # suavizado circular de tres sectores (15°): una miga del escaneo no hace un pico en el margen
    h = (np.roll(h, 1) + h + np.roll(h, -1)) / 3.0
    return h, medidos


def disenar(V, plataforma, eje, tibase: TiBase, pilar: Pilar, md=None, scanbody=None, paso=0.05):
    from scipy import ndimage

    from solido_corona import Solido, a_malla, avisos_de_cierre, sin_restos

    tibase.verificar()
    pilar.verificar()
    P = np.asarray(plataforma, float)
    Vw = np.asarray(V, float)
    cerca = Vw[np.linalg.norm(Vw - P, axis=1) < 10.0]
    R = marco(eje, md, cerca)
    hg, medidos = altura_encia(Vw, P, R, scanbody)
    hm = hg - pilar.subgingival_mm
    if hm.min() < 0.5:
        raise ValueError(f"el margen quedaría a {hm.min():.2f} mm de la plataforma: la encía está casi al ras del "
                         f"implante para un pilar con {pilar.subgingival_mm} mm subgingival.")
    rt = tibase.diametro_mm / 2 + tibase.holgura_mm
    r0 = rt + pilar.pared_minima_mm
    th_s = (np.arange(SECTORES) + 0.5) / SECTORES * 2 * np.pi
    a, b = pilar.ancho_md_mm / 2, pilar.ancho_vl_mm / 2
    rm = a * b / np.sqrt((b * np.cos(th_s)) ** 2 + (a * np.sin(th_s)) ** 2)
    if rm.min() - pilar.hombro_mm < tibase.canal_tornillo_mm / 2 + pilar.pared_minima_mm:
        raise ValueError("el muñón no tiene lugar: el ancho menos el hombro no cubre el canal del tornillo.")
    h_top = float(hm.max() + pilar.alto_munon_mm)
    if tibase.alto_mm >= h_top:
        raise ValueError(f"la ti-base ({tibase.alto_mm} mm) sale por arriba del pilar ({h_top:.2f} mm sobre la "
                         f"plataforma): falta alto de muñón.")
    tg = np.tan(np.radians(pilar.convergencia_grados / 2))
    # el perfil r(t) = r0 + Δ·t + c·4t(1−t), t = z / margen: con |c| ≤ Δ/4 crece siempre (r' = Δ + 4c(1 − 2t) ≥ 0). Más
    # cóncavo se angostaría bajo la pared mínima antes de abrirse; más convexo se pasaría del margen y volvería (un escalón)
    c = pilar.curvatura_emergencia_mm
    delta = rm - r0
    if c and (delta.min() <= 0 or abs(c) > delta.min() / 4 + 1e-9):
        tope = max(float(delta.min()) / 4, 0.0)
        coma = lambda x, f: format(x, f).replace(".", ",")
        raise ValueError(f"con este ancho y esta ti-base la curvatura de la emergencia puede ser como mucho "
                         f"±{coma(tope, '.2f')} mm (pediste {coma(c, '+.2f')}): más cóncava se angosta antes de abrirse, "
                         f"más convexa se pasa del margen.")

    ext = float(rm.max()) + 3 * paso
    xs = np.arange(-ext, ext + paso / 2, paso)
    zs = np.arange(-3 * paso, h_top + 3 * paso, paso)
    X, Y = np.meshgrid(xs, xs, indexing="ij")
    rr = np.hypot(X, Y)
    tt = np.mod(np.arctan2(Y, X), 2 * np.pi)
    per = 2 * np.pi
    th_p = np.concatenate([th_s - per, th_s, th_s + per])
    hm_c = np.interp(tt, th_p, np.tile(hm, 3))
    rm_c = np.interp(tt, th_p, np.tile(rm, 3))
    g = np.zeros((len(xs), len(xs), len(zs)), bool)
    aloj = np.zeros_like(g)
    canal = np.zeros_like(g)
    for k, z in enumerate(zs):
        t = np.clip(z / hm_c, 0, 1)
        emer = (z >= 0) & (z <= hm_c) & (rr <= r0 + (rm_c - r0) * t + c * 4 * t * (1 - t))
        mun = (z > hm_c) & (z <= h_top) & (rr <= rm_c - pilar.hombro_mm - (z - hm_c) * tg)
        aloj[:, :, k] = (z <= tibase.alto_mm) & (rr <= rt)
        canal[:, :, k] = rr <= tibase.canal_tornillo_mm / 2
        g[:, :, k] = (emer | mun) & ~aloj[:, :, k] & ~canal[:, :, k]
    lab, n = ndimage.label(g)
    if n > 1:
        tam = np.bincount(lab.ravel())[1:]
        g = lab == (1 + int(np.argmax(tam)))
    # la pared alrededor de la ti-base: para cada vóxel del pilar, la distancia al alojamiento más la distancia al AIRE de
    # afuera, menos un vóxel (las dos se cuentan de centro a centro). Sobre el segmento que cruza la pared, eso es el
    # grueso; el mínimo sobre todo el pilar es la pared más fina. Lo de afuera no incluye el alojamiento ni el canal (son
    # de adentro) ni lo de abajo de la plataforma (ahí el pilar se apoya en el cuello de la ti-base)
    exterior = ~g & ~aloj & ~canal & (zs > paso / 2)[None, None, :]
    d_ext = ndimage.distance_transform_edt(~exterior, sampling=paso)
    d_aloj = ndimage.distance_transform_edt(~aloj, sampling=paso)
    suma = (d_ext + d_aloj)[g]
    pared = suma[suma < 3.0] - paso
    pared_min = float(pared.min())
    avisos = []
    if pared_min < pilar.pared_minima_mm - paso:
        avisos.append(f"la pared alrededor de la ti-base baja a {pared_min:.2f} mm en {int((pared < pilar.pared_minima_mm - paso).sum())} "
                      f"puntos, por debajo de los {pilar.pared_minima_mm} mm del material: se rompe. Más ancho o más alto "
                      f"de muñón, o una ti-base más baja.")
    ang = np.degrees(np.arctan2(rm - r0, hm))
    ang_tg = np.degrees(np.arctan2(delta + 4 * abs(c), hm))
    if ang.max() > ANGULO_EMERGENCIA_MAX_GRADOS:
        avisos.append(f"el ángulo de emergencia llega a {ang.max():.0f}° (más de {ANGULO_EMERGENCIA_MAX_GRADOS:.0f}°: "
                      f"asociado a más periimplantitis). Más angosto, o el margen más profundo.")

    s = Solido(grilla=g, origen=np.array([xs[0], xs[0], zs[0]]), paso=paso)
    Vl, F = a_malla(s)
    Vw_p = Vl @ R + P
    margen_l = np.c_[rm * np.cos(th_s), rm * np.sin(th_s), hm]
    import trimesh
    m = sin_restos(trimesh.Trimesh(Vw_p, F, process=True), paso)
    medidas = {
        "angulo_emergencia_max_grados": round(float(ang.max()), 1),
        "angulo_emergencia_mediana_grados": round(float(np.median(ang)), 1),
        "angulo_tangente_max_grados": round(float(ang_tg.max()), 1),
        "perfil": "recto" if not c else ("cóncavo" if c < 0 else "convexo"), "curvatura_emergencia_mm": c,
        "pared_minima_medida_mm": round(pared_min, 3),
        "altura_encia_mm": {"min": round(float(hg.min()), 2), "max": round(float(hg.max()), 2)},
        "margen_sobre_plataforma_mm": {"min": round(float(hm.min()), 2), "max": round(float(hm.max()), 2)},
        "alto_total_mm": round(h_top, 2), "alto_munon_mm": pilar.alto_munon_mm,
        "volumen_mm3": round(float(g.sum()) * paso ** 3, 1),
        "cerrada": bool(m.is_watertight), "piezas": int(len(m.split(only_watertight=False))),
        "direcciones_de_encia_medidas": medidos,
        "umbral_angulo": {"grados": ANGULO_EMERGENCIA_MAX_GRADOS, "fuente": FUENTE_ANGULO},
        "fuentes": {"ti_base": tibase.fuente, "pilar": pilar.fuente},
    }
    avisos += avisos_de_cierre(m)
    return {"aprueba": not avisos and m.is_watertight, "avisos": avisos, "V": np.asarray(m.vertices), "F": np.asarray(m.faces),
            "margen": margen_l @ R + P, "marco": R, "medidas": medidas}
