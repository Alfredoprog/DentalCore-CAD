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

DE DÓNDE SALEN (12/12/2026): LA BIBLIOTECA MODELADA

Las 32 piezas (las dos arcadas, con los terceros molares) son propias, hechas como las hace un diseñador: una jaula de
cuadriláteros (96 alrededor × 56 de cuello a borde, más la base cerrada) subdividida dos veces (Catmull-Clark), que da
superficie lisa y bordes limpios. La forma, los contornos y las medidas son las de la biblioteca LXT (cedida por un
colega de Alfredo, uso libre —dicho, sin documento—): la jaula se apoya sobre cada diente LXT tirando rayos desde un
punto interior (`datasets/biblioteca_propia/modelada/retopo.py`), así que copia su anatomía; el borde cervical, que en
LXT viene irregular o cortado, se alisa a lo largo del anillo. Recortar dientes de escaneos intraorales quedó
descartado: salían con agujeros y bordes rotos.

LXT trae nueve juegos (V1…V9) que son la misma pieza con otro contorno: son las **formas** de la biblioteca. La 1 es
la de siempre (`Frontend/public/coronas/`) y las demás van en `formas/V2 … V9`, listadas en el manifiesto
(`instalar_formas`); `colocar_corona.carpeta_forma` las resuelve. Los cuadrantes 2 y 3 son espejo exacto de 1 y 4
(en LXT también: 0,0 mm medido), y la inferior se repite entre juegos (V1 = V2…V5, V6 = V7…V9).

Cada corona se simplifica a 10.000 caras (error ≤ 0,021 mm contra su pieza subdividida, medido exacto en las 288) y
sale con su giro y sus contactos medidos en la pose de la pieza en su arcada (`arcada.json` del juego LXT).

LA FORMA «NATURAL» (14/12/2026): 28 piezas (sin terceros molares) desde los 14 maestros con raíz de la University of
Dundee (CC BY 4.0, el crédito se muestra en la pantalla). Cada maestro viene montado en su arcada, inclinado hasta 21°:
`corona_natural` lo lleva al eje del propio diente, lo escala para que el ancho mesiodistal sea el de Wheeler y lo
corta perpendicular a ese eje al alto de corona de Wheeler; el otro lado es su espejo. Los maestros no se suben: viven
en `datasets/biblioteca_natural_dundee`. Se arma con `python biblioteca_coronas.py natural <maestros>` en el entorno
que tiene pymeshlab (`datasets/biblioteca_propia/.venv312`); prueba en `pruebas/biblioteca_natural.py`.

El marco es el de siempre: **+X mesial, +Z oclusal**; el vestibular es +Y en el cuadrante 1 y −Y en el 2
(`colocar_corona.mesial_en_y`). Son sólidos cerrados.

Las funciones de más abajo (`construir`, `medir_en_arcada`, `construir_lxt`) son las que armaron las bibliotecas
anteriores (diseños de laboratorio arriba, LXT V6 abajo) y siguen sirviendo para medir contra una arcada.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
from distancia import mas_cercano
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
    """Colapso cuadrático CUIDANDO LA FORMA DE LOS TRIÁNGULOS (pymeshlab, umbral de calidad 0,8).

    El colapso sin ese cuidado deja agujas: en la 16 modelada a 10.000 caras, 3.609 triángulos con calidad < 0,1 (1 es
    el equilátero). El ajuste de contactos no mueve un vértice si eso da vuelta una cara, y con agujas casi cualquier
    movimiento da vuelta alguna: la corona quedaba metida 0,37 mm en una restauración de enfrente que debía sacar
    (prueba del servidor, 12/12). Con el umbral: 0 agujas, el mismo error contra la pieza (0,01 mm) y 0,000 mm.
    pymeshlab está en el entorno que arma la biblioteca, no en el Motor: la biblioteca se arma una vez, afuera."""
    if len(m.faces) <= caras:
        return m
    import pymeshlab
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(np.asarray(m.vertices, float), np.asarray(m.faces)))
    ms.meshing_decimation_quadric_edge_collapse(targetfacenum=int(caras), qualitythr=0.8, preservenormal=True,
                                                optimalplacement=True, planarquadric=True)
    r = ms.current_mesh()
    return trimesh.Trimesh(r.vertex_matrix(), r.face_matrix(), process=True)


def agujas(V, F, umbral: float = 0.1) -> int:
    """Triángulos con calidad < `umbral` (4√3·área / Σ lados²; 1 = equilátero)."""
    V, F = np.asarray(V, float), np.asarray(F)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    lados = (np.square(b - a).sum(1) + np.square(c - b).sum(1) + np.square(a - c).sum(1))
    q = 4 * np.sqrt(3) * 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1) / np.maximum(lados, 1e-30)
    return int((q < umbral).sum())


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
            sobre = mas_cercano(stl[f], zona.mean(0)[None])[0]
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

def estanca_simplificada(m, caras_base=CARAS_OBJETIVO):
    """La simplificación a CARAS_OBJETIVO puede dejar aristas de cuatro caras (pasa en las LXT, no en las superiores):
    se prueba alrededor del objetivo hasta que quede estanca; si ninguna, la entera. Depende del número y no de la forma:
    la 16 modelada no queda estanca con 27.000 a 33.000 caras y sí con 25.500, y la 26 (su espejo) con 30.000."""
    for k in (1, 1.125, 1.25, 1.5, 2, 0.95, 0.9, 0.85, 0.8, 0.75):
        caras = int(caras_base * k)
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
    return float(max(mas_cercano(b, pa)[1].max(), mas_cercano(a, pb)[1].max()))


def construir_lxt(juego, destino, piezas=INFERIORES, arcada=None, caras=CARAS_OBJETIVO, origen=None):
    """Las coronas de `piezas` desde `juego/<fdi>.stl`, con giro y contactos medidos en la pose de cada una en su arcada
    (`arcada`, por defecto `juego/arcada.json`). Las dos arcadas se miden por separado: el vecino mesial de la 11 es la
    21 y el de la 41 es la 31."""
    arc = json.load(open(arcada or os.path.join(juego, "arcada.json")))["piezas"]
    mallas, centro, infos = {}, {}, {}
    for fdi in piezas:
        m, infos[fdi] = cerrada_lxt(os.path.join(juego, f"{fdi}.stl"))
        centro[fdi] = m.vertices.mean(0)
        mallas[fdi] = m
    E = {f: np.array([arc[str(f)]["eje_x_mesial"], arc[str(f)]["eje_y"], arc[str(f)]["eje_z_oclusal"]]) for f in piezas}
    P = {f: np.asarray(arc[str(f)]["posicion_mm"], float) for f in piezas}
    for f in piezas:
        assert np.allclose(E[f] @ E[f].T, np.eye(3), atol=1e-4), f
    a_arc = lambda f, X: P[f] + (np.asarray(X) + centro[f]) @ E[f]           # drc → arcada
    a_drc = lambda f, X: (np.asarray(X) - P[f]) @ E[f].T - centro[f]         # arcada → drc
    en_arc = {f: trimesh.Trimesh(a_arc(f, mallas[f].vertices - centro[f]), mallas[f].faces, process=False) for f in piezas}
    from scipy.spatial import cKDTree
    entradas = []
    for der, izq in ((1, 2), (4, 3)):
        orden = sorted((f for f in piezas if f // 10 == der), reverse=True) + sorted(f for f in piezas if f // 10 == izq)
        for i, f in enumerate(orden):
            j = i + 1 if f // 10 == der else i - 1
            k = i - 1 if f // 10 == der else i + 1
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
                sobre = mas_cercano(en_arc[f], zona.mean(0)[None])[0]
                contactos[lado] = [round(float(x), 4) for x in a_drc(f, sobre)[0]]
            s = estanca_simplificada(trimesh.Trimesh(mallas[f].vertices - centro[f], mallas[f].faces, process=True), caras)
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
                             "agujas": agujas(dd.points, np.asarray(dd.faces).reshape(-1, 3)),
                             "giro_contra_arcada_grados": round(float(np.degrees(np.arctan2(mm[1], mm[0]))), 1),
                             "contactos": contactos, "estanca_simplificada": bool(s.is_watertight),
                             "origen": origen or "lxt/" + os.path.basename(juego), **infos[f]})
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


TODAS = [*range(11, 19), *range(21, 29), *range(31, 39), *range(41, 49)]


def construir_modelada(juego: str, arcada: str, destino: str, caras: int = 10000) -> dict:
    """La biblioteca modelada entera (32 piezas, las dos arcadas) a `destino`: `juego/<fdi>.stl` son las piezas propias
    (jaula de cuadriláteros subdividida, `datasets/biblioteca_propia/modelada`), con las medidas y la pose de la
    biblioteca de referencia (`arcada`). 10.000 caras: el error contra la pieza subdividida queda ≤ 0,02 mm (medido en
    la 11 y la 16; con 6.000, 0,029 mm en la 16) y el encerado de 14 piezas no pasa de 140.000."""
    os.makedirs(destino, exist_ok=True)
    entradas = construir_lxt(juego, destino, TODAS, arcada, caras, origen="modelada/" + os.path.basename(juego.rstrip("/")))
    man = {"origen": ("biblioteca propia modelada (datasets/biblioteca_propia/modelada): jaula de cuadriláteros "
                      "subdividida, con forma, contornos y medidas de la biblioteca LXT (cedida por un colega de "
                      "Alfredo, uso libre); el error de cada corona contra su modelo se mide exacto"),
           "convencion": "centrada en el origen; +Z = eje oclusal-cervical; mm",
           "marco": MARCO, "coronas": sorted(entradas, key=lambda e: e["fdi"])}
    with open(os.path.join(destino, "coronas.json"), "w") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
    return man


def instalar_formas(exportada: str, destino: str) -> list[dict]:
    """Las formas exportadas (`exportada/V1 … V9`, de `construir_modelada`) a la biblioteca del CAD: la primera queda
    como la de siempre (en `destino`) y las demás en `destino/formas/<id>`. El manifiesto de `destino` lista las formas
    con lo medido del 11 de cada una (ancho mesiodistal y alto de la corona, de su caja): no se les pone nombre de
    contorno porque nadie las clasificó."""
    import shutil
    ids = sorted(d for d in os.listdir(exportada) if os.path.isdir(os.path.join(exportada, d)))
    formas = []
    for i, f in enumerate(ids):
        sal = destino if i == 0 else os.path.join(destino, "formas", f)
        os.makedirs(sal, exist_ok=True)
        for a in os.listdir(os.path.join(exportada, f)):
            if a.endswith(".drc") or a == "coronas.json":
                shutil.copyfile(os.path.join(exportada, f, a), os.path.join(sal, a))
        man = json.load(open(os.path.join(sal, "coronas.json"), encoding="utf-8"))
        c11 = next(c for c in man["coronas"] if c["fdi"] == 11)["caja_mm"]
        formas.append({"id": f, "nombre": f"Forma {i + 1}", "carpeta": os.path.relpath(sal, destino),
                       "incisivo_11_mm": {"mesiodistal": c11[0], "alto": c11[2]}})
    ruta = os.path.join(destino, "coronas.json")
    man = json.load(open(ruta, encoding="utf-8"))
    man["formas"] = formas
    with open(ruta, "w") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
    return formas


#: Medidas de la corona permanente (mm): ancho mesiodistal, alto cervico-oclusal (del cuello vestibular a la punta) y largo
#: total del diente, por pieza (fdi % 10) y arcada. Nelson SJ, Ash MM. Wheeler's Dental Anatomy, Physiology, and
#: Occlusion, 9.ª ed. Saunders 2010, tabla de medidas de los dientes permanentes (cap. 1).
WHEELER = {"superior": {1: (8.5, 10.5, 23.5), 2: (6.5, 9.0, 22.0), 3: (7.5, 10.0, 27.0), 4: (7.0, 8.5, 22.5),
                        5: (7.0, 8.5, 22.5), 6: (10.0, 7.5, 20.5), 7: (9.0, 7.0, 20.0)},
           "inferior": {1: (5.0, 9.0, 21.5), 2: (5.5, 9.5, 23.5), 3: (7.0, 11.0, 27.0), 4: (7.0, 8.5, 22.5),
                        5: (7.0, 8.0, 22.5), 6: (11.0, 7.5, 21.5), 7: (10.5, 7.0, 20.0)}}
FUENTE_WHEELER = ("Nelson SJ, Ash MM. Wheeler's Dental Anatomy, Physiology, and Occlusion, 9.ª ed. Saunders 2010, "
                  "tabla de medidas de los dientes permanentes")
ORIGEN_DUNDEE = ("University of Dundee, School of Dentistry, colección «Permanent Teeth» (sketchfab.com/DundeeDental), "
                 "CC BY 4.0 (creativecommons.org/licenses/by/4.0): 14 dientes del lado izquierdo con raíz, montados en "
                 "su arcada. Modificado por DentalCore: eje y corte por diente, escala, espejo y simplificado")


def _maestros_dundee(carpeta: str) -> dict:
    """Los 14 maestros (`<fdi>_<nombre>.obj`, 21–27 y 31–37) como sólidos cerrados, en las coordenadas de su arcada
    (+Y hacia arriba: la superior está más alta; +X el lado izquierdo; +Z adelante)."""
    out = {}
    for a in sorted(os.listdir(carpeta)):
        if not a.endswith(".obj"):
            continue
        fdi = int(a.split("_")[0])
        m = trimesh.load(os.path.join(carpeta, a), process=True, force="mesh")
        m.merge_vertices(merge_tex=True, merge_norm=True)
        if not m.is_watertight:
            raise ValueError(f"el maestro {a} no es un sólido cerrado: no se puede cortar la corona.")
        if m.volume < 0:
            m.invert()
        out[fdi] = m
    if sorted(out) != [*range(21, 28), *range(31, 38)]:
        raise ValueError(f"faltan maestros: hay {sorted(out)} (van 21–27 y 31–37).")
    return out


#: Cuánto suben los vértices de la pared que el corte deja a menos de esto del plano (ver `corona_natural`).
FRANJA_MM = 0.02


def corona_natural(m: trimesh.Trimesh, fdi: int, centros: dict, eje: str = "diente") -> tuple[trimesh.Trimesh, dict]:
    """La corona de un maestro de Dundee en el marco de la biblioteca (+X mesial, +Z oclusal, vestibular ±Y según el
    cuadrante), escalada a lo ancho mesiodistal de Wheeler y cortada perpendicular a SU eje (no al de la arcada) al alto
    de corona de Wheeler desde la punta más oclusal. `centros`: el centro de cada maestro en la arcada (para mesial y
    vestibular). Devuelve la corona (centrada) y lo medido."""
    arcada = "superior" if fdi < 30 else "inferior"
    md_w, alto_w, largo_w = WHEELER[arcada][fdi % 10]
    V = np.asarray(m.vertices, float)
    c = V.mean(0)
    w, U = np.linalg.eigh((V - c).T @ (V - c))
    vertical = np.array([0, -1.0 if arcada == "superior" else 1.0, 0])
    largo = U[:, 2] * (1 if U[:, 2] @ vertical > 0 else -1)
    z = vertical if eje == "arcada" else largo
    q = fdi // 10
    previo = centros[fdi - 1] if fdi % 10 > 1 else centros[fdi] * np.array([-1, 1, 1])     # el central: su espejo
    siguiente = centros[fdi + 1] if fdi % 10 < 7 else centros[fdi]
    mes = previo - siguiente
    mes = mes - (mes @ z) * z
    mes /= np.linalg.norm(mes)
    misma = [centros[f] for f in centros if f // 10 == q]
    centro_arco = np.array([0.0, np.mean([x[1] for x in misma]), np.mean([x[2] for x in misma])])
    v = np.cross(z, mes)
    if v @ (centros[fdi] - centro_arco) < 0:
        v = -v
    Y = -v if q == 2 else v                                   # +Y vestibular en 1 y 3, −Y en 2 y 4
    R = np.array([mes, Y, z])
    if np.linalg.det(R) < 0.99:
        raise ValueError(f"el marco de la {fdi} sale espejado (det {np.linalg.det(R):.2f}): revisar mesial y vestibular.")
    L = (V - c) @ R.T
    s = md_w / np.ptp(L[:, 0])
    for _ in range(3):                                        # el ancho de la corona, no el de las raíces
        top = L[:, 2].max()
        corona = L[:, 2] * s >= top * s - alto_w
        s = md_w / np.ptp(L[corona, 0])
    L = L * s
    corte = L[:, 2].max() - alto_w
    import manifold3d as mf
    sol = mf.Manifold(mf.Mesh(vert_properties=np.asarray(L, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
    me = sol.trim_by_plane([0.0, 0.0, 1.0], float(corte)).to_mesh()     # se queda con lo de arriba del plano
    cr = trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3].astype(float), np.asarray(me.tri_verts), process=True)
    if not cr.is_watertight:
        raise ValueError(f"la corona {fdi} no quedó cerrada después del corte.")
    if cr.volume < 0:
        cr.invert()
    # la franja de la pared pegada al corte: el plano pasa a milésimas de algunos vértices y deja triángulos de 0,007 mm
    # de alto (agujas que ni el remallado ni el simplificado sacan, 21, 32, 34). Esos vértices suben a FRANJA_MM del
    # corte: la anatomía se mueve a lo sumo eso, en el borde cervical
    V = cr.vertices.copy()
    z0 = V[:, 2].min()
    franja = (V[:, 2] > z0 + 1e-6) & (V[:, 2] < z0 + FRANJA_MM)
    V[franja, 2] = z0 + FRANJA_MM
    cr = trimesh.Trimesh(V, cr.faces, process=True)
    cr.apply_translation(-cr.vertices.mean(0))
    med = {"maestro_largo_mm": round(float(np.ptp(L[:, 2])), 2), "wheeler_largo_mm": largo_w,
           "md_mm": round(float(np.ptp(cr.vertices[:, 0])), 2), "alto_mm": round(float(np.ptp(cr.vertices[:, 2])), 2),
           "vl_mm": round(float(np.ptp(cr.vertices[:, 1])), 2), "inclinacion_en_su_arcada_grados":
           round(float(np.degrees(np.arccos(abs(largo[1])))), 1), "eje": eje, "escala": round(float(s), 4),
           "franja_vertices_subidos": int(franja.sum())}
    return cr, med


def _parejos(m: trimesh.Trimesh, lado_mm: float = 0.15) -> trimesh.Trimesh:
    """Remallado isótropo (pymeshlab) de la tapa antes de simplificar: el corte deja la tapa cervical como un abanico de
    astillas de varios mm que el colapso con umbral de calidad no puede limpiar sin deformar (más de 100 agujas en cada
    molar). Con lados parejos de `lado_mm` el simplificado sale sin agujas. Sólo la tapa: el borde del corte queda fijo
    (por eso la franja de `corona_natural`). Si no queda cerrada, la de entrada."""
    import pymeshlab
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(np.asarray(m.vertices, float), np.asarray(m.faces)))
    ms.compute_selection_by_condition_per_face(condselect="fnz < -0.999")   # la tapa: las caras que miran a −Z
    ms.meshing_isotropic_explicit_remeshing(targetlen=pymeshlab.PureValue(lado_mm), iterations=4, featuredeg=30,
                                            selectedonly=True)
    # junto al borde de lo remallado queda alguna astilla: en lo plano, volteo de aristas a Delaunay
    ms.meshing_edge_flip_by_planar_optimization(planartype="delaunay", pthreshold=1.0)
    r = ms.current_mesh()
    t = trimesh.Trimesh(r.vertex_matrix(), r.face_matrix(), process=True)
    return t if t.is_watertight and t.is_winding_consistent else trimesh.Trimesh(m.vertices, m.faces, process=True)


def _voltear(m: trimesh.Trimesh) -> trimesh.Trimesh:
    """Volteo de aristas a Delaunay sólo donde las dos caras están en un plano (1°): no cambia la forma. Después del
    simplificado, para las astillas que deja en la tapa: cuáles quedan depende de los empates del colapso, que pymeshlab
    resuelve distinto según lo que se procesó antes en el mismo proceso (32: 0 agujas sola, 2 después de las otras)."""
    import pymeshlab
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(np.asarray(m.vertices, float), np.asarray(m.faces)))
    ms.meshing_edge_flip_by_planar_optimization(planartype="delaunay", pthreshold=1.0)
    r = ms.current_mesh()
    t = trimesh.Trimesh(r.vertex_matrix(), r.face_matrix(), process=True)
    return t if t.is_watertight and t.is_winding_consistent else m


def _aparta(a: trimesh.Trimesh, b: trimesh.Trimesh) -> float:
    """Lo más que se apartan dos superficies, en los dos sentidos (vértices de una contra la otra)."""
    from distancia import mas_cercano
    return float(max(mas_cercano(a, b.vertices)[1].max(), mas_cercano(b, a.vertices)[1].max()))


def construir_natural(maestros: str, destino: str, caras: int = 10000) -> dict:
    """La forma «Natural» (32 → 28 piezas, sin terceros molares) desde los 14 maestros de Dundee: cada uno por
    `corona_natural`, y su espejo para el otro lado (−Y, caras al revés). Simplificada a `caras`, en Draco cerrado, con
    el error exacto contra la corona sin simplificar. Sin contactos declarados: la colocación toma el extremo mesial y
    distal de cada corona (`colocar_corona.contactos_biblioteca`)."""
    import DracoPy
    os.makedirs(destino, exist_ok=True)
    ms = _maestros_dundee(maestros)
    centros = {f: m.vertices.mean(0) for f, m in ms.items()}
    entradas = []
    for f, m in sorted(ms.items()):
        cr, med = corona_natural(m, f, centros)
        s0 = _voltear(estanca_simplificada(_parejos(cr), caras))     # una vez; el otro lado es su espejo exacto
        if agujas(s0.vertices, s0.faces) or _aparta(s0, cr) > 0.02:
            raise ValueError(f"la corona {f}: el simplificado deja agujas o se aparta más de 0,02 mm de la cortada.")
        for fdi, pieza, s_ in ((f, cr, s0), (f - 10 if f < 30 else f + 10,
                               trimesh.Trimesh(cr.vertices * [1, -1, 1], cr.faces[:, ::-1], process=False),
                               trimesh.Trimesh(s0.vertices * [1, -1, 1], s0.faces[:, ::-1], process=False))):
            v32, f32 = np.asarray(s_.vertices, np.float32), np.asarray(s_.faces, np.int32)
            for minimo in (10, 12, 14, 16):
                comp = codificar(v32, f32, tolerancia_mm=0.10, bits_candidatos=tuple(b for b in (10, 11, 12, 14, 16) if b >= minimo))
                dd = DracoPy.decode(comp.datos)
                # cerrada y sin agujas: la cuantización de 10 bits junta vértices de triángulos chicos y deja alguna
                # (22, 31 y 41: de 1 a 3)
                if (trimesh.Trimesh(np.asarray(dd.points, float), np.asarray(dd.faces), process=True).is_watertight
                        and agujas(dd.points, np.asarray(dd.faces).reshape(-1, 3)) == 0):
                    break
            else:
                raise ValueError(f"la corona {fdi} no queda estanca y sin agujas ni con 16 bits.")
            err = error_exacto(pieza.vertices, pieza.faces, comp.datos)
            with open(os.path.join(destino, f"corona_{fdi}.drc"), "wb") as fh:
                fh.write(comp.datos)
            entradas.append({"fdi": fdi, "archivo": f"corona_{fdi}.drc", "triangulos": int(len(f32)),
                             "caja_mm": [round(float(x), 2) for x in v32.max(0) - v32.min(0)],
                             "kb": round(len(comp.datos) / 1024, 1), "error_mm": round(err, 3),
                             "agujas": agujas(dd.points, np.asarray(dd.faces).reshape(-1, 3)),
                             "contactos": {"mesial": None, "distal": None}, "estanca_simplificada": bool(s_.is_watertight),
                             "origen": f"dundee/{f}" + (" (espejo)" if fdi != f else ""), "medido": med})
    man = {"origen": ORIGEN_DUNDEE, "fuente_medidas": FUENTE_WHEELER,
           "convencion": "centrada en el origen; +Z = eje oclusal-cervical; mm", "marco": MARCO,
           "coronas": sorted(entradas, key=lambda e: e["fdi"])}
    with open(os.path.join(destino, "coronas.json"), "w") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
    return man


def instalar_natural(maestros: str, destino: str) -> dict:
    """La forma «Natural» en la biblioteca del CAD: arma las coronas en `destino/formas/natural` y la agrega (o la
    reemplaza) en la lista de formas del manifiesto de `destino`, con su crédito (CC BY pide nombrar al autor)."""
    sal = os.path.join(destino, "formas", "natural")
    man_n = construir_natural(maestros, sal)
    c11 = next(c for c in man_n["coronas"] if c["fdi"] == 11)["caja_mm"]
    ruta = os.path.join(destino, "coronas.json")
    man = json.load(open(ruta, encoding="utf-8"))
    formas = [f for f in man.get("formas", []) if f["id"] != "natural"]
    formas.append({"id": "natural", "nombre": "Natural", "carpeta": os.path.relpath(sal, destino),
                   "incisivo_11_mm": {"mesiodistal": c11[0], "alto": c11[2]},
                   "credito": "Anatomía: University of Dundee, School of Dentistry (CC BY 4.0), modificada por DentalCore"})
    man["formas"] = formas
    with open(ruta, "w") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
    return man_n


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "natural":
    for e in instalar_natural(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "../Frontend/public/coronas")["coronas"]:
        print(f"  FDI {e['fdi']:>2}  {e['caja_mm']}  error {e['error_mm']} mm · agujas {e['agujas']} · {e['medido']}")
    sys.exit(0)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "instalar":
    for f in instalar_formas(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "../Frontend/public/coronas"):
        print(f"  {f['nombre']} ({f['id']}) → {f['carpeta']}  11: {f['incisivo_11_mm']}")
    sys.exit(0)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "modelada":
    for e in construir_modelada(sys.argv[2], sys.argv[3], sys.argv[4])["coronas"]:
        print(f"  FDI {e['fdi']:>2}  {e['triangulos']:>6} tri  {e['caja_mm']}  {e['kb']} KB  error {e['error_mm']} mm · agujas {e['agujas']}")
    sys.exit(0)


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
