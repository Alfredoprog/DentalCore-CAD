"""EL ANIDADO EN EL DISCO: dónde va cada pieza del caso en el disco de fresado.

Cada pieza ya viene en su marco de fresado (`exportar_caso.datos_cam`: el eje de inserción en +Z, apoyada en el origen).
Lo que falta para el CAM es ubicarlas en el disco: que entren todas, separadas lo que pide la fresa (más el conector de
sostén), sin salirse del borde y sin pasar el alto del disco. Esto las ubica; las cotas (diámetro y alto del disco,
separación) son del laboratorio, con `fuente`.

Cómo. La huella de cada pieza es su proyección sobre el plano del disco (se rasteriza cada triángulo: una pieza con
forma de C, como un puente curvo, deja su hueco libre). Se prueban `giros` orientaciones alrededor de +Z (el eje de
fresado no se toca: girar en el plano no cambia desde dónde se fresa). Para cada una, los lugares donde entra son los
que la huella dilatada por la separación no pisa nada ocupado (el afuera del disco cuenta como ocupado): una
correlación por FFT. Se elige el más abajo y a la izquierda (el relleno de abajo hacia arriba deja el resto del disco
entero) y se van poniendo de la más grande a la más chica.

Lo que se informa es lo MEDIDO después de ubicar, no la cota: la separación mínima real entre huellas y al borde (en el
plano, sobre los vértices). Se verifica contra cilindros de radio conocido (`pruebas/anidado.py`).
"""
from __future__ import annotations

import numpy as np


def _huella(V2: np.ndarray, F: np.ndarray, paso: float) -> tuple[np.ndarray, np.ndarray]:
    """La proyección de la malla (vértices 2D) rasterizada a `paso`: (máscara, esquina en mm)."""
    lo = V2.min(0) - paso
    n = np.ceil((V2.max(0) + paso - lo) / paso).astype(int) + 1
    M = np.zeros(tuple(n), bool)
    P = (V2 - lo) / paso
    T = P[np.asarray(F)]
    # los triángulos más grandes que una celda: los centros de celda de su caja que caen adentro (baricéntricas); los
    # chicos (casi todos en un escaneo) quedan cubiertos por sus vértices, que se marcan abajo
    grande = (np.ptp(T, axis=1) > 1.0).any(1)
    for t in T[grande]:
        a, b, c = t
        x0, y0 = np.floor(t.min(0)).astype(int)
        x1, y1 = np.ceil(t.max(0)).astype(int)
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1), indexing="ij")
        q = np.stack([gx.ravel(), gy.ravel()], 1).astype(float)
        v0, v1 = b - a, c - a
        den = v0[0] * v1[1] - v0[1] * v1[0]
        if abs(den) < 1e-12:
            continue
        w = q - a
        s = (w[:, 0] * v1[1] - w[:, 1] * v1[0]) / den
        r = (v0[0] * w[:, 1] - v0[1] * w[:, 0]) / den
        k = (s >= -1e-9) & (r >= -1e-9) & (s + r <= 1 + 1e-9)
        ii, jj = q[k, 0].astype(int), q[k, 1].astype(int)
        ok = (ii >= 0) & (ii < n[0]) & (jj >= 0) & (jj < n[1])
        M[ii[ok], jj[ok]] = True
    # los vértices también (triángulos más chicos que una celda)
    ij = np.clip(np.rint(P).astype(int), 0, n - 1)
    M[ij[:, 0], ij[:, 1]] = True
    # entre vértices de triángulos chicos puede quedar una celda suelta: el cierre la tapa, y un hueco encerrado se llena
    # (a favor de ocupar: nada se anida adentro de una pieza)
    from scipy import ndimage
    M = ndimage.binary_fill_holes(ndimage.binary_closing(M, iterations=1, border_value=0))
    return M, lo


def _rot(g: float) -> np.ndarray:
    c, s = np.cos(np.radians(g)), np.sin(np.radians(g))
    return np.array([[c, -s], [s, c]])


def anidar(piezas: list[dict], diametro_mm: float, alto_mm: float, separacion_mm: float, fuente: str,
           paso_mm: float = 0.25, giros: int = 12) -> dict:
    """`piezas`: [{"nombre", "V" (N×3 en su marco de fresado: eje en +Z), "F"}]. Devuelve dónde va cada una en el disco
    (centro del disco en el origen), las que no entran y lo medido."""
    from scipy import ndimage
    from scipy.signal import fftconvolve
    from scipy.spatial import cKDTree

    if not str(fuente or "").strip():
        raise ValueError("el disco y la separación no declaran de dónde salen: el diámetro y el alto son los del disco "
                         "que se va a usar, y la separación es la fresa más el conector. Sin fuente no se anida.")
    if not (10.0 <= diametro_mm <= 200.0) or not (3.0 <= alto_mm <= 50.0):
        raise ValueError(f"disco de Ø{diametro_mm} × {alto_mm} mm: fuera de rango (Ø 10 a 200, alto 3 a 50).")
    if not (0.0 < separacion_mm <= 10.0):
        raise ValueError(f"separación de {separacion_mm} mm: fuera de rango (más de 0 y hasta 10).")
    if not piezas:
        raise ValueError("no hay piezas que anidar.")
    if not (1 <= giros <= 72):
        raise ValueError("los giros a probar van de 1 a 72.")

    R = diametro_mm / 2
    n = int(np.ceil(diametro_mm / paso_mm)) + 1
    ejes = (np.arange(n) * paso_mm) - R                  # centros de celda, el centro del disco en 0
    GX, GY = np.meshgrid(ejes, ejes, indexing="ij")
    ocupado = np.hypot(GX, GY) > R                         # el afuera del disco
    sep_c = separacion_mm / paso_mm

    orden = sorted(range(len(piezas)), key=lambda i: -float(np.ptp(np.asarray(piezas[i]["V"])[:, 0]) *
                                                              np.ptp(np.asarray(piezas[i]["V"])[:, 1])))
    puestas, no_entran, avisos = [], [], []
    for i in orden:
        p = piezas[i]
        V = np.asarray(p["V"], float)
        alto = float(np.ptp(V[:, 2]))
        if alto > alto_mm:
            no_entran.append({"nombre": p["nombre"], "motivo": f"mide {alto:.2f} mm de alto y el disco {alto_mm}"})
            continue
        c2 = (V[:, :2].min(0) + V[:, :2].max(0)) / 2
        mejor = None
        for k in range(giros):
            g = 360.0 * k / giros
            V2 = (V[:, :2] - c2) @ _rot(g).T
            M, lo = _huella(V2, p["F"], paso_mm)
            # la huella con su separación: dilatada por distancia (el redondeo a la celda va a favor de separar más)
            pad = int(np.ceil(sep_c)) + 1
            Mp = np.pad(M, pad)
            nucleo = ndimage.distance_transform_edt(~Mp) <= sep_c
            lo_p = lo - pad * paso_mm
            # dónde entra: la correlación del núcleo con lo ocupado tiene que dar 0 (el núcleo se da vuelta: convolución)
            choque = fftconvolve(ocupado.astype(np.float32), nucleo[::-1, ::-1].astype(np.float32), mode="valid")
            libre = choque < 0.5
            if not libre.any():
                continue
            # el lugar más abajo y a la izquierda: la fila (y) más chica, después la x
            ii, jj = np.nonzero(libre)
            sel = np.lexsort((ii, jj))[0]
            a0, b0 = int(ii[sel]), int(jj[sel])
            puntaje = (b0, a0)
            if mejor is None or puntaje < mejor[0]:
                mejor = (puntaje, g, a0, b0, Mp, lo_p, nucleo)
        if mejor is None:
            no_entran.append({"nombre": p["nombre"], "motivo": "no queda lugar en el disco con esa separación"})
            continue
        _, g, a0, b0, Mp, lo_p, _ = mejor
        ocupado[a0:a0 + Mp.shape[0], b0:b0 + Mp.shape[1]] |= Mp
        # de la celda al mm: la celda (0, 0) de la huella cae en la (a0, b0) del disco
        desplaz = np.array([ejes[a0], ejes[b0]]) - lo_p
        Rm = _rot(g)
        T = np.eye(4)
        T[:2, :2] = Rm
        T[:2, 3] = desplaz - Rm @ c2
        puestas.append({"nombre": p["nombre"], "giro_grados": round(g, 3), "centro_mm": [round(float(x), 3) for x in desplaz],
                        "alto_mm": round(alto, 3), "matriz_al_disco": T.tolist(), "_i": i})

    # LO MEDIDO: la separación real entre piezas y al borde, sobre los vértices llevados al disco
    sep_min, borde_min = None, None
    xy = {}
    for q in puestas:
        V = np.asarray(piezas[q["_i"]]["V"], float)
        T = np.asarray(q["matriz_al_disco"])
        xy[q["nombre"]] = V[:, :2] @ T[:2, :2].T + T[:2, 3]
    for k, a in enumerate(puestas):
        A = xy[a["nombre"]]
        bm = float(R - np.hypot(A[:, 0], A[:, 1]).max())
        borde_min = bm if borde_min is None else min(borde_min, bm)
        arbol = cKDTree(A)
        for b in puestas[k + 1:]:
            d = float(arbol.query(xy[b["nombre"]])[0].min())
            sep_min = d if sep_min is None else min(sep_min, d)
    for q in puestas:
        q.pop("_i")
    if no_entran:
        avisos.append(f"{len(no_entran)} pieza(s) no entran en este disco: " +
                      "; ".join(f"{x['nombre']} ({x['motivo']})" for x in no_entran) + ". Van en otro disco.")
    # la medida contra la cota: la rasterización redondea a favor, pero si una huella se escapó (un triángulo más chico
    # que la celda) se ve acá
    if sep_min is not None and sep_min < separacion_mm - paso_mm:
        avisos.append(f"entre dos piezas quedan {sep_min:.2f} mm y se pidieron {separacion_mm}: revisar el anidado.")
    if borde_min is not None and borde_min < separacion_mm - paso_mm:
        avisos.append(f"una pieza queda a {borde_min:.2f} mm del borde del disco y se pidieron {separacion_mm}.")
    return {"aprueba": not avisos, "avisos": avisos, "puestas": puestas, "no_entran": no_entran,
            "disco": {"diametro_mm": diametro_mm, "alto_mm": alto_mm, "fuente": fuente},
            "separacion_mm": separacion_mm,
            "medido": {"separacion_min_mm": None if sep_min is None else round(sep_min, 3),
                       "al_borde_min_mm": None if borde_min is None else round(borde_min, 3),
                       "paso_mm": paso_mm, "giros": giros}}


def conectores(piezas: list[dict], diametro_disco_mm: float, cantidad: int, diametro_mm: float, largo_mm: float,
               fuente: str) -> dict:
    """LOS CONECTORES DE SOSTÉN: los palitos que unen cada pieza ya puesta en el disco con el material que queda alrededor.

    `piezas`: [{"nombre", "V" (en el disco: el eje de fresado en +Z), "F"}]. Cada conector es un cilindro horizontal de
    `diametro_mm` que sale de la pieza a la altura de su mayor contorno y se mete `largo_mm` en el hueco que deja la fresa
    (la separación del anidado); adentro de la pieza entra medio diámetro, para que la unión no sea un punto.

    Dónde. La altura: la del corte horizontal de mayor área (el ecuador), buscada en la mitad del medio de la pieza —ni en
    el margen, que va abajo en el marco de fresado y es lo que no se puede tocar al cortar el conector, ni en la cara
    oclusal, que lleva los contactos—. La dirección: repartidos en ángulos iguales y empezando PERPENDICULAR al eje largo
    de la huella (con dos, quedan uno de cada lado y no sobre los contactos proximales: en un puente, vestibular y
    lingual). El diámetro, la cantidad y el largo son del laboratorio (de su fresadora y su material), con `fuente`.

    Lo que se informa es lo medido: cuánto queda libre de cada conector hasta otra pieza y hasta el borde del disco."""
    from scipy.spatial import ConvexHull, cKDTree

    if not str(fuente or "").strip():
        raise ValueError("los conectores no declaran de dónde salen: el diámetro, la cantidad y el largo son los de la "
                         "fresadora y el material del laboratorio. Sin fuente no se ponen.")
    if not (1 <= int(cantidad) <= 8):
        raise ValueError(f"{cantidad} conectores por pieza: fuera de rango (1 a 8).")
    if not (0.5 <= diametro_mm <= 5.0):
        raise ValueError(f"conector de Ø{diametro_mm} mm: fuera de rango (0,5 a 5).")
    if not (0.2 <= largo_mm <= 10.0):
        raise ValueError(f"conector de {largo_mm} mm de largo: fuera de rango (0,2 a 10).")
    import trimesh

    R = diametro_disco_mm / 2
    xy = {p["nombre"]: np.asarray(p["V"], float)[:, :2] for p in piezas}
    arboles = {k: cKDTree(v) for k, v in xy.items()}
    salida, mallas, avisos = [], [], []
    libre_min, borde_min = None, None
    for p in piezas:
        V = np.asarray(p["V"], float)
        z0, z1 = float(V[:, 2].min()), float(V[:, 2].max())
        h = z1 - z0
        # el ecuador: el corte de mayor área en la mitad del medio (cortes de 0,3 mm cada 0,2: con el grueso del conector, varios cortes verían el mismo ecuador y ganaría el primero)
        malla = trimesh.Trimesh(V, np.asarray(p["F"]), process=False)

        def corte(z_):
            """El contorno de la pieza a la altura z_: el corte de la malla por el plano (no los vértices, que en una malla
            gruesa pueden no caer cerca), con puntos cada 0,1 mm sobre cada tramo."""
            sg = trimesh.intersections.mesh_plane(malla, [0, 0, 1.0], [0, 0, z_])
            if not len(sg):
                return np.zeros((0, 2))
            n_ = np.maximum(1, np.ceil(np.linalg.norm(sg[:, 1] - sg[:, 0], axis=1) / 0.1).astype(int))
            return np.vstack([sg[i, 0, :2] + np.linspace(0, 1, n_[i] + 1)[:, None] * (sg[i, 1, :2] - sg[i, 0, :2])
                              for i in range(len(sg))])

        mejor_z, mejor_a = None, -1.0
        for zc in np.arange(z0 + 0.25 * h, z0 + 0.75 * h + 1e-9, 0.2):
            P = corte(float(zc))
            if len(P) < 3:
                continue
            try:
                a_ = float(ConvexHull(P).volume)
            except Exception:  # puntos colineales: ese corte no sirve
                continue
            if a_ > mejor_a:
                mejor_z, mejor_a = float(zc), a_
        if mejor_z is None:
            avisos.append(f"{p['nombre']}: no se encontró dónde poner el conector (la pieza es demasiado baja o plana).")
            continue
        # el anillo donde apoya el conector: cortes cada 0,1 mm en la franja que toca el cilindro (± medio diámetro)
        anillo = np.vstack([corte(mejor_z + dz) for dz in np.linspace(-diametro_mm / 2, diametro_mm / 2,
                                                                         int(np.ceil(diametro_mm / 0.1)) + 1)])
        c = (anillo.min(0) + anillo.max(0)) / 2
        # el eje largo de la huella (componente principal); el primer conector va perpendicular
        Q = V[:, :2] - V[:, :2].mean(0)
        w, U = np.linalg.eigh(Q.T @ Q)
        largo_dir = U[:, -1]
        g0 = np.arctan2(largo_dir[1], largo_dir[0]) + np.pi / 2
        lista = []
        for k in range(int(cantidad)):
            g = g0 + 2 * np.pi * k / int(cantidad)
            u = np.array([np.cos(g), np.sin(g)])
            n_ = np.array([-u[1], u[0]])
            rel = anillo - c
            # los puntos de la pieza dentro de la franja del conector: el más afuera sobre la dirección es la superficie
            franja = (np.abs(rel @ n_) <= diametro_mm / 2) & (rel @ u > 0)
            if not franja.any():
                avisos.append(f"{p['nombre']}: el conector {k + 1} no encuentra la pared de la pieza.")
                continue
            sup = float((rel[franja] @ u).max())
            ini = c + (sup - diametro_mm / 2) * u
            fin = c + (sup + largo_mm) * u
            # lo medido: lo libre hasta otra pieza (el tubo del conector contra sus vértices) y hasta el borde
            # en el plano el conector es un rectángulo de Ø × largo: lo libre hasta los vértices de las otras piezas
            # (negativo = se mete); sólo los vértices cercanos
            L_ = float(np.linalg.norm(fin - ini))
            medio = (ini + fin) / 2
            libre = None
            for otro, arbol in arboles.items():
                if otro == p["nombre"]:
                    continue
                cerca = arbol.query_ball_point(medio, L_ / 2 + diametro_mm + 20.0)
                if not cerca:
                    continue
                rel_o = xy[otro][cerca] - medio
                qx = np.abs(rel_o @ u) - L_ / 2
                qy = np.abs(rel_o @ n_) - diametro_mm / 2
                sd = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
                # lo que está en la franja del conector se mide a lo largo de él: cuánto falta (o sobra) hasta la punta
                # —lo que habría que acortarlo—; lo de afuera de la franja, por su distancia al rectángulo
                t_ = rel_o @ u + L_ / 2
                franja_o = (qy <= 0) & (t_ >= 0)
                sd[franja_o] = t_[franja_o] - L_
                d = float(sd.min())
                libre = d if libre is None else min(libre, d)
            borde = float(R - np.hypot(*fin) - diametro_mm / 2)
            libre_min = libre if libre is not None and (libre_min is None or libre < libre_min) else libre_min
            borde_min = borde if borde_min is None else min(borde_min, borde)
            a3, b3 = np.r_[ini, mejor_z], np.r_[fin, mejor_z]
            mallas.append(trimesh.creation.cylinder(radius=diametro_mm / 2, segment=[a3, b3], sections=24))
            lista.append({"desde": [round(float(x), 3) for x in a3], "hasta": [round(float(x), 3) for x in b3],
                          "largo_afuera_mm": round(float(largo_mm), 3),
                          "libre_a_otra_pieza_mm": None if libre is None else round(libre, 3),
                          "al_borde_mm": round(borde, 3)})
            if libre is not None and libre < 0:
                avisos.append(f"{p['nombre']}: el conector {k + 1} se mete {-libre:.2f} mm en otra pieza (acortarlo o "
                              "separar más las piezas).")
            if borde < 0:
                avisos.append(f"{p['nombre']}: el conector {k + 1} sale {-borde:.2f} mm del disco.")
        salida.append({"nombre": p["nombre"], "altura_mm": round(mejor_z - z0, 3), "conectores": lista})
    if mallas:
        m = trimesh.util.concatenate(mallas)
        Vc, Fc = np.asarray(m.vertices), np.asarray(m.faces)
    else:
        Vc, Fc = np.zeros((0, 3)), np.zeros((0, 3), int)
    return {"aprueba": not avisos, "avisos": avisos, "piezas": salida, "vertices": Vc, "caras": Fc,
            "cotas": {"cantidad": int(cantidad), "diametro_mm": diametro_mm, "largo_mm": largo_mm, "fuente": fuente},
            "medido": {"libre_min_mm": None if libre_min is None else round(libre_min, 3),
                       "al_borde_min_mm": None if borde_min is None else round(borde_min, 3)}}
