# Seguridad del desarrollo y de la cadena de suministro

El CAD abre escaneos de pacientes y arma archivos que se fabrican y se cementan. El riesgo más concreto no es un
atacante que apunte al CAD: es **un paquete de npm, PyPI o crates.io comprometido** que corre en la máquina de quien
programa (y ve sus claves, su correo y sus otros proyectos) o que termina adentro del instalador. Este documento dice
qué hace el repositorio contra eso y cómo hay que trabajar para que siga valiendo.

## Lo que el repositorio ya hace solo

| Capa | Dónde | Qué frena |
|---|---|---|
| npm sin scripts de instalación | `Frontend/.npmrc`, `npm ci --ignore-scripts` en todo el CI y en el contenedor | la vía de casi todo el malware de npm (`preinstall`/`postinstall`) |
| pip sólo con paquetes ya compilados | `--only-binary=:all:` en el CI, `PIP_ONLY_BINARY` en el contenedor | un `setup.py` que corre código al instalar |
| Revisor de dependencias | `.github/seguridad/revisar-dependencias.mjs` (corre en el CI y al preparar el contenedor) | un paquete que no viene del registro oficial, sin suma sha512, de git o de una url; un paquete **nuevo** con script de instalación; un crate que no es de crates.io; un requisito de Python sin versión exacta o con otro índice |
| Firmas del registro | `npm audit signatures` | un paquete alterado después de publicado |
| Espera antes de actualizar | `.github/dependabot.yml`: 7 días, y sólo versiones menores (un salto mayor se decide aparte) | las versiones con malware, que suelen retirarse en horas o días. Las actualizaciones de seguridad no esperan |
| Vulnerabilidades conocidas | `seguridad.yml` con OSV-Scanner, todas las semanas y con cada cambio de dependencias | las 661 dependencias (npm, Python completo con lo indirecto, Rust). Las aceptadas están en `.github/seguridad/osv-scanner.toml`, **cada una con motivo y vencimiento** |
| Secretos | `secretos.yml` con gitleaks sobre toda la historia, en cada subida | una clave que llegó a un commit (se revoca y se cambia: borrarla no alcanza) |
| Los propios workflows | `seguridad.yml` con zizmor | inyección por expresiones `${{ }}`, permisos de más, credenciales que quedan en el disco |
| Acciones fijadas | todo `uses:` con el commit completo, y sólo acciones de GitHub (`actions/*`, `github/codeql-action`) | una acción de terceros que cambia de dueño o de código bajo la misma etiqueta |
| Permisos mínimos | `permissions: {}` arriba y lo justo por trabajo; escribir sólo en `publicar` (instaladores), que no corre código del repo | que un paso comprometido pueda tocar el repositorio |
| Sin caché en los instaladores | `instaladores.yml` | una caché envenenada que termine adentro del instalador |
| Análisis del código propio | `codeql.yml` | se enciende solo cuando el repositorio sea público (en privado GitHub lo cobra) |
| Entorno aislado | `.devcontainer/` (probado en `entorno.yml`) | ver abajo |
| El Motor del modo desarrollo | `Frontend/vite/motor.ts` | una página web cualquiera mandándole órdenes al Motor por `localhost:5281` |

## Cómo se trabaja

- **Todo comando de npm, pip o cargo corre adentro del entorno aislado**, nunca en la máquina personal.
- **Una dependencia nueva es una decisión, no un comando.** Antes de sumarla:
  - mirar quién la publica, desde cuándo existe y cuántos la usan;
  - preferir la librería estándar o algo que ya está (`AI_CONTEXT.md`, orden de decisión);
  - instalarla con versión exacta (`save-exact`).

  Si el revisor dice que trae un script de instalación, se lee el script antes de sumarla a `CON_SCRIPT_REVISADOS`.
- **Las propuestas de Dependabot no se fusionan en GitHub.** El repositorio de trabajo es el local, y lo que sube
  por el espejo pisa a GitHub. Si el CI de la propuesta pasa, se aplica la misma versión en el entorno aislado
  (`npm install paquete@versión`, el `==` en `requisitos.txt` o `cargo update -p crate --precise versión`), se prueba
  y se sube.
- **Una excepción vencida no se renueva por costumbre.** Se vuelve a mirar si el motivo sigue valiendo. Lo normal es
  actualizar el paquete (así se fueron, el 15/12, las once de vite 5 y las tres de serde_json). Quedan las de crates
  que llegan indirectos (heapless por rstar, chrono por Tauri).
- **Nada de claves en el repositorio.** Si gitleaks encuentra una, se revoca en el servicio que la emitió.

## El entorno aislado

`.devcontainer/` arma un contenedor con estas versiones fijas, cada una bajada contra su suma publicada:
- Python 3.13;
- Node 22.23.1;
- Rust 1.93.1 con WebAssembly;
- wasm-bindgen-cli 0.2.100.

Adentro, el usuario `cad` no tiene `sudo`, y el contenedor corre sin privilegios extra (`--cap-drop=ALL`,
`no-new-privileges`). Lo único que ve de afuera es la carpeta del repositorio. Al crearlo, `preparar.sh`:
1. revisa las dependencias;
2. instala Python y npm sin ejecutar código de los paquetes;
3. arma el núcleo en WebAssembly.

Hay dos formas de abrirlo:

1. **GitHub Codespaces** (lo más aislado). Corre en una máquina de GitHub y en la computadora sólo queda el navegador.
   En el repositorio: **Code → Codespaces → Create codespace on main**. La pantalla del CAD queda en el puerto 5281,
   que Codespaces reenvía de forma privada. Las cuentas personales tienen horas gratis por mes; después se cobra.
2. **Otra computadora con Docker y VS Code** (extensión *Dev Containers*: «Reopen in Container»). Conviene una
   computadora que no tenga las claves del resto del trabajo. Si es la misma, hay que configurar el VS Code de esa
   máquina (no el del contenedor) así:

   ```json
   "dev.containers.copyGitConfig": false,
   "dev.containers.gitCredentialHelperConfigLocation": "none"
   ```

   Así no le pasa al contenedor las credenciales de git. Además, sin un `ssh-agent` con llaves cargadas mientras está
   abierto.

Para el Motor sobre escaneos reales, los archivos se copian adentro del contenedor. No se monta la carpeta de datos
entera.

## La cuenta de GitHub aparte

El repositorio vive en una cuenta dedicada sólo al CAD. Así una sesión robada de la cuenta personal, o una
aplicación autorizada ahí, no llega al CAD, y al revés. La configuración que va en esa cuenta:

**Cuenta**
- Correo propio, usado sólo para esto.
- Llave de acceso (*passkey*) o llave física como segundo factor, y los códigos de recuperación guardados fuera de la
  computadora.
- Ninguna aplicación OAuth ni GitHub App instalada que no haga falta.

**Repositorio → Settings → Actions → General**
- *Actions permissions*: la opción que permite elegir («Allow *cuenta*, and select non-*cuenta*, actions…») y
  marcar sólo **«Allow actions created by GitHub»**. Todos los workflows usan sólo esas.
- **«Require actions to be pinned to a full-length commit SHA»**.
- *Workflow permissions*: **«Read repository contents and packages permissions»**, y **apagado** «Allow GitHub
  Actions to create and approve pull requests».
- *Fork pull request workflows* (cuando sea público): pedir aprobación para todos los colaboradores externos.

**Repositorio → Settings → Advanced Security**
- *Dependabot alerts* y *Dependabot security updates*: encendidos (gratis también en privado).
- *Private vulnerability reporting*: encendido (es el canal de `SECURITY.md`).
- *Secret scanning* y *Push protection*: encendidos en cuanto sea público (en privado son pagos; mientras tanto está
  gitleaks).

**Repositorio → Settings → Rules** (en privado requieren plan pago; al hacerlo público, gratis)
- Un *ruleset* sobre `main`: sin *force push*, sin borrarla, y que pasen «Secretos» y «Seguridad».

**Acceso desde la computadora de trabajo**: una llave SSH sólo para esa máquina, o un token *fine-grained* limitado a
este único repositorio, con vencimiento. Nunca un token clásico con acceso a todo.

**Dónde está**: `Alfredoprog/DentalCore-CAD` desde el 15/12/2026. `subir.sh cad` sube con una llave de despliegue que
sirve sólo para ese repositorio (`~/.ssh/dentalcore_cad_deploy`, configurada sólo en `espejo-cad` con
`core.sshCommand`). La notebook no tiene ninguna otra llave en GitHub. La historia se subió limpia: los dos perfiles
de rendimiento con rutas de la máquina se borraron de todos los commits. El repositorio de la cuenta anterior se
archiva o se borra.
