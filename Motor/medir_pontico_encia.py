"""EL PÓNTICO SOBRE UN REBORDE REAL, MEDIDO (fase 5, #2 de docs/general-apex.md).

    .venv/bin/python Motor/medir_pontico_encia.py <salida de pontico_encia> <hueco.json>

`Geometria/examples/pontico_encia.rs` deja el póntico 46 de biblioteca sobre el hueco de un escaneo real (flotando 1 mm
o metido 0,5 mm), antes y después de `smart_adapt_pontic_to_gingiva` con tres separaciones. Acá, contra el escaneo, con
la misma distancia con signo de «Oclusión» (`contactos.medir`, que sabe medir contra un escaneo abierto):
  penetración   lo que la base se mete en la encía (tiene que quedar ≤ lo que se pidió comprimir)
  silla         la base del póntico: a más de 1,5 mm de los vecinos y mirando a la encía (normal·eje < −0,2). Lo demás
                es el contorno contra el vecino, que resuelve «Oclusión» y no esta herramienta
  base          la distancia de la base a la encía en la silla (mediana y p10 de los vértices a menos de 1,5 mm):
                tiene que dar la separación pedida
  arriba        cuánto se movió el tercio oclusal (Apex no toca lo que está por encima del 72 % de la altura: 0)
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))


def main(salida: Path, hueco: dict) -> None:
    from puente import base_sobre_encia
    enc = trimesh.load(hueco["encia"], process=False)
    eje, cresta = np.asarray(hueco["eje"], float), np.asarray(hueco["centro"], float)
    out = []
    for h in ("+1.0", "-0.5"):
        antes = trimesh.load(salida / f"real_h{h}_antes.stl", process=False)
        alto = (antes.vertices - cresta) @ eje
        arriba = alto > alto.min() + 0.72 * (alto.max() - alto.min())   # el tercio oclusal: Apex no lo toca
        for s in ("+0.0", "-0.3", "+0.3"):
            m = trimesh.load(salida / f"real_h{h}_s{s}.stl", process=False)
            med, av = base_sobre_encia(m.vertices, m.faces, enc.vertices, enc.faces, eje, cresta, hueco["hueco_mm"], float(s))
            med0, _ = base_sobre_encia(antes.vertices, antes.faces, enc.vertices, enc.faces, eje, cresta, hueco["hueco_mm"], float(s))
            mov = float(np.linalg.norm(m.vertices[arriba] - antes.vertices[arriba], axis=1).max())
            fila = {"altura_mm": float(h), "separacion_mm": float(s), "antes": med0, "despues": med, "avisos": av,
                    "arriba_movido_mm": mov}
            out.append(fila)
            print(f"real altura {h} separación {s}: base adentro {med0['adentro_pct']:.1f} % → {med['adentro_pct']:.1f} % "
                  f"(máx {med0['penetracion_max_mm']:.3f} → {med['penetracion_max_mm']:.3f} mm) · separación mediana "
                  f"{med['separacion_mediana_mm']:+.3f} p10 {med['separacion_p10_mm']:+.3f} · tercio oclusal movido {mov:.4f}")
    (salida / "pontico_encia_real.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()))
