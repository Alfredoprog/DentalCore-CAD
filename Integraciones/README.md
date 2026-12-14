# DentalCore CAD desde el chat

Prototipo para revisión con casos de prueba sin datos personales. Cada sesión abre
su propio proceso del Motor. No guarda cambios en el documento original. Los nombres y resultados llegan al cliente del chat.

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
- Para ChatGPT de escritorio, el ZIP contiene el plugin local para revisión y
  distribución. La publicación requiere autorización y revisión de OpenAI.
  El ZIP no instala una conexión en el navegador.
- En la conversación pedir «Usá DentalCore CAD y ejecutá probar_conexion».
  El ejemplo usa la pieza sintética 11. Para cambiar de documento pedir
  «Ejecutá elegir_caso» y seleccionarlo en el cuadro de diálogo del Mac.
  Solo usar una carpeta dedicada con datos de prueba. Cambiar de documento
  reinicia el Motor del conector y descarta su estado anterior. Reiniciar el
  conector vuelve a la demostración. No se cambia la ventana del CAD.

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

## Consultar la sesión web

Agregar DENTALCORE_PUERTO_CAD al entorno del cliente con el puerto local del CAD web
(por defecto 5281). consultar_sesion_web consulta las mallas y los márgenes del
Motor compartido por el servidor web. No identifica la pestaña ni la pieza
seleccionada. Guardar el documento antes de construir. El chat trabaja con su
propio Motor y no inserta objetos en la escena. La aplicación de escritorio
usa un protocolo interno y necesita un canal explícito para consultar su estado.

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
Se crea un caso sintético por proceso, sin conexión a la sesión web.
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
compara los ejecutables, inicia el servidor por stdio, enumera las herramientas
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
