"""EL PERNO MUÑÓN: una sola pieza (colada o fresada) que entra en el conducto y arma arriba el muñón de la corona.

Se usa en un diente tratado de conducto al que le queda poca corona: el PERNO va en el espacio que se desobturó en el
conducto y retiene; el MUÑÓN es la preparación que falta, sobre la que después va la corona.

CÓMO SE HACE (marco del eje de inserción: z hacia oclusal; z = 0 a la altura media del margen):
1. El diente es el escaneo (la arcada o el modelo con el conducto abierto). Adentro o afuera se decide por la muestra
   densa de la superficie más cercana y su normal; la distancia a esa muestra es la que deja el cemento.
2. La pieza posible es lo que hay ADENTRO DEL MARGEN visto por el eje: abajo del margen sólo queda vacío el conducto
   (el resto es raíz), y arriba el muñón: el contorno del margen achicado `retiro_mm` (el lugar de la corona en la
   terminación) y cada milímetro de alto un poco más, por la convergencia, hasta `alto_mm`.
3. A eso se le saca el diente crecido el cemento. Queda el perno (el conducto menos el cemento) unido al muñón.
4. Se mide lo hecho: largo del perno desde el margen, diámetro, alto y convergencia del muñón, cemento real y la
   FÉRULA (cuánto diente sano queda arriba del margen, por sector, alrededor del eje).

Los criterios clínicos (férula mínima, sellado apical que tiene que quedar, perno al menos tan largo como la corona) son
de la literatura y van con su `fuente`; sin ella el módulo no trabaja. El largo de la raíz (desde el margen hasta el
ápice) lo mide el odontólogo en la radiografía: sin él no se calcula el sellado.

Lo que NO hace: medir la pared de raíz que queda alrededor del perno (la cara externa de la raíz está debajo de la encía
y el escaneo no la ve; hace falta la tomografía).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree

#: Sueltos por debajo de esto son polvo del recorte (no clínico; el mismo criterio que el puente adhesivo).
SUELTOS_AVISO_MM3 = 0.1
#: Sectores alrededor del eje para medir la férula (cada 10°).
SECTORES = 36


def _fuente_ok(f):
    return bool(f and f.strip()) and "supuest" not in f.lower()


@dataclass
class Perno:
    cemento_mm: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("el cemento del perno no tiene fuente: sin ella no se diseña.")
        if not 0.0 <= self.cemento_mm <= 0.2:
            raise ValueError("el espacio de cemento del perno va de 0 a 0,2 mm.")


@dataclass
class Munon:
    alto_mm: float
    convergencia_grados: float
    retiro_mm: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("el muñón no tiene fuente: sin ella no se diseña.")
        if not 2.0 <= self.alto_mm <= 9.0:
            raise ValueError("el alto del muñón va de 2 a 9 mm.")
        if not 0.0 <= self.convergencia_grados <= 30.0:
            raise ValueError("la convergencia total va de 0 a 30°.")
        if not 0.3 <= self.retiro_mm <= 2.5:
            raise ValueError("el retiro del muñón desde el margen va de 0,3 a 2,5 mm.")


@dataclass
class Criterios:
    ferula_min_mm: float
    sellado_apical_min_mm: float
    fuente: str

    def verificar(self):
        if not _fuente_ok(self.fuente):
            raise ValueError("los criterios (férula, sellado apical) no tienen fuente: sin ella no se diseña.")
        if not 0.5 <= self.ferula_min_mm <= 3.0 or not 2.0 <= self.sellado_apical_min_mm <= 7.0:
            raise ValueError("férula mínima 0,5–3 mm; sellado apical mínimo 2–7 mm.")


def _marco(eje):
    z = np.asarray(eje, float)
    z = z / np.linalg.norm(z)
    x = np.cross(z, [1.0, 0, 0]) if abs(z[0]) < 0.9 else np.cross(z, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    return np.vstack([x, np.cross(z, x), z])          # filas: mundo → local


def eje_del_margen(V, F, margen):
    """El eje si no lo dan: la normal del plano del margen, hacia donde miran las caras del diente dentro del margen."""
    M = np.asarray(margen, float)
    c = M.mean(0)
    n = np.linalg.svd(M - c)[2][2]
    m = trimesh.Trimesh(V, F, process=False)
    cerca = np.linalg.norm(m.triangles_center - c, axis=1) < np.ptp(M, axis=0).max() / 2
    if cerca.any() and (m.face_normals[cerca] * m.area_faces[cerca, None]).sum(0) @ n < 0:
        n = -n
    return n


def columna(V, F, margen, eje, cemento_mm, perfil, z_techo, paso=0.05, z_fondo=None):
    """EL MOTOR COMÚN de las piezas que se arman en la columna del margen (este perno muñón, la corona telescópica).

    En el marco del eje (z = 0 a la altura media del margen), cada altura `zk` deja las columnas de adentro del margen que
    `perfil(zk, dcol, zmcol)` habilita (`dcol`: distancia al borde del margen en planta, desde el borde; `zmcol`: la altura del margen en
    esa columna) y les saca el diente crecido `cemento_mm`. Va desde `z_fondo` (por defecto el piso del conducto: lo más
    hondo adentro del margen que mira a oclusal; si no, una función del margen en el marco) hasta `z_techo`.
    Devuelve la grilla (la parte conexa mayor, sin huecos) y lo que hace falta para medir."""
    from matplotlib.path import Path

    V = np.asarray(V, float); F = np.asarray(F, np.int64); M = np.asarray(margen, float)
    if len(M) < 8:
        raise ValueError("el margen tiene que ser una línea cerrada de al menos 8 puntos.")
    z = np.asarray(eje, float) if eje is not None else eje_del_margen(V, F, M)
    z = z / np.linalg.norm(z)
    R = _marco(z)
    c0 = M.mean(0)
    c0 = c0 + R[2] * ((M - c0) @ R[2]).mean()
    Ml = (M - c0) @ R.T                                    # margen en el marco; z medio = 0
    zM = 0.0

    # el diente cerca: lo que cae en la columna del margen (+2 mm) y hasta 25 mm hacia apical
    malla = trimesh.Trimesh(V, F, process=False)
    Cl = (malla.triangles_center - c0) @ R.T
    lo_xy, hi_xy = Ml[:, :2].min(0) - 2, Ml[:, :2].max(0) + 2
    sel = np.all((Cl[:, :2] >= lo_xy) & (Cl[:, :2] <= hi_xy), 1) & (Cl[:, 2] > -25) & (Cl[:, 2] < z_techo + 4)
    if sel.sum() < 50:
        raise ValueError("no hay escaneo dentro del margen: ¿el margen es de esta malla?")
    sub = malla.submesh([np.nonzero(sel)[0]], append=True)
    n_mue = int(min(4_000_000, max(200_000, sub.area / (paso * 0.5) ** 2)))
    P, fi = trimesh.sample.sample_surface(sub, n_mue, seed=1)
    P = np.vstack([P, sub.vertices]); N = np.vstack([sub.face_normals[fi], sub.vertex_normals])
    Pl, Nl = (P - c0) @ R.T, N @ R.T
    arbol = cKDTree(Pl)
    # Los vecinos se buscan sólo CERCA de la superficie (una banda de 3 vóxeles más el cemento): desde el fondo del diente
    # la búsqueda sin cota tardaba ~400 s por diseño (13/12). Lo lejano se decide por REGIONES (abajo).
    cerca_mm = cemento_mm + 3 * paso

    # la columna del margen en 2D: adentro / distancia al borde / altura del margen por rumbo
    camino = Path(Ml[:, :2])
    ox, oy = lo_xy[0] + 1, lo_xy[1] + 1
    nx = int(np.ceil((hi_xy[0] - 1 - ox) / paso)) + 1
    ny = int(np.ceil((hi_xy[1] - 1 - oy) / paso)) + 1
    gx, gy = np.meshgrid(ox + np.arange(nx) * paso, oy + np.arange(ny) * paso, indexing="ij")
    adentro2 = camino.contains_points(np.c_[gx.ravel(), gy.ravel()]).reshape(nx, ny)
    if adentro2.sum() < 20:
        raise ValueError("el margen encierra muy poco (¿está abierto o mal trazado?).")
    d2 = ndimage.distance_transform_edt(adentro2) * paso    # al borde del margen, de adentro
    d2_afuera = ndimage.distance_transform_edt(~adentro2) * paso
    # la distancia CON SIGNO al borde, exacta a la polilínea del margen: la transformada de distancia mide hasta el centro
    # del primer píxel del otro lado y, aun corrigiendo medio píxel, erra ±medio píxel según el rumbo; en una pared
    # fresada eso es un escalón de 0,025 mm que se ve en la malla (13/12)
    from munon import _al_borde_mm
    s_borde = _al_borde_mm(np.c_[gx.ravel(), gy.ravel()], Ml[:, :2]).reshape(nx, ny)
    s_borde = np.where(adentro2, s_borde, -s_borde)
    ang_m = np.arctan2(Ml[:, 1], Ml[:, 0])
    orden = np.argsort(ang_m)
    am, zm_ = ang_m[orden], Ml[orden, 2]
    am = np.r_[am - 2 * np.pi, am, am + 2 * np.pi]; zm_ = np.r_[zm_, zm_, zm_]
    z_margen_col = np.interp(np.arctan2(gy, gx), am, zm_)

    # cada muestra del escaneo en la columna: adentro del margen y a qué distancia de su borde
    i_p = np.clip(((Pl[:, 0] - ox) / paso).round().astype(int), 0, nx - 1)
    j_p = np.clip(((Pl[:, 1] - oy) / paso).round().astype(int), 0, ny - 1)
    dentro = adentro2[i_p, j_p]
    d_p = np.where(dentro, d2[i_p, j_p], 0.0)
    if z_fondo is None:
        # el piso del conducto: el escaneo más hondo dentro del margen (0,3 mm adentro: el borde no cuenta) QUE MIRE
        # HACIA OCLUSAL. La cara de abajo de la raíz o la base de un modelo miran hacia apical y, si contaban, la grilla
        # bajaba hasta ahí y el aire de abajo salía como pedazos sueltos (13/12, raíz de prueba)
        en_col = dentro & (d_p >= 0.3) & (Nl[:, 2] > 0.3)
        if not en_col.any():
            raise ValueError("no hay superficie adentro del margen.")
        z_fondo = float(Pl[en_col, 2].min())
    else:
        z_fondo = float(z_fondo(Ml))
    oz = z_fondo - 2 * paso
    nz = int(np.ceil((z_techo + 2 * paso - oz) / paso)) + 1
    zs = oz + np.arange(nz) * paso

    g = np.zeros((nx + 4, ny + 4, nz + 4), bool)           # con borde vacío: marching cubes cierra
    lejano = np.zeros_like(g)                              # calculado y a más de `cerca_mm` de la superficie
    cerca_afuera = np.zeros_like(g)                        # en la banda, del lado de afuera
    cerca_adentro = np.zeros_like(g)                       # en la banda, del lado de adentro
    ii, jj = np.nonzero(adentro2)
    dcol, zmcol = s_borde[ii, jj], z_margen_col[ii, jj]
    for k, zk in enumerate(zs):
        if zk > z_techo:
            break
        ok = perfil(zk, dcol, zmcol)
        if not ok.any():
            continue
        q = np.c_[gx[ii[ok], jj[ok]], gy[ii[ok], jj[ok]], np.full(ok.sum(), zk)]
        d, j = arbol.query(q, distance_upper_bound=cerca_mm)
        lejos = ~np.isfinite(d)
        afuera = np.zeros(len(q), bool)
        jj_ok = j[~lejos]
        afuera[~lejos] = ((q[~lejos] - Pl[jj_ok]) * Nl[jj_ok]).sum(1) > 0
        I, J = ii[ok] + 2, jj[ok] + 2
        libre = afuera & ~lejos & (d >= cemento_mm + paso / 2)
        g[I[libre], J[libre], k + 2] = True
        lejano[I[lejos], J[lejos], k + 2] = True
        cerca_afuera[I[~lejos & afuera], J[~lejos & afuera], k + 2] = True
        cerca_adentro[I[~lejos & ~afuera], J[~lejos & ~afuera], k + 2] = True

    # LO LEJANO, POR REGIONES: una región conexa lejos de la superficie está entera adentro o entera afuera, y la banda que
    # la rodea lo dice (ahí el lado por la normal del vecino más cercano es confiable). Punto por punto, con una muestra
    # rala, se equivocaba en los rincones cóncavos: junto a la encía de la raíz de prueba, el vecino era el techo de la
    # encía y un punto de adentro salía afuera (13/12)
    lab_l, n_l = ndimage.label(lejano)
    if n_l:
        alrededor = ndimage.maximum_filter(lab_l, size=3)
        votos_af = np.bincount(alrededor[cerca_afuera], minlength=n_l + 1)
        votos_ad = np.bincount(alrededor[cerca_adentro], minlength=n_l + 1)
        afuera_reg = votos_af > votos_ad
        afuera_reg[0] = False
        g |= afuera_reg[lab_l]

    if not g.any():
        raise ValueError("no queda lugar para la pieza: cae entera dentro del diente.")
    lab, n = ndimage.label(g)
    tam = ndimage.sum(g, lab, range(1, n + 1))
    mayor = int(np.argmax(tam)) + 1
    sueltos_mm3 = float(tam.sum() - tam[mayor - 1]) * paso ** 3
    origen = np.array([ox - 2 * paso, oy - 2 * paso, oz - 2 * paso])
    suelto_z = suelto_r = None
    if sueltos_mm3 > 0:
        ps = np.argwhere(g & (lab != mayor)) * paso + origen
        suelto_z, suelto_r = float(ps[:, 2].mean()), float(np.linalg.norm(ps[:, :2], axis=1).mean())
    g = ndimage.binary_fill_holes(lab == mayor)
    return {"g": g, "origen": origen, "R": R, "c0": c0, "Ml": Ml, "zM": zM, "eje": z, "arbol": arbol, "Pl": Pl,
            "Nl": Nl, "cerca_mm": cerca_mm, "gx": gx, "gy": gy, "s_borde": s_borde, "d2": d2, "d2_afuera": d2_afuera, "z_margen_col": z_margen_col,
            "i_p": i_p, "j_p": j_p, "dentro": dentro, "d_p": d_p, "sueltos_mm3": sueltos_mm3, "suelto_z": suelto_z,
            "suelto_r": suelto_r}


def disenar(V, F, margen, perno: Perno, munon: Munon, criterios: Criterios, raiz_mm=None, eje=None, paso=0.05):
    """`margen`: la línea de terminación de la corona (n×3, cerrada). `raiz_mm`: del margen al ápice, en la radiografía.
    Devuelve la pieza (V, F), `aprueba`, `avisos` y lo medido."""
    from solido_corona import Solido, a_malla, avisos_de_cierre, sin_restos

    perno.verificar(); munon.verificar(); criterios.verificar()
    tg = np.tan(np.radians(munon.convergencia_grados / 2))

    def perfil(zk, dcol, zmcol):
        if zk < 0:
            return np.ones(len(dcol), bool)                # abajo del margen: todo lo vacío adentro es conducto
        return dcol >= munon.retiro_mm + zk * tg

    C = columna(V, F, margen, eje, perno.cemento_mm, perfil, z_techo=munon.alto_mm, paso=paso)
    g, origen, R, c0, Ml, zM, z = C["g"], C["origen"], C["R"], C["c0"], C["Ml"], C["zM"], C["eje"]
    arbol, cerca_mm, Pl = C["arbol"], C["cerca_mm"], C["Pl"]
    dentro, d_p, i_p, j_p, d2_afuera = C["dentro"], C["d_p"], C["i_p"], C["j_p"], C["d2_afuera"]
    sueltos_mm3, suelto_z, suelto_r = C["sueltos_mm3"], C["suelto_z"], C["suelto_r"]

    Vm, Fm = a_malla(Solido(grilla=g, origen=origen, paso=paso))
    pieza_l = sin_restos(trimesh.Trimesh(Vm, Fm, process=True), paso)
    trimesh.smoothing.filter_taubin(pieza_l, iterations=6)

    # ── lo medido ───────────────────────────────────────────────────────────────────────────────────
    # la muestra i de la grilla está en origen + i·paso (así la lee marching cubes); la superficie, medio paso afuera
    kk = np.nonzero(g.any((0, 1)))[0]
    z_min = origen[2] + kk.min() * paso - paso / 2
    z_max = origen[2] + kk.max() * paso + paso / 2
    largo = zM - z_min
    alto = z_max - zM

    def r_eq(zq):
        k = int(round((zq - origen[2]) / paso))
        k = min(max(k, 0), g.shape[2] - 1)
        return float(np.sqrt(g[:, :, k].sum() * paso ** 2 / np.pi))

    diam_entrada = 2 * r_eq(zM - 1.0) if largo > 1.0 else None
    diam_fondo = 2 * r_eq(z_min + 1.0) if largo > 1.5 else None
    za, zb = zM + 1.0, z_max - 1.0
    conv = float(np.degrees(2 * np.arctan((r_eq(za) - r_eq(zb)) / (zb - za)))) if zb - za > 1 else None

    borde = g & ~ndimage.binary_erosion(g)              # el cemento se mide en la piel de la pieza
    cen = origen + np.argwhere(borde) * paso
    dmin = float(arbol.query(cen, distance_upper_bound=cerca_mm)[0].min())
    cemento_real = dmin - paso / 2

    # la férula por sector: lo más alto del diente sano en la franja de 1,5 mm por dentro del margen (y apenas afuera)
    ang_m = np.arctan2(Ml[:, 1], Ml[:, 0])
    orden = np.argsort(ang_m)
    am, zm_ = ang_m[orden], Ml[orden, 2]
    am = np.r_[am - 2 * np.pi, am, am + 2 * np.pi]; zm_ = np.r_[zm_, zm_, zm_]
    a_p = np.arctan2(Pl[:, 1], Pl[:, 0])
    z_marg_p = np.interp(a_p, am, zm_)
    junto = dentro & (d_p <= 1.5) | ~dentro & (d2_afuera[i_p, j_p] <= 0.15)   # la pared que sube del margen
    franja = junto & (Pl[:, 2] >= z_marg_p - 0.5) & (Pl[:, 2] <= zM + munon.alto_mm + 2)
    sector = ((a_p + np.pi) / (2 * np.pi) * SECTORES).astype(int) % SECTORES
    ferula = np.zeros(SECTORES)
    for s in range(SECTORES):
        e = franja & (sector == s)
        if e.any():
            ferula[s] = max(0.0, float((Pl[e, 2] - z_marg_p[e]).max()))

    avisos = []
    ferula_min = float(ferula.min())
    if ferula_min < criterios.ferula_min_mm:
        malos = int((ferula < criterios.ferula_min_mm).sum())
        avisos.append(f"la férula baja a {ferula_min:.1f} mm en {malos} de {SECTORES} sectores (de 10°): con menos de "
                      f"{criterios.ferula_min_mm} mm de diente sano arriba del margen el diente se fractura más; "
                      f"considerar alargar la corona clínica o extruir.")
    if largo < alto:
        avisos.append(f"el perno ({largo:.1f} mm desde el margen) es más corto que el muñón ({alto:.1f} mm): "
                      f"tendría que ser al menos tan largo como la corona clínica.")
    sellado = None
    if raiz_mm is not None:
        sellado = float(raiz_mm) - largo
        if sellado < criterios.sellado_apical_min_mm:
            avisos.append(f"quedan {sellado:.1f} mm de obturación hasta el ápice, menos que los "
                          f"{criterios.sellado_apical_min_mm} mm del sellado apical: acortar el perno.")
    if sueltos_mm3 > SUELTOS_AVISO_MM3:
        avisos.append(f"quedaron {sueltos_mm3:.1f} mm³ sueltos y se descartaron (a {suelto_z:+.1f} mm del margen y "
                      f"{suelto_r:.1f} mm del eje): el muñón y el perno tienen que ser una sola pieza. Revisar el margen.")

    Vw = np.asarray(pieza_l.vertices) @ R + c0
    pieza = trimesh.Trimesh(Vw, pieza_l.faces, process=False)
    medidas = {
        "largo_perno_mm": round(largo, 2), "diametro_entrada_mm": None if diam_entrada is None else round(diam_entrada, 2),
        "diametro_fondo_mm": None if diam_fondo is None else round(diam_fondo, 2),
        "alto_munon_mm": round(alto, 2), "convergencia_grados": None if conv is None else round(conv, 1),
        "cemento_minimo_mm": round(cemento_real, 3),
        "ferula_min_mm": round(ferula_min, 2), "ferula_mediana_mm": round(float(np.median(ferula)), 2),
        "ferula_por_sector_mm": [round(float(x), 2) for x in ferula],
        "sellado_apical_mm": None if sellado is None else round(sellado, 2),
        "volumen_mm3": round(float(g.sum()) * paso ** 3, 1), "sueltos_descartados_mm3": round(sueltos_mm3, 4),
        "cerrada": bool(pieza.is_watertight), "piezas": int(len(pieza.split(only_watertight=False))),
        "eje": [round(float(x), 4) for x in z],
        "fuentes": {"perno": perno.fuente, "munon": munon.fuente, "criterios": criterios.fuente},
    }
    avisos += avisos_de_cierre(pieza)
    return {"aprueba": not avisos and pieza.is_watertight, "avisos": avisos, "V": np.asarray(pieza.vertices),
            "F": np.asarray(pieza.faces), "medidas": medidas}
