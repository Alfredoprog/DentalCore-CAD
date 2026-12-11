"""
EL ARNÉS: cada etapa del CAD contra el banco de preparaciones, con número y aceptación.

Cada caso del banco (`banco_virtual.py`) trae la respuesta: el margen exacto, el eje de inserción, la corona que
estaba ahí (el diente original) y el muñón. Acá cada etapa recibe las ENTRADAS verdaderas de su paso ―así un error
de la anterior no se le carga a ella― y su salida se mide contra la verdad:

    margen       linea_margen con 8 anclajes tomados del margen verdadero  → distancia a la curva verdadera (µm)
    eje          la oclusal que deduce la colocación (del antagonista)     → ángulo contra el eje de inserción
    colocación   colocar_por_eje (contactos, margen, antagonista)          → forma contra el diente original (mm)
    marco        caso.marco_pieza, armado dos veces (escaneo movido al azar) → invariancia (µm, grados) y orientación
    adaptación   adaptar_franja_cervical sobre la colocación por eje        → pared EXACTA al margen (µm)
    contactos    evaluar_oclusion con antagonista abierto (número de giro)  → contacto, penetración e islas: diseñada y original
    ajuste       ajustar_contactos.ajustar (antagonista + vecinos bloqueados) → lo mismo sobre la ajustada, más los vecinos
    intradós     voxelizar → recortar → ahuecar contra el muñón verdadero  → espaciador real contra el declarado (µm)

Las aceptaciones son las del plan (`Desktop/SAAS/DENTALCORE_CAD_BASE_SOLIDA.md` §4). Una etapa que no corre se
informa como tal, con el motivo: es un resultado, no un caso a saltear.

Todo se trabaja EN EL MARCO DE LA PIEZA (Z = eje de inserción), que es el contrato de la etapa 2. Los módulos de hoy
suponen «Z es oclusal»: dárselo en el marco mundial mediría esa suposición y no el algoritmo.

    .venv/bin/python Motor/medir_banco.py <banco/casos> [--solo 001_16,002_14] [--sin-intrados] [--paso 0.10]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent))
from scipy.spatial.transform import Rotation  # noqa: E402

from adaptar_corona import adaptar_franja_cervical, pared_al_margen  # noqa: E402
from ahuecar_corona import Material, ahuecar  # noqa: E402
from caso import marco_pieza  # noqa: E402
from colocar_corona import (CONTACTO_JUSTO, colocar_por_eje, contactos_vecinos,  # noqa: E402
                            oclusal_desde_antagonista, oclusal_desde_preparacion, piezas_disponibles)
from ajustar_contactos import (Objetivos, Politica, ajustar, bloquear_retenciones, distancia_al_muro,  # noqa: E402
                               hallazgos_de_signo)
from contactos import ALCANCE_MM, UmbralesOclusion, evaluar_oclusion, medir  # noqa: E402
from linea_margen import enganchar, linea_margen  # noqa: E402
from solido_corona import recortar_por_margen, voxelizar  # noqa: E402

# Aceptación por etapa, del plan. Donde el plan no fija número, no se inventa: queda None y se informa la medida.
ACEPTACION = {
    'marco': {'grados': 0.01, 'um': 1},
    'margen': {'media_um': 50, 'max_um': 200},
    'eje': {'grados': None},
    'colocacion': {'ancho_mm': 0.3},
    'adaptacion': {'max_um': 20},
    'intrados': {'error_um': 10},
}
# Valores DEL ARNÉS, no clínicos: a 0,10 mm de grilla el espaciador mínimo representable es ~0,15 mm (1,5 vóxeles),
# así que se declara 0,20 y se mide cuánto de eso queda de verdad. El espesor mínimo sólo tiene que pasar `verificar`.
MATERIAL = Material('arnés del banco', 0.20, 1.0, 'valores del arnés de medición, NO clínicos (ver medir_banco.py)')
UMBRALES = UmbralesOclusion(0.05, 0.15, 'valores del arnés de medición, NO clínicos')
ANCLAJES = 8
# Las distancias buscadas del ajuste: contacto justo, como `CONTACTO_JUSTO` de la colocación (el diente original del
# banco toca a su antagonista y a sus vecinos). La entrada antes de recortar es propia, a validar.
OBJETIVOS = Objetivos(0.0, 0.0, 0.05, 'arnés del banco: contacto justo (0 mm) al antagonista y a los vecinos; entrada '
                                      '0,05 mm propia, A VALIDAR — NO clínicos')
POLITICA = Politica('laboratorio')


def a_marco(M: np.ndarray, p: np.ndarray) -> np.ndarray:
    return np.asarray(p, float) @ M[:3, :3].T + M[:3, 3]


def malla_en_marco(ruta: Path, M: np.ndarray) -> trimesh.Trimesh:
    m = trimesh.load(ruta)          # fusionando vértices: el STL trae cada triángulo suelto
    return trimesh.Trimesh(a_marco(M, m.vertices), m.faces, process=False)


def densificar(p: np.ndarray, paso: float = 0.02, cerrada: bool = True) -> np.ndarray:
    q = np.vstack([p, p[:1]]) if cerrada else p
    out = []
    for a, b in zip(q[:-1], q[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / paso)))
        out.append(a + np.outer(np.arange(n) / n, b - a))
    return np.vstack(out)


def distancia_curvas(a: np.ndarray, b: np.ndarray, paso: float = 0.005) -> tuple[float, float]:
    """Media y máximo (mm) de la distancia simétrica entre dos curvas cerradas, densificadas a `paso` (la resolución
    de la medida es `paso`/2: a 0,02 eran 10 µm, una quinta parte de la aceptación del margen)."""
    da, db = densificar(a, paso), densificar(b, paso)
    ida, vuelta = cKDTree(db).query(da)[0], cKDTree(da).query(db)[0]
    return float(np.r_[ida, vuelta].mean()), float(max(ida.max(), vuelta.max()))


def huella(p: np.ndarray) -> tuple[float, float]:
    """Ancho menor y mayor de una nube en el plano XY (ejes principales, percentiles 1–99)."""
    xy = p[:, :2] - p[:, :2].mean(0)
    _, _, ejes = np.linalg.svd(xy[:: max(1, len(xy) // 5000)], full_matrices=False)
    a = sorted(float(np.ptp(np.percentile(xy @ e, [1, 99]))) for e in ejes)
    return a[0], a[1]


def oclusion(cv, cf, ant: trimesh.Trimesh, fdi: int) -> dict:
    """La oclusión de una corona contra el antagonista ABIERTO (número de giro sobre un parche local, etapa 9)."""
    try:
        o = evaluar_oclusion(cv, cf, ant.vertices, ant.faces, fdi, UMBRALES)
        return {k: o[k] for k in ('contacto_mm2', 'solapamiento_mm2', 'penetracion_max_mm', 'islas',
                                  'cerca_de_borde_mm2', 'signo_debil_mm2', 'aprueba')} | {'avisos': len(o['avisos'])}
    except Exception as e:  # noqa: BLE001
        return {'corre': False, 'motivo': str(e)[:200]}


def medir_caso(carpeta: Path, paso: float, intrados: bool) -> dict:
    v = json.load(open(carpeta / 'verdad.json'))
    fdi = int(v['origen']['fdi'])
    M = np.array(v['marco_mundo_a_pieza'])
    margen = a_marco(M, np.array(v['margen_mm']))
    arcada = malla_en_marco(carpeta / 'arcada_preparada.stl', M)
    ideal = malla_en_marco(carpeta / 'corona_ideal.stl', M)
    prep = malla_en_marco(carpeta / 'preparacion.stl', M)
    ant = malla_en_marco(carpeta / 'antagonista.stl', M)
    out: dict = {'caso': carpeta.name, 'fdi': fdi}

    # ── marco (etapa 2): el de la pieza, y que no dependa de cómo está puesto el escaneo ──────────────────────────
    # En coordenadas MUNDO: se arma, se mueve el escaneo entero al azar, se vuelve a armar, y se compara.
    t0 = time.time()
    vest = None
    try:
        mw = np.array(v['margen_mm'])
        aw, antw = trimesh.load(carpeta / 'arcada_preparada.stl'), trimesh.load(carpeta / 'antagonista.stl')
        mk = marco_pieza(fdi, mw, aw.vertices, aw.faces, antw.vertices)
        T = np.eye(4); T[:3, :3] = Rotation.random(random_state=int(carpeta.name[:3])).as_matrix()
        T[:3, 3] = (37., -81., 12.)
        mt = marco_pieza(fdi, a_marco(T, mw), a_marco(T, aw.vertices), aw.faces, a_marco(T, antw.vertices))
        esp = mk['mundo_a_pieza'] @ np.linalg.inv(T)
        giro = float(np.degrees(Rotation.from_matrix(mt['mundo_a_pieza'][:3, :3] @ esp[:3, :3].T).magnitude()))
        lejos = 1000 * float(np.linalg.norm(a_marco(mt['mundo_a_pieza'], a_marco(T, mw))
                                            - a_marco(mk['mundo_a_pieza'], mw), axis=1).max())
        lm = mk['comprobaciones'].get('mesial_hacia_linea_media', {})
        out['marco'] = {'invariancia_grados': giro, 'invariancia_um': lejos,
                        'z_contra_insercion_grados': round(float(np.degrees(np.arccos(np.clip(
                            mk['ejes']['oclusal'] @ M[2, :3], -1, 1)))), 1),
                        'mesial_confirma': lm.get('confirma'), 'a_la_linea_media_mm': lm.get('a_la_linea_media_mm'),
                        'antagonista_confirma': mk['comprobaciones'].get('antagonista_confirma_oclusal'),
                        'aprueba': bool(mk['aprueba'] and giro <= ACEPTACION['marco']['grados']
                                        and lejos <= ACEPTACION['marco']['um'])}
        # el vestibular del marco, llevado al marco del banco: es el que usa la colocación
        vest = M[:3, :3] @ mk['ejes']['vestibular']
    except Exception as e:  # noqa: BLE001
        out['marco'] = {'corre': False, 'motivo': str(e)[:300]}
    out['marco']['seg'] = round(time.time() - t0, 1)

    # ── margen ──────────────────────────────────────────────────────────────────────────────────────────────────
    t0 = time.time()
    try:
        clics = margen[np.linspace(0, len(margen), ANCLAJES, endpoint=False).astype(int)]
        idx, mov = enganchar(arcada.vertices, clics)
        lm = linea_margen(arcada.vertices, arcada.faces, idx)
        media, maximo = (1000 * x for x in distancia_curvas(lm.puntos, margen))
        a = ACEPTACION['margen']
        out['margen'] = {'media_um': round(media), 'max_um': round(maximo), 'anclajes': ANCLAJES,
                         'enganche_max_um': round(1000 * float(mov.max())),
                         'aprueba': media <= a['media_um'] and maximo <= a['max_um']}
    except Exception as e:  # noqa: BLE001 — la etapa que no corre es un resultado
        out['margen'] = {'corre': False, 'motivo': str(e)[:300]}
    out['margen']['seg'] = round(time.time() - t0, 1)

    # ── eje ─────────────────────────────────────────────────────────────────────────────────────────────────────
    ang = lambda v: round(float(np.degrees(np.arccos(np.clip(v[2], -1, 1)))), 1)  # noqa: E731
    ocl = oclusal_desde_antagonista(margen, ant.vertices)
    out['eje'] = {'grados': ang(ocl), 'grados_desde_preparacion': ang(oclusal_desde_preparacion(margen, arcada.vertices)),
                  'nota': 'normal del plano del margen, con el signo del antagonista (el que usa el servidor) o del '
                          'muñón; no hay módulo de eje de inserción todavía (etapa 4)'}

    # la oclusión del diente ORIGINAL: la referencia de los contactos, y se mide aunque las etapas siguientes fallen
    t0 = time.time()
    out['contactos'] = {'nota': 'número de giro sobre parche local', 'original': oclusion(ideal.vertices, ideal.faces, ant, fdi)}
    out['contactos']['seg'] = round(time.time() - t0, 1)

    # ── colocación ──────────────────────────────────────────────────────────────────────────────────────────────
    t0 = time.time()
    corona_ideal = ideal.vertices[altura_sobre_margen(ideal.vertices, margen) > 0.5]
    if vest is None:     # sin marco de la etapa 2: del centro de la arcada hacia la pieza (viene girado en molares)
        vest = -arcada.vertices.mean(0); vest[2] = 0
    if fdi not in piezas_disponibles():
        out['colocacion'] = {'corre': False, 'motivo': f'la biblioteca no tiene la pieza {fdi}'}
        return out
    try:
        # en el marco de la pieza la oclusal verdadera es +Z: se le da esa y no la deducida, para medir la colocación
        # y no el eje (que ya se midió arriba). MD por los contactos de los vecinos, VL por el margen, OG por el
        # antagonista (etapa 7).
        con = contactos_vecinos(arcada.vertices, arcada.faces, margen, fdi, np.array([0, 0, 1.0]), vest)
        col = colocar_por_eje(fdi, margen, np.array([0, 0, 1.0]), con['ejes']['vestibular'], CONTACTO_JUSTO,
                              contactos=con, antagonista=ant.vertices)
        cm = trimesh.Trimesh(col.vertices, col.caras, process=False)
        d = trimesh.proximity.closest_point(cm, corona_ideal[:: max(1, len(corona_ideal) // 4000)])[1]
        ai, bi = huella(corona_ideal)
        ac, bc = huella(col.vertices[col.vertices[:, 2] > margen[:, 2].mean() + 0.5])
        alto_c = float(col.vertices[:, 2].max() - margen[:, 2].mean())
        alto_i = float(corona_ideal[:, 2].max() - margen[:, 2].mean())
        tol = ACEPTACION['colocacion']['ancho_mm']
        out['colocacion'] = {
            'escala': round(col.escala, 3), 'escalas': col.escalas,
            'contactos': con['confianza'], 'giro_grados': con['giro_grados'],
            'superficie_media_mm': round(float(d.mean()), 2), 'superficie_p95_mm': round(float(np.percentile(d, 95)), 2),
            'ancho_menor_mm': [round(ac, 2), round(ai, 2)], 'ancho_mayor_mm': [round(bc, 2), round(bi, 2)],
            'alto_mm': [round(alto_c, 2), round(alto_i, 2)],
            'aprueba': abs(ac - ai) <= tol and abs(bc - bi) <= tol,
            'avisos': col.procedencia.get('avisos'),
            'nota': 'pares [colocada, original]'}
    except Exception as e:  # noqa: BLE001
        out['colocacion'] = {'corre': False, 'motivo': str(e)[:300]}
        return out
    out['colocacion']['seg'] = round(time.time() - t0, 1)

    # ── adaptación ──────────────────────────────────────────────────────────────────────────────────────────────
    # Sobre la colocación REAL (con la escala por eje ya no hace falta el oráculo), medida con la pared EXACTA a la
    # altura del margen (`pared_al_margen`): la medida vieja miraba 0,6 mm por encima, donde la pared ya se abre, y
    # sobre el diente original contra su propio margen daba 610–3004 µm.
    t0 = time.time()
    try:
        ad = adaptar_franja_cervical(col.vertices, col.caras, margen)
        pm_ = pared_al_margen(ad.vertices, ad.caras, margen)
        mx = 1000 * pm_['max_mm']
        out['adaptacion'] = {'max_um': round(mx), 'media_um': round(1000 * pm_['media_mm']),
                             'p95_um': round(1000 * pm_['p95_mm']), 'sin_pared': pm_['sin_pared'],
                             'oclusal_movido_um': round(1000 * ad.desplazamiento_oclusal_mm, 1),
                             'aprueba': mx <= ACEPTACION['adaptacion']['max_um']}
    except Exception as e:  # noqa: BLE001
        out['adaptacion'] = {'corre': False, 'motivo': str(e)[:300]}
        return out
    out['adaptacion']['seg'] = round(time.time() - t0, 1)

    # ── contactos: la diseñada contra el antagonista, al lado del original ──────────────────────────────────────
    t0 = time.time()
    out['contactos']['disenada'] = oclusion(ad.vertices, ad.caras, ant, fdi)
    out['contactos']['oclusion_corre'] = out['contactos']['disenada'].get('corre', True)
    out['contactos']['aprueba'] = out['contactos']['disenada'].get('aprueba')
    out['contactos']['seg'] = round(out['contactos']['seg'] + time.time() - t0, 1)

    # ── ajuste (resto de la etapa 9): antagonista + vecinos bloqueados en retenciones ───────────────────────────
    t0 = time.time()
    try:
        m_md = np.asarray(con['ejes']['mesial'], float)
        vec = vecinos_banco(arcada, prep, ideal, margen, m_md)
        aj = ajustar(ad.vertices, ad.caras, margen, OBJETIVOS, antagonista=(ant.vertices, ant.faces),
                     vecinos={k: (arcada.vertices, f, h) for k, (f, h) in vec.items()}, politica=POLITICA)
        out['contactos']['ajustada'] = oclusion(aj.vertices, aj.caras, ant, fdi)
        prox = {}
        for k, (f, h) in vec.items():
            muro = _muro_banco(arcada.vertices, f, h, margen, (ideal.vertices, ad.vertices))
            prox[k] = {q: interproximal(cv, cf, arcada.vertices, f, margen, muro) for q, (cv, cf) in
                       (('original', (ideal.vertices, ideal.faces)), ('disenada', (ad.vertices, ad.caras)),
                        ('ajustada', (aj.vertices, aj.caras)))}
        sig = hallazgos_de_signo(out['contactos']['ajustada'], 'antagonista', POLITICA) \
            if out['contactos']['ajustada'].get('corre', True) else []
        hz = aj.hallazgos + sig
        out['ajuste'] = {'medidas': aj.medidas, 'vecinos': prox, 'vecinos_hallados': sorted(vec),
                         'hallazgos': [{k: h[k] for k in ('codigo', 'nivel', 'bloquea')} | {'mensaje': h['mensaje'][:160]}
                                       | ({'por_zona_mm2': h['por_zona_mm2']} if 'por_zona_mm2' in h else {})
                                       for h in hz],
                         'aprueba': bool(not any(h['bloquea'] for h in hz))}
    except Exception as e:  # noqa: BLE001
        out['ajuste'] = {'corre': False, 'motivo': str(e)[:300]}
    out['ajuste']['seg'] = round(time.time() - t0, 1)

    # ── intradós ────────────────────────────────────────────────────────────────────────────────────────────────
    if intrados:
        t0 = time.time()
        try:
            s = recortar_por_margen(voxelizar(ad.vertices, ad.caras, paso=paso), margen)
            ps = malla_en_marco(carpeta / 'preparacion_solida.stl', M)
            sp = voxelizar(ps.vertices, ps.faces, paso=paso)
            P = _a_grilla(sp, s)
            cas = ahuecar(s, P, MATERIAL, margen)
            from scipy import ndimage
            dist_cascara = ndimage.distance_transform_edt(~cas.grilla) * paso
            # el espaciador vale lejos del margen: puntos del muñón por encima de banda + rampa
            arriba = altura_sobre_margen(prep.vertices, margen)
            pts = prep.vertices[arriba > MATERIAL.banda_cervical_mm + MATERIAL.rampa_mm + 0.5]
            ijk = np.round((pts - cas.origen) / paso).astype(int)
            dentro = np.all((ijk >= 0) & (ijk < np.array(cas.grilla.shape)), axis=1)
            real = dist_cascara[tuple(ijk[dentro].T)] - paso / 2
            err = 1000 * float(np.median(real) - MATERIAL.espaciador_mm)
            out['intrados'] = {'espaciador_declarado_um': round(1000 * MATERIAL.espaciador_mm),
                               'espaciador_real_mediana_um': round(1000 * float(np.median(real))),
                               'p10_um': round(1000 * float(np.percentile(real, 10))),
                               'p90_um': round(1000 * float(np.percentile(real, 90))),
                               'paso_mm': paso,
                               'aprueba': abs(err) <= ACEPTACION['intrados']['error_um']}
        except Exception as e:  # noqa: BLE001
            out['intrados'] = {'corre': False, 'motivo': str(e)[:300]}
        out['intrados']['seg'] = round(time.time() - t0, 1)
    return out


def vecinos_banco(arcada: trimesh.Trimesh, prep: trimesh.Trimesh, ideal: trimesh.Trimesh, margen: np.ndarray,
                  mesial: np.ndarray) -> dict:
    """Las caras de cada vecino en la arcada preparada: {'mesial'|'distal': (caras, hacia)}.

    La arcada sin el muñón (caras con los TRES vértices a > 0,3 mm de la preparación: la tira de costura del banco tiene
    siempre uno en el muñón) y por encima de margen + 0,5 mm, sin los restos del diente original que el tallado no tocó
    (caras a < 0,1 mm de la corona original y con su misma orientación: una vecina en el contacto también está a ~0 mm,
    pero mirando para el otro lado), partida en dos por el eje MD de la colocación. Un lado entra si tiene ≥ 20 caras a
    menos de 2 mm del diente original. NO se recorta la encía de la vecina: eso deja un borde artificial en el contacto.
    """
    G = arcada.vertices[arcada.faces].mean(1)
    lejos = (cKDTree(prep.vertices).query(arcada.vertices)[0] > 0.3)[arcada.faces].all(1) \
        & (altura_sobre_margen(G, margen) > 0.5)
    cand = np.nonzero(lejos & (cKDTree(ideal.vertices).query(G, distance_upper_bound=0.5)[0] < 0.5))[0]
    if len(cand):
        _, dc, tc = trimesh.proximity.closest_point(ideal, G[cand])
        lejos[cand[(dc < 0.1) & ((arcada.face_normals[cand] * ideal.face_normals[tc]).sum(1) > 0)]] = False
    lado = (G - margen.mean(0)) @ mesial
    out = {}
    for nombre, signo in (('mesial', 1.0), ('distal', -1.0)):
        sel = np.nonzero(lejos & (signo * lado > 0))[0]
        if (cKDTree(ideal.vertices).query(G[sel], distance_upper_bound=2.0)[0] < 2.0).sum() >= 20:
            out[nombre] = (arcada.faces[sel], signo * mesial)
    return out


def _muro_banco(V, F, hacia, margen, coronas) -> object:
    """La pared bloqueada del vecino, sobre el rango de todas las coronas que se van a medir contra ella."""
    h = np.asarray(hacia, float).copy(); h[2] = 0; h /= np.linalg.norm(h)
    origen = np.r_[margen.mean(0)[:2], 0.0]
    ex = np.cross(h, [0, 0, 1.0])
    P = np.vstack(coronas)
    x = (P - origen) @ ex
    return bloquear_retenciones(V, F, origen, h, (float(x.min()) - 0.5, float(x.max()) + 0.5),
                                (float(P[:, 2].min()), float(P[:, 2].max())))


def interproximal(cv, cf, V, F, margen, muro) -> dict:
    """Una corona contra un vecino crudo (contacto, penetración, islas, signo dudoso) y contra su pared bloqueada (la
    sombra: área que no entra por el eje). Sólo la corona por encima de margen + 1 mm: más abajo toca la encía."""
    try:
        cv, cf = np.asarray(cv, float), np.asarray(cf)
        # sólo la corona a menos de 3 mm del vecino: más lejos no hay contacto ni penetración que medir, y medir la
        # corona entera contra la arcada era la mitad del tiempo del caso
        usados = np.unique(F)
        cerca = cKDTree(V[usados]).query(cv, distance_upper_bound=3.0)[0] < 3.0
        alto = (altura_sobre_margen(cv, margen) > 1.0) & cerca
        u, Fl = np.unique(cf[alto[cf].all(1)], return_inverse=True)
        Vc, Fc = cv[u], Fl.reshape(-1, 3)
        c = medir(Vc, Fc, V, F)
        from contactos import _areas_por_vertice
        a = _areas_por_vertice(Vc, Fc)
        d = c.distancias_mm
        # Contra el vecino CRUDO el signo se equivoca en la tronera (ver `ajustar_contactos.distancia_al_muro`): lo que
        # vale para insertar y para el contacto es la pared bloqueada (`muro_*`); lo crudo queda como referencia.
        # La penetración cruda, entre los puntos con distancia EXACTA (a menos del alcance de `contactos.py`). Más allá la
        # distancia es una cota y el signo de un punto suelto se decide con |número de giro| apenas sobre 0,1: en el banco
        # (26/10) daba «penetraciones» de 1,4–2,5 mm junto a la encía, en la diseñada y en el ORIGINAL, que la pared
        # bloqueada no ve. Una penetración real más honda que el alcance igual aparece: sus puntos de borde son exactos.
        exacta = d >= -ALCANCE_MM
        dm = distancia_al_muro(muro, Vc)(Vc)
        return {'contacto_mm2': round(c.contacto_mm2, 2),
                'penetracion_max_mm': round(float(max(0.0, -d[exacta].min())) if exacta.any() else 0.0, 3),
                'adentro_lejos_mm2': round(float(a[~exacta].sum()), 2),
                'muro_hueco_min_mm': round(float(dm.min()), 3),
                'muro_penetracion_max_mm': round(float(max(0.0, -dm.min())), 3),
                'muro_contacto_mm2': round(float(a[(dm >= -0.005) & (dm <= 0.45)].sum()), 2),
                'islas': c.n_islas, 'cerca_de_borde_mm2': round(c.cerca_de_borde_mm2, 2),
                'signo_debil_mm2': round(c.signo_debil_mm2, 2),
                'sombra_mm2': round(float(a[muro.en_sombra(Vc, tol=0.005)].sum()), 3)}
    except Exception as e:  # noqa: BLE001
        return {'corre': False, 'motivo': str(e)[:200]}


def altura_sobre_margen(p: np.ndarray, margen: np.ndarray) -> np.ndarray:
    """Altura de cada punto sobre el margen, interpolando la altura del margen por ángulo alrededor del eje."""
    th = np.arctan2(margen[:, 1], margen[:, 0])
    o = np.argsort(th)
    return p[:, 2] - np.interp(np.arctan2(p[:, 1], p[:, 0]), th[o], margen[o, 2], period=2 * np.pi)


def _a_grilla(fuente, destino) -> np.ndarray:
    """Pasa la máscara de `fuente` a la grilla de `destino` (mismo paso; desplazamiento entero de índices)."""
    out = np.zeros_like(destino.grilla)
    d = np.round((fuente.origen - destino.origen) / destino.paso).astype(int)
    src = [slice(max(0, -d[i]), min(fuente.grilla.shape[i], destino.grilla.shape[i] - d[i])) for i in range(3)]
    dst = [slice(s.start + d[i], s.stop + d[i]) for i, s in enumerate(src)]
    if all(s.stop > s.start for s in src):
        out[tuple(dst)] = fuente.grilla[tuple(src)]
    return out


def resumir(filas: list[dict]) -> dict:
    """Por etapa: cuántos casos corren, cuántos aprueban, y la mediana / p90 de su medida principal."""
    principal = {'marco': 'invariancia_um', 'margen': 'max_um', 'eje': 'grados', 'colocacion': 'superficie_p95_mm', 'adaptacion': 'max_um',
                 'intrados': 'espaciador_real_mediana_um'}
    res = {}
    for etapa, clave in principal.items():
        f = [r[etapa] for r in filas if etapa in r]
        if not f:
            continue
        corren = [x for x in f if x.get('corre', True)]
        vals = np.array([x[clave] for x in corren if clave in x], float)
        res[etapa] = {'casos': len(f), 'corren': len(corren),
                      'aprueban': sum(bool(x.get('aprueba')) for x in corren) if etapa != 'eje' else None,
                      'medida': clave,
                      'mediana': round(float(np.median(vals)), 2) if len(vals) else None,
                      'p90': round(float(np.percentile(vals, 90)), 2) if len(vals) else None,
                      'aceptacion': ACEPTACION.get(etapa),
                      'motivos': sorted({x['motivo'][:120] for x in f if not x.get('corre', True)})[:5]}
    c = [r['contactos'] for r in filas if 'disenada' in r.get('contactos', {})]
    if c:
        def med(quien, k):
            v = [x[quien][k] for x in c if x[quien].get('corre', True) and k in x[quien]]
            return round(float(np.median(v)), 3) if v else None
        res['contactos'] = {'casos': len(c), 'oclusion_corre': sum(x['oclusion_corre'] for x in c),
                            'aprueban': sum(bool(x.get('aprueba')) for x in c),
                            'penetracion_mediana_mm': {'disenada': med('disenada', 'penetracion_max_mm'),
                                                       'original': med('original', 'penetracion_max_mm')},
                            'contacto_mediana_mm2': {'disenada': med('disenada', 'contacto_mm2'),
                                                     'original': med('original', 'contacto_mm2')},
                            'motivos': sorted({x['disenada'].get('motivo', '')[:120] for x in c
                                               if not x['oclusion_corre']})[:3]}
        a = [x for x in c if x.get('ajustada', {}).get('corre', True) and 'ajustada' in x]
        if a:
            res['contactos']['aprueban_ajustada'] = sum(bool(x['ajustada'].get('aprueba')) for x in a)
            res['contactos']['penetracion_mediana_mm']['ajustada'] = med('ajustada', 'penetracion_max_mm')
            res['contactos']['contacto_mediana_mm2']['ajustada'] = med('ajustada', 'contacto_mm2')
            res['contactos']['islas_mediana'] = {q: med(q, 'islas') for q in ('original', 'disenada', 'ajustada')}
            res['contactos']['penetracion_p90_mm'] = {
                q: round(float(np.percentile([x[q]['penetracion_max_mm'] for x in a if x[q].get('corre', True)], 90)), 3)
                for q in ('original', 'disenada', 'ajustada')}
    aj = [r['ajuste'] for r in filas if 'ajuste' in r]
    if aj:
        corren = [x for x in aj if x.get('corre', True)]
        pv = [v for x in corren for v in x['vecinos'].values()]

        def mv(q, k, p=50):
            v = [x[q][k] for x in pv if x[q].get('corre', True)]
            return round(float(np.percentile(v, p)), 3) if v else None
        codigos: dict = {}
        for x in corren:
            for h in x['hallazgos']:
                codigos[f"{h['codigo']} ({h['nivel']})"] = codigos.get(f"{h['codigo']} ({h['nivel']})", 0) + 1
        res['ajuste'] = {
            'casos': len(aj), 'corren': len(corren), 'aprueban': sum(bool(x.get('aprueba')) for x in corren),
            'politica': POLITICA.edicion,
            # lo mismo con la edición de consultorio: ahí los hallazgos B bloquean
            'aprobarian_en_consultorio': sum(not any(h['nivel'] in 'AB' for h in x['hallazgos']) for x in corren),
            'vecinos_medidos': len(pv),
            'vecino_contacto_mediana_mm2': {q: mv(q, 'contacto_mm2') for q in ('original', 'disenada', 'ajustada')},
            'vecino_penetracion_mediana_mm': {q: mv(q, 'penetracion_max_mm') for q in ('original', 'disenada', 'ajustada')},
            'vecino_penetracion_p90_mm': {q: mv(q, 'penetracion_max_mm', 90) for q in ('original', 'disenada', 'ajustada')},
            'vecino_sombra_p90_mm2': {q: mv(q, 'sombra_mm2', 90) for q in ('original', 'disenada', 'ajustada')},
            'muro_penetracion_mediana_mm': {q: mv(q, 'muro_penetracion_max_mm') for q in ('original', 'disenada', 'ajustada')},
            'muro_penetracion_p90_mm': {q: mv(q, 'muro_penetracion_max_mm', 90) for q in ('original', 'disenada', 'ajustada')},
            'muro_hueco_mediana_mm': {q: mv(q, 'muro_hueco_min_mm') for q in ('original', 'disenada', 'ajustada')},
            'muro_contacto_mediana_mm2': {q: mv(q, 'muro_contacto_mm2') for q in ('original', 'disenada', 'ajustada')},
            'vecinos_sin_contacto': {q: sum(x[q].get('contacto_mm2', 0) == 0 for x in pv) for q in
                                     ('original', 'disenada', 'ajustada')},
            'volumen_cambio_mediana_mm3': round(float(np.median([x['medidas']['volumen_cambio_mm3'] for x in corren
                                                                 if x['medidas']['volumen_cambio_mm3'] is not None])), 2)
            if corren else None,
            'banda_protegida_movida_max_mm': max((x['medidas']['banda_protegida_movida_max_mm'] for x in corren),
                                                 default=None),
            'hallazgos': dict(sorted(codigos.items())),
            'motivos': sorted({x['motivo'][:120] for x in aj if not x.get('corre', True)})[:5]}
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('casos')
    ap.add_argument('--solo', default='')
    ap.add_argument('--sin-intrados', action='store_true')
    ap.add_argument('--paso', type=float, default=0.10)
    a = ap.parse_args()
    base = Path(a.casos)
    carpetas = sorted(p for p in base.iterdir() if (p / 'verdad.json').exists()
                      and (not a.solo or p.name in a.solo.split(',')))
    filas = []
    for c in carpetas:
        t0 = time.time()
        r = medir_caso(c, a.paso, not a.sin_intrados)
        r['seg'] = round(time.time() - t0, 1)
        filas.append(r)
        corto = {k: (v.get('aprueba') if v.get('corre', True) else 'no corre') for k, v in r.items()
                 if isinstance(v, dict) and k != 'eje'}
        print(c.name, f"{r['seg']:.0f} s", corto, flush=True)
    resumen = resumir(filas)
    destino = base.parent / 'metricas'
    destino.mkdir(exist_ok=True)
    sello = time.strftime('%Y%m%d-%H%M')
    json.dump({'resumen': resumen, 'casos': filas}, open(destino / f'{sello}.json', 'w'), indent=1,
              ensure_ascii=False, default=float)
    print(json.dumps(resumen, indent=1, ensure_ascii=False))
    print('→', destino / f'{sello}.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
