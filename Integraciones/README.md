# DentalCore CAD desde el chat

Prototipo para revisión con casos de prueba sin datos personales. Con la ventana de DentalCore CAD abierta,
el conector trabaja sobre el mismo Motor que la ventana y lo que pide el chat aparece en pantalla (ver «Con la
ventana abierta»). Sin ventana, cada sesión abre su propio proceso del Motor. No guarda cambios en el documento
original. Los nombres y resultados llegan al cliente del chat.

## Conexión de escritorio

Cada usuario inicia sesión en su asistente habitual. Los paquetes usan el Motor de
DentalCore CAD instalado en el equipo y se comunican
por stdio sin publicar puertos. En macOS se busca DentalCore CAD.app en Aplicaciones del sistema o del usuario.
En Windows se busca DentalCore CAD dentro de Program Files o LocalAppData.
Para otra ruta, DENTALCORE_RECURSOS debe apuntar a la carpeta que contiene
motor/ y coronas/.
Los archivos de cada compilación corresponden a la arquitectura del Mac que los generó.

- En Claude Desktop, abrir Configuración → Extensiones → Configuración avanzada
  → Instalar extensión y elegir el archivo .mcpb. Confirmar los permisos.
- ChatGPT (estado a diciembre de 2026, según la documentación de OpenAI):
  - En la web sólo se conectan servidores MCP remotos, por HTTPS, en modo desarrollador; OpenAI lo ofrece a
    Business y Enterprise/Edu. Un servidor local «no directamente»: hace falta el túnel de OpenAI (ver «túnel
    privado» abajo), que pide una cuenta de su plataforma y no sirve para distribuir a otros usuarios.
  - La app de escritorio arranca servidores locales por stdio, pero hay un error abierto (openai/codex#38162):
    los descubre y no se los pasa al chat. Hasta que lo arreglen, no es un camino confiable.
  - El ZIP es un paquete del estándar abierto Agent Plugins (el `mcp.json` adentro es la configuración stdio);
    sirve para los clientes que lo leen, no instala nada en el chat web.
- En la conversación pedir «Usá DentalCore CAD y ejecutá probar_conexion».
  El ejemplo usa la pieza sintética 11. Para cambiar de documento pedir
  «Ejecutá elegir_caso» y seleccionarlo en el cuadro de diálogo del Mac.
  Solo usar una carpeta dedicada con datos de prueba. Cambiar de documento
  reinicia el Motor del conector y descarta su estado anterior. Reiniciar el
  conector vuelve a la demostración. probar_conexion usa siempre el Motor propio del conector: no le carga nada
  a la ventana.

La carpeta seleccionada queda accesible para las herramientas durante la
sesión. El procesamiento geométrico es local. El asistente puede enviar
mensajes, nombres, rutas y mediciones a su proveedor. Revisar los permisos
y evitar información identificable.

## Crear paquetes para pruebas internas en macOS

Desde la raíz, con Python, Cargo y las dependencias de requisitos.txt instaladas,
ejecutar en el mismo entorno de compilación

```sh
python -m pip install mcp==1.30.0 pyinstaller==6.22.3
python Integraciones/empaquetar.py /tmp/dentalcore-paquetes
```

El script genera el binario de sólidos, el servidor y la demostración. No incluye
el Motor ni la biblioteca. Para distribución pública faltan firma con identidad de
desarrollador, notarización y pruebas en las aplicaciones finales. Mantener las
protecciones de macOS activas. El plugin de escritorio requiere aprobación
del proveedor. La versión web requiere otra vía de conexión.

## Instalación desde el código fuente

Desde la raíz del repositorio, con el entorno del Motor ya operativo, crear
otro entorno para el servidor MCP.

```sh
python3 -m venv Integraciones/mcp/.venv
Integraciones/mcp/.venv/bin/python -m pip install mcp==1.30.0
```

Configurar un cliente MCP con transporte stdio. Reemplazar las rutas por
rutas absolutas locales. Usar una carpeta dedicada y un documento de confianza
guardado por DentalCore CAD con las mallas originales y el margen revisado. El Motor
resuelve las referencias internas del documento con los permisos del usuario.

```json
{
  "mcpServers": {
    "dentalcore-cad": {
      "command": "/repo/Integraciones/mcp/.venv/bin/python",
      "args": ["/repo/Integraciones/mcp/dentalcore.py"],
      "env": {
        "DENTALCORE_PYTHON": "/repo/.venv/bin/python",
        "DENTALCORE_CASO": "/casos/demo",
        "DENTALCORE_DOCUMENTO": "caso.json"
      }
    }
  }
}
```

DENTALCORE_DOCUMENTO es opcional para consultar capacidades, catalogar la carpeta y
abrir una malla. Para cambiar de caso reiniciar el servidor. La biblioteca de
coronas debe estar disponible para el Motor local.

Con las mismas variables exportadas en la terminal, el argumento --http activa
Streamable HTTP en http://127.0.0.1:8000/mcp para pruebas locales. No exponer
este servicio sin autenticación. Un cliente alojado fuera del equipo necesita
un puente seguro o un servicio remoto autenticado, pendiente de implementación.

## Prueba desde el chat

1. «Consultá el caso guardado. Decime qué piezas tienen margen y qué mallas hay».
2. «Proponé una corona para la 11. Confirmo que la antagonista es inferior.
   Mostrame los avisos y la ruta del STL». Sustituir los valores por los del caso.
3. «Prepará la referencia para la carilla de la 21 con previo.stl».
4. Revisar el resultado en Blender. Instalar blender/dentalcore.py desde las preferencias
   de complementos y activar DentalCore CAD. En la vista 3D pulsar N, abrir DentalCore CAD e importar
   la ruta STL devuelta. Para volver, seleccionar solo mallas en modo Objeto y
   exportar a un archivo nuevo dentro del caso. Pedir al chat que lo abra con
   abrir_malla. Usar nombres de archivo sin repetir y mantener la escala de escena.
   La exportación aplica modificadores y usa coordenadas globales en milímetros.

Los STL temporales quedan en la carpeta indicada por capacidades. Copiar los
que se quieran conservar y eliminar la carpeta de esa sesión al terminar.

## Todo el CAD: `ayuda` y `operar`

Además de las herramientas de arriba, el chat tiene todas las operaciones del Motor (58 hoy) (márgenes, coronas, puentes,
férulas, barras, prótesis total, esqueléticos, cubetas, llaves, modelos, articulador, envío) con dos herramientas:

- `ayuda` (operación): qué hace, qué argumentos lee —obligatorios y opcionales, con lo que vale si falta— y su
  documentación. Sale del código del Motor y de `docs/general-protocolo.md`, no de una copia escrita en el conector:
  una operación nueva del Motor queda disponible en el chat sin tocar nada acá.
- `operar` (operación, argumentos): la ejecuta y devuelve lo que contesta el Motor, avisos incluidos. Las rutas de
  archivo tienen que estar en la carpeta del caso o en la salida del CAD (con `../` o absolutas afuera, se niega).
  Las listas largas de números (puntos, vértices) llegan resumidas; `completo=true` las devuelve enteras. Con la
  ventana abierta, lo que se puede mirar (una malla, una pieza, un margen) aparece en la pantalla.

`mirar` le muestra al asistente una imagen de lo que hay (escaneo, pieza, antagonista, márgenes en amarillo, lo que
queda detrás de una superficie apagado) desde «oclusal», «apical» —con los incisivos arriba— o cualquier dirección.
La pinta el Motor, sin perspectiva (`mm_por_px` vale en toda la imagen) y sin OpenGL: anda igual en la app congelada.
Es para que el asistente revise lo que hizo antes de contarlo; lo que decide son las medidas del CAD.

Las instrucciones que el conector le da al asistente al conectarse dicen las reglas: los avisos se muestran tal
cual, ninguna cota clínica se inventa (si falta la `fuente`, se le pregunta al odontólogo) y el resultado es una
propuesta para revisar, no una autorización para fabricar.

## Construir un sólido desde el chat

Con Rust y Cargo instalados, desde la raíz del repositorio ejecutar

```sh
cargo build --release --locked --manifest-path Integraciones/solidos/Cargo.toml
```

Si se usa otra carpeta de compilación, indicar la ruta absoluta al ejecutable
en DENTALCORE_SOLIDOS. El proceso MCP invoca el núcleo de geometría del repositorio.
La herramienta construir_solido recibe la pieza FDI, tipo (corona o carilla),
eje XYZ y cuatro medidas en mm (espaciador_mm, espacio_margen_mm, rampa_mm,
espesor_minimo_mm). El usuario debe proporcionar estos datos. El eje se expresa
en el marco del escaneo. Seleccionar una de las siguientes entradas.

- Para una pieza posicionada, indicar pieza_stl dentro de DENTALCORE_CASO, en el mismo
  marco que la arcada. Puede provenir de Blender. Esta opción tiene prioridad.
- Para una corona de biblioteca, indicar antagonista. Requiere la biblioteca local.
- Para una carilla, indicar preoperatorio para registrar el escaneo previo.

El Motor comprueba el margen y mide el sólido. Si rechaza la geometría se
devuelven avisos sin ofrecer el STL como resultado aprobado. Inspeccionar la
auditoría incluso si el Motor aprueba. No se calcula ajuste oclusal, compensación
de fresa ni validación de material. Usar solo para pruebas técnicas.
proponer_corona y preparar_carilla siguen produciendo referencias intermedias.

## Con la ventana abierta

La app de escritorio (y `npm run dev` en desarrollo) deja en la carpeta de datos de la app un `puente.json` con
una dirección de 127.0.0.1 y una clave al azar que cambia en cada arranque; sólo el usuario puede leerlo. El
conector lo lee (`mcp/ventana.py`) y manda cada pedido al Motor de la ventana:

- el asistente ve lo que el odontólogo abrió en la pantalla (`capacidades`: mallas y márgenes cargados);
- lo que diseña aparece en la ventana, en «Lo que pidió el asistente» (`?pantalla=chat`): cada pedido con los
  avisos del Motor tal cual, y el último resultado en 3D (la malla, la pieza sobre su escaneo, o el margen con sus
  anclajes). La ventana se pasa sola a esa pantalla cuando llega
  algo para mirar; una consulta no le cambia la pantalla a quien está trabajando.

Sin la clave el puente no atiende, y un pedido con `Origin` (de una página web) se rechaza aunque la traiga. Si la
app se cerró de golpe y dejó el archivo, el conector ve que ese proceso ya no existe (macOS y Linux) o que nadie
atiende en esa dirección, y no lo usa. Si la ventana se cierra a mitad de la sesión, el conector vuelve a su propio Motor, que no tiene lo que estaba cargado
en la ventana. `DENTALCORE_SIN_VENTANA=1` ignora la ventana (lo usan las pruebas y la demostración aislada).

Carpetas de datos: macOS `~/Library/Application Support/app.dentalcore.cad`, Windows
`%APPDATA%\app.dentalcore.cad`, Linux `~/.local/share/app.dentalcore.cad`.

## Prueba reproducible

Con el binario compilado, usar un entorno de prueba que tenga instalados
requisitos.txt y mcp==1.30.0. Ejecutar desde la raíz del repositorio

```sh
python Integraciones/prueba.py
```

La prueba genera una preparación y una superficie de referencia por tipo,
llama por stdio al MCP con el Motor real y verifica el STL con una segunda
lectura. No utiliza datos de pacientes, biblioteca ni registro preoperatorio.

## Demostración aislada

Con los requisitos de la prueba instalados, registrar en el cliente MCP local
el intérprete de ese entorno como comando y las rutas absolutas de
Integraciones/demo.py y el argumento corona (o carilla) como argumentos.
Se crea un caso sintético por proceso, sin conexión a la ventana.
La demostración usa la pieza 11 y pieza.stl. Las medidas del ensayo están en
prueba.py y solo corresponden a esta geometría.

Para probar por túnel privado, configurar la variable DENTALCORE_TUNEL con la ruta
al cliente de túnel, DENTALCORE_PYTHON con el intérprete de prueba, DENTALCORE_TUNEL_ID con
el identificador asignado y CONTROL_PLANE_API_KEY mediante un gestor de secretos.
Usar la ruta estándar de compilación para el binario de sólidos.
Ejecutar Integraciones/tunel.sh iniciar una sola vez. Para reconectar, ejecutar
Integraciones/tunel.sh sin argumentos. Seleccionar el túnel en el cliente remoto.
Mantener el proceso abierto mientras dure la prueba. Limitar el acceso al
usuario de prueba. No compartir este perfil entre usuarios ni usar datos reales.

## Verificar y firmar

Ejecutar python Integraciones/verificar_paquetes.py PAQUETES RECURSOS con
una carpeta de salida limpia y el directorio de recursos del CAD. La prueba
compara los ejecutables, inicia el servidor por stdio, verifica que se anuncien ayuda, operar, mirar, elegir_caso y probar_conexion
y comprueba que el Motor aprueba un sólido sintético cerrado. No comprueba el
inicio de sesión ni la ejecución del chat en los clientes.

En macOS definir DENTALCORE_FIRMA_MAC con la identidad Developer ID Application
antes de compilar. El ejecutable compartido por ambos paquetes se firma durante
la compilación. Para enviar el ZIP a Apple configurar DENTALCORE_PERFIL_MAC
con el nombre del perfil de notarytool guardado en el llavero y ejecutar
Integraciones/notarizar.sh con la ruta del ZIP. El script exige una respuesta
Accepted. La firma del ejecutable y la firma de la extensión son independientes.

## Windows x64

Desde PowerShell en la raíz del repositorio, con Python 3.13, Rust estable y
las herramientas de C++ instaladas, ejecutar .\Integraciones\windows.ps1.
El script compila el Motor y las extensiones, verifica el ejemplo y muestra
el directorio temporal de salida. Requiere conexión para instalar dependencias.
Los ejecutables de prueba se generan sin firma de distribución.
