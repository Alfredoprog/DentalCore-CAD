# Manual: introducción a la odontología digital

Ruta: `?pantalla=manual`. Se entra desde **Trabajos → Introducción a la odontología digital** y desde la bienvenida del
tour.

Para quien nunca usó un CAD: 13 capítulos que siguen el camino de un trabajo (flujo, escaneo, archivos, la pieza,
diseño, materiales, puentes, fresado, impresión, férulas, implantes, encerado y la norma del producto a medida).

## Qué tiene cada capítulo

- **Texto con citas.** Todo número clínico lleva su fuente `[n]`, que enlaza a la lista del pie del capítulo (sólo
  las que el capítulo cita). Donde las fuentes no coinciden, se dice; donde no hay dato publicado, también.
- **Piezas para tocar** (`Interactivos.tsx`): el camino de un trabajo, la diana de veracidad y precisión, el radio
  de la fresa en un rincón, la contracción del sinterizado y el visor de la biblioteca (pieza, cara y forma).
- **«Así se hace en el programa»**: los clips del recorrido (`public/tour`) que muestran eso hecho en el programa,
  listados en `videos` de cada capítulo; no se graban aparte.
- **«Probalo en el programa»**: abre la pantalla donde se practica (`irA`).
- **Para comprobar**: preguntas con la explicación de cada respuesta. Contestarlas todas bien marca el capítulo como
  completo (se guarda en `localStorage`, `cad.manual.leidos`).

Usa el tema del diseño (`cad.tema`).

## Las fuentes

`capitulos.ts` tiene el texto y las 67 referencias. El relevamiento entero, con lo que dice cada fuente, las
discrepancias y los temas sin fuente, está en `docs/manual-fuentes.md` (12/12/2026). Si se agrega un dato, va con su
referencia ahí y en `REFERENCIAS`.

## Pendientes

- Referencias 53 y 67 verificadas el 12/12/2026 (autores contra Crossref; la 9688/2019 vigente en el registro oficial,
  con los art. 22 y 23 reemplazados por la 8671/2021).

- Sin fuente revisada por pares: eje de inserción y retenciones, contactos proximales, bibliotecas, fresado en seco o
  húmedo, anidado en el disco, titanio. El manual lo dice en vez de inventar.
