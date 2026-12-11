"""LA CORONA DE APEX CONTRA EL BANCO, CON LAS MEDIDAS DEL ARNÉS (fase 2 de docs/general-apex.md).

    .venv/bin/python Motor/medir_corona_apex.py <banco/casos> <salida de corona_banco> [<metricas_nuestras.json>]

Mide lo que dejó `Geometria/examples/corona_banco.rs`, en el marco de la pieza, con las funciones de medir_banco:
    colocación  la pieza de biblioteca colocada contra el diente original (superficie p95 y anchos; aceptación 0,3 mm)
    adaptación  `pared_al_margen` de la corona (la pared EXACTA a la altura del margen; aceptación 20 µm)
    intradós    cemento real: distancia de los puntos del muñón (por encima de margen + rampa + 0,5 mm) a la corona,
                contra el declarado de Apex (aceptación ±10 µm de la mediana)
    forma       sólo la variante «ideal»: cuánto se aparta la corona del diente original del que salió (p95)
"""
import json
import os
import statistics as st
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
from adaptar_corona import pared_al_margen  # noqa: E402
from medir_banco import ACEPTACION, a_marco, altura_sobre_margen, huella, malla_en_marco  # noqa: E402


#: Qué coronas se miden (variable MEDIR, separadas por coma): medir las cinco en 25 casos son ~15 min de CPU.
VARIANTES = [v for v in os.environ.get('MEDIR', 'biblioteca,ideal,hibrida,ideal_sin_fresa,ideal_arcada').split(',') if v]


def cargar(p: Path):
    if not p.exists():
        return None
    m = trimesh.load(p, process=True)
    return m if isinstance(m, trimesh.Trimesh) and len(m.faces) else None


def medir(casos: Path, sal: Path, caso: str, r: dict) -> dict:
    v = json.load(open(casos / caso / 'verdad.json'))
    M = np.array(v['marco_mundo_a_pieza'])
    margen = a_marco(M, np.array(v['margen_mm']))
    ideal = malla_en_marco(casos / caso / 'corona_ideal.stl', M)
    prep = malla_en_marco(casos / caso / 'preparacion.stl', M)
    pts_ideal = ideal.vertices[altura_sobre_margen(ideal.vertices, margen) > 0.5]
    fila = {}
    col = cargar(sal / caso / 'colocada.stl')
    if col is not None:
        d = trimesh.proximity.closest_point(col, pts_ideal[:: max(1, len(pts_ideal) // 4000)])[1]
        ai, bi = huella(pts_ideal)
        ac, bc = huella(col.vertices[col.vertices[:, 2] > margen[:, 2].mean() + 0.5])
        tol = ACEPTACION['colocacion']['ancho_mm']
        fila['colocacion'] = {'superficie_p95_mm': round(float(np.percentile(d, 95)), 2), 'superficie_media_mm': round(float(d.mean()), 2),
                              'anchos_mm': [round(ac, 2), round(ai, 2), round(bc, 2), round(bi, 2)],
                              'aprueba': abs(ac - ai) <= tol and abs(bc - bi) <= tol}
    cem = r.get('parametros', {}).get('cemento_mm', 0.045)
    rampa = r.get('parametros', {}).get('rampa_mm', 1.0)
    muñon = prep.vertices[altura_sobre_margen(prep.vertices, margen) > rampa + 0.5]
    for k in VARIANTES:
        c = cargar(sal / caso / f'corona_{k}.stl')
        if c is None and k not in ('biblioteca', 'ideal'):
            continue
        if c is None:
            fila[k] = {'corre': False, 'motivo': (r.get(k) or {}).get('error', 'sin corona')}
            continue
        f = {'auditoria_apex': (r.get(k) or {}).get('auditoria', {})}
        try:
            pm = pared_al_margen(c.vertices, c.faces, margen)
            f['adaptacion'] = {'max_um': round(1000 * pm['max_mm']), 'media_um': round(1000 * pm['media_mm']),
                               'p95_um': round(1000 * pm['p95_mm']), 'sin_pared': pm['sin_pared'],
                               'aprueba': 1000 * pm['max_mm'] <= ACEPTACION['adaptacion']['max_um']}
        except Exception as e:  # noqa: BLE001
            f['adaptacion'] = {'corre': False, 'motivo': str(e)[:200]}
        if len(muñon):
            q = muñon[:: max(1, len(muñon) // 3000)]
            dist = trimesh.proximity.closest_point(c, q)[1]
            # El muñón queda en el HUECO de la corona, afuera del material: su distancia al intradós es el cemento. Un
            # punto del muñón ADENTRO del material es penetración (la corona no asienta): va negativo.
            adentro = c.contains(q) if c.is_watertight else np.zeros(len(q), bool)
            real = np.where(adentro, -dist, dist)
            err = 1000 * (float(np.median(real)) - cem)
            f['intrados'] = {'cemento_declarado_um': round(1000 * cem), 'real_mediana_um': round(1000 * float(np.median(real))),
                             'p10_um': round(1000 * float(np.percentile(real, 10))), 'p90_um': round(1000 * float(np.percentile(real, 90))),
                             'penetracion_pct': round(100 * float(adentro.mean()), 2), 'estanca': bool(c.is_watertight),
                             'aprueba': abs(err) <= ACEPTACION['intrados']['error_um']}
        if k != 'biblioteca':
            d = trimesh.proximity.closest_point(c, pts_ideal[:: max(1, len(pts_ideal) // 4000)])[1]
            f['forma_p95_mm'] = round(float(np.percentile(d, 95)), 3)
        fila[k] = f
    return fila


def main() -> int:
    casos, sal = Path(sys.argv[1]), Path(sys.argv[2])
    resumen = json.load(open(sal / 'resumen.json'))
    nuestras = {}
    if len(sys.argv) > 3:
        for c in json.load(open(sys.argv[3])).get('casos', []):
            nuestras[c['caso']] = c
    # Con las métricas nuestras se miden SÓLO los casos comunes: medir los 98 son ~40 min de CPU (pared_al_margen tira
    # 720 rayos por corona) y lo que sirve para decidir es la comparación.
    elegidos = [c for c in sorted(resumen) if 'error' not in resumen[c] and (not nuestras or c in nuestras)]
    filas = {}
    for c in elegidos:
        filas[c] = medir(casos, sal, c, resumen[c])
        print(f'{c} medido', flush=True)
    json.dump(filas, open(sal / 'medido.json', 'w'), indent=1)

    def med(vals):
        vals = [x for x in vals if x is not None]
        return (st.median(vals), len(vals)) if vals else (None, 0)

    def linea(t, vals, aprueban, unidad):
        m, n = med(vals)
        if n:
            print(f'  {t:<34} mediana {m:>8} {unidad}   n={n:>3}   aprueban {aprueban}')

    def bloque(sel, titulo):
        print(f'\n{titulo} ({len(sel)} casos)')
        F = [filas[c] for c in sel]
        print(' colocación (superficie p95 contra el diente original; aceptación: anchos ±0,3 mm)')
        linea('Apex biblioteca', [f.get('colocacion', {}).get('superficie_p95_mm') for f in F], sum(bool(f.get('colocacion', {}).get('aprueba')) for f in F), 'mm')
        if nuestras:
            linea('nuestra (26/10)', [nuestras[c].get('colocacion', {}).get('superficie_p95_mm') for c in sel if c in nuestras],
                  sum(bool(nuestras[c].get('colocacion', {}).get('aprueba')) for c in sel if c in nuestras), 'mm')
        print(' adaptación (pared a la altura exacta del margen, máx; aceptación 20 µm)')
        for k in VARIANTES:
            linea(f'Apex {k}', [f.get(k, {}).get('adaptacion', {}).get('max_um') for f in F], sum(bool(f.get(k, {}).get('adaptacion', {}).get('aprueba')) for f in F), 'µm')
        if nuestras:
            linea('nuestra (26/10)', [nuestras[c].get('adaptacion', {}).get('max_um') for c in sel if c in nuestras],
                  sum(bool(nuestras[c].get('adaptacion', {}).get('aprueba')) for c in sel if c in nuestras), 'µm')
        print(' intradós (cemento real, mediana; declarado 45 µm, aceptación ±10 µm)')
        for k in VARIANTES:
            linea(f'Apex {k}', [f.get(k, {}).get('intrados', {}).get('real_mediana_um') for f in F], sum(bool(f.get(k, {}).get('intrados', {}).get('aprueba')) for f in F), 'µm')
            linea(f'  muñón penetrado {k}', [f.get(k, {}).get('intrados', {}).get('penetracion_pct') for f in F], '-', '%')
        linea('forma de la corona «ideal» (p95)', [f.get('ideal', {}).get('forma_p95_mm') for f in F], '-', 'mm')
        linea('forma de la «hibrida» vs original (p95)', [f.get('hibrida', {}).get('forma_p95_mm') for f in F], '-', 'mm')
        val = sum(bool(f.get('biblioteca', {}).get('auditoria_apex', {}).get('valida_para_produccion')) for f in F)
        print(f'  auditoría propia de Apex: «válida para producción» en {val} de {len(F)}')

    for k in VARIANTES:
        no = [(c, filas[c][k].get('motivo')) for c in filas if filas[c].get(k, {}).get('corre') is False]
        if no:
            print(f'{k}: no corre en {len(no)}: ' + '; '.join(f'{c} ({str(m)[:70]})' for c, m in no[:6]))
    bloque(list(filas), 'Todos')
    comunes = [c for c in filas if c in nuestras]
    if comunes:
        bloque(comunes, 'Los casos medidos el 26/10 con lo nuestro')
    return 0


if __name__ == '__main__':
    sys.exit(main())
