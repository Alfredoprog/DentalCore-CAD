"""Pruebas de `puente_virtual`: la separación mínima entre márgenes de pilares contiguos (formas de valor conocido)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from puente_virtual import margenes_contiguos, separacion_minima  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


# el piso por par: media − 3 DE de la tabla (26-27: 1,97 − 3·0,39 = 0,80); sin par en la tabla, o en la mandíbula, None
ok(separacion_minima(26, 27) == 0.8 and separacion_minima(16, 15) == round(2.21 - 3 * 0.426, 3),
   'piso por par: 26-27 0,80 mm, 15-16 0,932 mm', f'{separacion_minima(26, 27)} / {separacion_minima(16, 15)}')
ok(separacion_minima(36, 37) is None and separacion_minima(13, 14) is None and separacion_minima(11, 21) is None,
   'contraprueba: mandíbula, canino-premolar y pares entre hemiarcadas no tienen piso')

# dos círculos de radio 4 con centros a 8,5 mm: márgenes a 0,5 mm; el póntico entre 24 y 26 no cuenta (no contiguos)
t = np.linspace(0, 2 * np.pi, 360, endpoint=False)
circ = lambda cx: np.stack([cx + 4 * np.cos(t), 4 * np.sin(t), 0 * t], 1)  # noqa: E731
mg = {24: circ(-20.0), 26: circ(0.0), 27: circ(8.5)}
r = margenes_contiguos([24, 26, 27], [24, 25, 26, 27], mg)
ok(len(r) == 1 and r[0]['par'] == [26, 27] and abs(r[0]['distancia_mm'] - 0.5) < 1e-3 and r[0]['minimo_mm'] == 0.8,
   'márgenes contiguos: sólo 26-27, a 0,50 mm contra un piso de 0,80', str(r))

print(f"\n{'TODO OK' if not fallos else f'{fallos} FALLA(S)'}")
sys.exit(1 if fallos else 0)
