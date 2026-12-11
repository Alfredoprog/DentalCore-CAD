"""EL MARGEN DE APEX CONTRA EL BANCO, CON LA MISMA VARA QUE EL NUESTRO (fase 1 de docs/general-apex.md).

    .venv/bin/python Motor/medir_margen_apex.py <banco/casos> <curvas.json> [<metricas_nuestras.json>]

`curvas.json` lo deja `Geometria/examples/margen_banco.rs`. Por caso y variante (iman8, sin_iman8, auto): media y máximo
de la distancia simétrica a la curva verdadera (`distancia_curvas` de medir_banco, densificada a 5 µm). Antes, comprueba
que el marco de la pieza que usó Rust sea el mismo que el de Python (`a_marco`): si no, los números no valen nada.
Con las métricas nuestras (`metricas/<fecha>.json`), compara caso por caso contra la geodésica de 8 anclajes.
"""
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from medir_banco import ACEPTACION, a_marco, distancia_curvas  # noqa: E402


VARIANTES = (('iman8', 'Apex 8 clics con imán'), ('sin_iman8', 'Apex 8 clics sin imán'), ('auto', 'Apex automático (1 clic)'),
             ('auto_munon', 'Apex automático, muñón'), ('iman8_munon', 'Apex 8 clics, muñón'),
             ('auto_centrada', 'Apex auto, semilla al centro'))


def main() -> int:
    casos, curvas = Path(sys.argv[1]), json.load(open(sys.argv[2]))
    nuestras = {}
    if len(sys.argv) > 3:
        d = json.load(open(sys.argv[3]))
        cs = d.get('casos') or d.get('detalle')
        for c in cs:
            if c.get('margen', {}).get('media_um') is not None:
                nuestras[c['caso']] = c['margen']
    acep = ACEPTACION['margen']
    filas, peor_marco = {}, 0.0
    for caso, r in sorted(curvas.items()):
        if 'error' in r:
            print(f'{caso}: {r["error"]}')
            continue
        v = json.load(open(casos / caso / 'verdad.json'))
        verdad = a_marco(np.array(v['marco_mundo_a_pieza']), np.array(v['margen_mm']))
        peor_marco = max(peor_marco, float(np.abs(verdad - np.array(r['verdad'])).max()))
        fila = {}
        for k in [v[0] for v in VARIANTES]:
            if k not in r:
                continue
            c = np.array(r[k]['curva'])
            if len(c) < 3:
                fila[k] = None
                continue
            media, maximo = (1000 * x for x in distancia_curvas(c, verdad))
            fila[k] = {'media_um': round(media), 'max_um': round(maximo), 'seg': round(r[k]['seg'], 3),
                       'aprueba': media <= acep['media_um'] and maximo <= acep['max_um']}
        filas[caso] = fila
    print(f'marco de la pieza: Rust contra Python, diferencia máxima {peor_marco * 1000:.3f} µm')
    if peor_marco > 1e-3:
        print('EL MARCO NO COINCIDE: no se comparan números.')
        return 1

    def resumen(nombre, sel):
        vals = [f for f in sel if f]
        if not vals:
            return
        print(f'{nombre:<26} n={len(vals):>3}  media mediana {st.median(x["media_um"] for x in vals):>5} µm   '
              f'máx mediano {st.median(x["max_um"] for x in vals):>5} µm   aprueban {sum(x["aprueba"] for x in vals)}')

    print(f'\nTodos los casos ({len(filas)}), aceptación media ≤ {acep["media_um"]} µm y máx ≤ {acep["max_um"]} µm:')
    for k, t in VARIANTES:
        resumen(t, [f.get(k) for f in filas.values()])
    comunes = [c for c in filas if c in nuestras]
    if comunes:
        print(f'\nLos {len(comunes)} casos medidos el 26/10 con nuestra geodésica de 8 anclajes:')
        print(f'{"Nuestra geodésica 8 clics":<26} n={len(comunes):>3}  media mediana {st.median(nuestras[c]["media_um"] for c in comunes):>5} µm   '
              f'máx mediano {st.median(nuestras[c]["max_um"] for c in comunes):>5} µm   aprueban {sum(bool(nuestras[c].get("aprueba")) for c in comunes)}')
        for k, t in VARIANTES:
            resumen(t, [filas[c].get(k) for c in comunes])
    json.dump(filas, open(Path(sys.argv[2]).with_suffix('.medido.json'), 'w'), indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
