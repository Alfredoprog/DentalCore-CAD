"""LA PREFORMA: ¿el pilar personalizado sale del bloque prefabricado del fabricante?

Una preforma es un bloque de titanio con la conexión del implante ya mecanizada de fábrica: el pilar a medida se fresa
de ella sin tocar la conexión. El pilar diseñado tiene que caber adentro del bloque, con lo que la fresa necesita para
pasar (el margen de fresado: lo declara el fabricante de la fresadora o de la preforma, con su fuente).

QUÉ ENTRA. El pilar en coordenadas del escaneo, el implante (el centro de la plataforma y su eje hacia la boca) y el STL
de la preforma tal como lo entrega el fabricante: con la conexión sobre el eje z y la plataforma en z = 0 (así vienen
las bibliotecas de los CAD de laboratorio). La preforma suele no ser de revolución (tiene una cara plana o un
indicador): el pilar se gira alrededor del eje del implante —la conexión es indexada, pero la preforma se puede poner en
cualquiera de sus posiciones y el giro fino lo da la pieza que se diseña— y se busca el giro en que más le sobra.

LA MEDIDA. La distancia con signo de cada vértice del pilar a la superficie de la preforma (positiva adentro): lo que
le sobra al pilar en el peor punto. Primero cada `PASO_GRUESO` grados con una muestra de `MUESTRA` vértices, después
cada `PASO_FINO` alrededor del mejor, y el resultado final con todos los vértices. Aprueba si en el mejor giro lo que
sobra es al menos el margen; si no, dice cuánto sobresale y dónde (la altura sobre la plataforma).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

PASO_GRUESO = 5.0
PASO_FINO = 0.5
MUESTRA = 1500


@dataclass
class CotasPreforma:
    margen_mm: float
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip()
        if not f or "supuest" in f.lower():
            raise ValueError("Falta la fuente del margen de fresado (lo que la fresa necesita entre el pilar y la "
                             "superficie del bloque). Sin fuente no se verifica.")
        if not np.isfinite(self.margen_mm) or not 0.0 <= self.margen_mm <= 2.0:
            raise ValueError(f"margen de fresado de {self.margen_mm} mm: fuera de rango (0 a 2).")


def _marco(eje):
    z = np.asarray(eje, float)
    z = z / np.linalg.norm(z)
    a = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = np.cross(a, z)
    x /= np.linalg.norm(x)
    return np.vstack([x, np.cross(z, x), z])          # filas: x, y, z del implante


def _giro(g):
    c, s = np.cos(np.radians(g)), np.sin(np.radians(g))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def verificar(pilar_V, plataforma, eje, preforma_V, preforma_F, cotas: CotasPreforma) -> dict:
    import trimesh

    cotas.verificar()
    pre = trimesh.Trimesh(np.asarray(preforma_V, float), np.asarray(preforma_F, np.int64), process=True)
    if not pre.is_watertight:
        raise ValueError("el STL de la preforma no es cerrado: así no se sabe qué queda adentro del bloque.")
    if pre.volume < 0:
        pre.invert()
    R = _marco(eje)
    P = (np.asarray(pilar_V, float) - np.asarray(plataforma, float)) @ R.T     # en el marco del implante
    if not len(P):
        raise ValueError("el pilar no tiene vértices.")
    rng = np.random.default_rng(0)
    muestra = P[rng.choice(len(P), min(MUESTRA, len(P)), replace=False)]
    # que la muestra tenga los puntos más alejados del eje en cada sector y los más altos: son los que deciden
    ang = np.degrees(np.arctan2(P[:, 1], P[:, 0]))
    sector = np.floor((ang + 180) / 10).astype(int)
    radio = np.hypot(P[:, 0], P[:, 1])
    extremos = [P[sector == k][np.argmax(radio[sector == k])] for k in np.unique(sector)] + [P[np.argmax(P[:, 2])]]
    muestra = np.vstack([muestra, extremos])

    def sobra(Q, g):
        return float(trimesh.proximity.signed_distance(pre, Q @ _giro(g).T).min())

    gruesos = np.arange(0.0, 360.0, PASO_GRUESO)
    s_g = [sobra(muestra, g) for g in gruesos]
    g0 = float(gruesos[int(np.argmax(s_g))])
    finos = g0 + np.arange(-PASO_GRUESO, PASO_GRUESO + 1e-9, PASO_FINO)
    s_f = [sobra(muestra, g) for g in finos]
    mejor = float(finos[int(np.argmax(s_f))]) % 360.0
    d = trimesh.proximity.signed_distance(pre, P @ _giro(mejor).T)
    peor = int(np.argmin(d))
    minimo = float(d[peor])
    avisos = []
    if minimo < 0:
        avisos.append(f"el pilar no entra en la preforma en ningún giro: en el mejor ({mejor:.1f}°) sobresale "
                      f"{-minimo:.2f} mm a {P[peor, 2]:.1f} mm sobre la plataforma. Achicar el pilar ahí o usar una "
                      f"preforma más grande.")
    elif minimo < cotas.margen_mm:
        avisos.append(f"en el mejor giro ({mejor:.1f}°) al pilar le sobran {minimo:.2f} mm de bloque a {P[peor, 2]:.1f} mm "
                      f"sobre la plataforma: menos que el margen de fresado ({cotas.margen_mm} mm). La fresa no pasa.")
    return {"aprueba": minimo >= cotas.margen_mm, "avisos": avisos, "giro_grados": round(mejor, 1),
            "sobra_min_mm": round(minimo, 3), "peor_altura_mm": round(float(P[peor, 2]), 2),
            "sobra_por_giro": [[float(g), round(x, 3)] for g, x in zip(gruesos, s_g)],
            "alto_preforma_mm": round(float(pre.bounds[1, 2]), 2), "alto_pilar_mm": round(float(P[:, 2].max()), 2),
            "cotas": cotas}
