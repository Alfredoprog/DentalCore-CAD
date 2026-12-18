# Diseño

Ruta: `/#cad` (provisoria — ver *Pendientes*)

La pantalla donde se diseña una corona o una carilla: se abre a pantalla completa sobre la
pieza, se recorren siete pasos y al final sale el STL. O no sale, si algo no aprueba.

## Subpantallas

Siete pasos, en orden. Cada uno lo sostiene un módulo del Motor y **ninguno es una promesa**:
todos existen y están medidos.

| paso | módulo | deja avanzar cuando |
|---|---|---|
| **Caso** | `piezas_caso` | no queda ningún archivo sin identificar ni ambiguo |
| **Margen** | `linea_margen` | hay curva cerrada sobre la malla |
| **Corona** | `colocar_corona` · `adaptar_corona` | la cara oclusal no se tocó |
| **Oclusión** | `contactos` · `cortar_antagonista` | sin interferencia en **todos** los grupos de mordida |
| **Sólido** | `ahuecar_corona` · `fresado` · cáscara de Apex o `generar_carilla` (WebAssembly) + `medir_solido` | pared ≥ mínimo del material, y el intradós se puede fresar. Arriba del panel, **Corona / Carilla**: la carilla es la pieza recortada en el margen, al ras del diente, con eje vestibular propuesto; el panel «Puente» sólo con Corona |
| **Modelo** | `modelo_imprimible` · `troquel` · `pines` (el contorno lo marca el técnico con clics; los agujeros de más de 200 aristas sólo se tapan con la casilla, y vuelven informados) | estanco, una pieza; si se cortó troquel, también el troquel (una pieza, estanco, pines pegados) y el alojamiento (entero, entra de una sola manera) |
| **Enviar** | `exportar_caso` | **el portón**: sale la malla que midió y aprobó «Sólido» (o el puente que aprobó su medida), con el modelo y el troquel si aprobaron; si no, nada. Material de la lista del Motor, marca y lote, color |

El orden no es decorativo: sin margen no hay recorte, sin recorte no hay ahuecado, sin ahuecado
no hay espesor que medir. Un paso bloqueado dice qué falta, no «no disponible».

## Trabajos y guía

- **«Trabajos»** (menú en la barra de arriba, `navegacion/pantallas.tsx`) abre férula, barra, encerado y disco.
  Antes sólo se llegaba escribiendo `?pantalla=` en la dirección, y la app instalada no tiene barra de
  direcciones. `irA` cambia `?pantalla` con `history.pushState`, así que «atrás» vuelve. Cada pantalla tiene
  «Diseño» para volver y atajos a las otras tres. El menú se dibuja en un portal dentro de `.estudio`: la
  barra tiene `overflow-hidden` y una transformación que lo recortaban, y fuera de `.estudio` pierde los
  colores del tema.
- **La guía** de cada pantalla está en `tour/`:
  - `leccionesCad.ts` cubre los siete pasos de esta pantalla, con corona, carilla, incrustación/onlay y puente.
  - `leccionesFerula|Barra|Encerado|Disco.ts` tienen un bloque por cada bloque numerado de su pantalla.
    `GuiaTrabajo.tsx` es la columna que comparten.
  - `leccionesDesdeCero.ts` es el capítulo para quien nunca usó un CAD: qué es, STL, moverse en 3D, cada
    trabajo, cómo piensa el programa y un glosario.
  - Cada lección tiene «Qué hacer», «Para qué sirve», «Conceptos» y «Errores comunes». La lista de clips por
    grabar está en un comentario arriba de cada `videos: []`.
- **En oscuro** `--acento` es celeste claro, así que un `bg-acento text-white` fuera de `.estudio` lleva texto
  oscuro (`index.css`).

## Condicionales

- **Un paso sin sus requisitos** queda deshabilitado y su tooltip dice cuál falta y por qué este
  paso depende de él.
- **Un resultado deducido por el programa** —una mordida reconocida por geometría y no por
  nombre— sale marcado como propuesta y el botón dice «Confirmar propuesta», no «Siguiente».
- **Una cota sin `fuente`** no se muestra como número: aparece como un campo a completar. El
  Motor se niega a trabajar sin procedencia y la pantalla hace lo mismo.

## El lienzo de fondo

La vista 3D ocupa **la ventana entera**, detrás de todo (`LienzoCAD` con `pantallaCompleta`): la barra de
arriba, los pasos, el riel de herramientas y el panel del paso flotan encima. La caja `data-tour="lienzo"` es
la **zona libre** —el hueco entre los paneles—, donde van los controles que flotan sobre el modelo.

- **La cámara centra la imagen en la zona libre** (`centroVista` → `setViewOffset`), no en la ventana: el
  modelo no queda debajo del panel. El clic y la proyección de puntos usan la misma matriz, así que caen
  donde se ve (verificado midiendo dos puntos sobre la arcada).
- **La grilla está en milímetros de verdad**: la escala se recalcula con el zoom, a la distancia del centro
  de giro; abajo a la derecha dice cuánto mide el cuadro.
- El lienzo es `position: fixed`: nada entre él y `.estudio` puede llevar `transform` (por eso la zona libre
  no tiene la animación de entrada).
- Las otras pantallas siguen con el lienzo en su tarjeta.

## Varias coronas en la misma arcada

Con la corona colocada, arriba al centro del lienzo aparecen las piezas de la arcada: la que se diseña (en azul) y
«Otra pieza». Ese botón la guarda (el Motor, `piezas`) y vuelve a «Margen» con la pieza de al lado elegida para la
siguiente. Las guardadas quedan en lila en tres lugares: en esa tira (con el visto si «Sólido» la aprobó), en el
odontograma (no se eligen de nuevo) y en el lienzo, en su capa «Otras piezas». Tocar una la abre en el paso más avanzado
que tenía (la de ahora se guarda sola); la cruz la descarta, con confirmación.

Lo que hace que no sea sólo una lista: una guardada que pasó por «Oclusión» es el vecino de la siguiente —en el ajuste y
en el mapa reemplaza al diente del escaneo de ese lado—, y «Enviar» manda en un solo caso todas las que «Sólido» aprobó.
Abrir otra malla (o la misma de nuevo) las descarta en el Motor y en la pantalla.

## El mapa de distancias

En «Corona» y «Oclusión», abajo al centro del lienzo, «Mapa de distancias» pinta la corona que se está mirando según
su distancia **con signo** al antagonista y a los vecinos (el menor de los dos por vértice; las coronas ya diseñadas de las otras piezas cuentan como vecino o antagonista, igual que en el ajuste). Lo mide el Motor
(`mapa_distancias`) con las mismas medidas del ajuste de contactos, así que el color dice lo mismo que el ajuste: tras
«Ajustar contactos» con 0 µm, el mapa da 0,00 al antagonista y a los vecinos (caso 011). Contra el vecino crudo no se
mide: en la tronera el bolsillo abierto del escaneo da «adentro» a casi 2 mm donde no hay nada; se mide contra su pared
bloqueada en retenciones, como el ajuste.

Una sola escala para la aplicación (`colorDistancia`, en `OpcionesCorona.tsx`): **magenta** si se mete, y desde el
contacto el degradé de los demás mapas —rojo tocando, verde, azul a 1 mm o más—. Los deslizadores de «Oclusión» pintan
su pista con esos mismos colores: lo que se elige ahí es el color que va a tener la corona. Gris: el signo no se pudo
decidir. La leyenda muestra lo más cerca de cada uno y los avisos del Motor tal cual. Prendido o no, se recuerda.

## El portón

Los cuatro números que deciden si la pieza sirve, **siempre visibles, en todos los pasos**:

    presupuesto de error · espesor de pared · fabricabilidad · estanqueidad

Viven en el panel del paso, arriba de «Confirmar». El panel se **pliega** (queda una pastilla arriba a la
derecha con el paso, los cuatro como puntos de color, los avisos y «Confirmar», y el modelo se ve entero);
la elección se recuerda (`cad.panel-plegado`).

Es el equivalente en pantalla de lo que el Motor hace en `exportar_corona`: la pieza no se
entrega con un aviso al costado, porque el aviso se ignora y el archivo se fabrica.

El aviso de DentalCore no tapa el modelo: con un caso abierto pasa a ser un enlace en la barra de arriba.

## El paso «Caso» tapa el lienzo

Hasta que hay una malla abierta, el catálogo ocupa el lienzo entero. Antes de elegir un archivo
**no hay geometría del paciente que mostrar**, y poner una pieza de ejemplo mientras uno decide
cuál es la arcada es enseñar la geometría equivocada en la única pantalla donde se mira
geometría. Con una malla abierta se corre a una columna de 330 px, porque ahí sí hay qué ver.

Cada archivo se ve distinto según cómo se lo identificó, porque las consecuencias son distintas:
por **nombre** (y la geometría no lo desmintió), por **propuesta** (el nombre no dijo nada y la
geometría sugirió), o **sin resolver** (dos archivos reclaman el mismo lugar). El aviso de cada
uno es el del módulo, textual.

## Los anclajes del margen

Un clic sobre la malla se convierte en un punto **en coordenadas de la malla**, no de la escena:
la malla se dibuja corrida `-centro` para que la órbita gire alrededor de ella, y devolver las
coordenadas de escena movería el margen el centro entero de la pieza, en silencio.

El clic se toma en `pointerup` y sólo si el puntero no se movió más de cuatro píxeles desde el
`pointerdown`: **orbitar termina en un clic sobre el lienzo**, así que rotar la pieza dejaba un
anclaje suelto en cada giro.

Lo que se dibuja es la curva que devolvió `linea_margen` —la geodésica sólo la sabe el Motor— y
lo que se marca son los anclajes **ya enganchados**, no los clics, porque la curva pasa por los
primeros.

Cuando el Motor no puede enganchar un clic, ese anclaje va **en rojo y más grande**. El aviso ya
dice «el clic 3»; con ocho anclajes, nadie los cuenta.

## Lo que el margen no puede dar

En el paso «Corona» hay una tarjeta arriba a la izquierda (`OpcionesCorona.tsx`), con dibujos y no con menús, y
está sobre el lienzo porque todo se elige **mirando el resultado**:

- **Qué pieza.** Un odontograma de las dos arcadas: cada pieza es un óvalo del tamaño de su grupo, repartido por
  longitud de arco. Las piezas salen de `public/coronas/coronas.json`, que es el MISMO archivo que lee el Motor; las que
  la biblioteca no trae van punteadas y no se pueden tocar.
- **La forma.** La misma pieza con otro contorno (`formas` del manifiesto), y cada forma se ve: una miniatura de ESA
  pieza en esa forma (`miniaturas.ts`, un solo `WebGLRenderer` fuera de pantalla, en fila y con caché; los posteriores
  desde oclusal, los anteriores desde vestibular). «Forma 3» no dice nada; el dibujo sí. En el `title` de cada una va
  lo medido de su 11 (ancho mesiodistal × alto), sin nombre de contorno: nadie las clasificó. Se manda como `forma` a
  `corona`; una forma que no está se rechaza en vez de caer en la de siempre. Si la forma no trae la pieza, la celda se
  apaga. En el encerado la forma es **del encerado entero**: la fija la primera pieza, se guarda en el documento y se
  bloquea mientras haya piezas.
- **Las cúspides** (sólo premolares y molares): un deslizador de profundas (×1,5) a planas (×0,5); doble clic vuelve a
  las de la biblioteca. Se manda como `cuspides` a `corona` (`colocar_corona.relieve_cuspides`): mueve las fosas, no
  las puntas ni el tercio cervical. Es preferencia de diseño y no un umbral, así que no lleva fuente; la pared la sigue
  juzgando «Sólido».
- **El giro alrededor del eje**, con un dial que apunta adonde queda la cara vestibular. Arranca en «sin declarar» y
  no en 0°. No es lo mismo: con el giro equivocado las cúspides caen donde no van, y poner 0 sin decirlo sería elegir
  por el profesional. Mientras no se declare, el paso no aprueba; «Confirmar el giro propuesto» toma el del Motor.
- **Los contactos**, a cada lado de un diente dibujado: naranja el que no se encontró, en el color de acento el
  encontrado o marcado; clic en Mesial o Distal y después clic sobre el vecino.

La tarjeta se pliega a su título. En «Oclusión», las tres distancias van con un deslizador sobre la escala del mapa de distancias (abajo) y el número
exacto se escribe al lado.

El antagonista —de donde sale la dirección oclusal— se elige solo del catálogo, porque la arcada
de enfrente ya está identificada, pero **se dice cuál se usó**: con la equivocada la corona queda
al revés y se ve como un diente perfectamente normal.

La restauración se dibuja en celeste y no en marfil. Con los dos del color del diente, una corona
sobreextendida se ve igual que una que cierra.

## El lienzo

Las mallas se dibujan **de los dos lados** (`DoubleSide`), y no es para tapar una malla mal
orientada: un escaneo intraoral es una superficie ABIERTA —`validar_malla` le cuenta 15 bordes
a una arcada cruda— y una superficie abierta dibujada de un solo lado se vuelve invisible en
cuanto se la mira desde el otro. Lo que se ve detrás es el fondo, o sea **negro**. Apareció al
abrir la primera arcada de un paciente: la corona de biblioteca es cerrada y nunca lo mostró.

Por lo mismo hay una luz **hija de la cámara**. Las tres fijas hacen legible el relieve, pero
sólo desde el lado que iluminan; con la cámara libre alrededor de una arcada entera había
ángulos en que la malla quedaba a contraluz.

El margen se dibuja con `Line2` y no con `THREE.Line`: la línea básica de three.js mide **un
píxel** en casi todas las plataformas —ignora `linewidth`— y sobre un diente claro, a escala real
y con la pantalla al doble de densidad, el margen no se veía. Se encontró midiendo: dibujando los
mismos puntos como `Points` aparecían, así que la geometría estaba bien y lo que faltaba era
grosor. `Line2` dibuja cada tramo como un cuadrilátero en espacio de pantalla, así que necesita
saber el tamaño del lienzo.

`camara.up` va en **+Z**: la biblioteca está orientada con la cara oclusal en +Z y three.js
asume +Y. Con el arriba equivocado la órbita se siente rolada y la anatomía oclusal se lee de
costado.

El encuadre sale del campo de visión (`r / sen(fov/2)`), no de un factor a ojo: la biblioteca va
de un incisivo a un molar y un factor fijo saca la pieza del cuadro.

**La escena no se reconstruye al cambiar de paso.** Cada capa es su propio efecto sobre la
escena que ya existe, porque reconstruirla perdía la cámara: alguien rota para mirar la distal,
cambia de paso y se le va el encuadre.

**Capas** (arriba a la derecha): preparación, antagonista y restauración, cada una con ojo y opacidad. Sólo la vista:
ninguna medida depende de esto, y lo apagado no recibe clics (el rayo de three.js no mira `visible`, se filtra a mano).
El antagonista se dibuja desde «Corona» hasta «Sólido» con la copia para ver que devuelve `abrir_malla`, a media
opacidad: tapado del todo no deja ver la cara oclusal; los clics lo atraviesan. Hasta el 09/12 no se dibujaba: el paso
de oclusión medía contra una arcada que no se veía. Lo translúcido no escribe profundidad, si no tapa lo que tiene
detrás aunque se lo vea a través.

**Editar la malla** (riel izquierdo, en «Caso» y «Margen»): polígono (clic por punto, doble clic cierra; mover la
cámara lo cancela, porque la selección se calcula con la matriz de esa vista) o pedazo suelto (un clic). Lo marcado se
pinta con la muestra de `contar` antes de actuar. Borrar, quedarse, separar, cerrar agujeros (lo marcado o hasta un
diámetro), quitar sueltos de menos de N triángulos, deshacer. La malla editada vuelve con otro nombre de vista
(`nombre.vN.drc`) y el lienzo no reencuadra si la esfera envolvente es parecida: editar no tira la vista. Editar
borra el margen (se vuelve a trazar). Un polígono sobre una zona con retenciones deja islas (las paredes que no miran a
la cámara no se marcan): «Quitar sueltos» las limpia de una vez (001_16: 73 pedazos → 3 con 200 triángulos).

**Tema**: el botón de la luna en la barra alterna `.estudio` y `.estudio.oscuro` (`index.css`) y se recuerda en
`cad.tema`. Los mismos tokens; lo poco que todavía usa una clase clara fija se remapea en el CSS del oscuro.

## Pendientes

- **El ajuste cervical de la corona no está validado contra un caso real**: los 21 casos de
  figshare son arcadas sanas, sin un solo diente tallado. Ver `docs/general-protocolo.md`.

- **La ruta del caso se escribe a mano.** El navegador no puede abrir un selector de carpetas
  con rutas reales; el `~` lo expande el Motor y la última ruta queda en `localStorage`. Con
  `Desktop/` esto es un diálogo nativo.
- El margen que se dibuja es el **contorno cervical medido de esa malla**, no la geodésica. La
  curva de verdad la calcula `linea_margen` a partir de los anclajes que pone el usuario.
- Del riel izquierdo, «Rotar», «Encuadrar» y «Mostrar y ocultar» están dibujadas y no hacen nada todavía (las capas ya están en el lienzo).
- **Tablet o mouse**: hoy está pensada para mouse. Un CAD en el sillón y uno en el escritorio
  del laboratorio no piden el mismo tamaño de objetivo.
