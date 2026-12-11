"""EL ESPESOR Y LA OCLUSIÓN DESPUÉS DE LA CÁSCARA (fase 3 de docs/general-apex.md).

    .venv/bin/python Motor/medir_espesor_apex.py <banco/casos> <salida de espesor_banco>

La cáscara de Apex trae su propio piso de espesor, y `smart_enforce_min_thickness` lo refuerza: las dos cosas empujan
la superficie externa HACIA AFUERA, es decir, de vuelta hacia el antagonista que la oclusión acababa de dejar en
contacto justo. Esto mide cuánto: la penetración en el antagonista (`medir_banco.oclusion`, la del arnés) de nuestra
corona ajustada, de la cáscara armada sobre ella y de la cáscara reforzada, al lado del espesor que dejó cada una
(lejos del margen; lo escribe `Geometria/examples/espesor_banco.rs`).
"""
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
from medir_banco import a_marco, malla_en_marco, oclusion  # noqa: E402

ETAPAS = (('ajustada_nuestra', 'corona ajustada (nuestra)'), ('esp_cascara', 'cáscara de Apex encima'),
          ('esp_reforzada', '+ smart_enforce_min_thickness'))


def main() -> int:
    casos, sal = Path(sys.argv[1]), Path(sys.argv[2])
    esp = json.load(open(sal / 'espesor.json'))
    filas = {}
    for n in sorted(esp):
        v = json.load(open(casos / n / 'verdad.json'))
        M = np.array(v['marco_mundo_a_pieza'])
        ant = malla_en_marco(casos / n / 'antagonista.stl', M)
        fdi = int(v['origen']['fdi'])
        filas[n] = {}
        for k, _ in ETAPAS:
            p = sal / n / f'{k}.stl'
            if p.exists():
                c = trimesh.load(p, process=True)
                filas[n][k] = oclusion(c.vertices, c.faces, ant, fdi)
        print(n, 'medido', flush=True)
    json.dump(filas, open(sal / 'espesor_medido.json', 'w'), indent=1)

    def med(xs):
        xs = [x for x in xs if x is not None]
        return f'{st.median(xs):.3f} (p90 {np.percentile(xs, 90):.3f}, n={len(xs)})' if xs else '—'

    print(f'\n{len(filas)} casos — espesor mínimo declarado 0,6 mm (el de Apex, sólo para medir)\n')
    for k, et in ETAPAS:
        pen = [filas[n].get(k, {}).get('penetracion_max_mm') for n in filas]
        print(f'{et:34s} penetración en el antagonista, mm: {med(pen)}')
    for k in ('cascara', 'reforzada'):
        e = [esp[n].get(k) or {} for n in esp]
        print(f'espesor {k:10s} lejos del margen, mínimo mm: {med([x.get("min_mm") for x in e])}; '
              f'vértices bajo el mínimo: {med([x.get("bajo_minimo") for x in e])}')
    print(f'intradós movido por el refuerzo, máx mm: {max(esp[n].get("intrados_movido_mm", 0) for n in esp):.4f}')
    print(f'externo movido por el refuerzo, mediana del máx mm: {med([esp[n].get("externo_movido_max_mm") for n in esp])}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
