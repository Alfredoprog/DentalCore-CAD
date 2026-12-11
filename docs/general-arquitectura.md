# Arquitectura

Tres áreas, y la raíz es contenedor.

```
dentalcore-cad/
├── Motor/       Python. La geometría y sus pruebas.
├── Frontend/    React + TypeScript + Tailwind + three.js. Por feature.
├── Desktop/     Tauri: la ventana, y el Motor como proceso hijo.
└── docs/
```

## Por qué es de escritorio, y no una pantalla más de la nube

Porque los números no dan. La cadena de una corona a **0,05 mm de grilla** —la resolución de
producción— pide **4,8 GB de pico** y millones de vóxeles por pieza. Eso no es un endpoint: es
una estación de trabajo.

Y el paso de grilla no es negociable, está medido dos veces:

- Un espaciador de cemento clínico son **30–100 µm**, y la transformada de distancia sobre
  vóxeles no representa menos de ~1,5 vóxeles. A 0,1 mm el mínimo representable serían 150 µm.
- A 0,1 mm el error máximo del viaje voxelizar↔mallar es **202 µm**, o sea que la grilla sola
  se come el presupuesto clínico de 200 y no deja nada para el suavizado ni la simplificación.
  A 0,05 mm es 101 µm.

## Por qué el Motor es Python y no vive en el backend

Es numpy, scipy y trimesh: transformadas de distancia, marching cubes, geodésicas. **No hay un
solo modelo entrenado** — es geometría clásica, verificable contra formas de valor conocido.

Corre local por lo mismo que la app es de escritorio: mandar una grilla de 9,5 millones de
vóxeles a un servidor por cada cambio de parámetro no es un problema de ancho de banda, es que
el diseño deja de ser interactivo.

## Cómo hablan el Frontend y el Motor

El `Desktop/` arranca el Motor como **proceso hijo** y le habla por stdin/stdout. No hay
servidor HTTP local: un puerto abierto en la máquina de un consultorio es una superficie de
ataque que no hace falta, y el proceso hijo muere con la ventana sin dejar nada colgado.

Una línea JSON va, una línea JSON vuelve. Lo sirve `Motor/servidor.py`, lo consume
`Frontend/src/motor.ts`, y mientras `Desktop/` no exista quien sostiene la tubería es el plugin
de Vite (`Frontend/vite/motor.ts`) — **con el mismo protocolo**, así que el día que aparezca la
ventana el plugin se borra y no se toca nada más. Todo en `docs/general-protocolo.md`.

Hoy hay **un paso puenteado de siete**: `Caso`. Los otros seis muestran los números medidos en
las corridas de `Motor/pruebas/`, traídos a mano, y la pantalla lo dice — ver
`docs/pantallas/diseno.md`.

## La regla que separa las dos mitades

> **El Motor emite mediciones y negativas; la interfaz no decide nada.**

Cada módulo devuelve `aprueba`, `avisos` con la consecuencia clínica, los números medidos y la
procedencia de cada uno. La pantalla los muestra. Un aviso escrito dos veces garantiza que un
día digan cosas distintas, y la que se leería sería la copia.

Es la misma división que `dentalcore-beta` usa para el wake word en Rust: *«sale texto, no una
decisión»*.

## La diferencia con el `Desktop/` de dentalcore-beta

El de beta **carga la URL deployada y no empaqueta el front**. Está documentado por qué: la
cookie de sesión es `secure` + `sameSite: None`, y el backend corta toda escritura cuyo `Origin`
no esté en `APP_ORIGENES`. Un front empaquetado come 403 en cada POST.

**Acá no se puede.** El CAD empaqueta su front porque tiene que funcionar contra un Motor local.

> 🔴 **Sin resolver, y hay que decidirlo antes de integrar:** el día que el CAD le escriba al
> backend de DentalCore se va a comer ese mismo guard. Tres caminos: que el CAD **no escriba** y
> sólo intercambie archivos —el `Desktop/` de beta sube lo que el CAD produjo—, meter su origen
> en `APP_ORIGENES`, o **token Bearer** en vez de cookie, que esquiva el guard y el `sameSite` de
> una. No inventar uno sin decidirlo.

## Lo compartido con dentalcore-dx

Cinco módulos de geometría de mallas están en los dos repos, **copiados a propósito**:

    validar_malla · simplificar_malla · suavizar_malla · exportar_stl · exportar_draco

No es un paquete compartido porque son **dos consumidores y no tres** —la regla de tres— y
porque un `.exe` de escritorio tiene que ser autocontenido: cualquier paquete habría que
vendorearlo igual al empaquetar, así que costaría un repo y no compraría nada.

**Pueden divergir y está bien**: la guía quirúrgica de DX trabaja con 200 µm de tolerancia y una
corona baja de 100. Lo que **no** puede divergir es `0 aristas de borde y 0 no-manifold`, que no
es criterio de producto sino lo que un laminador puede leer. Está marcado dentro de
`validar_malla.py`, en las dos copias.

La **biblioteca de coronas** (14 piezas, `Frontend/public/coronas/`) también está en los dos. El
productor es este repo: `Motor/biblioteca_coronas.py` la genera. DX la consume para previsualizar
la restauración sobre un implante.
