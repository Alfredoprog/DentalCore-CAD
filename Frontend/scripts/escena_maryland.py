"""La escena del video del puente adhesivo (`encerado-maryland`): el escaneo 529 de ProsthoObjects3D (CC BY 4.0, falta el
22 y en su lugar hay un scanbody) SIN el scanbody, con el agujero de su emergencia tapado por un parche liso.

    python escena_maryland.py <529.stl> <carpeta de salida> <x y z de un punto sobre el costado del scanbody>

1. El costado del scanbody: la región lisa (ángulo diedro < 25°) que crece desde la semilla; el eje, el autovector de
   menor varianza de sus normales; el radio, la mediana de las distancias al eje.
2. Se sacan las caras a menos de radio + 0,6 del eje y por encima de la base (la punta del cilindro rodeada de encía).
3. El lazo que queda se tapa por orejas (`reparar_malla._orejas`; la malla del banco es cerrada, así que el lazo del
   scanbody es el más largo y `cerrar_agujeros` no lo toca), se subdivide a 0,25 mm y se relaja con el borde fijo y un
   empuje mínimo hacia la tapa (una membrana apenas abombada, no una tapa plana).
"""
import os
import sys

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from trimesh.remesh import subdivide_to_size

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Motor"))
from editar_malla import _lazos_de_borde  # noqa: E402
from reparar_malla import _orejas  # noqa: E402

ENTRADA, SALIDA = sys.argv[1], sys.argv[2]
semilla = np.array([float(x) for x in sys.argv[3:6]])
EMPUJE = 0.002

m = trimesh.load(ENTRADA, process=True)
V, F, cen = m.vertices, m.faces, m.triangles_center
cerca = np.linalg.norm(cen - semilla, axis=1) < 9
e = m.face_adjacency[(m.face_adjacency_angles < np.radians(25)) & cerca[m.face_adjacency[:, 0]] & cerca[m.face_adjacency[:, 1]]]
_, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(F), len(F))), directed=False)
f0 = int(np.argmin(np.where(cerca, np.linalg.norm(cen - semilla, axis=1), np.inf)))
lado = np.nonzero(lab == lab[f0])[0]
N = m.face_normals[lado]
eje = np.linalg.eigh(N.T @ N)[1][:, 0]
c0 = cen[lado].mean(0)
d = cen[lado] - c0
R = float(np.median(np.linalg.norm(d - np.outer(d @ eje, eje), axis=1)))
smin, smax = float((d @ eje).min()), float((d @ eje).max())

d = V - c0
s = d @ eje
rad = np.linalg.norm(d - np.outer(s, eje), axis=1)
anillo = (rad > R + 1) & (rad < R + 3) & (s > smin - 3) & (s < smax + 3)
lado_base = np.sign(np.median(s[anillo]) - (smin + smax) / 2)
base, arriba = (smin, eje) if lado_base < 0 else (smax, -eje)
quitar = ((rad <= R + 0.6) & ((s - base) * (-lado_base) >= -0.25))[F].all(1)
Fk = F[~quitar]
lazos = sorted(_lazos_de_borde(Fk, len(V)), key=len, reverse=True)
F2 = np.vstack([Fk] + [np.asarray(_orejas(V, Fk, lz), np.int64) for lz in lazos])
Fp, Fr = F2[len(Fk):], F2[:len(Fk)]
Vs, Fs = subdivide_to_size(V, Fp, max_edge=0.25)
todo = trimesh.Trimesh(Vs, np.vstack([Fr, Fs]), process=False)
idx = np.arange(len(V), len(Vs))
idx = idx[np.isin(idx, todo.faces)]
lz = trimesh.Trimesh(V, Fp, process=False)
be = lz.edges[trimesh.grouping.group_rows(lz.edges_sorted, require_count=1)]
dm = np.full(len(idx), np.inf)
for a, b in zip(V[be[:, 0]], V[be[:, 1]]):
    ab = b - a
    t = np.clip(((Vs[idx] - a) @ ab) / (ab @ ab), 0, 1)
    dm = np.minimum(dm, np.linalg.norm(Vs[idx] - a - t[:, None] * ab, axis=1))
idx = idx[dm > 1e-6]
vec = todo.vertex_neighbors
W = todo.vertices.copy()
for _ in range(1200):
    W[idx] = np.array([W[vec[i]].mean(0) for i in idx]) + EMPUJE * arriba
fin = trimesh.Trimesh(W, todo.faces, process=True)
trimesh.repair.fix_winding(fin)
trimesh.repair.fix_inversion(fin)
os.makedirs(SALIDA, exist_ok=True)
fin.export(os.path.join(SALIDA, "529_sin_scanbody.stl"))
print(f"scanbody: radio {R:.2f}, {int(quitar.sum())} caras sacadas, lazos tapados {[len(x) for x in lazos]}, "
      f"bobinado {fin.is_winding_consistent}")
