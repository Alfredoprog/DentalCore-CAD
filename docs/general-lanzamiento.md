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
| Instrucciones para agentes: `AI_CONTEXT.md` es público (regla del Motor, orden de decisión, pruebas); lo interno va en `AI_CONTEXT.interno.md`, que no sale. El `CLAUDE.md` local importa los dos; el público sale de `_subir-github/publico-cad/` | `AI_CONTEXT.md` |
| Espejo para GitHub sin nombres de otros programas: 33 archivos reescritos en neutro (comentarios y docs), sin firmas ni cadenas de binarios ajenos | `_subir-github/subir.sh cad`, `excluir-cad.txt` |

`./subir.sh cad "mensaje" --probar` da hoy: **193 archivos, sin nombres de terceros**.

## Datos de Alfredo (11/12)

- Repositorio: `Alfredoprog/DentalCore-CAD` (público desde el 30/12/2026). Se sube con
  `_subir-github/subir.sh cad "mensaje"`: espejo con historia propia, sin nombres de otros programas.
- Correo del equipo: `hola@dentalcore.app` (código de conducta y botón «Reportar / sugerir»).
- Sin firma de código por ahora (ni Apple ni Windows): se avisa en la landing cómo abrir la app.
- La página pública está propuesta en la landing (`DentalCoreWeb`, rama local `propuesta-cad-abierto`, ruta `/cad`),
  sin push: la revisa él.

## Bloqueantes técnicos antes de publicar

Ninguno de código (16/12). Lo que falta para lanzar depende de afuera: ver «Antes de abrir el repositorio» al final.

## Biblioteca de coronas

| Cuál | Dónde | Se publica |
|---|---|---|
| **Libre, la que traen los instaladores**: forma «Natural», 28 coronas desde los dientes de la University of Dundee (CC BY 4.0, licencia verificada modelo por modelo el 16/12), cortadas al eje de cada diente y escaladas a Wheeler | `Frontend/biblioteca-libre/` (con su `LEEME.md`: origen, modificaciones, licencia) | Sí. El crédito se ve al lado de la forma elegida (corona y encerado) |
| Modelada (32 piezas, 9 formas + la Natural), construcción propia sobre la forma de LXT | `Frontend/public/coronas/` (local) | No, hasta el permiso escrito del colega (`Desktop/SAAS/AUTORIZACION_LXT.md`; sigue en `excluir-cad.txt`). Con el permiso, se suma como formas extra |

Medido el 16/12 con la libre sola (`DENTALCORE_BIBLIOTECA`): la corona se coloca y adapta en tres preparaciones reales
del banco (011_16, 001_11, 004_14), con escalas por eje de 0,73 a 1,07; en 004_14 la modelada se niega (13 de 72
sectores con pared en el margen) y la libre no. `pruebas/colocar_corona.py` es de la modelada (32 piezas, contactos y
giro medidos en su arcada) y con la libre falla en esas comprobaciones: con la libre los contactos salen de los extremos
mesial y distal de la corona.

Desde el código, sin la modelada: `cp -R Frontend/biblioteca-libre Frontend/public/coronas` (la pantalla lo dice si
falta).

## Experimental

Lo que todavía no se probó de punta a punta sobre un caso clínico real lleva la etiqueta «Experimental» con el motivo,
en el menú de trabajos, en su pantalla y en el selector de qué se diseña (`EXPERIMENTAL` en
`Frontend/src/features/navegacion/pantallas.tsx`): barra sobre implantes, esquelético, prótesis total, carilla,
incrustación, onlay, perno muñón y telescópica. Se saca de la lista cuando pasa un caso real.

## App de escritorio

Hecha en `Desktop/`:

| Pieza | Dónde | Qué hace |
|---|---|---|
| Ventana | `Desktop/src-tauri/src/main.rs` | Tauri v2. Arranca el Motor como proceso hijo y atiende el protocolo `motor://` (en Windows `http://motor.localhost`) con las mismas rutas que el plugin de Vite: `/motor`, `/motor/subir`, `/motor/archivos/…`, más `/motor/mostrar` (abre la carpeta del caso). La ventana se arma en código (`create: false`) para tres cosas que la configuración no dice: los enlaces a otros sitios y los correos van al navegador y al programa de correo del sistema; `target="_blank"` no abre ventanas nuevas; las descargas («Descargar STL») van a la carpeta de descargas y se marcan en el Finder o el Explorador (sin manejador, en Mac wry las cancela). Y `dragDropEnabled: false`: con el de Tauri prendido, soltar archivos sobre la ventana no le llega a la página («Arrastrá acá los archivos del caso» no hacía nada). El único puerto es el **puente del chat**: 127.0.0.1, puerto elegido por el sistema, con clave al azar en `<datos de la app>/puente.json` (sólo lo lee el usuario); por ahí el conector del asistente (`Integraciones/mcp/`) le habla al mismo Motor y cada pedido llega a la pantalla como el evento `dentalcore-chat`. Si el Motor muere, los pedidos pendientes reciben las últimas líneas de stderr y el siguiente pedido levanta uno nuevo |
| Motor congelado | `Desktop/motor.spec` | PyInstaller en carpeta (arranca en un segundo). ~150 MB. Lleva las fuentes `.py` porque `caso.procedencia` guarda su sha256 |
| Biblioteca | recurso `coronas/` | El Motor la busca en `DENTALCORE_BIBLIOTECA` (`colocar_corona.BIBLIOTECA`) y la pantalla lee el mismo `coronas.json` de su paquete. Los instaladores de GitHub copian la libre (`Frontend/biblioteca-libre/`) a `Frontend/public/coronas/` ANTES de armar el front |
| Actualizaciones | `tauri-plugin-updater` en `main.rs`; `plugins.updater` en `tauri.conf.json` | Al abrir, la ventana busca `latest.json` en el último release publicado de GitHub; la pantalla pregunta por `motor://…/motor/version` y ofrece «Actualizar» (`features/comunidad/VersionNueva.tsx`), que baja el paquete, verifica la firma contra la clave pública de la configuración, lo instala y reabre. No se instala sola. La clave privada: `datasets/secretos/dentalcore-cad-actualizaciones.key` (local) y el secreto `TAURI_SIGNING_PRIVATE_KEY` del repositorio. Sin el secreto los instaladores salen igual, sin actualizaciones. Con el repositorio privado la búsqueda no encuentra nada (se registra y la app sigue) |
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

Pendiente: firma de código (Apple Developer ID US$ 99/año; certificado de Windows). Sin ella, Mac pide autorizarla en
Ajustes → Privacidad y seguridad la primera vez y Windows muestra SmartScreen; las actualizaciones automáticas no la necesitan (usan su propia
clave).

## Publicado (30/12/2026)

Repositorio público: `Alfredoprog/DentalCore-CAD`. Página: https://dentalcore.app/cad-dental. El viejo
(`Alfredoditullio/DentalCore-CAD`, archivado) quedó privado: no enlazarlo.

**Sacar una versión**: subir el número en `tauri.conf.json`, `Cargo.toml` y `Cargo.lock` de `Desktop/src-tauri` y en
`VERSION_CAD` (`ReportarCAD.tsx`); subir con `subir.sh cad`; etiqueta `vX.Y.Z` en el espejo. Sale un release borrador;
se escriben las notas, se prueba el `.dmg` y se publica. Los nombres de los instaladores no cambian entre versiones
(`DentalCore-CAD-Windows.exe`, `DentalCore-CAD-Mac.dmg`), así que los enlaces de la página y del README
(`releases/latest/download/…`) sirven siempre.

**Si GitHub no tiene Macs libres** (pasó con la 0.9.2: «The job was not acquired by Runner»), la mitad de Mac se arma en
una Mac con chip Apple: clon del espejo en la etiqueta, `Frontend/biblioteca-libre` copiada como `Frontend/public/coronas`,
`vite build`, el Motor en `Desktop/motor-dist/motor` y `tauri build --bundles dmg,app` con `createUpdaterArtifacts` y la
clave de actualizaciones en el entorno. La de Windows se baja del mismo flujo (`gh run download`) y `latest.json` se arma
con las dos firmas. En la 0.9.2 el Motor de Mac es el congelado por GitHub para la 0.9.1: sus fuentes no cambiaron.

La 0.9.1 no se publicó: su `.app` tenía la firma inválida («code has no resources but signature indicates they must be
present») y macOS la iba a dar por dañada. Desde la 0.9.2 va con firma *ad hoc* y el armado la verifica.

Falta:

1. Una persona usándola en una PC con Windows (abrir un caso real con el mouse).
2. Una actualización de punta a punta: recién se puede con la versión siguiente a la primera publicada.
