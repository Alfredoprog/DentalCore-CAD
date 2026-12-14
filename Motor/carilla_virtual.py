"""CARILLAS VIRTUALES: el banco de carillas, con la respuesta conocida.

    .venv/bin/python Motor/carilla_virtual.py <figshare/casos> <seg> <salida> [--caso 001] [--pieza 11]

No hay escaneos de preparaciones para carilla con la carilla del laboratorio. Se fabrican como el banco de coronas
(`preparacion_virtual.py`): sobre una arcada natural segmentada (figshare 26965903, CC BY 4.0) se talla la cara
vestibular de un diente sano, y quedan dos verdades exactas:

  · el MARGEN — lo definimos nosotros (abajo);
  · la CARILLA IDEAL — lo que el tallado le sacó al diente: por fuera la cara vestibular original, por dentro la
    tallada. Calza con sus vecinos y con el antagonista porque es el diente que estaba ahí.

── Cómo se talla (marco del diente: Z = eje propio, raíz → incisal; F = vestibular; U = Z × F) ──────────────────────
1. La cara vestibular: los vértices del diente que miran hacia F (normal·F > 0,2) y están del lado de F del centro.
2. Su contorno visto desde F (radio máximo por ángulo, alisado con los primeros armónicos) se encoge `margen_adentro_mm`:
   esa curva es el margen. Abajo queda supragingival; a los lados, por vestibular del contacto; arriba, por debajo del
   borde incisal (preparación en VENTANA: sin reducción incisal).
3. Cada vértice adentro del margen baja por su normal la profundidad pedida: un cuarto de círculo de radio
   `reduccion_mm` que arranca EN el margen (chaflán: 0 en el margen, la reducción a `reduccion_mm` de él) y la
   reducción entera más adentro.

Sólo se MUEVEN vértices: la arcada tallada tiene la misma topología que la original (nada que coser). La carilla ideal
son las caras de la ventana dos veces —las originales por fuera, las talladas por dentro— cosidas por su borde.

Limitación declarada: la distancia al margen se mide en la vista desde F, no sobre la superficie; junto a las caras
proximales, donde la superficie se inclina, el chaflán queda más largo. Para fabricar casos de prueba alcanza.

Deja `arcada_superior_preparada.stl`, `antagonista.stl`, `diente_original.stl` (la pieza sin tallar con 1,5 mm de
encía, hace de pieza colocada), `carilla_ideal.stl` y `verdad.json` (margen, eje de inserción, medidas).
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from distancia import mas_cercano
import trimesh
from matplotlib.path import Path as Poligono

from banco_virtual import etiquetas_por_cara
from preparacion_virtual import _bordes_ordenados, eje_propio

MAGNE = ('Magne P, Belser U. Bonded Porcelain Restorations in the Anterior Dentition: A Biomimetic Approach. '
         'Quintessence 2002 (reducción vestibular 0,3–0,7 mm; terminación supragingival cuando se puede)')
CASTELNUOVO = ('Castelnuovo J, Tjan AH, Phillips K, Nicholls JI, Kois JC. Fracture load and mode of failure of ceramic '
               'veneers with different preparations. J Prosthet Dent 2000;83(2):171-180 (preparación en ventana)')


@dataclass
class ParCarilla:
    """Medidas del tallado, cada una con su fuente."""
    reduccion_mm: float = 0.5          # dentro del rango 0,3–0,7 de MAGNE
    margen_adentro_mm: float = 0.8     # del contorno vestibular: supragingival y por vestibular del contacto (elección
    #                                    del generador, no una cota clínica: MAGNE prefiere supragingival)
    fuente: str = MAGNE + ' · ' + CASTELNUOVO


def _marco(arco: trimesh.Trimesh, et: np.ndarray, fdi: int):
    """Centro, Z (eje propio), F (vestibular: del centro de la arcada al diente, sin la parte de Z) y U."""
    caras = et == fdi
    c = arco.triangles_center[caras].mean(0)
    z = eje_propio(arco, et, fdi)
    f = c - arco.triangles_center[et > 0].mean(0)
    f = f - (f @ z) * z
    f /= np.linalg.norm(f)
    return c, z, f, np.cross(z, f)


def _contorno(q: np.ndarray, adentro: float, n: int = 144) -> np.ndarray:
    """El contorno de los puntos 2D `q` (radio máximo por ángulo alrededor de su centro, alisado con los primeros 6
    armónicos) encogido `adentro` mm hacia el centro, por la normal de la curva."""
    o = q.mean(0)
    d = q - o
    ang = np.arctan2(d[:, 1], d[:, 0])
    r = np.linalg.norm(d, axis=1)
    bins = np.linspace(-np.pi, np.pi, n + 1)
    k = np.clip(np.digitize(ang, bins) - 1, 0, n - 1)
    rmax = np.array([np.percentile(r[k == i], 98) if (k == i).sum() >= 3 else np.nan for i in range(n)])
    ok = ~np.isnan(rmax)
    if ok.sum() < n * 0.8:
        raise ValueError(f'la cara vestibular no da un contorno: {int(ok.sum())} de {n} ángulos con puntos')
    t = (bins[:-1] + bins[1:]) / 2
    rmax = np.interp(t, t[ok], rmax[ok], period=2 * np.pi)
    esp = np.fft.rfft(rmax)
    esp[7:] = 0
    rmax = np.fft.irfft(esp, n)
    C = o + np.c_[np.cos(t), np.sin(t)] * rmax[:, None]
    tg = np.roll(C, -1, 0) - np.roll(C, 1, 0)
    nrm = np.c_[tg[:, 1], -tg[:, 0]]
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    if ((C - o) * nrm).sum(1).mean() < 0:
        nrm = -nrm
    return C - nrm * adentro


def _distancia_a_curva(p: np.ndarray, C: np.ndarray) -> np.ndarray:
    """Distancia 2D de cada punto de `p` a la poligonal cerrada `C`."""
    a, b = C, np.roll(C, -1, 0)
    ab = b - a
    t = np.clip(((p[:, None, :] - a[None]) * ab[None]).sum(2) / (ab * ab).sum(1)[None], 0, 1)
    proy = a[None] + t[..., None] * ab[None]
    return np.linalg.norm(p[:, None, :] - proy, axis=2).min(1)


def tallar_carilla(arco: trimesh.Trimesh, et: np.ndarray, fdi: int, par: ParCarilla = ParCarilla()) -> dict:
    if not par.fuente.strip():
        raise ValueError('sin fuente de las medidas del tallado no se talla')
    if not 0.2 <= par.reduccion_mm <= 1.0:
        raise ValueError(f'reducción de {par.reduccion_mm} mm: fuera de lo que es una carilla')
    if (et == fdi).sum() < 200:
        raise ValueError(f'la pieza {fdi} no está en la arcada')
    c, z, f, u = _marco(arco, et, fdi)
    V0 = np.asarray(arco.vertices)
    vn = np.asarray(arco.vertex_normals)
    idx = np.unique(arco.faces[et == fdi])
    frente = idx[(vn[idx] @ f > 0.2) & ((V0[idx] - c) @ f > 0)]
    q = np.c_[(V0 - c) @ u, (V0 - c) @ z]
    C = _contorno(q[frente], par.margen_adentro_mm)
    adentro = frente[Poligono(C).contains_points(q[frente])]
    d = _distancia_a_curva(q[adentro], C)
    r = par.reduccion_mm
    prof = np.where(d >= r, r, np.sqrt(np.clip(r * r - (r - d) ** 2, 0, None)))
    V = V0.copy()
    V[adentro] -= prof[:, None] * vn[adentro]
    preparada = trimesh.Trimesh(V, arco.faces, process=False)

    # el margen 3D: la curva vista desde F, llevada a la superficie ORIGINAL del diente por un rayo desde vestibular
    # (profundidad 0 en el margen: está en las dos superficies)
    diente = trimesh.Trimesh(V0, arco.faces[et == fdi], process=False)
    # la pieza colocada del banco: el diente sin tallar y la encía de alrededor (1,5 mm). Sólo el diente terminaba en
    # el borde gingival, y un rayo por el eje de inserción pasaba justo por debajo en el margen cervical (006_11)
    from scipy.spatial import cKDTree
    cerca = cKDTree(V0[idx]).query(arco.triangles_center)[0] < 1.5
    pieza = trimesh.Trimesh(V0, arco.faces[(et == fdi) | ((et == 0) & cerca)], process=False)
    pieza.remove_unreferenced_vertices()
    origen = c + C[:, :1] * u + C[:, 1:] * z + 20 * f
    loc, i_rayo, _ = diente.ray.intersects_location(origen, np.tile(-f, (len(C), 1)), multiple_hits=False)
    if len(i_rayo) < len(C) * 0.95:
        raise ValueError(f'el margen no cae entero sobre el diente: {len(i_rayo)} de {len(C)} puntos')
    margen = loc[np.argsort(i_rayo)]

    # la carilla ideal: las caras de la ventana (los tres vértices adentro), originales afuera y talladas adentro,
    # cosidas por su borde (los vértices del borde casi no se movieron: los más cercanos al margen)
    en = np.zeros(len(V0), bool)
    en[adentro] = True
    Fw = arco.faces[en[arco.faces].all(1) & (et == fdi)]
    usados = np.unique(Fw)
    mapa = -np.ones(len(V0), int)
    mapa[usados] = np.arange(len(usados))
    Fl = mapa[Fw]
    n = len(usados)
    W = np.vstack([V0[usados], V[usados]])
    caras = [Fl, Fl[:, ::-1] + n]
    lazos = _bordes_ordenados(Fl)
    if len(lazos) != 1:
        raise ValueError(f'la ventana tiene {len(lazos)} bordes: tiene que ser uno (sin islas ni agujeros)')
    lazo = lazos[0]
    # el sentido del lazo respecto de las caras de afuera, para que la tira quede orientada igual
    a0, a1 = lazo[0], lazo[1]
    mismo = any((fc[k] == a0 and fc[(k + 1) % 3] == a1) for fc in Fl for k in range(3))
    tira = []
    for k in range(len(lazo)):
        a, b = lazo[k], lazo[(k + 1) % len(lazo)]
        if mismo:
            tira += [[b, a, a + n], [b, a + n, b + n]]
        else:
            tira += [[a, b, b + n], [a, b + n, a + n]]
    carilla = trimesh.Trimesh(W, np.vstack(caras + [np.array(tira)]), process=False)

    nrm_area = (arco.face_normals[(et == fdi) & en[arco.faces].all(1)] *
                arco.area_faces[(et == fdi) & en[arco.faces].all(1)][:, None]).sum(0)
    eje = nrm_area / np.linalg.norm(nrm_area)
    medidas = {
        'vertices_movidos': int(len(adentro)),
        'reduccion_max_mm': float(prof.max()),
        'reduccion_mediana_mm': float(np.median(prof)),
        'area_ventana_mm2': float(arco.area_faces[(et == fdi) & en[arco.faces].all(1)].sum()),
        'volumen_carilla_mm3': float(carilla.volume) if carilla.is_watertight else None,
        'carilla_estanca': bool(carilla.is_watertight),
        'margen_a_superficie_max_mm': float(mas_cercano(diente, margen)[1].max()),
        'eje_contra_vestibular_grados': float(np.degrees(np.arccos(np.clip(eje @ f, -1, 1)))),
    }
    return {'preparada': preparada, 'carilla': carilla, 'diente': diente, 'pieza': pieza, 'margen': margen, 'eje': eje,
            'marco': {'centro': c, 'z': z, 'vestibular': f, 'u': u}, 'medidas': medidas}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('casos'); ap.add_argument('seg'); ap.add_argument('salida')
    ap.add_argument('--caso', default='001'); ap.add_argument('--pieza', type=int, default=11)
    a = ap.parse_args()
    caso = Path(a.casos) / a.caso
    sup, inf = caso / f'{a.caso}_ios' / f'{a.caso}_UpperJawScan.stl', caso / f'{a.caso}_ios' / f'{a.caso}_LowerJawScan.stl'
    if a.pieza // 10 not in (1, 2):
        raise SystemExit('por ahora sólo superiores (el antagonista es el inferior del caso)')
    arco = trimesh.load(sup, process=True)
    et = etiquetas_por_cara(arco, Path(a.seg) / f'{a.caso}_UpperJawScan')
    par = ParCarilla()
    res = tallar_carilla(arco, et, a.pieza, par)
    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    res['preparada'].export(salida / 'arcada_superior_preparada.stl')
    trimesh.load(inf).export(salida / 'antagonista.stl')
    res['pieza'].export(salida / 'diente_original.stl')
    res['carilla'].export(salida / 'carilla_ideal.stl')
    verdad = {'pieza': a.pieza, 'tipo': 'carilla', 'preparacion': 'ventana',
              'origen': {'caso': a.caso, 'dataset': 'figshare 26965903 (CC BY 4.0)'},
              'parametros': asdict(par), 'margen_mm': np.round(res['margen'], 4).tolist(),
              'eje_insercion': np.round(res['eje'], 6).tolist(),
              'marco': {k: np.round(v, 6).tolist() for k, v in res['marco'].items()}, 'medidas': res['medidas']}
    (salida / 'verdad.json').write_text(json.dumps(verdad, indent=1, ensure_ascii=False))
    print(json.dumps(res['medidas'], indent=1, ensure_ascii=False))
