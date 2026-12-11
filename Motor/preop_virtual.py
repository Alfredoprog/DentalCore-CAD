"""PRE-OP VIRTUAL: a cada caso del banco de carillas le agrega su escaneo de ANTES de tallar, movido de lugar.

    .venv/bin/python Motor/preop_virtual.py <figshare/casos> <banco>/carillas [--caso 001_11]

El banco de carillas (`carilla_virtual.py`) talla una arcada natural de figshare moviendo vértices, así que la arcada
original ES el Pre-Op de esa preparación. Pero tal cual comparte vértices y sistema de coordenadas con la tallada, y un
registro probado así no prueba nada: dos escaneos de citas distintas no comparten ni una cosa ni la otra. Por eso el
Pre-Op se deja como llegaría de otra cita:

  · MOVIDO por una transformación rígida conocida (giro de 5 a 30° sobre un eje cualquiera, corrimiento de 2 a 10 mm,
    sorteados con una semilla por caso): la verdad que el registro tiene que recuperar;
  · REMALLADO (`fast_simplification` al 70 % de las caras): otros vértices, otra triangulación, y la superficie corrida
    unos µm, como entre dos pasadas del escáner;
  · con RUIDO gaussiano de σ = 10 µm en cada vértice. Del orden de la precisión (repetibilidad) de los escáneres
    intraorales en arcada completa; no es una cota clínica, es para que el registro no case vértices exactos.

Deja `preop.stl` y `preop.json` (`T_preop_a_tallada`: la matriz 4 × 4 que lleva el Pre-Op de vuelta al marco de la
arcada tallada, y los parámetros). No toca ningún otro archivo del caso.
"""
from __future__ import annotations

import argparse
import json
import zlib
from pathlib import Path

import numpy as np
import trimesh

REMALLADO = 0.3      # fracción de caras que saca fast_simplification
RUIDO_MM = 0.010


def _giro(eje: np.ndarray, ang: float) -> np.ndarray:
    k = eje / np.linalg.norm(eje)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


def preop_de(arcada: trimesh.Trimesh, semilla: int) -> tuple[trimesh.Trimesh, np.ndarray, dict]:
    """El Pre-Op movido, remallado y con ruido; y la matriz que lo devuelve al marco original."""
    import fast_simplification

    rng = np.random.default_rng(semilla)
    ang = np.radians(rng.uniform(5, 30))
    R = _giro(rng.normal(size=3), ang)
    d = rng.normal(size=3)
    t = d / np.linalg.norm(d) * rng.uniform(2, 10)
    c = arcada.vertices.mean(0)
    V, F = fast_simplification.simplify(np.asarray(arcada.vertices, np.float32), np.asarray(arcada.faces, np.int32),
                                        target_reduction=REMALLADO)
    V = np.asarray(V, float) + rng.normal(scale=RUIDO_MM, size=V.shape)
    V = (V - c) @ R.T + c + t                       # p' = R (p − c) + c + t
    M = np.eye(4)                                   # la inversa: p = Rᵀ (p' − c − t) + c
    M[:3, :3] = R.T
    M[:3, 3] = c - R.T @ (c + t)
    par = {'giro_grados': float(np.degrees(ang)), 'corrimiento_mm': float(np.linalg.norm(t)),
           'remallado': f'fast_simplification, target_reduction={REMALLADO}', 'ruido_sigma_mm': RUIDO_MM,
           'semilla': semilla}
    return trimesh.Trimesh(V, np.asarray(F), process=False), M, par


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('casos'); ap.add_argument('banco'); ap.add_argument('--caso')
    a = ap.parse_args()
    dirs = [Path(a.banco) / a.caso] if a.caso else sorted(p for p in Path(a.banco).iterdir() if (p / 'verdad.json').exists())
    for d in dirs:
        caso = json.loads((d / 'verdad.json').read_text())['origen']['caso']
        arcada = trimesh.load(Path(a.casos) / caso / f'{caso}_ios' / f'{caso}_UpperJawScan.stl', process=True)
        m, M, par = preop_de(arcada, zlib.crc32(d.name.encode()))
        m.export(d / 'preop.stl')
        (d / 'preop.json').write_text(json.dumps({'T_preop_a_tallada': np.round(M, 9).tolist(), **par}, indent=1))
        print(d.name, f"{par['giro_grados']:.1f}°", f"{par['corrimiento_mm']:.1f} mm", len(m.faces), 'caras')
