"""
EL BANCO DE PREPARACIONES VIRTUALES: arma los casos de prueba del CAD con la respuesta conocida.

Por cada caso de figshare (arcada superior + inferior en oclusión, CC BY 4.0) y cada pieza pedida, talla la
preparación (`preparacion_virtual.py`) y guarda en `<salida>/<caso>_<fdi>/`:

    arcada_preparada.stl   la superior con la pieza tallada (lo que entraría al CAD)
    antagonista.stl        la inferior, en oclusión
    corona_ideal.stl       el diente original (la respuesta)
    preparacion.stl        el muñón tallado (la superficie por encima del margen)
    preparacion_solida.stl el muñón como sólido cerrado, con la raíz (para restarlo en el ahuecado)
    verdad.json            el margen exacto, el marco de la pieza, los parámetros con su fuente y lo medido

La separación por pieza de la arcada sale del segmentador de DentalCore (`dentalcore-dsd/ml/segmentar_escaneo.py`),
corrido aparte: `<seg>/<caso>_UpperJawScan/<fdi>.stl`. Sus vértices son los del escaneo original, así que la
etiqueta vuelve a cada cara por coincidencia exacta. (Hoy esos pesos son de investigación: el banco es de uso
interno, para medir el CAD; no se distribuye.)

    .venv/bin/python Motor/banco_virtual.py <figshare/casos> <seg> <salida> [--piezas 16,14,11,26,24,21]
"""
import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent))
from preparacion_virtual import Parametros, guardar_caso, preparar  # noqa: E402

# Tamaño de referencia de la corona (ancho menor, ancho mayor, alto) por tipo de pieza superior. Una pieza segmentada
# que se aparta más de TOLERANCIA se descarta: la segmentación la fundió con un vecino o con encía, y la "corona ideal"
# del caso estaría mal (pasó en 007_16, 016_26, 006_11 y 013_11, 25/10). El alto sólo tiene tope: la corona clínica
# (desde la encía) es más corta que la anatómica (desde el límite amelocementario).
WHEELER = ('Nelson SJ. Wheeler\'s Dental Anatomy, Physiology and Occlusion, 10th ed. Elsevier 2015 — tabla de medidas '
           'de la corona (Ash): central sup. MD 8,5 · LL 7,0 · alto 10,5; 1er premolar sup. MD 7,0 · VL 9,0 · alto 8,5; '
           '1er molar sup. MD 10,0 · VL 11,0 · alto 7,5 mm')
REFERENCIA = {1: (7.0, 8.5, 10.5), 4: (7.0, 9.0, 8.5), 6: (10.0, 11.0, 7.5)}
TOLERANCIA = 0.25


def corona_plausible(fdi: int, m: dict) -> str:
    """Vacío si la corona segmentada tiene tamaño de diente; si no, el motivo."""
    menor, mayor, alto = REFERENCIA[fdi % 10]
    medido = (m['corona_ancho_menor_mm'], m['corona_ancho_mayor_mm'])
    for nombre, v, ref in (('ancho menor', medido[0], menor), ('ancho mayor', medido[1], mayor)):
        if abs(v / ref - 1) > TOLERANCIA:
            return f'{nombre} {v:.1f} mm contra {ref} de referencia: segmentación dudosa'
    if m['corona_alto_mm'] > alto * (1 + TOLERANCIA):
        return f"alto {m['corona_alto_mm']:.1f} mm contra {alto} de referencia: segmentación dudosa"
    return ''


def etiquetas_por_cara(arco: trimesh.Trimesh, carpeta_seg: Path) -> np.ndarray:
    """FDI por cara de la arcada original (0 = encía o sin etiqueta), desde las piezas separadas."""
    vert = np.zeros(len(arco.vertices), int)
    arbol = cKDTree(arco.vertices)
    for p in carpeta_seg.glob('[1-4][1-8].stl'):
        d, i = arbol.query(trimesh.load(p, process=False).vertices)
        vert[i[d < 1e-4]] = int(p.stem)
    f = vert[arco.faces]
    # una cara es de la pieza si sus tres vértices lo son
    return np.where((f[:, 0] == f[:, 1]) & (f[:, 1] == f[:, 2]), f[:, 0], 0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('casos'); ap.add_argument('seg'); ap.add_argument('salida')
    ap.add_argument('--piezas', default='16,14,11,26,24,21')
    ap.add_argument('--solo', default='', help='casos separados por coma (por defecto, todos)')
    a = ap.parse_args()
    piezas = [int(x) for x in a.piezas.split(',')]
    resumen, vistos = [], {}
    for c in sorted(Path(a.casos).iterdir()):
        if not c.is_dir() or (a.solo and c.name not in a.solo.split(',')):
            continue
        sup, inf = c / f'{c.name}_ios' / f'{c.name}_UpperJawScan.stl', c / f'{c.name}_ios' / f'{c.name}_LowerJawScan.stl'
        seg = Path(a.seg) / f'{c.name}_UpperJawScan'
        if not (sup.exists() and inf.exists() and seg.exists()):
            continue
        # el dataset trae escaneos repetidos con otro número (017 y 018 son el mismo archivo): un caso, una vez
        firma = hashlib.md5(sup.read_bytes()).hexdigest()
        if firma in vistos:
            print(f'{c.name}: mismo escaneo que {vistos[firma]}, se saltea', flush=True)
            continue
        vistos[firma] = c.name
        arco = trimesh.load(sup, process=True)
        et = etiquetas_por_cara(arco, seg)
        for fdi in piezas:
            t0 = time.time()
            destino = Path(a.salida) / f'{c.name}_{fdi}'
            shutil.rmtree(destino, ignore_errors=True)
            try:
                res = preparar(arco, et, fdi, Parametros())
                motivo = corona_plausible(fdi, res['medidas'])
                if not motivo and res['medidas']['margen_a_malla_max_mm'] > 0.05:
                    motivo = f"el margen se despega {res['medidas']['margen_a_malla_max_mm']:.2f} mm de la arcada"
                if not motivo and res['medidas']['aristas_de_borde_en_el_margen']:
                    motivo = f"la costura deja {res['medidas']['aristas_de_borde_en_el_margen']} aristas abiertas en el margen"
                if not motivo and res['medidas']['autointersecciones_en_el_margen']:
                    motivo = (f"la costura deja {res['medidas']['autointersecciones_en_el_margen']} pares de caras "
                              f"cruzadas a ≤ 1 mm del margen")
                if motivo:
                    raise ValueError(motivo)
                guardar_caso(res, inf, destino, {'caso': c.name, 'fdi': fdi, 'dataset': 'figshare 26965903 (CC BY 4.0)', 'tamano_referencia': WHEELER})
                m = res['medidas']
                resumen.append({'caso': c.name, 'fdi': fdi, 'ok': True, 'seg': round(time.time() - t0, 1), **m})
                print(f"{c.name} {fdi}: reducción mediana {m['reduccion_mediana_mm']:.2f} mm (p10 {m['reduccion_p10_mm']:.2f}, "
                      f"p90 {m['reduccion_p90_mm']:.2f}) · {time.time() - t0:.0f} s", flush=True)
            except Exception as e:  # el caso se saltea y se dice por qué
                resumen.append({'caso': c.name, 'fdi': fdi, 'ok': False, 'motivo': str(e)})
                print(f'{c.name} {fdi}: SALTEADO — {e}', flush=True)
    Path(a.salida).mkdir(parents=True, exist_ok=True)
    json.dump(resumen, open(Path(a.salida) / 'resumen.json', 'w'), indent=1, ensure_ascii=False)
    print(sum(r['ok'] for r in resumen), 'casos de', len(resumen))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
