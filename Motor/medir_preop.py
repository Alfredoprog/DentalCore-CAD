"""El registro del Pre-Op en el banco de carillas, con su contraprueba.

    .venv/bin/python Motor/medir_preop.py <banco>/carillas [--caso 001_11] [--json salida.json]

Por caso (Pre-Op de `preop_virtual.py`, con la transformación verdadera en `preop.json`):
  · PROPIO: el Pre-Op del caso contra su arcada tallada. El error es el corrimiento máximo, entre la pose registrada y
    la verdadera, de los vértices del Pre-Op a < 8 mm del margen (la pieza de la carilla y alrededor).
  · AJENO: el Pre-Op del caso siguiente que sea de OTRO paciente. Tiene que negarse (`--sin-ajeno` lo salta).
`--pieza` deja `preop_pieza.stl` (la pieza para la carilla, del Pre-Op registrado) en cada caso que aprueba.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import trimesh

from registro_preop import aplicar, pieza_de, registrar


def _cargar(d: Path):
    return trimesh.load(d / 'preop.stl', process=True), np.array(json.loads((d / 'preop.json').read_text())['T_preop_a_tallada'])


def medir(d: Path, ajeno: Path | None, pieza: bool = False):
    t = trimesh.load(d / 'arcada_superior_preparada.stl', process=True)
    m = np.array(json.loads((d / 'verdad.json').read_text())['margen_mm'])
    p, Tv = _cargar(d)
    r = registrar(p.vertices, p.faces, t.vertices, t.faces, m)
    cerca = np.linalg.norm(aplicar(Tv, p.vertices) - m.mean(0), axis=1) < 8
    err = float(np.linalg.norm(aplicar(r['T'], p.vertices[cerca]) - aplicar(Tv, p.vertices[cerca]), axis=1).max())
    fila = {'caso': d.name, 'aprueba': r['aprueba'], 'error_pieza_max_mm': err, **r['medido']}
    if pieza and r['aprueba']:
        V, F = pieza_de(p.vertices, p.faces, r['T'], m)
        trimesh.Trimesh(V, F, process=False).export(d / 'preop_pieza.stl')
    if ajeno is not None:
        q, _ = _cargar(ajeno)
        ra = registrar(q.vertices, q.faces, t.vertices, t.faces, m)
        fila['ajeno'] = {'de': ajeno.name, 'aprueba': ra['aprueba'], **ra['medido']}
    return fila


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('banco'); ap.add_argument('--caso'); ap.add_argument('--json')
    ap.add_argument('--pieza', action='store_true'); ap.add_argument('--sin-ajeno', action='store_true')
    a = ap.parse_args()
    todos = sorted(p for p in Path(a.banco).iterdir() if (p / 'preop.json').exists())
    elegidos = [Path(a.banco) / a.caso] if a.caso else todos
    filas = []
    for d in elegidos:
        k = todos.index(d)
        ajeno = next((todos[(k + i) % len(todos)] for i in range(1, len(todos))
                      if todos[(k + i) % len(todos)].name[:3] != d.name[:3]), None)
        f = medir(d, None if a.sin_ajeno else ajeno, a.pieza)
        filas.append(f)
        aj = f.get('ajeno', {})
        print(f"{f['caso']}  {'aprueba' if f['aprueba'] else 'NO'}  error {f['error_pieza_max_mm'] * 1000:6.1f} µm  "
              f"mediana {f['mediana_mm'] * 1000:4.1f} µm  bajo 0,1 {f['bajo_01']:.3f}  cob {f['cobertura']:.3f}  "
              f"adentro {f['adentro_ventana']:.3f}   ajeno {aj.get('de')}: {'APRUEBA' if aj.get('aprueba') else 'se niega'} "
              f"(cob {aj.get('cobertura', 0):.2f}, mediana {aj.get('mediana_mm', 0) * 1000:.0f} µm)", flush=True)
    if a.json:
        Path(a.json).write_text(json.dumps(filas, indent=1))
