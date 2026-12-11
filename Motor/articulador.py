"""EL ARTICULADOR VIRTUAL: la mandíbula en protrusión y lateralidad, guiada por los dientes del paciente.

QUÉ RESPONDE. Con la corona diseñada contra la mordida en céntrica, ¿qué pasa cuando el paciente mueve la mandíbula?
Dónde se tocan los dientes en cada movimiento (guía canina o función de grupo, contactos del lado de balanceo) y, sobre
todo, si la restauración se mete en el antagonista en algún punto del recorrido: la interferencia que el odontólogo
desgasta en la boca.

EL MODELO (un articulador semiajustable de tipo arcón, como los de la biblioteca de los CAD de laboratorio):

  · **Montaje por valores medios** (sin arco facial): los cóndilos y el punto incisal forman el triángulo de Bonwill
    (equilátero, de lado `lado_bonwill_mm`), inclinado `angulo_balkwill_grados` sobre el plano oclusal (el ángulo de
    Balkwill). El punto incisal es el borde de la mandíbula sobre la línea media. Las dos cotas las da quien llama, con
    su fuente.
  · **Cada cóndilo** tiene su guía condílea (inclinación sagital de su trayecto, respecto del PLANO OCLUSAL: sin arco
    facial no hay plano de Frankfort), su ángulo de Bennett y su desplazamiento lateral inmediato. Los dos últimos son
    del cóndilo de BALANCEO (el que viaja), que es donde se miden.
  · **Protrusión** `s`: los dos cóndilos avanzan `s` en horizontal y bajan por su guía.
  · **Lateralidad hacia un lado** `s`: el cóndilo de balanceo recorre `s` en horizontal: primero el desplazamiento
    inmediato (hacia adentro) y después hacia adelante y adentro, con el ángulo de Bennett, bajando por su guía. El de
    trabajo rota y se corre hacia afuera lo justo para que la mandíbula siga rígida (el movimiento de Bennett).
  · **La mandíbula es rígida**: los dos cóndilos fijan su eje; el único grado que queda es el giro sobre ese eje, y lo
    deciden los dientes. En cada paso la mandíbula **cierra hasta que los dientes tocan** con la misma holgura que en la
    mordida escaneada (la de céntrica). La guía anterior es la de los dientes del paciente; con **mesa incisal**
    (`montaje(..., mesa=)`: inclinación sagital y una pendiente por lateralidad, con fuente) el vástago, apoyado en el
    punto incisal en céntrica, no deja que el frente baje menos que la mesa: gana la que más abre, como en el
    articulador de mesa. Sirve cuando la guía de los dientes no está (anteriores preparados o ausentes). Con
    `guia` «mesa» manda la mesa sola (el frente baja exactamente lo que ella pide) y los dientes sólo se miden: lo que
    se metan se informa por paso, porque en un articulador físico ahí abrirían ellos.
  · **Retrusión** `s`: los dos cóndilos van `s` hacia atrás, en horizontal y sin Bennett (la guía condílea describe la
    eminencia, que está adelante; atrás de la fosa el modelo no tiene guía).
  · **La restauración no guía**: se la saca de la guía y se mide contra el antagonista en cada pose. Lo que quede por
    debajo de la holgura de contacto es interferencia: la corona se mete donde los dientes del paciente no la dejan.

Las distancias se miden por el eje de cierre con la escena de `mordida.py` (las dos caras como mapas de alturas); para
recorridos de unos milímetros y giros de pocos grados la medida por el eje es la de la holgura oclusal.
"""

from __future__ import annotations

import numpy as np

from mordida import CONTACTO_MM, PASO_MM, _Escena, _interp, _rot

#: rangos de VALIDACIÓN de lo que se manda (un valor fuera de esto es un error de tipeo o de unidades), no clínicos: los
#: valores los da quien llama, con su fuente. Los articuladores de la biblioteca de un CAD de laboratorio traen cada uno
#: su rango mecánico; estos lo contienen.
RANGO_GUIA_GRADOS = (0.0, 80.0)
RANGO_BENNETT_GRADOS = (0.0, 45.0)
RANGO_ISS_MM = (0.0, 3.0)
RANGO_BONWILL_MM = (70.0, 140.0)
RANGO_BALKWILL_GRADOS = (0.0, 45.0)
#: recorrido simulado (no es un valor clínico: hasta dónde se mueve la simulación).
RECORRIDO_MAX_MM = 12.0
#: giro máximo de cierre o apertura que se busca en un paso. Si para tocar hiciera falta más, la mordida no está
#: cerrada o el recorrido sacó la mandíbula de los dientes: se dice.
GIRO_MAX_GRADOS = 12.0
MOVIMIENTOS = ("protrusion", "lateral_izquierda", "lateral_derecha", "retrusion")
LATERALES = ("lateral_izquierda", "lateral_derecha")
#: la retrusión es corta (el rango de Posselt la da en ~1 mm); esto valida unidades, no es clínico
RANGO_RETRUSION_MM = (0.0, 3.0)
RANGO_MESA_GRADOS = (0.0, 75.0)


def _rango(nombre, x, r, unidad):
    x = float(x)
    if not (r[0] <= x <= r[1]):
        raise ValueError(f"{nombre} = {x:g} {unidad}: fuera de rango ({r[0]:g} a {r[1]:g}). ¿Las unidades?")
    return x


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def mesa_incisal(mesa: dict) -> dict:
    """La mesa incisal validada: `inclinacion_grados` (sagital, la de la protrusión), `lateral_izquierda_grados` y
    `lateral_derecha_grados` (la pendiente que sigue el vástago en cada lateralidad) y `fuente`. `guia`: «la que mas
    abre» (sin decir; la mesa y los dientes, gana el giro mayor, como el articulador físico) o «mesa» (manda la mesa y
    los dientes sólo se miden)."""
    guia = str(mesa.get("guia") or "la que mas abre")
    if guia not in ("la que mas abre", "mesa"):
        raise ValueError(f"la guía con mesa incisal es «la que mas abre» o «mesa», no «{guia}».")
    if not str(mesa.get("fuente") or "").strip():
        raise ValueError("Falta la fuente de la mesa incisal (de dónde salen su inclinación y sus alas): sin ella no se usa.")
    try:
        return {"inclinacion_grados": _rango("inclinación de la mesa incisal", mesa["inclinacion_grados"], RANGO_MESA_GRADOS, "°"),
                **{f"{k}_grados": _rango(f"mesa incisal en la {k.replace('_', ' ')}", mesa[f"{k}_grados"], RANGO_MESA_GRADOS, "°")
                   for k in LATERALES},
                "fuente": str(mesa["fuente"]), "guia": guia}
    except KeyError as e:
        raise ValueError(f"mesa incisal: falta {e.args[0]}.") from None


def montaje(V_sup, F_sup, V_inf, F_inf, lado_bonwill_mm: float, angulo_balkwill_grados: float, fuente: str,
            mesa: dict | None = None) -> dict:
    """Los cóndilos y el punto incisal en el mundo, y los ejes del paciente (`arriba` = de la mandíbula al maxilar,
    `adelante`, `izquierda`). Las dos arcadas tienen que ser completas: el plano y la línea media salen de ellas. Con
    `mesa` (ver `mesa_incisal`), el frente no baja menos que ella."""
    if not fuente or not str(fuente).strip():
        raise ValueError("Falta la fuente del montaje (triángulo de Bonwill y ángulo de Balkwill): sin ella no se monta.")
    me = mesa_incisal(mesa) if mesa else None
    lado = _rango("lado del triángulo de Bonwill", lado_bonwill_mm, RANGO_BONWILL_MM, "mm")
    balk = _rango("ángulo de Balkwill", angulo_balkwill_grados, RANGO_BALKWILL_GRADOS, "°")
    from caso import geometria_arcada
    Vs, Vi = np.asarray(V_sup, float), np.asarray(V_inf, float)
    gs, gi = geometria_arcada(Vs, F_sup), geometria_arcada(Vi, F_inf)
    for g, quien in ((gs, "el maxilar"), (gi, "la mandíbula")):
        if not g["completa"]:
            raise ValueError(f"{quien} no es una arcada completa (abertura {g['abertura_mm']:.0f} mm, profundidad "
                             f"{g['profundidad_mm']:.0f} mm): el articulador se monta sobre las dos arcadas enteras.")
    n = _unit(gs["normal"])
    arriba = n if float(np.median((Vs - Vi.mean(0)) @ n)) > 0 else -n
    adelante = _unit(np.asarray(gs["adelante"], float) - (np.asarray(gs["adelante"], float) @ arriba) * arriba)
    izquierda = np.cross(arriba, adelante)
    # el punto incisal: sobre la línea media de la mandíbula, a la altura de su borde (lo más alto a ≤ 3 mm del punto
    # anterior de su contorno, en el plano)
    pa = np.asarray(gi["punto_anterior"], float)
    rel = Vi - pa
    plano = rel - np.outer(rel @ arriba, arriba)
    cerca = np.linalg.norm(plano, axis=1) <= 3.0
    if cerca.sum() < 3:
        raise ValueError("no hay malla de la mandíbula en el frente de la línea media: falta el sector anterior.")
    alto = float((rel[cerca] @ arriba).max())
    incisal = pa + alto * arriba
    atras = lado * np.sin(np.radians(60.0))
    b = np.radians(balk)
    base = incisal - adelante * atras * np.cos(b) + arriba * atras * np.sin(b)
    return {"incisal": incisal, "condilo_izquierdo": base + izquierda * lado / 2,
            "condilo_derecho": base - izquierda * lado / 2, "arriba": arriba, "adelante": adelante,
            "izquierda": izquierda, "lado_bonwill_mm": lado, "angulo_balkwill_grados": balk, "fuente": str(fuente),
            **({"mesa": me} if me else {})}


def condilos(izquierdo: dict, derecho: dict, fuente: str) -> dict:
    """Los valores de cada cóndilo validados: `guia_grados`, `bennett_grados`, `desplazamiento_inmediato_mm`."""
    if not fuente or not str(fuente).strip():
        raise ValueError("Faltan las fuentes de la guía condílea, el ángulo de Bennett y el desplazamiento lateral "
                         "inmediato: sin ellas no se simula.")
    out = {}
    for lado, d in (("izquierdo", izquierdo), ("derecho", derecho)):
        if not isinstance(d, dict):
            raise ValueError(f"cóndilo {lado}: faltan sus valores.")
        try:
            out[lado] = {
                "guia_grados": _rango(f"guía condílea {lado}", d["guia_grados"], RANGO_GUIA_GRADOS, "°"),
                "bennett_grados": _rango(f"ángulo de Bennett {lado}", d["bennett_grados"], RANGO_BENNETT_GRADOS, "°"),
                "desplazamiento_inmediato_mm": _rango(f"desplazamiento lateral inmediato {lado}",
                                                      d.get("desplazamiento_inmediato_mm", 0.0), RANGO_ISS_MM, "mm"),
            }
        except KeyError as e:
            raise ValueError(f"cóndilo {lado}: falta {e.args[0]}.") from None
    out["fuente"] = str(fuente)
    return out


def posicion_condilos(m: dict, c: dict, movimiento: str, s: float) -> tuple[np.ndarray, np.ndarray]:
    """Dónde están los cóndilos (izquierdo, derecho) a un recorrido horizontal `s` del movimiento."""
    up, fw = m["arriba"], m["adelante"]
    L0, R0 = m["condilo_izquierdo"], m["condilo_derecho"]
    if movimiento == "protrusion":
        cae = lambda lado: np.tan(np.radians(c[lado]["guia_grados"]))  # noqa: E731
        return L0 + s * (fw - cae("izquierdo") * up), R0 + s * (fw - cae("derecho") * up)
    if movimiento == "retrusion":
        return L0 - s * fw, R0 - s * fw
    if movimiento not in LATERALES:
        raise ValueError(f"movimiento «{movimiento}»: los que hay son {', '.join(MOVIMIENTOS)}.")
    # hacia la izquierda trabaja el izquierdo y viaja (balanceo) el derecho
    if movimiento == "lateral_izquierda":
        O0, W0, lado_o = R0, L0, "derecho"
    else:
        O0, W0, lado_o = L0, R0, "izquierdo"
    p = c[lado_o]
    D = float(np.linalg.norm(W0 - O0))
    medial = W0 - O0
    medial = _unit(medial - (medial @ up) * up)
    iss = p["desplazamiento_inmediato_mm"]
    b, g = np.radians(p["bennett_grados"]), np.radians(p["guia_grados"])
    a = min(s, iss)
    r = max(0.0, s - iss)
    O = O0 + a * medial + r * (np.cos(b) * fw + np.sin(b) * medial) - r * np.cos(b) * np.tan(g) * up
    # el de trabajo se corre hacia afuera (sigue a `medial`) lo justo para que la distancia entre cóndilos no cambie
    P = W0 - O
    pm = float(P @ medial)
    disc = pm * pm - float(P @ P) + D * D
    if disc < 0:
        raise ValueError(f"con {s:g} mm de lateralidad el cóndilo de balanceo se aleja más de lo que la mandíbula "
                         "permite: recorrido demasiado largo.")
    k = -pm + np.sqrt(disc)
    W = W0 + k * medial
    return (W, O) if movimiento == "lateral_izquierda" else (O, W)


def pose(m: dict, L: np.ndarray, R: np.ndarray, giro_grados: float) -> np.ndarray:
    """La matriz 4×4 (mundo) de la mandíbula con los cóndilos en `L`, `R` y abierta `giro_grados` sobre su eje
    (positivo = abre, negativo = cierra)."""
    L0, R0 = m["condilo_izquierdo"], m["condilo_derecho"]
    x0, x1 = _unit(R0 - L0), _unit(R - L)
    eje = np.cross(x0, x1)
    s = np.linalg.norm(eje)
    Ra = _rot(eje, np.arctan2(s, float(x0 @ x1))) if s > 1e-12 else np.eye(3)
    # abrir = girar el frente hacia abajo: con el eje de izquierda a derecha y el frente adelante, +θ por la mano
    # derecha sube el frente; abrir es −θ
    Ro = _rot(x1, -np.radians(giro_grados))
    Rm = Ro @ Ra
    T = np.eye(4)
    T[:3, :3] = Rm
    T[:3, 3] = L - Rm @ L0
    return T


def _aplicar(T, V):
    return np.asarray(V, float) @ T[:3, :3].T + T[:3, 3]


class _Simulacion:
    """La escena de la mordida con el maxilar quieto y la mandíbula móvil; holguras en una pose del mundo."""

    def __init__(self, V_sup, F_sup, V_inf, F_inf, m, paso_mm):
        self.m = m
        self.e = _Escena(V_sup, F_sup, V_inf, F_inf, -m["arriba"], paso_mm)   # eje: del maxilar a la mandíbula
        self.M = self.e.M

    def local(self, T):
        return self.M @ T[:3, :3] @ self.M.T, self.M @ T[:3, 3]

    def holguras(self, T):
        R, t = self.local(T)
        return self.e.holguras(R, t)

    def holgura_puntos(self, P_mundo, T, en: str):
        """Holgura por el eje de puntos sueltos (una restauración) contra la otra arcada, con la mandíbula en `T`."""
        q = np.asarray(P_mundo, float) @ self.M.T
        R, t = self.local(T)
        if en == "maxilar":                       # quieta: contra la cara de la mandíbula movida
            qa = (q - t) @ R
            return _interp(self.e.Ha, self.e.x0, self.e.paso, qa) - qa[:, 2]
        qm = q @ R.T + t                          # en la mandíbula: se mueve con ella
        return qm[:, 2] - _interp(self.e.Hf, self.e.x0, self.e.paso, qm)


def _giro_mesa(m, L, R):
    """El giro con el que el vástago (en el punto incisal) queda apoyado en la mesa: el frente baja lo que la mesa
    sube bajo su corrimiento en planta (inclinación hacia adelante, la pendiente de la lateralidad hacia el costado; hacia
    atrás, plana). Bajar crece al abrir: se bisecta."""
    me, I0, up, fw, izq = m["mesa"], m["incisal"], m["arriba"], m["adelante"], m["izquierda"]

    def f(g):
        d = _aplicar(pose(m, L, R, g), I0[None])[0] - I0
        h = d - (d @ up) * up
        lat = me["lateral_izquierda_grados"] if h @ izq > 0 else me["lateral_derecha_grados"]
        pide = np.tan(np.radians(me["inclinacion_grados"])) * max(0.0, float(h @ fw)) + np.tan(np.radians(lat)) * abs(float(h @ izq))
        return -float(d @ up) - pide
    lo, hi = -GIRO_MAX_GRADOS, GIRO_MAX_GRADOS
    if f(hi) < 0:
        return hi
    if f(lo) > 0:
        return lo
    while hi - lo > 1e-4:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return hi


def _cerrar(sim, m, L, R, objetivo, cerca=None):
    """El giro (grados) con el que la mandíbula, con los cóndilos en L y R, toca con la holgura `objetivo`. La holgura
    crece al abrir, así que se acota y se bisecta. `cerca`: el giro del paso anterior; el movimiento es continuo, y
    acotar a ±1° de ahí (agrandando si no alcanza) ahorra evaluaciones, sin cambiar a qué giro se llega. Con mesa
    incisal, el mayor de los dos giros (dientes o mesa): lo que más abre es lo que sostiene."""
    g, problema = _cerrar_dientes(sim, m, L, R, objetivo, cerca)
    if m.get("mesa"):
        gm = _giro_mesa(m, L, R)
        if m["mesa"].get("guia") == "mesa":
            return gm, None
        if gm > g + 1e-3:                         # 1e-3°: < 2 µm en el frente; evita que el empate de las dos bisecciones
            return gm, None                       # (en céntrica las dos dan ~0) cambie el giro de los dientes
    return g, problema


def _cerrar_dientes(sim, m, L, R, objetivo, cerca=None):
    f = lambda g: sim.holguras(pose(m, L, R, g))[0].min() - objetivo  # noqa: E731
    G = GIRO_MAX_GRADOS
    if cerca is None:
        lo, hi = -G, G
        flo, fhi = f(lo), f(hi)
    else:
        lo, hi, ancho = max(-G, cerca - 1.0), min(G, cerca + 1.0), 1.0
        flo, fhi = f(lo), f(hi)
        while flo > 0 and lo > -G:
            ancho *= 2
            hi, lo = lo, max(-G, cerca - ancho)
            flo = f(lo)
        while fhi < 0 and hi < G:
            ancho *= 2
            lo, hi = hi, min(G, cerca + ancho)
            fhi = f(hi)
    if flo > 0:
        return lo, "no toca ni cerrando del todo"
    if fhi < 0:
        return hi, "sigue metida aun abierta del todo"
    while hi - lo > 1e-4:                         # 1e-4°: el frente, a ~90 mm del eje, se mueve < 0,2 µm
        mid = (lo + hi) / 2
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return hi, None


def recorrer(V_sup, F_sup, V_inf, F_inf, m: dict, c: dict, recorridos: dict, paso_mm: float = 0.25,
             restauracion=None, paso_mapa_mm: float = PASO_MM) -> dict:
    """Simula cada movimiento de `recorridos` ({movimiento: mm}) en pasos de `paso_mm`.

    `restauracion`: (V, en) con `en` = «maxilar» o «mandibula»; sus puntos se miden en cada pose y su holgura mínima
    queda por vértice (el mapa dinámico). Devuelve, por movimiento, los pasos (giro, apertura en el punto incisal,
    contactos por lado), la matriz de la mandíbula en cada paso y la interferencia de la restauración."""
    if not recorridos:
        raise ValueError("no se pidió ningún movimiento.")
    for mov, mm in recorridos.items():
        if mov not in MOVIMIENTOS:
            raise ValueError(f"movimiento «{mov}»: los que hay son {', '.join(MOVIMIENTOS)}.")
        _rango(f"recorrido de {mov}", mm, RANGO_RETRUSION_MM if mov == "retrusion" else (0.0, RECORRIDO_MAX_MM), "mm")
    if not (0.05 <= paso_mm <= 2.0):
        raise ValueError("el paso del recorrido va de 0,05 a 2 mm.")
    sim = _Simulacion(V_sup, F_sup, V_inf, F_inf, m, paso_mapa_mm)
    avisos: list[str] = []
    if sim.e.enfrentadas < 50:
        raise ValueError("las arcadas casi no se enfrentan: revisá que la mandíbula sea la de este maxilar y que la "
                         "mordida esté registrada.")
    c0, _ = sim.holguras(np.eye(4))
    objetivo = float(c0.min())
    if abs(objetivo) > CONTACTO_MM:
        avisos.append(f"la mordida escaneada tiene la holgura mínima en {objetivo:+.2f} mm "
                      f"({'metidas' if objetivo < 0 else 'separadas'}): el recorrido mantiene esa misma holgura como "
                      "contacto. Conviene apoyar la mordida primero (`asentar_mordida`).")
    I0, up, izq, fw = m["incisal"], m["arriba"], m["izquierda"], m["adelante"]
    Vr, en_r = (None, None)
    if restauracion is not None:
        Vr, en_r = np.asarray(restauracion[0], float), restauracion[1]
        if en_r not in ("maxilar", "mandibula"):
            raise ValueError("la restauración va en «maxilar» o «mandibula».")
        minimo_r = np.full(len(Vr), np.inf)

    salida = {}
    for mov, mm in recorridos.items():
        trabajo = {"lateral_izquierda": "izquierda", "lateral_derecha": "derecha"}.get(mov)
        pasos, matrices = [], []
        peor = {"mm": 0.0, "s": None, "punto": None}
        g = None
        for s in np.r_[np.arange(0.0, float(mm), paso_mm), float(mm)]:
            L, R = posicion_condilos(m, c, mov, float(s))
            g, problema = _cerrar(sim, m, L, R, objetivo, cerca=g)
            T = pose(m, L, R, g)
            cc, pos = sim.holguras(T)
            toca = cc <= objetivo + CONTACTO_MM
            pw = pos[toca] @ sim.M                # al mundo (las posiciones son de la cara quieta o de la movida, ya
            lado = (pw - I0) @ izq                # en el marco del maxilar)
            atras = -(pw - I0) @ fw
            fila = {"s_mm": float(s), "giro_grados": float(g),
                    "apertura_incisal_mm": float(-(_aplicar(T, I0[None])[0] - I0) @ up),
                    "contactos_izquierda": int((lado > 0).sum()), "contactos_derecha": int((lado <= 0).sum())}
            for nombre, sel in (("izquierda", lado > 0), ("derecha", lado <= 0)):
                if sel.any():
                    fila[f"mas_adelante_{nombre}_mm"] = float(atras[sel].min())
            if problema:
                fila["problema"] = problema
            if m.get("mesa", {}).get("guia") == "mesa":
                fila["dientes_metidos_mm"] = max(0.0, float(objetivo - cc.min()))
            pasos.append(fila)
            matrices.append(T)
            if Vr is not None:
                h = sim.holgura_puntos(Vr, T, en_r)
                ok = np.isfinite(h)
                minimo_r[ok] = np.minimum(minimo_r[ok], h[ok])
                if s > 0 and ok.any():
                    i = int(np.nanargmin(np.where(ok, h, np.nan)))
                    hondo = objetivo - float(h[i])
                    if hondo > peor["mm"]:
                        peor = {"mm": hondo, "s": float(s), "punto": Vr[i]}
        r = {"pasos": pasos, "matrices": matrices, "recorrido_mm": float(mm),
             "incisal": [_aplicar(T, I0[None])[0] for T in matrices],
             "condilos": [posicion_condilos(m, c, mov, p["s_mm"]) for p in pasos]}
        if trabajo:
            balanceo = "derecha" if trabajo == "izquierda" else "izquierda"
            r["lado_de_trabajo"] = trabajo
            con_balanceo = [p["s_mm"] for p in pasos[1:] if p[f"contactos_{balanceo}"] > 0]
            if con_balanceo:
                avisos.append(f"{mov.replace('_', ' ')}: hay contacto del lado de balanceo ({balanceo}) entre "
                              f"{min(con_balanceo):.2f} y {max(con_balanceo):.2f} mm del recorrido.")
        metidos = [p for p in pasos if p.get("dientes_metidos_mm", 0.0) > CONTACTO_MM]
        if metidos:
            hondo = max(metidos, key=lambda p: p["dientes_metidos_mm"])
            avisos.append(f"{mov.replace('_', ' ')}: manda la mesa y los dientes del paciente se meten hasta "
                          f"{hondo['dientes_metidos_mm']:.2f} mm (a {hondo['s_mm']:.2f} mm del recorrido): en un "
                          "articulador físico ahí abrirían los dientes.")
        sin_tocar = [p["s_mm"] for p in pasos if p.get("problema")]
        if sin_tocar:
            avisos.append(f"{mov.replace('_', ' ')}: en {len(sin_tocar)} paso(s) la mandíbula no encuentra el contacto "
                          f"dentro de ±{GIRO_MAX_GRADOS:g}° (desde {min(sin_tocar):.2f} mm): el recorrido salió de los "
                          "dientes o la mordida no está cerrada.")
        if Vr is not None:
            r["interferencia_mm"] = peor["mm"]
            r["interferencia_en_mm"] = peor["s"]
            r["interferencia_punto"] = peor["punto"]
            if peor["mm"] > CONTACTO_MM:
                avisos.append(f"{mov.replace('_', ' ')}: la restauración se mete {peor['mm']:.2f} mm en el antagonista "
                              f"a {peor['s']:.2f} mm del recorrido, donde los dientes del paciente ya no la dejan: "
                              "interferencia para desgastar.")
        salida[mov] = r
    out = {"movimientos": salida, "holgura_de_contacto_mm": objetivo, "tolerancia_contacto_mm": CONTACTO_MM,
           "avisos": avisos,
           "montaje": {k: m[k] for k in ("incisal", "condilo_izquierdo", "condilo_derecho", "lado_bonwill_mm",
                                         "angulo_balkwill_grados", "fuente", "mesa") if k in m},
           "condilos": c}
    if Vr is not None:
        estatica = sim.holgura_puntos(Vr, np.eye(4), en_r)
        out["restauracion"] = {"holgura_dinamica_min": minimo_r, "holgura_estatica": estatica,
                               "interferencia_max_mm": max(v["interferencia_mm"] for v in salida.values())}
    out["aprueba"] = all(not any(p.get("problema") for p in v["pasos"]) for v in salida.values()) and \
        (Vr is None or out["restauracion"]["interferencia_max_mm"] <= CONTACTO_MM)
    return out
