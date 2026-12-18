"""Varias coronas en la misma arcada (`piezas`) y su envío juntas (`enviar`), sobre cubos de volumen conocido.

La pieza ACTIVA ocupa las claves por malla del estado; `guardar` la pasa a `piezas[malla][fdi]` (el FDI sale de su
corona), `abrir` la devuelve (guardando antes la activa), `borrar` la descarta y deja de ser vecina. «Enviar» manda la
activa y cada guardada que «Sólido» aprobó: cubos de 4 (64 mm³) y de 3 (27 mm³) salen los dos, cada STL con su volumen;
la contraprueba es una guardada sin aprobar, que no sale y lo dice.
"""
import os
import sys
import tempfile

import numpy as np
import trimesh

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import servidor  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK   " if c else "FALLA") + f" {m}" + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


piezas = servidor.OPERACIONES["piezas"][0]
enviar = servidor.OPERACIONES["enviar"][0]
sal = tempfile.mkdtemp()
cubo = lambda l: trimesh.creation.box((l, l, l))  # noqa: E731
arc = cubo(30)
estado = {"salida": sal, "mallas": {"arc": (np.asarray(arc.vertices), np.asarray(arc.faces))}}


def poner(fdi, lado, aprueba=True, vistas=("corona", "solido")):
    """Lo que dejan «Margen», «Corona» y «Sólido» para una pieza, y sus vistas en disco con un contenido que la nombra."""
    c = cubo(lado)
    V, F = np.asarray(c.vertices), np.asarray(c.faces)
    estado.setdefault("margenes", {})["arc"] = np.array([[fdi, 0, 0], [fdi, 1, 0], [fdi, 0, 1.0]])
    estado.setdefault("marcos_corona", {})["arc"] = {"fdi": fdi, "antagonista": None}
    estado.setdefault("coronas", {})["arc"] = (V, F)
    estado.setdefault("solidos", {})["arc"] = (V, F)
    estado.setdefault("aprobados", {})["arc"] = {
        "aprueba": aprueba, "avisos": [] if aprueba else ["el borde queda a 400 µm"], "volumen_mm3": float(lado) ** 3,
        "eje": None, "cotas": {"cierre_margen": {"max_mm": 0.04}}}
    for v in vistas:
        open(os.path.join(sal, f"{v}_arc.drc"), "w").write(f"{v} {fdi}")


poner(16, 4)
r = piezas(estado, {"malla": "arc"})
ok(r["activa"] == 16 and r["guardadas"] == [], "listar: la activa sale de la corona colocada", str(r["activa"]))
r = piezas(estado, {"malla": "arc", "accion": "guardar"})
g = r["guardadas"][0] if r["guardadas"] else {}
ok(r["activa"] is None and g.get("fdi") == 16 and g.get("aprobada") is True and g.get("ver") == "solido_arc_p16.drc",
   "guardar: la arcada queda libre y el 16 guardado, aprobado, con su vista más avanzada", str(r))
ok(all(k not in estado.get(k_, {}) for k_ in servidor.CLAVES_PIEZA for k in ["arc"]),
   "y no queda nada suyo en las claves de la pieza activa")
ok(open(os.path.join(sal, "solido_arc_p16.drc")).read() == "solido 16" and g.get("margen") and g["margen"][0][0] == 16,
   "su vista se copió aparte (el paso siguiente escribe encima de la otra) y su margen viene en la lista")
r = piezas(estado, {"malla": "arc", "accion": "guardar"})
ok(not r["aprueba"] and "corona colocada" in r["avisos"][0], "guardar sin corona colocada se niega", r["avisos"][0][:60])

poner(15, 3)
open(os.path.join(sal, "solido_arc.drc"), "w").write("solido 15")
estado["oclusiones_piezas"] = {"arc": {16: estado["piezas"]["arc"][16]["estado"]["coronas"]}}
r = enviar(estado, {"malla": "arc", "fdi": 15, "material": "Zirconia", "destino": os.path.join(sal, "caso")})
ok(r["aprueba"] and r.get("piezas") == [15, 16], "enviar: salen la activa y la guardada aprobada", str(r.get("piezas") or r["avisos"]))
if r["aprueba"]:
    vol = {f: trimesh.load(os.path.join(r["destino"], f"restauracion_{f}.stl")).volume for f in (15, 16)}
    ok(abs(vol[15] - 27) < 1e-6 and abs(vol[16] - 64) < 1e-6, "cada STL es su sólido medido (27 y 64 mm³)", str(vol))
    ok(abs(r["volumen_mm3"] - 91) < 1e-6 and r["presupuesto_mm"] < 1e-6, "el volumen es la suma y el presupuesto el redondeo",
       f"{r['volumen_mm3']} · {r['presupuesto_mm']}")

# contraprueba: una guardada sin aprobar no sale
r = piezas(estado, {"malla": "arc", "accion": "guardar"})
poner(14, 2, aprueba=False)
piezas(estado, {"malla": "arc", "accion": "guardar"})
poner(17, 5)
r = enviar(estado, {"malla": "arc", "fdi": 17, "material": "Zirconia", "destino": os.path.join(sal, "caso2")})
ok(r["aprueba"] and r.get("piezas") == [17, 15, 16] and any("el 14" in x and "no va" in x for x in r["avisos"]),
   "contraprueba: la guardada que «Sólido» no aprobó no sale, y lo dice", str(r.get("piezas")) + " " + str(r["avisos"])[:120])
ok(not os.path.exists(os.path.join(sal, "caso2", "restauracion_14.stl")), "y su STL no está en la carpeta")

r = piezas(estado, {"malla": "arc", "accion": "abrir", "fdi": 16})
ok(r["activa"] == 16 and [x["fdi"] for x in r["guardadas"]] == [14, 15, 17] and len(estado["solidos"]["arc"][0]) == 8
   and abs(trimesh.Trimesh(*estado["solidos"]["arc"]).volume - 64) < 1e-6,
   "abrir el 16 con el 17 activo: el 17 se guarda y el 16 vuelve con su sólido", str(r["activa"]))
r = piezas(estado, {"malla": "arc", "accion": "borrar", "fdi": 15})
ok([x["fdi"] for x in r["guardadas"]] == [14, 17], "borrar el 15 lo descarta", str([x["fdi"] for x in r["guardadas"]]))
estado["oclusiones_piezas"]["arc"][14] = estado["piezas"]["arc"][14]["estado"]["coronas"]
piezas(estado, {"malla": "arc", "accion": "borrar", "fdi": 14})
ok(14 not in estado["oclusiones_piezas"]["arc"], "y la borrada deja de ser vecina en el ajuste")
r = piezas(estado, {"malla": "arc", "accion": "abrir", "fdi": 99})
ok(not r["aprueba"] and "no está guardado" in r["avisos"][0], "abrir una que no está guardada se niega", r["avisos"][0])
piezas(estado, {"malla": "arc", "accion": "guardar"})
poner(17, 5)
r = piezas(estado, {"malla": "arc", "accion": "guardar"})
ok(not r["aprueba"] and "ya hay un 17" in r["avisos"][0], "guardar una pieza que ya está guardada se niega (saldría dos veces)",
   r["avisos"][0][:60])
for k in servidor.CLAVES_PIEZA:
    estado.get(k, {}).pop("arc", None)
estado["margenes"]["arc"] = np.zeros((3, 3))          # un margen trazado y sin corona todavía
r = piezas(estado, {"malla": "arc", "accion": "abrir", "fdi": 17})
ok(r["activa"] == 17 and any("margen trazado sin corona" in x for x in r["avisos"]),
   "abrir con un margen a medias: se descarta y lo dice", str(r["avisos"]))
ruta = os.path.join(sal, "arc.stl")
arc.export(ruta)
servidor.OPERACIONES["abrir_malla"][0](estado, {"ruta": ruta, "nombre": "arc"})
ok(not estado["piezas"].get("arc") and "arc" not in estado.get("oclusiones_piezas", {}),
   "volver a abrir la arcada descarta sus piezas guardadas (si no, «Enviar» mandaría lo que la pantalla ya no muestra)")
for mal in ({"malla": "arc", "accion": "pintar"}, {"malla": "otra"}, {"malla": "arc", "accion": "abrir"}):
    try:
        piezas(estado, mal)
        ok(False, f"se rechaza {mal}")
    except ValueError as e:
        ok(True, f"se rechaza {mal}", str(e)[:50])

print()
print("todo bien" if not fallos else f"{fallos} fallas")
sys.exit(1 if fallos else 0)
