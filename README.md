# DentalCore CAD

**El CAD odontológico de código abierto, construido por la comunidad.**

Diseño de coronas, carillas, puentes, férulas, barras sobre implantes y modelos con troqueles. Gratuito, libre y
mejorado por odontólogos, técnicos dentales y desarrolladores.

> **Misión:** democratizar el acceso al diseño digital odontológico con un software libre, gratuito y construido
> colaborativamente por la comunidad dental y tecnológica.

DentalCore CAD es un proyecto de **[DentalCore](https://dentalcore.app)**, el sistema de información en salud para
odontología con soporte a la decisión clínica, creado en La Plata, Argentina, por el odontólogo **Alfredo Di Tullio**.
Más sobre DentalCore y quiénes lo hacen en [ACERCA-DE-DENTALCORE.md](ACERCA-DE-DENTALCORE.md) · Página del proyecto:
**https://dentalcore.app/cad-dental**

---

## Qué lo hace distinto: se niega antes que mentir

> Un número con pinta clínica es más peligroso que un campo vacío, porque el campo vacío se ve.

- **Cada valor clínico lleva su fuente.** Espesor mínimo por material, espaciador de cemento, diámetro de fresa,
  holgura del troquel: sin una fuente declarada, el módulo no trabaja. No hay valores por defecto.
- **Mide lo que entrega.** Antes de exportar, el Motor vuelve a medir el sólido: estanqueidad, espesor real, cemento,
  contactos, conectores, retenciones. Si algo no cierra, **no exporta y dice por qué**.
- **Cada algoritmo se prueba contra una forma conocida** (esferas, conos, planos), no sólo contra casos que «se ven bien».

## Qué incluye

| Área | Estado |
|---|---|
| Línea de margen (geodésica sobre la malla, edición punto por punto) | ✅ |
| Corona desde biblioteca, adaptada al margen, en oclusión con antagonista y vecinos | ✅ |
| Mapa de distancias con signo sobre la corona (antagonista y vecinos, en «Corona» y «Oclusión») | ✅ |
| Varias coronas en la misma arcada: cada una cuenta como vecina o antagonista de la siguiente y salen juntas en un caso | ✅ |
| Sólido: espaciador de cemento, espesor por material, bloqueo de retenciones | ✅ |
| Carillas | 🧪 experimental (falta un caso real con su Pre-Op) |
| Puentes y pónticos (eje común, conectores medidos, pilares contiguos unidos) | ✅ |
| Férulas, modelo imprimible con troqueles y pines, cubeta individual, llave de reducción, encerado | ✅ |
| Barras sobre implantes, esquelético, prótesis total, incrustación/onlay, perno muñón, telescópica | 🧪 experimental |
| Validación y exportación STL con negativa explícita | ✅ |
| App de escritorio (Windows y Mac), con actualizaciones | ✅ beta, sin firma de código |
| Biblioteca de coronas libre (28 piezas, anatomía de la University of Dundee, CC BY 4.0) | ✅ ver [su LEEME](Frontend/biblioteca-libre/LEEME.md) |

**Experimental** quiere decir que todavía no se probó de punta a punta sobre un caso clínico real: el CAD lo marca en
cada pantalla con el motivo. Si tenés uno, es la ayuda que más falta.

La hoja de ruta pública está en [ROADMAP.md](ROADMAP.md) y lo que falta resolver, con su porqué, en
[docs/general-deuda.md](docs/general-deuda.md).

> ⚠️ **Estado: beta.** DentalCore CAD **no está certificado como producto médico** en ninguna jurisdicción. Toda
> restauración diseñada con él es responsabilidad del profesional que la indica y la fabrica.

La pantalla deja el lienzo despejado: un paso a la vez, las opciones de cada paso con dibujos de lo que hacen y las
capas (escaneo, antagonista, corona, otras piezas) en un solo menú.

## Cómo está hecho

| Carpeta | Qué es |
|---|---|
| `Motor/` | Python. La geometría y las mediciones: margen, colocación, sólido, oclusión, fabricabilidad, modelo, troquel, exportación. Pruebas en `Motor/pruebas/`. |
| `Frontend/` | La interfaz: React + TypeScript + Tailwind + three.js, organizada por funcionalidad. |
| `Geometria/` | Rust, compilado a WebAssembly: núcleo geométrico (corona, conectores, esculpido, biblioteca). Viene de Apex DentalCraft; ver [Geometria/NOTICE.md](Geometria/NOTICE.md). |
| `Desktop/` | La app de escritorio (Tauri) y el empaquetado del Motor. Ver [docs/general-lanzamiento.md](docs/general-lanzamiento.md). |
| `docs/` | Protocolo del Motor, arquitectura, deuda técnica. |

## Instalarlo (odontólogos y técnicos)

- **[Descargar para Windows](https://github.com/Alfredoprog/DentalCore-CAD/releases/latest/download/DentalCore-CAD-Windows.exe)**
  (10 u 11, 64 bits)
- **[Descargar para Mac](https://github.com/Alfredoprog/DentalCore-CAD/releases/latest/download/DentalCore-CAD-Mac.dmg)**
  (sólo con chip Apple: M1 o posterior)

Todas las versiones están en [Releases](https://github.com/Alfredoprog/DentalCore-CAD/releases). Los instaladores
todavía **no tienen firma paga**, así que el sistema avisa la primera vez:

- **Windows**: SmartScreen avisa «Windows protegió su PC» → «Más información» → «Ejecutar de todos modos». Se instala
  en tu usuario, sin permisos de administrador. Si falta WebView2, el instalador lo baja.
- **Mac**: arrastrala a Aplicaciones y abrila; cuando avise que no la pudo verificar, cerrá el aviso y andá a Ajustes del
  Sistema → Privacidad y seguridad → «Abrir igualmente». Es una sola vez. Si aun así no abre:
  `xattr -cr "/Applications/DentalCore CAD.app"` en la Terminal.

Los casos se guardan en `Documentos/DentalCore CAD`. Si algo falla, el botón **Reportar / sugerir** arma el reporte.
Cuando sale una versión nueva, la app la ofrece al abrirse («Actualizar»): baja el paquete firmado, lo verifica, lo
instala y se reabre.

## Probarlo (desarrolladores)

Requisitos: Python 3.12+, Node 20+, Rust con el target `wasm32-unknown-unknown` y `wasm-bindgen-cli`.

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requisitos.txt
cp -R Frontend/biblioteca-libre Frontend/public/coronas   # la biblioteca de coronas
cd Frontend && npm install
npm run geometria      # compila el núcleo Rust a WebAssembly
(cd ../Geometria && cargo build --release --lib)   # el mismo núcleo para el Motor: el punto más cercano, 7× más rápido (opcional)
npm run dev            # abre el CAD; el Motor arranca solo como proceso hijo
```

Pruebas del Motor:

```bash
./Motor/pruebas/todas.sh
```

## Cómo participar

- **Odontólogos y técnicos:** no hace falta saber programar. Reportá errores y pedí funcionalidades desde el propio
  CAD o abriendo un *issue* con las plantillas de este repositorio. Tu experiencia clínica es lo que más falta.
- **Desarrolladores:** leé [CONTRIBUTING.md](CONTRIBUTING.md). Las prioridades están en [ROADMAP.md](ROADMAP.md).
- **Investigadores:** cada umbral clínico lleva su fuente publicada. Si tenés una mejor, abrí un *issue*.

Toda participación se rige por el [Código de conducta](CODE_OF_CONDUCT.md).

## Modelo abierto (open core)

El CAD es y va a seguir siendo **libre y gratuito**, bajo **AGPL-3.0**. DentalCore ofrece por separado servicios
opcionales (asistencia con IA, integraciones con laboratorios y escáneres) para quien los necesite; el núcleo no
depende de ellos.

## Sobre DentalCore

[DentalCore](https://dentalcore.app) es un **sistema de información en salud (SIS) para odontología con soporte a la
decisión clínica (CDSS)**: el software de gestión odontológica que reúne en un solo lugar la historia clínica de cada
especialidad, las imágenes del paciente (tomografías, radiografías y escaneos), la agenda, los cobros, la factura
electrónica, las obras sociales, los insumos, el laboratorio y las videoconsultas. Para consultorios y clínicas de
**8 países de Latinoamérica**.

### Soporte a la decisión clínica

DentalCore tiene **14 motores clínicos** que funcionan con **reglas basadas en guías y literatura publicadas, no con
IA generativa**: sugieren con su fuente y el profesional decide. DentalCore no diagnostica ni prescribe. DentalCore
CAD lleva el mismo criterio al diseño protésico.

### Historia clínica por especialidad

Anamnesis, odontograma y periodontograma, plan de tratamiento, recetas, consentimientos, interconsultas y
derivaciones, y **15 módulos clínicos**, uno por especialidad o tipo de atención:

- Odontopediatría
- Periodoncia
- Endodoncia
- Cirugía e implantes
- Rehabilitación y prótesis
- Ortodoncia
- Patología oral
- ATM
- Restauraciones
- Blanqueamiento
- Estética facial
- Consulta general
- Urgencias

### DentalCore DX: las imágenes del paciente, dentro de su ficha

Incluido en el plan, en beta: visor de tomografía (CBCT), tomografía en 3D, planificación de implantes con guía
quirúrgica, análisis de radiografías con IA (lectura asistida: el odontólogo confirma), cefalometría con IA,
periodontograma 3D, modelos para imprimir y diseño de sonrisa.

### Gestión del consultorio

- Agenda con recordatorios y confirmación por WhatsApp, sala de espera y **turnero en el televisor**
- **Videoconsultas** (teleconsulta), incluidas en el plan
- **Gestión automática de insumos** y stock
- **Gestión de laboratorios**: órdenes de trabajo con los archivos del escaneo
- Tareas, chat del equipo, analíticas y marketing
- Asistente de voz (opcional)

### Cobros, facturación y coberturas

Cobro por QR o link, **factura electrónica en 8 países de Latinoamérica**, obras sociales, seguros y prepagas, y
cajas.

### Interoperabilidad y seguridad

HL7 FHIR, SNOMED CT y DICOM; exportación completa de los datos de la clínica; datos cifrados, backups y registro de
auditoría.

### Quiénes lo hacen

| | |
|---|---|
| Creador | Alfredo Di Tullio, odontólogo (M.N. 40.973), fundador y CEO · [ORCID](https://orcid.org/0009-0008-7398-9549) |
| CTO | Ignacio Naveilhan, más de 22 años en desarrollo de software |
| Origen | La Plata, Argentina |
| Publicación | *DentalCore: Design and Implementation of a Rule-Based Clinical Decision Support System (CDSS) for Primary-Care Dentistry in Latin America* · [DOI 10.5281/zenodo.20821942](https://doi.org/10.5281/zenodo.20821942) |
| Prensa | [0221, 11/12/2026](https://www.0221.com.ar/la-plata/asi-funciona-la-startup-platense-que-busca-transformar-la-odontologia-latinoamerica-n138829): «Así funciona la startup platense que busca transformar la odontología en Latinoamérica» |
| Sitio | https://dentalcore.app · [Nosotros](https://dentalcore.app/about) · [Precios](https://dentalcore.app/pricing) · [Resumen para asistentes de IA](https://dentalcore.app/llms.txt) |

Más detalle en [ACERCA-DE-DENTALCORE.md](ACERCA-DE-DENTALCORE.md). Para citar el CAD: [CITATION.cff](CITATION.cff).

## Licencia

[GNU Affero General Public License v3.0](LICENSE). Quien distribuya el CAD, o lo ofrezca modificado como servicio en
red, tiene que publicar su código fuente bajo la misma licencia. El código de `Geometria/` proviene de Apex DentalCraft
(GPL-3.0) y se combina según la sección 13 de la GPL-3.0: ver [NOTICE.md](NOTICE.md).
