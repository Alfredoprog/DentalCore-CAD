"""EL PÓNTICO AJUSTADO ANTES DE FUSIONAR (fase 5 de docs/general-apex.md).

    .venv/bin/python Motor/ajustar_pontico_banco.py <banco/casos> <salida de puente_banco> 012 013 ...

El póntico de biblioteca que coloca Apex entre los dos pilares no mira el antagonista (en 012 se mete 1,3 mm) y se
solapa con los pilares; y dos unidades que se solapan dejan la fusión con superficies que se tocan a sí mismas
(aristas no-manifold al soldar por posición). Es el mismo problema que la corona sola, y se resuelve con la misma
herramienta medida en la fase 2: `ajustar_contactos.ajustar`, en el marco del póntico (Z = el eje común del puente,
origen en el anillo virtual, que hace de «margen»), con el antagonista y los dos pilares como vecinos (sus retenciones
bloqueadas). Los OBJETIVOS son los del arnés (`medir_banco.OBJETIVOS`). Deja `<pac>_<p>_pontico_ajustado.stl` en
coordenadas del escaneo; después se vuelve a correr `puente_banco` para fusionarlo.
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
from ajustar_contactos import ajustar  # noqa: E402
from exportar_stl import escribir_stl  # noqa: E402
from medir_banco import OBJETIVOS, POLITICA  # noqa: E402


def main() -> int:
    casos, sal = Path(sys.argv[1]), Path(sys.argv[2])
    for pac in sys.argv[3:]:
        r = json.load(open(sal / f"puente_{pac}.json"))
        for clave, p in r.items():
            if "error" in p:
                continue
            a, m, b = clave.split("-")
            z = np.asarray(p["eje_comun"], float)
            anillo = np.asarray(p["anillo"], float)
            c0 = anillo.mean(0)
            x = np.cross(z, [1.0, 0, 0]); x /= np.linalg.norm(x)
            R = np.vstack([x, np.cross(z, x), z])
            loc = lambda q: (np.asarray(q, float) - c0) @ R.T  # noqa: E731
            pon = trimesh.load(sal / f"{pac}_{m}_pontico.stl", process=True)
            ant = trimesh.load(casos / f"{pac}_{a}" / "antagonista.stl", process=True)
            vecinos = {}
            for fdi in (a, b):
                u = trimesh.load(sal / f"{pac}_{fdi}_pilar.stl", process=True)
                vecinos[f"pilar_{fdi}"] = (loc(u.vertices), u.faces, loc(u.vertices).mean(0))
            aj = ajustar(loc(pon.vertices), pon.faces, loc(anillo), OBJETIVOS, antagonista=(loc(ant.vertices), ant.faces),
                         vecinos=vecinos, politica=POLITICA)
            V = aj.vertices @ R + c0
            (sal / f"{pac}_{m}_pontico_ajustado.stl").write_bytes(escribir_stl(V, pon.faces, f"pontico_{pac}_{m}"))
            obs = {k: {"antes": round(o["hueco_min_antes_mm"], 3), "despues": round(o["hueco_min_mm"], 3)}
                   for k, o in aj.medidas["obstaculos"].items()}
            print(pac, clave, "obstáculos (hueco mínimo, mm):", obs, "hallazgos:", [h["codigo"] for h in aj.hallazgos], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
