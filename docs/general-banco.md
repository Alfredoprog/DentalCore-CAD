# El banco de preparaciones y el arnés

Cómo se mide cada etapa del CAD contra casos con la respuesta conocida. Los números y su lectura viven en
`Desktop/SAAS/DENTALCORE_CAD_BASE_SOLIDA.md` §4.1–4.2; acá, cómo se corre.

## Armar el banco

```
.venv/bin/python Motor/banco_virtual.py <figshare/casos> <seg> <salida> [--piezas 16,14,11,26,24,21] [--solo 001,002]
```

Sin `-I`: `skimage` viene del Python del sistema. ~4 s por pieza. Por caso deja `arcada_preparada.stl`,
`antagonista.stl`, `corona_ideal.stl`, `preparacion.stl`, `preparacion_solida.stl` y `verdad.json`.

Un caso **no entra** si la pieza segmentada no tiene tamaño de diente (Wheeler ±25 %), si el margen se despega de la
arcada, o si la costura deja aristas abiertas u orientadas al revés junto al margen. El motivo queda en
`resumen.json`.

## Medir

```
.venv/bin/python Motor/medir_banco.py <salida> [--solo 001_16] [--sin-intrados] [--paso 0.10]
```

~31 s por caso sin intradós (24 s son el ajuste y sus medidas), ~1,7 GB. Deja `metricas/<fecha>.json` al lado de `<salida>`: el resumen por etapa (cuántos corren,
cuántos aprueban, mediana y p90 de la medida principal, la aceptación del plan y los motivos de lo que no corre) y el
detalle de cada caso.

Cada etapa recibe las entradas VERDADERAS de su paso, en el marco de la pieza (Z = eje de inserción). Una etapa que no
corre es un resultado, no un caso salteado.

## Qué mide hoy (26/10)

marco (`caso.marco_pieza`, invariancia ante un movimiento rígido al azar) · margen (geodésica con 8 anclajes) · eje ·
colocación (`colocar_por_eje`: contactos de los vecinos, margen, antagonista; en un central superior el alto sale del borde del homólogo) · adaptación (`adaptar_franja_cervical`,
medida con `pared_al_margen` a la altura EXACTA del margen) · contactos (oclusión contra el antagonista abierto por
número de giro, del diente original y de la diseñada) · **ajuste** (`ajustar_contactos.ajustar`: la diseñada llevada a
contacto justo con el antagonista y con cada vecino bloqueado en retenciones; se mide la ajustada contra el antagonista
y, para original / diseñada / ajustada, cada vecino: contacto crudo, la pared bloqueada ―hueco, penetración, contacto― y
el área en la sombra del vecino) · intradós (espaciador real contra declarado).

Los vecinos salen de la arcada preparada (`vecinos_banco`): sin el muñón, por encima de margen + 0,5 mm, sin los restos
del diente original, partidos por el eje MD de la colocación. **La penetración contra el vecino CRUDO no sirve**: en la
tronera el número de giro del escaneo abierto da «adentro» a 1,4 mm (también en el diente original); la que vale es la
de la pared bloqueada (`muro_*`). Las distancias buscadas del arnés (`OBJETIVOS`) son contacto justo, NO clínicas.

## Agregar una etapa

Una función en `medir_caso` que reciba la verdad del caso, llame al módulo y devuelva su medida con `aprueba` contra
`ACEPTACION`. Si la medida es nueva, primero su prueba contra una forma analítica en `pruebas/medir_banco.py`.

## El banco de carillas (06/12)

```
.venv/bin/python Motor/carilla_virtual.py <figshare/casos> <seg> <banco>/carillas/<caso>_<pieza> --caso 001 --pieza 11
cargo run --release --example carilla_banco -- <banco>/carillas/001_11          # (en Geometria/) la cáscara de corona de Apex
CARILLA=1 [EJE=propuesto] cargo run --release --example carilla_banco -- …      # la cáscara de carilla (`src/carilla.rs`)
.venv/bin/python Motor/medir_carilla.py <banco>/carillas/001_11 [...]
cargo run --release --example carilla_analitica                                 # la cáscara contra una ventana de valor conocido
```

`carilla_virtual.py` talla la cara vestibular de un 11 o 21 sano (preparación en ventana, 0,5 mm con chaflán, margen
0,8 mm adentro del contorno vestibular; fuentes en el archivo) moviendo vértices: la arcada no cambia de topología. Deja
la arcada tallada, el antagonista, `diente_original.stl` (la pieza sin tallar con 1,5 mm de encía), `carilla_ideal.stl`
(lo que el tallado sacó) y `verdad.json` (margen, eje de inserción = media de las normales de la ventana). 39 de 40
casos (015_21: el margen no cae entero sobre el diente). `medir_carilla.py`: estanca, volumen, cierre en el margen, la
cara de afuera contra la original, cuánto se sale de la carilla ideal, el cemento contra la preparación.

Medido sobre los 39 (pieza = diente sin tallar, cemento 45 µm declarado):

| | Corona de Apex | `carilla.rs` (eje propuesto) |
|---|---|---|
| estanca | 39 | 39 |
| fuera de la carilla ideal (mediana / máx) | 45 / 59 mm² | 0,16 / 0,59 mm² (el borde de la ideal queda una arista adentro del margen) |
| cara de afuera contra la original, p95 (mediana) | 448 µm | 2,5 µm |
| cemento medido (mediana) | 56 µm | 44 µm |
| cierre en el margen, máx (mediana / peor) | 5,7 / 12 µm | 5,6 / 30 µm |
| eje propuesto contra el verdadero | — | 0,1–5,4° (mediana ~2,5°) |

## El Pre-Op del banco de carillas (08/12)

```
.venv/bin/python Motor/preop_virtual.py <figshare/casos> <banco>/carillas      # deja preop.stl y preop.json en cada caso
.venv/bin/python Motor/medir_preop.py <banco>/carillas [--pieza] [--sin-ajeno] [--json salida.json]
```

El Pre-Op es la arcada original de figshare (la que `carilla_virtual.py` talló) movida por una transformación conocida
(giro 5–30°, corrimiento 2–10 mm, semilla por caso), remallada al 70 % (`fast_simplification`) y con ruido gaussiano de
10 µm. `medir_preop.py` registra el Pre-Op propio (error = corrimiento máximo contra la pose verdadera a < 8 mm del
margen) y el del siguiente caso de OTRO paciente (tiene que negarse).

| | propios (39) | ajenos (37) |
|---|---|---|
| aprueba | 39 | 0 |
| error en la pieza (mediana / máx) | 0,5 / 1,3 µm | — |
| mediana tallada → Pre-Op | 7,4–7,7 µm | ≥ 472 µm |
| fracción bajo 0,1 mm | ≥ 99,9 % | ≤ 12,9 % |
| cobertura de lo no tallado | ≥ 99,95 % | ≤ 51 % |

017 y 018 de figshare traen el mismo `UpperJawScan.stl` (mismo md5): el «ajeno» 018 sobre 017 se aprueba, y es correcto.

### La carilla armada desde el Pre-Op (08/12)

```
.venv/bin/python Motor/medir_preop.py <banco>/carillas --pieza --sin-ajeno          # deja preop_pieza.stl
CARILLA=1 EJE=propuesto PIEZA=preop_pieza.stl SALIDA=cascara_preop Geometria/target/release/examples/carilla_banco <caso>
SALIDA=cascara_preop .venv/bin/python Motor/medir_carilla.py <caso>
```

La misma `carilla.rs` con eje propuesto, pero la pieza es el Pre-Op registrado (lo que haría la pantalla) en vez del
diente sin tallar. Sobre los 39 (cemento 45 µm), contra la columna «`carilla.rs`» de la tabla de arriba:

| | diente sin tallar | Pre-Op registrado |
|---|---|---|
| Pre-Op registrado | — | 39 / 39 |
| estanca | 39 | 39 |
| fuera de la carilla ideal (mediana / máx) | 0,16 / 0,59 mm² | 0,16 / 0,59 mm² |
| cara de afuera contra la original, p95 (mediana / peor) | 2,5 µm | 13,5 / 15,1 µm |
| cemento medido (mediana) | 44 µm | 44 µm |
| cierre en el margen, máx (mediana / peor) | 5,6 / 30 µm | 5,6 / 30 µm |
| volumen / esperado | — | 1,03–1,07 |

La cara de afuera se aleja del original lo que trae el Pre-Op: ruido gaussiano de 10 µm y remallado al 70 %
(`preop_virtual.py`); el registro aporta 0,5 µm (mediana del error en la pieza). Lo demás no cambia porque lo decide el
margen y la preparación, no la pieza.

