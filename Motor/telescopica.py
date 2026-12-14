"""LA CORONA TELESCÓPICA (doble corona): una corona PRIMARIA cementada sobre el muñón y una SECUNDARIA que entra sobre
ella por fricción y lleva la prótesis removible.

La primaria tiene dos partes: abajo un COLLAR que sigue el contorno del diente en el margen (`collar_mm` de alto), y
arriba la PARED FRESADA: el contorno del margen achicado `hombro_mm` (el escalón donde apoya la secundaria) que se cierra
`conicidad_grados` por pared contra el eje de inserción hasta `alto_mm`. Con varios pilares, el eje es el mismo para
todos (el común del puente) y las paredes quedan paralelas entre sí.

La secundaria es la pared de la primaria agrandada el espacio (radial en la pared, oclusal arriba) más su espesor, y
arranca arriba del collar. Si el espacio radial más el espesor da el hombro, la secundaria sigue el contorno del diente
sin escalón.

CÓMO SE HACE (marco del eje: z hacia oclusal; z = 0 a la altura media del margen): la primaria es la columna del margen
con ese perfil, menos el diente crecido el cemento (el mismo motor que el perno muñón, `perno_munon.columna`); la
secundaria, el mismo perfil corrido hacia afuera, en la misma grilla. Se mide lo hecho: la conicidad de la pared (por la
distancia de su borde al margen, altura por altura), el alto de la pared que retiene, el espesor de la primaria en la
pared y en oclusal, el cemento, el espesor de la secundaria, los dos espacios y el escalón contra el collar.

La conicidad que retiene depende del material (Kamel A et al., J Clin Med 2021;10(19):4429: titanio 6°, zirconia 4°,
PEEK 0–1°; hace falta 1–2° para retener) y va con su `fuente`; sin ella el módulo no trabaja.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from scipy import ndimage

from perno_munon import SUELTOS_AVISO_MM3, _fuente_ok, columna


@dataclass
class Primaria:
    cemento_mm: float
    alto_mm: float
    conicidad_grados: float
    collar_mm: float
    hombro_mm: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("la corona primaria no tiene fuente: sin ella no se diseña.")
        if not 0.0 <= self.cemento_mm <= 0.2:
            raise ValueError("el espacio de cemento de la primaria va de 0 a 0,2 mm.")
        if not 3.0 <= self.alto_mm <= 10.0:
            raise ValueError("el alto de la primaria va de 3 a 10 mm desde el margen.")
        if not 0.0 <= self.conicidad_grados <= 8.0:
            raise ValueError("la conicidad por pared va de 0 a 8°.")
        if not 0.0 <= self.collar_mm <= 2.0 or not 0.0 <= self.hombro_mm <= 1.5:
            raise ValueError("el collar va de 0 a 2 mm de alto y el hombro de 0 a 1,5 mm.")


@dataclass
class Secundaria:
    espacio_radial_mm: float
    espacio_oclusal_mm: float
    espesor_mm: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("la corona secundaria no tiene fuente: sin ella no se diseña.")
        if not 0.0 <= self.espacio_radial_mm <= 0.2 or not 0.0 <= self.espacio_oclusal_mm <= 0.3:
            raise ValueError("el espacio radial va de 0 a 0,2 mm y el oclusal de 0 a 0,3 mm.")
        if not 0.2 <= self.espesor_mm <= 1.5:
            raise ValueError("el espesor de la secundaria va de 0,2 a 1,5 mm.")


@dataclass
class Criterios:
    espesor_primaria_min_mm: float
    alto_retentivo_min_mm: float
    conicidad_min_grados: float
    conicidad_max_grados: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("los criterios (espesor, alto, conicidad) no tienen fuente: sin ella no se diseña.")
        if not 0.2 <= self.espesor_primaria_min_mm <= 1.5 or not 2.0 <= self.alto_retentivo_min_mm <= 8.0:
            raise ValueError("espesor mínimo de la primaria 0,2–1,5 mm; alto retentivo mínimo 2–8 mm.")
        if not 0.0 <= self.conicidad_min_grados <= self.conicidad_max_grados <= 8.0:
            raise ValueError("la conicidad aceptada va de 0 a 8°, la mínima no mayor que la máxima.")


def disenar(V, F, margen, primaria: Primaria, secundaria: Secundaria, criterios: Criterios, eje=None, paso=0.05):
    """`margen`: la línea de terminación (n×3, cerrada). `eje`: el de inserción (el común si hay varios pilares).
    Devuelve las dos coronas, `aprueba`, `avisos` y lo medido."""
    primaria.verificar(); secundaria.verificar(); criterios.verificar()
    sale = secundaria.espacio_radial_mm + secundaria.espesor_mm - primaria.hombro_mm
    if sale > 0.9:
        raise ValueError(f"la secundaria saldría {sale:.1f} mm del contorno del diente: agrandar el hombro o achicar el "
                         "espesor.")
    zT = primaria.alto_mm
    tg = np.tan(np.radians(primaria.conicidad_grados))
    h, cl = primaria.hombro_mm, primaria.collar_mm
    gr, go, e = secundaria.espacio_radial_mm, secundaria.espacio_oclusal_mm, secundaria.espesor_mm

    eps = 1e-6 * paso                                            # una capa justo en 6,05 no puede caer afuera por redondeo

    def perfil(zk, dcol, zmcol):
        if zk > zT + eps:
            return np.zeros(len(dcol), bool)
        return (zk <= zmcol + cl) | (dcol >= h + max(0.0, zk) * tg)

    C = columna(V, F, margen, eje, primaria.cemento_mm, perfil, z_techo=zT + go + e + 2 * paso, paso=paso,
                z_fondo=lambda Ml: float(Ml[:, 2].min()) - 0.3)
    g, origen, p = C["g"], C["origen"], paso

    # ── la secundaria, en la misma grilla ──────────────────────────────────────────────────────────────
    s = np.pad(C["s_borde"], 2, mode="edge")                     # al borde del margen en planta: + adentro
    zmc = np.pad(C["z_margen_col"], 2, mode="edge")              # la altura del margen en la columna
    zs = origen[2] + np.arange(g.shape[2]) * p
    Z = zs[None, None, :]
    S3, Zm = s[:, :, None], zmc[:, :, None]
    sube = np.maximum(Z, 0.0) * tg
    hueco = (S3 >= h - gr + sube) & (Z <= zT + go + eps)                # lo que queda adentro de la secundaria
    sec = (S3 >= h - gr - e + sube) & (Z <= zT + go + e + eps) & ~hueco & (Z > Zm + cl + eps)
    if not sec.any():
        raise ValueError("no queda lugar para la secundaria.")

    # LAS MALLAS, DE UN CAMPO CON SIGNO Y NO DE LA GRILLA DE SÍ/NO: marching cubes sobre la grilla binaria deja una
    # escalera de ±medio vóxel que el suavizado no borra (la pared de 0,376 salía de 0,327 en la malla, 13/12), y una
    # telescópica retiene por centésimas. Lo declarado (pared, collar, techo) entra con su distancia exacta; la cara del
    # cemento, con la distancia al escaneo menos el cemento, en una banda de dos vóxeles alrededor de la pieza.
    f_pared = np.maximum(np.minimum(S3, Zm + cl - Z), S3 - h - sube)
    f_pri = np.minimum(f_pared, zT - Z)
    banda = ndimage.binary_dilation(g, iterations=2) & ~ndimage.binary_erosion(g, iterations=2)
    ib = np.argwhere(banda)
    qb = origen + ib * p
    db, jb = C["arbol"].query(qb, distance_upper_bound=primaria.cemento_mm + 3 * p)
    # lejos del diente, el diente no limita (afuera del perfil o en la pieza) o es su interior (adentro del perfil y
    # fuera de la pieza). Con «−1 vóxel» en todo lo de afuera, la pared de afuera se corría 0,005–0,012 mm hacia adentro
    perfil3 = (((Z <= Zm + cl + eps) & (S3 >= 0)) | (S3 >= h + sube)) & (Z <= zT + eps)
    f_dte = np.where(g | ~perfil3, 3 * p, -3 * p).astype(float)
    hay = np.isfinite(db)
    lado = np.sign(((qb[hay] - C["Pl"][jb[hay]]) * C["Nl"][jb[hay]]).sum(1))
    f_dte[tuple(ib[hay].T)] = lado * db[hay] - primaria.cemento_mm
    # el campo sólo afina DÓNDE está la cara; de qué lado cae cada vóxel lo decide la grilla (por regiones, en `columna`):
    # con la normal de la muestra más cercana de signo, una arista del muñón salía «afuera» y la primaria entraba
    # 0,18 mm en el diente (14 del banco, 13/12)
    f_dte = np.where(g, np.maximum(f_dte, 1e-3 * p), np.minimum(f_dte, -1e-3 * p))
    f_pri = np.minimum(f_pri, f_dte)
    f_pri = np.where(ndimage.binary_dilation(g, iterations=2), f_pri, -p)   # sólo la parte conexa mayor
    f_sec = np.minimum(np.minimum(S3 - (h - gr - e + sube), zT + go + e - Z),
                       np.minimum(-np.minimum(S3 - (h - gr + sube), zT + go - Z), Z - Zm - cl))

    def malla(f):                                                # en el marco del eje; f > 0 adentro
        from skimage import measure
        # +1e-4: los planos declarados (el techo, el collar) caen justo en los nudos de la grilla, y un valor
        # exacto de 0,5 en el nudo deja a marching cubes con casos ambiguos (734 pedazos en la secundaria, 13/12)
        # la rampa cubre ±1 vóxel: dos nudos vecinos a cada lado de la cara pueden estar hasta un vóxel de ella, y con
        # ±medio vóxel el recorte corría la pared 0,012 mm hacia adentro (13/12)
        fi = np.clip(0.5 + f / (2 * p) + 1e-4, 0.0, 1.0).astype(np.float32)
        fi[[0, -1]] = 0; fi[:, [0, -1]] = 0; fi[:, :, [0, -1]] = 0
        v, caras, _, _ = measure.marching_cubes(fi, level=0.5, spacing=(p,) * 3)
        m = trimesh.Trimesh(v + origen, caras[:, ::-1], process=True)
        partes = m.split(only_watertight=False)
        mayor = max(partes, key=lambda q: abs(q.volume))
        sueltos = float(sum(abs(q.volume) for q in partes) - abs(mayor.volume))
        return mayor, sueltos

    (pri_l, burbujas_pri), (sec_l, burbujas_sec) = malla(f_pri), malla(f_sec)
    al_mundo = lambda m: trimesh.Trimesh(np.asarray(m.vertices) @ C["R"] + C["c0"], m.faces, process=False)
    pri_m, sec_m = al_mundo(pri_l), al_mundo(sec_l)

    # ── lo medido ───────────────────────────────────────────────────────────────────────────────────
    kk = np.nonzero(g.any((0, 1)))[0]
    z_top = origen[2] + kk.max() * p + p / 2
    z_pared0 = float(C["Ml"][:, 2].max()) + cl                   # donde arranca la pared fresada en el peor sector
    alto_ret = z_top - z_pared0
    pared = (zs >= z_pared0 + 0.3) & (zs <= z_top - 0.3)

    def borde_s(grilla, k):
        cap = ndimage.binary_fill_holes(grilla[:, :, k])
        b = cap & ~ndimage.binary_erosion(cap)
        return float(s[b].mean()) if b.any() else None

    alt = [(zs[k], borde_s(g, k)) for k in np.nonzero(pared)[0]]
    alt = np.array([a for a in alt if a[1] is not None])
    conic = float(np.degrees(np.arctan(np.polyfit(alt[:, 0], alt[:, 1], 1)[0]))) if len(alt) > 4 else None

    arbol = C["arbol"]
    # el perfil sin el diente: la piel de la primaria que da a lo que está FUERA del perfil es su cara de afuera; la que da
    # al diente (adentro del perfil) es la del cemento. Por distancia no se separan: la piel de adentro llega hasta un vóxel
    # más el cemento del diente y salía como «pared de 0,10» (13/12)
    piel = g & ~ndimage.binary_erosion(g)
    d = arbol.query(origen + np.argwhere(piel) * p, distance_upper_bound=3.0)[0]
    cemento_real = float(d.min()) - p / 2
    # el espesor, sobre la malla que se fresa: sus vértices de la cara de afuera (un paso hacia afuera por la normal cae
    # fuera del perfil) y su distancia al diente menos el cemento. Por vóxel, el mínimo elige el centro más hondo y lee
    # hasta un vóxel de menos (0,327 por 0,376, 13/12)
    Vv, Nv = np.asarray(pri_l.vertices), np.asarray(pri_l.vertex_normals)
    iq = np.clip(np.round((Vv + Nv * p - origen) / p).astype(int), 0, np.array(g.shape) - 1)
    cara = ~perfil3[iq[:, 0], iq[:, 1], iq[:, 2]]
    d = arbol.query(Vv, distance_upper_bound=3.0)[0]
    grueso = d - primaria.cemento_mm
    zv = Vv[:, 2]
    en_pared = cara & np.isfinite(d) & (zv >= z_pared0 + 0.3) & (zv <= z_top - 0.3)
    en_techo = cara & np.isfinite(d) & (zv >= z_top - p)
    esp_pared = float(grueso[en_pared].min()) if en_pared.any() else None
    esp_techo = float(grueso[en_techo].min()) if en_techo.any() else None

    # La secundaria y los espacios, por la distancia en planta al margen del borde de cada capa (como la conicidad): el
    # mínimo por vóxel lee hasta un vóxel de menos en las paredes inclinadas (0,354 por 0,4, 13/12)
    afuera_sec = sec | hueco
    ks = [k for k in np.nonzero(pared)[0] if sec[:, :, k].any()]
    dif = lambda a, b: float(np.mean([borde_s(a, k) - borde_s(b, k) for k in ks])) if ks else None
    esp_sec, esp_radial = dif(hueco, afuera_sec), dif(g, hueco)
    tope = lambda grilla: int(np.nonzero(grilla.any((0, 1)))[0].max())
    esp_oclusal = (tope(hueco) - tope(g)) * p
    esp_sec_techo = (tope(sec) - tope(hueco)) * p

    # el escalón contra el collar, por sector alrededor del eje: el borde de la secundaria en sus tres capas de abajo contra
    # el borde del collar, en el mismo rumbo (en un margen inclinado las dos cosas están a alturas distintas)
    ang = np.pad(np.arctan2(C["gy"], C["gx"]), 2, mode="edge")
    sector = ((ang + np.pi) / (2 * np.pi) * 36).astype(int) % 36
    todo = g | afuera_sec
    col_s, sec_s = [[] for _ in range(36)], [[] for _ in range(36)]
    for k in range(g.shape[2]):
        if not todo[:, :, k].any():
            continue
        cap = ndimage.binary_fill_holes(todo[:, :, k])
        b = cap & ~ndimage.binary_erosion(cap)
        en_col = b & g[:, :, k] & (zs[k] <= zmc + cl) & (zs[k] >= zmc + 0.1)
        en_sec = b & sec[:, :, k]
        for sel, lista in ((en_col, col_s), (en_sec, sec_s)):
            for q, v in zip(sector[sel], s[sel]):
                lista[q].append((zs[k], v))
    escalones = []
    for q in range(36):
        if col_s[q] and sec_s[q]:
            a = np.array(sec_s[q]); a = a[a[:, 0] <= a[:, 0].min() + 2.5 * p]
            escalones.append(float(a[:, 1].mean() - np.mean([v for _, v in col_s[q]])))
    escalon = min(escalones) if escalones else None

    # la secundaria contra el escaneo (un vecino, la encía): su piel del lado de adentro de la superficie
    sp = sec & ~ndimage.binary_erosion(sec)
    cs = origen + np.argwhere(sp) * p
    dd, jj = arbol.query(cs, distance_upper_bound=2 * p)
    hay = np.isfinite(dd)
    jj_ok = jj[hay]
    toca = int((((cs[hay] - C["Pl"][jj_ok]) * C["Nl"][jj_ok]).sum(1) < 0).sum())

    avisos = []
    if esp_pared is not None and esp_pared < criterios.espesor_primaria_min_mm:
        avisos.append(f"la pared de la primaria baja a {esp_pared:.2f} mm, menos que los "
                      f"{criterios.espesor_primaria_min_mm} mm del material: se deforma o se rompe al fresarla; "
                      f"achicar el hombro o tallar más el muñón.")
    if conic is not None and not criterios.conicidad_min_grados - 0.3 <= conic <= criterios.conicidad_max_grados + 0.3:
        avisos.append(f"la pared converge {conic:.1f}° por pared, fuera de {criterios.conicidad_min_grados}–"
                      f"{criterios.conicidad_max_grados}° para este material: con más la secundaria no retiene, con "
                      f"menos se traba.")
    if alto_ret < criterios.alto_retentivo_min_mm:
        avisos.append(f"la pared fresada mide {alto_ret:.1f} mm de alto en el sector más bajo, menos que "
                      f"{criterios.alto_retentivo_min_mm} mm: la secundaria retiene poco.")
    if escalon is not None and escalon < -p:
        avisos.append(f"la secundaria sobresale {-escalon:.2f} mm del collar: el espacio radial más el espesor pasan "
                      f"el hombro; queda un escalón que retiene placa.")
    if toca:
        avisos.append(f"la secundaria se mete en el escaneo en {toca} puntos (un vecino o la encía): revisar el "
                      f"espesor o el eje.")
    if C["sueltos_mm3"] > SUELTOS_AVISO_MM3:
        avisos.append(f"quedaron {C['sueltos_mm3']:.1f} mm³ sueltos de la primaria y se descartaron: revisar el margen.")

    r2 = lambda x: None if x is None else round(float(x), 3)
    medidas = {
        "conicidad_grados": None if conic is None else round(conic, 2), "alto_retentivo_mm": round(alto_ret, 2),
        "espesor_primaria_pared_mm": r2(esp_pared), "espesor_primaria_oclusal_mm": r2(esp_techo),
        "cemento_minimo_mm": round(cemento_real, 3),
        "espesor_secundaria_mm": r2(esp_sec), "espesor_secundaria_oclusal_mm": r2(esp_sec_techo),
        "espacio_radial_mm": r2(esp_radial), "espacio_oclusal_mm": r2(esp_oclusal),
        "escalon_mm": r2(escalon), "secundaria_toca_escaneo": toca,
        "volumen_primaria_mm3": round(float(g.sum()) * p ** 3, 1),
        "volumen_secundaria_mm3": round(float(sec.sum()) * p ** 3, 1),
        "sueltos_descartados_mm3": round(C["sueltos_mm3"] + burbujas_pri + burbujas_sec, 4),
        "cerradas": bool(pri_m.is_watertight and sec_m.is_watertight),
        "piezas": [int(len(pri_m.split(only_watertight=False))), int(len(sec_m.split(only_watertight=False)))],
        "eje": [round(float(x), 4) for x in C["eje"]],
        "fuentes": {"primaria": primaria.fuente, "secundaria": secundaria.fuente, "criterios": criterios.fuente},
    }
    return {"aprueba": not avisos and medidas["cerradas"], "avisos": avisos,
            "primaria": (np.asarray(pri_m.vertices), np.asarray(pri_m.faces)),
            "secundaria": (np.asarray(sec_m.vertices), np.asarray(sec_m.faces)), "medidas": medidas}
