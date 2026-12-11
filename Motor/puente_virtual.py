"""UN PUENTE VIRTUAL: una arcada con DOS preparaciones y el hueco del póntico, con la respuesta conocida.

    .venv/bin/python Motor/puente_virtual.py <figshare/casos> <seg> <salida> [--caso 012] [--tramo 14,15,16] [--pilares 14,16] [--tallado-completo]

`--tramo` son las piezas en orden de la arcada; `--pilares`, cuáles se tallan (por defecto la primera y la última). Las
demás son pónticos: cada hueco que dejan se cierra con su reborde (14,15,16,17 con pilares 14,17 = dos
pónticos en un hueco; 13..17 con pilares 13,15,17 = pilar intermedio y dos huecos).

No hay casos reales de puente (preparaciones + reborde en el mismo escaneo). Se fabrica como el banco de coronas
(`banco_virtual.py`): sobre una arcada natural segmentada se tallan los dos pilares con `preparacion_virtual.preparar`
(el segundo sobre la arcada que dejó el primero, con las etiquetas pasadas cara por cara), se saca la pieza del medio y
el hueco se cierra con un REBORDE: una membrana tendida desde el borde del hueco (anillos concéntricos cosidos al borde
real, alisados con el borde fijo: la superficie mínima que lo cubre). No es la forma de un reborde cicatrizado —es más
alto junto a los pilares—; alcanza para probar el flujo del puente de punta a punta (margen, corona, oclusión, sólido,
póntico sobre la encía), no para medir la adaptación del póntico (eso se midió en un reborde real, fase 5).

Deja `arcada_superior_preparada.stl`, `arcada_inferior.stl` (el antagonista) y `verdad.json` (los dos márgenes, los
marcos y el hueco).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

from banco_virtual import etiquetas_por_cara
from preparacion_virtual import Parametros, _bordes_ordenados, eje_propio, preparar, tapar_agujeros_chicos


def pasar_etiquetas(antes: trimesh.Trimesh, et: np.ndarray, despues: trimesh.Trimesh, nueva: int) -> np.ndarray:
    """Las etiquetas de `antes` a `despues` por el centro de cada cara: las que no cambiaron conservan la suya; las
    nuevas (el muñón y su costura) son de la pieza que se talló."""
    d, i = cKDTree(antes.triangles_center).query(despues.triangles_center)
    return np.where(d < 1e-5, et[i], nueva)


def reborde(V: np.ndarray, lazo: np.ndarray, anillos: int = 10, vueltas: int = 200):
    """Cierra el lazo `lazo` (índices en V, ordenado) con anillos concéntricos hacia su centro y los alisa con el
    borde fijo. Devuelve (vértices nuevos, caras sobre los índices de V + los nuevos)."""
    P = V[lazo]
    c = P.mean(0)
    n0, nl = len(V), len(lazo)
    nuevos, filas = [], [lazo]
    for k in range(1, anillos):
        t = k / anillos
        filas.append(n0 + (k - 1) * nl + np.arange(nl))
        nuevos.append(P * (1 - t) + c * t)
    centro = n0 + (anillos - 1) * nl
    W = np.vstack(nuevos + [c[None]])
    caras = []
    for a, b in zip(filas[:-1], filas[1:]):
        for j in range(nl):
            j2 = (j + 1) % nl
            caras += [[a[j], a[j2], b[j]], [a[j2], b[j2], b[j]]]
    u = filas[-1]
    caras += [[u[j], u[(j + 1) % nl], centro] for j in range(nl)]
    caras = np.array(caras)
    # alisado: cada vértice interior al promedio de sus vecinos (el borde no se mueve)
    todo = np.vstack([V, W])
    vec = [[] for _ in range(len(todo))]
    for f in caras:
        for x in range(3):
            vec[f[x]] += [f[(x + 1) % 3], f[(x + 2) % 3]]
    interior = np.arange(n0, len(todo))
    vecinos = [np.unique(vec[i]) for i in interior]
    for _ in range(vueltas):
        todo[interior] = np.array([todo[v].mean(0) for v in vecinos])
    return todo[n0:], caras


# LA SEPARACIÓN ENTRE DOS PILARES CONTIGUOS, a la altura del margen: la distancia interdental medida en el límite
# amelocementario (CBCT, 200 pacientes con papilas sanas), media − 3 DE por par. Sólo los pares maxilares posteriores
# que da la tabla 1 (el canino-primer premolar, 2,02 ± 0,622, deja 0,15: no distingue nada). Dos márgenes más cerca que
# esto están por encima del límite amelocementario, casi en el contacto: no queda lugar para la papila (015 26-27 a
# 0,22 mm, 11/12)
SEPARACION_INTERDENTAL = {
    'fuente': 'Oh SC, Kong HJ, Lee W. Evaluation of interdental distance of natural teeth with cone-beam computerized '
              'tomography. J Dent Rehabil Appl Sci 2017;33(4):278-283, tabla 1 (maxilar, en el LAC): media − 3 DE',
    'pares': {(4, 5): (2.12, 0.407), (5, 6): (2.21, 0.426), (6, 7): (1.97, 0.390)},
}


def separacion_minima(fdi_a: int, fdi_b: int) -> float | None:
    """El piso (mm) para dos piezas contiguas del maxilar en la misma hemiarcada, o None si la tabla no tiene el par."""
    if fdi_a // 10 != fdi_b // 10 or fdi_a // 10 not in (1, 2):
        return None
    par = tuple(sorted((fdi_a % 10, fdi_b % 10)))
    if par not in SEPARACION_INTERDENTAL['pares']:
        return None
    media, de = SEPARACION_INTERDENTAL['pares'][par]
    return round(media - 3 * de, 3)


def margenes_contiguos(pilares: list[int], tramo: list[int], margenes: dict) -> list[dict]:
    """Para cada par de pilares contiguos en el tramo: la distancia mínima entre sus márgenes y el piso de la tabla."""
    from scipy.spatial import cKDTree as _kd
    fuera = []
    for a_, b_ in zip(pilares, pilares[1:]):
        if abs(tramo.index(a_) - tramo.index(b_)) != 1:
            continue
        d = float(_kd(np.asarray(margenes[a_], float)).query(np.asarray(margenes[b_], float))[0].min())
        fuera.append({'par': [a_, b_], 'distancia_mm': round(d, 3), 'minimo_mm': separacion_minima(a_, b_)})
    return fuera


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('casos'); ap.add_argument('seg'); ap.add_argument('salida')
    ap.add_argument('--caso', default='012'); ap.add_argument('--tramo', default='14,15,16'); ap.add_argument('--pilares', default='')
    # el tallado COMPLETO: sin restos del contacto (`preparar`, `sin_restos`) y con el margen bajado en la tronera de dos
    # pilares contiguos (`vecino_puntos`). Tallar además contra el antagonista se probó y se sacó (11/12): no hacía falta
    # en ningún caso (el muñón del 27 de 015 ya estaba a 1,76 mm) y dejaba escalones que el 14 de 015 no asentaba. Opcional: el banco se generó sin esto y tiene que poder rehacerse idéntico; los casos
    # de afuera del banco lo usan desde el 11/12
    ap.add_argument('--tallado-completo', action='store_true')
    a = ap.parse_args()
    tramo = [int(x) for x in a.tramo.split(',')]
    pilares = [int(x) for x in a.pilares.split(',')] if a.pilares else [tramo[0], tramo[-1]]
    if pilares[0] != tramo[0] or pilares[-1] != tramo[-1] or any(x not in tramo for x in pilares):
        raise SystemExit('los pilares tienen que estar en el tramo, y el tramo empieza y termina en un pilar (sin cantiléver)')
    ponticos = [x for x in tramo if x not in pilares]
    c = Path(a.casos) / a.caso
    sup, inf = c / f'{a.caso}_ios' / f'{a.caso}_UpperJawScan.stl', c / f'{a.caso}_ios' / f'{a.caso}_LowerJawScan.stl'
    arco = trimesh.load(sup, process=True)
    del_escaneo = len(_bordes_ordenados(arco.faces))
    et = etiquetas_por_cara(arco, Path(a.seg) / f'{a.caso}_UpperJawScan')
    verdad = {'tramo': tramo, 'pilares_fdi': pilares, 'ponticos': ponticos, 'origen': {'caso': a.caso, 'dataset': 'figshare 26965903 (CC BY 4.0)'}, 'pilares': {}}
    # LOS PILARES DE UN PUENTE SE TALLAN PARALELOS: por la bisectriz de sus vías propias. Tallados cada uno por la suya
    # (como el banco de coronas) en 013 divergen 13,6°, y la cáscara por el eje común tiene que rellenar retenciones:
    # reforzada, entraba ~600 µm en el antagonista (05/12)
    verdad['tallado_completo'] = bool(a.tallado_completo)
    ejes = [eje_propio(arco, et, f) for f in pilares]
    comun = sum(ejes) / np.linalg.norm(sum(ejes))
    verdad['eje_comun'] = {'vector': np.round(comun, 6).tolist(),
                           'divergencia_propia_grados': float(max(np.degrees(np.arccos(np.clip(x @ y, -1, 1)))
                                                                  for i, x in enumerate(ejes) for y in ejes[i + 1:]))}
    for fdi in pilares:
        # con el tallado completo, el pilar contiguo que se talla SEGUNDO baja su margen en la tronera hasta el piso, contra el
        # margen del ya tallado (015 27: 0,22 → 0,76 mm, bajado 1,0 mm, hasta el nivel de su margen más bajo). Bajar también
        # el primero contra la superficie del diente vecino se probó: quedó en 0,49 (el margen que se guarda es el borde del
        # muñón, que no sigue al contorno que mide el bucle)
        prev = [f for f in verdad['pilares'] if abs(tramo.index(int(f)) - tramo.index(fdi)) == 1] if a.tallado_completo else []
        vm_ = np.vstack([np.asarray(verdad['pilares'][f]['margen_mm']) for f in prev]) if prev else None
        vmin_ = max((separacion_minima(int(f), fdi) or 0.0) for f in prev) if prev else 0.0
        res = preparar(arco, et, fdi, Parametros(), eje=comun, sin_restos=bool(a.tallado_completo),
                       vecino_puntos=vm_, vecino_minimo_mm=vmin_)
        m = res['medidas']
        if m['aristas_de_borde_en_el_margen'] or m['margen_a_malla_max_mm'] > 0.05:
            raise SystemExit(f'el pilar {fdi} no quedó cosido: {m}')
        nuevo = res['preparada']
        et = pasar_etiquetas(arco, et, nuevo, fdi)
        arco = nuevo
        verdad['pilares'][str(fdi)] = {'margen_mm': np.round(res['margen'], 4).tolist(),
                                      'marco_mundo_a_pieza': np.round(res['marco'], 6).tolist(), 'medidas': m}
        print(f'pilar {fdi}: reducción mediana {m["reduccion_mediana_mm"]:.2f} mm · margen bajado hasta {m["margen_bajado_max_mm"]:.2f} mm', flush=True)
    if a.tallado_completo:
        cont = margenes_contiguos(pilares, tramo, {int(f): v['margen_mm'] for f, v in verdad['pilares'].items()})
        verdad['margenes_contiguos'] = {'pares': cont, 'fuente': SEPARACION_INTERDENTAL['fuente']}
        cerca = [c for c in cont if c['minimo_mm'] is not None and c['distancia_mm'] < c['minimo_mm']]
        if cerca:
            raise SystemExit('márgenes de pilares contiguos más cerca que lo anatómico (sin lugar para la papila): '
                             + '; '.join(f"{c['par'][0]}-{c['par'][1]} a {c['distancia_mm']:.2f} mm, mínimo {c['minimo_mm']:.2f}"
                                         for c in cerca) + f" ({SEPARACION_INTERDENTAL['fuente']})")
    # los pónticos afuera; cada hueco se cierra con su reborde
    for p_ in ponticos:
        if (et == p_).sum() < 200:
            raise SystemExit(f'la pieza {p_} no está en la arcada')
    # el centro de CADA póntico: dos pónticos contiguos pueden dejar dos huecos (la encía entre ellos queda; 013 15-16)
    centros = {p_: arco.triangles_center[et == p_].mean(0) for p_ in ponticos}
    quedan = ~np.isin(et, ponticos)
    sin = trimesh.Trimesh(arco.vertices, arco.faces[quedan], process=False)
    sin.remove_unreferenced_vertices()
    V, caras, huecos = np.asarray(sin.vertices), np.asarray(sin.faces), []
    lazos = _bordes_ordenados(sin.faces)
    # el hueco de cada póntico: el lazo de borde más cercano a donde estaba (el borde del escaneo queda lejos); dos
    # pónticos que comparten hueco lo cierran una sola vez
    elegidos = {}
    for p_, c_ in centros.items():
        k = min(range(len(lazos)), key=lambda i: np.linalg.norm(sin.vertices[lazos[i]].mean(0) - c_))
        elegidos.setdefault(k, []).append(p_)
    for k, gr in elegidos.items():
        lazo, c_ = lazos[k], np.mean([centros[p_] for p_ in gr], axis=0)
        W, F = reborde(sin.vertices, lazo)
        n_s = len(sin.vertices)   # los vértices nuevos del reborde van detrás de los de los huecos anteriores
        F = np.where(F >= n_s, F + (len(V) - n_s), F)
        # el reborde recorre su borde al REVÉS que las caras de la arcada que lo comparten (si no, la orientación se rompe)
        a0, a1 = lazo[0], lazo[1]
        misma = any((f[k] == a0 and f[(k + 1) % 3] == a1) for f in sin.faces for k in range(3) if a0 in f and a1 in f)
        if misma:
            F = F[:, ::-1]
        V, caras = np.vstack([V, W]), np.vstack([caras, F])
        P = sin.vertices[lazo]
        huecos.append({'ponticos': gr, 'centro': np.round(c_, 4).tolist(), 'lazo_puntos': len(lazo),
                       'ancho_mm': float(np.ptp(P @ np.linalg.svd(P - P.mean(0))[2][0]))})
    caras = tapar_agujeros_chicos(caras)   # los agujeritos que ya traía (≤ 40 vértices)
    m = trimesh.Trimesh(V, caras, process=False)
    abiertas = len(_bordes_ordenados(m.faces))
    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    m.export(salida / 'arcada_superior_preparada.stl')
    trimesh.load(inf).export(salida / 'arcada_inferior.stl')
    verdad['huecos'] = huecos
    if len(huecos) == 1:
        verdad['hueco'] = huecos[0]   # el nombre de siempre, para los puentes de 3
    verdad['bordes_abiertos'] = abiertas
    verdad['orientacion_consistente'] = bool(m.is_winding_consistent)
    json.dump(verdad, open(salida / 'verdad.json', 'w'), indent=1, ensure_ascii=False)
    print(f'{len(huecos)} hueco(s), rebordes sobre lazos de {[h["lazo_puntos"] for h in huecos]} · bordes abiertos que quedan {abiertas} (el escaneo traía {del_escaneo}; los chicos se tapan) · orientación consistente {m.is_winding_consistent}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
