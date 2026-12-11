"""EL PLAN DE UN CASO DE VARIAS PIEZAS: qué se hace en cada diente y qué dientes van unidos.

Lo que el odontograma marca, el Motor lo valida y lo devuelve ordenado; la pantalla muestra lo que vuelve, no decide.
Las reglas de unir y separar son las de Apex DentalCraft (`ui/case_panel.rs`, `toggle_connector`, GPL-3.0): unir dos
coronas las vuelve pilares; un pilar o póntico que se queda sin uniones vuelve a corona. Las demás son del CAD:

· sólo se unen dientes VECINOS de la misma arcada (el 11 y el 21 son vecinos; el 18 y el 28 no).
· un puente empieza y termina en un pilar: un póntico en el extremo es un cantiléver (igual que `Geometria/src/puente.rs`,
  que se niega a fusionarlo). Un póntico suelto, sin uniones, no tiene de qué colgar.
· un puente se fresa en un bloque: todas sus piezas del mismo material.
· el color es de la guía VITA (la lista de Apex, `VITA_SHADES`).
· LOS LÍMITES DEL PUENTE SON DEL MATERIAL, y sólo si su fabricante los da (`material.puente`, con fuente): unidades,
  pónticos seguidos, pónticos en voladizo, hasta qué pieza puede ir el pilar terminal. Sin el dato no se inventa uno:
  los CAD de laboratorio traen estos límites VACÍOS por material y los carga quien configura el material (estudio de
  estudio de flujos de laboratorio). `puente: None` explícito = el fabricante no indica puentes.
· carilla y cofia se pueden planificar, pero NO tienen flujo de diseño propio desde el plan (en Apex tampoco: son una
  etiqueta sobre el flujo de la corona). Se dice, no se disimula. La incrustación sí (09/12): el flujo de la corona con
  la cáscara por la cavidad.
"""
SUPERIOR = [18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28]
INFERIOR = [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38]
VITA = ["A1", "A2", "A3", "A3.5", "A4", "B1", "B2", "B3", "BL1", "BL2", "BL3", "C1", "C2", "D2", "D3"]
TIPOS = {"corona": "Corona", "pilar": "Pilar de puente", "pontico": "Póntico", "carilla": "Carilla",
         "incrustacion": "Incrustación (inlay / onlay)", "cofia": "Cofia / estructura"}
CON_FLUJO = {"corona", "pilar", "pontico", "incrustacion"}


def _lugar(fdi: int):
    for arcada in (SUPERIOR, INFERIOR):
        if fdi in arcada:
            return arcada, arcada.index(fdi)
    return None, None


def vecinos(a: int, b: int) -> bool:
    arc_a, i = _lugar(a)
    arc_b, j = _lugar(b)
    return arc_a is not None and arc_a is arc_b and abs(i - j) == 1


def unir(unidades: dict, a: int, b: int, unir_: bool = True) -> dict:
    """La regla de Apex (`toggle_connector`), sobre una copia: `unidades` = {fdi: {tipo, conectado_a, ...}}."""
    u = {k: {**v, "conectado_a": list(v.get("conectado_a", []))} for k, v in unidades.items()}
    for f in (a, b):
        u.setdefault(f, {"tipo": "pilar" if unir_ else "corona", "conectado_a": []})
    for x, y in ((a, b), (b, a)):
        c = u[x]["conectado_a"]
        if unir_:
            if y not in c:
                c.append(y)
                c.sort()
            if u[x]["tipo"] == "corona":
                u[x]["tipo"] = "pilar"
        else:
            u[x]["conectado_a"] = [z for z in c if z != y]
            if not u[x]["conectado_a"] and u[x]["tipo"] in ("pilar", "pontico"):
                u[x]["tipo"] = "corona"
    return u


def _limites_del_material(nombre: str, tipos: list, fdis: list, material: dict | None) -> list:
    """Los avisos de un puente contra los límites que da el fabricante de su material (ver el encabezado)."""
    if not material or "puente" not in material:
        return []
    lim, mat = material["puente"], material.get("nombre") or "el material"
    if lim is None:
        return [f"el puente {nombre}: el fabricante de {mat} no indica puentes."]
    fuente = str(lim.get("fuente") or "").strip()
    if not fuente:
        return [f"el puente {nombre}: los límites de puente de {mat} no dicen de dónde salen."]
    av, cita = [], f" ({fuente})"
    if lim.get("max_unidades") is not None and len(tipos) > int(lim["max_unidades"]):
        av.append(f"el puente {nombre} tiene {len(tipos)} unidades y {mat} admite hasta {int(lim['max_unidades'])}{cita}.")
    # pónticos seguidos: la corrida más larga, sin contar las de las puntas (ésas son voladizo)
    corridas, k = [], 0
    for i, t in enumerate(tipos + ["pilar"]):
        if t == "pontico":
            k += 1
        else:
            if k:
                corridas.append((i - k, k))
            k = 0
    entre = [n for i, n in corridas if i > 0 and i + n < len(tipos)]
    puntas = [n for i, n in corridas if i == 0 or i + n == len(tipos)]
    if lim.get("max_ponticos_seguidos") is not None and entre and max(entre) > int(lim["max_ponticos_seguidos"]):
        av.append(f"el puente {nombre} tiene {max(entre)} pónticos seguidos y {mat} admite hasta "
                  f"{int(lim['max_ponticos_seguidos'])}{cita}.")
    if puntas:
        v = lim.get("voladizo_ponticos")
        if v is not None and max(puntas) > int(v):
            av.append(f"el puente {nombre} tiene {max(puntas)} póntico(s) en voladizo y {mat} "
                      + (f"admite hasta {int(v)}" if int(v) else "no lo admite") + f"{cita}.")
    hasta = lim.get("pilar_terminal_hasta")
    if hasta is not None:
        lejos = [f for f in fdis if f % 10 > int(hasta)]
        if lejos:
            av.append(f"el puente {nombre} llega hasta el {max(lejos, key=lambda f: f % 10)}: {mat} admite "
                      f"puentes con el pilar terminal hasta la pieza {int(hasta)}{cita}.")
    return av


def planificar(unidades: list) -> dict:
    """`unidades`: [{fdi, tipo, material?: {nombre, fuente}, color?, conectado_a?: [fdi]}]. Devuelve las unidades
    normalizadas (uniones simétricas, en orden de arcada), los puentes (cada uno, la lista de fdi en orden), los avisos
    y si aprueba."""
    avisos, por_fdi = [], {}
    for x in unidades:
        f = int(x["fdi"])
        if _lugar(f)[0] is None:
            avisos.append(f"{f} no es un diente permanente en notación FDI.")
            continue
        if f in por_fdi:
            avisos.append(f"el {f} está dos veces en el plan.")
            continue
        t = str(x.get("tipo") or "")
        if t not in TIPOS:
            avisos.append(f"el {f}: «{t}» no es un tipo de trabajo ({', '.join(TIPOS)}).")
            continue
        por_fdi[f] = {"fdi": f, "tipo": t, "material": x.get("material"), "color": x.get("color") or None,
                      "conectado_a": sorted({int(c) for c in x.get("conectado_a") or []})}
    # uniones: sólo entre vecinos de la misma arcada que estén en el plan, y simétricas
    for f, u in por_fdi.items():
        buenas = []
        for c in u["conectado_a"]:
            if not vecinos(f, c):
                avisos.append(f"el {f} y el {c} no son vecinos en la arcada: no se pueden unir.")
            elif c not in por_fdi:
                avisos.append(f"el {f} está unido al {c}, que no está en el plan.")
            else:
                buenas.append(c)
        u["conectado_a"] = buenas
    for f, u in por_fdi.items():
        for c in u["conectado_a"]:
            if f not in por_fdi[c]["conectado_a"]:
                por_fdi[c]["conectado_a"] = sorted(por_fdi[c]["conectado_a"] + [f])
    # puentes: componentes conexas de las uniones, cada una en orden de la arcada
    orden = SUPERIOR + INFERIOR
    puentes, vistos = [], set()
    for f in orden:
        if f not in por_fdi or f in vistos or not por_fdi[f]["conectado_a"]:
            continue
        comp, pila = set(), [f]
        while pila:
            x = pila.pop()
            if x not in comp:
                comp.add(x)
                pila.extend(por_fdi[x]["conectado_a"])
        vistos |= comp
        puentes.append(sorted(comp, key=orden.index))
    for p in puentes:
        nombre = "-".join(map(str, p))
        if por_fdi[p[0]]["tipo"] == "pontico" or por_fdi[p[-1]]["tipo"] == "pontico":
            avisos.append(f"el puente {nombre} termina en un póntico: es un cantiléver. Un puente empieza y termina "
                          f"en un pilar.")
        ajenos = [f for f in p if por_fdi[f]["tipo"] not in ("pilar", "pontico")]
        if ajenos:
            avisos.append(f"en el puente {nombre}, {', '.join(map(str, ajenos))} no es pilar ni póntico.")
        mats = {(por_fdi[f]["material"] or {}).get("nombre") for f in p}
        if len(mats) > 1:
            avisos.append(f"el puente {nombre} mezcla materiales ({', '.join(sorted(str(m) for m in mats))}): se fresa "
                          f"en un solo bloque.")
        else:
            avisos += _limites_del_material(nombre, [por_fdi[f]["tipo"] for f in p], p, por_fdi[p[0]]["material"])
    for f, u in por_fdi.items():
        if u["tipo"] == "pontico" and f not in vistos:
            avisos.append(f"el póntico {f} no está unido a nada: no tiene de qué colgar.")
        if u["tipo"] == "pilar" and f not in vistos:
            avisos.append(f"el {f} está marcado pilar pero no es parte de ningún puente.")
        if u["tipo"] not in CON_FLUJO:
            avisos.append(f"el {f} ({TIPOS[u['tipo']].lower()}): todavía no tiene flujo de diseño propio en el CAD; "
                          f"se puede planificar, no diseñar.")
        if u["color"] and u["color"] not in VITA:
            avisos.append(f"el {f}: el color «{u['color']}» no es de la guía VITA ({', '.join(VITA)}).")
        m = u["material"]
        if m and not str(m.get("fuente") or "").strip():
            avisos.append(f"el {f}: el material «{m.get('nombre')}» no dice de dónde salen sus cotas (prospecto del "
                          f"fabricante o literatura).")
    return {"aprueba": not avisos, "avisos": avisos,
            "unidades": [por_fdi[f] for f in orden if f in por_fdi], "puentes": puentes}
