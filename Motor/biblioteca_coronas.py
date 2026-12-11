"""Biblioteca de coronas anatómicas indexada por FDI.

QUÉ RESUELVE

Hasta ahora la corona se DEDUCÍA de los vecinos: un plano oclusal aproximado, con sesgo
conocido (lo medimos: 1,3 mm hacia vestibular por usar la cuerda en vez del arco). Servía
para juzgar por dónde sale el tornillo, pero no es un diente.

Una biblioteca de coronas reales —una malla anatómica por pieza— convierte esa aproximación en
la corona de verdad: se coloca la del FDI que se está planificando, en la posición deducida, y
el profesional la refina. Es el enfoque prostético (la corona define el eje del implante), el
estándar de la planificación protésica (los planificadores lo hacen igual); la diferencia es que acá se
AUTO-COLOCA en vez de pedir que se ubique a mano.

DE DÓNDE SALEN

De diseños de laboratorio reales (`datasets/dientes/*/Design/*.obj`), arcada superior. Vienen
centradas en el origen, en milímetros, y en el MARCO DE LA PIEZA: **+X mesial, +Z oclusal**
en todas. El vestibular no es un eje fijo: es +Y en el cuadrante 1 y −Y en el 2, que es lo que
da la regla del cuadrante (`colocar_corona.mesial_en_y`). Son sólidos cerrados.

El marco no se supuso: al lado de cada `.obj` está el `.stl` del mismo diseño EN LA ARCADA (los
mismos vértices, en el mismo orden), así que la rotación de uno a otro sale exacta, y la arcada
dice dónde está mesial (hacia el vecino de la línea media) y vestibular (hacia afuera). Medido
(26/10, `medir_en_arcada`): +X queda a ≤ 7,5° de la dirección mesial de la arcada en las 14.
Antes se leía «+X vestibular» y la colocación giraba todas las coronas 90°: no se notaba
porque el ancho del banco se mide con ejes principales, que no ven el giro.

LA ARCADA INFERIOR (31-48), DE LXT

De la biblioteca LXT (`datasets/dientes/lxt/Lxt_VietNam_V6`; cedida por un colega de Alfredo, de uso libre —dicho,
sin documento—, 10/12/2026). Viene en el mismo marco (+X mesial, +Z oclusal, vestibular por el cuadrante) y con la
pose de cada pieza en su arcada (`arcada.json`), de donde salen el giro y los contactos igual que en la superior. Los
nueve juegos traen las mismas formas; el V6 es el que trae cerrados incisivos, caninos y premolares. +Z oclusal se
comprobó con el borde abierto del cuello, que cae del lado −Z en las 16 (la medición vieja del marco por puntaje no
alcanzaba a decidirlo). Los molares vienen abiertos en el cuello: se tapan por orejas siguiendo el borde en el sentido
de las caras (en el 36 y el 46 el borde se toca a sí mismo en un vértice: un «ocho», dos lazos). Si al simplificar
quedan aristas de cuatro caras se prueba con más caras y, si no alcanza, va la malla entera (siete de las
16, hasta 98 KB: `triangulos` en el manifiesto). El error se mide exacto, punto contra superficie (`error_exacto`).

LO QUE FALTA, Y SE DICE

Los terceros molares superiores (18, 28): la superior es de otro origen y no se mezcla.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exportar_draco import codificar  # noqa: E402

#: Caras a las que se simplifica cada corona. En el visor una corona ocupa pocos píxeles; con
#: 4.000 caras la silueta es indistinguible del original y el .drc pesa unos pocos KB.
CARAS_OBJETIVO = 4000


def cargar_normalizada(ruta: str) -> trimesh.Trimesh:
    """Carga una corona, la centra y la deja como sólido limpio.

    NO se reorienta: las mallas ya vienen en el marco consistente de la arcada (Z
    oclusal-cervical). Reorientar por PCA rompería eso —en un molar el eje principal es el
    mesiodistal, no el vertical—.
    """
    m = trimesh.load(ruta, process=True)
    if isinstance(m, trimesh.Scene):
        m = trimesh.util.concatenate([g for g in m.geometry.values()])
    m.vertices = m.vertices - m.vertices.mean(0)
    return m


def simplificar(m: trimesh.Trimesh, caras: int = CARAS_OBJETIVO) -> trimesh.Trimesh:
    if len(m.faces) <= caras:
        return m
    try:
        return m.simplify_quadric_decimation(face_count=caras)
    except Exception:                                   # noqa: BLE001
        return m


#: El marco de las coronas, tal como lo lee `colocar_corona.ejes_biblioteca`. Sin esta clave en
#: el manifiesto la colocación se niega: una corona sin marco declarado se pone girada.
MARCO = {"mesial": [1.0, 0.0, 0.0], "oclusal": [0.0, 0.0, 1.0],
         "vestibular": "el que da el cuadrante: +Y en 1 y 3, −Y en 2 y 4 (Z × X apunta a mesial en 2 y 4)"}


def medir_en_arcada(origen_casos: str, caso: str = "superior1") -> dict:
    """Lo que la ARCADA de origen dice de cada corona: cuánto se aparta su +X de la dirección mesial, y dónde están
    sus contactos con los vecinos, en el marco de la corona (el de los `.drc`: el `.obj` centrado).

    Cada `.obj` (en el marco de la pieza) tiene al lado su `.stl` en la arcada, con los mismos vértices en el mismo
    orden: la transformación entre los dos sale por Kabsch sin ICP. Incluye una ESCALA: el `.obj` está ×1,042 del
    `.stl` en 12 de las 14 (×0,948 la 12, ×0,896 la 22); sin ella el residuo era de 0,19 mm y con ella es ~0.
    En la arcada, mesial es hacia el vecino que está del lado de la línea media. El contacto es el centro de la zona
    de la corona a menos de 0,1 mm del vecino, llevado a su superficie (en el diseño de origen los vecinos se
    tocan: 3–19 µm). La 17 y la 27
    no tienen vecino distal: ese contacto queda None.
    """
    from scipy.spatial import cKDTree

    base = os.path.join(origen_casos, caso, "Design")
    tr, pos, stl = {}, {}, {}
    for archivo in sorted(os.listdir(base)):
        fdi = os.path.splitext(archivo)[0]
        if not (archivo.lower().endswith(".obj") and fdi.isdigit()):
            continue
        a = trimesh.load(os.path.join(base, f"{fdi}.stl"), process=False)
        b = trimesh.load(os.path.join(base, archivo), process=False)
        if isinstance(b, trimesh.Scene):
            b = trimesh.util.concatenate(list(b.geometry.values()))
        A, B = a.vertices[a.faces].reshape(-1, 3), b.vertices[b.faces].reshape(-1, 3)
        if A.shape != B.shape:
            raise ValueError(f"{fdi}: el .stl y el .obj no son el mismo diseño ({len(A)} contra {len(B)}).")
        a0, b0 = A - A.mean(0), B - B.mean(0)
        u, _, vt = np.linalg.svd(a0.T @ b0)
        d = np.diag([1, 1, np.sign(np.linalg.det(vt.T @ u.T))])
        R = vt.T @ d @ u.T
        k = float(np.sqrt((b0 ** 2).sum() / (a0 ** 2).sum()))
        # el .drc es el .obj menos la media de sus vértices fusionados (`cargar_normalizada`)
        t = B.mean(0) - cargar_normalizada(os.path.join(base, archivo)).vertices.mean(0)
        f = int(fdi)
        tr[f] = (lambda P, R=R, k=k, a=A.mean(0), t=t: k * (np.asarray(P) - a) @ R.T + t)
        pos[f], stl[f] = A.mean(0), trimesh.load(os.path.join(base, f"{fdi}.stl"))
    orden = sorted((f for f in pos if f // 10 == 1), reverse=True) + sorted(f for f in pos if f // 10 == 2)
    out = {}
    for i, f in enumerate(orden):
        j = i + 1 if f // 10 == 1 else i - 1
        k = i - 1 if f // 10 == 1 else i + 1
        vecino = {"mesial": orden[j], "distal": orden[k] if 0 <= k < len(orden) else None}
        hacia = pos[vecino["mesial"]] - (pos[vecino["distal"]] if vecino["distal"] else pos[f])
        m = tr[f](pos[f] + hacia) - tr[f](pos[f])
        contactos = {}
        for lado, v in vecino.items():
            if v is None:
                contactos[lado] = None
                continue
            dist = cKDTree(stl[v].vertices).query(stl[f].vertices)[0]
            zona = stl[f].vertices[dist <= max(0.1, float(dist.min()) + 0.05)]
            # el centroide de una zona curva cae adentro del diente (hasta 1 mm en la 16): se lleva a la superficie
            sobre = trimesh.proximity.closest_point(stl[f], zona.mean(0)[None])[0]
            contactos[lado] = [round(float(x), 4) for x in tr[f](sobre)[0]]
        out[f] = {"giro_contra_arcada_grados": round(float(np.degrees(np.arctan2(m[1], m[0]))), 1),
                  "contactos": contactos}
    return out


def construir(origen_casos: str, destino: str, caso: str = "superior1") -> dict:
    """Arma la biblioteca desde un caso y la exporta a `destino` como .drc + manifiesto."""
    os.makedirs(destino, exist_ok=True)
    base = os.path.join(origen_casos, caso, "Design")
    entradas = []
    for archivo in sorted(os.listdir(base)):
        if not archivo.lower().endswith(".obj"):
            continue
        fdi = os.path.splitext(archivo)[0]
        if not fdi.isdigit():
            continue
        m = simplificar(cargar_normalizada(os.path.join(base, archivo)))
        v = np.asarray(m.vertices, np.float32)
        f = np.asarray(m.faces, np.int32)
        comp = codificar(v, f, tolerancia_mm=0.10)
        with open(os.path.join(destino, f"corona_{fdi}.drc"), "wb") as fh:
            fh.write(comp.datos)
        ext = (v.max(0) - v.min(0))
        entradas.append({
            "fdi": int(fdi),
            "archivo": f"corona_{fdi}.drc",
            "triangulos": int(len(f)),
            "caja_mm": [round(float(x), 2) for x in ext],
            "kb": round(len(comp.datos) / 1024, 1),
            "error_mm": round(comp.error_max_mm, 3),
        })
    arcada = medir_en_arcada(origen_casos, caso)
    for e in entradas:
        e.update(arcada[e["fdi"]])
    manifiesto = {
        "origen": f"datasets/dientes/{caso}/Design (diseños de laboratorio, arcada superior)",
        "convencion": "centrada en el origen; +Z = eje oclusal-cervical; mm",
        "marco": MARCO,
        "coronas": entradas,
    }
    with open(os.path.join(destino, "coronas.json"), "w") as fh:
        json.dump(manifiesto, fh, ensure_ascii=False, indent=1)
    return manifiesto


INFERIORES = [*range(31, 39), *range(41, 49)]

def lazos_dirigidos(F):
    """Los lazos del borde siguiendo el sentido de las caras (cada arista de borde va de a a b y la que sigue sale de b).
    Donde el borde se toca a sí mismo (un vértice con dos aristas que salen) el «ocho» queda como dos lazos."""
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    clave = np.sort(e, axis=1)
    u, inv, c = np.unique(clave, axis=0, return_inverse=True, return_counts=True)
    borde = e[c[inv.ravel()] == 1]
    sale = {}
    for a, b in borde:
        sale.setdefault(int(a), []).append(int(b))
    lazos = []
    while sale:
        ini = next(iter(sale)); camino = [ini]; v = ini
        while True:
            w = sale[v].pop()
            if not sale[v]:
                del sale[v]
            if w in camino:                       # se cerró un lazo (quizás uno chico adentro del ocho)
                k = camino.index(w)
                lazos.append(camino[k:]); camino = camino[:k + 1]
                if w not in sale:
                    break
                v = w
                continue
            camino.append(w); v = w
        if len(camino) > 1:
            raise ValueError("borde abierto que no cierra")
    return [np.asarray(l) for l in lazos if len(l) >= 3]


def cerrada_lxt(ruta):
    from reparar_malla import _orejas
    m = trimesh.load(ruta, process=True)
    info = {"cuello_tapado": False}
    if not m.is_watertight:
        V, F = np.asarray(m.vertices, float), np.asarray(m.faces)
        lazos = lazos_dirigidos(F)
        todos = np.concatenate(lazos)
        zl = V[todos, 2]
        if zl.mean() > V[:, 2].mean():
            raise ValueError(f"{ruta}: el borde abierto está del lado oclusal (+Z): el marco no es el declarado.")
        tapa = np.vstack([np.asarray(_orejas(V, F, l)) for l in lazos])
        m = trimesh.Trimesh(V, np.vstack([F, tapa]), process=True)
        info = {"cuello_tapado": True, "cuello_vertices": int(len(todos)), "cuello_lazos": len(lazos),
                "cuello_z_mm": round(float(zl.mean() - V[:, 2].mean()), 2)}
        trimesh.repair.fix_winding(m)                  # la tapa, en el mismo sentido que el resto
        if not (m.is_watertight and m.is_winding_consistent):
            raise ValueError(f"{ruta}: tapado el cuello sigue sin cerrar.")
    if m.volume < 0:
        m.invert()
    return m, info

def estanca_simplificada(m):
    """La simplificación a CARAS_OBJETIVO puede dejar aristas de cuatro caras (pasa en las LXT, no en las superiores):
    se prueba con más caras hasta que quede estanca; si ninguna, la entera."""
    for caras in (4000, 4500, 5000, 6000, 8000):
        s = simplificar(m, caras)
        if s.is_watertight and s.is_winding_consistent:
            return s
    return m


def error_exacto(V, F, datos, muestras=6000):
    """El error TOTAL (simplificación + cuantización) del .drc contra la malla tapada, punto contra superficie exacta
    (`trimesh.proximity`) en las dos direcciones. `error_contra` busca los triángulos por el baricentro más cercano y
    con los triángulos largos de la tapa del cuello da más de 1 mm donde no hay nada."""
    import DracoPy
    d = DracoPy.decode(datos)
    a = trimesh.Trimesh(V, F, process=False)
    b = trimesh.Trimesh(np.asarray(d.points, float), np.asarray(d.faces), process=False)
    pa, pb = a.sample(muestras, seed=1), b.sample(muestras, seed=2)
    return float(max(trimesh.proximity.closest_point(b, pa)[1].max(), trimesh.proximity.closest_point(a, pb)[1].max()))


def construir_lxt(juego, destino):
    arc = json.load(open(os.path.join(juego, "arcada.json")))["piezas"]
    mallas, centro, infos = {}, {}, {}
    for fdi in INFERIORES:
        m, infos[fdi] = cerrada_lxt(os.path.join(juego, f"{fdi}.stl"))
        centro[fdi] = m.vertices.mean(0)
        mallas[fdi] = m
    E = {f: np.array([arc[str(f)]["eje_x_mesial"], arc[str(f)]["eje_y"], arc[str(f)]["eje_z_oclusal"]]) for f in INFERIORES}
    P = {f: np.asarray(arc[str(f)]["posicion_mm"], float) for f in INFERIORES}
    for f in INFERIORES:
        assert np.allclose(E[f] @ E[f].T, np.eye(3), atol=1e-4), f
    a_arc = lambda f, X: P[f] + (np.asarray(X) + centro[f]) @ E[f]           # drc → arcada
    a_drc = lambda f, X: (np.asarray(X) - P[f]) @ E[f].T - centro[f]         # arcada → drc
    en_arc = {f: trimesh.Trimesh(a_arc(f, mallas[f].vertices - centro[f]), mallas[f].faces, process=False) for f in INFERIORES}
    from scipy.spatial import cKDTree
    orden = sorted((f for f in INFERIORES if f // 10 == 4), reverse=True) + sorted(f for f in INFERIORES if f // 10 == 3)
    entradas = []
    for i, f in enumerate(orden):
        j = i + 1 if f // 10 == 4 else i - 1
        k = i - 1 if f // 10 == 4 else i + 1
        vec = {"mesial": orden[j], "distal": orden[k] if 0 <= k < len(orden) else None}
        c_f = en_arc[f].vertices.mean(0)
        hacia = en_arc[vec["mesial"]].vertices.mean(0) - (en_arc[vec["distal"]].vertices.mean(0) if vec["distal"] else c_f)
        mm = a_drc(f, c_f + hacia) - a_drc(f, c_f)
        contactos = {}
        for lado, v in vec.items():
            if v is None:
                contactos[lado] = None; continue
            d = cKDTree(en_arc[v].vertices).query(en_arc[f].vertices)[0]
            zona = en_arc[f].vertices[d <= max(0.1, float(d.min()) + 0.05)]
            sobre = trimesh.proximity.closest_point(en_arc[f], zona.mean(0)[None])[0]
            contactos[lado] = [round(float(x), 4) for x in a_drc(f, sobre)[0]]
        s = estanca_simplificada(trimesh.Trimesh(mallas[f].vertices - centro[f], mallas[f].faces, process=True))
        v32, f32 = np.asarray(s.vertices, np.float32), np.asarray(s.faces, np.int32)
        # la cuantización junta vértices muy cercanos y la pieza deja de ser estanca (en las LXT, hasta 12 bits): se
        # suben los bits hasta que la decodificada siga cerrada
        for minimo in (10, 12, 14, 16):
            comp = codificar(v32, f32, tolerancia_mm=0.10, bits_candidatos=tuple(b for b in (10, 11, 12, 14, 16) if b >= minimo))
            import DracoPy
            dd = DracoPy.decode(comp.datos)
            if trimesh.Trimesh(np.asarray(dd.points, float), np.asarray(dd.faces), process=True).is_watertight:
                break
        else:
            raise ValueError(f"la corona {f} no queda estanca ni con 16 bits.")
        err = error_exacto(mallas[f].vertices - centro[f], mallas[f].faces, comp.datos)
        with open(os.path.join(destino, f"corona_{f}.drc"), "wb") as fh:
            fh.write(comp.datos)
        entradas.append({"fdi": f, "archivo": f"corona_{f}.drc", "triangulos": int(len(f32)),
                         "caja_mm": [round(float(x), 2) for x in v32.max(0) - v32.min(0)],
                         "kb": round(len(comp.datos) / 1024, 1), "error_mm": round(err, 3),
                         "giro_contra_arcada_grados": round(float(np.degrees(np.arctan2(mm[1], mm[0]))), 1),
                         "contactos": contactos, "estanca_simplificada": bool(s.is_watertight),
                         "origen": "lxt/" + os.path.basename(juego), **infos[f]})
    return entradas


def sumar_inferior(juego: str, destino: str) -> list[dict]:
    """Agrega la arcada inferior de LXT a la biblioteca de `destino` (deja la superior como está)."""
    entradas = construir_lxt(juego, destino)
    ruta = os.path.join(destino, "coronas.json")
    man = json.load(open(ruta, encoding="utf-8"))
    man["coronas"] = [c for c in man["coronas"] if c["fdi"] < 30] + entradas
    man["origen_inferior"] = ("datasets/dientes/lxt/" + os.path.basename(juego.rstrip("/")) + " (biblioteca LXT, cedida "
                              "por un colega de Alfredo, uso libre; el error de cada corona se mide exacto, punto contra "
                              "superficie)")
    with open(ruta, "w") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
    return entradas


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "inferior":
    for e in sumar_inferior(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "../Frontend/public/coronas"):
        print(f"  FDI {e['fdi']:>2}  {e['triangulos']:>6} tri  {e['caja_mm']}  {e['kb']} KB  error {e['error_mm']} mm")
    sys.exit(0)


if __name__ == "__main__":
    orig = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Desktop/datasets/dientes")
    dest = sys.argv[2] if len(sys.argv) > 2 else "../Frontend/public/coronas"
    man = construir(orig, dest)
    print(f"{len(man['coronas'])} coronas → {dest}")
    for c in man["coronas"]:
        print(f"  FDI {c['fdi']:>2}  {c['triangulos']:>5} tri  {c['caja_mm']}  {c['kb']} KB")
