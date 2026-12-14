"""Esquelético: el paralelizado, el brazo del retenedor y el apoyo oclusal, contra un pilar analítico.

El pilar es un elipsoide de semiejes a = 5 (horizontal) y c = 4 (a lo largo del eje), con el centro a z = 4: con la vía
de inserción vertical el ecuador es z = 4, r = 5, y el socavado d está a z = 4 − c·√(1 − ((a − d)/a)²). Con la vía
inclinada el ecuador ya no es horizontal: es la curva donde la normal del elipsoide es perpendicular a la vía.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import esqueletico as eq  # noqa: E402

FALLAS = []


def ok(cond, que, dato=""):
    print(("OK    " if cond else "FALLA ") + que + (f"  → {dato}" if dato != "" else ""))
    if not cond:
        FALLAS.append(que)


A, C, Z0 = 5.0, 4.0, 4.0
FU = "banco de prueba (pilar analítico), NO clínico"


def pilar():
    m = trimesh.creation.icosphere(subdivisions=6, radius=1.0)
    V = m.vertices * [A, A, C] + [0, 0, Z0]
    return V, m.faces


V, F = pilar()
Z = np.array([0.0, 0.0, 1.0])

# ══ 1. El ecuador y el socavado con la vía vertical ═══════════════════════════════════════════════════════════════
par = eq.Paralelizado(V, F, Z, [0, 0, 6])
Le = par.linea(0.0)
ok(np.abs(Le[:, 2] - Z0).max() < 0.02, "el ecuador está a la altura del centro (z = 4)", f"{np.abs(Le[:, 2] - Z0).max():.4f} mm")
ok(np.nanmax(np.abs(par.ecuador_r - A)) < 0.01, "y a r = 5", f"{np.nanmax(np.abs(par.ecuador_r - A)):.4f} mm")
for d in (0.25, 0.5, 0.75):
    esperado = Z0 - C * np.sqrt(1 - ((A - d) / A) ** 2)
    medido = par.linea(d)[:, 2]
    ok(len(medido) == eq.SECTORES and np.nanmax(np.abs(medido - esperado)) < 0.03, f"el socavado de {d} mm a z = {esperado:.3f}",
       f"máx. {np.nanmax(np.abs(medido - esperado)):.4f} mm")
L = par.linea(0.0)
ok(len(L) == eq.SECTORES and np.abs(L[:, 2] - Z0).max() < 0.02, "la línea del ecuador da toda la vuelta, en el mundo",
   f"{len(L)} puntos")
ok(par.socavado(0.0, 0.0) == par.ecuador(0.0)[0], "socavado 0 = el ecuador (contraprueba de la profundidad)")

# la vía inclinada 20°: el ecuador es donde la normal ⟂ vía
a = np.radians(20)
eje = np.array([np.sin(a), 0, np.cos(a)])
par_i = eq.Paralelizado(V, F, eje, [0, 0, 6])
Li = par_i.linea(0.0)
n = (Li - [0, 0, Z0]) / np.array([A * A, A * A, C * C])
n /= np.linalg.norm(n, axis=1, keepdims=True)
perp = np.abs(n @ eje)
ok(np.percentile(perp, 95) < 0.02, "con la vía a 20°, en el ecuador la normal es perpendicular a la vía",
   f"p95 |n·eje| {np.percentile(perp, 95):.4f}")
ok(np.ptp(Li[:, 2]) > 1.0, "y el ecuador ya no es horizontal (contraprueba: usa la vía)", f"sube y baja {np.ptp(Li[:, 2]):.2f} mm")

# ══ 2. El brazo retentivo ═════════════════════════════════════════════════════════════════════════════════════════
CB = eq.CotasBrazo(profundidad_socavado_mm=0.25, ancho_base_mm=2.0, ancho_punta_mm=1.0, espesor_base_mm=1.2, fuente=FU)
desde = [A * np.cos(np.radians(90)), A * np.sin(np.radians(90)), Z0]       # nace en +y (mesial, junto al apoyo)
hasta = [A, 0.0, Z0]                                                        # la punta en +x (vestibular)
b = eq.brazo(par, desde, hasta, CB, retentivo=True)
m = b["medido"]
ok(abs(m["socavado_punta_mm"] - 0.25) < 0.02, "la punta queda en el socavado de 0,25 mm", f"{m['socavado_punta_mm']:.4f}")
ok(abs(m["largo_mm"] - np.pi / 2 * A) < 0.6, "el brazo corre un cuarto de vuelta", f"{m['largo_mm']:.2f} mm")
cara = par.a_mundo(b["interna_local"])
rr = np.hypot(cara[:, 0] / A, cara[:, 1] / A)
dist = np.abs(np.sqrt(rr ** 2 + ((cara[:, 2] - Z0) / C) ** 2) - 1) * min(A, C)
ok(dist.max() < 0.01, "la cara interna copia el diente", f"máx. {dist.max():.4f} mm")
mb = trimesh.Trimesh(b["vertices"], b["caras"], process=False)
ok(mb.is_watertight and mb.is_winding_consistent and mb.volume > 0, "el brazo es un sólido cerrado y bien orientado", f"{mb.volume:.2f} mm³")
dentro = trimesh.Trimesh(V * 0.998 + [0, 0, Z0 * 0.002], F, process=False)          # el pilar 0,01 mm más chico
ok(dentro.contains(b["vertices"]).sum() == 0, "ningún vértice del brazo entra en el diente")
s = np.linspace(0, 1, len(b["linea"]))
soc_c = par.socavado_en(par.a_local(b["linea"]))
ok(soc_c[s < 0.6].max() < 0.005, "los dos primeros tercios van por encima del ecuador", f"{soc_c[s < 0.6].max():.4f}")
ok(abs(m["ancho_base_mm"] - 2) < 1e-9 and abs(m["ancho_punta_mm"] - 1) < 1e-9 and abs(m["espesor_punta_mm"] - 0.6) < 1e-9,
   "se afina de 2 a 1 mm de ancho, el espesor en la misma proporción")

b5 = eq.brazo(par, desde, hasta, eq.CotasBrazo(0.5, 2.0, 1.0, 1.2, FU), retentivo=True)
ok(abs(b5["medido"]["socavado_punta_mm"] - 0.5) < 0.02 and b5["linea"][-1, 2] < b["linea"][-1, 2] - 0.2,
   "con 0,5 mm la punta baja más (contraprueba de la profundidad)", f"{b5['medido']['socavado_punta_mm']:.4f}")

rec = eq.brazo(par, [0, -A, Z0], [A, 0, Z0], CB, retentivo=False)
ok(rec["medido"]["socavado_max_mm"] < 0.005, "el recíproco va entero por encima del ecuador",
   f"{rec['medido']['socavado_max_mm']:.4f}")

largo = eq.brazo(par, desde, hasta, CB, retentivo=True, por=[-A, 0, Z0])
ok(largo["medido"]["largo_mm"] > 3 * np.pi / 2 * A - 1, "con «por» del otro lado da la vuelta larga",
   f"{largo['medido']['largo_mm']:.1f} mm")

an = eq.brazo(par, desde, [A * np.cos(np.radians(60)), A * np.sin(np.radians(60)), Z0], CB, retentivo=True, anular=True)
ok(abs(an["medido"]["abarca_grados"] - 330) < 2 and abs(an["medido"]["socavado_punta_mm"] - 0.25) < 0.02,
   "anular: nace junto al apoyo y da la vuelta larga hasta la punta en el socavado, del mismo lado",
   f"{an['medido']['abarca_grados']:.0f}° · punta {an['medido']['socavado_punta_mm']:.3f}")
ok(eq.brazo(par, desde, hasta, CB, retentivo=True)["medido"]["abarca_grados"] < 100,
   "contraprueba: sin «anular» el mismo brazo va por el lado corto")

# ══ 2b. La barra en I: el pilar sobre una encía plana (z = 0,5) ════════════════════════════════════════════════════
import manifold3d as _mf  # noqa: E402


def _M(v, f):
    return _mf.Manifold(_mf.Mesh(vert_properties=np.asarray(v, np.float32), tri_verts=np.asarray(f, np.uint32)))


_losa = trimesh.creation.box([30, 30, 2])
_losa.apply_translation([0, 0, -0.5])
_esc = (_M(V, F) + _M(_losa.vertices, _losa.faces))
_u = _esc.to_mesh()
VBI = np.asarray(_u.vert_properties)[:, :3].astype(float)
FBI = np.asarray(_u.tri_verts).astype(np.int64)
_t = trimesh.Trimesh(VBI, FBI).subdivide_to_size(0.4)
VBI, FBI = np.asarray(_t.vertices), np.asarray(_t.faces)
parB = eq.Paralelizado(VBI, FBI, Z, [0, 0, 6])
CBI = eq.CotasBarra(profundidad_socavado_mm=0.25, ancho_mm=2.0, espesor_mm=1.2, contacto_mm=1.0, alivio_mm=0.5, fuente=FU)
bi = eq.barra(parB, [A, 0, 3], [10, 0, 0.5], CBI, VBI, FBI)
mi = bi["medido"]
z_soc = Z0 - C * np.sqrt(1 - ((A - 0.25) / A) ** 2)
ok(abs(mi["socavado_punta_mm"] - 0.25) < 0.02 and abs(bi["linea"][-1, 2] - z_soc) < 0.03,
   "barra en I: la punta en el socavado de 0,25 mm", f"{mi['socavado_punta_mm']:.4f} · z {bi['linea'][-1, 2]:.3f} (esperado {z_soc:.3f})")
ok(abs(mi["contacto_mm"] - 1.0) < 0.05, "toca el diente 1,0 mm a lo largo de la cara", f"{mi['contacto_mm']:.3f}")
ok(abs(mi["alivio_min_mm"] - 0.5) < 0.03 and mi["alivio_mediana_mm"] >= 0.5,
   "donde no toca el diente, queda a 0,5 de la encía y del diente (lo menos)", f"{mi['alivio_min_mm']:.3f} · mediana {mi['alivio_mediana_mm']:.3f}")
mbi = trimesh.Trimesh(bi["vertices"], bi["caras"], process=False)
sol = (_M(bi["vertices"], bi["caras"]) ^ _esc).volume()
ok(mbi.is_watertight and mbi.volume > 0 and sol < 0.05, "la barra es un sólido cerrado que no se mete en el diente ni en la encía",
   f"{mbi.volume:.2f} mm³ · solape {sol:.4f} mm³")
ok(bi["linea"][0, 2] < bi["linea"][-1, 2] - 1.5, "entra desde abajo: el origen está más bajo que la punta")
bi0 = eq.barra(parB, [A, 0, 3], [10, 0, 0.5], eq.CotasBarra(0.25, 2.0, 1.2, 1.0, 0.0, FU), VBI, FBI)
ok(bi0["medido"]["alivio_min_mm"] < 0.05, "contraprueba: con alivio 0 la barra apoya en la encía", f"{bi0['medido']['alivio_min_mm']:.3f}")
bi5 = eq.barra(parB, [A, 0, 3], [10, 0, 0.5], eq.CotasBarra(0.5, 2.0, 1.2, 1.0, 0.5, FU), VBI, FBI)
ok(abs(bi5["medido"]["socavado_punta_mm"] - 0.5) < 0.02 and bi5["linea"][-1, 2] < bi["linea"][-1, 2] - 0.2,
   "contraprueba: con socavado 0,5 la punta baja más", f"{bi5['medido']['socavado_punta_mm']:.3f}")


# ══ 2c. La placa proximal (la «P» del RPI) ══════════════════════════════════════════════════════════════════════════
CP = eq.CotasPlaca(ancho_mm=4.0, alto_mm=3.0, espesor_mm=1.0, fuente=FU)
pp = eq.placa_proximal(par, [-A * 0.95, 0, 5.0], CP)
mp = pp["medido"]
# del elipsoide: arriba del ecuador (z 5 → 4) la placa apoya; abajo (4 → 2) queda bloqueada, separada hasta r(4) − r(2)
sep_esperada = A - A * np.sqrt(1 - ((2.0 - Z0) / C) ** 2)
# apoya (a menos de 0,02) desde z = 5 hasta donde el elipsoide se mete 0,02 por debajo del ecuador
apoya_esp = 1.0 + C * np.sqrt(1 - ((A - 0.02) / A) ** 2)
ok(abs(mp["apoya_alto_mm"] - apoya_esp) < 0.1, f"placa proximal: apoya en el diente de z = 5 hasta 0,02 bajo el ecuador ({apoya_esp:.2f} mm)",
   f"{mp['apoya_alto_mm']:.2f}")
ok(abs(mp["separada_max_mm"] - sep_esperada) < 0.05, f"debajo del ecuador sigue derecha (bloqueada): separada hasta {sep_esperada:.2f}",
   f"{mp['separada_max_mm']:.3f}")
mpp = trimesh.Trimesh(pp["vertices"], pp["caras"], process=False)
ok(mpp.is_watertight and mpp.volume > 0 and abs(mpp.volume - 4.0 * 3.0 * 1.0) < 2.0, "la placa es un sólido cerrado de unos 4 × 3 × 1",
   f"{mpp.volume:.2f} mm³")
_cil = trimesh.creation.cylinder(radius=4.0, height=8.0, sections=256)
_cil.apply_translation([0, 0, 4.0])
_cil = _cil.subdivide_to_size(0.3)
pcl = eq.Paralelizado(_cil.vertices, _cil.faces, Z, [0, 0, 6])
pq = eq.placa_proximal(pcl, [-4.0, 0, 6.0], CP)["medido"]
ok(pq["apoya_fraccion"] > 0.97 and pq["separada_max_mm"] < 0.02 and pq["cara_a_la_via_grados_mediana"] < 1.0,
   "contraprueba: sobre una cara paralela a la vía (un plano guía bien tallado) apoya entera", str({k: round(v, 3) for k, v in pq.items() if v is not None}))
ok(mp["cara_a_la_via_grados_mediana"] is not None and mp["cara_a_la_via_grados_mediana"] < 40,
   "dice qué tan paralela a la vía es la cara donde apoya", f"{mp['cara_a_la_via_grados_mediana']:.1f}°")


def falla(f, que, frase):
    try:
        f()
        ok(False, que)
    except ValueError as e:
        ok(frase in str(e), que, str(e)[:70])


falla(lambda: eq.brazo(par, desde, hasta, eq.CotasBrazo(0.25, 2, 1, 1.2, ""), True), "sin fuente: no", "fuente")
falla(lambda: eq.barra(parB, [A, 0, 3], [10, 0, 0.5], eq.CotasBarra(0.25, 2, 1.2, 1.0, 0.5, ""), VBI, FBI), "barra sin fuente: no", "fuente")
falla(lambda: eq.barra(parB, [A, 0, 3], [10, 0, 6.0], CBI, VBI, FBI), "barra con el origen arriba de la punta: no", "desde la encía")
falla(lambda: eq.barra(parB, [A, 0, 3], [10, 0, 0.5], eq.CotasBarra(0.25, 2, 1.2, 4.0, 0.5, FU), VBI, FBI),
      "barra con más contacto que el diente que queda: lo dice", "no hay")
falla(lambda: eq.CotasBarra(0.0, 2, 1.2, 1.0, 0.5, FU).verificar(), "barra con la punta en el ecuador (sin socavado): no", "socavado")
falla(lambda: eq.placa_proximal(par, [-A * 0.95, 0, 5.0], eq.CotasPlaca(4, 3, 1, "")), "placa sin fuente: no", "fuente")
falla(lambda: eq.placa_proximal(par, [-A * 0.95, 0, 5.0], eq.CotasPlaca(4, 9, 1, FU)), "placa de 9 mm de alto: no", "alto")
falla(lambda: eq.brazo(par, desde, hasta, eq.CotasBrazo(0.25, 2, 1, 1.2, "valor supuesto"), True), "«supuesto»: no", "fuente")
falla(lambda: eq.brazo(par, desde, hasta, eq.CotasBrazo(0.25, 1, 2, 1.2, FU), True), "la punta más ancha que la base: no", "punta")

# un pilar recto (cilindro): no hay socavado
cil = trimesh.creation.cylinder(radius=4.0, height=8.0, sections=256)
cil.apply_translation([0, 0, 4])
pc = eq.Paralelizado(cil.vertices, cil.faces, Z, [0, 0, 6])
falla(lambda: eq.brazo(pc, [0, 4, 4], [4, 0, 4], CB, True), "en un pilar recto la punta no encuentra socavado: lo dice",
      "no llega a un socavado")

# ══ 3. El apoyo oclusal ═══════════════════════════════════════════════════════════════════════════════════════════
CA = eq.CotasApoyo(largo_mm=2.5, ancho_mm=2.5, espesor_mm=1.5, fuente=FU)
ap = eq.apoyo(par, [0, A, Z0], CA)
mm = ap["medido"]
ok(abs(mm["espesor_centro_mm"] - 1.5) < 1e-9 and abs(mm["largo_mm"] - 2.5) < 1e-6 and abs(mm["ancho_mm"] - 2.5) < 1e-6,
   "la cuchara mide 2,5 × 2,5 y 1,5 de espesor en el centro")
ab = par.a_mundo(ap["abajo_local"])
dist = np.abs(np.sqrt((ab[:, 0] / A) ** 2 + (ab[:, 1] / A) ** 2 + ((ab[:, 2] - Z0) / C) ** 2) - 1) * min(A, C)
ok(dist.max() < 0.01, "la cara de abajo copia la oclusal", f"máx. {dist.max():.4f} mm")
ma = trimesh.Trimesh(ap["vertices"], ap["caras"], process=False)
ok(ma.is_watertight and ma.is_winding_consistent and ma.volume > 0, "el apoyo es un sólido cerrado y bien orientado", f"{ma.volume:.2f} mm³")
L = ap["vertices"]
ok(L[:, 1].max() <= A + 1e-3 and L[:, 1].min() > A - 2.5 - 1e-3, "nace en el borde del diente y entra 2,5 mm",
   f"y de {L[:, 1].min():.2f} a {L[:, 1].max():.2f}")
falla(lambda: eq.apoyo(par, [0, A, Z0], eq.CotasApoyo(2.5, 2.5, 1.5, "")), "apoyo sin fuente: no", "fuente")

# ══ 4. El armazón: conector mayor, silla con malla, conectores menores, brazos y apoyos ══════════════════════════
import manifold3d as mf  # noqa: E402

zz = np.linspace(-C, C, 161)
perfil = np.c_[A * np.sqrt(np.clip(1 - np.abs(zz / C) ** 4, 0, 1)), zz]
perfil[0, 0] = perfil[-1, 0] = 0.0


def solido(m):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))


losa = trimesh.creation.box(extents=[50, 40, 4])
losa.apply_translation([0, 5, -2])
escena = solido(losa)
centros = {"izq": np.array([-10.0, 8.0, 3.0]), "der": np.array([10.0, 8.0, 3.0])}
for c0 in centros.values():
    p = trimesh.creation.revolve(perfil, sections=128)
    p.apply_translation(c0)
    escena = escena + solido(p)
me = escena.to_mesh()
VE, FE = np.asarray(me.vert_properties)[:, :3].astype(float), np.asarray(me.tri_verts).astype(np.int64)
VE, FE = trimesh.remesh.subdivide_to_size(VE, FE, max_edge=1.0)     # la unión junta los coplanares en triángulos enormes


def z_arriba(r):
    return 3 + C * (1 - (r / A) ** 2) ** 0.25


# con la vía apenas inclinada (como la que propone la pantalla sobre esta escena) el paladar cruza los cortes: el
# ecuador tiene que seguir en el pilar, no saltar al paladar (que en algunos sectores está más afuera)
a3 = np.radians(3)
e3 = np.array([0, -np.sin(a3), np.cos(a3)])
p3 = eq.Paralelizado(VE, FE, e3, centros["izq"] + [0, 0, 3])
L3 = p3.linea(0.0) - centros["izq"]
r3 = np.hypot(L3[:, 0], L3[:, 1])
n3 = np.c_[2 * L3[:, :2] / A ** 2, 4 * np.sign(L3[:, 2]) * np.abs(L3[:, 2]) ** 3 / C ** 4]
n3 /= np.linalg.norm(n3, axis=1, keepdims=True)
ok(len(L3) == eq.SECTORES and r3.max() < A + 0.05 and np.percentile(np.abs(n3 @ e3), 95) < 0.05,
   "con la vía a 3°, el ecuador sigue en el pilar (no salta al paladar) y ahí la normal ⟂ vía",
   f"r máx {r3.max():.3f}, p95 |n·eje| {np.percentile(np.abs(n3 @ e3), 95):.4f}")

# el clic nunca cae en el centro: con el centro corrido 3 mm el eje vuelve al pilar, y el brazo sale igual
pc = eq.Paralelizado(VE, FE, np.array([0, 0, 1.0]), centros["izq"] + [1.5, -2.6, 3])
ok(np.hypot(*(pc.c - centros["izq"])[:2]) < 0.05, "con el clic a 3 mm del centro, el eje vuelve al centro del pilar",
   f"queda a {np.hypot(*(pc.c - centros['izq'])[:2]):.4f} mm")
try:
    bc = eq.brazo(pc, centros["izq"] + [A, 0, 0], centros["izq"] + [0, A, 0], CB, True)
    ok(abs(bc["medido"]["socavado_punta_mm"] - 0.25) < 0.02, "y el brazo retentivo sale sobre la cara, con la punta en 0,25",
       f"{bc['medido']['socavado_punta_mm']:.3f}")
except ValueError as e:
    ok(False, "y el brazo retentivo sale sobre la cara, con la punta en 0,25", str(e))

piezas, menores = [], []
CC = eq.CotasConector(espesor_mm=1.0, espesor_minimo_mm=0.8, fuente=FU)
for lado, c0 in centros.items():
    hacia = 1.0 if lado == "izq" else -1.0               # la brecha queda entre los dos
    pz = eq.Paralelizado(VE, FE, Z, c0 + [0, 0, 3])
    donde = c0 + [hacia * 3.5, 0, 0]
    donde[2] = z_arriba(3.5)
    ap = eq.apoyo(pz, donde, CA)
    piezas.append((f"apoyo {lado}", ap["vertices"], ap["caras"]))
    br = eq.brazo(pz, c0 + [hacia * A, 0, 0], c0 + [0, A, 0], CB, retentivo=True)
    piezas.append((f"retenedor {lado}", br["vertices"], br["caras"]))
    menores.append(eq.borde_conector_menor(pz, donde, ancho_mm=3.0))
    if lado == "izq":
        rc = eq.brazo(pz, c0 + [hacia * A, 0, 0], c0 + [0, -A, 0], CB, retentivo=False)
        piezas.append(("recíproco izq", rc["vertices"], rc["caras"]))
        ok(abs(br["medido"]["socavado_punta_mm"] - 0.25) < 0.02, "en el pilar de paredes rectas la punta también llega a 0,25",
           f"{br['medido']['socavado_punta_mm']:.4f}")

tira = np.array([[-14, -6, 0], [14, -6, 0], [14, 1, 0], [-14, 1, 0]], float)
silla = np.array([[-4.5, -1, 0], [4.5, -1, 0], [4.5, 13, 0], [-4.5, 13, 0]], float)
CS = eq.CotasSilla(alivio_mm=1.0, espesor_mm=1.0, agujero_mm=1.2, barra_mm=1.0, fuente=FU)
ar = eq.armazon(VE, FE, Z, tira, CC, [(silla, CS)], menores, piezas, paso_mm=0.2)
ok(ar["aprueba"] and ar["estanca"] and ar["cuerpos"] == 1, "el armazón es una sola pieza cerrada y aprueba",
   f"{ar['cuerpos']} cuerpo(s), {ar['volumen_mm3']:.0f} mm³, {ar['esquirlas_descartadas']} esquirlas, avisos {ar['avisos']}")
ma = trimesh.Trimesh(ar["vertices"], ar["caras"], process=False)

# la malla va sobre su alivio y el conector sobre el tejido: sin el escalón se tocan sólo en un plano. Con la vía a 3°
# (la que propone la pantalla) y sin pilares, conector + silla tienen que salir en una pieza; sin el escalón, en dos
sola = eq.armazon(VE, FE, e3, tira, CC, [(silla, CS)], [], [], paso_mm=0.2)
caja_m = trimesh.Trimesh(sola["vertices"], sola["caras"], process=False).bounds
ok(caja_m[0][0] > -14.1 and caja_m[1][0] < 14.1 and caja_m[0][1] > -6.1 and caja_m[1][1] < 13.1 and caja_m[1][2] < 2.0 + 2 * 0.2 + 0.05,
   "la malla y el conector no pasan de lo dibujado ni trepan a los pilares (≤ tejido + alivio + espesor + 2 pasos)",
   caja_m.round(2).tolist())
_techo = eq._bajo_el_tejido
eq._bajo_el_tejido = lambda *a: None
trepa = eq.armazon(VE, FE, e3, tira, CC, [(silla, CS)], [], [], paso_mm=0.2)
eq._bajo_el_tejido = _techo
z_trepa = float(np.asarray(trepa["vertices"])[:, 2].max())
ok(z_trepa > 5, "contraprueba: sin el techo por columna, el desplazamiento del pilar mete la silla hasta arriba", f"z máx {z_trepa:.2f}")
ok(sola["cuerpos"] == 1 and sola["medido"]["silla_1"]["escalon_mm3"] > 1, "conector y malla se unen por el escalón (vía a 3°)",
   f"{sola['cuerpos']} cuerpo(s), escalón {sola['medido']['silla_1']['escalon_mm3']:.1f} mm³")
_escalon = eq._escalon
eq._escalon = lambda mf, *a: mf.Manifold()
sin = eq.armazon(VE, FE, e3, tira, CC, [(silla, CS)], [], [], paso_mm=0.2)
eq._escalon = _escalon
ok(sin["cuerpos"] == 2 and not sin["aprueba"], "contraprueba: sin el escalón salen dos piezas y no aprueba", f"{sin['cuerpos']} cuerpos")


def toques(x, y):
    loc, _, _ = ma.ray.intersects_location([[x, y, 30.0]], [[0, 0, -1.0]], multiple_hits=True)
    return np.sort(loc[:, 2]) if len(loc) else np.zeros(0)


t = toques(0.0, -4.0)
ok(len(t) == 2 and abs(t[0]) < 0.25 and abs(t[1] - 1.0) < 0.25, "la tira: apoyada en el paladar y 1 mm de espesor", t.round(3).tolist())
ok(ar["medido"]["silla_1"]["agujeros"] >= 3, "la silla tiene agujeros (no donde la pisan los conectores: ahí va el escalón)",
   ar["medido"]["silla_1"]["agujeros"])
R0 = eq.ferula.marco(Z)
cen = eq._agujeros(silla @ R0.T, CS, fuera_de=[tira @ R0.T, *[m @ R0.T for m in menores]])
hueco = np.array([*min(cen, key=lambda q: np.linalg.norm(q - [0, 6])), 0.0]) @ R0
t = toques(hueco[0], hueco[1])
ok(not np.any((t > 0.3) & (t < 4)), "por el centro de un agujero no hay metal", t.round(3).tolist())
x_barra = hueco[0] + (CS.agujero_mm + CS.barra_mm) / 2
t = toques(x_barra, hueco[1])
ok(len(t) >= 2 and abs(t[0] - 1.0) < 0.25 and abs(t[1] - 2.0) < 0.25, "entre agujeros: la barra a 1 mm del reborde (alivio) y 1 de espesor",
   t.round(3).tolist())

sin = eq.armazon(VE, FE, Z, tira, CC, [(silla, CS)], [], piezas, paso_mm=0.2)
ok(not sin["aprueba"] and len(sin["sueltas"]) >= 2 and any("no toca el armazón" in a for a in sin["avisos"]),
   "sin los conectores menores, apoyos y brazos quedan sueltos y no aprueba (contraprueba)", sin["sueltas"])
falla(lambda: eq.armazon(VE, FE, Z, tira, eq.CotasConector(1.0, 0.8, ""), [], [], []), "conector sin fuente: no", "fuente")
falla(lambda: eq.armazon(VE, FE, Z, tira, CC, [(silla, eq.CotasSilla(1.0, 1.0, 1.2, 1.0, "supuesto"))], [], []),
      "silla con fuente «supuesta»: no", "fuente")

# ══ 5. Las operaciones ═══════════════════════════════════════════════════════════════════════════════════════════
import json  # noqa: E402
import tempfile  # noqa: E402
import servidor  # noqa: E402
OP = servidor.OPERACIONES
est = {"salida": tempfile.mkdtemp(), "mallas": {"arc": (VE, FE)}, "margenes": {}, "rutas": {}}
pa = OP["esqueletico_paralelizar"][0](est, {"malla": "arc", "eje": [0, 0, 1], "centro": list(centros["izq"] + [0, 0, 3]),
                                            "profundidad_mm": 0.25})
ok(len(pa["ecuador"]) > 100 and abs(np.mean(np.array(pa["ecuador"])[:, 2]) - 3) < 0.05 and len(pa["socavado"]) > 100,
   "paralelizar: el ecuador del pilar a z = 3 y la línea de 0,25", f"{len(pa['ecuador'])} y {len(pa['socavado'])} puntos")
pe = OP["esqueletico_paralelizar"][0](est, {"malla": "arc"})
ok(abs(abs(pe["eje"][2]) - 1) < 0.05 and pe["ecuador"] == [], "sin eje ni pilar: propone la vía (perpendicular al paladar)",
   [round(x, 3) for x in pe["eje"]])
pil = []
for lado, c0 in centros.items():
    h = 1.0 if lado == "izq" else -1.0
    dd = c0 + [h * 3.5, 0, 0]
    dd[2] = z_arriba(3.5)
    pil.append({"centro": list(c0 + [0, 0, 3]), "apoyo": list(dd), "retentivo": list(c0 + [0, A, 0]),
                "reciproco": list(c0 + [0, -A, 0]) if lado == "izq" else None})
args = {"malla": "arc", "eje": [0, 0, 1], "pilares": pil,
        "brazo": {"profundidad_socavado_mm": 0.25, "ancho_base_mm": 2, "ancho_punta_mm": 1, "espesor_base_mm": 1.2, "fuente": FU},
        "apoyo": {"largo_mm": 2.5, "ancho_mm": 2.5, "espesor_mm": 1.5, "fuente": FU},
        "conector": {"espesor_mm": 1.0, "espesor_minimo_mm": 0.8, "ancho_menor_mm": 3.0, "fuente": FU},
        "conector_borde": tira.tolist(), "sillas": [{"borde": silla.tolist()}],
        "silla": {"alivio_mm": 1.0, "espesor_mm": 1.0, "agujero_mm": 1.2, "barra_mm": 1.0, "fuente": FU}}
ra = OP["esqueletico_armazon"][0](est, args)
stl = os.path.join(est["salida"], ra.get("stl") or "-")
ok(ra["aprueba"] and os.path.exists(stl) and trimesh.load(stl).is_watertight and len(ra["medido"]["pilares"]) == 2
   and abs(ra["medido"]["pilares"][0]["retentivo"]["socavado_punta_mm"] - 0.25) < 0.02 and ra["medido"]["pilares"][0]["reciproco"],
   "armazón: aprueba, escribe el STL estanco y lo medido por pilar", f"{ra.get('stl')}, avisos {ra['avisos']}")
ok(len(json.dumps(ra)) > 0, "la respuesta se puede mandar como JSON")
pil_an = [dict(pil[0], tipo="anular", reciproco=None), pil[1]]
ran = OP["esqueletico_armazon"][0](est, {**args, "pilares": pil_an})
ok(ran["aprueba"] and ran["medido"]["pilares"][0]["tipo"] == "anular"
   and ran["medido"]["pilares"][0]["retentivo"]["abarca_grados"] > 180,
   "armazón con un anular: aprueba y dice cuánto abarca", f"{ran['medido']['pilares'][0]['retentivo'].get('abarca_grados') if ran.get('medido') else ran['avisos']}")
sin_o = OP["esqueletico_armazon"][0](est, {**args, "pilares": [dict(pil[0], tipo="barra"), pil[1]],
                                          "barra": {"profundidad_socavado_mm": 0.25, "ancho_mm": 2, "espesor_mm": 1.2,
                                                    "contacto_mm": 1, "alivio_mm": 0.5, "fuente": FU}})
ok(not sin_o["aprueba"] and "origen" in sin_o["avisos"][0], "una barra sin origen: lo dice", sin_o["avisos"][0][:60])
c_izq = centros["izq"]
rpi = dict(pil[0], tipo="barra", origen=list(c_izq + [1.0, 9.0, -3.0]), placa=list(c_izq + [A * 0.95, 0, 1.0]), reciproco=None)
rr = OP["esqueletico_armazon"][0](est, {**args, "pilares": [rpi, pil[1]],
                                       "barra": {"profundidad_socavado_mm": 0.25, "ancho_mm": 2, "espesor_mm": 1.2,
                                                 "contacto_mm": 0.5, "alivio_mm": 0.3, "fuente": FU},
                                       "placa_cotas": {"ancho_mm": 4, "alto_mm": 3, "espesor_mm": 1, "fuente": FU}})
m0 = (rr.get("medido") or {}).get("pilares", [{}])[0]
ok(m0.get("tipo") == "barra" and abs(m0["retentivo"]["contacto_mm"] - 0.5) < 0.1 and m0.get("placa")
   and m0["placa"]["apoya_alto_mm"] > 0.5 and any("placa proximal del pilar 1" in x for x in rr["avisos"]),
   "armazón con un RPI (apoyo, placa proximal y barra en I): lo mide y avisa lo bloqueado bajo la placa",
   f"{m0.get('placa')} · {rr['avisos'][:3]}")
raro = OP["esqueletico_armazon"][0](est, {**args, "pilares": [dict(pil[0], tipo="gancho")]})
ok(not raro["aprueba"] and "desconocido" in raro["avisos"][0], "un tipo de retenedor desconocido: se niega")
falta = OP["esqueletico_armazon"][0](est, {**args, "brazo": {"profundidad_socavado_mm": 0.25}})
ok(not falta["aprueba"] and "faltan datos" in falta["avisos"][0], "sin todas las medidas del brazo: lo dice", falta["avisos"][0][:60])

print()
print("TODO OK" if not FALLAS else f"{len(FALLAS)} FALLAS: {FALLAS}")
sys.exit(1 if FALLAS else 0)
