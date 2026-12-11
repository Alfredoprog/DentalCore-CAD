"""NUESTRA COLOCACIÓN, EXPORTADA PARA LA CÁSCARA DE APEX (fase 2 de docs/general-apex.md, la corona híbrida).

    .venv/bin/python Motor/exportar_colocacion_banco.py <banco/casos> <salida de corona_banco> <caso,caso,...>

Por caso, en el marco de la pieza, lo mismo que hace el arnés en su etapa de colocación (`medir_banco.medir_caso`):
el marco por pieza para el vestibular, los contactos de los vecinos y `colocar_por_eje` con nuestra biblioteca y el
antagonista. Deja `<salida>/<caso>/colocada_nuestra.stl`: la pieza posicionada que recibe
`generate_crown_from_positioned_tooth` de Apex en la variante «hibrida» de `corona_banco.rs`.

Con `AJUSTADA=1` deja además `ajustada_nuestra.stl`: la misma adaptada (`adaptar_franja_cervical`) y ajustada a
contacto justo con el antagonista y los vecinos (`ajustar_contactos.ajustar`, los OBJETIVOS del arnés), que es lo que
recibe la cáscara en el flujo del diseño desde la fase 3 (lo usa `Geometria/examples/espesor_banco.rs`).
"""
import os
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
from caso import marco_pieza  # noqa: E402
from colocar_corona import CONTACTO_JUSTO, colocar_por_eje, contactos_vecinos  # noqa: E402
from medir_banco import OBJETIVOS, POLITICA, a_marco, malla_en_marco, vecinos_banco  # noqa: E402


def main() -> int:
    casos, sal = Path(sys.argv[1]), Path(sys.argv[2])
    for caso in sys.argv[3].split(','):
        d = casos / caso
        v = json.load(open(d / 'verdad.json'))
        fdi = int(v['origen']['fdi'])
        M = np.array(v['marco_mundo_a_pieza'])
        margen = a_marco(M, np.array(v['margen_mm']))
        arcada = malla_en_marco(d / 'arcada_preparada.stl', M)
        ant = malla_en_marco(d / 'antagonista.stl', M)
        try:
            aw, antw = trimesh.load(d / 'arcada_preparada.stl'), trimesh.load(d / 'antagonista.stl')
            mk = marco_pieza(fdi, np.array(v['margen_mm']), aw.vertices, aw.faces, antw.vertices)
            vest = M[:3, :3] @ mk['ejes']['vestibular']
        except Exception:  # noqa: BLE001 — como el arnés: sin marco, del centro de la arcada hacia la pieza
            vest = -arcada.vertices.mean(0); vest[2] = 0
        try:
            con = contactos_vecinos(arcada.vertices, arcada.faces, margen, fdi, np.array([0, 0, 1.0]), vest)
            col = colocar_por_eje(fdi, margen, np.array([0, 0, 1.0]), con['ejes']['vestibular'], CONTACTO_JUSTO,
                                  contactos=con, antagonista=ant.vertices)
        except Exception as e:  # noqa: BLE001
            print(f'{caso}: no se pudo colocar ({str(e)[:120]})', flush=True)
            continue
        (sal / caso).mkdir(parents=True, exist_ok=True)
        trimesh.Trimesh(col.vertices, col.caras, process=False).export(sal / caso / 'colocada_nuestra.stl')
        print(f'{caso}: colocada', flush=True)
        if os.environ.get('AJUSTADA'):
            from adaptar_corona import adaptar_franja_cervical
            from ajustar_contactos import ajustar
            try:
                ad = adaptar_franja_cervical(col.vertices, col.caras, margen)
                prep, ideal = malla_en_marco(d / 'preparacion.stl', M), malla_en_marco(d / 'corona_ideal.stl', M)
                vec = vecinos_banco(arcada, prep, ideal, margen, np.asarray(con['ejes']['mesial'], float))
                aj = ajustar(ad.vertices, ad.caras, margen, OBJETIVOS, antagonista=(ant.vertices, ant.faces),
                             vecinos={k: (arcada.vertices, f, h) for k, (f, h) in vec.items()}, politica=POLITICA)
                trimesh.Trimesh(aj.vertices, aj.caras, process=False).export(sal / caso / 'ajustada_nuestra.stl')
                print(f'{caso}: ajustada', flush=True)
            except Exception as e:  # noqa: BLE001
                print(f'{caso}: no se pudo ajustar ({str(e)[:120]})', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
