"""
EL ANCLAJE EXTRACORONAL DE BOLA: una bola en un cuello, pegada a la cara proximal de una corona, que retiene una
prótesis removible (la matriz, en el acrílico, entra a presión sobre la bola en la dirección de inserción).

QUÉ ES Y QUÉ NO. Es la forma GENÉRICA (bola + cuello), con las medidas que declara el técnico y su fuente. No es la
pieza de un fabricante: la geometría de cada sistema (su matriz, su cuello, sus retenciones) es del fabricante y no se
copia sin permiso. Si el técnico usa un sistema comercial, escribe sus medidas y de dónde salen (el catálogo y su
versión), y el programa arma esa bola y la mide.

LA FORMA. Desde `punto` (sobre la cara de la corona) el cuello sale en `direccion` (perpendicular al eje de inserción:
se proyecta), un cilindro de `diametro_cuello_mm`, hasta el centro de la bola, a `largo_cuello_mm` de la cara. La bola,
de `diametro_bola_mm`, retiene porque es más ancha que el cuello: la matriz pasa su ecuador. Se une a la corona con una
booleana exacta (`manifold3d`, Apache-2.0); el cuello arranca medio milímetro adentro para que la unión sea un sólido.

LO QUE SE MIDE (sobre la malla unida, no lo pedido): el diámetro de la bola (vértices de la bola contra su centro), el
del cuello (área de su sección a mitad de camino), la retención (la mitad de la diferencia), la distancia de la bola y
el cuello al reborde (higiene y lugar para la matriz: se declara el mínimo con su fuente) y al antagonista, y si la
corona con el anclaje es estanca.

DÓNDE VA. Un estudio sobre anclajes extracoronales digitales los puso sobre la bisectriz del ángulo entre la cresta del
reborde y el plano sagital (Abd Allah 2024, citando la regla clínica): la dirección la elige el técnico con un clic.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from distancia import mas_cercano
import trimesh

ADENTRO_MM = 0.5          # el cuello arranca adentro de la corona: la unión necesita solape, no un toque
SEGMENTOS = 96            # lados de la bola y del cuello (el polígono inscripto lee el diámetro ~0,1 % de menos)


@dataclass
class CotasAnclaje:
    diametro_bola_mm: float
    diametro_cuello_mm: float
    largo_cuello_mm: float          # de la cara de la corona al centro de la bola
    separacion_reborde_mm: float    # lo mínimo entre la bola (o el cuello) y el reborde
    fuente: str

    def verificar(self) -> None:
        f = (self.fuente or "").strip()
        if not f or "supuest" in f.lower():
            raise ValueError("las medidas del anclaje necesitan su fuente (el catálogo del sistema y su versión, o el "
                             "protocolo del laboratorio): sin ella no se diseña.")
        for k in ("diametro_bola_mm", "diametro_cuello_mm", "largo_cuello_mm"):
            if not getattr(self, k) > 0:
                raise ValueError(f"{k} tiene que ser mayor que cero.")
        if self.separacion_reborde_mm < 0:
            raise ValueError("la separación al reborde no puede ser negativa.")
        if self.diametro_bola_mm <= self.diametro_cuello_mm:
            raise ValueError(f"la bola ({self.diametro_bola_mm} mm) no es más ancha que el cuello "
                             f"({self.diametro_cuello_mm} mm): no hay ecuador que pase la matriz, no retiene.")
        if self.largo_cuello_mm <= self.diametro_bola_mm / 2:
            raise ValueError(f"con un cuello de {self.largo_cuello_mm} mm la bola (radio {self.diametro_bola_mm / 2:g}) "
                             f"queda metida en la corona: el cuello tiene que ser más largo que el radio de la bola.")


def _solido(V, F, que):
    import manifold3d as mf
    try:
        return mf.Manifold(mf.Mesh(vert_properties=np.ascontiguousarray(V, np.float32),
                                   tri_verts=np.ascontiguousarray(F, np.uint32)))
    except mf.ManifoldError as e:
        raise ValueError(f"{que} no es un sólido cerrado y orientado ({e}): no se le puede pegar el anclaje.") from None


def _girar(a: np.ndarray) -> np.ndarray:
    """La rotación que lleva +Z a `a` (unitario)."""
    z = np.array([0.0, 0.0, 1.0])
    v, c = np.cross(z, a), float(z @ a)
    if np.linalg.norm(v) < 1e-12:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def disenar(Vc, Fc, punto, direccion, eje, cotas: CotasAnclaje, reborde=None, antagonista=None) -> dict:
    """La corona (`Vc`, `Fc`, cerrada) con el anclaje de bola pegado en `punto`, hacia `direccion`. `eje`: la dirección
    de inserción de la removible (hacia oclusal). `reborde` y `antagonista`: mallas (V, F) opcionales para medir."""
    import manifold3d as mf

    cotas.verificar()
    Vc, Fc = np.asarray(Vc, float), np.asarray(Fc, np.int64)
    e = np.asarray(eje, float)
    e = e / np.linalg.norm(e)
    d = np.asarray(direccion, float)
    d = d - (d @ e) * e
    if np.linalg.norm(d) < 1e-6:
        raise ValueError("la dirección del anclaje es paralela al eje de inserción: tiene que salir de costado.")
    d = d / np.linalg.norm(d)
    corona = trimesh.Trimesh(Vc, Fc, process=False)
    p = np.asarray(punto, float)
    q, dq, _ = mas_cercano(corona, p[None])
    if dq[0] > 0.5:
        raise ValueError(f"el punto está a {dq[0]:.2f} mm de la corona: se marca sobre su cara.")
    p = q[0]
    R, r, L = cotas.diametro_bola_mm / 2, cotas.diametro_cuello_mm / 2, cotas.largo_cuello_mm
    c = p + d * L
    A = _solido(Vc, Fc, "la corona")
    # el cuello: cilindro a lo largo de d, desde ADENTRO_MM dentro de la corona hasta el centro de la bola
    largo = L + ADENTRO_MM
    G = _girar(d)
    T = np.c_[G, p - d * ADENTRO_MM]
    cuello = mf.Manifold.cylinder(largo, r, r, SEGMENTOS).transform(T.tolist())
    bola = mf.Manifold.sphere(R, SEGMENTOS).translate(c.tolist())
    pieza = bola + cuello
    u = (A + pieza).to_mesh()
    V = np.asarray(u.vert_properties, float)[:, :3]
    F = np.asarray(u.tri_verts, np.int64).reshape(-1, 3)
    m = trimesh.Trimesh(V, F, process=False)
    avisos = []
    # ── medir ──
    # la bola: los vértices a menos de R + 0,05 del centro y del lado de afuera del cuello (más allá del centro o fuera
    # del radio del cuello)
    w = V - c
    dist = np.linalg.norm(w, axis=1)
    radial_cuello = np.linalg.norm(w - np.outer(w @ d, d), axis=1)
    en_bola = (dist < R + 0.05) & ((w @ d > -0.05) | (radial_cuello > r + 0.05))
    bola_d = 2 * float(np.median(dist[en_bola])) if en_bola.any() else None
    bola_max = 2 * float(dist[en_bola].max()) if en_bola.any() else None
    # el cuello: su sección a mitad de camino entre la cara y la bola
    medio = p + d * ((L - R) / 2)
    sec = m.section(plane_origin=medio, plane_normal=d)
    cuello_d = None
    if sec is not None:
        # la sección del cuello es el lazo que rodea su eje (área por la fórmula del zapatero, en el plano de corte)
        b1 = np.cross(d, e)
        b2 = np.cross(d, b1)
        for lazo in sec.discrete:
            xy = np.c_[(lazo - medio) @ b1, (lazo - medio) @ b2]
            if np.linalg.norm(xy.mean(0)) < r / 2:
                area = 0.5 * abs(np.dot(xy[:, 0], np.roll(xy[:, 1], -1)) - np.dot(xy[:, 1], np.roll(xy[:, 0], -1)))
                cuello_d = float(2 * np.sqrt(area / np.pi))
    retencion = (bola_d - cuello_d) / 2 if (bola_d and cuello_d) else None
    medido = {"centro_bola": c.tolist(), "diametro_bola_mm": bola_d, "diametro_bola_max_mm": bola_max,
              "diametro_cuello_mm": cuello_d, "retencion_mm": retencion, "estanca": bool(m.is_watertight),
              "volumen_mm3": float(m.volume) if m.is_watertight else None, "eje": e.tolist(), "direccion": d.tolist()}
    # la pieza sola (bola + cuello afuera de la corona) para medir contra el reborde y el antagonista
    pm = pieza.to_mesh()
    Vp = np.asarray(pm.vert_properties, float)[:, :3]
    afuera = ((Vp - p) @ d) > 0.05
    Vp = Vp[afuera]
    if reborde is not None:
        rb = trimesh.Trimesh(*[np.asarray(x) for x in reborde], process=False)
        cp, dr, tr = mas_cercano(rb, Vp)
        lado = ((Vp - cp) * rb.face_normals[tr]).sum(1)
        adentro = int((lado < 0).sum())
        # metida: cuánto se mete (lo más hondo, en negativo); afuera: lo más cerca
        sep = -float(dr[lado < 0].max()) if adentro else float(dr.min())
        medido["separacion_reborde_mm"] = sep
        if adentro:
            avisos.append(f"la bola o el cuello se meten en el reborde ({adentro} puntos): subir el anclaje o acortarlo.")
        elif sep < cotas.separacion_reborde_mm - 0.01:
            avisos.append(f"la bola queda a {sep:.2f} mm del reborde, menos que los {cotas.separacion_reborde_mm:g} declarados "
                          f"(higiene y lugar para la matriz): subirla o acortar el cuello.")
    if antagonista is not None:
        an = trimesh.Trimesh(*[np.asarray(x) for x in antagonista], process=False)
        cp, da, ta = mas_cercano(an, Vp)
        lado = ((Vp - cp) * an.face_normals[ta]).sum(1)
        choca = int((lado < 0).sum())
        medido["al_antagonista_mm"] = -float(da[lado < 0].max()) if choca else float(da.min())
        if choca:
            avisos.append(f"la bola choca con el antagonista ({choca} puntos): bajarla o moverla.")
    if not m.is_watertight:
        avisos.append("la corona con el anclaje no quedó estanca: revisar la corona.")
    if bola_d is not None and abs(bola_d - cotas.diametro_bola_mm) > 0.02:
        avisos.append(f"la bola medida ({bola_d:.3f} mm) no es la declarada ({cotas.diametro_bola_mm:g}): la corona la tapa "
                      f"en parte; alargar el cuello.")
    return {"aprueba": not avisos, "avisos": avisos, "vertices": V, "caras": F, "medido": medido,
            "cotas": {"diametro_bola_mm": cotas.diametro_bola_mm, "diametro_cuello_mm": cotas.diametro_cuello_mm,
                      "largo_cuello_mm": cotas.largo_cuello_mm, "separacion_reborde_mm": cotas.separacion_reborde_mm,
                      "fuente": cotas.fuente}}
