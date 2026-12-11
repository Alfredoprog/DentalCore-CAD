"""Pruebas de Motor/unidades.py — python3 pruebas/unidades.py

El plan de varias piezas: las reglas de unir de Apex y las del CAD, cada una con su contraprueba.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from unidades import planificar, unir, vecinos  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


ZR = {"nombre": "Zirconia 3Y", "fuente": "prospecto del fabricante"}

# ══ 1. VECINOS ══
ok(vecinos(14, 15) and vecinos(11, 21) and vecinos(31, 41), "14-15, 11-21 y 31-41 son vecinos")
ok(not vecinos(18, 28) and not vecinos(14, 16) and not vecinos(16, 46), "18-28, 14-16 y 16-46 no")

# ══ 2. LA REGLA DE APEX: UNIR VUELVE PILARES, SEPARAR VUELVE CORONAS ══
u = unir({14: {"tipo": "corona", "conectado_a": []}}, 14, 15)
ok(u[14]["tipo"] == "pilar" and u[15]["tipo"] == "pilar" and u[14]["conectado_a"] == [15] and u[15]["conectado_a"] == [14],
   "unir 14 (corona) con 15 (nuevo): los dos pilares, unidos en los dos sentidos")
u[15]["tipo"] = "pontico"
u = unir(u, 15, 16)
ok(u[15]["tipo"] == "pontico" and u[16]["tipo"] == "pilar", "unir un póntico no lo vuelve pilar")
u2 = unir(u, 15, 16, False)
ok(u2[16]["tipo"] == "corona" and u2[15]["tipo"] == "pontico" and u2[15]["conectado_a"] == [14],
   "separar 15-16: el 16 se queda sin uniones y vuelve a corona; el 15 sigue unido al 14")
ok(u[16]["tipo"] == "pilar", "y no tocó el original")

# ══ 3. UN PUENTE BIEN ARMADO ══
r = planificar([{"fdi": 14, "tipo": "pilar", "material": ZR, "color": "A2", "conectado_a": [15]},
                {"fdi": 15, "tipo": "pontico", "material": ZR, "color": "A2", "conectado_a": [14, 16]},
                {"fdi": 16, "tipo": "pilar", "material": ZR, "color": "A2", "conectado_a": [15]},
                {"fdi": 36, "tipo": "corona", "material": ZR, "color": "A3"}])
ok(r["aprueba"] and r["puentes"] == [[16, 15, 14]], "14-15-16 + una corona suelta: aprueba, un puente en orden de arcada",
   str(r["puentes"]) + " " + " | ".join(r["avisos"]))

# ══ 4. CONTRAPRUEBAS ══
r = planificar([{"fdi": 14, "tipo": "pilar", "material": ZR, "conectado_a": [15]},
                {"fdi": 15, "tipo": "pontico", "material": ZR, "conectado_a": [14]}])
ok(any("cantiléver" in a for a in r["avisos"]), "14-15 con el póntico en la punta: cantiléver")
r = planificar([{"fdi": 15, "tipo": "pontico", "material": ZR}])
ok(any("no tiene de qué colgar" in a for a in r["avisos"]), "un póntico suelto: no tiene de qué colgar")
r = planificar([{"fdi": 14, "tipo": "pilar", "material": ZR, "conectado_a": [16]},
                {"fdi": 16, "tipo": "pilar", "material": ZR, "conectado_a": [14]}])
ok(any("no son vecinos" in a for a in r["avisos"]) and r["puentes"] == [], "14 unido al 16 salteando el 15: no son vecinos")
r = planificar([{"fdi": 14, "tipo": "pilar", "material": ZR, "conectado_a": [15]},
                {"fdi": 15, "tipo": "pilar", "material": {"nombre": "Disilicato", "fuente": "x"}}])
ok(r["puentes"] == [[15, 14]] and any("mezcla materiales" in a for a in r["avisos"]),
   "unión de un solo lado se completa; y mezclar materiales en un puente avisa", str(r["puentes"]))
r = planificar([{"fdi": 11, "tipo": "carilla", "material": ZR, "color": "Z9"}])
ok(any("no tiene flujo de diseño" in a for a in r["avisos"]) and any("guía VITA" in a for a in r["avisos"]),
   "carilla: se planifica pero dice que no tiene flujo; color fuera de VITA avisa")
r = planificar([{"fdi": 36, "tipo": "corona", "material": {"nombre": "Zirconia"}}])
ok(any("no dice de dónde" in a for a in r["avisos"]), "material sin fuente avisa")
r = planificar([{"fdi": 19, "tipo": "corona"}, {"fdi": 36, "tipo": "puente"}])
ok(len(r["avisos"]) == 2 and not r["unidades"], "19 no es FDI; «puente» no es un tipo")


# ══ LOS LÍMITES DEL PUENTE QUE DA EL FABRICANTE DEL MATERIAL ══
def _puente(fdis, tipos, mat):
    seq = list(zip(fdis, tipos))
    return planificar([{"fdi": f, "tipo": t, "material": mat,
                        "conectado_a": [x for x in (fdis[k - 1] if k else None, fdis[k + 1] if k + 1 < len(fdis) else None) if x]}
                       for k, (f, t) in enumerate(seq)])


EMAX = {"nombre": "e.max CAD", "fuente": "IFU", "puente": {"max_unidades": 3, "max_ponticos_seguidos": 1,
                                                            "voladizo_ponticos": 0, "pilar_terminal_hasta": 5, "fuente": "IFU p.2"}}
PRIME = {"nombre": "ZirCAD Prime", "fuente": "IFU", "puente": {"max_ponticos_seguidos": 2, "voladizo_ponticos": 1, "fuente": "IFU p.2, p.4"}}
r = _puente([13, 14, 15], ["pilar", "pontico", "pilar"], EMAX)
ok(r["aprueba"], "e.max CAD: 13-14-15 (3 unidades, terminal en el 5) aprueba", "; ".join(r["avisos"]))
r = _puente([14, 15, 16], ["pilar", "pontico", "pilar"], EMAX)
ok(not r["aprueba"] and "pieza 5" in r["avisos"][0] and "IFU p.2" in r["avisos"][0],
   "e.max CAD: 14-15-16 no (el pilar terminal es un molar) y cita la fuente", r["avisos"][0])
r = _puente([12, 13, 14, 15], ["pilar", "pontico", "pontico", "pilar"], EMAX)
ok(not r["aprueba"] and any("4 unidades" in a for a in r["avisos"]) and any("2 pónticos seguidos" in a for a in r["avisos"]),
   "e.max CAD: 4 unidades con 2 pónticos, dos avisos", " | ".join(r["avisos"]))
r = _puente([14, 15, 16, 17], ["pilar", "pontico", "pontico", "pilar"], PRIME)
ok(r["aprueba"], "ZirCAD Prime: 2 pónticos seguidos aprueba (no da máximo de unidades)", "; ".join(r["avisos"]))
r = _puente([13, 14, 15, 16, 17], ["pilar", "pontico", "pontico", "pontico", "pilar"], PRIME)
ok(not r["aprueba"] and "3 pónticos seguidos" in " ".join(r["avisos"]), "ZirCAD Prime: 3 pónticos seguidos no")
r = _puente([14, 15, 16], ["pilar", "pontico", "pilar"], {"nombre": "PCR", "fuente": "IFU", "puente": None})
ok(not r["aprueba"] and "no indica puentes" in r["avisos"][0], "un material cuyo fabricante no indica puentes: lo dice")
r = _puente([14, 15, 16], ["pilar", "pontico", "pilar"], {"nombre": "x", "fuente": "IFU", "puente": {"max_unidades": 3}})
ok(not r["aprueba"] and "no dicen de dónde" in r["avisos"][0], "límites sin fuente: se niega a usarlos")
r = _puente([14, 15, 16, 17], ["pilar", "pontico", "pontico", "pilar"], {"nombre": "x", "fuente": "IFU"})
ok(r["aprueba"], "contraprueba: sin límites del fabricante no se inventa ninguno (4 unidades, 2 pónticos aprueba)")
print(f"\n{fallos} fallos")
sys.exit(1 if fallos else 0)
