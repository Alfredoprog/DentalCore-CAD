# Hoja de ruta pública

Qué viene, en qué orden y por qué. Se ordena con tres criterios, en este orden:

1. **Seguridad clínica** — lo que puede dejar pasar una pieza que no sirve, o frenar una que sí.
2. **Votos de la comunidad** — los 👍 en los *issues*.
3. **Esfuerzo** — a igual valor, primero lo más chico.

El detalle técnico de cada punto, con su porqué, está en [docs/general-deuda.md](docs/general-deuda.md).

## Ahora — para el lanzamiento (versión 1.0)

| Qué | Estado |
|---|---|
| App de escritorio instalable (Windows y Mac), con el Motor incluido | ✅ beta (falta la firma de código) |
| Biblioteca de dientes 100 % libre como biblioteca por defecto | ✅ (forma «Natural», University of Dundee, CC BY 4.0) |
| Botón «Reportar / sugerir» dentro del CAD, sin cuenta de GitHub | ✅ |
| Puentes con pilares contiguos ferulizados (unión exacta de las coronas) | ✅ en casos virtuales; falta uno real |
| Validación contra casos reales: puente, carilla y coronas de laboratorio | ⏳ esperando casos |
| Mapa de distancias y varias coronas en la misma arcada | ✅ |

## Después

| Qué | Por qué importa |
|---|---|
| Adaptación del póntico sobre reborde cicatrizado | Hoy el póntico se mide sobre un reborde virtual |
| Abrir casos de escáneres y laboratorios sin cargar mallas a mano | Menos pasos, menos errores de archivo |
| Más materiales con datos del fabricante (espesor, conector) | Cada material nuevo necesita su ficha técnica como fuente |
| Articulador virtual completo | Movimientos excursivos, no sólo céntrica |
| Traducción al inglés y al portugués | Abrir la comunidad más allá del español |

## Más adelante — servicios opcionales (open core)

Asistencia con IA (segmentación automática de dientes, propuesta de margen), integración con DentalCore y con
laboratorios. **El CAD no depende de ellos**: todo lo de arriba es y seguirá siendo libre.

## Cómo proponer algo

Abrí un *issue* con la plantilla «Pedir una funcionalidad». Si ya existe, votalo con 👍.
