"""Pruebas de la operación `ayuda` — python3 pruebas/ayuda.py

`ayuda` es lo que lee el conector del chat para saber cómo se usa cada operación. Sale del código (los argumentos
que la operación lee del pedido) y de docs/general-protocolo.md (su fila). Lo que se prueba:

  1. Toda operación tiene ayuda y su fila en el protocolo: una operación nueva sin documentar falla acá, no en el
     chat de un odontólogo que no sabe qué mandarle.
  2. Los argumentos salen bien contra lo que se sabe del código: `a["x"]` obligatorio, `a.get("x", d)` opcional con
     su `d`, `"x" in a` opcional, y los que lee una función a la que se le pasa el pedido.
  3. Contraprueba: una operación que no existe se niega, y una función inventada con lecturas conocidas da
     exactamente esas, ni una más.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import servidor  # noqa: E402

fallos = 0


def ok(c, m, extra=""):
    global fallos
    print(("OK    " if c else "FALLA ") + m + (f"  → {extra}" if extra else ""))
    if not c:
        fallos += 1


estado = {"salida": "/tmp", "mallas": {}, "margenes": {}}

# 1. todas
sin_fila = [op for op in servidor.OPERACIONES if not servidor._ayuda(estado, {"op": op})["protocolo"]]
ok(not sin_fila, f"las {len(servidor.OPERACIONES)} operaciones tienen su fila en docs/general-protocolo.md", sin_fila)
sin_resumen = [op for op, (_, r) in servidor.OPERACIONES.items() if not r]
ok(not sin_resumen, "y todas tienen resumen", sin_resumen)

# 2. contra el código conocido
a = {d["nombre"]: d for d in servidor._ayuda(estado, {"op": "abrir_malla"})["argumentos"]}
ok(a.get("ruta", {}).get("obligatorio") is True, "abrir_malla: `ruta` obligatoria (a[\"ruta\"])")
ok(a.get("nombre", {}).get("obligatorio") is False, "abrir_malla: `nombre` opcional (a.get)")
ok(a.get("tolerancia_mm", {}).get("si_falta") == "0.02", "abrir_malla: `tolerancia_mm` opcional, 0.02 si falta",
   a.get("tolerancia_mm"))
# protesis_juego_montar lee `inferior`/`superior` dentro de _par_de_protesis(estado, a)
a = {d["nombre"] for d in servidor._ayuda(estado, {"op": "protesis_juego_montar"})["argumentos"]}
ok({"inferior", "superior", "juego", "clics"} <= a, "protesis_juego_montar: incluye lo que lee _par_de_protesis", a)

# 3. contraprueba
try:
    servidor._ayuda(estado, {"op": "no_existe"})
    ok(False, "una operación que no existe se niega")
except ValueError as e:
    ok("no_existe" in str(e), "una operación que no existe se niega", e)

fuente = '''
def _ayudante(estado, pedido):
    return pedido["de_ayudante"], pedido.get("opcional_ayudante", 3)

def _inventada(estado, a):
    x = a["uno"]
    y = a.get("dos", 1.5)
    if "tres" in a:
        pass
    _ayudante(estado, a)
    otro = {"no_es_a": 1}
    return otro["no_es_a"]
'''
original = servidor._fuente_propia
servidor._fuente_propia = lambda: fuente
try:
    got = {d["nombre"]: d for d in servidor._argumentos_de("_inventada")}
finally:
    servidor._fuente_propia = original
ok(set(got) == {"uno", "dos", "tres", "de_ayudante", "opcional_ayudante"}, "función inventada: exactamente lo que lee",
   sorted(got))
ok(got["uno"]["obligatorio"] and got["de_ayudante"]["obligatorio"], "`a[\"x\"]` (también en el ayudante) es obligatorio")
ok(got["dos"]["si_falta"] == "1.5" and got["opcional_ayudante"]["si_falta"] == "3", "`a.get(x, d)` dice su d")
ok(got["tres"]["obligatorio"] is False, "`\"x\" in a` es opcional")

print("TODO OK" if not fallos else f"{fallos} FALLAN")
sys.exit(1 if fallos else 0)
