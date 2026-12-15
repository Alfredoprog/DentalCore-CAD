"""Esquelético (prótesis parcial removible): el paralelizado del pilar, el brazo del retenedor y el apoyo oclusal.

El paralelizado es lo que hace el paralelígrafo: con la vía de inserción (`eje`) vertical, el **ecuador** del pilar es su
línea de máxima convexidad, y el **socavado** a la profundidad d es la línea donde la cara del diente queda d mm por
dentro de la vertical que toca el ecuador (lo que mide la galga). Se mide por sectores alrededor del eje del pilar: en
cada uno, rayos horizontales desde afuera hacia el eje dan el perfil r(z) de la cara; el ecuador es el r máximo y el
socavado d la primera altura, por debajo, donde r cae d.

El brazo es una media caña que se afina hacia la punta: la cara plana copia el diente (cada punto proyectado sobre la
superficie, como el colado sobre el modelo refractario), la curva va por fuera. El retentivo corre por encima del
ecuador los dos primeros tercios y en el último baja hasta que la punta queda en la línea de socavado elegida; el
recíproco va entero por encima. El anular es el mismo brazo por la vuelta larga. La barra en I entra desde la encía: la
punta en el socavado, toca el diente lo pedido hacia cervical y de ahí baja y sale al origen a `alivio_mm` del tejido. El apoyo es una cuchara sobre la cara oclusal, desde el borde del diente hacia el centro.

Todas las medidas (profundidad del socavado, anchos y espesor del brazo, largo, ancho y espesor del apoyo) son del
profesional con su fuente: dependen de la aleación y del diente, y el módulo se niega sin ella.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from distancia import mas_cercano
import trimesh

import ferula

SECTORES = 120             # cada 3° alrededor del pilar
PASO_Z_MM = 0.05           # el perfil r(z), cada 0,05 mm a lo largo del eje
RADIO_DESDE_MM = 9.0       # los rayos salen de acá hacia el eje (más ancho que un molar)
PUNTOS_SECCION = 8         # la media caña, de borde a borde
#: el perfil de cada sector se recorre desde oclusal hacia abajo: crece hasta el ecuador, baja hacia el cuello, y
#: cuando vuelve a crecer más que esto (o salta) ya es otra superficie —la encía, el paladar, el vecino— y se corta ahí
VUELVE_A_CRECER_MM = 0.1
CENTRADO_MM = 0.05
CENTRADO_VUELTAS = 3
SALTO_MM = 0.5
PASO_BRAZO_MM = 0.2        # secciones a lo largo del brazo
#: lo que la unión deja suelto por debajo de esto son esquirlas de la booleana (donde la cara interna del apoyo o del
#: brazo y la cáscara copian la misma superficie del diente): se descartan. Una pieza suelta de verdad son varios mm³
ESQUIRLA_MM3 = 0.05


def _local(eje, centro):
    R = ferula.marco(np.asarray(eje, float))
    c = np.asarray(centro, float)
    return R, c, (lambda P: (np.asarray(P, float) - c) @ R.T), (lambda Q: np.asarray(Q, float) @ R + c)


def _recorte(V, F, centro, eje, radio):
    """La parte de la malla a menos de `radio` del eje del pilar: los rayos no ven la arcada entera."""
    R, c, a_local, _ = _local(eje, centro)
    L = a_local(V)
    dentro = np.hypot(L[:, 0], L[:, 1]) <= radio
    caras = F[dentro[F].any(axis=1)]
    usados = np.unique(caras)
    nuevo = -np.ones(len(V), int)
    nuevo[usados] = np.arange(len(usados))
    return trimesh.Trimesh(V[usados], nuevo[caras], process=False)


class Paralelizado:
    """El perfil del pilar por sectores, con su ecuador. Todo en el marco del eje (z = vía de inserción)."""

    def __init__(self, V, F, eje, centro):
        """`centro` es el clic del usuario, que nunca cae en el centro: con el eje corrido el perfil se mide de costado
        y la cara del brazo queda torcida. Por eso, medido el ecuador, el eje se lleva a su centroide y se vuelve a
        medir, hasta que se mueva menos de CENTRADO_MM."""
        V, F, c = np.asarray(V, float), np.asarray(F), np.asarray(centro, float)
        for _ in range(CENTRADO_VUELTAS + 1):
            self._medir(V, F, eje, c)
            ok = ~np.isnan(self.ecuador_r)
            if ok.sum() < SECTORES // 2:
                break
            x, y = self.ecuador_r[ok] * np.cos(self.th[ok]), self.ecuador_r[ok] * np.sin(self.th[ok])
            cruz = x * np.roll(y, -1) - np.roll(x, -1) * y               # el centroide del polígono (área), no
            area = cruz.sum() / 2                                         # el promedio de los puntos
            cx, cy = ((x + np.roll(x, -1)) * cruz).sum() / (6 * area), ((y + np.roll(y, -1)) * cruz).sum() / (6 * area)
            self.corrimiento_mm = float(np.hypot(cx, cy))
            if self.corrimiento_mm < CENTRADO_MM:
                break
            c = self.a_mundo(np.array([cx, cy, 0.0]))

    def _medir(self, V, F, eje, centro):
        self.R, self.c, self.a_local, self.a_mundo = _local(eje, centro)
        self.m = _recorte(V, F, centro, eje, RADIO_DESDE_MM + 1.0)
        L = self.a_local(self.m.vertices)
        cerca = np.hypot(L[:, 0], L[:, 1]) <= RADIO_DESDE_MM
        if not cerca.any():
            raise ValueError("no hay superficie alrededor del centro del pilar")
        self.z = np.arange(L[cerca, 2].min() + PASO_Z_MM / 2, L[cerca, 2].max(), PASO_Z_MM)
        self.th = np.arange(SECTORES) * 2 * np.pi / SECTORES
        self.r = np.stack([self._perfil(t, self.z) for t in self.th])     # NaN donde no hay cara
        self.ecuador_z = np.full(SECTORES, np.nan)
        self.ecuador_r = np.full(SECTORES, np.nan)
        self.desde = np.zeros(SECTORES, int)        # el índice más bajo del perfil que todavía es el pilar
        for i in range(SECTORES):
            fila = self.r[i]
            if np.all(np.isnan(fila)):
                continue
            arriba = int(np.nonzero(~np.isnan(fila))[0].max())
            maximo, minimo, bajando, corte = -np.inf, np.inf, False, 0
            for j in range(arriba, -1, -1):
                rj = fila[j]
                if np.isnan(rj) or (bajando and abs(rj - fila[j + 1]) > SALTO_MM):   # arriba, en una cara oclusal
                    corte = j + 1                                                   # plana, r cambia rápido sin saltar
                    break
                if not bajando:
                    maximo = max(maximo, rj)
                    bajando = rj < maximo - VUELVE_A_CRECER_MM / 2
                    minimo = rj
                else:
                    minimo = min(minimo, rj)
                    if rj > minimo + VUELVE_A_CRECER_MM:
                        corte = j + 1
                        break
            self.desde[i] = corte
            fila = np.where(np.arange(len(fila)) >= corte, fila, np.nan)
            k = int(np.nanargmax(fila))
            zk, rk = self.z[k], fila[k]
            if 0 < k < len(fila) - 1 and not np.isnan(fila[k - 1]) and not np.isnan(fila[k + 1]):
                a, b, cc = fila[k - 1], fila[k], fila[k + 1]          # el vértice de la parábola por los tres
                den = a - 2 * b + cc
                if den < 0:
                    t = 0.5 * (a - cc) / den
                    zk, rk = zk + t * PASO_Z_MM, b - 0.25 * (a - cc) * t
            self.ecuador_z[i], self.ecuador_r[i] = zk, rk

    def _perfil(self, theta, z):
        """r de la cara a cada altura z en el semiplano del ángulo theta: el corte por el plano que contiene al eje,
        lo más afuera de cada altura (lo primero que toca, viniendo de afuera en horizontal)."""
        nl = np.array([-np.sin(theta), np.cos(theta), 0.0])
        S = trimesh.intersections.mesh_plane(self.m, nl @ self.R, self.c)
        z = np.atleast_1d(z).astype(float)
        if len(S) == 0:
            return np.full(len(z), np.nan)
        S = self.a_local(S.reshape(-1, 3)).reshape(-1, 2, 3)
        rho = S[..., 0] * np.cos(theta) + S[..., 1] * np.sin(theta)
        zs = S[..., 2]
        z0, z1 = zs.min(1), zs.max(1)
        cruza = (z0[:, None] <= z[None]) & (z[None] <= z1[:, None]) & (z1 > z0)[:, None]
        t = (z[None] - zs[:, :1]) / np.where(zs[:, 1:] != zs[:, :1], zs[:, 1:] - zs[:, :1], 1.0)
        r = rho[:, :1] + t * (rho[:, 1:] - rho[:, :1])
        r = np.where(cruza & (r > 0), r, -np.inf)
        out = r.max(0)
        return np.where(np.isfinite(out), out, np.nan)

    def _rayos(self, o_local, d_local):
        """Distancia del origen al primer toque, para rayos en el marco local (NaN si no toca). Sólo rayos a lo largo
        del eje (± z local): son los cruces de la vertical (`distancia.columnas`)."""
        from distancia import columnas
        o, d = np.asarray(o_local, float), np.asarray(d_local, float)
        if not np.allclose(np.abs(d[:, 2]), 1.0):
            raise ValueError("_rayos: sólo rayos a lo largo del eje del pilar")
        ip, z = columnas(self.m.vertices - self.c, self.m.faces, self.R, o[:, :2])
        s = (z - o[ip, 2]) * np.sign(d[ip, 2])                # hacia adelante del rayo
        t = np.full(len(o), np.inf)
        adelante = s >= 0
        np.minimum.at(t, ip[adelante], s[adelante])
        t[~np.isfinite(t)] = np.nan
        return t

    def _sector(self, theta):
        i = np.mod(np.asarray(theta, float), 2 * np.pi) / (2 * np.pi / SECTORES)
        i0 = np.floor(i).astype(int) % SECTORES
        return i0, (i0 + 1) % SECTORES, i - np.floor(i)

    def ecuador(self, theta):
        """(z, r) del ecuador en el ángulo `theta` (interpolado entre sectores)."""
        a, b, f = self._sector(theta)
        return (1 - f) * self.ecuador_z[a] + f * self.ecuador_z[b], (1 - f) * self.ecuador_r[a] + f * self.ecuador_r[b]

    def _socavado_sector(self, i, d):
        fila = np.where(np.arange(self.r.shape[1]) >= self.desde[i], self.r[i], np.nan)
        if np.all(np.isnan(fila)):
            return np.nan
        k = int(np.nanargmax(fila))
        for j in range(k, self.desde[i], -1):
            a, b = fila[j], fila[j - 1]
            if np.isnan(b):
                return np.nan
            if self.ecuador_r[i] - b >= d:
                da, db = self.ecuador_r[i] - a, self.ecuador_r[i] - b
                t = (d - da) / (db - da) if db != da else 0.0
                return self.z[j] - t * PASO_Z_MM
        return np.nan

    def socavado(self, theta, d):
        """La altura z donde, por debajo del ecuador, la cara está `d` mm por dentro (NaN si no llega)."""
        if d <= 0:
            return self.ecuador(theta)[0]
        a, b, f = self._sector(theta)
        za, zb = self._socavado_sector(int(a), d), self._socavado_sector(int(b), d)
        return (1 - f) * za + f * zb

    def linea(self, d=0.0):
        """La línea (ecuador si d = 0, socavado d si no) en el mundo, sólo los sectores donde existe."""
        P = []
        for i, th in enumerate(self.th):
            z = self.ecuador_z[i] if d <= 0 else self._socavado_sector(i, d)
            if np.isnan(z):
                continue
            r = self.radio(th, z)
            if not np.isnan(r):
                P.append([r * np.cos(th), r * np.sin(th), z])
        return self.a_mundo(np.array(P)) if P else np.zeros((0, 3))

    def radio(self, theta, z):
        """r de la cara en (theta, z), cortando en ese ángulo."""
        th, z = np.atleast_1d(theta).astype(float), np.atleast_1d(z).astype(float)
        r = np.array([self._perfil(t, [zz])[0] for t, zz in zip(th, z)])
        return r if np.ndim(theta) else float(r[0])

    def socavado_en(self, P_local):
        """Cuánto está cada punto (local) por dentro de la vertical del ecuador de su sector: 0 si está arriba de él."""
        P = np.atleast_2d(P_local)
        th = np.arctan2(P[:, 1], P[:, 0])
        ze, re = self.ecuador(th)
        return np.where(P[:, 2] < ze, np.maximum(re - np.hypot(P[:, 0], P[:, 1]), 0.0), 0.0)

    def sobre_la_cara(self, P_local):
        """El punto de la cara más cercano a cada punto (local), y a qué distancia estaba."""
        q, dist, _ = mas_cercano(self.m, self.a_mundo(np.atleast_2d(P_local)))
        return self.a_local(q), dist


def _fuente(f):
    if not str(f).strip() or "supuest" in str(f).lower():
        raise ValueError("falta la fuente de las medidas (sin ella no se diseña)")


@dataclass
class CotasBrazo:
    profundidad_socavado_mm: float   # dónde termina la punta del retentivo (lo que mide la galga)
    ancho_base_mm: float             # ancho de la media caña donde nace
    ancho_punta_mm: float
    espesor_base_mm: float           # alto de la media caña donde nace (se afina en la misma proporción que el ancho)
    fuente: str

    def verificar(self):
        _fuente(self.fuente)
        if not 0 <= self.profundidad_socavado_mm <= 1.0:
            raise ValueError("la profundidad del socavado va de 0 a 1 mm")
        if not 0.3 <= self.ancho_punta_mm <= self.ancho_base_mm <= 4.0:
            raise ValueError("los anchos del brazo van de 0,3 a 4 mm, la punta no más ancha que la base")
        if not 0.3 <= self.espesor_base_mm <= 3.0:
            raise ValueError("el espesor del brazo va de 0,3 a 3 mm")


@dataclass
class CotasApoyo:
    largo_mm: float      # desde el borde del diente hacia el centro
    ancho_mm: float
    espesor_mm: float    # en el centro de la cuchara, a lo largo de la vía de inserción
    fuente: str

    def verificar(self):
        _fuente(self.fuente)
        if not 0.5 <= self.largo_mm <= 6 or not 0.5 <= self.ancho_mm <= 6:
            raise ValueError("el largo y el ancho del apoyo van de 0,5 a 6 mm")
        if not 0.3 <= self.espesor_mm <= 3:
            raise ValueError("el espesor del apoyo va de 0,3 a 3 mm")


def _angulo(par: Paralelizado, P_mundo):
    L = par.a_local(np.atleast_2d(P_mundo))[0]
    return float(np.arctan2(L[1], L[0]))


def _arco(t0, t1, por=None, larga=False):
    """De t0 a t1 por el lado donde está `por` (o el más corto; con `larga`, el más largo: el anular). Devuelve t0 y
    el giro con signo."""
    d = (t1 - t0 + np.pi) % (2 * np.pi) - np.pi
    if larga and por is None:
        return t0, d - np.sign(d) * 2 * np.pi if d != 0 else 2 * np.pi
    if por is not None:
        dp = (por - t0) % (2 * np.pi)
        dd = d % (2 * np.pi)
        if (dp < dd) != (d > 0):        # `por` queda del otro lado: dar la vuelta larga
            d = d - np.sign(d) * 2 * np.pi
    return t0, d


def _tubo(anillos: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Malla cerrada uniendo anillos de igual cantidad de puntos, con tapas en abanico."""
    n, k = len(anillos), len(anillos[0])
    V = np.concatenate(anillos + [anillos[0].mean(0, keepdims=True), anillos[-1].mean(0, keepdims=True)])
    F = []
    for i in range(n - 1):
        a, b = i * k, (i + 1) * k
        for j in range(k):
            j2 = (j + 1) % k
            F += [[a + j, b + j, b + j2], [a + j, b + j2, a + j2]]
    c0, c1 = n * k, n * k + 1
    for j in range(k):
        j2 = (j + 1) % k
        F += [[c0, j, j2], [c1, (n - 1) * k + j2, (n - 1) * k + j]]       # el mismo sentido que las paredes
    m = trimesh.Trimesh(V, np.array(F), process=False)
    if m.volume < 0:
        m.invert()
    return m.vertices.view(np.ndarray), m.faces.view(np.ndarray)


def brazo(par: Paralelizado, desde, hasta, cotas: CotasBrazo, retentivo: bool, por=None, anular=False) -> dict:
    """El brazo de `desde` (donde nace, junto al apoyo) a `hasta` (la punta), puntos en el mundo. Con `anular`, el
    retenedor anular: da la vuelta larga alrededor del pilar (el molar inclinado, con el socavado del mismo lado que el
    apoyo)."""
    cotas.verificar()
    t0, giro = _arco(_angulo(par, desde), _angulo(par, hasta), None if por is None else _angulo(par, por), larga=anular)
    ze0, re0 = par.ecuador(t0)
    largo = abs(giro) * re0
    n = max(8, int(np.ceil(largo / PASO_BRAZO_MM)) + 1)
    s = np.linspace(0, 1, n)
    th = t0 + giro * s
    w = cotas.ancho_base_mm + (cotas.ancho_punta_mm - cotas.ancho_base_mm) * s
    esp = cotas.espesor_base_mm * w / cotas.ancho_base_mm
    ze, _ = par.ecuador(th)
    if np.any(np.isnan(ze)):
        raise ValueError("el brazo pasa por donde no se ve el ecuador del pilar (¿el centro está en el diente?)")
    arriba = ze + w / 2                                         # el borde de abajo apoya en el ecuador
    if retentivo:
        zd = par.socavado(th[-1], cotas.profundidad_socavado_mm)
        if np.isnan(zd):
            raise ValueError(f"la punta no llega a un socavado de {cotas.profundidad_socavado_mm} mm en ese lado del pilar")
        u = np.clip((s - 2 / 3) * 3, 0, 1)
        u = u * u * (3 - 2 * u)
        zc = arriba * (1 - u) + zd * u
        zc[-1] = zd
    else:
        zc = arriba
    r = par.radio(th, zc)
    if np.any(np.isnan(r)):
        raise ValueError("el brazo sale de la cara del diente")
    C = np.stack([r * np.cos(th), r * np.sin(th), zc], -1)     # la línea central, sobre la cara
    T = np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    afuera = np.stack([np.cos(th), np.sin(th), np.zeros_like(th)], -1)
    N = afuera - np.einsum("ij,ij->i", afuera, T)[:, None] * T
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    B = np.cross(T, N)
    k = PUNTOS_SECCION
    uu = np.cos(np.linspace(np.pi, 0, k + 1))                   # −1 … 1, más denso en los bordes
    anillos = []
    caras_internas = []
    for i in range(n):
        Q = C[i] + B[i] * (uu[:, None] * w[i] / 2)
        S, t = par.sobre_la_cara(Q)
        if np.any(t > 0.5):
            raise ValueError("el ancho del brazo sale de la cara del diente")
        afuera_i = S + N[i] * (esp[i] * np.sqrt(np.clip(1 - uu ** 2, 0, 1)))[:, None]
        anillos.append(np.concatenate([afuera_i, S[1:-1][::-1]]))
        caras_internas.append(S)
    Vb, Fb = _tubo([par.a_mundo(a) for a in anillos])
    interna = np.concatenate(caras_internas)
    soc = par.socavado_en(C)
    return {"vertices": Vb, "caras": Fb, "linea": par.a_mundo(C),
            "medido": {"largo_mm": float(np.sum(np.linalg.norm(np.diff(C, axis=0), axis=1))),
                       "socavado_punta_mm": float(soc[-1]),
                       "socavado_max_mm": float(soc.max()),
                       "fraccion_sobre_el_ecuador": float(np.mean(soc <= 1e-3)),
                       "abarca_grados": float(abs(np.degrees(giro))),
                       "ancho_base_mm": float(w[0]), "ancho_punta_mm": float(w[-1]),
                       "espesor_base_mm": float(esp[0]), "espesor_punta_mm": float(esp[-1])},
            "interna_local": interna}       # para las pruebas; el servidor no la manda


@dataclass
class CotasBarra:
    """La barra en I (el retenedor a barra, el del RPI): entra desde la encía y toca el diente sólo en la punta."""
    profundidad_socavado_mm: float   # dónde queda la punta (lo que mide la galga)
    ancho_mm: float                  # de la media caña
    espesor_mm: float
    contacto_mm: float               # cuánto toca el diente, desde la punta hacia cervical
    alivio_mm: float                 # cuánto queda separada de la encía donde la cruza
    fuente: str

    def verificar(self):
        _fuente(self.fuente)
        if not 0 < self.profundidad_socavado_mm <= 1.0:
            raise ValueError("la profundidad del socavado de la barra va de 0 a 1 mm (la punta tiene que estar en el socavado)")
        if not 0.5 <= self.ancho_mm <= 4.0 or not 0.3 <= self.espesor_mm <= 3.0:
            raise ValueError("el ancho de la barra va de 0,5 a 4 mm y el espesor de 0,3 a 3 mm")
        if not 0.3 <= self.contacto_mm <= 4.0:
            raise ValueError("el contacto de la barra con el diente va de 0,3 a 4 mm")
        if not 0.0 <= self.alivio_mm <= 2.0:
            raise ValueError("el alivio de la barra sobre la encía va de 0 a 2 mm")


def barra(par: Paralelizado, punta, origen, cotas: CotasBarra, V=None, F=None, paso_mm: float = PASO_BRAZO_MM) -> dict:
    """La barra en I: la punta en el socavado pedido, en el ángulo de `punta` (un clic sobre la cara del pilar); toca el
    diente `contacto_mm` hacia cervical; desde ahí baja por la vertical y sale hacia `origen` (un clic sobre la encía o
    el reborde, donde se une a la silla o al conector), siempre a `alivio_mm` del tejido (la encía, el diente): cada
    punto que queda más cerca se empuja hacia afuera por la normal del tejido. La sección es una media caña con la
    cara plana hacia el tejido. `V, F`: la arcada entera (por defecto, el recorte del pilar)."""
    cotas.verificar()
    tejido = par.m if V is None else trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=False)
    th = _angulo(par, punta)
    zt = par.socavado(th, cotas.profundidad_socavado_mm)
    if np.isnan(zt):
        raise ValueError(f"la punta no llega a un socavado de {cotas.profundidad_socavado_mm} mm en ese lado del pilar")
    # el contacto: sobre la cara, de la punta hacia cervical
    # (a lo largo de la cara, no de la altura: debajo del ecuador la cara se mete)
    zc = np.arange(zt, zt - cotas.contacto_mm - 1e-9, -PASO_Z_MM)
    rc = par.radio(np.full(len(zc), th), zc)
    if np.any(np.isnan(rc)):
        raise ValueError(f"debajo de la punta no hay {cotas.contacto_mm} mm de diente para el contacto: la barra "
                         f"llegaría a la encía. Menos contacto o una punta más alta.".replace(".", ",", 1))
    sc = np.r_[0, np.cumsum(np.hypot(np.diff(zc), np.diff(rc)))]
    hasta_ = sc <= cotas.contacto_mm + 1e-9
    zc, rc, sc = zc[hasta_], rc[hasta_], sc[hasta_]
    paso_c = max(1, int(round(paso_mm / 2 / PASO_Z_MM)))
    idx = np.unique(np.r_[np.arange(0, len(zc), paso_c), len(zc) - 1])
    zc, rc = zc[idx], rc[idx]
    Cc = np.stack([rc * np.cos(th), rc * np.sin(th), zc], -1)               # local, la cara del diente
    O = par.a_local(np.atleast_2d(origen))[0]
    if O[2] >= Cc[-1, 2]:
        raise ValueError("la barra entra desde la encía: el origen tiene que quedar más abajo que el contacto con el diente.")
    # la vuelta, del contacto al origen: baja por la vertical y sale (cuadrática con el control debajo del contacto)
    P0 = Cc[-1]
    K = np.array([P0[0], P0[1], O[2] + cotas.alivio_mm])
    largo_aprox = np.linalg.norm(K - P0) + np.linalg.norm(O - K)
    s = np.linspace(0, 1, max(8, int(np.ceil(largo_aprox / paso_mm)) + 1))[1:]
    Ca = ((1 - s) ** 2)[:, None] * P0 + (2 * (1 - s) * s)[:, None] * K + (s ** 2)[:, None] * (O + [0, 0, cotas.alivio_mm])
    # a `alivio` del tejido: empujar por la normal del tejido lo que quede más cerca (varias vueltas, después alisar)
    for _ in range(6):
        W = par.a_mundo(Ca)
        q, d, _ = mas_cercano(tejido, W)
        falta = cotas.alivio_mm - d
        if falta.max() < 0.01:
            break
        nrm = (W - q) / np.maximum(d, 1e-9)[:, None]
        cerca = d < 1e-6
        if cerca.any():
            nrm[cerca] = par.a_mundo(np.atleast_2d([0, 0, 1.0])) - par.a_mundo(np.atleast_2d([0, 0, 0.0]))
        W = W + nrm * np.clip(falta, 0, None)[:, None]
        Ca = par.a_local(W)
        Ca[1:-1] = (Ca[:-2] + 2 * Ca[1:-1] + Ca[2:]) / 4
    C = np.vstack([Ca[::-1], Cc[::-1]])            # del origen a la punta
    en_diente = np.r_[np.zeros(len(Ca), bool), np.ones(len(Cc), bool)]
    T = np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    # la normal: hacia afuera del tejido (en el diente, radial; en la vuelta, desde el tejido más cercano)
    W = par.a_mundo(C)
    q, d, _ = mas_cercano(tejido, W)
    N = par.a_local(W) - par.a_local(q)
    radial = np.stack([np.cos(np.full(len(C), th)), np.sin(np.full(len(C), th)), np.zeros(len(C))], -1)
    N = np.where((d > 1e-3)[:, None], N, radial)
    N = np.where(en_diente[:, None], radial, N)
    N = N - np.einsum("ij,ij->i", N, T)[:, None] * T
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    B = np.cross(T, N)
    k = PUNTOS_SECCION
    uu = np.cos(np.linspace(np.pi, 0, k + 1))
    anillos = []
    for i in range(len(C)):
        Q = C[i] + B[i] * (uu[:, None] * cotas.ancho_mm / 2)
        if en_diente[i]:
            Q, t = par.sobre_la_cara(Q)
            if np.any(t > 0.5):
                raise ValueError("el ancho de la barra sale de la cara del diente en el contacto")
        afuera = Q + N[i] * (cotas.espesor_mm * np.sqrt(np.clip(1 - uu ** 2, 0, 1)))[:, None]
        anillos.append(np.concatenate([afuera, Q[1:-1][::-1]]))
    Vb, Fb = _tubo([par.a_mundo(a) for a in anillos])
    # lo medido: la punta, el contacto, el alivio donde no toca (pasado 0,5 mm del contacto y antes de 1 mm del origen)
    soc = par.socavado_en(C)
    largos = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    fin_contacto = largos[np.flatnonzero(en_diente)[0]]
    libre = (~en_diente) & (largos > 1.0) & (largos < fin_contacto - 0.5)
    _, dl, _ = mas_cercano(tejido, par.a_mundo(C[libre])) if libre.any() else (None, np.zeros(0), None)
    return {"vertices": Vb, "caras": Fb, "linea": par.a_mundo(C),
            "medido": {"socavado_punta_mm": float(soc[-1]), "contacto_mm": float(largos[-1] - fin_contacto),
                       "largo_mm": float(largos[-1]),
                       "alivio_min_mm": float(dl.min()) if len(dl) else None,
                       "alivio_mediana_mm": float(np.median(dl)) if len(dl) else None,
                       "ancho_mm": cotas.ancho_mm, "espesor_mm": cotas.espesor_mm}}


@dataclass
class CotasPlaca:
    """La placa proximal (la «P» del RPI): sobre el plano guía de la cara proximal del pilar, del lado de la brecha."""
    ancho_mm: float      # a lo largo de la cara (vestíbulo-lingual)
    alto_mm: float       # desde arriba (el clic) hacia cervical
    espesor_mm: float
    fuente: str

    def verificar(self):
        _fuente(self.fuente)
        if not 1.0 <= self.ancho_mm <= 8.0 or not 1.0 <= self.alto_mm <= 8.0:
            raise ValueError("el ancho y el alto de la placa proximal van de 1 a 8 mm")
        if not 0.3 <= self.espesor_mm <= 3.0:
            raise ValueError("el espesor de la placa proximal va de 0,3 a 3 mm")


def placa_proximal(par: Paralelizado, donde, cotas: CotasPlaca, paso_mm: float = PASO_BRAZO_MM) -> dict:
    """La placa sobre la cara proximal: centrada en el ángulo de `donde` (un clic arriba de la cara, junto al reborde
    marginal), `ancho_mm` a lo largo del ecuador y `alto_mm` hacia cervical. La cara interna es la del diente BLOQUEADA
    por la vía de inserción (lo que hace el paralelígrafo con la cera): en cada vertical, lo más afuera de lo que tiene
    arriba; donde la cara se mete por debajo del ecuador la placa sigue derecha y queda separada (si no, el esquelético no
    entra). Mide dónde apoya en el diente (el plano guía) y cuánto queda separada en lo bloqueado."""
    cotas.verificar()
    th0 = _angulo(par, donde)
    L = par.a_local(np.atleast_2d(donde))[0]
    ze, re = par.ecuador(th0)
    if np.isnan(re):
        raise ValueError("no se ve el pilar de ese lado")
    dth = cotas.ancho_mm / re
    ths = th0 + np.linspace(-dth / 2, dth / 2, max(6, int(np.ceil(cotas.ancho_mm / paso_mm)) + 1))
    zs = np.arange(L[2], L[2] - cotas.alto_mm - 1e-9, -PASO_Z_MM)
    R_ = np.stack([par.radio(np.full(len(zs), t), zs) for t in ths])          # (ángulo, altura) de arriba hacia abajo
    if np.isnan(R_).any():
        raise ValueError("la placa sale de la cara del diente (más ancha o más alta que la cara proximal)")
    Rb = np.maximum.accumulate(R_, axis=1)                                     # bloqueado: lo más afuera de arriba
    separa = Rb - R_
    cada = max(1, int(round(paso_mm / PASO_Z_MM)))
    filas = np.unique(np.r_[np.arange(0, len(zs), cada), len(zs) - 1])
    anillos = []
    for j in filas:
        S = np.stack([Rb[:, j] * np.cos(ths), Rb[:, j] * np.sin(ths), np.full(len(ths), zs[j])], -1)
        N = np.stack([np.cos(ths), np.sin(ths), np.zeros(len(ths))], -1)
        anillos.append(np.concatenate([S + N * cotas.espesor_mm, S[::-1]]))
    Vp, Fp = _tubo([par.a_mundo(a) for a in anillos])
    apoya = separa < 0.02
    # qué tan paralela a la vía es la cara donde apoya: el ángulo del perfil r(z) con la vertical
    dr = np.gradient(R_, axis=1) / PASO_Z_MM
    ang = np.degrees(np.arctan(np.abs(dr[apoya]))) if apoya.any() else np.zeros(0)
    return {"vertices": Vp, "caras": Fp,
            "medido": {"apoya_fraccion": float(apoya.mean()),
                       "apoya_alto_mm": float(apoya.mean(axis=0).sum() * PASO_Z_MM),
                       "separada_max_mm": float(separa.max()),
                       "cara_a_la_via_grados_mediana": float(np.median(ang)) if len(ang) else None,
                       "ancho_mm": float(re * dth), "alto_mm": float(zs[0] - zs[-1]), "espesor_mm": cotas.espesor_mm}}


def apoyo(par: Paralelizado, donde, cotas: CotasApoyo) -> dict:
    """La cuchara sobre la cara oclusal: nace en `donde` (un punto sobre el reborde marginal) y entra `largo` hacia el
    centro del diente."""
    cotas.verificar()
    th = _angulo(par, donde)
    Ld = par.a_local(np.atleast_2d(donde))[0]
    re = float(np.hypot(Ld[0], Ld[1]))                        # nace donde se marcó: sobre el reborde marginal
    if np.isnan(par.ecuador(th)[1]):
        raise ValueError("no se ve el pilar de ese lado")
    a = np.array([np.cos(th), np.sin(th)])
    b = np.array([-a[1], a[0]])
    u0 = re - cotas.largo_mm / 2                               # el centro de la cuchara, en planta
    J, K = 8, 32
    anillos_xy = [np.array([[u0, 0.0]])]
    for j in range(1, J + 1):
        rho = j / J
        f = np.linspace(0, 2 * np.pi, K, endpoint=False)
        anillos_xy.append(np.stack([u0 + rho * cotas.largo_mm / 2 * np.cos(f), rho * cotas.ancho_mm / 2 * np.sin(f)], -1))
    xy = np.concatenate(anillos_xy)
    P = xy[:, :1] * a + xy[:, 1:] * b
    arriba = np.array([0.0, 0.0, 1.0])
    o = np.c_[P, np.full(len(P), par.z.max() + 5.0)]
    t = par._rayos(o, np.repeat(-arriba[None], len(o), 0))
    if np.any(np.isnan(t)):
        raise ValueError("el apoyo sale de la cara oclusal (más largo o más ancho que el diente)")
    abajo = o - arriba * t[:, None]
    rho = np.concatenate([[0.0]] + [np.full(K, j / J) for j in range(1, J + 1)])
    alto = cotas.espesor_mm * np.sqrt(np.clip(1 - rho ** 4, 0, 1))
    tope = abajo + arriba * alto[:, None]
    nb = len(xy)
    # las dos caras comparten el anillo de afuera (alto 0)
    borde = np.arange(nb - K, nb)
    idx_tope = np.arange(nb)
    idx_abajo = np.arange(nb, 2 * nb)
    idx_abajo[borde] = borde
    V = np.concatenate([tope, abajo])
    F = []
    for j in range(J):
        if j == 0:
            for q in range(K):
                F.append([0, 1 + q, 1 + (q + 1) % K])
        else:
            a0, b0 = 1 + (j - 1) * K, 1 + j * K
            for q in range(K):
                q2 = (q + 1) % K
                F += [[a0 + q, b0 + q, b0 + q2], [a0 + q, b0 + q2, a0 + q2]]
    F = np.array(F)
    caras = np.concatenate([idx_tope[F], idx_abajo[F][:, ::-1]])
    usados = np.unique(caras)
    nuevo = -np.ones(len(V), int)
    nuevo[usados] = np.arange(len(usados))
    m = trimesh.Trimesh(par.a_mundo(V[usados]), nuevo[caras], process=False)
    if m.volume < 0:
        m.invert()
    return {"vertices": m.vertices.view(np.ndarray), "caras": m.faces.view(np.ndarray),
            "medido": {"espesor_centro_mm": float(alto[0]), "largo_mm": float(np.ptp(xy[:, 0])),
                       "ancho_mm": float(np.ptp(xy[:, 1])),
                       "desde_el_borde_mm": float(re - (u0 + cotas.largo_mm / 2))},
            "abajo_local": abajo}


@dataclass
class CotasConector:
    """El conector mayor (barra o placa sobre el paladar o la lingual) y los menores (la placa proximal que baja del
    apoyo): cáscaras sobre el modelo con los socavados bloqueados, sin separador."""
    espesor_mm: float
    espesor_minimo_mm: float
    fuente: str

    def verificar(self):
        _fuente(self.fuente)
        if not 0.3 <= self.espesor_minimo_mm <= self.espesor_mm <= 4:
            raise ValueError("el espesor del conector va de 0,3 a 4 mm, y no menos que el mínimo del material")


@dataclass
class CotasSilla:
    """La malla de retención sobre la brecha: la resina de la base la envuelve, por eso va separada del reborde."""
    alivio_mm: float      # el espacio debajo, para la resina
    espesor_mm: float
    agujero_mm: float     # lado de cada agujero cuadrado
    barra_mm: float       # el ancho de metal entre agujeros (y el marco sin agujeros junto al borde)
    fuente: str

    def verificar(self):
        _fuente(self.fuente)
        if not 0.1 <= self.alivio_mm <= 1.0:
            raise ValueError("el alivio de la malla va de 0,1 a 1 mm")
        if not 0.3 <= self.espesor_mm <= 3 or not 0.5 <= self.agujero_mm <= 5 or not 0.5 <= self.barra_mm <= 5:
            raise ValueError("espesor 0,3 a 3 mm, agujero 0,5 a 5 mm, barra 0,5 a 5 mm")


def borde_conector_menor(par: Paralelizado, donde, ancho_mm: float, hacia_afuera_mm: float = 3.0):
    """La huella (en planta) de la placa proximal: del punto del apoyo hacia afuera del diente, cruzando su contorno y
    `hacia_afuera_mm` más (donde se encuentra con el conector mayor o la silla), con el ancho pedido."""
    th = _angulo(par, donde)
    Ld = par.a_local(np.atleast_2d(donde))[0]
    r0 = float(np.hypot(Ld[0], Ld[1])) - 0.5
    _, re = par.ecuador(th)
    r1 = re + hacia_afuera_mm
    a = np.array([np.cos(th), np.sin(th), 0.0])
    b = np.array([-a[1], a[0], 0.0])
    P = [a * r0 - b * ancho_mm / 2, a * r1 - b * ancho_mm / 2, a * r1 + b * ancho_mm / 2, a * r0 + b * ancho_mm / 2]
    return par.a_mundo(np.array(P) + [0, 0, par.ecuador(th)[0]])


def _agujeros(borde_local: np.ndarray, c: CotasSilla, fuera_de=None) -> list[np.ndarray]:
    """Los centros (en planta, marco local) de los agujeros que entran enteros a `barra` del borde y, si se da
    `fuera_de` (contornos locales: los de los conectores), que quedan a `barra` de ellos: ahí va el escalón."""
    from matplotlib.path import Path
    otros = [Path(np.asarray(o, float)[:, :2]) for o in (fuera_de or [])]
    B = borde_local[:, :2]
    camino = Path(B)
    seg0, seg1 = B, np.roll(B, -1, 0)

    def lejos(Q):
        d = np.full(len(Q), np.inf)
        for p, q in zip(seg0, seg1):
            v = q - p
            t = np.clip(((Q - p) @ v) / max(v @ v, 1e-12), 0, 1)
            d = np.minimum(d, np.linalg.norm(Q - (p + t[:, None] * v), axis=1))
        return d

    per = c.agujero_mm + c.barra_mm
    lo, hi = B.min(0), B.max(0)
    xs = np.arange(lo[0] + per / 2, hi[0], per)
    ys = np.arange(lo[1] + per / 2, hi[1], per)
    centros = []
    h = c.agujero_mm / 2
    for x in xs:
        for y in ys:
            esq = np.array([[x - h, y - h], [x + h, y - h], [x + h, y + h], [x - h, y + h]])
            if camino.contains_points(esq).all() and lejos(esq).min() >= c.barra_mm:
                k = h + c.barra_mm
                if any(o.contains_points([[x - k, y - k], [x + k, y - k], [x + k, y + k], [x - k, y + k]]).any() for o in otros):
                    continue
                centros.append(np.array([x, y]))
    return centros


def _prisma(mf, borde_local, T):
    """El contorno dibujado (marco local) como prisma alto, en el mundo: lo que queda adentro es lo dibujado."""
    P = np.asarray(borde_local, float)[:, :2]
    if (P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]).sum() < 0:
        P = P[::-1]
    return mf.Manifold.extrude(mf.CrossSection([P]), 400.0).translate([0.0, 0.0, -200.0]).transform(T)


def _bajo_el_tejido(escaneo, R, borde_local, alto_mm, paso_mm, redondo=False, relleno_mm=None):
    """El sólido debajo del tejido de adentro de `borde_local` más `alto_mm`, columna por columna (rayos a lo largo del
    eje, cada `paso_mm`): una grilla de alturas cerrada por los costados y por abajo, en el mundo. None si no hay tejido.
    `redondo`: `alto_mm` medido en cualquier dirección y no sólo a lo largo del eje (la grilla dilatada por una bola: en
    una cara inclinada, `alto_mm` en vertical queda más cerca que eso del tejido). Una columna cuyo rayo no pega en el
    escaneo (un agujero o más allá de su borde) toma lo más alto del escaneo entero; con `relleno_mm`, lo más alto de las
    columnas que sí pegaron en el anillo más cercano (hasta esa distancia), y sólo si no hay ninguna, lo más alto del todo (en la encía del puente un
    agujero chico del escaneo debajo de un diente subía el tejido 4 mm ahí: lo más alto de toda la arcada)."""
    B = np.asarray(borde_local, float)[:, :2]
    orilla = 2 * paso_mm + (alto_mm if redondo else 0.0)   # redondo: el tejido de al lado también acerca
    lo, hi = B.min(0) - orilla, B.max(0) + orilla
    xs, ys = np.arange(lo[0], hi[0] + paso_mm, paso_mm), np.arange(lo[1], hi[1] + paso_mm, paso_mm)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    from distancia import lo_mas_alto
    z = lo_mas_alto(escaneo.vertices, escaneo.faces, R, np.c_[X.ravel(), Y.ravel()], escaneo)
    if not np.isfinite(z).any():
        return None
    if relleno_mm:
        # por anillos: cada hueco toma lo más alto del anillo más cercano que tenga columnas con escaneo (no lo más alto a
        # `relleno_mm`, que en una pared empinada sube de más)
        zg, k = z.reshape(X.shape), int(np.ceil(relleno_mm / paso_mm))
        base = np.where(np.isfinite(zg), zg, -np.inf)
        for anillo in range(1, k + 1):
            hueco = ~np.isfinite(zg)
            if not hueco.any():
                break
            cerca = np.full_like(base, -np.inf)
            for i in range(-anillo, anillo + 1):
                for j in range(-anillo, anillo + 1):
                    if max(abs(i), abs(j)) != anillo:
                        continue
                    corr = np.full_like(base, -np.inf)
                    corr[max(i, 0):base.shape[0] + min(i, 0), max(j, 0):base.shape[1] + min(j, 0)] = \
                        base[max(-i, 0):base.shape[0] - max(i, 0), max(-j, 0):base.shape[1] - max(j, 0)]
                    cerca = np.maximum(cerca, corr)
            llena = hueco & np.isfinite(cerca)
            zg[llena] = cerca[llena]
        z = zg.ravel()
    z[~np.isfinite(z)] = z[np.isfinite(z)].max()
    Z = z.reshape(X.shape) + alto_mm
    if redondo and alto_mm > 0:
        z0, k = z.reshape(X.shape), int(np.ceil(alto_mm / paso_mm))
        Z = z0 + alto_mm
        for i in range(-k, k + 1):
            for j in range(-k, k + 1):
                d2 = (i * paso_mm) ** 2 + (j * paso_mm) ** 2
                if (i or j) and d2 <= alto_mm ** 2:
                    corr = np.full_like(z0, -np.inf)
                    corr[max(i, 0):z0.shape[0] + min(i, 0), max(j, 0):z0.shape[1] + min(j, 0)] = \
                        z0[max(-i, 0):z0.shape[0] - max(i, 0), max(-j, 0):z0.shape[1] - max(j, 0)]
                    Z = np.maximum(Z, corr + np.sqrt(alto_mm ** 2 - d2))
    nx, ny = X.shape
    piso = float(Z.min()) - 200.0
    arriba_v = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
    abajo_v = np.c_[X.ravel(), Y.ravel(), np.full(X.size, piso)]
    Vh = np.vstack([arriba_v, abajo_v])
    idx = np.arange(nx * ny).reshape(nx, ny)
    a, b, c, e = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
    caras = [np.c_[a, b, c], np.c_[a, c, e]]                                  # arriba (normal +z)
    caras += [np.c_[a, c, b] + nx * ny, np.c_[a, e, c] + nx * ny]             # abajo (normal −z)
    for borde in (idx[:, 0], idx[-1, :], idx[::-1, -1], idx[0, ::-1]):        # los costados, dando la vuelta
        p, q = borde[:-1], borde[1:]
        caras += [np.c_[p, p + nx * ny, q], np.c_[q, p + nx * ny, q + nx * ny]]
    Fh = np.vstack(caras)
    m = trimesh.Trimesh(Vh @ R, Fh, process=False)
    if m.volume < 0:
        m.invert()
    return np.asarray(m.vertices), np.asarray(m.faces)


def _escalon(mf, cascara_llena, conector_local, T):
    """La unión de la malla con el conector mayor (la línea de terminación interna): donde la silla pisa al conector en
    planta, metal desde el tejido hasta arriba de la malla. Sin esto se tocan sólo en un plano (la malla va sobre su
    alivio y el conector sobre el tejido) y salen dos piezas."""
    return cascara_llena ^ _prisma(mf, conector_local, T)


def armazon(V, F, eje, conector_borde, conector: CotasConector, sillas: list, menores: list, piezas: list,
            paso_mm: float = 0.2) -> dict:
    """El esquelético entero. `sillas`: [(borde, CotasSilla)]; `menores`: [borde] (de `borde_conector_menor`), con las
    cotas del conector; `piezas`: [(nombre, V, F)] — brazos y apoyos, que se suman exactos (son más finos que la
    grilla). Devuelve la malla, lo medido de cada parte y si alguna pieza quedó suelta."""
    import manifold3d as mf

    conector.verificar()
    for _, cs in sillas:
        cs.verificar()
    R = ferula.marco(np.asarray(eje, float))

    def solido(Vs, Fs):
        return mf.Manifold(mf.Mesh(vert_properties=np.asarray(Vs, np.float32), tri_verts=np.asarray(Fs, np.uint32)))

    T = np.eye(4)[:3]
    T[:, :3] = R.T                                          # local → mundo: mundo = local @ R  ⇒  x_m = Rᵀ x_l
    escaneo = trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=False)

    def cascara(borde, sep, esp, minimo, fuente):
        """La cáscara de la férula recortada a lo dibujado: el espesor se agrega como un desplazamiento de la superficie,
        y sin el recorte se corre hacia afuera del contorno otro tanto (y trepa a los pilares)."""
        cf = ferula.CotasFerula(separador_mm=sep, retencion_mm=0.0, espesor_oclusal_mm=esp, espesor_periferico_mm=esp,
                                impronta_mm=0.0, espesor_minimo_mm=minimo, fuente=fuente)
        r = ferula.disenar(V, F, eje, np.asarray(borde, float), cf, paso_mm=paso_mm, solo_en_planta=True)
        if "vertices" in r:
            bl = np.asarray(borde, float) @ R.T
            r["solido"] = solido(r["vertices"], r["caras"]) ^ _prisma(mf, bl, T)
            # y no más alto que el tejido de adentro más lo pedido: el desplazamiento de un pilar vecino se mete en planta
            # con su altura (la silla trepaba hasta el borde oclusal del pilar)
            techo = _bajo_el_tejido(escaneo, R, bl, sep + esp + 2 * paso_mm, paso_mm)
            if techo is not None:
                r["solido"] = r["solido"] ^ solido(*techo)
        return r

    avisos, medido, finos = [], {}, []
    rc = cascara(conector_borde, 0.0, conector.espesor_mm, conector.espesor_minimo_mm, conector.fuente)
    if "vertices" not in rc:
        raise ValueError("con ese borde no queda conector mayor: " + "; ".join(rc["avisos"]))
    medido["conector"] = {"espesor_min_mm": rc["espesor"]["min_mm"], "espesor_mediana_mm": rc["espesor"]["mediana_mm"]}
    avisos += [f"conector mayor: {a}" for a in rc["avisos"]]
    finos += ["conector mayor"] if rc["espesor"]["bajo_minimo"] else []
    armado = rc["solido"]
    base = armado

    for i, (borde, cs) in enumerate(sillas):
        r = cascara(borde, cs.alivio_mm, cs.espesor_mm, min(cs.espesor_mm, conector.espesor_minimo_mm), cs.fuente)
        if "vertices" not in r:
            raise ValueError(f"con el borde de la silla {i + 1} no queda malla: " + "; ".join(r["avisos"]))
        malla = r["solido"]
        conector_local = np.asarray(conector_borde, float) @ R.T
        menores_local = [np.asarray(m, float) @ R.T for m in menores]
        centros = _agujeros(np.asarray(borde, float) @ R.T, cs, fuera_de=[conector_local, *menores_local])
        if centros:
            caja = mf.Manifold.cube([cs.agujero_mm, cs.agujero_mm, 200.0], center=True)
            huecos = mf.Manifold.batch_boolean([caja.translate([c[0], c[1], 0.0]) for c in centros], mf.OpType.Add)
            malla = malla - huecos.transform(T)
        llena = cascara(borde, 0.0, cs.alivio_mm + cs.espesor_mm, min(cs.espesor_mm, conector.espesor_minimo_mm), cs.fuente)
        escalon = mf.Manifold()
        if "vertices" in llena:                             # con el mayor y con cada menor que pisa la silla
            escalon = mf.Manifold.batch_boolean([_escalon(mf, llena["solido"], o, T) for o in [conector_local, *menores_local]],
                                                mf.OpType.Add)
        medido[f"silla_{i + 1}"] = {"agujeros": len(centros), "alivio_mm": r["separador"], "espesor_min_mm": r["espesor"]["min_mm"],
                                    "escalon_mm3": float(escalon.volume())}
        malla = malla + escalon
        avisos += [f"silla {i + 1}: {a}" for a in r["avisos"]]
        finos += [f"silla {i + 1}"] if r["espesor"]["bajo_minimo"] else []
        base = base + malla

    for i, borde in enumerate(menores):
        r = cascara(borde, 0.0, conector.espesor_mm, conector.espesor_minimo_mm, conector.fuente)
        if "vertices" not in r:
            raise ValueError(f"no queda el conector menor {i + 1}: " + "; ".join(r["avisos"]))
        base = base + r["solido"]

    total = base
    sueltas = []
    for nombre, Vp, Fp in piezas:
        sp = solido(Vp, Fp)
        if (sp ^ base).volume() < 1e-3:
            sueltas.append(nombre)
        total = total + sp
    for n in sueltas:
        avisos.append(f"{n} no toca el armazón: falta el conector menor que lo une (o alargar el borde hasta él)")
    partes = total.decompose()
    grandes = [x for x in partes if x.volume() >= ESQUIRLA_MM3]
    esquirlas = len(partes) - len(grandes)
    total = mf.Manifold.batch_boolean(grandes, mf.OpType.Add) if len(grandes) > 1 else grandes[0]
    cuerpos = len(grandes)
    m = total.to_mesh()
    Vt = np.asarray(m.vert_properties)[:, :3].astype(float)
    Ft = np.asarray(m.tri_verts).astype(np.int64)
    tm = trimesh.Trimesh(Vt, Ft, process=False)
    if cuerpos > 1 and not sueltas:
        avisos.append(f"el armazón quedó en {cuerpos} partes: revisar que los bordes se toquen")
    return {"aprueba": bool(tm.is_watertight and cuerpos == 1 and not sueltas and not finos),
            "avisos": avisos, "vertices": Vt, "caras": Ft, "estanca": bool(tm.is_watertight),
            "volumen_mm3": float(total.volume()), "cuerpos": cuerpos, "esquirlas_descartadas": esquirlas, "sueltas": sueltas,
            "medido": medido}
