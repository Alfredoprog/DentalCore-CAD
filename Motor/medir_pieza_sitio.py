"""LA PIEZA CONTRA EL SITIO: qué escala pide cada pieza de biblioteca en cada sitio del banco.

En cada preparación del banco se coloca la pieza correcta y las otras del mismo cuadrante (`colocar_por_eje`, con los
contactos de los vecinos del sitio) y se guardan las escalas MD/VL sin acotar. De acá salen `REFERENCIA_ESCALA` y
`TOLERANCIA_REFERENCIA` de `colocar_corona.py` (05/12/2026: 98 casos). Con la referencia ya puesta, las piezas que se
salen quedan como `error` («no es la misma pieza»): volver a correrlo mide cuántas atrapa.

    .venv/bin/python Motor/medir_pieza_sitio.py salida.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medir_banco import a_marco, malla_en_marco  # noqa: E402
from colocar_corona import colocar_por_eje, CONTACTO_JUSTO, piezas_disponibles  # noqa
from colocar_corona import contactos_vecinos  # noqa
from caso import marco_pieza  # noqa
CASOS = Path.home() / 'Desktop/datasets/banco_preparaciones/casos'
disp = set(piezas_disponibles())
filas = []
for c in sorted(CASOS.iterdir()):
    if not (c / 'verdad.json').exists(): continue
    v = json.load(open(c / 'verdad.json')); fdi = int(v['origen']['fdi']); M = np.array(v['marco_mundo_a_pieza'])
    margen = a_marco(M, np.array(v['margen_mm']))
    arcada = malla_en_marco(c / 'arcada_preparada.stl', M); ant = malla_en_marco(c / 'antagonista.stl', M)
    try:
        aw, antw = trimesh.load(c / 'arcada_preparada.stl'), trimesh.load(c / 'antagonista.stl')
        mk = marco_pieza(fdi, np.array(v['margen_mm']), aw.vertices, aw.faces, antw.vertices)
        vest = M[:3, :3] @ mk['ejes']['vestibular']
        con = contactos_vecinos(arcada.vertices, arcada.faces, margen, fdi, np.array([0, 0, 1.0]), vest)
    except Exception as e:
        print(c.name, 'sin contactos', str(e)[:80], flush=True); continue
    q = fdi // 10
    for t in range(1, 8):
        lib = q * 10 + t
        if lib not in disp: continue
        try:
            col = colocar_por_eje(lib, margen, np.array([0, 0, 1.0]), con['ejes']['vestibular'], CONTACTO_JUSTO, contactos=con, antagonista=ant.vertices)
            filas.append({'caso': c.name, 'sitio': fdi, 'pieza': lib, 'md': col.escalas['md'], 'vl': col.escalas['vl'], 'og': col.escalas.get('og'),
                          'crudas': col.procedencia.get('escalas_sin_acotar'), 'avisos': col.procedencia.get('avisos'), 'contactos': con['confianza']})
        except Exception as e:
            filas.append({'caso': c.name, 'sitio': fdi, 'pieza': lib, 'error': str(e)[:160]})
    print(c.name, fdi, flush=True)
json.dump(filas, open(sys.argv[1], 'w'), indent=0)
