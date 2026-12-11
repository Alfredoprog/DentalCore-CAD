"""LOS CONTACTOS DE APEX CONTRA EL BANCO, CON LAS MEDIDAS DEL ARNÉS (fase 3 de docs/general-apex.md).

    .venv/bin/python Motor/medir_oclusion_apex.py <banco/casos> <salida de oclusion_banco> <metricas_nuestras.json>

Mide lo que dejó `Geometria/examples/oclusion_banco.rs` con las MISMAS funciones con que el arnés midió lo nuestro
(`medir_banco.oclusion` e `interproximal`, contra el vecino crudo y contra su pared bloqueada), y lo pone al lado de la
corona nuestra ajustada (`ajustar_contactos.ajustar`) de las métricas del 26/10 en los mismos casos:
    antagonista  penetración máxima y área de contacto (número de giro sobre parche local)
    vecinos      penetración contra la pared bloqueada (lo que impide insertar), contacto y vecinos sin contacto
    espesor      el que deja Apex (p1 de la distancia de lo externo al intradós; lo escribe el arnés de Rust)
"""
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
from colocar_corona import contactos_vecinos  # noqa: E402
from medir_banco import _muro_banco, a_marco, interproximal, malla_en_marco, oclusion, vecinos_banco  # noqa: E402

VARIANTES = ['corona_sin_ant', 'corona_con_ant', 'smart', 'con_ant_prox']


def cargar(p: Path):
    if not p.exists():
        return None
    m = trimesh.load(p, process=True)
    return m if isinstance(m, trimesh.Trimesh) and len(m.faces) else None


def medir(casos: Path, sal: Path, caso: str) -> dict:
    v = json.load(open(casos / caso / 'verdad.json'))
    fdi = int(v['origen']['fdi'])
    M = np.array(v['marco_mundo_a_pieza'])
    margen = a_marco(M, np.array(v['margen_mm']))
    arcada = malla_en_marco(casos / caso / 'arcada_preparada.stl', M)
    prep = malla_en_marco(casos / caso / 'preparacion.stl', M)
    ideal = malla_en_marco(casos / caso / 'corona_ideal.stl', M)
    ant = malla_en_marco(casos / caso / 'antagonista.stl', M)
    vest = -arcada.vertices.mean(0); vest[2] = 0
    con = contactos_vecinos(arcada.vertices, arcada.faces, margen, fdi, np.array([0, 0, 1.0]), vest)
    vec = vecinos_banco(arcada, prep, ideal, margen, np.asarray(con['ejes']['mesial'], float))
    coronas = {k: cargar(sal / caso / f'oclu_{k}.stl') for k in VARIANTES}
    fila = {}
    for k, c in coronas.items():
        if c is None:
            continue
        r = {'antagonista': oclusion(c.vertices, c.faces, ant, fdi), 'vecinos': {}}
        for lado, (f, h) in vec.items():
            muro = _muro_banco(arcada.vertices, f, h, margen, (ideal.vertices, c.vertices))
            r['vecinos'][lado] = interproximal(c.vertices, c.faces, arcada.vertices, f, margen, muro)
        fila[k] = r
    return fila


def mediana(xs):
    xs = [x for x in xs if x is not None]
    return (round(st.median(xs), 3), len(xs)) if xs else (None, 0)


def main() -> int:
    casos, sal, nuestras = Path(sys.argv[1]), Path(sys.argv[2]), json.load(open(sys.argv[3]))['casos']
    espesores = json.load(open(sal / 'oclusion.json'))
    nombres = sorted(espesores)
    filas = {}
    for n in nombres:
        filas[n] = medir(casos, sal, n)
        print(n, 'medido', flush=True)
    json.dump(filas, open(sal / 'oclusion_medida.json', 'w'), indent=1)

    ours = {r['caso']: r for r in nuestras if r['caso'] in filas}
    print(f'\n{len(nombres)} casos — contacto justo (0 mm) al antagonista y a los vecinos\n')
    print(f'{"":28s} {"pen. antag. mm":>15s} {"contacto mm²":>13s} {"pen. muro mm (p90)":>19s} {"vecinos sin contacto":>21s} {"espesor p1 mm":>14s}')

    def renglon(nombre, ant_pen, ant_ct, muro, sin_ct, esp):
        m_ap, n_ap = mediana(ant_pen)
        m_ct, _ = mediana(ant_ct)
        p90 = round(float(np.percentile([x for x in muro if x is not None], 90)), 3) if any(x is not None for x in muro) else None
        m_es, _ = mediana(esp)
        print(f'{nombre:28s} {str(m_ap):>15s} {str(m_ct):>13s} {str(mediana(muro)[0]) + " (" + str(p90) + ")":>19s} '
              f'{str(sin_ct):>21s} {str(m_es):>14s}   n={n_ap}')

    for etapa in ('disenada', 'ajustada'):
        a = [ours[n]['contactos'].get(etapa, {}) for n in ours]
        vs = [lado.get(etapa, {}) for n in ours for lado in ours[n].get('ajuste', {}).get('vecinos', {}).values()]
        renglon(f'nuestra {etapa}', [x.get('penetracion_max_mm') for x in a], [x.get('contacto_mm2') for x in a],
                [x.get('muro_penetracion_max_mm') for x in vs], sum(1 for x in vs if x.get('muro_contacto_mm2', 0) == 0), [])
    for k in VARIANTES:
        a = [filas[n][k]['antagonista'] for n in filas if k in filas[n]]
        vs = [x for n in filas if k in filas[n] for x in filas[n][k]['vecinos'].values()]
        esp = [(espesores[n].get(k) or {}).get('espesor', {}) or {} for n in filas]
        renglon(f'Apex {k}', [x.get('penetracion_max_mm') for x in a], [x.get('contacto_mm2') for x in a],
                [x.get('muro_penetracion_max_mm') for x in vs], sum(1 for x in vs if x.get('muro_contacto_mm2', 0) == 0),
                [e.get('p1_mm') for e in esp])
    return 0


if __name__ == '__main__':
    sys.exit(main())
