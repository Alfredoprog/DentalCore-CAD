# Lanzamiento como código abierto

Decisiones de Alfredo (11/12/2026): **AGPL-3.0**, *open core*, **app de escritorio** (Mac y Windows), dos canales de
comunidad (GitHub para programadores, botón dentro del CAD para odontólogos y técnicos). La página de comunidad la arma
Alfredo en la landing de DentalCore.

Misión: *democratizar el acceso al diseño digital odontológico mediante un software libre, gratuito y construido
colaborativamente por la comunidad dental y tecnológica mundial.*

## Hecho

| Qué | Dónde |
|---|---|
| Licencia AGPL-3.0 (texto oficial) y aviso de la combinación con Apex (GPL-3.0, §13) | `LICENSE`, `NOTICE.md` |
| README público, guía para contribuir (DCO con `git commit -s`), código de conducta (Contributor Covenant 2.1), seguridad (reporte privado de GitHub) | raíz |
| Hoja de ruta pública con criterio de prioridad (seguridad clínica → votos → esfuerzo) | `ROADMAP.md` |
| Plantillas de *issue* (error, funcionalidad, fuente clínica) y de *pull request* | `.github/` |
| Botón «Reportar / sugerir» en la cabecera del CAD: tipo, rol, texto, contexto técnico; nunca manda el nombre del caso ni la malla | `Frontend/src/features/comunidad/ReportarCAD.tsx` |
| Espejo para GitHub sin nombres de otros programas: 33 archivos reescritos en neutro (comentarios y docs), sin firmas ni cadenas de binarios ajenos | `_subir-github/subir.sh cad`, `excluir-cad.txt` |

`./subir.sh cad "mensaje" --probar` da hoy: **193 archivos, sin nombres de terceros**.

## Datos de Alfredo (11/12)

- Repositorio: `Alfredoditullio/DentalCore-CAD` (privado hasta el lanzamiento). Se sube con
  `_subir-github/subir.sh cad "mensaje"`: espejo con historia propia, sin nombres de otros programas.
- Correo del equipo: `hola@dentalcore.app` (código de conducta y botón «Reportar / sugerir»).
- Sin firma de código por ahora (ni Apple ni Windows): se avisa en la landing cómo abrir la app.
- La página pública está propuesta en la landing (`DentalCoreWeb`, rama local `propuesta-cad-abierto`, ruta `/cad`),
  sin push: la revisa él.

## Bloqueantes técnicos antes de publicar

| Qué | Por qué | Cómo |
|---|---|---|
| **Biblioteca de coronas libre por defecto** | `Frontend/public/coronas/` son diseños de laboratorio de origen ajeno: no se publican (están en `excluir-cad.txt`). Sin ellos el paso Corona del repo público no tiene biblioteca | Tres caminos, lo decide Alfredo: (a) la de 32 dientes de Apex (GPL-3.0, ya en `Geometria/`) — se publica sin problema, pero es **generada por código**, no anatómica; (b) la LXT (inferior, ya cargada) con **permiso escrito** del colega para redistribuirla bajo una licencia libre — hoy es uso libre «dicho, sin documento»; (c) una biblioteca propia, modelada por un técnico de la comunidad y publicada CC-BY. Las de laboratorio quedan como biblioteca local opcional |
| **Videos del recorrido** | `Frontend/public/tour/` se grabaron sobre casos del banco; hay que confirmar que no muestran pacientes | Regrabar con `scripts/grabar_tour.mjs` sobre un caso propio o anonimizado |
| **Instrucciones para agentes** | `AI_CONTEXT.md` tiene reglas internas (repos de otros, Modal): no sale | Un `AI_CONTEXT.md` público con la regla del Motor y el orden de decisión, sin lo interno |
| **App de escritorio** | El público objetivo no instala Python, Node y Rust | Ver abajo |

## App de escritorio

Hecha en `Desktop/`:

| Pieza | Dónde | Qué hace |
|---|---|---|
| Ventana | `Desktop/src-tauri/src/main.rs` | Tauri v2. Arranca el Motor como proceso hijo y atiende el protocolo `motor://` (en Windows `http://motor.localhost`) con las mismas rutas que el plugin de Vite: `/motor`, `/motor/subir`, `/motor/archivos/…`, más `/motor/mostrar` (abre la carpeta del caso). Sin puertos abiertos. Si el Motor muere, los pedidos pendientes reciben las últimas líneas de stderr y el siguiente pedido levanta uno nuevo |
| Motor congelado | `Desktop/motor.spec` | PyInstaller en carpeta (arranca en un segundo). ~150 MB. Lleva las fuentes `.py` porque `caso.procedencia` guarda su sha256 |
| Biblioteca | recurso `coronas/` | El Motor la busca en `DENTALCORE_BIBLIOTECA` (`colocar_corona.BIBLIOTECA`). Los instaladores de GitHub salen **sin** biblioteca (el repo público no la trae): el Motor se niega diciendo que falta y la pantalla lo avisa junto al selector de pieza |
| Registro | `~/Library/Logs/app.dentalcore.cad/registro.txt` (Windows: `%LOCALAPPDATA%\app.dentalcore.cad\logs`) | Cada pedido al Motor y cómo terminó, sin datos del caso: es lo que se pide cuando alguien reporta un error |
| Salida | `Documentos/DentalCore CAD` | Carpeta del usuario, no temporal: ahí quedan los casos para el laboratorio |
| Front | `Frontend/src/motor.ts` | `EN_ESCRITORIO` elige la base; botón «Abrir la carpeta del caso» sólo en escritorio |
| Instaladores | `.github/workflows/instaladores.yml` | GitHub Actions: Windows (`.exe` NSIS y `.msi`) y Mac Apple Silicon (`.dmg`), sin firmar. A mano o con una etiqueta `v*` (release borrador) |

**Medido (12/12):** en Mac, la app empaquetada arranca el Motor, el pedido `capacidades` va y vuelve y al cerrarla el
Motor muere. En GitHub, Windows salió en la primera corrida (Motor congelado y probado con `capacidades` en el runner):
`DentalCore CAD_0.9.0_x64-setup.exe` 68 MB y `.msi` 97 MB (es-ES y en-US); por dentro trae `dentalcore-cad.exe`,
`motor/motor.exe` y el desinstalador. Mac salió en la segunda (`macos-latest`): `.dmg` 82 MB, y el armado en GitHub, abierto en esta Mac, arranca el Motor y `capacidades` vuelve bien (sin biblioteca). Copia local de los tres en `Desktop/SAAS/instaladores-cad/`. **Probado en Windows** (12/12, la
máquina Windows de GitHub, paso «La app instalada arranca el Motor»): el `.exe` se instala en silencio en
`AppData\Local\DentalCore CAD`, la app abre, arranca `motor\motor.exe` y el `capacidades` de la pantalla vuelve bien
por `http://motor.localhost` (registro en `%LOCALAPPDATA%\app.dentalcore.cad\logs`); antes, el Motor congelado abre una
esfera de 5 mm. Cada corrida lo repite en las dos plataformas: si falla, no hay release. Lo que no prueba: una persona
usándola (abrir un caso real con el mouse) — eso queda para la primera PC con Windows a mano.

Para armar en local (Mac):

```bash
.venv/bin/pip install pyinstaller
.venv/bin/pyinstaller Desktop/motor.spec --noconfirm --distpath Desktop/motor-dist --workpath Desktop/motor-build
cd Frontend && npm run build && cd ../Desktop && ../Frontend/node_modules/.bin/tauri build --bundles app
```

Pendiente: firma de código (Apple Developer ID US$ 99/año; certificado de Windows) y actualizaciones automáticas
(el *updater* de Tauri pide firmar los paquetes de actualización con una clave propia, que no cuesta).
