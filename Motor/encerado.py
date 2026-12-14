"""EL ENCERADO DIAGNÓSTICO: dientes de biblioteca puestos sobre la arcada, movidos a mano, con simetría bilateral.

Para qué: mostrarle al paciente (y al odontólogo) la forma propuesta antes de tallar, e imprimir el modelo con el
encerado para la llave de silicona del mock-up. No hay margen: cada diente es un sólido cerrado que se apoya sobre el
diente que hay (o sobre el hueco), y el técnico lo corre, lo gira y lo escala.

· COLOCAR: un clic sobre la cara incisal u oclusal del diente. La oclusal es la normal de la ARCADA (la del plano de
  menor varianza), con el signo de la normal de la superficie donde cayó el clic: un clic en una cara axial no la
  define y se rechaza. La vestibular, la del contorno de la arcada frente al clic (`caso.vestibular_desde_arcada`). La
  pieza de biblioteca, a escala 1, con su punta a la altura del clic y centrada en él: es el punto de partida, no una
  propuesta clínica.
· SIMETRÍA BILATERAL (medida en el banco: el 11 segmentado, espejado, contra el 21 del mismo paciente, mediana 0,16 y
  0,77 mm; en 002, 4,56 mm porque su línea media dentaria está corrida ~1,5 mm de la de la arcada: el espejo refleja la
  arcada, no la sonrisa, y ahí el contralateral sale corrido el doble y se mueve a mano): el contralateral sale de la arcada reflejada y REGISTRADA sobre sí misma (`caso.espejo_de_arcada`,
  la misma que da el alto del lateral y el canino en «Corona»). No se refleja por la línea media del contorno: ésa erra
  hasta 6,2 mm en el banco y el contralateral quedaría corrido el doble. Mover una pieza con la simetría prendida mueve
  la otra con el movimiento reflejado: C' = S·A·S⁻¹·C, que si C salió del espejo es exactamente el espejo de la nueva.
· LÍNEA MEDIA: si la línea media dentaria no es la de la arcada, el técnico la marca (un clic entre los centrales) y el
  espejo se corre en paralelo hasta pasar por ahí (`espejo_por_punto`); las piezas espejadas se rehacen. En el banco,
  marcando el contacto 11-21: 002 baja de 4,56 a 1,23 mm (mediana del 11 espejado contra el 21), 001 de 0,77 a 0,46.
· CADENA: el mismo movimiento a todas las piezas, alrededor del centro del grupo.
· ESCULPIR: un toque de pincel sobre una pieza (agregar, quitar o alisar) con caída suave hasta el radio; sólo se mueve
  la cara del lado del toque (un incisivo tiene ~1 mm en el borde y un radio de 2 mm empujaría también la palatina).
  Con la simetría prendida el contralateral recibe el mismo toque en el punto reflejado: como el espejo es rígido
  (registro rígido, det −1) y su malla es la reflejada, queda exactamente el espejo de la esculpida. Una pieza
  esculpida ya no es una afín de su biblioteca: se guarda su afín más lo que se movió cada vértice, en coordenadas
  de la biblioteca (así moverla después no lo cambia).
· MEDIR: cuánto agrega cada pieza sobre el escaneo (lo que sobresale de la superficie, con signo por la normal del
  escaneo), si se mete en el antagonista y cuánto, si es estanca, y entre cada par de piezas vecinas cuánto se pisan o
  qué tronera queda.

El enfoque (cadena y simetría bilateral sobre dientes de biblioteca cerrados) es el del encerado diagnóstico de Apex
DentalCraft v0.6.6; el plano de simetría no: Apex usa el medio de la caja del escaneo.
"""
from __future__ import annotations

import os

import numpy as np

# el clic tiene que caer en una cara que mire a oclusal: con la normal a más de ~60° del eje de la arcada es una cara
# axial y el signo de la oclusal sale al azar (geometría, no clínica)
CLIC_COS_MIN = 0.5


def contralateral(fdi: int) -> int | None:
    q, p = divmod(int(fdi), 10)
    par = {1: 2, 2: 1, 3: 4, 4: 3, 5: 6, 6: 5, 7: 8, 8: 7}.get(q)
    return None if par is None or not 1 <= p <= 8 else par * 10 + p


def vecinas(fdi: int) -> list[int]:
    """Las piezas que tocan a `fdi` en la arcada: la de al lado en su cuadrante y, si es central, la del otro lado."""
    q, p = divmod(int(fdi), 10)
    out = [q * 10 + p + d for d in (-1, 1) if 1 <= p + d <= (8 if q <= 4 else 5)]
    if p == 1:
        out.append(contralateral(fdi))
    return out


def contactos(piezas: dict) -> list[dict]:
    """Por cada par de piezas vecinas del encerado: cuánto se pisan (lo más hondo que un vértice de una entra en la otra,
    con la distancia con signo contra la pieza cerrada) o, si no se tocan, la tronera (la distancia más corta de los
    vértices de una a la superficie de la otra). Sin umbral: la medida y nada más."""
    import trimesh
    from scipy.spatial import cKDTree
    from distancia import con_signo as signed_distance, mas_cercano as closest_point
    out = []
    for f in sorted(piezas):
        for g in vecinas(f):
            if g not in piezas or g < f:
                continue
            A, B = piezas[f], piezas[g]
            mA, mB = (trimesh.Trimesh(x["V"], x["F"], process=False) for x in (A, B))
            hondo, tronera = 0.0, np.inf
            for P, m in ((A["V"], mB), (B["V"], mA)):
                # la tronera: el más cercano exacto sólo para los 300 vértices más cerca de los vértices de la otra
                # (el exacto sobre todos, lejos, revisa casi todos los triángulos)
                dv = cKDTree(np.asarray(m.vertices)).query(P)[0]
                tronera = min(tronera, float(closest_point(m, P[np.argsort(dv)[:300]])[1].min()))
                # sólo puede estar adentro lo que cae en la caja de la otra (la distancia con signo es cara)
                cerca = P[np.all((P >= m.bounds[0]) & (P <= m.bounds[1]), axis=1)]
                if len(cerca):
                    hondo = max(hondo, float(signed_distance(m, cerca).max()))   # trimesh: positiva adentro
            out.append({"piezas": [f, g], "se_pisan_mm": round(max(hondo, 0.0), 3),
                        "tronera_mm": None if hondo > 0 else round(tronera, 3)})
    return out


def _transformar(T: np.ndarray, V: np.ndarray) -> np.ndarray:
    return V @ T[:3, :3].T + T[:3, 3]


def marco_en_el_clic(fdi: int, punto, normal_clic, geo: dict) -> np.ndarray:
    """(vestibular, mesial, oclusal) del paciente en el clic, con la misma regla que el marco de la biblioteca."""
    from caso import mesial_en_y, vestibular_desde_arcada
    n = np.array(geo["normal"], float)
    n = n / np.linalg.norm(n)
    nc = np.array(normal_clic, float)
    nc = nc / np.linalg.norm(nc)
    if abs(float(nc @ n)) < CLIC_COS_MIN:
        raise ValueError(
            f"el clic cayó en una cara que no mira a oclusal (a {np.degrees(np.arccos(abs(float(nc @ n)))):.0f}° del "
            f"plano de la arcada): marcá la cara incisal u oclusal del diente, que define hacia dónde va la punta.")
    z = n if float(nc @ n) > 0 else -n
    v = vestibular_desde_arcada(geo, np.asarray(punto, float))[0]
    v = v - float(v @ z) * z
    v /= np.linalg.norm(v)
    m = mesial_en_y(fdi) * np.cross(z, v)
    return np.column_stack([v, m, z])


def colocar(fdi: int, punto, normal_clic, geo: dict, biblioteca: str | None = None) -> dict:
    """La pieza de biblioteca en el clic: punta a la altura del clic, centrada en él, escala 1."""
    from colocar_corona import BIBLIOTECA, cargar, ejes_biblioteca
    carpeta = biblioteca or BIBLIOTECA
    V_l, F = cargar(fdi, carpeta)
    vl, ml, zl = ejes_biblioteca(fdi, carpeta)
    P = marco_en_el_clic(fdi, punto, normal_clic, geo)
    R = P @ np.column_stack([vl, ml, zl]).T                    # biblioteca → paciente (rotación propia)
    W = V_l @ R.T
    z = P[:, 2]
    p = np.asarray(punto, float)
    d = p - W.mean(0)
    W = W + (d - float(d @ z) * z)                              # centrada en el clic, de costado
    W = W + (float(p @ z) - float((W @ z).max())) * z           # la punta a la altura del clic
    return {"V": W, "F": np.asarray(F), "marco": P, "origen": "biblioteca", "biblioteca": carpeta,
            "procedencia": {"metodo": "biblioteca en el clic", "fdi": int(fdi), "escala": 1.0,
                            "oclusal": "normal de la arcada con el signo de la superficie del clic",
                            "vestibular": "contorno de la arcada frente al clic"}}


def espejar(pieza: dict, S: np.ndarray, fdi_origen: int) -> dict:
    """El contralateral: la pieza reflejada por la afín de la arcada registrada (det −1), caras dadas vuelta."""
    V = _transformar(S, pieza["V"])
    F = np.asarray(pieza["F"])[:, ::-1].copy()
    P = S[:3, :3] @ pieza["marco"]                              # el mesial reflejado ya apunta a mesial del otro lado
    out = {"V": V, "F": F, "marco": P, "origen": f"espejo de {fdi_origen}", "biblioteca": pieza.get("biblioteca"),
           "procedencia": {"metodo": "espejo registrado de la arcada (caso.espejo_de_arcada)", "de": int(fdi_origen)}}
    if "afin" in pieza:                                         # esculpida: el espejo lleva el mismo esculpido
        out["afin"], out["esculpida"] = S @ pieza["afin"], True
    return out


def espejo_por_punto(S: np.ndarray, punto) -> np.ndarray:
    """El espejo registrado corrido en paralelo hasta pasar por `punto` (la línea media dentaria que marca el técnico):
    misma orientación, sólo se traslada por su normal (el autovector de −1) para que el punto quede fijo en esa
    dirección. Para cuando la línea media dentaria no es la de la arcada (002: el espejo de la arcada deja el 21
    corrido el doble)."""
    val, vec = np.linalg.eig(S[:3, :3])
    w = np.real(vec[:, int(np.argmin(np.real(val)))])
    w /= np.linalg.norm(w)
    p = np.asarray(punto, float)
    d = -float((S[:3, :3] @ p + S[:3, 3] - p) @ w) / 2
    T = S.copy()
    T[:3, 3] += 2 * d * w
    return T


def movimiento(marco: np.ndarray, pivote, traslado_mm=(0, 0, 0), giro_grados: float = 0.0, escala: float = 1.0) -> np.ndarray:
    """La afín 4 × 4: traslado en (vestibular, mesial, oclusal) de la pieza, giro alrededor de su eje oclusal y escala
    uniforme, las dos alrededor de `pivote`."""
    if not 0.5 <= float(escala) <= 2.0:
        raise ValueError(f"escala ×{escala}: fuera de 0,5–2,0 no es un ajuste, es otra pieza.")
    z = marco[:, 2]
    g = np.radians(float(giro_grados))
    K = np.array([[0, -z[2], z[1]], [z[2], 0, -z[0]], [-z[1], z[0], 0]])
    Rg = np.eye(3) + np.sin(g) * K + (1 - np.cos(g)) * K @ K
    A = np.eye(4)
    A[:3, :3] = float(escala) * Rg
    c = np.asarray(pivote, float)
    A[:3, 3] = c - A[:3, :3] @ c + marco @ np.asarray(traslado_mm, float)
    return A


def mover(piezas: dict, fdi: int, A: np.ndarray, S: np.ndarray | None = None, cadena: bool = False) -> list[int]:
    """Aplica A a la pieza; con `S` (simetría) al contralateral S·A·S⁻¹; con `cadena`, A a todas. Devuelve las movidas."""
    movidas = list(piezas) if cadena else [fdi]
    for f in movidas:
        piezas[f]["V"] = _transformar(A, piezas[f]["V"])
        piezas[f]["marco"] = _orto(A[:3, :3] @ piezas[f]["marco"])
        if "afin" in piezas[f]:
            piezas[f]["afin"] = A @ piezas[f]["afin"]
    c = contralateral(fdi)
    if S is not None and not cadena and c in piezas:
        B = S @ A @ np.linalg.inv(S)
        piezas[c]["V"] = _transformar(B, piezas[c]["V"])
        piezas[c]["marco"] = _orto(B[:3, :3] @ piezas[c]["marco"])
        if "afin" in piezas[c]:
            piezas[c]["afin"] = B @ piezas[c]["afin"]
        movidas.append(c)
    return movidas


MODOS_PINCEL = ("agregar", "quitar", "alisar")


def _normales(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    import trimesh
    return np.asarray(trimesh.Trimesh(V, F, process=False).vertex_normals, float)


def esculpir(pieza: dict, fdi: int, punto, modo: str, radio_mm: float, fuerza_mm: float) -> int:
    """Un toque de pincel en `punto`: agregar/quitar mueven por la normal hasta `fuerza_mm` en el centro, alisar lleva
    hacia el promedio de los vecinos (ahí la fuerza es la fracción del camino, 0–1, en el centro); la caída es (1 − (d/r)²)², cero desde el radio. Sólo los vértices que miran
    hacia el mismo lado que el más cercano al toque. Devuelve cuántos vértices se movieron."""
    if modo not in MODOS_PINCEL:
        raise ValueError(f"pincel «{modo}» desconocido: {', '.join(MODOS_PINCEL)}.")
    if not (radio_mm > 0 and fuerza_mm > 0):
        raise ValueError("el pincel necesita radio y fuerza mayores que cero.")
    V, F = np.asarray(pieza["V"], float), np.asarray(pieza["F"])
    N = _normales(V, F)
    p = np.asarray(punto, float)
    d = np.linalg.norm(V - p, axis=1)
    n0 = N[int(np.argmin(d))]
    w = np.where((d < radio_mm) & (N @ n0 > 0), (1 - (d / radio_mm) ** 2) ** 2, 0.0)
    m = w > 0
    if not m.any():
        return 0
    if "afin" not in pieza:                      # la afín de antes del primer toque: desde acá se guarda el esculpido
        T, res = afin_de_biblioteca(pieza, fdi, pieza.get("biblioteca"))
        if res > RESIDUO_MAX_MM:
            raise ValueError(f"la pieza {fdi} no es una afín de su biblioteca ({res:.1e} mm): no se puede seguir su esculpido.")
        pieza["afin"] = T
    V2 = V.copy()
    if modo == "alisar":
        suma = np.zeros_like(V)
        cuenta = np.zeros(len(V))
        for i, j in ((0, 1), (1, 2), (2, 0)):
            np.add.at(suma, F[:, i], V[F[:, j]])
            np.add.at(cuenta, F[:, i], 1)
        prom = suma / np.maximum(cuenta, 1)[:, None]
        k = np.clip(w * fuerza_mm, 0, 1)[:, None]
        V2[m] = V[m] + k[m] * (prom[m] - V[m])
    else:
        sg = 1.0 if modo == "agregar" else -1.0
        V2[m] = V[m] + sg * fuerza_mm * w[m, None] * N[m]
    pieza["V"] = V2
    pieza["esculpida"] = True
    return int(m.sum())


def _orto(P: np.ndarray) -> np.ndarray:
    u, _, vt = np.linalg.svd(P)
    return u @ vt


def medir(piezas: dict, V_arc, F_arc, antagonista=None) -> dict:
    """Por pieza: lo que agrega sobre el escaneo, si se mete en el antagonista y si es estanca."""
    import trimesh
    from distancia import mas_cercano as closest_point      # exacto, con el árbol de cajas del núcleo Rust si está
    arc = trimesh.Trimesh(np.asarray(V_arc, float), np.asarray(F_arc), process=False)
    ant = None if antagonista is None else trimesh.Trimesh(np.asarray(antagonista[0], float),
                                                           np.asarray(antagonista[1]), process=False)
    out, avisos = {}, []
    for f, p in sorted(piezas.items()):
        m = trimesh.Trimesh(p["V"], p["F"], process=False)
        q, d, tri = closest_point(arc, p["V"])
        signo = np.sign(((p["V"] - q) * arc.face_normals[tri]).sum(1))
        agrega = float(max(0.0, (signo * d).max()))
        r = {"estanca": bool(m.is_watertight), "agrega_max_mm": round(agrega, 3), "origen": p["origen"]}
        if ant is not None:
            qa, da, ta = closest_point(ant, p["V"])
            # del lado de adentro del antagonista y cerca (el escaneo es abierto: lejos, el signo no dice nada)
            dentro = (((p["V"] - qa) * ant.face_normals[ta]).sum(1) < 0) & (da < 3.0)
            r["penetra_antagonista_mm"] = round(float(da[dentro].max()) if dentro.any() else 0.0, 3)
            if r["penetra_antagonista_mm"] > 0:
                avisos.append(f"{f}: se mete {r['penetra_antagonista_mm']:.2f} mm en el antagonista; en boca el mock-up "
                              f"no cierra ahí. Bajarla o achicarla.")
        if not r["estanca"]:
            avisos.append(f"{f}: la pieza no es estanca; el modelo para imprimir no la puede unir.")
        out[f] = r
    cont = contactos(piezas)
    for c in cont:
        if c["se_pisan_mm"] > 0:
            f, g = c["piezas"]
            avisos.append(f"{f} y {g} se pisan {c['se_pisan_mm']:.2f} mm: no entran en el espacio así; achicar, girar o "
                          f"correr una de las dos.")
    return {"piezas": out, "contactos": cont, "avisos": avisos}


# ── GUARDAR Y ABRIR ──────────────────────────────────────────────────────────────────────────────────────────────────
# Cada pieza es una afín de su diente de biblioteca (colocar = rígida, espejar = reflexión, mover = rígida + escala):
# se guarda esa afín (4 × 4) y no la malla. Se recupera por mínimos cuadrados sobre los vértices, que son los mismos y
# en el mismo orden; el residuo se guarda y se exige ~0 (si no, la pieza no es una afín de la biblioteca y no se guarda).
RESIDUO_MAX_MM = 1e-6


def de_biblioteca(pieza: dict, fdi: int) -> int:
    """De qué diente de biblioteca salió: el suyo, o el de la pieza que se espejó."""
    return int(pieza.get("procedencia", {}).get("de", fdi)) if str(pieza.get("origen", "")).startswith("espejo") else int(fdi)


def afin_de_biblioteca(pieza: dict, fdi: int, biblioteca: str | None = None) -> tuple[np.ndarray, float]:
    from colocar_corona import BIBLIOTECA, cargar
    V_l, _ = cargar(de_biblioteca(pieza, fdi), biblioteca or BIBLIOTECA)
    V = np.asarray(pieza["V"], float)
    if len(V) != len(V_l):
        raise ValueError(f"la pieza {fdi} no tiene los vértices de su diente de biblioteca: no se puede guardar como afín.")
    H = np.c_[V_l, np.ones(len(V_l))]
    X, *_ = np.linalg.lstsq(H, V, rcond=None)
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = X[:3].T, X[3]
    return T, float(np.abs(H @ X - V).max())


def documento(piezas: dict, malla: dict, biblioteca: str | None = None, linea_media=None) -> dict:
    """El encerado para guardar: la arcada (ruta y sha256) y, por pieza, su afín desde la biblioteca."""
    from colocar_corona import BIBLIOTECA
    out = []
    from colocar_corona import cargar
    for f, p in sorted(piezas.items()):
        esc = None
        if "afin" in p:                          # esculpida: su afín y lo que se movió cada vértice, en la biblioteca
            T = np.asarray(p["afin"], float)
            V_l = np.asarray(cargar(de_biblioteca(p, f), biblioteca or BIBLIOTECA)[0], float)
            D = _transformar(np.linalg.inv(T), np.asarray(p["V"], float)) - V_l
            idx = np.nonzero(np.abs(D).max(1) > 1e-12)[0]
            esc = {"indices": idx.tolist(), "desplazamiento_mm": D[idx].tolist()}
            Dr = np.zeros_like(V_l)
            Dr[idx] = D[idx]
            res = float(np.abs(_transformar(T, V_l + Dr) - p["V"]).max())
        else:
            T, res = afin_de_biblioteca(p, f, biblioteca)
        if res > RESIDUO_MAX_MM:
            raise ValueError(f"la pieza {f} se aparta {res:.2e} mm de una afín de su biblioteca: no se guarda.")
        q = {"fdi": int(f), "biblioteca_fdi": de_biblioteca(p, f), "origen": p["origen"], "afin": T.tolist(),
             "marco": np.asarray(p["marco"]).tolist(), "residuo_mm": res}
        if esc is not None:
            q["esculpido"] = esc
        out.append(q)
    return {"formato": "encerado_dentalcore", "version": 1, "arcada": malla,
            "linea_media": None if linea_media is None else np.asarray(linea_media, float).tolist(),
            "biblioteca": os.path.relpath(os.path.abspath(biblioteca or BIBLIOTECA)), "piezas": out}


def restaurar(doc: dict, biblioteca: str | None = None) -> dict:
    """Las piezas de un documento: cada una, su diente de biblioteca por su afín (con reflexión, las caras dadas vuelta)."""
    from colocar_corona import BIBLIOTECA, cargar
    if doc.get("formato") != "encerado_dentalcore":
        raise ValueError("no es un documento de encerado.")
    piezas = {}
    for q in doc["piezas"]:
        V_l, F = cargar(int(q.get("biblioteca_fdi", q["fdi"])), biblioteca or BIBLIOTECA)
        T = np.asarray(q["afin"], float)
        F = np.asarray(F)
        if np.linalg.det(T[:3, :3]) < 0:
            F = F[:, ::-1].copy()
        V_l = np.asarray(V_l, float).copy()
        esc = q.get("esculpido")
        if esc:
            V_l[np.asarray(esc["indices"], int)] += np.asarray(esc["desplazamiento_mm"], float)
        p = {"V": _transformar(T, V_l), "F": F, "marco": np.asarray(q["marco"], float), "biblioteca": biblioteca,
             "origen": q["origen"], "procedencia": {"metodo": "abierto de un documento de encerado",
                                                    "de": int(q.get("biblioteca_fdi", q["fdi"]))}}
        if esc:
            p["afin"], p["esculpida"] = T, True
        piezas[int(q["fdi"])] = p
    return piezas
