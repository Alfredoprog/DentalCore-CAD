"""Llave de reducción: la guía impresa para tallar, sacada del objetivo (el encerado, o el diente sano si se restaura
la misma forma).

Es una cáscara sobre el objetivo con los socavados bloqueados a lo largo de la vía de entrada (`eje`): la misma de la
férula (`ferula.disenar`, en planta), separada del objetivo por la **holgura** de asiento y con su **espesor** de pared.
Apoya en los dientes que no se tallan; sobre los que se tallan, su cara de adentro es el contorno final. Cada **ranura**
corta la llave en el plano que contiene la vía de entrada y la dirección vestíbulo-lingual del diente, desde un poco más
allá del centro del diente hasta afuera (del lado que se pide): con la llave puesta sobre el diente tallado, el hueco que
se ve (o se mide con la sonda) en la ranura es la reducción hecha más la holgura. La mitad que queda sin ranura mantiene la
llave en una pieza. Otras dos formas, sólo en la pared del lado pedido (el techo queda): la ranura **horizontal**, una
banda a la altura del punto marcado sobre la cara (muestra la reducción de la cara de lado a lado), y la **ventana en
cruz**, esa banda más una vertical del mismo largo, centradas en el punto.

Los **canales para la fresa**: un agujero perpendicular a la cara en el punto marcado, del diámetro de la fresa más la
holgura, con una torre alrededor cuya cara de arriba es el tope: con el tope de la fresa (su cuello o un anillo) apoyado
ahí, la punta entra en el diente exactamente la profundidad pedida (el largo de la fresa desde el tope hasta la punta,
del fabricante, menos la altura de la torre sobre la cara). Si la pared de la llave ya queda más lejos que eso, la fresa
no llega: avisa.

Si además se da el escaneo del diente ya tallado (`tallada`, en el mismo lugar que el objetivo), la llave mide la
reducción en cada ranura: la distancia del objetivo a lo tallado, en las caras axiales y en las oclusales o incisales.

El borde se dibuja en planta, y en planta la cara vestibular de un incisivo cae justo sobre el borde de la huella del
escaneo: un borde dibujado sobre el escaneo la dejaría afuera. Por eso, donde el borde dibujado pasa a menos de holgura +
pared + `ENVOLVER_MM` (d) del borde del escaneo, la llave llega hasta ese borde y lo pasa d: lo envuelve (baja por la
cara vestibular hasta donde llega el escaneo).

Todas las medidas —holgura, pared, el mínimo del material, el ancho de la ranura y, si se quiere el aviso, la reducción
mínima— son del profesional con su fuente (la del material, la de la impresora). Referencia del método: guías impresas de
2 mm de pared con ventanas en el centro de la cara vestibular (Guan X, Beh YH, Tew IM. Appl Sci. 2026;16(3):1488).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from distancia import mas_cercano
import trimesh

import ferula
from esqueletico import _fuente, _prisma, ESQUIRLA_MM3

# la ranura pasa este tanto el punto marcado hacia el otro lado: el borde incisal o el surco central quedan a la vista
CRUCE_MM = 1.5
# hasta dónde, desde el punto, se mira el diente en la ranura (en planta)
RADIO_DIENTE_MM = 7.0
# lo que la llave pasa del borde del escaneo, además de holgura + pared, donde lo envuelve
ENVOLVER_MM = 0.5
# por debajo de esto, la distancia del objetivo a lo tallado es la del escaneo (ruido, remallado), no una reducción
TALLADO_MM = 0.1


@dataclass
class CotasLlave:
    holgura_mm: float             # del objetivo a la cara de adentro: para que asiente
    espesor_mm: float             # la pared
    espesor_minimo_mm: float      # el mínimo del material (fabricante de la resina)
    ranura_mm: float              # ancho de cada ranura
    fuente: str
    reduccion_minima_mm: float = 0.0   # opcional: avisa donde la reducción medida queda por debajo
    fuente_reduccion: str = ""
    ranura_largo_mm: float = 0.0  # el largo de la ranura horizontal y de cada brazo de la cruz
    canal_fresa_mm: float = 0.0   # diámetro de la fresa de los canales (0 = sin canales)
    canal_fresa_largo_mm: float = 0.0   # de su tope (cuello o anillo) a la punta, del fabricante
    canal_profundidad_mm: float = 0.0   # cuánto entra en el diente (con fuente_reduccion)

    def verificar(self):
        _fuente(self.fuente)
        if not 0.0 <= self.holgura_mm <= 0.5:
            raise ValueError("la holgura de asiento va de 0 a 0,5 mm")
        if not 0.3 <= self.espesor_minimo_mm <= self.espesor_mm <= 6.0:
            raise ValueError("la pared va de 0,3 a 6 mm, y no menos que el mínimo del material")
        if not 0.8 <= self.ranura_mm <= 4.0:
            raise ValueError("la ranura va de 0,8 a 4 mm de ancho")
        if self.ranura_largo_mm and not 2.0 <= self.ranura_largo_mm <= 20.0:
            raise ValueError("el largo de la ranura horizontal o de la cruz va de 2 a 20 mm")
        if self.canal_fresa_mm:
            _fuente(self.fuente_reduccion)
            if not (0.5 <= self.canal_fresa_mm <= 3.0 and 2.0 <= self.canal_fresa_largo_mm <= 25.0
                    and 0.2 <= self.canal_profundidad_mm <= 3.0):
                raise ValueError("el canal: fresa de 0,5 a 3 mm de diámetro, de 2 a 25 mm del tope a la punta, y una "
                                 "profundidad de 0,2 a 3 mm")
        if self.reduccion_minima_mm:
            _fuente(self.fuente_reduccion)
            if not 0.2 <= self.reduccion_minima_mm <= 3.0:
                raise ValueError("la reducción mínima va de 0,2 a 3 mm")


def _region(objetivo, eje, R, Bl, d, paso_mm):
    """El contorno en planta (marco local, puntos xy) de lo dibujado más, donde pasa a menos de `d` del borde de la
    huella del escaneo, el tramo hasta ese borde y una franja de `d` por fuera; y el área sumada (mm²)."""
    import manifold3d as mf
    import cubeta

    def seccion(P):
        P = np.asarray(P, float)[:, :2]
        if (P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]).sum() < 0:
            P = P[::-1]
        return mf.CrossSection([P])
    A = seccion(Bl)
    huella = seccion(cubeta.borde_propuesto(objetivo.vertices, objetivo.faces, eje, 0.0, paso_mm) @ R.T)
    def mas(x, k):
        return x.offset(k, mf.JoinType.Round, 2.0, 48)
    # lo que está a menos de d de lo dibujado y no muy adentro de la huella: el tramo hasta el borde del escaneo
    hasta_el_borde = mas(A, d) - mas(huella, -d)
    # y la franja de d por fuera del borde del escaneo, donde lo dibujado llega cerca de él
    por_fuera = (mas(huella, d) - huella) ^ mas(A, 2 * d)
    total = A + hasta_el_borde + por_fuera
    anillos = [np.asarray(p, float) for p in total.to_polygons()]
    mayor = max(anillos, key=lambda p: abs((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum()))
    return mayor, float(total.area() - A.area())


def _a_trimesh(sol):
    m = sol.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3].astype(float), np.asarray(m.tri_verts).astype(np.int64),
                           process=False)


def _solido(Vs, Fs):
    import manifold3d as mf
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(Vs, np.float32), tri_verts=np.asarray(Fs, np.uint32)))


def _direcciones(c_xy, Bxy, centro_xy, lado):
    """La tangente de la arcada en el punto (la del tramo del borde más cercano) y la dirección vestibular (la normal en
    planta que se aleja del centro del escaneo), o la lingual si `lado` lo pide."""
    a_, b_ = Bxy, np.roll(Bxy, -1, 0)
    v = b_ - a_
    t = np.clip(((c_xy - a_) * v).sum(1) / np.maximum((v * v).sum(1), 1e-12), 0, 1)
    k = int(np.argmin(np.linalg.norm(c_xy - (a_ + t[:, None] * v), axis=1)))
    tg = v[k] / max(np.linalg.norm(v[k]), 1e-12)
    vb = np.array([-tg[1], tg[0]])
    if (c_xy - centro_xy) @ vb < 0:
        vb = -vb
    if lado == "lingual":
        vb = -vb
    elif lado != "vestibular":
        raise ValueError("el lado de la ranura es «vestibular» o «lingual»")
    return tg, vb


def _en_la_ranura(L, c, tg, vb, tipo, ancho, largo, banda=None):
    """Qué puntos (marco local) caen en la ranura: la vertical, del cruce hacia afuera a no más de `RADIO_DIENTE_MM` del
    punto; la horizontal, la banda de `ancho` a la altura del punto, `largo` a lo largo de la arcada, del lado pedido; la
    cruz, esa banda más la vertical de `ancho` y `largo` de alto, también sólo del lado pedido."""
    d = L[:, :2] - c[:2]
    u, v, z = d @ tg, d @ vb, L[:, 2] - c[2]
    if tipo == "banda":
        za, zb, atraviesa = banda
        lado_b = (np.abs(v) < RADIO_DIENTE_MM) if atraviesa else ((v >= -1.0) & (v < RADIO_DIENTE_MM))
        return lado_b & (np.abs(u) < largo / 2) & (L[:, 2] >= za) & (L[:, 2] <= zb)
    if tipo == "vertical":
        return (np.abs(u) < ancho / 2) & (v >= -CRUCE_MM) & (np.linalg.norm(d, axis=1) < RADIO_DIENTE_MM)
    lado = (v >= -1.0) & (v < RADIO_DIENTE_MM)
    banda = (np.abs(u) < largo / 2) & (np.abs(z) < ancho / 2)
    if tipo == "cruz":
        banda |= (np.abs(u) < ancho / 2) & (np.abs(z) < largo / 2)
    return lado & banda


def _medir_reduccion(objetivo, tallada, R, c, tg, vb, ancho, cotas, tipo="vertical", largo=0.0, banda=None):
    """La reducción en la ranura: el objetivo que cae en ella (`_en_la_ranura`), su distancia a lo tallado, separada en
    caras oclusales/incisales y axiales."""
    Lc = objetivo.triangles_center @ R.T
    d = Lc[:, :2] - c[:2]
    cerca = np.linalg.norm(d, axis=1) < RADIO_DIENTE_MM + largo + 1
    sub = objetivo.submesh([np.flatnonzero(cerca)], append=True)
    n = int(np.clip(sub.area / 0.02, 2000, 200000))
    P, cara = trimesh.sample.sample_surface(sub, n, seed=0)
    N = sub.face_normals[cara] @ R.T
    L = P @ R.T
    en = _en_la_ranura(L, c, tg, vb, tipo, ancho, largo, banda)
    dist = mas_cercano(tallada, P[en])[1] if en.any() else np.zeros(0)
    Nz = N[en, 2]
    tallado = dist > TALLADO_MM

    def resumen(m):
        x = dist[m & tallado]
        if not len(x):
            return None
        return {"min_mm": round(float(x.min()), 3), "p10_mm": round(float(np.percentile(x, 10)), 3),
                "mediana_mm": round(float(np.median(x)), 3),
                "max_mm": round(float(x.max()), 3), "puntos": int(len(x))}
    return {"oclusal": resumen(Nz > 0.85), "axial": resumen(np.abs(Nz) < 0.35),
            "puntos_en_la_ranura": int(en.sum()), "puntos_tallados": int(tallado.sum())}


def disenar(V, F, eje, borde, cotas: CotasLlave, ranuras=(), tallada=None, canales=(), paso_mm: float = 0.2) -> dict:
    """La llave sobre el objetivo `V, F` (escaneo abierto o modelo: el encerado sobre la arcada) con la vía de entrada
    `eje` (de los dientes hacia la llave) y el `borde` en planta. `ranuras`: [{"punto": p, "lado": "vestibular"|"lingual",
    "tipo": "vertical" (por defecto: el punto en el borde incisal o el surco central) | "horizontal" | "cruz" (el punto
    sobre la cara, a la altura que se quiere ver) | "banda" (la ventana desde la altura del punto hasta la de `hasta`, o
    hasta arriba si falta; `atraviesa`: de lado a lado, con el techo)}]. `tallada`: (V, F) del escaneo con los dientes ya tallados, en el
    mismo lugar. `canales`: un punto sobre la cara por cada canal para la fresa. Devuelve la malla, lo medido y los
    avisos."""
    import manifold3d as mf

    cotas.verificar()
    R = ferula.marco(np.asarray(eje, float))
    T = np.eye(4)[:3]
    T[:, :3] = R.T                                          # local → mundo
    objetivo = trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=False)
    B = np.asarray(borde, float)
    if len(B) < 3:
        raise ValueError("el borde de la llave necesita al menos tres puntos")
    Bl = B @ R.T
    h, w = cotas.holgura_mm, cotas.espesor_mm

    # donde el borde llega al borde del escaneo, la llave lo envuelve: en planta, la cara vestibular de un incisivo cae
    # sobre el borde de la huella, y un borde dibujado sobre el escaneo la dejaría afuera. Se suma la franja de afuera
    # de la huella que está a menos de holgura + pared + ENVOLVER_MM del borde dibujado.
    region, envuelve = _region(objetivo, eje, R, Bl, h + w + ENVOLVER_MM, paso_mm)
    Br = np.c_[region, np.zeros(len(region))] @ R
    cf = ferula.CotasFerula(separador_mm=h, retencion_mm=0.0, espesor_oclusal_mm=w, espesor_periferico_mm=w,
                            impronta_mm=0.0, espesor_minimo_mm=cotas.espesor_minimo_mm, fuente=cotas.fuente)
    r = ferula.disenar(V, F, eje, Br, cf, paso_mm=paso_mm, solo_en_planta=True)
    if "vertices" not in r:
        raise ValueError("con ese borde no queda llave: " + "; ".join(r["avisos"]))
    avisos = [a.replace("férula", "llave") for a in r["avisos"]
              if not a.startswith("el espesor de la férula baja") and not a.startswith("quedaron")]
    if r["sueltas_area_mm2"]:
        avisos.append(f"la cáscara dejó {len(r['sueltas_area_mm2'])} pedazo(s) aparte, de "
                      f"{', '.join(f'{x:.1f}'.replace('.', ',') for x in r['sueltas_area_mm2'])} mm² de superficie: se "
                      f"descartaron (si alguno es grande, el borde cortó la llave: revisarlo)")
    llave = _solido(r["vertices"], r["caras"]) ^ _prisma(mf, np.c_[region, np.zeros(len(region))], T)
    # donde envuelve el borde, la llave no baja de donde termina el escaneo
    z_min = float((objetivo.vertices @ R.T)[:, 2].min())
    llave = llave ^ mf.Manifold.cube([2000.0, 2000.0, 2000.0]).translate([-1000.0, -1000.0, z_min]).transform(T)
    # recortada al borde, la llave es el pedazo mayor; lo demás (astillas de la cáscara bajo el tejido) se descarta y se dice
    piezas = sorted((p for p in llave.decompose() if p.volume() > ESQUIRLA_MM3), key=lambda p: -p.volume())
    if not piezas:
        raise ValueError("con ese borde no queda llave")
    llave = piezas[0]
    otros = [round(float(p.volume()), 1) for p in piezas[1:]]
    if otros:
        avisos.append(f"recortada al borde, la cáscara dejó {len(otros)} pedazo(s) aparte, de "
                      f"{', '.join(f'{x:.1f}'.replace('.', ',') for x in otros)} mm³: no son parte de la llave y se "
                      f"descartaron (si alguno es grande, revisar el borde)")
    medido = {"holgura": r["separador"], "descartado_mm2": r["sueltas_area_mm2"], "descartado_mm3": otros,
              "envuelve_el_borde_mm2": round(envuelve, 1),
              "borde_usado": [[round(float(x), 3) for x in q] for q in Br]}

    Lv = objetivo.vertices @ R.T
    z0, z1 = float(Lv[:, 2].min()) - 10.0, float(Lv[:, 2].max()) + 10.0
    centro = Lv[:, :2].mean(0)
    malla_tallada = trimesh.Trimesh(*map(np.asarray, tallada), process=False) if tallada is not None else None
    info = []
    for rr in ranuras:
        c = np.asarray(rr["punto"], float) @ R.T
        tg, vb = _direcciones(c[:2], Bl[:, :2], centro, rr.get("lado"))
        a = cotas.ranura_mm / 2
        lejos = RADIO_DIENTE_MM + 25.0
        tipo = rr.get("tipo") or "vertical"
        if tipo not in ("vertical", "horizontal", "cruz", "banda"):
            raise ValueError("la ranura es «vertical», «horizontal», «cruz» o «banda»")
        if tipo != "vertical" and not cotas.ranura_largo_mm:
            raise ValueError(f"una ranura {tipo} necesita su largo")
        lg = cotas.ranura_largo_mm / 2

        def caja_planta(u0, u1, v0, v1, zz0, zz1):
            Q = np.array([c[:2] + tg * u0 + vb * v0, c[:2] + tg * u1 + vb * v0,
                          c[:2] + tg * u1 + vb * v1, c[:2] + tg * u0 + vb * v1])
            if (Q[:, 0] * np.roll(Q[:, 1], -1) - np.roll(Q[:, 0], -1) * Q[:, 1]).sum() < 0:
                Q = Q[::-1]
            return mf.Manifold.extrude(mf.CrossSection([Q]), zz1 - zz0).translate([0.0, 0.0, zz0]).transform(T)
        banda = None
        if tipo == "vertical":
            caja = caja_planta(-a, a, -CRUCE_MM, lejos, z0, z1)
        elif tipo == "banda":
            # la ventana entre dos alturas (la del punto y la de `hasta`, o hasta arriba de todo): sólo la pared del lado
            # pedido, o de lado a lado (`atraviesa`: el techo y las dos paredes, para el borde incisal)
            zb = float(np.asarray(rr["hasta"], float) @ R[2]) if rr.get("hasta") is not None else z1
            if zb < c[2] + 0.3:
                raise ValueError("la ventana en banda necesita su borde de arriba más alto que el de abajo")
            banda = (float(c[2]), zb, bool(rr.get("atraviesa")))
            caja = caja_planta(-lg, lg, -lejos if banda[2] else -1.0, lejos, c[2], zb)
        else:
            # sólo la pared del lado pedido: desde 1 mm adentro del diente (ahí no hay llave) hacia afuera
            caja = caja_planta(-lg, lg, -1.0, lejos, c[2] - a, c[2] + a)
            if tipo == "cruz":
                caja = caja + caja_planta(-a, a, -1.0, lejos, c[2] - lg, c[2] + lg)
        quita = (llave ^ caja).volume()
        llave = llave - caja
        fila = {"lado": rr.get("lado"), "tipo": tipo, "volumen_quitado_mm3": round(float(quita), 2),
                "corta": bool(quita > 1e-3)}
        if not fila["corta"]:
            avisos.append("una ranura no corta la llave: el punto quedó fuera del borde")
        if malla_tallada is not None:
            fila["reduccion"] = _medir_reduccion(objetivo, malla_tallada, R, c, tg, vb, cotas.ranura_mm, cotas, tipo,
                                                 cotas.ranura_largo_mm, banda)
            red = fila["reduccion"]
            if not red["puntos_tallados"]:
                avisos.append("en una ranura el diente no está tallado (el objetivo y lo tallado coinciden ahí): "
                              "revisar el punto o el escaneo")
            elif cotas.reduccion_minima_mm:
                # contra la mediana: hacia el margen la reducción siempre llega a cero (ahí termina la preparación)
                for cara, nombre in (("oclusal", "oclusal o incisal"), ("axial", "axial")):
                    x = red[cara]
                    if x and x["mediana_mm"] < cotas.reduccion_minima_mm:
                        avisos.append(f"en una ranura la reducción {nombre} es de {x['mediana_mm']:.2f} mm (mediana), "
                                      f"menos que los {cotas.reduccion_minima_mm:.2f} mm pedidos "
                                      f"({cotas.fuente_reduccion})".replace(".", ","))
        info.append(fila)
    medido["ranuras"] = info

    # los canales para la fresa: perpendiculares a la cara (la normal alisada a 1,5 mm), con la torre del tope
    canal_info, canal_ejes = [], []
    if len(canales):
        if not cotas.canal_fresa_mm:
            raise ValueError("hay canales marcados pero faltan la fresa y la profundidad")
        from scipy.spatial import cKDTree
        arbol = cKDTree(objetivo.triangles_center)
        r_aguj = cotas.canal_fresa_mm / 2 + h
        r_torre = r_aguj + cotas.espesor_minimo_mm
        alto_tope = cotas.canal_fresa_largo_mm - cotas.canal_profundidad_mm   # del objetivo a la cara del tope
        for P in np.asarray(canales, float).reshape(-1, 3):
            q, _, _ = mas_cercano(objetivo, P[None])
            q = q[0]
            ks = arbol.query_ball_point(q, 1.5)
            n = (objetivo.face_normals[ks] * objetivo.area_faces[ks, None]).sum(0)
            n /= max(np.linalg.norm(n), 1e-12)
            x = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
            x /= np.linalg.norm(x)
            M = np.eye(4)[:3]
            M[:, 0], M[:, 1], M[:, 2], M[:, 3] = x, np.cross(n, x), n, q
            # la pared de la llave en esa dirección: hasta dónde llega desde la cara
            loc, _, _ = _a_trimesh(llave).ray.intersects_location([q + n * 0.01], [n], multiple_hits=True)
            t_pared = float(np.max((loc - q) @ n)) if len(loc) else 0.0
            fila = {"alto_del_tope_mm": round(alto_tope, 3), "pared_mm": round(t_pared, 3)}
            if alto_tope < t_pared + 0.05:
                fila["llega"] = False
                avisos.append(f"un canal: la pared de la llave ya está a {t_pared:.2f} mm de la cara y el tope de la fresa "
                              f"tendría que quedar a {alto_tope:.2f}: la fresa no llega a la profundidad pedida (una fresa "
                              f"más larga o una pared más fina)".replace(".", ","))
            else:
                fila["llega"] = True
                torre = mf.Manifold.cylinder(alto_tope - (h + 0.3 * w), r_torre, r_torre, 32).translate(
                    [0.0, 0.0, h + 0.3 * w]).transform(M)
                llave = llave + torre
            aguj = mf.Manifold.cylinder(alto_tope + 6.0, r_aguj, r_aguj, 32).translate([0.0, 0.0, -1.0]).transform(M)
            llave = llave - aguj
            canal_ejes.append((q, n))
            canal_info.append(fila)
    medido["canales"] = canal_info

    piezas = [p for p in llave.decompose() if p.volume() > ESQUIRLA_MM3]
    if len(piezas) > 1:
        avisos.append(f"la llave quedó en {len(piezas)} pedazos: una ranura la partió (cambiarla de lado o achicarla)")
    llave = mf.Manifold.batch_boolean(piezas, mf.OpType.Add) if piezas else llave
    m = llave.to_mesh()
    Vk = np.asarray(m.vert_properties)[:, :3].astype(float)
    Fk = np.asarray(m.tri_verts).astype(np.int64)
    malla = trimesh.Trimesh(Vk, Fk, process=False)
    # lo más cerca que queda la llave del objetivo: la holgura (si baja de ella, la llave no asienta). Sin el último
    # medio milímetro de abajo: ahí la llave se corta donde termina el escaneo, sobre su borde abierto, y no asienta
    arriba = Vk[(Vk @ R.T)[:, 2] > z_min + 0.5] if len(Vk) else Vk
    al = mas_cercano(objetivo, arriba[:: max(1, len(arriba) // 20000)])[1] if len(arriba) else np.array([0.0])
    medido["al_objetivo_min_mm"] = round(float(al.min()), 3)
    # cada canal medido sobre la malla: el eje libre (la fresa pasa) y la cara del tope (desde arriba, por el anillo
    # entre el agujero y el borde de la torre): la profundidad = el largo de la fresa menos esa altura
    for fila, (q, n) in zip(canal_info, canal_ejes):
        loc, _, _ = malla.ray.intersects_location([q - n * 0.5], [n], multiple_hits=True)
        fila["libre"] = not len(loc)
        if fila["llega"]:
            r_med = (cotas.canal_fresa_mm / 2 + h + cotas.canal_fresa_mm / 2 + h + cotas.espesor_minimo_mm) / 2
            x = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
            x /= np.linalg.norm(x)
            o = np.array([q + n * (fila["alto_del_tope_mm"] + 5.0) + r_med * (np.cos(t) * x + np.sin(t) * np.cross(n, x))
                          for t in np.linspace(0, 2 * np.pi, 8, endpoint=False)])
            loc, rayo, _ = malla.ray.intersects_location(o, np.repeat(-n[None], len(o), 0), multiple_hits=False)
            if len(loc):
                tope = float(np.median((loc - q) @ n))
                fila["tope_medido_mm"] = round(tope, 3)
                fila["profundidad_mm"] = round(cotas.canal_fresa_largo_mm - tope, 3)
        if not fila["libre"]:
            avisos.append("un canal no quedó libre: la fresa no pasa")
    estanca = bool(malla.is_watertight)
    aprueba = estanca and len(piezas) == 1 and all(f["corta"] for f in info) and \
        all(f["llega"] and f["libre"] for f in canal_info) and \
        not any(a.startswith("en una ranura el diente no está tallado") for a in avisos)
    return {"vertices": Vk, "caras": Fk, "aprueba": aprueba, "avisos": avisos, "medido": medido, "estanca": estanca,
            "cuerpos": len(piezas), "volumen_mm3": round(float(llave.volume()), 1)}


#: las etapas de la carilla, en orden (Guan X, Liu C, Teoh FS, Beh YH, Tew IM. Appl Sci. 2025;15(9):4975: cuatro plantillas
#: que se asientan una por vez sobre el modelo con la vía de entrada; cada una guía un paso)
ETAPAS = ("incisal", "vestibular_incisal", "vestibular_cervical", "cervical")
NOMBRE_ETAPA = {"incisal": "reducción incisal", "vestibular_incisal": "vestibular, mitad incisal",
                "vestibular_cervical": "vestibular, mitad cervical", "cervical": "margen cervical"}


#: el número de la etapa, en hueco sobre el techo de la guía: geometría de rótulo, no clínica. El alto se lee a simple vista
#: sobre una pieza impresa; la profundidad es varias capas de una impresora de resina (25–100 µm), para que se vea después
#: del post-curado. Debajo tiene que quedar el mínimo del material: si no, no se graba y se dice
NUMERO_ALTO_MM = 3.0
NUMERO_HONDO_MM = 0.4


def _numerar(Vg, Fg, R, c_xy, tg, texto, desde_mm, minimo_mm):
    """Graba `texto` en hueco sobre la cara de arriba de la guía, a lo largo de la arcada desde `c_xy` (en planta, marco
    local) a `desde_mm` hacia un lado o el otro (el primero donde entra). Cada celda de la grilla 5 × 7 baja
    `NUMERO_HONDO_MM` desde la altura del techo en esa celda. Devuelve (V, F, info) o (None, None, motivo)."""
    import manifold3d as mf
    from grabar_id import _mascara_texto

    M = _mascara_texto(texto)                                 # (7, ancho), fila 0 arriba
    celda = NUMERO_ALTO_MM / 7
    alto, ancho = M.shape
    up = np.array([-tg[1], tg[0]])                            # en planta, el «arriba» del texto (leído desde arriba)
    guia = trimesh.Trimesh(Vg, Fg, process=False)
    Lg = Vg @ R.T
    z_arriba = float(Lg[:, 2].max()) + 5.0
    T = np.eye(4)[:3]
    T[:, :3] = R.T
    for signo in (1.0, -1.0):
        centro = c_xy + signo * tg * (desde_mm + ancho * celda / 2)
        cajas, faltan, fino = [], 0, 0
        for fy in range(alto):
            for fx in range(ancho):
                if not M[fy, fx]:
                    continue
                xy = centro + tg * ((fx + 0.5 - ancho / 2) * celda) + up * ((alto / 2 - fy - 0.5) * celda)
                o = np.r_[xy, z_arriba] @ R
                loc, _, _ = guia.ray.intersects_location([o], [-R[2]], multiple_hits=True)
                if len(loc) < 2:
                    faltan += 1
                    continue
                zz = np.sort((np.asarray(loc) @ R[2]))[::-1]
                if zz[0] - zz[1] < NUMERO_HONDO_MM + minimo_mm:
                    fino += 1
                    continue
                Q = np.array([xy + (-tg - up) * celda / 2, xy + (tg - up) * celda / 2, xy + (tg + up) * celda / 2,
                              xy + (-tg + up) * celda / 2])
                if (Q[:, 0] * np.roll(Q[:, 1], -1) - np.roll(Q[:, 0], -1) * Q[:, 1]).sum() < 0:
                    Q = Q[::-1]
                h0 = float(zz[0]) - NUMERO_HONDO_MM
                cajas.append(mf.Manifold.extrude(mf.CrossSection([Q]), 5.0).translate([0.0, 0.0, h0]).transform(T))
        if faltan or fino:
            continue
        sol = _solido(Vg, Fg) - mf.Manifold.batch_boolean(cajas, mf.OpType.Add)
        m = sol.to_mesh()
        return (np.asarray(m.vert_properties)[:, :3].astype(float), np.asarray(m.tri_verts).astype(np.int64),
                {"texto": texto, "celdas": len(cajas), "centro_planta": [round(float(x), 3) for x in centro],
                 "alto_mm": NUMERO_ALTO_MM, "hondo_mm": NUMERO_HONDO_MM})
    return None, None, (f"no se grabó el número {texto}: a los dos lados del diente el techo no alcanza (fuera de la "
                        f"llave o con menos de {NUMERO_HONDO_MM + minimo_mm:.1f} mm de pared)").replace(".", ",")


def disenar_etapas(V, F, eje, borde, cotas: CotasLlave, incisal, division, margen, profundidades: dict,
                   talladas: dict | None = None, canales: dict | None = None, paso_mm: float = 0.2,
                   numerar: bool = True) -> dict:
    """Las GUÍAS POR ETAPA de una carilla: una llave por paso, cada una con la ventana sobre lo que se talla en ese paso, y
    todas sobre el mismo objetivo sin tallar (asientan en los vecinos, que no se tocan; se ponen de a una, como en el
    método publicado). Los tres puntos son del diente: `incisal` en el borde incisal, `division` sobre la cara
    vestibular donde se separan los dos planos, `margen` sobre la cara a la altura del margen. `profundidades`: {etapa:
    mm} con las que se van a hacer (sólo las etapas pedidas; la fuente en `cotas.fuente_reduccion`).

      · incisal: ventana de lado a lado (con el techo) desde el borde incisal menos su profundidad hacia arriba: el piso
        de la ventana es la altura del borde ya reducido;
      · vestibular, mitad incisal: la pared vestibular entre la división y el borde incisal;
      · vestibular, mitad cervical: la pared vestibular entre el margen y la división;
      · margen cervical: una banda del ancho de la ranura centrada en el margen.

    El ancho de cada ventana a lo largo de la arcada es `cotas.ranura_largo_mm` (el del diente). `canales`: {etapa:
    [puntos]}: canales para la fresa con tope a la profundidad de esa etapa (fresa en `cotas`). `talladas`: {etapa: (V, F)}
    el escaneo después de ese paso: se mide la reducción en su ventana (incisal en las caras incisales; las otras en las
    axiales) contra la pedida. Con `numerar`, cada guía lleva grabado su número de orden sobre el techo, encima del
    vecino (`_numerar`). Devuelve una llave por etapa."""
    import dataclasses

    _fuente(cotas.fuente_reduccion)
    if not cotas.ranura_largo_mm:
        raise ValueError("las ventanas por etapa necesitan su ancho a lo largo de la arcada (el del diente)")
    pedidas = [e for e in ETAPAS if e in profundidades]
    if not pedidas or set(profundidades) - set(ETAPAS):
        raise ValueError("las etapas son: " + ", ".join(ETAPAS))
    for e in pedidas:
        if not 0.2 <= float(profundidades[e]) <= 3.0:
            raise ValueError(f"la profundidad de la etapa «{NOMBRE_ETAPA[e]}» va de 0,2 a 3 mm")
    R = ferula.marco(np.asarray(eje, float))
    e3 = R[2]
    Pi, Pd, Pm = (np.asarray(p, float) for p in (incisal, division, margen))
    zi, zd, zm = Pi @ e3, Pd @ e3, Pm @ e3
    if not zi > zd + 0.5 > zm + 1.0:
        raise ValueError("los puntos van del borde incisal (arriba) a la división y al margen (abajo), a lo largo de la "
                         "vía de entrada, con al menos 1 mm entre la división y el margen")
    if "incisal" in profundidades and float(profundidades["incisal"]) >= zi - zd:
        raise ValueError("la reducción incisal llega más abajo que la división de la cara vestibular")
    a = cotas.ranura_mm / 2
    sobre = lambda P, z: P + (z - P @ e3) * e3        # noqa: E731  el punto llevado a esa altura por la vía de entrada
    ventana = {
        "incisal": lambda h: {"punto": sobre(Pi, zi - h), "lado": "vestibular", "tipo": "banda", "atraviesa": True},
        "vestibular_incisal": lambda h: {"punto": Pd, "hasta": Pi, "lado": "vestibular", "tipo": "banda"},
        "vestibular_cervical": lambda h: {"punto": Pm, "hasta": Pd, "lado": "vestibular", "tipo": "banda"},
        "cervical": lambda h: {"punto": sobre(Pm, zm - a), "hasta": sobre(Pm, zm + a), "lado": "vestibular",
                               "tipo": "banda"},
    }
    canales, talladas = canales or {}, talladas or {}
    guias, avisos = [], []
    for k, e in enumerate(pedidas, 1):
        h = float(profundidades[e])
        ce = dataclasses.replace(cotas, canal_profundidad_mm=h if canales.get(e) else cotas.canal_profundidad_mm,
                                 reduccion_minima_mm=0.0)
        r = disenar(V, F, eje, borde, ce, ranuras=[ventana[e](h)], tallada=talladas.get(e),
                    canales=canales.get(e, ()), paso_mm=paso_mm)
        if numerar:
            # el número del paso sobre el techo, encima del vecino: a lo largo de la arcada, pasando la ventana
            c_xy = (Pi @ R.T)[:2]
            tg, _ = _direcciones(c_xy, (np.asarray(borde, float) @ R.T)[:, :2], (np.asarray(V, float) @ R.T)[:, :2].mean(0),
                                 "vestibular")
            Vn, Fn, info = _numerar(r["vertices"], r["caras"], R, c_xy, tg, str(k), cotas.ranura_largo_mm / 2 + 1.0,
                                    cotas.espesor_minimo_mm)
            if Vn is None:
                r["avisos"].append(info)
                r["numero"] = None
            else:
                tm = trimesh.Trimesh(Vn, Fn, process=False)
                r.update(vertices=Vn, caras=Fn, estanca=bool(tm.is_watertight), numero=info,
                         volumen_mm3=round(float(tm.volume), 1))
                r["aprueba"] = r["aprueba"] and r["estanca"]
        fila = {"etapa": e, "orden": k, "nombre": NOMBRE_ETAPA[e], "profundidad_mm": h, **r}
        red = r["medido"]["ranuras"][0].get("reduccion")
        if red is not None:
            x = red["oclusal" if e == "incisal" else "axial"]
            fila["reduccion_medida_mm"] = x["mediana_mm"] if x else None
            if x is None:
                r["avisos"].append("en la ventana el diente no está tallado")
                fila["aprueba"] = False
            elif x["mediana_mm"] < h:
                r["avisos"].append(f"la reducción medida es de {x['mediana_mm']:.2f} mm (mediana), menos que los {h:.2f} "
                                   f"pedidos ({cotas.fuente_reduccion})".replace(".", ","))
        avisos += [f"guía {k} ({NOMBRE_ETAPA[e]}): {x}" for x in r["avisos"]]
        guias.append(fila)
    return {"guias": guias, "avisos": avisos, "aprueba": all(g["aprueba"] for g in guias),
            "procedencia": {"metodo": "una llave por etapa, cada una sola sobre el objetivo sin tallar "
                                      "(llave_reduccion.disenar_etapas)",
                            "referencia": "Guan X, Liu C, Teoh FS, Beh YH, Tew IM. Innovative Stackable Multijet-Printed "
                                          "Templates for Precise Veneer Preparation. Appl Sci. 2025;15(9):4975",
                            "fuente": cotas.fuente_reduccion}}
