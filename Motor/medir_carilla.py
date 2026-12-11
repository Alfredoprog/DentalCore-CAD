"""LA CÁSCARA DE CARILLA CONTRA LA CARILLA IDEAL — .venv/bin/python Motor/medir_carilla.py <carillas/001_11> [...]

Mide `cascara_apex.stl` (de `Geometria/examples/carilla_banco.rs`) contra lo que el tallado le sacó al diente
(`carilla_ideal.stl`, de `carilla_virtual.py`):

  · estanca y volumen (el ideal menos la capa de cemento: área de la ventana × espaciador);
  · cierre: cada punto del margen verdadero a la superficie de la cáscara;
  · la cara de afuera contra la cara vestibular original (dentro de la ventana) — la carilla tiene que devolver el
    diente que estaba;
  · lo que se sale: la parte de la cáscara a más de 0,2 mm de la carilla ideal (una carilla que envuelve el borde o la
    cara palatina ya no es una carilla), en mm²;
  · el hueco del cemento: la cara de adentro contra la preparación.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import trimesh


#: `SALIDA=cascara_preop`: la cáscara armada con otro nombre (`carilla_banco.rs` con el mismo `SALIDA`).
SALIDA = os.environ.get('SALIDA', 'cascara_apex')


def medir(d: Path) -> dict:
    v = json.loads((d / 'verdad.json').read_text())
    aud = json.loads((d / f'{SALIDA}.json').read_text())
    if 'error' in aud:
        return {'caso': d.name, 'error': aud['error']}
    s = trimesh.load(d / f'{SALIDA}.stl', process=True)
    ideal = trimesh.load(d / 'carilla_ideal.stl', process=False)
    diente = trimesh.load(d / 'diente_original.stl', process=False)
    prep = trimesh.load(d / 'arcada_superior_preparada.stl', process=False)
    M = np.array(v['margen_mm'])
    gap = aud['espaciador_mm']
    area = v['medidas']['area_ventana_mm2']

    cierre = trimesh.proximity.closest_point(s, M)[1]
    # cada cara de la cáscara: ¿cerca de la preparación (adentro) o afuera?
    cen = s.triangles_center
    a_prep = trimesh.proximity.closest_point(prep, cen)[1]
    a_ideal = trimesh.proximity.closest_point(ideal, cen)[1]
    adentro = a_prep < gap + 0.03
    afuera = ~adentro
    a_diente = trimesh.proximity.closest_point(diente, cen[afuera])[1]
    sale = a_ideal > 0.2
    return {
        'caso': d.name, 'auditoria': {k: aud[k] for k in ('valida', 'expuestos', 'penetracion_mm', 'eje_corregido', 'aviso')},
        'estanca': bool(s.is_watertight),
        'volumen_mm3': float(s.volume) if s.is_watertight else None,
        'volumen_ideal_mm3': v['medidas']['volumen_carilla_mm3'],
        'volumen_esperado_mm3': v['medidas']['volumen_carilla_mm3'] - area * gap,
        'cierre_margen_mm': {'mediana': float(np.median(cierre)), 'p95': float(np.percentile(cierre, 95)), 'max': float(cierre.max())},
        'afuera_contra_original_mm': {'mediana': float(np.median(a_diente)), 'p95': float(np.percentile(a_diente, 95)),
                                      'max': float(a_diente.max())},
        'adentro_contra_prep_mm': {'mediana': float(np.median(a_prep[adentro])), 'p95': float(np.percentile(a_prep[adentro], 95))},
        'area_cascara_mm2': float(s.area),
        'area_ideal_mm2': float(ideal.area),
        'sale_de_la_carilla_mm2': float(s.area_faces[sale].sum()),
        'sale_max_mm': float(a_ideal.max()),
    }


if __name__ == '__main__':
    for x in sys.argv[1:]:
        print(json.dumps(medir(Path(x)), indent=1, ensure_ascii=False))
