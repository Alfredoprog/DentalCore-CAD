"""EL MOVIMIENTO REGISTRADO: la mandíbula como la movió el paciente, leída de un registrador de movimiento, en vez del
articulador de valores medios.

QUÉ ENTRA. Un archivo de texto con la pose de la mandíbula en cada cuadro del registro, ya llevada a las coordenadas
del escaneo (lo hace el programa del registrador al vincular el registro con los escaneos):
  · CSV: una fila por cuadro, `t` (segundos) y la matriz en filas: 12 números (3×4) o 16 (4×4). Las filas que no son
    números (encabezados, comentarios) se saltean.
  · JSON: {"cuadros": [{"t": s, "matriz": [[…4×4…]]}, …], "centrica": índice (opcional)}.
La matriz lleva la mandíbula de donde está en el escaneo a donde estaba en ese cuadro (mm). Si el registro no empieza
en la mordida escaneada, `centrica` dice cuál cuadro es esa mordida y todas se refieren a él: T'ᵢ = Tᵢ · T_c⁻¹.

LO QUE SE VERIFICA ANTES DE USARLO. Que cada matriz sea rígida (la rotación ortonormal y con determinante +1, a 1e-3:
un registro con escala o deformación no es un movimiento), que el tiempo crezca, que haya al menos dos cuadros y que la
traslación no pase `TRASLACION_MAX_MM` (más es otra unidad, metros o pulgadas, o un registro sin vincular).

LO QUE SE MIDE (`recorrer`, con la escena de la mordida del articulador: las dos caras como mapas de alturas, medidas por
el eje de cierre). En cada cuadro, la holgura mínima entre los dientes del paciente: si se meten más que
`METIDOS_AVISO_MM`, el registro no coincide con los escaneos y se dice en cuáles cuadros. Con una restauración, lo que se
mete en el antagonista en cada cuadro, contra la holgura de la mordida escaneada: la interferencia, como en el
articulador. El eje de cierre sale de las arcadas (la normal del plano de la arcada de arriba, del lado de la de abajo).

`submuestrear` deja un cuadro cada vez que el punto incisal se movió `paso_mm` desde el último que quedó: un registro a
100 cuadros por segundo tiene miles, y para la impronta alcanzan las poses que cambian algo.
"""
from __future__ import annotations

import json

import numpy as np

from articulador import CONTACTO_MM, PASO_MM, _aplicar, _Simulacion

TRASLACION_MAX_MM = 40.0
RIGIDEZ_TOL = 1e-3
#: si los dientes del paciente se meten más que esto en un cuadro, el registro no coincide con los escaneos
METIDOS_AVISO_MM = 0.15


def _matriz(nums) -> np.ndarray:
    x = np.asarray(nums, float)
    if x.size == 12:
        x = np.r_[x, 0.0, 0.0, 0.0, 1.0]
    if x.size != 16:
        raise ValueError(f"una matriz tiene 12 o 16 números, no {x.size}.")
    return x.reshape(4, 4)


def leer(texto: str, formato: str, centrica: int | None = None) -> dict:
    """Los cuadros del registro (ver el docstring): {t, matrices (referidas a céntrica), centrica}."""
    if formato == "csv":
        t, M = [], []
        for linea in texto.splitlines():
            partes = [p for p in linea.replace(";", ",").replace("\t", ",").split(",") if p.strip()]
            try:
                nums = [float(p) for p in partes]
            except ValueError:
                continue                                   # encabezado o comentario
            if len(nums) not in (13, 17):
                raise ValueError(f"cada fila lleva el tiempo y 12 o 16 números; hay una con {len(nums)}.")
            t.append(nums[0])
            M.append(_matriz(nums[1:]))
    elif formato == "json":
        try:
            d = json.loads(texto)
        except json.JSONDecodeError as e:
            raise ValueError(f"el JSON no se puede leer: {e}") from None
        cuadros = d.get("cuadros") or []
        t = [float(c["t"]) for c in cuadros]
        M = [_matriz(c["matriz"]) for c in cuadros]
        if centrica is None and d.get("centrica") is not None:
            centrica = int(d["centrica"])
    else:
        raise ValueError(f"formato «{formato}»: es «csv» o «json».")
    if len(M) < 2:
        raise ValueError("el registro tiene menos de dos cuadros: no hay movimiento.")
    t = np.asarray(t, float)
    if np.any(np.diff(t) <= 0):
        raise ValueError("el tiempo del registro no crece en todos los cuadros: ¿filas desordenadas o repetidas?")
    for i, T in enumerate(M):
        R = T[:3, :3]
        if np.abs(R @ R.T - np.eye(3)).max() > RIGIDEZ_TOL or abs(np.linalg.det(R) - 1) > RIGIDEZ_TOL \
                or np.abs(T[3] - [0, 0, 0, 1]).max() > RIGIDEZ_TOL:
            raise ValueError(f"el cuadro {i} no es un movimiento rígido (rotación no ortonormal, escala o "
                             f"perspectiva): el registro no se puede usar así.")
    c = 0 if centrica is None else int(centrica)
    if not 0 <= c < len(M):
        raise ValueError(f"la céntrica es el cuadro {c}, pero hay {len(M)}.")
    inv = np.linalg.inv(M[c])
    M = [T @ inv for T in M]
    lejos = max(float(np.linalg.norm(T[:3, 3])) for T in M)
    if lejos > TRASLACION_MAX_MM:
        raise ValueError(f"la mandíbula se traslada {lejos:.0f} en el registro: más de {TRASLACION_MAX_MM:.0f} mm no es "
                         f"un movimiento de la boca (¿está en metros o pulgadas, o sin vincular a los escaneos?).")
    return {"t": t, "matrices": M, "centrica": c}


def submuestrear(matrices: list, punto, paso_mm: float) -> list[int]:
    """Los índices de los cuadros que quedan: el primero y cada uno donde `punto` se movió `paso_mm` desde el último."""
    if not 0.05 <= paso_mm <= 2.0:
        raise ValueError("el paso del submuestreo va de 0,05 a 2 mm.")
    p = np.asarray(punto, float)[None]
    quedan, ultimo = [0], _aplicar(matrices[0], p)[0]
    for i, T in enumerate(matrices[1:], 1):
        q = _aplicar(T, p)[0]
        if np.linalg.norm(q - ultimo) >= paso_mm:
            quedan.append(i)
            ultimo = q
    return quedan


def _arriba(V_sup, V_inf) -> np.ndarray:
    """Del maxilar hacia… la convención del articulador: `arriba` apunta de la mandíbula al maxilar."""
    P = np.asarray(V_sup, float)
    n = np.linalg.svd(P - P.mean(0), full_matrices=False)[2][2]
    return n if (P.mean(0) - np.asarray(V_inf, float).mean(0)) @ n > 0 else -n


def recorrer(V_sup, F_sup, V_inf, F_inf, matrices: list, restauracion=None, paso_mapa_mm: float = PASO_MM) -> dict:
    """Mide cada cuadro (ver el docstring). `restauracion`: (V, en) con `en` «maxilar» o «mandibula»."""
    m = {"arriba": _arriba(V_sup, V_inf)}
    sim = _Simulacion(V_sup, F_sup, V_inf, F_inf, m, paso_mapa_mm)
    if sim.e.enfrentadas < 50:
        raise ValueError("las arcadas casi no se enfrentan: revisá que la mandíbula sea la de este maxilar y que la "
                         "mordida esté registrada.")
    c0, _ = sim.holguras(np.eye(4))
    objetivo = float(c0.min())
    Vr, en = (None, None) if restauracion is None else (np.asarray(restauracion[0], float), restauracion[1])
    if en not in (None, "maxilar", "mandibula"):
        raise ValueError("la restauración va en «maxilar» o «mandibula».")
    cuadros, metidos, peor = [], [], {"mm": 0.0, "cuadro": None, "punto": None}
    for i, T in enumerate(matrices):
        cc, _ = sim.holguras(T)
        hondo = objetivo - float(cc.min())
        fila = {"cuadro": i, "dientes_metidos_mm": round(max(0.0, hondo), 3)}
        if hondo > METIDOS_AVISO_MM:
            metidos.append(i)
        if Vr is not None:
            h = sim.holgura_puntos(Vr, T, en)
            ok = np.isfinite(h)
            if ok.any():
                k = int(np.nanargmin(np.where(ok, h, np.nan)))
                fila["restauracion_metida_mm"] = round(max(0.0, objetivo - float(h[k])), 3)
                if i > 0 and objetivo - float(h[k]) > peor["mm"]:
                    peor = {"mm": objetivo - float(h[k]), "cuadro": i, "punto": Vr[k]}
        cuadros.append(fila)
    avisos = []
    if metidos:
        avisos.append(f"en {len(metidos)} cuadro(s) del registro los dientes del paciente se meten más de "
                      f"{METIDOS_AVISO_MM} mm (desde el cuadro {metidos[0]}): el registro no coincide con los escaneos "
                      f"ahí. Revisar el vínculo del registro con las arcadas.")
    out = {"cuadros": cuadros, "holgura_de_contacto_mm": objetivo, "avisos": avisos, "arriba": m["arriba"]}
    if Vr is not None:
        out["interferencia_mm"] = peor["mm"]
        out["interferencia_cuadro"] = peor["cuadro"]
        out["interferencia_punto"] = peor["punto"]
        if peor["mm"] > CONTACTO_MM:
            avisos.append(f"la restauración se mete {peor['mm']:.2f} mm en el antagonista en el cuadro "
                          f"{peor['cuadro']} del registro: interferencia en el movimiento del paciente.")
    out["aprueba"] = not metidos and (Vr is None or peor["mm"] <= CONTACTO_MM)
    return out
