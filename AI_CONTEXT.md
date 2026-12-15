## Proyecto

DentalCore CAD — diseño dental de escritorio, libre y gratuito (AGPL-3.0). Coronas y carillas; también puente largo,
férulas, barras sobre implantes, modelos con troqueles y articulador. Guías quirúrgicas, planificación de implantes y
alineadores no están en el alcance.

Es de escritorio a propósito: un STL de arcada y las grillas de millones de vóxeles piden cómputo local. La app
empaqueta su front y arranca el Motor como proceso hijo; no depende de ningún servidor.

## Dónde va cada cosa

La raíz es contenedor, **no** proyecto: nada de código ni configs ahí.

- `Motor/` — Python. La geometría: margen, colocación, sólido, ahuecado, oclusión, fabricabilidad, modelo, troquel,
  pines, exportación. Sus pruebas en `Motor/pruebas/`. `Motor/servidor.py` lo expone como proceso vivo: una línea
  JSON entra, una línea JSON sale (`docs/general-protocolo.md`).
- `Frontend/` — el front (React + TypeScript + Tailwind + three.js). Organizado **por funcionalidad**
  (`Frontend/src/features/<area>/`), no por tipo de archivo.
- `Desktop/` — la ventana (Tauri) y el arranque del Motor como proceso hijo.
- `Geometria/` — Rust. El núcleo geométrico de **Apex DentalCraft** (GPL-3.0): corona, conectores de puente, margen
  magnético, esculpido, herramientas inteligentes. Compila nativo (Tauri) y a WebAssembly (front). Origen y cada
  cambio en `Geometria/NOTICE.md`; plan en `docs/general-apex.md`.
- `docs/` — la documentación. `docs/general-arquitectura.md` para empezar; `docs/general-deuda.md` para lo pendiente.

Los comandos se corren dentro de cada área, nunca en la raíz.

**Licencia:** el CAD es AGPL-3.0 (`LICENSE`). El código de Apex DentalCraft sigue GPL-3.0 y se combina por la sección
13 (`NOTICE.md`); lo que se copie de ahí conserva su aviso y cada cambio se anota en `Geometria/NOTICE.md`.

## La regla que gobierna el Motor

> **Un número con pinta clínica es más peligroso que un campo vacío, porque el campo vacío se ve.**

En concreto:

- Toda cota que viene de un tercero —espesor mínimo por material, espaciador de cemento, diámetro de fresa, holgura
  del troquel— lleva **`fuente` obligatoria**. Sin ella el módulo **se niega a trabajar**. No hay valor por defecto.
- Un algoritmo geométrico se verifica **contra una forma analítica**, no contra anatomía. Sobre un diente todo se ve
  bien; sobre una esfera de radio conocido el error salta en el primer número.
- Y contra **datos reales** después. Un módulo que pasa todas sus pruebas sobre formas construidas a mano puede fallar
  con el primer escaneo real.
- Toda afirmación lleva su **contraprueba**. «Deja la holgura declarada» no significa nada si no hay una prueba que
  demuestre que con holgura cero NO la deja.

### El motor emite, la interfaz no decide

Los módulos devuelven `aprueba`, `avisos` con la consecuencia clínica, los números medidos y la procedencia de cada
uno. **La pantalla los muestra; no los interpreta ni los reescribe.** Un aviso escrito dos veces garantiza que un día
digan cosas distintas, y la que se leería sería la copia.

## Orden de decisión

1. ¿Se puede modificar código existente? Preferir eso a crear archivos nuevos.
2. ¿Se puede con menos cambios?
3. ¿Lo resuelve la librería estándar o algo que ya está en el proyecto?
4. ¿Hace falta de verdad una abstracción? Sólo tras duplicación real (regla de tres).
5. Recién ahí, componente nuevo.

### Alcance (YAGNI)

Resolver sólo lo pedido. Nada de requisitos futuros hipotéticos ni flexibilidad especulativa. Hardcodear hoy,
parametrizar cuando aparezca el segundo caso.

### Nada de esto

- Abstracciones prematuras: factories, adapters, wrappers, repos genéricos.
- `utils.ts` / `helpers/` para una sola función. Va al lado de quien la usa.
- Config especulativa: flags que nadie pidió.
- `try/catch` que sólo loguea o re-lanza.
- Comentarios que narran lo obvio o el changelog.
- Optimizar sin evidencia medida.

**Pero sí pruebas.** Este Motor decide si una pieza se cementa en la boca de alguien: cada número que devuelve tiene
que estar verificado contra una forma de valor conocido.

## Obligatorio

- Leer este archivo y el doc de `docs/` que corresponda antes de tocar nada.
- Actualizar la documentación con cada cambio: reemplazar lo viejo, no acumular historia.
- Correr `./Motor/pruebas/todas.sh` antes de dar algo por terminado (tiene que terminar en «N pasan, 0 fallan»).
- El `build` del front es `tsc --noEmit && vite build`. Sin ese paso un error de tipos no falla en ningún lado hasta
  que es una pantalla en blanco.
- Dependencias (`docs/general-seguridad.md`): npm siempre `--ignore-scripts`, pip sólo `--only-binary=:all:`, ninguna
  dependencia nueva sin discutirla antes en un *issue*; `node .github/seguridad/revisar-dependencias.mjs` antes de
  proponer un cambio de dependencias. Acciones de GitHub sólo `actions/*` y `github/codeql-action`, fijadas a su
  commit.
- Nunca subir escaneos, fotos ni datos de pacientes reales al repositorio.
- Commits firmados con `git commit -s` (DCO); el resto del proceso en `CONTRIBUTING.md`.
