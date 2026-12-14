"""
UNA INCRUSTACIÓN CLASE I VIRTUAL: la cavidad tallada sobre un molar de un escaneo real, con la respuesta conocida.

Para el video del tour que enseña a marcar el margen de una incrustación (el banco no tiene ninguna preparación de
incrustación escaneada). La cavidad sale de la rejilla de `preparacion_virtual.preparar` (el diente como sólido); el
escaneo NO se regenera: se le sacan sólo las caras que caen adentro de la cavidad y se cosen las paredes al hueco. El
margen de verdad es el borde de la cavidad (el ángulo cavosuperficial), todo sobre la cara oclusal.

Por qué Clase I y no MOD: una caja proximal baja por debajo del punto de contacto, y ahí el escáner intraoral nunca
vio la cara proximal (la tapa el vecino). Se probó una MOD (12/12): el borde del hueco y el de las paredes se
separaban 3,5 mm justo en las cajas; para cerrarlo habría que inventar superficie.

Medidas: preparación Clase I estandarizada para incrustaciones cerámicas CAD/CAM en molares, publicada:
"""
import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from distancia import mas_cercano
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent))
from banco_virtual import etiquetas_por_cara  # noqa: E402
from preparacion_virtual import (Parametros, _a_marco, _sin_pellizcos, coser_al_hueco,  # noqa: E402
                                 cruces_junto_al_margen, guardar_caso, mayor_componente, preparar, remuestrear_lazo)

TZIGERIS = ('Tzigeris A, Gálfiová P, Kosnáč D, Thurzo A, Stanko P. Marginal Fit of Chairside CAD/CAM Ceramic Inlays: '
            'An In Vitro SEM Study. Dent J (Basel) 2026;14(2):98, doi:10.3390/dj14020098 — 2.3 «Cavity Preparation»')
__doc__ += f'\n    {TZIGERIS}\n'


@dataclass
class Cavidad:
    istmo_mm: float = 2.0                    # ancho del istmo (TZIGERIS: 2,0 ± 0,1 mm)
    profundidad_pulpar_mm: float = 2.0       # del margen oclusal al piso pulpar (TZIGERIS: 2,0 ± 0,1 mm)
    divergencia_total_grados: float = 8.0    # TZIGERIS da 6–10°: el medio del rango
    # el largo no es un número: el contorno va de la fosa mesial a la distal por el surco central (los dos puntos más
    # bajos del perfil oclusal del propio diente, a cada lado del centro), con los extremos redondeados
    fuente: str = TZIGERIS


def direccion_distal(arco: trimesh.Trimesh, et: np.ndarray, fdi: int) -> np.ndarray:
    """Hacia distal, en el mundo: del vecino mesial al distal (la pieza de número menor es la mesial en el cuadrante)."""
    c = lambda f: arco.triangles_center[et == f].mean(0)  # noqa: E731
    for m, d in ((fdi - 1, fdi + 1), (fdi - 1, fdi), (fdi, fdi + 1)):
        if (et == m).sum() > 200 and (et == d).sum() > 200:
            v = c(d) - c(m)
            return v / np.linalg.norm(v)
    raise ValueError(f'sin vecinos para orientar la cavidad del {fdi}')


def tallar_clase1(cav: Cavidad, distal_mundo: np.ndarray, guardar: dict, ajuste_mm: float = 0.0):
    """El tallado para `preparar(..., tallado=)`: el diente menos la cavidad Clase I."""
    def tallado(ocupado: np.ndarray, h: np.ndarray, paso: float, lo: np.ndarray, M: np.ndarray) -> np.ndarray:
        md = M[:3, :3] @ distal_mundo
        md[2] = 0
        md /= np.linalg.norm(md)
        bl = np.cross([0.0, 0.0, 1.0], md)
        nx, ny, nz = ocupado.shape
        X = (np.arange(nx) * paso + lo[0])[:, None]
        Y = (np.arange(ny) * paso + lo[1])[None, :]
        u, v = X * md[0] + Y * md[1], X * bl[0] + Y * bl[1]       # hacia distal · vestibulolingual
        kz = np.arange(nz)
        tiene = ocupado.any(2)
        techo = np.where(tiene, (ocupado * kz).max(2), -1) * paso + lo[2]
        # las fosas: por el surco central (|v| < un cuarto del istmo), el punto más bajo a cada lado del centro, sin
        # entrar en el último 20 % de cada lado (el reborde marginal)
        surco = tiene & (np.abs(v) < cav.istmo_mm / 4)
        us, ts = u[surco], techo[surco]
        a, b = np.percentile(us, [2, 98])
        lejos = lambda lado: (us * lado > 0) & (us * lado < (b if lado > 0 else -a) * 0.8)  # noqa: E731
        # el centro del tramo que empata con el mínimo: cerca del fondo el perfil es más plano que un vóxel, y el
        # primero de los empates corría la fosa medio milímetro (la prueba del cilindro, 12/12)
        def fosa(lado: int) -> float:
            uu_, tt_ = us[lejos(lado)], ts[lejos(lado)]
            return float(uu_[tt_ <= tt_.min() + paso / 2].mean())
        f_m, f_d = fosa(-1), fosa(1)
        # el piso: a la profundidad publicada desde el margen, que con la divergencia cae más afuera que el istmo del
        # piso (tomado en el radio del piso, la profundidad medida salía 1,88 mm, 12/12)
        uu = np.clip(u, f_m, f_d)
        r = np.hypot(u - uu, v)                                    # distancia al eje fosa–fosa: extremos redondos
        t = np.tan(np.radians(cav.divergencia_total_grados / 2))
        borde = tiene & (np.abs(r - (cav.istmo_mm / 2 + cav.profundidad_pulpar_mm * t)) < paso)
        z_pul = float(np.median(techo[borde])) - cav.profundidad_pulpar_mm - ajuste_mm
        Z = (kz * paso + lo[2])[None, None, :]
        C_entera = (r[:, :, None] <= cav.istmo_mm / 2 + np.maximum(Z - z_pul, 0) * t) & (Z >= z_pul)
        C = ocupado & C_entera
        guardar.update(C=C, C_entera=C_entera, md=md, bl=bl, z_pul=z_pul, fosas=(f_m, f_d), lo=lo, paso=paso,
                       h_piso_mm=float(h[C & (Z < z_pul + 1.5 * paso)].min()))
        return ocupado & ~C
    return tallado


def paredes_de_la_cavidad(res: dict, g: dict) -> trimesh.Trimesh:
    """Las paredes y el piso de la cavidad, en el marco de la pieza: de la malla tallada de `preparar`, las caras cuyos
    vértices miran (por su normal) hacia la cavidad. Una sola región y sin pellizcos: donde dos esquinas del conjunto
    se tocan por un vértice, el borde se parte en una cadena abierta (pasó, 12/12: una cuerda de 1,1 mm cruzaba la
    cavidad)."""
    M, C, lo, paso = res['marco'], g['C'], g['lo'], g['paso']
    pm = res['preparacion']
    loc = _a_marco(M, pm.vertices)
    n = pm.vertex_normals @ M[:3, :3].T
    sol = res['_rejilla'][1]

    def mira(signo: float, a: np.ndarray) -> np.ndarray:
        q = np.clip(np.round((loc + signo * n * paso * 1.2 - lo) / paso).astype(int), 0, np.array(a.shape) - 1)
        return a[q[:, 0], q[:, 1], q[:, 2]]
    signo = 1.0 if mira(1.0, sol).mean() < mira(-1.0, sol).mean() else -1.0   # normales hacia afuera del sólido
    pared = mira(signo, ndimage.binary_dilation(C, iterations=1))
    pf = pared[pm.faces].sum(1) >= 2
    for _ in range(20):
        pf = _componente_mayor(pm.faces, pf)
        ar = np.sort(np.vstack([pm.faces[pf][:, [0, 1]], pm.faces[pf][:, [1, 2]], pm.faces[pf][:, [2, 0]]]), axis=1)
        u, c = np.unique(ar, axis=0, return_counts=True)
        grado = np.bincount(u[c == 1].ravel(), minlength=len(pm.vertices))
        pellizco = np.where(grado > 2)[0]
        if not len(pellizco):
            break
        pf |= np.isin(pm.faces, pellizco).any(1)
    w = trimesh.Trimesh(loc, pm.faces[pf], process=False)
    w.remove_unreferenced_vertices()
    return w


def arcada_con_cavidad(arco: trimesh.Trimesh, et: np.ndarray, fdi: int, res: dict, g: dict):
    """El escaneo TAL CUAL, menos las caras de la pieza que caen adentro de la cavidad, con las paredes cosidas al
    hueco. Regenerar la corona entera en vóxeles (como el muñón de una corona) no sirve acá: la corona queda de
    tamaño completo y choca con el borde del hueco, que en el contacto sube hasta el punto de contacto (224 aristas
    abiertas, 12/12). Y el escaneo queda como lo vio el escáner fuera de la cavidad."""
    M, lo, paso, Ce = res['marco'], g['lo'], g['paso'], g['C_entera']
    loc = _a_marco(M, arco.triangles_center)
    q = np.round((loc - lo) / paso).astype(int)
    adentro = np.all((q >= 0) & (q < np.array(Ce.shape)), axis=1)
    en_cav = np.zeros(len(loc), bool)
    qa = q[adentro]
    en_cav[adentro] = Ce[qa[:, 0], qa[:, 1], qa[:, 2]]
    # de la pieza (o restos de encía pegados a ella en la tronera); nunca del vecino
    cerca = cKDTree(arco.vertices[arco.faces[et == fdi].ravel()]).query(arco.triangles_center)[0] < 0.5
    quitar = en_cav & ((et == fdi) | ((et == 0) & cerca))
    resto = arco.copy(); resto.update_faces(~quitar); resto.remove_unreferenced_vertices()
    c = _a_marco(np.linalg.inv(M), np.zeros((1, 3)))[0]
    resto = mayor_componente(_sin_pellizcos(resto, lambda v: np.linalg.norm(v - c, axis=1) < 12.0))
    return coser_al_hueco(resto, paredes_de_la_cavidad(res, g), M), int(quitar.sum())


def _componente_mayor(F: np.ndarray, sel: np.ndarray) -> np.ndarray:
    """De las caras elegidas, las de la región conexa (por arista) más grande."""
    idx = np.where(sel)[0]
    sub = trimesh.Trimesh(np.zeros((F.max() + 1, 3)), F[idx], process=False)
    grupos = trimesh.graph.connected_components(sub.face_adjacency, nodes=np.arange(len(idx)))
    mayor = max(grupos, key=len)
    out = np.zeros(len(F), bool)
    out[idx[mayor]] = True
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description='Incrustación Clase I virtual sobre un caso de figshare.')
    ap.add_argument('caso', help='carpeta del caso de figshare (con <caso>_ios/)')
    ap.add_argument('seg', help='carpeta de la segmentación de la arcada superior (<fdi>.stl)')
    ap.add_argument('salida')
    ap.add_argument('--fdi', type=int, default=16)
    a = ap.parse_args()
    c = Path(a.caso)
    sup, inf = c / f'{c.name}_ios' / f'{c.name}_UpperJawScan.stl', c / f'{c.name}_ios' / f'{c.name}_LowerJawScan.stl'
    arco = trimesh.load(sup, process=True)
    et = etiquetas_por_cara(arco, Path(a.seg))
    cav, distal = Cavidad(), direccion_distal(arco, et, a.fdi)

    def armar(ajuste_mm: float):
        g = {}
        res = preparar(arco, et, a.fdi, Parametros(), tallado=tallar_clase1(cav, distal, g, ajuste_mm))
        M = res['marco']
        (prep, paredes, borde, costura), quitadas = arcada_con_cavidad(arco, et, a.fdi, res, g)
        margen = remuestrear_lazo(_a_marco(np.linalg.inv(M), borde), 240)
        despegue = mas_cercano(prep, margen)[1]
        # cerrada en la costura: ninguna arista de borde (ni recorrida dos veces en el mismo sentido) junto al margen
        d = prep.faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
        ud, cd = np.unique(d, axis=0, return_counts=True)
        us, cs = np.unique(np.sort(d, axis=1), axis=0, return_counts=True)
        malas = np.vstack([us[cs == 1], ud[cd > 1]])
        rendijas = int((cKDTree(margen).query(prep.vertices[malas].mean(1))[0] < 0.5).sum()) if len(malas) else 0
        cruces = cruces_junto_al_margen(prep.vertices, prep.faces, margen)
        # lo medido sobre el resultado: la profundidad del margen al piso y el ancho del istmo (entre los dos bordes, en
        # el tramo del medio, de vestibular a lingual)
        loc = _a_marco(M, margen)
        u, v = loc[:, :2] @ g['md'][:2], loc[:, :2] @ g['bl'][:2]
        f_m, f_d = g['fosas']
        medio = np.abs(u - (f_m + f_d) / 2) < (f_d - f_m) / 4
        ancho = float(np.median(v[medio & (v > 0)]) - np.median(v[medio & (v < 0)])) if medio.any() else float('nan')
        medidas = {
            'margen_a_malla_max_mm': round(float(despegue.max()), 4),
            'aristas_de_borde_en_el_margen': rendijas,
            'autointersecciones_en_el_margen': cruces,
            'profundidad_del_margen_al_piso_mm': round(float(np.median(loc[:, 2]) - g['z_pul']), 2),
            'istmo_en_el_margen_mm': round(ancho, 2),
            'largo_fosa_a_fosa_mm': round(f_d - f_m, 2),
            'piso_sobre_el_margen_cervical_mm': round(g['h_piso_mm'], 2),
            'caras_del_escaneo_quitadas': quitadas,
            'costura': costura,
            'puntos_margen': len(margen),
        }
        return res, g, prep, paredes, margen, despegue, rendijas, cruces, medidas

    # la profundidad se mide sobre el resultado: si no da la publicada (el pelado de la costura baja el borde unas
    # centésimas), el piso se corre esa diferencia y se arma una vez más
    res, g, prep, paredes, margen, despegue, rendijas, cruces, medidas = armar(0.0)
    error = cav.profundidad_pulpar_mm - medidas['profundidad_del_margen_al_piso_mm']
    if abs(error) > 0.05:
        res, g, prep, paredes, margen, despegue, rendijas, cruces, medidas = armar(error)
    M = res['marco']
    print(json.dumps(medidas, ensure_ascii=False))
    if despegue.max() > 0.05:
        raise SystemExit(f'el margen se despega {despegue.max():.3f} mm de la arcada')
    if rendijas or cruces:
        raise SystemExit(f'la costura deja {rendijas} aristas abiertas y {cruces} pares cruzados junto al margen')
    res['preparada'] = prep
    res['preparacion'] = trimesh.Trimesh(_a_marco(np.linalg.inv(M), paredes.vertices), paredes.faces, process=False)
    res['margen'] = margen
    res['medidas'] = {**res['medidas'], **medidas}
    res['parametros'] = asdict(cav)
    destino = Path(a.salida) / f'{c.name}_{a.fdi}_clase1'
    guardar_caso(res, inf, destino, {'caso': c.name, 'fdi': a.fdi, 'tipo': 'incrustación Clase I',
                                     'dataset': 'figshare 26965903 (CC BY 4.0)'})
    v = json.load(open(destino / 'verdad.json'))
    v['marco_mundo_a_pieza'] = np.round(res['marco'], 6).tolist()
    v['distal_en_la_pieza'] = np.round(g['md'], 6).tolist()
    json.dump(v, open(destino / 'verdad.json', 'w'), indent=1, ensure_ascii=False)
    print('guardado en', destino)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
