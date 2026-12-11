# El protocolo

Cómo le habla la pantalla al Motor. Una línea JSON va, una línea JSON vuelve.

    → {"id": 7, "op": "catalogar", "args": {"carpeta": "~/casos/001/001_ios"}}
    ← {"id": 7, "ok": true,  "resultado": {…}}
    ← {"id": 7, "ok": false, "error": "FileNotFoundError: …", "traza": "…"}

`Motor/servidor.py` lo sirve. `Frontend/src/motor.ts` lo consume.

## Quién sostiene la tubería

| dónde | quién arranca el Motor | por dónde |
|---|---|---|
| producción | `Desktop/` (Tauri), como proceso hijo | stdin/stdout |
| desarrollo | `Frontend/vite/motor.ts`, plugin de Vite | stdin/stdout, expuesto en `/motor` |

**El protocolo es el mismo en los dos.** Lo único que cambia es quién tiene la tubería, y ese
quién vive en un solo archivo de cada lado. El día que exista `Desktop/`, el plugin de Vite
desaparece y no se toca ni el Motor ni ningún componente.

En desarrollo el navegador no puede hablarle a un proceso, así que hace falta un intermediario;
el que ya está abierto es Vite. **No se le pone `host: true`**: `/motor` abre archivos por ruta
absoluta y corre geometría, así que sacarlo de localhost sería regalar un lector de archivos
arbitrario a cualquiera en el mismo wifi.

## Es un proceso vivo, no un comando por llamada

Porque el estado pesa. Voxelizar una corona a 0,05 mm son millones de celdas y varios GB; si
cada cambio de parámetro arrancara un intérprete y releyera el STL, el diseño dejaría de ser
interactivo. Las mallas quedan cargadas entre llamadas y `capacidades` las lista, que es la
única forma de comprobar desde afuera que el estado sobrevive.

## Las cuatro formas en que un puente así se rompe

Ninguna da un error legible, y por eso las cuatro tienen su prueba en `Motor/pruebas/servidor.py`.

1. **Una librería imprime en stdout** y parte la línea al medio. trimesh y numpy lo hacen, y
   algunas desde C directamente sobre el descriptor 1, donde reasignar `sys.stdout` no llega.
   Se resuelve una vez: el descriptor 1 se duplica a uno privado —ése es el cable— y el 1 se
   apunta al 2. Todo lo que cualquier módulo imprima, hoy o dentro de un año, cae en stderr.
2. **Una excepción se lleva puesto el proceso** y con él el caso abierto. Vuelve por el cable
   con su traza y el proceso sigue en pie. Lo que sí lo mata es quedarse sin memoria, y eso no
   se ataja desde adentro: el que lo tiene que notar es quien lee la tubería, y el plugin
   rechaza todo lo pendiente con las últimas líneas de stderr.
3. **Se devuelve la grilla entera.** 9,5 M de vóxeles convertidos a lista de Python son cientos
   de MB antes de empezar a serializar. Hay un límite de 200.000 números por respuesta y se
   rechaza **antes** de convertir, nombrando el campo culpable. La geometría se escribe a disco
   —`.drc`— y por el cable va la ruta.
4. **Sale un `NaN`**, que no es JSON, y el `JSON.parse` explota sin decir qué campo fue. Los no
   finitos salen como `null`.

## Sin tiempo límite, a propósito

Voxelizar a 0,05 mm son minutos. Un tiempo límite cortaría el trabajo bueno y dejaría al
proceso calculando algo que ya nadie espera.

## Lo que devuelve es el diccionario del módulo

Tal cual. No se reformatea, no se traduce, no se resume. Los módulos ya devuelven `aprueba`,
`avisos` en castellano con la consecuencia clínica, los números medidos y la `fuente` de cada
uno: es la misma regla que separa las dos mitades del proyecto.

## Las operaciones

`capacidades` las lista, y la pantalla **pregunta** en vez de suponer. Sin eso, la lista de lo
que anda vive escrita en el front y se desactualiza sola: se puentea un paso, nadie se acuerda
de sacar el cartel, y la pantalla miente al revés.

| operación | qué hace |
|---|---|
| `capacidades` | qué sabe hacer este Motor hoy, qué mallas tiene cargadas y los materiales del pedido |
| `catalogar` | qué es cada archivo de una carpeta — `piezas_caso.catalogar`. Si la carpeta trae archivos de proyecto de otro CAD (`.dentalProject`, `.constructionInfo`, `.scanInfo`, `.matrix4`, `.implantPosition`), agrega `proyecto` (`caso_externo.leer`): por pieza tipo de trabajo, eje y margen (sólo si está medido sobre su escaneo), escaneos resueltos por nombre/hash/sufijo, piezas ya diseñadas e implantes (con `plataforma` y `eje` hacia coronal cuando la posición está en coordenadas del escaneo). Las escenas `.dentalCAD` de la carpeta van en `escenas` (lectura completa o dónde se cortó, si las arcadas están movidas, y las diferencias con el proyecto pieza por pieza, en texto). Los esqueléticos (`.partialInfo`) van en `parciales` [{archivo, marcos [{declarado, archivo, material, material_nombre, fabricacion, eje_insercion, fresa_mm, matriz, matriz_identidad}], reconstrucciones [{declarado, archivo, uso, piezas, fabricacion, por_pieza [{pieza, eje, margen (sólo si está sobre la reconstrucción), margen_sobre_reconstruccion_mm}]}]}]. Un escaneo parcial que el veto por área deja sin identificar se acepta si un margen del proyecto está medido sobre él |
| `abrir_malla` | carga un STL/PLY/OBJ, lo deja en memoria y escribe un `.drc` para ver. Si el escaneo trae color (por vértice, o una textura: la imagen que nombra el archivo, muestreada en cada vértice) el `.drc` lo lleva y `color` dice de dónde salió (`vértices` · `textura` · `null`); sólo para ver, ninguna medida lo usa. Una textura que no está en la carpeta va en `avisos`. El color sigue a la malla al sanearla, editarla o moverla (`asentar_mordida`) |
| `sanear_malla` | revisa la malla cargada, la repara en pasos explícitos con reporte y la reemplaza — `sanear_escaneo` |
| `margen` | la línea de terminación como geodésica — `linea_margen` |
| `fijar_margen` | valida y guarda el margen trazado en el navegador con el código de Apex — `linea_margen`. `origen: "proyecto"` cuando la curva es el margen importado (cambia la procedencia, no la validación) |
| `corona` | la pieza de biblioteca colocada y adaptada — `colocar_corona` · `adaptar_corona`. Con `sobre_implante` (el margen es el del ti-base) el ancho no sale del margen: MD de los dos contactos marcados (`contacto_mesial`/`contacto_distal`; sobre implante no se buscan solos, la encía de la emergencia pasa por vecino) o la biblioteca a su tamaño, y VL igual al MD; lo avisa |
| `oclusion` | la corona a la distancia pedida del antagonista y los vecinos, sin perder la forma; medida. VARIAS PIEZAS: una corona nueva ya ajustada en la misma arcada (el Motor la guarda por pieza) o mandada en `vecinas_nuevas` [{fdi, posiciones, indices}] reemplaza al vecino del escaneo de ese lado y queda fija; devuelve `vecinas_nuevas` [{fdi, lado}] — `contactos` Con `dinamico` {en, montaje, condilos, recorridos, paso_mm} ajusta también contra el antagonista en cada paso de `articulador.recorrer` y devuelve `dinamico` {poses, interferencia_antes_mm, interferencia_despues_mm (el articulador otra vez con la corona ajustada), montaje, condilos}. Con coronas nuevas en la arcada de enfrente (las que el Motor guardó para la malla antagonista, o `antagonistas_nuevas` [{fdi, posiciones, indices}]; `[]` = sólo el escaneo) el antagonista es la unión, ellas quedan fijas y devuelve `enfrentadas` [{fdi, penetracion_max_mm, cerca}] (contraprueba aparte del ajuste); `enfrentadas_modo` «esta» (por defecto) | «mitad» | «la otra» dice quién se recorta, y cada entrada trae `modo`, `antes_mm` y `deja_mm` (lo que se acepta que quede); no aprueba si se mete más que `deja_mm` + 0,02. `sin_vecino` [«mesial»|«distal»]: el lado del póntico en un pilar de puente; ese lado no se ajusta y lo avisa (otro valor se niega). |
| `medir_solido` | (`eje_insercion`: el eje de la cáscara, para el CAM de «Enviar») mide la cáscara de Apex (o la carilla, con `tipo: "carilla"`: el muñón es la ventana vista por el eje vestibular). En la corona el muñón medido es el CORTADO por el margen (`munon`; `munon_por` dice si salió o si quedó la proyección del margen): cemento real, penetración (y si el muñón penetra, `penetra_donde`: hasta 50 puntos en coordenadas del escaneo con su `alto_sobre_margen_mm`, el `alto_munon_mm` y cuánto penetra cada uno), cierre al margen, espesor (por zona con `espesor_incremento_oclusal_mm`: el tercio oclusal o incisal pide el mínimo más el incremento; `espesor.oclusal` / `espesor.axial`), lugar del muñón al antagonista contra cemento + espesor de la zona (`lugar_corona`: «falta reducción en la preparación», no frena por sí mismo; `punto` = el más justo), antagonista (si se mete, `antagonista.donde`: el punto más hundido, su alto sobre el margen y su radio contra el del margen), rendijas (`rendijas`, y `rendijas_en_margen` las que caen en la rampa: borde en filo). Guarda la malla y su veredicto para «Enviar» Con `canal` (`origen`, `eje`, `diametro_mm`, `fuente` obligatoria) mide además el canal del tornillo de una corona sobre implante (`canal_tornillo`): si atraviesa, el radio que quedó, la pared contra la cara externa axial (contra el espesor mínimo) y por dónde sale; la pared del canal no entra en el espesor contra el intradós En la carilla, `espesor_incremento_oclusal_mm` se aplica al tercio incisal cortado por `eje_largo` (o por la dirección oclusal de la arcada si no viene); `espesor.eje_largo` {eje, origen} dice cuál se usó; sin ninguno de los dos se niega. Opcional `franja_margen` {minimo_mm, transicion_mm, fuente}: se mide también desde la rampa (sin ella, desde rampa + 0,5 mm) contra un mínimo que en la curva vale `minimo_mm` y sube en línea recta hasta el general a `transicion_mm`; sale en `espesor.franja_margen` {puntos, min_mm, bajo_minimo} con su aviso. Con la franja también `lugar_corona.franja` {min_mm, pide_mm, a_mm_del_margen, puntos_cortos}: el lugar hasta el antagonista de la curva a rampa + 0,5 mm. Sin fuente se niega |
| `plan_unidades` · `medir_puente` · `oclusion_pontico` · `encia_pontico` | el puente: plan, medida del fusionado (`pilares_fdi`: qué unidades son pilares, para «Enviar»), póntico contra antagonista y encía — `unidades` · `puente` · en `plan_unidades`, `material.puente` (opcional, con `fuente`): `max_unidades`, `max_ponticos_seguidos`, `voladizo_ponticos`, `pilar_terminal_hasta`; lo que no viene no se controla y `puente: null` = el fabricante no indica puentes · en `medir_puente`, `espesor_minimo_mm` (+ `rampa_mm`, `oclusal`, `espesor_incremento_oclusal_mm`): espesor sobre el fusionado, de la cara externa al intradós de cualquier pilar (`espesor`; con puntos bajo el mínimo, `espesor.bajo_donde`: los 20 más finos con su espesor, su distancia al margen y su pilar); con `agrandar_conectores` (+ `externos` del puente) agranda el conector angosto sin mover el intradós, mide sobre el agrandado (con `oclusal`, hacia gingival; con `encia`, lo agregado medido contra esa malla) y devuelve `agrandados` [{par, antes_mm2, despues_mm2, factor, perfil, movido_max_mm, llega, plegadas_nuevas, encia {antes_mm, despues_mm}}] y `posiciones` |
| `editar_malla` | edita a mano una malla cargada (`editar_malla`). `accion`: `contar` (sólo mira: caras marcadas y una muestra de puntos para pintarlas), `borrar`, `recortar` (quedarse con lo marcado), `separar` (lo marcado a otra malla, `nombre_parte`), `puente` (`puntos`: el primero y el último a ≤ 1 mm del MISMO borde; cierra el tramo más corto entre ellos y el borde nuevo es la cuerda o, si hay puntos en el medio, esa curva —se suman a la malla—; el resto queda abierto; devuelve `editado.puente` {tramo_vertices, curva_puntos, tramo_mm, cuerda_mm, area_parche_mm2, enganche_mm, lazos_antes, lazos_despues}), `alisar` (`iteraciones` 1–100: Taubin sólo en los vértices de adentro de lo marcado; el contorno de la selección y el borde del escaneo quietos; devuelve `editado.alisado` {vertices_movidos, movimiento_max_mm, movimiento_medio_mm}), `cerrar_agujeros` (lo marcado, o sin selección todos hasta `max_diametro_mm`; el borde del escaneo nunca), `quitar_pedazos` (`max_caras`: los sueltos más chicos; el mayor nunca), `deshacer` (10 pasos). Selección: `poligono` en pantalla normalizada + `matriz` (proyección × vista × mundo, `Matrix4.elements`) + `solo_visible` (lo que mira a la cámara y no está tapado), o `punto` (el pedazo suelto entero). Responde como `abrir_malla` (con la vista versionada, `nombre.vN.drc`) más `editado`, `deshacer`, `caras_antes/despues`. Editar borra el margen y el saneado de esa malla, y `guardar_caso` se niega sobre una malla editada |
| `eje_comun_munones` | un candidato a eje común del puente desde los MUÑONES: `pilares` [{`malla`, `margen`, `fdi`}] (≥ 2) y `eje` (desde dónde buscar). Corta cada muñón (`munon`) y busca en un cono de 20° el eje que menos área retentiva deja sumando todos (`preparacion_virtual.eje_de_menor_retencion` sin tolerancia). Devuelve `eje`, `giro_grados` desde el de partida, `retentiva_mm2` y `retentiva_eje0_mm2`. No decide: lo juzga `retencion_pilar` — `munon.eje_comun` |
| `retencion_pilar` | un pilar contra el eje del puente: corta la arcada (`malla`) por su `margen` (lazo cerrado de vértices) y mide la conicidad de cada pared contra `eje` en puntos del margen repartidos por largo (cada vértice es del punto del margen más cercano en planta; el radio se mide hacia afuera de la curva), como un paralelizador (`fdi` opcional, para el aviso). `aprueba` si ninguna pared retiene; `medido: false` y el motivo si el margen no cierra el muñón; `conicidad` (mín, mediana, sectores, retentivos, alto medido, `por_sector` y su `rumbos`) y la `referencia` de 5° por pared (Goodacre 2001) — `munon` Con `malla_munon` devuelve además el muñón solo (`posiciones`, `indices`, reindexado): «Sólido» pinta sus retenciones contra el eje de la corona en cada toque del eje (inspección «Muñón») |
| `contacto_pilares` | dos pilares contiguos de un puente: lleva la corona (`posiciones`, `indices`, `externos`, `margen`, `eje`) a `vecino_mm` de la del `vecino`, sin mover su intradós (`ajustar` con `fijos` y sin bloquear); `fuente` obligatoria. Devuelve `posiciones` nuevas (misma topología: `Solido.con_posiciones`), solape antes/después, `aprueba` y avisos — `ajustar_contactos` · `antagonista` + `antagonista_mm`: correr la pared no la mete en la arcada de enfrente |
| `unir_pilares` | dos pilares contiguos que el contacto no separa (`a`, `b`: `posiciones`, `indices`, `externos`; `a` puede ser un grupo ya unido; `fresa_mm` opcional: con ella se descartan las migas sueltas más chicas que la esfera de ese diámetro, informadas en `migas`): unión booleana menos los dos huecos de muñón. Devuelve la malla unida con su `externos`, `estanca`, `solape_mm3`, `recortado_mm3`, `pedazos` (sólidos sueltos; más de uno se niega), `separados` (vértices de pellizco corridos para que la fusión no los suelde), el intradós movido por pilar (se niega por encima de 5 µm), el `conector` (centro del solape y eje entre centros de masa) y avisos; se niega si no se solapan, si una malla no es un sólido cerrado o si los dos huecos se tocan — `puente.unir_pilares` |
| `modelo` | el modelo imprimible de la arcada, con la base declarada; `tapar_grandes` (opcional, nunca por defecto) tapa por orejas los agujeros de más de 200 aristas y los devuelve en `agujeros_grandes`; `encerado` (opcional) une las piezas del encerado de esa arcada (`info.agregados_mm3` por pieza, `info.altura_final_mm`) y escribe `modelo_encerado_<malla>.stl` sin reemplazar el modelo del caso (el troquel y el articulador siguen sobre la boca) — `modelo_imprimible` · `reparar_malla` Sin corona colocada, `antagonista` (malla cargada) confirma «arriba» por el lado donde está la otra arcada, y se niega si contradice al aro |
| `troquel` | parte el último `modelo` de esa malla por el contorno de clics: troquel y alojamiento, con pines si se deja base; holgura y pin con `fuente`. También `holgura_vertical_mm` (bajo el piso, sólo con base), `repisa` {ancho_mm, bajo_cuello_mm} (devuelve `info.repisa` con `hombro_mm2` y `asiento_mm` = ancho − holgura; si no deja asiento se niega) y en el pin `ranuras` {cantidad, profundidad_mm ≤ 40 % del radio del pin chico, alto_mm} (`pines.ranuras.volumen_mm3`). Varios troqueles en el mismo modelo con `contornos` (uno por pilar) y `fdis` (de qué pieza es cada uno; sin eso se niega): se cortan de a uno sobre el alojamiento que deja el anterior; si dos contornos se pisan se niega, y si entre dos no queda pared después de las holguras lo dice; devuelve `troqueles` (info por pieza), `separaciones` y `vista_troqueles` (todos juntos, sólo para ver); los archivos van `troquel_<fdi>_<malla>` y en el caso `troquel_<arcada>_<fdi>.stl`. Con la misma fuente: `conicidad_grados` (0–10, por lado) y `conicidad_alto_mm` (el eje se angosta desde el cuello —lo más bajo de la superficie sobre el contorno— y después sigue recto; si se come el troquel antes del fondo, se niega), `holgura_dinamica` {`mm`, `desde_mm`, `hasta_mm`} (más hueco con la profundidad bajo el cuello) y `zanja` {`ancho_mm`, `profundidad_mm`}: la franja por fuera del margen marcado en «Margen», desde esa profundidad hacia arriba; a medio vóxel del margen no se toca. `info` suma `cuello_mm`, `conicidad_grados` y `zanja` (con el volumen sacado) — `troquel` · `pines` `friccion` {barras (2–12), ancho_mm, holgura_mm (menor que la holgura; 0 = toca), desde_mm, hasta_mm bajo el cuello}: franjas del alojamiento; `info.friccion` {barras_con_material, volumen_mm3, distancia_min_al_troquel_mm, perimetro_mm}. |
| `asentar_mordida` | la mordida entre dos arcadas (`mordida.asentar`). `malla` queda quieta y `antagonista` se mueve; `eje` opcional (si no, la propuesta de `ferula.eje_de_la_arcada`), `modo` `bajar` (sólo por el eje, hasta la holgura `objetivo_mm`) o `apoyar` (baja y gira sobre los contactos hasta que el centro de carga cae dentro de lo que toca; tope de giro 5°, si no alcanza lo dice). Devuelve la matriz 4×4, lo medido antes y después (holgura mínima por el eje en los dos sentidos, puntos en contacto a ≤ 0,04 mm, por lado si la arcada es completa) y cuánto subió y giró. Con `aplicar` el antagonista queda movido en el estado, se escribe su vista nueva (`archivo`) y `guardar_caso` guarda la pose (`abrir_caso` la rehace) |
| `ferula_propuesta` · `ferula` | la férula. `ferula_propuesta` (`malla`, `antagonista` o `eje`, `profundidad_mm`) PROPONE el eje (normal del plano de la arcada hacia el antagonista; se niega si la malla no es una arcada completa) y el borde (la franja de los dientes hasta `profundidad_mm` bajo las cúspides, con las troneras cerradas). `ferula` (`malla`, `eje`, `borde`, `cotas` con `fuente` obligatoria y opcionales `angulo_bloqueo_grados`, `suavizado_base_mm` y `suavizado_superior_mm` (radios del cierre morfológico; 0 = sin alisar), `fresa_mm` (diámetro de la fresa del intradós: donde una bola de ese radio no llega adentro del hueco se alivia con las bolas que tocan esos puntos desde adentro; 0 = impresa; devuelve `fresa` {`alivio_mm3`, `alivio_max_mm`, `puntos_que_no_alcanzaba`}), `antagonista` opcional, `aplanar` opcional: `{puntos: [p1, p2], hacia?}` —sin `hacia` sale de «adelante» de la arcada—, `paso_mm`) diseña: bloqueo (con conicidad), separador, espesor oclusal y periférico, borde, impronta; devuelve lo MEDIDO sobre la malla (separador real contra el escaneo, espesor de la cara externa a la base, retención que entra, apertura del antagonista) y escribe `ferula_<malla>.stl` y `.drc` — `ferula` `rampa` {puntos: [donde apoya el canino, hacia dónde va], angulo_grados, ancho_mm, fuente}: la cara sube tan(ángulo) por mm, sin pasar la huella estática del antagonista; devuelve `rampa` {largo_mm, sube_max_mm, agrega_mm3, topa_con_el_antagonista}. Con `articulador` {en: «mandibula»|«maxilar», montaje{lado_bonwill_mm, angulo_balkwill_grados, fuente}, condilos{izquierdo, derecho, fuente}, recorrido_mm} y el antagonista, devuelve `desoclusion` {lateral_izquierda, lateral_derecha: {resto_separado_desde_mm, separacion_al_final_mm, contactos_fuera_de_rampa_al_final}, fuentes}; si no se puede montar, un aviso (la férula sale igual). Con `cierre` {en, montaje{lado_bonwill_mm, angulo_balkwill_grados, fuente}, apertura_incisal_mm?} el antagonista gira sobre los cóndilos: `antagonista.modo` = «arco» y `antagonista.arco` {giro_grados, apertura_incisal_mm, apertura_pedida_mm, hueco_min_mm, no_llega_mm}. Después de marching cubes, la base que quedó más cerca del escaneo que el separador se lleva hasta él (`separador.min_antes_de_empujar_mm`, `empujados`; lo de adentro del diente no se toca) y los agujeros del escaneo debajo de la férula se avisan (`separador.agujeros_debajo`) |
| `rampa_propuesta` | por dónde va la rampa canina sobre la última férula de `malla`: `antagonista`, `en`, `punto` (donde apoya el canino), `articulador` {montaje, condilos}, `movimiento` (lateralidad), `recorrido_mm`, `angulo_grados`, `sobra_mm`, `fuente` → `puntos` (para `ferula.rampa`), `camino`, `largo_camino_mm`, `largo_mm`. Con `ancho_mm` (y `fuente_rampa`) la COMPRUEBA: vuelve a diseñar la férula con esa rampa (con el mismo pedido de la última `ferula`), mueve el articulador y devuelve `comprobacion` {declarada {sobra_mm, separa, contactos_fuera_de_rampa_al_final, resto_separado_desde_mm}, sobra_que_separa_mm (la menor que separa, por bisección hasta 6 mm, o null), probadas}; si la declarada no alcanza (los vecinos del canino también montan la rampa), un aviso con la que sí |
| `barra` | la barra sobre implantes (`barra.disenar`). `malla` (la encía escaneada), `implantes` en orden de la arcada: [{`punto` = centro de la plataforma, `eje` opcional: sin él lo mide el Motor como la normal media de la superficie a 1,5 mm del punto}], `cotas` {`alto_mm`, `ancho_mm`, `radio_esquina_mm`, `separacion_encia_mm`, `area_conector_mm2`, `diametro_pilar_mm`, `fuente` OBLIGATORIA}, `paso_mm` (0,15). Pilares por el eje común, segmento por una Catmull-Rom centrípeta con la base a la separación pedida de lo más alto de la encía bajo su huella. Devuelve `aprueba`, `avisos`, lo MEDIDO sobre la malla (`seccion` {area_min, mediana, cortes perpendiculares a la curva}, `separacion` {min real al escaneo}, `divergencia_grados`, `largo_mm`, `volumen_mm3`), `validacion`, y escribe `barra_<malla>.stl` + `.drc` En `cotas`, `perfil` (rectangular, redondo, ovalado, hader, puntos), `alma_mm` (sólo Hader) y `puntos` (sólo «puntos»: la sección exacta del catálogo, [[lateral, vertical], …] en mm, en orden y sin cruzarse; ancho y alto tienen que coincidir con su caja ±0,05); devuelve `area_analitica_mm2`. Con `secundaria` {holgura_mm, espesor_mm, fuente} devuelve `secundaria` {aprueba, holgura{min_mm, arriba_mediana_mm}, espesor{arriba_mediana_mm}, puntos_con_barra_encima, archivo, stl}. Con `encerado` {malla (cargada), espacio_mm, fuente, `forma` «plano» (sin decir) o «anatomica»}: la superficie de arriba del encerado se proyecta sobre las columnas de la grilla; «plano» recorta el techo de cada tramo a lo más BAJO del encerado en el ancho menos el espacio, «anatomica» sigue la superficie celda por celda (también en los pilares); devuelve `encerado` {forma, espacio_pedido_mm, espacio_min_mm, cubierto_mm, reducido_mm, alto_min_mm, fuente} y no aprueba si el espacio medido queda corto. |
| `scanbody` | el implante desde el scanbody (`scanbody.alinear`): `malla` (el escaneo con el scanbody puesto) y `scanbody` (su STL, cargado con `abrir_malla`; el CAD no trae ninguno: los fabricantes no dejan redistribuirlos, lo baja el laboratorio), `punto` (clic en la punta; en el costado se rechaza), `plataforma` {punto, eje hacia la prótesis, `fuente`} en el marco del STL, `tolerancia_mm` (0,01–0,5) + `fuente_tolerancia`, `recorte_mm` (lo de abajo que tapa la encía). 12 arranques de giro + ICP punto a plano; devuelve `plataforma` y `eje` en el escaneo (lo que `barra` toma por implante), `matriz`, `giro_determinado` (falso si otro giro coincide casi igual: scanbody de revolución), `coincidencia` {rms, p95, max contra la superficie sobre 6.000 puntos, tolerancia, fuente} y `aprueba` (p95 ≤ tolerancia: sin coincidencia no hay implante) |
| `articulador` | la mandíbula en protrusión y lateralidad (`articulador.recorrer`) entre `malla` y `antagonista`; `malla_es` «maxilar»/«mandibula» o `fdi`. `montaje` {`lado_bonwill_mm`, `angulo_balkwill_grados`, `fuente`, `mesa`? {`inclinacion_grados`, `lateral_izquierda_grados`, `lateral_derecha_grados`, `fuente`, `guia` «la que mas abre» (sin decir) o «mesa»}: con «la que mas abre» el frente no baja menos que la mesa y gana el giro mayor (dientes o mesa); con «mesa» manda la mesa sola y cada paso trae `dientes_metidos_mm` (aviso si pasan la tolerancia); vale en todo lo que monta el articulador}, `condilos` {`izquierdo`, `derecho`: `guia_grados` (respecto del plano oclusal), `bennett_grados`, `desplazamiento_inmediato_mm`; `fuente`}: sin fuente no corre. `recorridos` {`protrusion`, `lateral_izquierda`, `lateral_derecha`, `retrusion` (0 a 3 mm, los dos cóndilos atrás en horizontal, sin Bennett): mm del cóndilo}, `paso_mm` (0,25). En cada paso la mandíbula cierra sobre el eje de los cóndilos hasta tocar con la holgura de la mordida escaneada; `restauracion.posiciones` (la pieza, sobre `malla`) no guía: se mide. Devuelve por movimiento los `pasos` (giro, apertura incisal, contactos por lado), las `matrices` 4×4 de la mandíbula, la `interferencia_mm` y dónde; `restauracion.holgura_dinamica_min` por vértice; `movil` (qué malla es la mandíbula); `tolerancia_contacto_mm` |
| `encerado` | el encerado diagnóstico (`encerado`, sobre `malla`). `accion`: «colocar» (`fdi`, `punto` en la cara incisal u oclusal; la normal de esa cara da el signo de la oclusal y una cara axial se rechaza; con `simetria` pone el contralateral por el espejo REGISTRADO de la arcada, que necesita la arcada completa; avisa si la pieza quedó entera adentro del escaneo), «esculpir» (`fdi`, `punto`, `modo` agregar/quitar/alisar, `radio_mm`, `fuerza_mm` —en alisar, fracción 0–1—; mueve sólo la cara del lado del toque; con `simetria` el mismo toque reflejado en el contralateral; avisa si el toque no alcanzó a la pieza), «mover» (`fdi`, `traslado_mm` [vestibular, mesial, oclusal], `giro_grados` alrededor de su eje, `escala` 0,5–2; con `simetria` el contralateral con el movimiento reflejado S·A·S⁻¹, con `cadena` todas alrededor del centro del grupo), «quitar» (`fdi`), «linea_media» (`punto`: el espejo pasa por ahí y las piezas espejadas se rehacen), «guardar» (`ruta` opcional; por defecto `encerado_dentalcore.json` al lado de la arcada: arcada con sha256 y cada pieza como afín desde su diente de biblioteca), «abrir» (`ruta`; se niega si la arcada cargada no es la del documento) y «medir» (`antagonista` opcional: por pieza estanca, `agrega_max_mm` sobre el escaneo y `penetra_antagonista_mm`; y `contactos`: por cada par de piezas vecinas `se_pisan_mm` o `tronera_mm`; escribe un STL por pieza y uno con todas). Devuelve `piezas` (fdi, origen, centro, marco) y un `.drc` con todas, con nombre nuevo en cada cambio |
| `enviar` | **el portón**: escribe el caso (restauración o puente, arcadas como llegaron, modelo y troquel si aprobaron, `caso.json`, `pedido.txt`) con la malla que midió `medir_solido` —o `medir_puente` con `puente`— y sólo si la aprobó; lee de vuelta el STL y mide el presupuesto. `caso.json` (`dentalcore-caso/3`) lleva id, fecha y el sha256 de cada archivo; por pieza, `cam` (`exportar_caso.datos_cam`: eje de inserción, `matriz_al_marco_cam` con el eje en +Z y la caja en el origen, `caja_mm` y `alto_mm`), los `parametros` con que se midió (espaciador, rampa, espesor, fuente) y su huella. El eje es el que se mandó a `medir_solido` como `eje_insercion` (en la carilla, `oclusal`) o el `oclusal` de `medir_puente`; sin él la pieza sale sin `cam` y se avisa — `exportar_caso` |
| `anidar` | las piezas de los casos exportados en el disco de fresado (`anidado.anidar`). `carpetas` (las que escribió `enviar`), `disco` {diametro_mm, alto_mm, fuente} y `separacion_mm`; opcional `giros` (12). Cada pieza va por su `matriz_al_marco_cam`. Devuelve `puestas` [{nombre, giro_grados, centro_mm, alto_mm, matriz_al_disco, matriz_escaneo_al_disco}], `no_entran` [{nombre, motivo}], `medido` {separacion_min_mm, al_borde_min_mm} y escribe `disco_anidado.drc`/`.stl` (para ver, con el aro del disco) y `anidado.json`. Con `conectores` {cantidad (1–8), diametro_mm (0,5–5), largo_mm (0,2–10), fuente}: devuelve `conectores` {piezas[{nombre, altura_mm, conectores[{desde, hasta, libre_a_otra_pieza_mm, al_borde_mm}]}], medido{libre_min_mm, al_borde_min_mm}} y los suma al disco escrito. |
| `guardar_caso` | escribe el documento del caso: mallas con hash y, por pieza, marco y margen — `caso`. Una malla editada a mano (`editar_malla`) no se rehace: se escribe como quedó al lado del documento (`<nombre>_editada_<hash8>.stl`) y su entrada lleva `editada` {de: {archivo, sha256}, ediciones: [lo que devolvió cada edición], incluye: saneado/mordida ya aplicados} |
| `abrir_caso` | lo lee, verifica el hash de cada malla y, si están todas, las carga con sus márgenes — `caso`. La editada se abre con su nombre de siempre y sin volver a sanear ni a apoyar (ya viene adentro) |

### `abrir_malla` suelda los vértices

Un STL **no tiene conectividad**: guarda triángulos sueltos, cada uno con sus tres vértices
propios. `001_UpperJawScan.stl` trae 631.512 vértices para 210.504 caras, o sea tres por cara y
ningún vecino compartido. Sobre eso, cualquier algoritmo que camine por la superficie —la
geodésica del margen, la primera— falla con *«vertices lie on disconnected components»*, porque
para el grafo de la malla **cada triángulo es una isla**.

Soldar no mueve nada —se verifica que el desplazamiento máximo sea 0— pero cambia la cuenta de
vértices, así que van las dos. Quedan 106.678, un 17 %.

También se cuentan los **pedazos sueltos**: esa arcada tiene 13, uno con el 99,95 % de las caras
y doce migas de 7 a 24 caras, ruido del escáner. Importa porque **entre dos pedazos no hay
geodésica**.

### La copia que se ve

`abrir_malla` informa **cuánto movió la compresión** (`vista_error_max_mm`). La copia que se ve
en pantalla no es la malla de trabajo, y llamarla «la malla» sin decir a qué distancia está es
exactamente el error que `exportar_draco` existe para no cometer. Medido sobre las arcadas de
figshare: 210.504 triángulos, 12 bits, **11 µm**, y el `.drc` pesa 162 kB contra 10,5 MB del STL.

### El estado guarda la curva, no sólo las mallas

`margen` deja la curva en el estado y `corona` la lee de ahí. Recalcularla serían otros dos
segundos, y mandarla al navegador para que la devuelva sería pasear 429 puntos por el cable
para nada — además de abrir la puerta a que vuelva una curva editada por fuera.

### `margen` no engancha a ciegas

Devuelve la curva, pero también **cuánto se movió cada clic al engancharlo** y **cuánto se
despega de la malla**: las dos son la diferencia entre una línea que sirve y una que a ojo se ve
igual. Si un clic se movió 0,8 mm, el profesional marcó una cosa y la curva pasa por otra.

Cuando un clic queda a más de 1 mm de todo vértice, el módulo se niega — y la respuesta trae
**cuál** fue, para que la pantalla lo pinte. Decir «el clic 3» obliga a contar bolitas. No es un
caso raro: un escaneo recortado tiene triángulos alargadísimos en el borde y un clic que roza el
contorno cae en el medio de uno; pasó en la primera prueba a mano, con 3,16 mm.

En ese caso no vuelve media curva: no vuelve ninguna. Media curva dibujada se lee como una curva.

### `corona` arma un marco local, y ésa es su decisión

`adaptar_corona` mide «el radio de la pared» alrededor de **+Z**, porque la biblioteca está
orientada así. El paciente no: su dirección oclusal es cualquiera. Pasarle la malla del paciente
tal cual **no falla** — devuelve una corona deformada de otra manera, que es lo peligroso.

Así que se arma un marco en el margen —origen en su centroide, +Z oclusal— se trabaja ahí y se
vuelve con la misma matriz. La contraprueba está en la suite: sin el marco local el ajuste
cervical pasa de **986 a 2.388 µm** sobre el mismo caso.

Las dos direcciones que el margen NO puede dar:

- **La oclusal.** El plano de una curva cerrada tiene dos normales y la equivocada pone la
  corona al revés —oclusal hacia la raíz—, que se ve como un diente normal del lado que no es.
  Sale del muñón, que está siempre del lado oclusal de su margen; el antagonista queda de control
  cruzado (sólo con el antagonista salían invertidos 29 de 31 centrales del banco).
- **El giro alrededor del eje.** Una curva casi circular no distingue vestibular de lingual. Lo
  declara una persona. **Un valor por defecto sería declararlo por ella**: si el argumento no viene,
  la corona se coloca con el que propone el contorno de la arcada (`giro_propuesto_grados`, el
  vestibular de `caso.vestibular_desde_arcada`; con un cuadrante no hay y se usa 0), se avisa, y el
  paso no aprueba hasta que alguien lo confirme. Con 0 fijo un central superior quedaba girado 90° y
  el vestibular de los posteriores del banco apuntaba hacia adentro del arco (012_21, 08/12).

**El alto de un anterior superior no sale del antagonista** (con resalte el inferior queda detrás
del borde, no encima). El de un central sale del borde del otro central; el de un lateral o canino,
del contralateral espejado: `corona` refleja la arcada y la registra sobre sí misma
(`caso.espejo_de_arcada`, con el muñón cortado por el margen fuera del registro) y le pasa el
reflejo a la colocación. `procedencia.fuentes.og` dice de dónde salió y `borde_homologo_mm` /
`borde_espejado_mm` cuánto. Los avisos de la colocación (de dónde salió el alto, un contacto que
falta, una escala fuera de lo medido) van en `avisos` con los de `corona`: hasta el 09/12 quedaban
sólo dentro de `procedencia` y el panel no los mostraba.

**Los contactos los puede marcar el técnico** (botones M y D del paso «Corona»): `contacto_mesial` /
`contacto_distal`, un punto en coordenadas del escaneo sobre el vecino, reemplazan al deducido de ese
lado. La respuesta trae `contactos: {mesial, distal}` con `punto` (coordenadas del escaneo) y `origen`
(`vecino` deducido, `clic` o `null`). Un clic que no cae de su lado, por fuera del contorno del margen
(M sobre el distal, o sobre el muñón), no se usa y lo dice. Es la salida cuando el escáner soldó los
dientes en el contacto y el deducido no aparece: ahí la negativa por ancho MD lo indica.

Y las negativas de `colocar`/`adaptar` vuelven como `aprueba: False` con el texto del módulo, no
como excepción: «habría que escalarla ×0,49; fuera de 0,5–2,0 no es un ajuste, es otra pieza»
dice qué revisar y tiene que llegar al panel.

> 🔴 **El ajuste cervical no está validado contra un caso real.** Los 21 casos de figshare son
> arcadas sanas: **no hay ni un diente tallado**. Trazando un anillo sobre un molar intacto, la
> adaptación baja el error de 2.222 a 986 µm de máximo —118 µm de media, 275 de p95— y el portón
> lo rechaza, con razón. El único número bueno, **100 µm contra 802**, sale del banco sintético
> de `flujo_completo`, donde el margen es casi circular. Hasta que haya un escaneo de preparación
> real, lo que se sabe es que la adaptación mejora mucho y que no se sabe cuánto.

### El documento de caso y el marco de cada pieza

`guardar_caso` recibe `piezas: [{fdi, malla, antagonista?, vestibular?, parametros?}]` y arma el marco de cada una
sobre lo que está en memoria (`caso.marco_pieza`): matriz 4×4 mundo → pieza, origen en el centroide del margen, **Z
oclusal** (del muñón, con el antagonista como control), **X vestibular** (la normal del contorno de la arcada frente a
la pieza) e **Y = Z × X**. La matriz es siempre una rotación: con X vestibular y Z oclusal, Y apunta a mesial en los
cuadrantes 2 y 4 y a distal en 1 y 3 (`mesial_en_y` = +1 / −1, y el vector `mesial` va escrito). Que mesial apunte a
la línea media (eje de simetría del contorno, que erra hasta 6,2 mm en el banco) se comprueba: si no, el escaneo está
espejado o la pieza no es la que se dijo, y el marco no aprueba. A menos de 8 mm de esa línea —los centrales— no se
puede juzgar: queda «no concluyente», con aviso. En los 99 casos del banco: 99 aprueban, 68 confirmados, 31 centrales
no concluyentes.
Con un escaneo de cuadrante no hay contorno de arcada: el vestibular se declara (`vestibular`) y queda anotado.

El documento (`caso_dentalcore.json` por defecto, en la carpeta de la primera malla) va **al lado de sus mallas**:
las nombra por ruta relativa y sha256 —tomado al cargarlas—, así la carpeta del paciente no queda escrita adentro.
Los números se escriben con `repr`: ida y vuelta bit a bit, y un no-finito se rechaza en vez de volverse `null`.
Cada parámetro lleva `fuente` o el caso no se guarda; cada campo, el módulo y el sha256 de su código.

`abrir_caso` con una malla cambiada o ausente **no carga nada** y dice cuál: el margen y el marco describen la malla
que había. Reabierto en un proceso nuevo, recalcular el marco da la misma matriz bit a bit, y mover el escaneo al azar
da el mismo marco a 1e-13° y 1e-10 µm (`Motor/pruebas/caso.py`, analítico y banco real).

### `sanear_malla`: lo que arregla, lo arregla y avisa

Sanea desde el **archivo crudo** (el que se hasheó al cargarlo), no desde la malla en memoria: `abrir_malla` ya soldó
y trimesh quita los no-finitos en silencio, y el reporte tiene que contar lo que vino. El resultado es el diccionario
de `sanear_escaneo.sanear` tal cual —`antes`, `pasos` (caras y vértices antes y después de cada uno), `despues`,
`hallazgos` con su nivel A/B/C/D, `umbrales` con `fuente`, `desplazamiento_max_mm`—, sin la geometría: la malla
saneada queda en memoria y su `.drc` nuevo se escribe a disco. Si ya hay margen sobre esa malla, su zona queda
protegida (`margen.desplazamiento_max_mm`, que tiene que dar 0). Con `antagonista` agrega `entre_arcadas`: cuánto se
meten una en la otra y si sus oclusales se miran. Un umbral cambiado sin `fuente` es una negativa, no una excepción.

`aprueba` es «ni A ni B»; `requiere_confirmacion`, «hay algún C». La pantalla los muestra; no los decide.

El caso lo guarda: `guardar_caso` escribe en la entrada de la malla el `saneado` (procedencia, umbrales, pasos,
hallazgos y la huella sha256 del resultado). `abrir_caso` vuelve a sanear con lo mismo, compara la huella —si no da
igual, avisa: el margen y el marco se trazaron sobre la otra— y **vuelve a advertir** los A/B/C. Reabierto así, el
marco da idéntico bit a bit (`Motor/pruebas/servidor.py`, banco 001_16).

## Pendiente

- **El margen tarda ~2 s** por recálculo sobre una arcada de 210.504 caras, y se recalcula
  entero en cada anclaje. Del total, la geodésica son 0,25 s: lo caro es el suavizado (1,1 s) y
  la verificación de separación (0,55 s). Recalcular entero es a propósito —evita arrastrar
  tramos viejos cuando se mueve un anclaje del medio— pero con quince anclajes va a molestar.
- **Progreso.** Hoy es petición y respuesta: una operación de minutos deja la pantalla sin nada
  que mostrar más que «calculando». Cuando haya una operación larga de verdad puenteada, hará
  falta que el Motor emita líneas de avance con el mismo `id`.
- **Los tipos del cliente están escritos a mano** en `Frontend/src/motor.ts`, espejando el
  servidor. Es duplicación asumida: generarlos pediría un esquema y un paso de build para tres
  operaciones. Cuando sean diez y una se desincronice de verdad, ahí se genera.
