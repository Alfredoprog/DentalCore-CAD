"""Pruebas de las comprobaciones de la auditoría CAM de Apex en Motor/validar_malla.py — python3 pruebas/validar_malla.py

Orientación invertida y aristas plegadas, sobre mallas con la respuesta sabida de antemano, cada una con su contraprueba.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from validar_malla import orientacion_y_pliegues, validar  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


esf = trimesh.creation.icosphere(subdivisions=3, radius=5)
V, F = esf.vertices, esf.faces.copy()
inf = validar(V, F, medir_espesor=False)
ok(inf.aristas_invertidas == 0 and inf.aristas_plegadas == 0 and inf.imprimible, "esfera sana: 0 invertidas, 0 plegadas, imprimible")

F2 = F.copy()
F2[10] = F2[10][[0, 2, 1]]
inf = validar(V, F2, medir_espesor=False)
ok(inf.aristas_invertidas == 3 and not inf.imprimible and any("orientadas al revés" in p for p in inf.problemas),
   "una cara dada vuelta: sus 3 aristas invertidas y NO imprimible", str(inf.problemas))
ok(inf.volumen_mm3 > 0, "aunque el volumen con signo siga positivo (por eso hacía falta esta comprobación)", f"{inf.volumen_mm3:.0f} mm³")

Vp = np.array([[0, 0, 0], [1, 0, 0], [0.5, 1, 0], [0.5, 1, 0.01]], float)
ok(orientacion_y_pliegues(Vp, np.array([[0, 1, 2], [1, 0, 3]])) == (0, 1), "dos caras casi enfrentadas: 1 plegada")
Vq = np.array([[0, 0, 0], [1, 0, 0], [0.5, 1, 0], [0.5, -1, 0]], float)
ok(orientacion_y_pliegues(Vq, np.array([[0, 1, 2], [1, 0, 3]])) == (0, 0), "contraprueba: coplanares, 0 plegadas")
# un bisel de 45° NO es un pliegue (Apex: no marcar biseles marginales limpios de 25°–45°)
Vb = np.array([[0, 0, 0], [1, 0, 0], [0.5, 1, 0], [0.5, -0.7, 0.7]], float)
ok(orientacion_y_pliegues(Vb, np.array([[0, 1, 2], [1, 0, 3]]))[1] == 0, "un bisel de 45°: no es pliegue")

print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
