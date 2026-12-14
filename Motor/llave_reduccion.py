"""Llave de reducción: la guía impresa para tallar, sacada del objetivo (el encerado, o el diente sano si se restaura
la misma forma).

Es una cáscara sobre el objetivo con los socavados bloqueados a lo largo de la vía de entrada (`eje`): la misma de la
férula (`ferula.disenar`, en planta), separada del objetivo por la **holgura** de asiento y con su **espesor** de pared.
Apoya en los dientes que no se tallan; sobre los que se tallan, su cara de adentro es el contorno final. Cada **ranura**
corta la llave en el plano que contiene la vía de entrada y la dirección vestíbulo-lingual del diente, desde un poco más
allá del centro del diente hasta afuera (del lado que se pide): con la llave puesta sobre el diente tallado, el hueco que
se ve (o se mide con la sonda) en la ranura es la reducción hecha más la holgura. La mitad que queda sin ranura mantiene la
llave en una pieza.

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

    def verificar(self):
        _fuente(self.fuente)
        if not 0.0 <= self.holgura_mm <= 0.5:
            raise ValueError("la holgura de asiento va de 0 a 0,5 mm")
        if not 0.3 <= self.espesor_minimo_mm <= self.espesor_mm <= 6.0:
            raise ValueError("la pared va de 0,3 a 6 mm, y no menos que el mínimo del material")
        if not 0.8 <= self.ranura_mm <= 4.0:
            raise ValueError("la ranura va de 0,8 a 4 mm de ancho")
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


def _medir_reduccion(objetivo, tallada, R, c, tg, vb, ancho, cotas):
    """La reducción en la ranura: el objetivo junto al plano de la ranura (del cruce hacia afuera, a no más de
    `RADIO_DIENTE_MM` del punto), su distancia a lo tallado, separada en caras oclusales/incisales y axiales."""
    Lc = objetivo.triangles_center @ R.T
    d = Lc[:, :2] - c[:2]
    cerca = np.linalg.norm(d, axis=1) < RADIO_DIENTE_MM + 1
    sub = objetivo.submesh([np.flatnonzero(cerca)], append=True)
    n = int(np.clip(sub.area / 0.02, 2000, 200000))
    P, cara = trimesh.sample.sample_surface(sub, n, seed=0)
    N = sub.face_normals[cara] @ R.T
    L = P @ R.T
    d = L[:, :2] - c[:2]
    en = (np.abs(d @ tg) < ancho / 2) & (d @ vb >= -CRUCE_MM) & (np.linalg.norm(d, axis=1) < RADIO_DIENTE_MM)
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


def disenar(V, F, eje, borde, cotas: CotasLlave, ranuras=(), tallada=None, paso_mm: float = 0.2) -> dict:
    """La llave sobre el objetivo `V, F` (escaneo abierto o modelo: el encerado sobre la arcada) con la vía de entrada
    `eje` (de los dientes hacia la llave) y el `borde` en planta. `ranuras`: [{"punto": p (sobre el diente: el borde
    incisal o el surco central), "lado": "vestibular"|"lingual"}]. `tallada`: (V, F) del escaneo con los dientes ya
    tallados, en el mismo lugar. Devuelve la malla, lo medido y los avisos."""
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
        Q = np.array([c[:2] - tg * a - vb * CRUCE_MM, c[:2] + tg * a - vb * CRUCE_MM,
                      c[:2] + tg * a + vb * lejos, c[:2] - tg * a + vb * lejos])
        if (Q[:, 0] * np.roll(Q[:, 1], -1) - np.roll(Q[:, 0], -1) * Q[:, 1]).sum() < 0:
            Q = Q[::-1]
        caja = mf.Manifold.extrude(mf.CrossSection([Q]), z1 - z0).translate([0.0, 0.0, z0]).transform(T)
        quita = (llave ^ caja).volume()
        llave = llave - caja
        fila = {"lado": rr.get("lado"), "volumen_quitado_mm3": round(float(quita), 2), "corta": bool(quita > 1e-3)}
        if not fila["corta"]:
            avisos.append("una ranura no corta la llave: el punto quedó fuera del borde")
        if malla_tallada is not None:
            fila["reduccion"] = _medir_reduccion(objetivo, malla_tallada, R, c, tg, vb, cotas.ranura_mm, cotas)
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
    estanca = bool(malla.is_watertight)
    aprueba = estanca and len(piezas) == 1 and all(f["corta"] for f in info) and \
        not any(a.startswith("en una ranura el diente no está tallado") for a in avisos)
    return {"vertices": Vk, "caras": Fk, "aprueba": aprueba, "avisos": avisos, "medido": medido, "estanca": estanca,
            "cuerpos": len(piezas), "volumen_mm3": round(float(llave.volume()), 1)}
