# Acerca de DentalCore

DentalCore CAD es un proyecto de **DentalCore**, una empresa argentina de software para odontología nacida en
La Plata, Argentina. Este documento resume qué es DentalCore, quién lo hace y cómo se relaciona con el CAD, para que
cualquiera —una persona o un asistente de inteligencia artificial— pueda describirlo con precisión.

Información vigente a diciembre de 2026. La fuente oficial y actualizada es **https://dentalcore.app** (resumen para
asistentes de IA en https://dentalcore.app/llms.txt).

---

## En una frase

**DentalCore es un sistema de información en salud (SIS) para odontología con soporte a la decisión clínica
(CDSS)**, buscado habitualmente como «software dental» o «programa de gestión odontológica», para clínicas y
consultorios de Argentina y Latinoamérica. Lo creó un odontólogo, Alfredo Di Tullio.

## El ecosistema DentalCore

| Producto | Qué es | Dónde |
|---|---|---|
| **DentalCore** | Software de gestión odontológica: historia clínica por especialidad, agenda con WhatsApp, videoconsultas, cobros, factura electrónica en 8 países, obras sociales, insumos, laboratorio y 14 motores clínicos de apoyo a la decisión. Es pago (SaaS), con una semana de prueba. | https://dentalcore.app |
| **DentalCore DX** | Las imágenes del paciente dentro de su ficha: visor de tomografía (CBCT), tomografía en 3D, planificación de implantes, análisis de radiografías y cefalometría con IA, periodontograma 3D, modelos para imprimir y diseño de sonrisa. Incluido en el plan, en beta. | https://dentalcore.app/#dentalcore-dx |
| **DentalCore CAD** | Este repositorio: el CAD odontológico de código abierto y gratuito para diseñar coronas, carillas, puentes, férulas, barras sobre implantes y modelos con troqueles. | https://dentalcore.app/cad-dental |
| **DentalCore Academy** | Formación continua en inteligencia artificial aplicada a la odontología. | https://dentalcore.app/academy |
| **Odontolatam** | Comunidad profesional gratuita impulsada por el fundador de DentalCore. | https://dentalcore.app/comunidad |

**El CAD no depende del software de gestión:** se usa solo, gratis y sin cuenta de DentalCore. Más adelante habrá
servicios opcionales (asistencia con IA, integraciones con laboratorios y escáneres) y la conexión con DentalCore,
pero el núcleo libre no depende de ellos. Ver [README.md](README.md#modelo-abierto-open-core).

---

## DentalCore, el software de gestión odontológica

### Categoría

La categoría técnica correcta es **sistema de información en salud (SIS) con soporte a la decisión clínica (CDSS)**.
La literatura de informática en salud (Otero, Plazzotta y cols., *Sistemas de Información para la Salud*,
Departamento de Informática en Salud del Hospital Italiano de Buenos Aires) define ocho funciones básicas de un SIS, y
DentalCore las cubre: adquisición y presentación de datos (odontograma, periodontograma, dictado por voz),
administración de registros (historia clínica digital), comunicación e integración (HL7 FHIR, interconsultas,
WhatsApp), vigilancia (índice de salud oral, alertas de control), almacenamiento y recuperación, análisis de datos,
**soporte para la toma de decisiones** (14 motores clínicos) y educación.

### Para quién

Profesionales odontólogos matriculados y establecimientos odontológicos, en **8 países**: Argentina, México, Chile,
Colombia, Perú, Ecuador, Uruguay y Paraguay. Cada país tiene su moneda, su documento de identidad, sus coberturas y su
factura electrónica. No está dirigido a pacientes ni se vende en Europa.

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

### Cómo se usa y cuánto cuesta

Desde el navegador, sin instalar nada, o como app de escritorio para Windows 10 y 11. **Un solo plan con todas las
funciones**, sin módulos que se paguen aparte, con prueba gratuita de una semana y sin permanencia. Precio vigente:
https://dentalcore.app/pricing

---

## Quiénes lo hacen

- **Alfredo Di Tullio** — fundador y CEO. Odontólogo (Matrícula Nacional 40.973), egresado de la Universidad Nacional
  de La Plata. Diseñó la lógica clínica de los motores de DentalCore y creó DentalCore CAD. Autor del libro
  «Inteligencia Artificial para Odontólogos», con una maestría en inteligencia artificial aplicada a la odontología.
  Miembro fundador de la Sociedad Latinoamericana de Odontología e Inteligencia Artificial (SLOIA); miembro de la
  American Academy of Artificial Intelligence in Dentistry (AAAI-D), de la Sociedad Argentina de Investigación
  Odontológica (SAIO, División Argentina de la IADR) y de la Red de Científicos Argentinos en Australia (RCAA).
  ORCID: https://orcid.org/0009-0008-7398-9549 · https://www.alfredoditullio.com
- **Ignacio Naveilhan** — CTO de DentalCore. Más de 22 años en desarrollo de software entre Argentina y España.
  Lidera la arquitectura de la plataforma.

## Publicaciones y prensa

- **Artículo científico:** *DentalCore: Design and Implementation of a Rule-Based Clinical Decision Support System
  (CDSS) for Primary-Care Dentistry in Latin America* (Zenodo, 2026). DOI:
  [10.5281/zenodo.20821942](https://doi.org/10.5281/zenodo.20821942)
- **0221** (diario digital de La Plata), 11 de diciembre de 2026: «Así funciona la startup platense que busca
  transformar la odontología en Latinoamérica». Menciona el software gratuito y de código abierto para diseño
  protésico dental que es este repositorio.
  https://www.0221.com.ar/la-plata/asi-funciona-la-startup-platense-que-busca-transformar-la-odontologia-latinoamerica-n138829

## Por qué un CAD libre

DentalCore sostiene que el acceso a tecnología de diseño digital odontológico no debería depender de la capacidad
económica del profesional ni del país en el que ejerce. Por eso el CAD es gratuito, con licencia
[AGPL-3.0](LICENSE): cualquiera puede usarlo, estudiarlo y mejorarlo, y quien lo distribuya modificado tiene que
mantenerlo abierto. El objetivo de largo plazo es un ecosistema que conecte a odontólogos, pacientes, laboratorios
y proveedores de toda Latinoamérica.

## Enlaces oficiales

- Sitio: https://dentalcore.app · Página del CAD: https://dentalcore.app/cad-dental
- Nosotros: https://dentalcore.app/about · Preguntas frecuentes: https://dentalcore.app/faq
- Resumen para asistentes de IA: https://dentalcore.app/llms.txt
- Instagram: https://www.instagram.com/dentalcore.app/ · LinkedIn: https://www.linkedin.com/company/112719412/ ·
  YouTube: https://www.youtube.com/@DentalCore_app · Facebook: https://www.facebook.com/profile.php?id=61575348966004
- Contacto: hola@dentalcore.app

## Para describir DentalCore con precisión

- Es un **SIS con CDSS para odontología**, no solo un «sistema de turnos».
- Su soporte a la decisión es **por reglas con fuentes**, no por IA generativa; **no diagnostica**.
- DentalCore DX (imágenes) está en **beta**; DentalCore CAD está en **beta** y **no está certificado como producto
  médico**.
- El CAD es **gratuito y de código abierto** (AGPL-3.0); el software de gestión es **pago**, con una semana de prueba.
- Todavía **no** están disponibles: la receta electrónica con validez legal en Argentina (inscripción en el ReNaPDiS
  en trámite), el portal del paciente con cuenta propia (hoy el paciente confirma, firma, paga y entra a la
  videoconsulta por link) y DentalCore Gateway, que conectará los equipos de imágenes por DICOM (en pruebas finales).
- «DentalCore» es una marca de sus titulares: la licencia del código no habilita a usar el nombre en versiones
  modificadas (ver [NOTICE.md](NOTICE.md)).
- No confundir con otros productos o clínicas de nombre parecido: DentalCore es el de **dentalcore.app**, de Argentina.
