/**
 * El contenido del manual «Introducción a la odontología digital». Cada número clínico lleva su fuente `[n]`, con el
 * número de `REFERENCIAS` (relevamiento del 12/12/2026: revisiones y ensayos 2019–2026, la mayoría de acceso abierto).
 * Donde la literatura no se pone de acuerdo, se dice; donde no hay dato publicado, también. El manual explica; las
 * cotas que usa el diseño las declara quien diseña, con su fuente, en cada pantalla.
 */
import type { Interactivo, Pregunta } from './Interactivos';

export type Bloque =
    | { tipo: 'texto'; titulo?: string; parrafos: string[] }
    | { tipo: 'interactivo'; id: Interactivo }
    | { tipo: 'conceptos'; items: [string, string][] }
    | { tipo: 'nota'; tono: 'dato' | 'cuidado'; texto: string };

export interface Capitulo {
    id: string;
    /** Clips del recorrido (public/tour) que muestran esto hecho en el programa. */
    videos?: { src: string; titulo: string }[];
    titulo: string;
    icono: string;
    minutos?: number;
    resumen: string;
    bloques: Bloque[];
    /** la pantalla del programa donde se practica (`null` = el diseño de coronas) */
    practicar?: { pantalla: string | null; texto: string };
    preguntas: Pregunta[];
}

export interface Referencia { n: number; cita: string; url?: string; abierto?: boolean }

export const CAPITULOS: Capitulo[] = [
    // ── 1 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'flujo', titulo: 'El trabajo digital, de punta a punta', icono: 'route', minutos: 8,
        videos: [{ src: 'tour/caso-subir.mp4', titulo: 'Subir los escaneos de un caso' }, { src: 'tour/inicio-trabajos.mp4', titulo: 'Elegir el tipo de trabajo' }],
        resumen: 'Qué es un flujo digital, en qué se diferencia del híbrido y qué dice la evidencia sobre tiempo, costo y ajuste.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'Una corona hecha «en digital» recorre cinco etapas: se **escanea** la boca (o un modelo), el escaneo se guarda como **archivo**, se **diseña** la pieza en un programa CAD (diseño asistido por computadora), se **fabrica** con una máquina CAM (fabricación asistida por computadora) y se **prueba y cementa** en la boca.',
                'Cuando las cinco etapas son digitales, sin ningún modelo de yeso en el medio, se habla de **flujo completamente digital**. Hoy lo más común es el **flujo híbrido**: impresión convencional o modelo de yeso escaneado, y después diseño y fabricación por computadora [1].',
            ] },
            { tipo: 'interactivo', id: 'flujo' },
            { tipo: 'texto', titulo: 'Qué se gana', parrafos: [
                'En los ensayos clínicos reunidos por una revisión sistemática (16 ensayos, 440 pacientes), el tiempo del técnico para una corona sobre implante bajó de 260 ± 26 a 29 ± 9 minutos en un estudio, y de 218 ± 31 a 131 ± 31 en otro; un estudio informó 277 € contra 392 €. El ajuste marginal, en general, no cambió entre un flujo y otro [1].',
                'El escaneo intraoral fue más rápido que la impresión convencional, en cuadrante y en arcada completa, con dientes y con implantes, y los pacientes en general lo prefirieron [2]. En rehabilitaciones de arcada completa de desdentados, el flujo digital ahorró entre 27 % y 75 % del tiempo y entre 9 % y 39 % del costo [3].',
            ] },
            { tipo: 'nota', tono: 'cuidado', texto: 'La evidencia clínica más firme es para **coronas unitarias monolíticas** (sobre todo sobre implante, en el sector posterior). Para puentes de varias piezas hay muy pocos ensayos [1], y en desdentados la mucosa móvil todavía se registra mejor con métodos convencionales [3].' },
            { tipo: 'texto', titulo: 'El error se acumula', parrafos: [
                'Cada etapa hereda el error de la anterior. Una revisión sobre rehabilitaciones completas lo describe como una «bola de nieve»: una desviación chica en el escaneo o la planificación queda como base y se agranda en el diseño y la fabricación. Por eso recomienda cuidar las primeras etapas y verificar en físico antes de la fabricación final [4].',
                'Ese es el motivo por el que este programa **mide** en cada paso (el margen, el espesor, los contactos, lo que la fresa no alcanza) y lo muestra, en vez de dar todo por bueno.',
            ] },
            { tipo: 'conceptos', items: [
                ['CAD', 'Diseño asistido por computadora: el programa donde se dibuja la pieza.'],
                ['CAM', 'Fabricación asistida por computadora: la fresadora o la impresora y el programa que la maneja.'],
                ['Sistema abierto', 'El escáner exporta en un formato estándar y el archivo se puede abrir en cualquier programa. Los 21 escáneres intraorales más usados lo permiten [5].'],
                ['Flujo híbrido', 'Mezcla etapas analógicas (impresión, yeso) con digitales (diseño, fabricación) [1].'],
            ] },
        ],
        practicar: { pantalla: null, texto: 'Abrí el diseño de coronas y mirá los pasos en la barra de arriba: son las etapas de este capítulo.' },
        preguntas: [
            { texto: '¿Qué distingue a un flujo completamente digital?', opciones: ['Que la corona se fresa', 'Que no hay ningún modelo físico entre el escaneo y la boca', 'Que el diseño lo hace una IA'], correcta: 1,
              porque: 'Fresar también se hace en el flujo híbrido. Lo que define al completamente digital es que escaneo, diseño y fabricación ocurren sin modelo físico [1].' },
            { texto: 'Una desviación chica en el escaneo…', opciones: ['Se corrige sola en el diseño', 'Se arrastra y puede agrandarse en las etapas siguientes', 'Sólo importa en implantes'], correcta: 1,
              porque: 'Cada etapa hereda el error de la anterior; por eso se cuidan y verifican las primeras [4].' },
            { texto: '¿Para qué tipo de trabajo es más sólida la evidencia del flujo digital?', opciones: ['Puentes largos', 'Coronas unitarias monolíticas', 'Prótesis completas'], correcta: 1,
              porque: 'La revisión de ensayos clínicos la apoya sobre todo para coronas unitarias; para puentes de varias piezas casi no hay ensayos [1].' },
        ],
    },
    // ── 2 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'escaneo', titulo: 'El escaneo: veracidad y precisión', icono: 'barcode_scanner', minutos: 10,
        videos: [{ src: 'tour/caso-3d.mp4', titulo: 'Moverse alrededor del escaneo' }, { src: 'tour/herramientas.mp4', titulo: 'Medir, cortar y limpiar el escaneo' }],
        resumen: 'Qué significa que un escaneo sea «exacto», qué lo empeora y cómo se hace mejor.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'La **exactitud** de un escaneo tiene dos partes, según la norma ISO 5725: la **veracidad** es cuánto se parece el escaneo a la forma real; la **precisión** es cuánto se parecen entre sí varios escaneos del mismo objeto [6]. Un escáner puede ser muy preciso (repite siempre lo mismo) y poco veraz (siempre corrido para el mismo lado).',
                'Probalo en la diana: cada punto es un escaneo, el centro es la forma real.',
            ] },
            { tipo: 'interactivo', id: 'diana' },
            { tipo: 'texto', titulo: 'Arcada corta y arcada completa', parrafos: [
                'En pacientes, una revisión con metaanálisis no encontró diferencias entre el escaneo y el alginato en medidas de la arcada; la desviación 3D entre los dos fue de 0,09 mm [7]. En un modelo de referencia, el escaneo de arco parcial anduvo muy bien, y la arcada completa resultó más exigente: veracidad de 16,3 µm con impresión convencional y de hasta 89,8 µm según el escáner [8].',
                'En arcadas dentadas completas la exactitud actual se considera clínicamente aceptable; en arcadas completas **con implantes** todavía es limitada [5], y los estudios no coinciden entre sí [9].',
            ] },
            { tipo: 'texto', titulo: 'Qué lo empeora y cómo hacerlo mejor', parrafos: [
                'La **humedad** empeora el escaneo, sobre todo en fisuras, zonas entre dientes y márgenes; secar con aire reduce el error [10]. Un recorrido que empieza por oclusal fue más preciso que uno en «S», y escanear muy rápido redujo la exactitud [10, 6]. No calibrar el escáner también la reduce [6].',
                'Con el **margen subgingival** y sin hilo retractor, el error en el margen pasó de unos 20–30 µm a nivel de la encía a más de 200 µm con el margen 1 mm por debajo; con hilo quedó por debajo de 100 µm a todas las profundidades [11].',
                'Para la **mordida** (las dos arcadas juntas), conviene registrarla de los dos lados: en arcada completa, al menos 4 dientes posteriores de cada lado, o los dos lados más 2 dientes de adelante [12].',
            ] },
            { tipo: 'nota', tono: 'dato', texto: 'La **luz del consultorio** es tema discutido: un estudio clínico midió hasta 43 % menos exactitud al cambiar la iluminación y otro encontró un efecto mínimo [6]. Lo que sí coincide es que la luz óptima depende del escáner [10].' },
            { tipo: 'texto', titulo: 'El escáner de laboratorio', parrafos: [
                'El escáner de mesa (de laboratorio) escanea modelos o impresiones. En un estudio in vitro, los de mesa tuvieron veracidades de 0 a 14,9 µm y los intraorales de 17,3 a 58,5 µm [14]. Para medidas de una pieza no se encontraron diferencias entre los dos tipos [15].',
            ] },
        ],
        practicar: { pantalla: null, texto: 'Abrí un escaneo tuyo (o pedile uno al laboratorio) y giralo: buscá zonas con agujeros o reflejos, donde el escáner no llegó.' },
        preguntas: [
            { texto: 'Diez escaneos salen casi idénticos entre sí, pero todos corridos 0,1 mm de la forma real. Son…', opciones: ['Precisos y poco veraces', 'Veraces y poco precisos', 'Veraces y precisos'], correcta: 0,
              porque: 'Precisión es repetirse; veracidad es acertar a la forma real [6].' },
            { texto: '¿Qué hizo más por el margen subgingival en el estudio in vitro?', opciones: ['Escanear más rápido', 'El hilo retractor', 'Cambiar la luz'], correcta: 1,
              porque: 'Con hilo, el error quedó bajo 100 µm a todas las profundidades; sin hilo superó los 200 µm a 1 mm [11].' },
            { texto: '¿Dónde es todavía limitada la exactitud del escaneo intraoral?', opciones: ['Coronas unitarias', 'Arcadas completas con implantes', 'Cuadrantes dentados'], correcta: 1,
              porque: 'En arcadas completas con implantes la exactitud es limitada y los estudios no coinciden [5, 9].' },
        ],
    },
    // ── 3 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'archivos', titulo: 'Los archivos: STL, PLY, OBJ', icono: 'description', minutos: 5,
        videos: [{ src: 'tour/caso-subir.mp4', titulo: 'Qué archivos se cargan y cómo' }],
        resumen: 'Qué hay adentro de un escaneo y por qué el formato importa.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'Un escaneo no es una foto: es una **malla**, miles de triángulos chiquitos pegados por los bordes que forman la superficie. El formato **STL** guarda sólo esos triángulos y es el más usado; **OBJ** y **PLY** pueden guardar además el color y la textura [5].',
                'En una comparación de 1800 escaneos, pasar de STL a PLY achicó el archivo a la mitad (50–62 % menos sin color) sin perder geometría [17]. El color de los escáneres se exporta en PLY, OBJ o VRML, y el STL se superpone a la tomografía (DICOM) para planificar implantes [16].',
            ] },
            { tipo: 'conceptos', items: [
                ['Malla', 'La superficie hecha de triángulos. Cuantos más triángulos, más detalle y más pesado el archivo.'],
                ['Estanca', 'Una malla cerrada, sin agujeros: tiene adentro y afuera. Es lo que una impresora o una fresadora necesita para saber qué es material.'],
                ['STL', 'Sólo triángulos, sin color. El estándar para fabricar [5].'],
                ['PLY / OBJ', 'Triángulos con color o textura [5, 16].'],
                ['DICOM', 'El formato de la tomografía. Puede llevar adentro un STL u OBJ asociado al paciente [18].'],
            ] },
            { tipo: 'nota', tono: 'dato', texto: 'En este programa, el paso «Enviar» es un portón: si algo no aprueba (por ejemplo, la unión de un puente que no quedó estanca), no sale el STL. Una fresadora no sabe qué hacer con una malla rota.' },
        ],
        practicar: { pantalla: null, texto: 'En el diseño, abrí un STL de tu computadora (tuyo o uno que te pase el laboratorio).' },
        preguntas: [
            { texto: '¿Qué formato elegirías si necesitás el color del escaneo?', opciones: ['STL', 'PLY u OBJ', 'Cualquiera, todos lo guardan'], correcta: 1,
              porque: 'El STL no guarda color; PLY y OBJ sí [5, 16].' },
            { texto: '¿Por qué una pieza para fabricar tiene que ser «estanca»?', opciones: ['Para que pese menos', 'Para que la máquina sepa qué es adentro (material) y qué es afuera', 'Por una norma de color'], correcta: 1,
              porque: 'Una malla con agujeros no define un volumen: la máquina no puede saber dónde va material.' },
        ],
    },
    // ── 4 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'pieza', titulo: 'La pieza: forma y biblioteca', icono: 'dentistry', minutos: 6,
        videos: [{ src: 'tour/corona.mp4', titulo: 'Elegir pieza, forma y giro' }],
        resumen: 'De dónde sale la forma de una corona y cómo leer un diente en 3D.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'Nadie dibuja una corona desde cero. Los programas CAD parten de una **biblioteca**: un diente modelado para cada pieza, que se coloca sobre la preparación y se adapta al margen, a los vecinos y al antagonista.',
                'La biblioteca de este programa tiene las 32 piezas en **nueve formas**. Elegí una pieza y mirála desde los tres lados: **vestibular** (lo que se ve al sonreír), **oclusal** (la cara que muerde) y **mesial** (la que mira hacia la línea media).',
            ] },
            { tipo: 'interactivo', id: 'visor' },
            { tipo: 'texto', titulo: 'Cómo se nombran las piezas', parrafos: [
                'Se usa la numeración de dos dígitos: el primero es el cuadrante (1 superior derecho, 2 superior izquierdo, 3 inferior izquierdo, 4 inferior derecho, mirando al paciente de frente) y el segundo la pieza, contando desde la línea media. La 11 es el incisivo central superior derecho; la 36, el primer molar inferior izquierdo.',
            ] },
            { tipo: 'nota', tono: 'dato', texto: 'El diseño asistido por inteligencia artificial ya logra ajustes comparables al CAD convencional en estudios de laboratorio, aunque la exactitud de los contactos varía según el modelo [33]. Este programa trabaja con biblioteca y reglas geométricas medidas.' },
        ],
        practicar: { pantalla: 'encerado', texto: 'Abrí el encerado, elegí una forma y poné un diente de biblioteca sobre la arcada.' },
        preguntas: [
            { texto: '¿Qué pieza es la 36?', opciones: ['Canino superior derecho', 'Primer molar inferior izquierdo', 'Segundo premolar inferior derecho'], correcta: 1,
              porque: 'Cuadrante 3 = inferior izquierdo; 6 = primer molar.' },
            { texto: 'La cara que muerde es la…', opciones: ['Vestibular', 'Mesial', 'Oclusal'], correcta: 2,
              porque: 'Oclusal es la cara de masticación; vestibular mira a los labios y mejillas; mesial, a la línea media.' },
        ],
    },
    // ── 5 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'diseno', titulo: 'Diseñar una corona', icono: 'design_services', minutos: 16,
        videos: [{ src: 'tour/margen.mp4', titulo: 'Marcar el margen' }, { src: 'tour/incrustacion-margen.mp4', titulo: 'Incrustación: el margen' }, { src: 'tour/corona.mp4', titulo: 'La corona de biblioteca' }, { src: 'tour/oclusion.mp4', titulo: 'Ajustar los contactos' }, { src: 'tour/solido-inspeccion.mp4', titulo: 'Inspeccionar el espesor' }, { src: 'tour/perno-munon.mp4', titulo: 'Perno muñón' }, { src: 'tour/telescopica.mp4', titulo: 'Corona telescópica' }],
        resumen: 'Margen, eje de inserción, espacio para el cemento, contactos y oclusión: qué es cada cosa y qué se sabe.',
        bloques: [
            { tipo: 'texto', titulo: 'El margen', parrafos: [
                'El **margen** (o línea de terminación) es el borde de la preparación donde va a terminar la corona. Es lo más importante del diseño: si está mal marcado, la corona no cierra.',
                'En coronas provisorias impresas, marcar el margen en modo automático dio desajustes mayores que el modo semiautomático (el programa propone y la persona corrige), aunque todos quedaron por debajo de 120 µm. Los autores sugieren automático para provisorios inmediatos y semiautomático para coronas de largo plazo [22].',
            ] },
            { tipo: 'texto', titulo: 'Si es una incrustación', parrafos: [
                'En una **incrustación** (inlay) no hay muñón: el diente conserva su forma y tiene una **cavidad** tallada. El margen es el **borde de esa cavidad**, y puede pasar entero por la cara oclusal. Un estudio de 2026 sobre incrustaciones cerámicas fresadas usó cavidades Clase I de 2,0 mm de ancho y 2,0 mm de profundidad, con paredes que se abren entre 6 y 10° [68]: es la cavidad del video.',
            ] },
            { tipo: 'texto', titulo: 'El eje de inserción', parrafos: [
                'Es la dirección en la que la corona entra en la preparación. Las zonas que quedan «escondidas» respecto de ese eje (retenciones) se rellenan en el diseño, porque si no la corona no entra. No encontramos una revisión reciente con números para este paso: se decide mirando la preparación.',
            ] },
            { tipo: 'texto', titulo: 'El espacio para el cemento', parrafos: [
                'Entre la corona y la preparación se deja un espacio (espaciador) donde va el cemento. En los estudios reunidos por un metaanálisis se usaron de 0 a 120 µm, con un promedio de 67,8 µm; el ajuste final promedio fue de unos 106 µm en el margen y 139 µm adentro [19].',
                'Lo interesante: **el espacio que se pone en el programa, solo, no predice el ajuste final**. Influyen el material, la exactitud de la máquina, la contracción del sinterizado, el escáner y el cementado [19]. El fresado, además, no reproduce bien el espacio planificado [20], y distintos programas generan el mismo valor con errores de unos pocos micrones [21].',
            ] },
            { tipo: 'nota', tono: 'cuidado', texto: '¿Cuánto desajuste se acepta? El umbral clásico es 120 µm (McLean, 1971); propuestas más recientes lo bajan a 100, 90 o 75 µm, **sin consenso**, y para el ajuste interno no hay umbral aceptado [19]. Por eso este programa pide que quien diseña declare el espaciador **con su fuente**: sin fuente, no trabaja.' },
            { tipo: 'texto', titulo: 'Contactos y oclusión', parrafos: [
                'La corona tiene que **tocar** a los vecinos (contacto proximal) y al antagonista, sin meterse en ellos. El articulador virtual reproduce bien la oclusión estática (los dientes cerrados), pero los movimientos (oclusión dinámica) todavía son menos exactos que en el articulador físico [32].',
                'Si el paciente tiene un **registro del movimiento real** de la mandíbula (un registrador que graba la posición cuadro por cuadro), en «Oclusión» → «Contra los movimientos» se carga ese archivo en lugar de las trayectorias del articulador: una fila por cuadro con el tiempo y la matriz de la mandíbula, en las coordenadas del escaneo. El programa lo refiere a la céntrica, niega un archivo que no sea un movimiento rígido, ajusta la corona en cada cuadro y vuelve a recorrer el registro con la corona ya ajustada. Si en algún cuadro los dientes del propio escaneo se meten unos en otros, avisa: el registro no corresponde a ese escaneo.',
            ] },
            { tipo: 'texto', titulo: 'Retocar a mano: los pinceles', parrafos: [
                'Lo que la propuesta no deja como se quiere se retoca con los pinceles de «Esculpir», como la cera: **Agregar** y **Quitar** suman o sacan material bajo el cursor, **Suavizar** empareja, **Aplanar** lleva la zona al plano promedio del pincel sin pasarlo (nivela una faceta, un contacto o una cúspide alta de una vez), **Rellenar** llena una muesca o un hueco hasta el plano del borde sano que lo rodea, **Cuchillo** talla un surco en V (fisuras, surcos; con radio chico), **Morph** agarra y arrastra, **Pintar y tirar** deja pintar en verde lo que se mueve (y en rojo lo que no) y tirar de eso con una banda elástica que acompaña en degradé, y **Mover** corre la pieza entera. Quitar, Aplanar y Cuchillo no bajan del piso del intradós: el pincel se frena antes.',
                'Con «Dejar fijo» las **puntas de las cúspides** (lo más alto de cada cúspide sobre el eje de inserción) y el **ecuador** (la línea de mayor contorno) quedan pintadas de ámbar y ni el pincel ni el morph las mueven: sirve para retocar una vertiente sin perder la altura de la cúspide o el contorno. En «Zonas», **Abrasión** aplana las puntas de las cúspides en facetas (en los anteriores, todo el borde incisal), los mm que se pidan, como el desgaste. En «Pintar y tirar», lo pintado **Elástico** (amarillo) reemplaza a la banda automática. **Recortar contra vecinos y antagonista** saca lo que quedó más cerca que las distancias del paso Oclusión (o metido en ellos) hasta esa distancia, sin tocar el margen ni bajar del espesor mínimo: después de agregar material, deja los contactos como estaban pedidos. **Disco** es un plano de corte que se coloca con un clic sobre la cara (la proximal, por ejemplo) y se regula en profundidad, inclinación y radio, sin bajar del espesor mínimo. **Subdividir** pone más triángulos bajo el pincel sin cambiar la forma, para agregar o tallar mucho en un lugar sin que quede facetado. Atajos: **Shift** invierte (Agregar ↔ Quitar, Suavizar → Aplanar; en el morph tira sólo por la normal), **Ctrl** con Agregar subdivide a la vez, **Shift + rueda** cambia el radio, **Ctrl+Z / Ctrl+Y** deshacen y rehacen.',
            ] },
            { tipo: 'texto', titulo: 'Si el diente tiene conducto: el perno muñón', parrafos: [
                'A un diente con **tratamiento de conducto** al que le queda poca corona se le hace un **perno muñón**: una sola pieza (colada o fresada) que entra en el conducto, por donde retiene, y arma arriba el **muñón** sobre el que va la corona. El programa la arma desde el escaneo del conducto (del modelo o de la impresión): el perno es el conducto menos el cemento, y el muñón, la preparación que falta, adentro del margen.',
                'Tres reglas de la literatura que el programa controla, con la fuente que declares: el perno al menos tan largo como la corona clínica; **4 mm o más de obturación** entre la punta del perno y el ápice (el sellado apical, que se mide en la radiografía); y una **férula** de 1,5 a 2 mm de diente sano arriba del margen, pareja alrededor: una férula que existe sólo de un lado protege menos [80], [81].',
                'La férula se mide alrededor del diente, cada 10°: lo que importa es el sector más bajo. Si no llega, la decisión es clínica (alargar la corona clínica o extruir el diente), no del diseño.',
            ] },
            { tipo: 'texto', titulo: 'Si el diente sostiene una removible: la corona telescópica', parrafos: [
                'Una **corona telescópica** (o doble corona) son dos coronas, una dentro de la otra. La **primaria** se cementa en el muñón; la **secundaria** va dentro de la prótesis removible y entra encima por fricción. Así la prótesis se saca para limpiarla y, puesta, queda firme.',
                'Lo que más decide cuánto retiene es la **conicidad** de la pared de la primaria, y depende del material: en una revisión de estudios de laboratorio con coronas hechas por CAD/CAM, el titanio retuvo lo recomendado con 6° por pared, la zirconia con 4° y el PEEK con 0 a 1°; y hizo falta al menos 1 a 2° para retener [82]. Esa revisión también encontró que se suele dejar el espacio entre las dos coronas en 0 en el margen, unos 30 µm en la pared y 50 µm arriba, y que la secundaria más usada tenía 0,4 mm de espesor [82].',
                'Las paredes «paralelas o casi» (0 a 2°) son las más comunes; en un estudio con coronas fresadas se usó 1°, un espacio de 20 µm y 0,3 mm de pared en las dos coronas [83]. El programa no elige: vos declarás la conicidad, los espacios y los espesores con su fuente, y él mide lo que armó.',
                'Si la removible lleva **varias telescópicas**, todas tienen que entrar por el mismo eje. Armá cada pilar y tocá «Anotar el pilar»; con dos o más, «Calcular el eje común» lo busca desde los muñones (el que menos retención deja en todos) y, con «Armar con el eje común», cada pilar se rearma con ése: las paredes quedan paralelas.',
            ] },
            { tipo: 'texto', titulo: 'O un anclaje: la bola en la cara de la corona', parrafos: [
                'Otra forma de sostener una removible es un **anclaje extracoronal**: una pieza que sale de la cara proximal de la corona, del lado del hueco, y engancha una **matriz** que va en la prótesis. La más simple es una **bola** sobre un cuello: la matriz pasa su ecuador al entrar y la retiene. Los anclajes de bola y de barra son económicos y muy usados; la matriz plástica viene en grados de retención (en un sistema, 4, 6 y 8 N según el color), y la limpieza diaria de la prótesis la cambia con el tiempo [88].',
                'En un estudio con anclajes extracoronales diseñados y fresados en zirconia y en PEEK, la corona del pilar llevaba el anclaje del lado del reborde, puesto sobre la bisectriz entre la cresta del reborde y el plano medio [87]. En el programa, la bola es la forma genérica: el técnico escribe las medidas del sistema que usa (diámetro de la bola y del cuello, largo, altura sobre el margen) y su fuente, y el programa la pega a la corona, mide la retención (la mitad de la diferencia entre bola y cuello) y cuánto queda al reborde y al antagonista.',
                'Dónde va: elegí **Mesial** o **Distal** y la altura del centro de la bola sobre el margen, o **Con un clic** y marcá el lugar sobre la cara de la corona. Con el clic, la bola sale hacia afuera de esa cara (sin inclinarse hacia el eje de la removible) y el programa te dice de qué lado quedó y a qué altura. En la cara de arriba o en la que mira a la encía no se puede: el anclaje tiene que salir de costado.',
            ] },
        ],
        practicar: { pantalla: null, texto: 'Hacé una corona completa en el diseño: margen, eje, corona, oclusión y sólido.' },
        preguntas: [
            { texto: 'Según el metaanálisis, el espacio de cemento que ponés en el programa…', opciones: ['Determina el ajuste final', 'Por sí solo no predice el ajuste final', 'No influye en nada'], correcta: 1,
              porque: 'Con mucha variación entre estudios, el valor del programa solo no predijo el ajuste; influyen material, máquina, sinterizado, escáner y cementado [19].' },
            { texto: '¿Hay consenso sobre el desajuste marginal máximo aceptable?', opciones: ['Sí: 120 µm', 'Sí: 50 µm', 'No: hay propuestas de 120 a 75 µm'], correcta: 2,
              porque: 'El clásico es 120 µm, pero hay propuestas más estrictas sin consenso [19].' },
            { texto: 'Un perno muñón con 2 mm de férula en vestibular y 0,5 en mesial…', opciones: ['Está bien: el promedio supera 1,5 mm', 'Tiene la férula del sector más bajo: 0,5 mm', 'La férula no importa con perno'], correcta: 1,
              porque: 'Una férula pareja de 2 mm protege más que una que varía de 0,5 a 2: manda el sector más bajo [81].' },
            { texto: 'En un anclaje de bola, lo que retiene es…', opciones: ['El largo del cuello', 'Que la bola es más ancha que el cuello: la matriz pasa su ecuador', 'El cemento'], correcta: 1,
              porque: 'La matriz entra a presión y pasa el ecuador de la bola; si la bola no es más ancha que el cuello no hay nada que pasar, y el programa no la arma.' },
            { texto: 'En una telescópica, la conicidad que retiene lo recomendado…', opciones: ['Es la misma para cualquier material', 'Depende del material: más para titanio, menos para PEEK', 'Siempre es 0°'], correcta: 1,
              porque: 'En la revisión, titanio 6°, zirconia 4° y PEEK 0 a 1°: la fricción de cada material es distinta [82].' },
            { texto: '¿Qué simula todavía con menos exactitud el articulador virtual?', opciones: ['Los dientes en cierre', 'Los movimientos de la mandíbula', 'El tamaño de las piezas'], correcta: 1,
              porque: 'La oclusión estática es comparable al articulador físico; la dinámica, todavía no [32].' },
        ],
    },
    // ── 6 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'materiales', titulo: 'Los materiales', icono: 'science', minutos: 10,
        videos: [{ src: 'tour/solido-material.mp4', titulo: 'Declarar el material y su fuente' }, { src: 'tour/solido-estructura.mp4', titulo: 'Reducida y cofia, para estratificar' }, { src: 'tour/solido-provisorio.mp4', titulo: 'Provisorio cáscara' }],
        resumen: 'Zirconias, disilicato, híbridos, resinas y metales: resistencia contra estética, y espesores mínimos.',
        bloques: [
            { tipo: 'texto', titulo: 'La zirconia: resistencia contra translucidez', parrafos: [
                'La zirconia se clasifica por cuánta itria lleva. Cuanta más itria, más fase cúbica: más translúcida y menos resistente. Según una revisión de 2024, la 3Y resiste alrededor de 1000–1200 MPa, la 4Y 900–1000 MPa y la 5Y 600–800 MPa; la 5Y es casi un 30 % más translúcida que la 3Y [34].',
                'En la práctica, la 3Y se indica para puentes (incluso largos) y no para anteriores; la 5Y para carillas y coronas anteriores, no para puentes largos; la 4Y sirve para casi todo [35]. Los discos multicapa pueden perder alrededor de un 30 % de resistencia por las uniones entre capas [34].',
            ] },
            { tipo: 'nota', tono: 'cuidado', texto: 'Las cifras cambian según cómo se mida: otra revisión da +20–25 % de translucidez para la 5Y [35] y cita un estudio con 584 MPa para la 3Y y 373 MPa para la 5Y, muy por debajo de los rangos anteriores. Un número de resistencia sin el método del ensayo dice poco.' },
            { tipo: 'texto', titulo: 'Disilicato de litio y otras vitrocerámicas', parrafos: [
                'El disilicato se fresa en estado «azul» (precristalizado, unos 130 MPa, fácil de mecanizar) y después se cristaliza en horno a 840–850 °C [25]. Ya cristalizado, las fuentes dan desde 262 ± 88 MPa [25] hasta unos 407 MPa [36, 37], otra vez según el ensayo.',
                'Una guía de 2025 da para la feldespática mejorada 120–150 MPa, la leucita 160 MPa y el silicato de litio reforzado con zirconia 370–420 MPa [37].',
            ] },
            { tipo: 'texto', titulo: 'Híbridos, resinas y metales', parrafos: [
                'La cerámica infiltrada con polímero tiene 150–160 MPa; la nanocerámica de resina, unos 200 MPa; el PMMA, 114 MPa, y se indica para provisorios de largo plazo [36].',
                'En cofias metálicas, fresar y colar dieron ajustes parecidos; entre las fresadas, fresar el metal sin sinterizar (blando) fue más exacto que fresarlo duro [38].',
            ] },
            { tipo: 'texto', titulo: 'Monolítica o estratificada', parrafos: [
                'Una corona **monolítica** se fresa entera en un material. Una **estratificada** tiene dos partes: una estructura fresada (zirconio o metal) y encima la cerámica de recubrimiento, puesta a mano en capas. La estratificada se ve más natural, pero la cerámica de recubrimiento se puede **astillar** (en inglés, *chipping*).',
                'Lo que más protege la cerámica es que la estructura la **apoye pareja**: una cofia de espesor uniforme deja zonas de cerámica gruesa y sin apoyo, sobre todo en las cúspides. Un informe clínico propone diseñar la corona completa y recortarle el lugar de la cerámica, para que quede pareja [69]; en un ensayo de masticación simulada, las estructuras que apoyaban las cúspides tuvieron menos astillados y más chicos que una cofia simple [70].',
                'En el programa, «Sólido» → «Estructura»: **Reducida** es exactamente eso (la corona anatómica menos el lugar de la cerámica) y **Cofia** la cáscara pareja. El lugar de la cerámica lo da el fabricante de la cerámica de recubrimiento, con su fuente; el panel mide cuánto quedó en cada zona.',
            ] },
            { tipo: 'texto', titulo: 'El provisorio que se hace antes de tallar', parrafos: [
                'Un **provisorio cáscara** se diseña sobre el escaneo del diente todavía sano: por afuera es la copia del diente sano (o la corona planeada, si cambia la forma) y por adentro, la preparación que se va a hacer, tallada en la computadora. Sale listo antes de la cita; en el sillón se talla el diente y la cáscara se rebasa encima.',
                'Funciona: en un estudio de laboratorio, las coronas provisorias hechas sobre una preparación virtual (desde el escaneo intraoral o la tomografía) ajustaron en el margen igual que las del flujo convencional [73]. Y las resinas impresas para provisorios se adhieren bien al rebasado con PMMA; con bis-acrílico o resina compuesta, menos [74].',
                'En el programa, «Sólido» → «Diente sin tallar»: qué va por afuera, las reducciones (axial, oclusal, convergencia) se declaran con su fuente, el programa mide la que talló y la arcada tallada se baja como guía.',
            ] },
            { tipo: 'texto', titulo: 'El espesor mínimo', parrafos: [
                'Cada material necesita un espesor mínimo para no fracturarse. Una revisión da 0,5 mm para zirconia monolítica, 1–1,5 mm para disilicato en carillas oclusales, y 1,5–2 mm de silicato reforzado para tapar un fondo oscuro [25]. Un ensayo clínico con coronas de disilicato de 1 mm oclusal tuvo 96 % de supervivencia a 3 años, sin diferencia significativa con las de 2 mm [26].',
            ] },
            { tipo: 'nota', tono: 'dato', texto: 'El espesor mínimo lo fija el fabricante de cada material, en sus instrucciones. Por eso el programa no trae uno por defecto: lo pide con su fuente y después mide el diseño contra él.' },
        ],
        practicar: { pantalla: null, texto: 'En el diseño, cargá el material con el espesor mínimo de sus instrucciones y su fuente, y mirá en «Sólido» lo que mide el Motor.' },
        preguntas: [
            { texto: 'Para un puente posterior largo, ¿qué zirconia indican las revisiones?', opciones: ['5Y', '3Y', 'Cualquiera'], correcta: 1,
              porque: 'La 3Y es la más resistente y se indica para puentes, incluso largos; la 5Y no [35].' },
            { texto: '¿Por qué dos revisiones dan resistencias distintas para el mismo material?', opciones: ['Porque una está mal', 'Porque dependen del método de ensayo', 'Porque el material cambió'], correcta: 1,
              porque: 'La resistencia medida depende mucho del ensayo y de la fuente [35, 36, 37].' },
            { texto: 'El disilicato se fresa en estado «azul» porque…', opciones: ['Es más fácil de mecanizar antes de cristalizar', 'Es su color final', 'Así no hace falta horno'], correcta: 0,
              porque: 'Precristalizado tiene unos 130 MPa y se fresa más fácil; después se cristaliza en horno [25].' },
        ],
    },
    // ── 7 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'puentes', titulo: 'Puentes y conectores', icono: 'join_inner', minutos: 6,
        videos: [{ src: 'tour/puente-pilares.mp4', titulo: 'Cada pilar, como una corona' }, { src: 'tour/puente-armar.mp4', titulo: 'El conector y armar el puente' }],
        resumen: 'Por qué el conector es el punto débil de un puente y qué áreas se publican.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'Un puente reemplaza dientes que faltan apoyándose en los vecinos. Las piezas se unen por **conectores**, y ahí es donde empieza la fractura; los tramos largos concentran más tensión [29].',
                'Para zirconia, un trabajo citado recomienda áreas mínimas de 5,7 mm² para un puente de 3 piezas, 12,6 mm² para 4 y 18,8 mm² para 5 [27]. Otra revisión da 6 mm² en anteriores y 9 mm² en posteriores [28]. Para disilicato, el fabricante indica 16 mm², difícil de lograr cuando no hay espacio entre arcadas [28].',
                'La forma también importa: conectores más anchos que altos resistieron menos [30], y los ovalados más que los circulares [27]. Una revisión de 2026 concluye que el área sola no explica el comportamiento en todos los materiales [31].',
            ] },
            { tipo: 'nota', tono: 'cuidado', texto: 'Todo lo de este capítulo viene de laboratorio y simulación por elementos finitos, no de pacientes [31]. Por eso el área mínima se declara con su fuente en cada caso.' },
        ],
        practicar: { pantalla: null, texto: 'En el diseño, armá un puente: el programa te pide el área mínima del conector con su fuente y verifica cada conector contra ella.' },
        preguntas: [
            { texto: '¿Dónde suele empezar la fractura de un puente de zirconia?', opciones: ['En el centro del póntico', 'En el conector', 'En el margen'], correcta: 1,
              porque: 'El conector es el sitio principal donde se inicia la fractura [29].' },
            { texto: 'A igual área, ¿qué conector resistió menos?', opciones: ['Más alto que ancho', 'Más ancho que alto'], correcta: 1,
              porque: 'La altura del conector importa: los más anchos que altos resistieron menos [30].' },
        ],
    },
    // ── 8 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'fresado', titulo: 'Fabricar restando: el fresado', icono: 'precision_manufacturing', minutos: 10,
        videos: [{ src: 'tour/disco-anidar.mp4', titulo: 'Acomodar las piezas en el disco' }, { src: 'tour/disco-conectores.mp4', titulo: 'Los conectores al disco' }],
        resumen: 'Ejes, fresas, compensación del radio y la contracción del sinterizado.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'La fresadora talla la pieza a partir de un bloque o un disco, quitando material con fresas que giran. Las fresadoras de 5 ejes dieron mejor adaptación que las de 3 y 4 ejes; el tipo de fresa, el modo de fresado y cuánto se usó la fresa también influyen [20].',
            ] },
            { tipo: 'texto', titulo: 'La fresa es redonda', parrafos: [
                'Una fresa no puede tallar un rincón más agudo que su propio radio. En el interior de la corona, donde la preparación tiene un ángulo, la fresa deja material de más, y la corona no asienta. Por eso el diseño «compensa» el radio de la fresa, agrandando por dentro esas zonas. Mové el diámetro y mirá cuánto queda.',
            ] },
            { tipo: 'interactivo', id: 'fresa' },
            { tipo: 'texto', parrafos: [
                'Compensar de más también cambia la forma: en una simulación, subir la compensación de 0,10 a 1,50 mm redujo el volumen de una corona de molar de 160,6 a 135,1 mm³; los autores recomiendan la mínima posible [39].',
                'Las fresas se gastan: con el mismo juego, la discrepancia marginal de coronas de zirconia subió de 35 a 100 µm entre las primeras y las últimas, y siguió subiendo después del aviso de recambio de la máquina [40]. El modo de fresado rápido dio peor margen y una oclusal menos definida que el normal y el lento [42].',
            ] },
            { tipo: 'texto', titulo: 'La zirconia se fresa grande', parrafos: [
                'La mayoría de la zirconia se fresa presinterizada, blanda como tiza, y después se sinteriza en horno, donde **se contrae**. La contracción lineal medida en siete zirconias fue de 17,7 % a 21,1 % [43], así que la pieza se fresa alrededor de un 25 % más grande [25]. El factor exacto viene en cada lote y se carga en el CAM [43]. Mové la contracción y mirá cuánto hay que agrandar.',
            ] },
            { tipo: 'interactivo', id: 'sinterizado' },
            { tipo: 'nota', tono: 'dato', texto: 'El sinterizado convencional dura 8–12 h y llega a 1350–1600 °C; hay ciclos rápidos de 25 min [34], que pueden dar algo menos de translucidez [35].' },
        ],
        practicar: { pantalla: 'disco', texto: 'Abrí el disco de fresado y acomodá en él los casos enviados.' },
        preguntas: [
            { texto: '¿Por qué una fresa deja material de más en un rincón interno?', opciones: ['Porque gira lento', 'Porque es redonda y no entra en un ángulo más agudo que su radio', 'Porque el material es duro'], correcta: 1,
              porque: 'El radio de la fresa limita lo que puede tallar; se compensa en el diseño [39].' },
            { texto: 'Si la zirconia contrae 20 % lineal, la pieza se fresa…', opciones: ['20 % más grande', '25 % más grande', 'Del mismo tamaño'], correcta: 1,
              porque: 'Se fresa a 1 / (1 − 0,20) = 1,25 veces: un 25 % más grande [25, 43].' },
            { texto: '¿Qué pasó al seguir usando las mismas fresas?', opciones: ['El ajuste mejoró', 'La discrepancia marginal subió', 'No cambió nada'], correcta: 1,
              porque: 'Subió de 35 a 100 µm entre las primeras y las últimas coronas [40].' },
        ],
    },
    // ── 9 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'impresion', titulo: 'Fabricar sumando: la impresión 3D', icono: 'print', minutos: 8,
        videos: [{ src: 'tour/modelo.mp4', titulo: 'La base del modelo' }, { src: 'tour/troquel.mp4', titulo: 'El troquel' }, { src: 'tour/puente-troqueles.mp4', titulo: 'Puente: un troquel por pilar' }],
        resumen: 'Tecnologías de impresión, orientación, lavado y poscurado, y qué se puede imprimir hoy.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'La impresora construye la pieza capa por capa endureciendo una resina con luz. **SLA** usa un láser que dibuja punto por punto; **DLP** proyecta cada capa entera con un chip de microespejos; **LCD** usa una pantalla que deja pasar la luz por los píxeles. Las capas más finas dejan menos escalones pero tardan más [16].',
                'En modelos de arcada completa, la exactitud varió de menos de 100 a más de 500 µm según la impresora; influyen el espesor de capa, la base del modelo, el posprocesado y cómo se guardó. Un modelo que sirve para ortodoncia puede no servir para prótesis [45].',
            ] },
            { tipo: 'texto', titulo: 'Orientación y posprocesado', parrafos: [
                'La orientación de la pieza en la bandeja cambia la resistencia y la exactitud, y no hay un ángulo que sea el mejor para todo [46]; en provisorios, 0° y 30° anduvieron mejor [44].',
                'Después de imprimir se lava (etanol) y se poscura con luz [16]. El tiempo importa: en coronas impresas, 10 min de lavado ultrasónico más 10 min de poscurado dieron la mejor resistencia, y alargar el poscurado la bajó [47]. Con otra resina, en cambio, hizo falta el doble del tiempo recomendado [48]: hay que seguir el protocolo de cada resina.',
            ] },
            { tipo: 'texto', titulo: 'Qué se imprime hoy', parrafos: [
                'Las resinas impresas para provisorios tienen mejores propiedades mecánicas y peores físicas que las fresadas; sirven para provisorios de largo plazo [49]. Para restauraciones definitivas, los composites impresos todavía no son primera opción [50]; la zirconia impresa es la más consistente, pero la evidencia muestra que se puede hacer más que cuánto dura en boca [51]. Frente a la fresada, la zirconia impresa tuvo unos 13 µm más de desajuste marginal [52].',
            ] },
            { tipo: 'texto', titulo: 'De qué lado van los dientes', parrafos: [
                'Para ponerle la base al modelo, el programa necesita saber qué cara del escaneo es la de los dientes. La saca del borde del escaneo, del lado de la encía, y la confirma con otra cosa: la corona colocada, el antagonista si está cargado o, si no hay ninguno de los dos, **de qué lado están las puntas de las cúspides**. Si lo que confirma contradice al borde, no elige: lo dice. Un modelo sin dientes o muy gastado puede quedar **sin confirmar**; ahí conviene cargar el antagonista.',
            ] },
        ],
        practicar: { pantalla: null, texto: 'Terminá un diseño y exportá su STL: es el archivo que recibe la impresora.' },
        preguntas: [
            { texto: '¿Qué cambia la orientación de la pieza en la bandeja?', opciones: ['Sólo el tiempo', 'La resistencia y la exactitud', 'Nada'], correcta: 1,
              porque: 'Afecta resistencia y exactitud, sin un ángulo óptimo universal [46].' },
            { texto: 'Para poscurar una resina, lo correcto es…', opciones: ['Cuanto más tiempo, mejor', 'Seguir el protocolo validado de esa resina', 'No poscurar'], correcta: 1,
              porque: 'En una resina alargarlo bajó la resistencia [47]; en otra hizo falta el doble [48].' },
        ],
    },
    // ── 10 ────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'ferulas', titulo: 'Férulas y sonrisa removible', icono: 'shield', minutos: 7,
        videos: [{ src: 'tour/ferula-eje.mp4', titulo: 'El eje de inserción' }, { src: 'tour/ferula-cotas.mp4', titulo: 'Espesores con su fuente' }, { src: 'tour/ferula-disenar.mp4', titulo: 'Diseñar y leer los avisos' }, { src: 'tour/ferula-articulador.mp4', titulo: 'Comprobar con el articulador' }, { src: 'tour/ferula-rampa.mp4', titulo: 'La rampa canina' }, { src: 'tour/sonrisa-removible.mp4', titulo: 'La sonrisa removible' }],
        resumen: 'Férulas fresadas o impresas: exactitud, desgaste y materiales. Y la sonrisa removible: el encerado como cáscara que entra a presión.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'La férula se diseña sobre el escaneo de la arcada: cubre las caras oclusales con un espesor parejo y se le da la superficie de contacto con el antagonista.',
                'Las fresadas tuvieron la mejor veracidad y las impresas la mejor repetibilidad; en las impresas, la orientación horizontal fue la más veraz, y clínicamente se consideran equivalentes; lo que más pesó fue la resina elegida, más que el método [53]. Inclinar la férula de 0° a 45° o 90° aumentó la desviación [54].',
            ] },
            { tipo: 'nota', tono: 'cuidado', texto: 'Sobre el **desgaste** las fuentes no coinciden: un estudio de masticación simulada no encontró diferencias entre fresadas e impresas (aunque las impresas se fracturaron más) [55]; una revisión dice que las impresas se gastan más [16]. Los materiales varían muchísimo: la resistencia a flexión fue de 1,9 a 107 MPa entre 12 materiales [56].' },
            { tipo: 'texto', titulo: 'La sonrisa removible', parrafos: [
                'Es una **cáscara que copia el encerado** y entra a presión sobre los dientes, sin tallarlos: se construye como una férula (por dentro asienta en las retenciones que se le permiten, con un separador) y por fuera tiene la forma del encerado. Sirve para probar una sonrisa nueva o como provisorio: en un caso de dientes gastados se usaron cáscaras de PMMA fresadas, de este tipo, para validar la dimensión vertical, la fonética y la estética antes de las restauraciones definitivas [84].',
                'Retiene porque se mete un poco en las **retenciones** de los dientes y se deforma al entrar. Cuánto, lo decide el material: en ganchos de PEEK (un polímero) se usaron retenciones de 0,25 y de 0,5 mm, y una revisión sugiere la más profunda por ser más flexible que el metal [86]. En el programa, la retención permitida y los espesores se declaran con su fuente.',
                'Donde el encerado deja menos que el separador más el espesor (en el cuello de los dientes, que se bloquea), la cáscara queda **más gruesa** que el encerado: el programa mide cuánto. El borde no puede ser parejo: lejos del encerado alcanza con unos milímetros bajo las cúspides, y sobre el encerado tiene que bajar hasta su borde cervical, o la cáscara lo corta. El programa lo propone así, en rampa a los costados. Debajo del encerado siempre está la cáscara mínima, así que donde el encerado termina en filo la cáscara no queda más fina; el espesor se mide igual en toda la pieza y, si algún punto baja del mínimo, el programa dice dónde.',
                'Si el encerado pasa del **antagonista** en la mordida escaneada, se elige qué hacer: **cortar el encerado** contra él (queda plano donde toca), **bajar la anatomía** (la cúspide baja entera y alrededor en degradé, sin dejar una meseta) (la mordida queda como está; nunca baja del espesor mínimo, y si la cáscara mínima choca igual, sólo eso abre la mordida) o **abrir la mordida** hasta que entre. El programa dice cuánto chocaba y cuánto cortó o abrió.',
            ] },
            { tipo: 'nota', tono: 'cuidado', texto: 'En una encuesta a 466 personas, la mayoría de las que usaron cáscaras removibles «de venta libre» tuvo molestias y no las recomendaría; los autores piden regulación e información [85]. Una cáscara hecha por un profesional, sobre el escaneo del paciente, no es lo mismo: pero el control (encía, higiene, oclusión) sigue siendo clínico.' },
        ],
        practicar: { pantalla: 'ferula', texto: 'Abrí la férula y llevá una arcada escaneada hasta una férula estanca.' },
        preguntas: [
            { texto: 'En la sonrisa removible, donde el encerado deja menos que el espesor del material…', opciones: ['La cáscara queda más fina que el mínimo', 'Manda el espesor: la cáscara queda más gruesa que el encerado', 'Se borra esa parte'], correcta: 1,
              porque: 'La cáscara nunca baja del espesor declarado: donde el encerado no alcanza, la cara de afuera la da el espesor y el programa mide cuánto pasa al encerado.' },
            { texto: 'En las férulas impresas, ¿qué orientación dio mejor veracidad?', opciones: ['Horizontal', 'Vertical (90°)', 'Da igual'], correcta: 0,
              porque: 'La horizontal fue la más veraz [53], y la desviación creció al inclinarla [54].' },
        ],
    },
    // ── 11 ────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'implantes', titulo: 'Implantes: cuerpos de escaneo y barras', icono: 'hardware', minutos: 8,
        videos: [{ src: 'tour/barra-escaneo.mp4', titulo: 'Cargar el escaneo con los implantes' }, { src: 'tour/barra-implantes.mp4', titulo: 'Marcar los implantes' }, { src: 'tour/barra-scanbody.mp4', titulo: 'Alinear el STL del scanbody' }, { src: 'tour/barra-cotas.mp4', titulo: 'El perfil de la barra' }, { src: 'tour/barra-analogos.mp4', titulo: 'El modelo con análogos y la máscara de encía' }, { src: 'tour/barra-pilar.mp4', titulo: 'El pilar personalizado' }],
        resumen: 'Cómo se escanea un implante, qué afecta la exactitud, qué es una barra pasiva y cómo se imprime el modelo con análogos.',
        bloques: [
            { tipo: 'texto', titulo: 'El cuerpo de escaneo', parrafos: [
                'Un implante no se ve en el escaneo: está debajo de la encía. Se le atornilla un **cuerpo de escaneo** (scanbody), una pieza de forma conocida que asoma; el programa reconoce esa forma y de ahí deduce dónde está el implante y hacia dónde apunta.',
                'La exactitud depende de la posición del cuerpo en la arcada, su diseño, material y color, el escáner, la técnica, la distancia entre implantes y cuántos son. Para implantes unitarios y tramos cortos el escaneo es comparable a la impresión convencional [57]. Con dos implantes separados, la desviación creció con cada diente ausente entre ellos [58].',
                'En pacientes, las desviaciones de implantes múltiples fueron de 40 a 360 µm [59]; para arcadas completas se recomienda elegir la técnica caso por caso [60]. Unir los cuerpos de escaneo entre sí mejoró la veracidad lineal [61].',
            ] },
            { tipo: 'texto', titulo: 'La barra pasiva', parrafos: [
                'Una barra une varios implantes. Tiene que asentar **pasiva**: tocar todos los implantes a la vez, parejo, sin forzarlos. La pasividad absoluta no existe; un estudio cita como aceptables discrepancias verticales de 10 a 150 µm, y en barras de cromo-cobalto la fresada asentó mejor que la sinterizada por láser y que la colada [62].',
            ] },
            { tipo: 'texto', titulo: 'El modelo con análogos', parrafos: [
                'Sobre implantes, el técnico prueba la prótesis en un modelo impreso. En lugar del implante va un **análogo**: una réplica de metal de su plataforma y su conexión, que se calza en un agujero del modelo hecho donde estaba el implante, por su eje. El programa lo arma desde el scanbody alineado, con las medidas del análogo que publica su fabricante.',
                'Cuánto se mueve el análogo depende también de la impresión: en un estudio de 2025, los modelos impresos con una resina de baja viscosidad dejaron los análogos tan bien ubicados como el yeso, y con una de alta viscosidad se desviaron más [71]. La resina y la impresora se declaran con su fuente.',
                'La **máscara de encía** es la encía alrededor del implante impresa aparte, en material blando y removible, para ver el asiento del pilar y el perfil de la encía. No todas las técnicas reproducen igual el perfil: en un estudio de 2026, la máscara impresa dejó los mayores desajustes y la digital adaptada los menores [72].',
            ] },
            { tipo: 'texto', titulo: 'El perfil de emergencia', parrafos: [
                'Es cómo sale la corona desde el implante hacia la encía. Un ángulo de emergencia mayor de 30° y un perfil convexo se asociaron a más periimplantitis [23]; un metaanálisis de 2025 lo confirma y agrega menos pérdida ósea con pilares de 2 mm o más [24]. Las dos fuentes aclaran que la evidencia es escasa y no prueba causalidad.',
            ] },
            { tipo: 'texto', titulo: 'El pilar personalizado', parrafos: [
                'Entre el implante y la corona va un **pilar**. El de fábrica es redondo; el **personalizado** se diseña para ese paciente: sale de la encía con su forma y deja el margen de la corona apenas por debajo de la encía, donde el cemento se puede limpiar.',
                'Una forma común es el pilar de zirconio pegado sobre una **base de titanio** (ti-base) del fabricante, que es la que calza en el implante. En un ensayo clínico aleatorizado, las coronas de zirconio sobre ti-base estándar y sobre pilar de titanio a medida tuvieron a los 3 años el mismo nivel óseo, ninguna corona perdida y pacientes igual de satisfechos [75].',
                'En el programa, «Barra» → «5 · Pilar personalizado»: se mide la encía alrededor del scanbody, el margen va a la profundidad que se pide, la emergencia sube desde la ti-base y el programa avisa si su ángulo pasa los 30° [23] o si la pared alrededor de la ti-base queda fina. La corona de encima se diseña como sobre un diente tallado.',
                'Si el pilar se fresa de una **preforma** —el bloque de titanio con la conexión ya hecha de fábrica—, debajo del pilar armado se carga el STL de la preforma del fabricante y el margen de fresado (lo que la fresa necesita entre el pilar y la superficie del bloque, con su fuente). El programa gira el pilar alrededor del eje del implante hasta encontrar dónde le sobra más bloque y dice si entra, en qué giro, y dónde queda justo.',
            ] },
        ],
        practicar: { pantalla: 'barra', texto: 'Abrí la barra sobre implantes y llevá el escaneo con sus cuerpos de escaneo hasta la barra.' },
        preguntas: [
            { texto: '¿Para qué sirve el cuerpo de escaneo?', opciones: ['Para proteger el implante', 'Para que el programa deduzca posición y dirección del implante', 'Para cicatrizar la encía'], correcta: 1,
              porque: 'Su forma es conocida: al reconocerla, el programa ubica el implante [57].' },
            { texto: '¿Qué significa que una barra sea «pasiva»?', opciones: ['Que no tiene tornillos', 'Que asienta en todos los implantes a la vez sin forzarlos', 'Que es de titanio'], correcta: 1,
              porque: 'Contacto parejo y simultáneo, sin tensión; la absoluta es inalcanzable [62].' },
            { texto: '¿Qué va en el modelo impreso en lugar del implante?', opciones: ['El scanbody', 'Un análogo: réplica de la plataforma y la conexión del implante', 'Nada, se deja el agujero'], correcta: 1,
              porque: 'El análogo se calza en el alojamiento del modelo, donde estaba el implante, por su eje [71].' },
        ],
    },
    // ── 12 ────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'encerado', titulo: 'El encerado diagnóstico', icono: 'auto_fix_high', minutos: 6,
        videos: [{ src: 'tour/encerado-poner.mp4', titulo: 'Poner piezas' }, { src: 'tour/encerado-mover.mp4', titulo: 'Mover y dar forma' }, { src: 'tour/encerado-medir.mp4', titulo: 'Medir contra el antagonista' }, { src: 'tour/encerado-maryland.mp4', titulo: 'El puente adhesivo' }],
        resumen: 'Mostrar el resultado antes de tocar un diente.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'El **encerado diagnóstico** es el resultado final dibujado sobre los dientes actuales, antes de preparar nada: sirve para planificar, para mostrarle al paciente y para hacer un provisorio de prueba (mock-up) con una llave de silicona.',
                'Ojo con los espesores: en un estudio, los provisorios de prueba hechos desde un encerado digital de 0,3 mm salieron 0,20 ± 0,14 mm más gruesos, sobre todo en cervical [63]. Es la única fuente que encontramos con números sobre este paso.',
            ] },
            { tipo: 'texto', titulo: 'El puente adhesivo (Maryland)', parrafos: [
                'Una pieza del encerado puede convertirse en **póntico** de un puente adhesivo: se pega con un ala al esmalte de la cara de adentro de un vecino, sin tallarlo o casi. Es la opción para un incisivo que falta en un paciente joven, o cuando no se puede poner un implante.',
                '**Un ala sola dura más que dos.** En un seguimiento de diez años de puentes cerámicos anteriores, sobrevivió el 94,4 % de los de un ala contra el 73,9 % de los de dos; en los de dos se fracturaban los conectores [76]. Con zirconia y un ala, otro seguimiento dio 98,2 % de supervivencia a diez años [77].',
                'Las medidas dependen del material. Para zirconia se describen alas de 0,7 mm como mínimo y conectores de 2 mm de ancho por 3 de alto [78]; el disilicato de litio pide un conector mayor, de 12 a 16 mm² [79]. Por eso el programa no trae valores: cada uno va con la fuente de ese material. El conector se carga como venga en la fuente: por **área** (sección redonda) o por **alto × ancho** (sección elíptica, con el alto en sentido ocluso-gingival), y el programa mide las dos cosas después del recorte.',
                'El ala se extiende desde el clic hasta la medida que se declara y copia lo que el odontólogo talló adentro (una caja, un surco). Si lo tallado llega al borde (un apoyo sobre el reborde marginal), **dibujá el contorno del ala** clic por clic alrededor de donde va: el ala es todo lo de adentro, con lo tallado entero.',
                'Si el caso pide **dos alas** (un retenedor en cada vecino), se marca un clic en cada uno y se arma un ala y un conector por lado, cada uno medido por separado. Con la evidencia de arriba, en los anteriores la primera opción sigue siendo un ala.',
                'Si la cara de adentro llega hasta el borde sin doblarse (la punta del canino, una cara palatina inclinada), el ala la sigue y su espesor **pasa el borde**: se vería de frente y entraría en la mordida. El criterio de diseño es que el ala no se vea desde vestibular, ni por encima del borde ni por la tronera junto al póntico: el programa mira cada ala de frente, en horizontal, mide el área que no queda tapada por el diente ni por el póntico, y no aprueba el puente hasta que no se vea.',
                'El conector no va en línea recta: del ala al póntico la recta pasa por adentro del diente. Rodea el ángulo del diente por palatino del punto de contacto, a una distancia igual a su radio más el cemento, y su sección se mide después de recortar todo lo que quedaría dentro del diente.',
            ] },
        ],
        practicar: { pantalla: 'encerado', texto: 'Abrí el encerado y armá un sector anterior con dientes de biblioteca.' },
        preguntas: [
            { texto: 'En el estudio, el provisorio de prueba salió respecto del encerado…', opciones: ['Igual', 'Más grueso', 'Más fino'], correcta: 1,
              porque: 'Salió 0,20 mm más grueso en promedio, sobre todo en cervical [63].' },
            { texto: 'En el seguimiento de diez años, ¿qué puente adhesivo duró más?', opciones: ['El de dos alas', 'El de un ala', 'Duraron igual'], correcta: 1,
              porque: 'Un ala: 94,4 % contra 73,9 % a diez años; en los de dos alas se fracturaban los conectores [76].' },
        ],
    },
    // ── 13 ────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'protesis', titulo: 'La prótesis total', icono: 'sentiment_satisfied', minutos: 6,
        videos: [{ src: 'tour/protesis-total.mp4', titulo: 'Prótesis total, de punta a punta' },
                 { src: 'tour/encia-puente.mp4', titulo: 'O fija: la encía del puente' }],
        resumen: 'Del reborde sin dientes a la base con su encía (removible) o a la encía del puente (fija): el borde, el montaje y lo que se fabrica.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'La **prótesis total** reemplaza todos los dientes de una arcada y se apoya en el reborde. En el flujo digital se diseña sobre el escaneo: el programa reconoce las referencias anatómicas y propone el **borde**, que el profesional ajusta; la base tiene que extenderse lo más posible para ser estable, sin trabar los movimientos de la boca, y su espesor equilibra resistencia y comodidad [89].',
                'Los **dientes** se ubican sobre la forma de la arcada y después se acomodan los anteriores respecto de la papila incisiva y los caninos [89]. En un caso publicado de punta a punta, el diseño siguió ese orden: modelo desdentado, plano oclusal, borde de la base, montaje de los dientes y ajuste de la oclusión [90].',
                'Se puede fabricar en una pieza o en dos. En el fresado por separado, la base y los dientes se fresan aparte y se pegan después [89]; en el caso de [90] se hizo así porque el bloque de la fresadora no alcanzaba para la pieza entera.',
            ] },
            { tipo: 'texto', titulo: 'Lo que hace el programa', parrafos: [
                'Busca la **cresta** del reborde y monta los dientes de biblioteca desde la línea media hacia atrás, cada uno corrido sobre la cresta hasta tocar al anterior, con las puntas en el plano oclusal. Las alturas de ese plano y cuánto van los anteriores por vestibular las escribe el profesional con su fuente: dependen del paciente y el escaneo no las trae.',
                'En lugar del plano se puede pedir una **curva de compensación**: con un radio, las puntas van sobre una esfera que pasa por las mismas tres alturas (adelante y el final de cada lado), con el centro hacia el cráneo. Cada diente se inclina hacia ese centro, así salen juntas la curva de adelante hacia atrás (Spee) y la de lado a lado (Wilson). El radio, como las alturas, lo pone el profesional con su fuente; el programa mide cuánto queda cada punta de la esfera y cuánto se aparta del plano.',
                'Si la otra arcada ya está montada y los dos escaneos están en su relación (la del registro de mordida), se puede montar **contra los dientes de enfrente**: cada diente se pone sobre la cresta como siempre y sube o baja hasta quedar a la distancia de contacto que declarás (con su fuente). El que no los alcanza, como un anterior con resalte, queda en el plano y se avisa. La posición de adelante hacia atrás sigue saliendo de la cresta: la relación entre cúspides y fosas la ajustás vos.',
                'La cresta sale de lo que sobresale de su alrededor, lejos del borde del escaneo, siguiéndola de punta a punta (una ruga o un torus no recorren toda la arcada). Se midió en 40 modelos de yeso reales etiquetados a mano (CDMB-SegNet, CC BY 4.0): la encuentra en 34 y sólo en uno se va al paladar; en los demás se niega y lo dice, sin inventar una. Si se niega, o sale despareja (un lado mucho más corto que el otro), se marca a mano: «Marcar la cresta», de un extremo de atrás al otro, y la propuesta y el montaje usan esa.',
                'La base copia el reborde por dentro y lleva por fuera la **encía** de cada diente; el programa le resta los dientes, así quedan los alvéolos, y mide el espesor y lo que queda debajo de cada diente. Entrega la base, los dientes y la prótesis entera.',
                'En la superior se puede sumar el **post-dam**, el cierre de atrás que comprime un poco el paladar blando para que la base selle: se marca la línea (de una escotadura hamular a la otra) y se escriben la profundidad y el ancho, con su fuente, porque dependen de cuánto se deja comprimir la mucosa de cada paciente. El cordón tiene perfil de parábola —lo más hondo en la línea, cero en los bordes— y se afina en las puntas; el programa mide en la base terminada cuánto entra realmente en el paladar a lo largo de la línea.',
                'Las **zonas de alivio** son lo contrario: donde el tejido no tiene que cargar —la papila incisiva, el rafe medio, un torus— la base se separa un poco más. Se marca el contorno de cada zona y se escriben cuánto y en cuánto sube desde el borde (la rampa, para no dejar un escalón); el programa mide en la base terminada a cuánto queda del tejido adentro de cada zona.',
            ] },
            { tipo: 'texto', titulo: 'O fija: la encía del puente', parrafos: [
                'Cuando se perdió hueso y encía, un puente —sobre implantes, o una arcada completa atornillada— dejaría dientes largos y espacios negros. Los injertos no siempre alcanzan, y la **encía artificial** (cerámica, resina o circonio color encía) es una alternativa que conviene pensar desde el plan de tratamiento [95]. La tercera parte de esa serie describe los pasos de laboratorio y el mantenimiento [96].',
                'En el paso 4, «Fija, sobre implantes», el programa arma la encía debajo de los mismos dientes: la franja cervical de cada uno bajada hasta el reborde, las **troneras** llenas entre vecinos y, por abajo, la **separación** pedida al reborde (con 0 apoya). Mide cuánto cubre de cada cuello, la separación real y lo que apoya, y entrega la encía sola (para estratificar en rosa), los dientes y el puente entero en una pieza.',
            ] },
            { tipo: 'nota', tono: 'cuidado', texto: 'No reemplaza los pasos clínicos: la dimensión vertical, la relación céntrica, dónde va el post-dam y cuánto se hunde, y la prueba en la boca siguen siendo del profesional.' },
        ],
        practicar: { pantalla: 'protesis', texto: 'Abrí «Prótesis total», cargá un reborde desdentado y montá los dientes.' },
        preguntas: [
            { texto: 'Según el consenso, el borde de la base…', opciones: ['Tiene que ser lo más corto posible', 'Se extiende lo más posible sin trabar los movimientos', 'No influye en la estabilidad'], correcta: 1,
              porque: 'Extenderla mejora la estabilidad, pero no puede interferir con los movimientos fisiológicos [89].' },
            { texto: 'En el fresado por separado…', opciones: ['La base y los dientes se fresan aparte y se pegan', 'Se fresa todo en un bloque', 'Los dientes se imprimen dentro de la base'], correcta: 0,
              porque: 'Base y dientes se hacen por separado y se unen después [89].' },
            { texto: 'En la encía de un puente fijo, ¿para qué sirve la separación al reborde?', opciones: ['Para que el puente pese menos', 'Para poder higienizar por debajo', 'Para que la encía se vea más clara'], correcta: 1,
              porque: 'El paciente no se saca un puente atornillado para limpiarlo: el espacio debajo es lo que deja pasar el cepillo o el hilo. Cuánto, lo decide el profesional con su fuente.' },
        ],
    },
    // ── 14 ────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'esqueletico', titulo: 'El esquelético (parcial removible)', icono: 'hub', minutos: 7,
        videos: [{ src: 'tour/esqueletico.mp4', titulo: 'El esquelético, de punta a punta' }],
        resumen: 'La estructura de metal que se apoya en los dientes que quedan: apoyos, brazos, conectores y malla.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'Una **prótesis parcial removible** reemplaza los dientes que faltan y se apoya en los que quedan. Su estructura es el **esquelético**: el conector mayor une los dos lados, los apoyos la sostienen sobre los pilares, los brazos la sujetan y una malla sobre cada brecha agarra la resina de la base.',
                'Todo parte de la **vía de inserción**: la dirección en que entra. Mirado en esa dirección, cada pilar tiene una línea donde es más ancho, el **ecuador**, y por debajo un **socavado** que se mide en milímetros hacia adentro. Las partes rígidas van por encima del ecuador; sólo la punta del brazo retentivo baja al socavado.',
            ] },
            { tipo: 'texto', titulo: 'Cuánto socavado', parrafos: [
                'En los ensayos se usan como profundidades típicas 0,25, 0,50 y 0,75 mm [91]. Más profundidad es más retención, y también más deformación del brazo en cada entrada y salida: en un ensayo de fatiga, a 0,25 mm se fracturó el 40 % de los brazos colados de cromo-cobalto, y a 0,50 mm todos [91].',
                'En otro ensayo con brazos circunferenciales de cromo-cobalto de 1 mm de espesor, la retención fue mayor con 0,50 mm que con 0,25 mm; ahí los apoyos oclusales medían 2,5 mm de largo, 2,5 de ancho y 2 de profundidad [92]. Por eso el programa no trae valores: la profundidad, los anchos y los espesores dependen de la aleación y del diente, y los escribe el profesional con su fuente.',
            ] },
            { tipo: 'texto', titulo: 'Lo que hace el programa', parrafos: [
                'Marca el ecuador de cada pilar y la línea del socavado pedido, como el paralelígrafo. El brazo retentivo corre por encima del ecuador y en su último tercio baja hasta que la punta queda en esa línea; el recíproco va entero por encima. La cara interna de los brazos copia el diente.',
                'El conector mayor, las placas que bajan de los apoyos y la malla se arman como cáscaras sobre el modelo con los socavados bloqueados, y los brazos y apoyos se suman tal cual. Si una pieza no toca el resto, lo dice.',
            ] },
            { tipo: 'nota', tono: 'cuidado', texto: 'Elegir los pilares, el tipo de retenedor y el conector es diseño clínico: el programa dibuja y mide lo que se decide, no lo decide.' },
        ],
        practicar: { pantalla: 'esqueletico', texto: 'Abrí «Esquelético», marcá un pilar con su apoyo y su retentivo y mirá dónde queda la punta.' },
        preguntas: [
            { texto: 'El brazo retentivo…', opciones: ['Corre entero por debajo del ecuador', 'Pasa por encima del ecuador y la punta baja al socavado', 'Va entero por encima del ecuador'], correcta: 1,
              porque: 'Los dos primeros tercios van por encima; el último baja al socavado, donde traba.' },
            { texto: 'En el ensayo de fatiga, al pasar de 0,25 a 0,50 mm de socavado, los brazos colados de cromo-cobalto…', opciones: ['Se fracturaron menos', 'Se fracturaron todos', 'No cambió'], correcta: 1,
              porque: 'A 0,25 mm se fracturó el 40 %; a 0,50 mm, todos [91].' },
        ],
    },
    // ── 15 ────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'cubeta', titulo: 'La cubeta individual', icono: 'inventory_2', minutos: 5,
        videos: [{ src: 'tour/cubeta.mp4', titulo: 'La cubeta individual, de punta a punta' }, { src: 'tour/cubeta-abierta.mp4', titulo: 'La cubeta abierta, para implantes' }],
        resumen: 'La cubeta de impresión hecha a la medida de la arcada: espaciador parejo, topes, mango, apoyos para los dedos, perforaciones y ventanas para implantes.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'Una **cubeta individual** es una cubeta de impresión hecha sobre un modelo previo del paciente. La de stock viene en talles y deja el material grueso en unos lugares y fino en otros; la individual deja el mismo espesor en todos lados, y el material se contrae parejo al fraguar.',
                'El lugar del material es el **espaciador**. Los **topes** son columnas que lo cruzan y apoyan en el diente, para que la cubeta asiente siempre a la misma distancia; el **mango** sale hacia afuera desde adelante (plano, o en L con un brazo que sube para tomarla por fuera de los labios), los **apoyos para los dedos** son discos planos sobre los premolares donde se aprieta para asentarla pareja, y las **perforaciones** retienen el material (la otra forma es el adhesivo de cubeta).',
            ] },
            { tipo: 'texto', titulo: 'Cuánto espaciador', parrafos: [
                'No hay acuerdo sobre el espesor ideal de material dentro de la cubeta: en la literatura va de 1 a 5 mm [93]. En un estudio con cubetas impresas y silicona de adición, los modelos salieron igual de exactos con 2 y con 4 mm de espaciador [93]. Por eso el programa no trae un valor: lo escribe el profesional con su fuente, igual que la pared y el mínimo de la resina, que da su fabricante.',
            ] },
            { tipo: 'texto', titulo: 'Lo que hace el programa', parrafos: [
                'Propone el contorno (la huella del escaneo, achicada lo que se pida) y la vía de salida. Rellena los socavados en esa dirección, para que la cubeta no se trabe, y arma la cáscara con el espaciador y la pared. Los topes apoyan en el diente, el mango y los apoyos no bajan del tejido más el espaciador en ninguna dirección (el espaciador queda vacío debajo), y cada perforación se hace perpendicular a la superficie sólo si atraviesa la pared entera.',
                'Después mide lo que hizo: el espaciador real, la pared lejos del borde (el filo del borde, aparte), si cada tope llega al techo, cuánto sale el mango y cuánto sube su brazo, cuánto sobresale cada apoyo por encima de lo más alto del techo debajo (y si el borde lo corta) y cuántas perforaciones atraviesan.',
            ] },
            { tipo: 'texto', titulo: 'La cubeta abierta, para implantes', parrafos: [
                'En la impresión de implantes con cubeta abierta, cada transferente lleva un tornillo largo que asoma por una **ventana** de la cubeta: con el material fraguado se afloja desde arriba y el transferente sale dentro de la impresión. Se marca un punto arriba de cada transferente (o scanbody) y el diámetro de la ventana, con su fuente.',
                'Cada ventana es un cilindro por la vía de salida que atraviesa la cubeta de lado a lado; las perforaciones se apartan de ella. Después el programa mide que adentro de la ventana no quede cubeta y que alrededor, a un mínimo del material, la cubeta siga: si la ventana corta el borde, el puente que queda se rompe y la impresión se rasga, y no aprueba.',
            ] },
            { tipo: 'nota', tono: 'dato', texto: 'Si el contorno queda a menos de espaciador + pared del borde del escaneo, donde termina el escaneo la cubeta se envuelve sobre él y el filo queda más fino: el programa lo mide y lo muestra aparte.' },
        ],
        practicar: { pantalla: 'cubeta', texto: 'Abrí «Cubeta individual», proponé el borde, poné dos topes y el mango, y mirá el espaciador medido. Con un modelo de implantes, marcá una ventana sobre cada transferente.' },
        preguntas: [
            { texto: '¿Para qué sirve el espaciador parejo?', opciones: ['Para que la cubeta pese menos', 'Para que el material se contraiga igual en todos lados', 'Para que entre en los socavados'], correcta: 1,
              porque: 'Con el mismo espesor de material, la contracción al fraguar es pareja y la impresión es más fiel.' },
            { texto: 'En el estudio con cubetas impresas, ¿qué pasó con 2 y 4 mm de espaciador?', opciones: ['Con 4 mm, los modelos salieron mucho peor', 'No hubo diferencia significativa en la exactitud', 'Con 2 mm no se pudo sacar la impresión'], correcta: 1,
              porque: 'No hubo diferencia significativa entre 2 y 4 mm [93].' },
        ],
    },
    // ── 16 ────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'llave', titulo: 'La llave de reducción', icono: 'vertical_split', minutos: 5,
        videos: [{ src: 'tour/llave.mp4', titulo: 'La llave de reducción, de punta a punta' }],
        resumen: 'La guía impresa para tallar: muestra dónde va a quedar la restauración y mide cuánto se talló.',
        bloques: [
            { tipo: 'texto', parrafos: [
                'Una **llave de reducción** (o guía de tallado) se apoya en los dientes que no se tallan y, sobre los que se tallan, su cara de adentro es el contorno final: el encerado, o el diente sano si la restauración repite su forma. Con la llave puesta sobre el diente tallado, el espacio que queda es el lugar del material.',
                'Antes se hacía con silicona sobre el encerado de yeso, cortada por la mitad. La versión digital se diseña sobre el encerado y se imprime; en un estudio de laboratorio, las guías impresas (pared de 2 mm, ventanas en la cara vestibular) dieron reducciones más exactas que tallar a mano, y la guía apilable —una por etapa— la más exacta de todas [94].',
            ] },
            { tipo: 'texto', titulo: 'Las ranuras', parrafos: [
                'Cada **ranura** corta la llave en el plano del medio del diente, de adelante hacia atrás, desde un poco más allá del borde incisal hacia el lado elegido. En el corte se ve el perfil final; con la sonda se mide el hueco hasta el diente: la reducción **más la holgura** de asiento, que por eso se declara y se mide.',
                'La otra mitad queda sin cortar y sostiene la llave en una pieza. Si se carga el escaneo con el diente ya tallado, el programa mide la reducción en cada ranura (caras axiales y oclusales o incisales): la mediana, el rango y lo que pasa el 90 % de los puntos. Hacia el margen siempre baja a cero, porque ahí termina la preparación.',
                'Hay otras dos formas. La **horizontal** corta sólo la pared del lado elegido, en una banda a la altura que se marca sobre la cara: se ve (y se mide) la reducción de la cara de lado a lado. La **cruz** suma una banda vertical del mismo largo; el techo queda entero.',
            ] },
            { tipo: 'texto', titulo: 'Los canales para la fresa', parrafos: [
                'Un **canal** es un agujero perpendicular a la cara, del diámetro de la fresa más la holgura, con una torre alrededor. La cara de arriba de la torre es el **tope**: con el cuello de la fresa apoyado ahí, la punta entra en el diente exactamente la profundidad pedida. El programa pone la torre a la altura justa (el largo de la fresa desde su tope, que da el fabricante, menos la profundidad) y después la mide sobre la malla.',
                'Si la pared de la llave ya queda más lejos de la cara que esa altura, la fresa apoyaría antes de llegar: avisa y no aprueba (una fresa más larga o una pared más fina). La profundidad es una reducción: va con su fuente.',
            ] },
            { tipo: 'nota', tono: 'dato', texto: 'En planta, la cara vestibular de un incisivo cae justo sobre el borde del escaneo: si el borde dibujado llega cerca, la llave envuelve ese borde y baja por la cara vestibular hasta donde llega el escaneo.' },
        ],
        practicar: { pantalla: 'llave', texto: 'Abrí «Llave de reducción» con un escaneo sano y el mismo tallado, marcá una ranura en el borde incisal y mirá la reducción medida.' },
        preguntas: [
            { texto: 'Con la sonda en la ranura, ¿qué se mide?', opciones: ['Sólo la reducción', 'La reducción más la holgura de asiento', 'El espesor de la llave'], correcta: 1,
              porque: 'La cara de adentro de la llave está a la holgura del contorno final: el hueco hasta el diente tallado es la reducción más esa holgura.' },
            { texto: '¿Por qué el programa no avisa con la reducción mínima medida?', opciones: ['Porque hacia el margen siempre baja a cero', 'Porque es muy chica para medirla', 'Porque la llave no llega al margen'], correcta: 0,
              porque: 'La preparación termina en el margen: ahí la reducción es cero por definición. Se mira la mediana y el 90 %.' },
        ],
    },
    // ── 17 ────────────────────────────────────────────────────────────────────────────────────────────────────────
    {
        id: 'normas', titulo: 'Lo que pide la norma: el producto a medida', icono: 'gavel', minutos: 6,
        videos: [{ src: 'tour/enviar.mp4', titulo: 'Armar el caso y lo que se verifica antes' }],
        resumen: 'Una corona es un producto sanitario a medida: qué exige la ley en Europa y en Argentina.',
        bloques: [
            { tipo: 'texto', titulo: 'Unión Europea', parrafos: [
                'Para el Reglamento europeo de productos sanitarios, un producto **a medida** se fabrica según la prescripción escrita de un profesional autorizado, con características de diseño específicas, para un paciente determinado. La propia Comisión pone de ejemplo una corona dental [64, 66].',
                'Se puede usar CAD/CAM e impresión 3D mientras no sea fabricación en serie. La prescripción tiene que incluir al menos el nombre (o un seudónimo) del paciente y las características de diseño; un archivo de tomografía solo no alcanza como características de diseño [64].',
                'El fabricante firma una declaración con los datos del producto, el paciente, el prescriptor y las características pedidas, y la guarda al menos 10 años (15 si es implantable) junto con la documentación de diseño y fabricación [65]. No lleva identificador único (UDI); necesita un sistema de calidad y una persona responsable del cumplimiento [64].',
            ] },
            { tipo: 'texto', titulo: 'Argentina', parrafos: [
                'El anexo de ANMAT para productos «confeccionados a medida» (versión publicada en 2019) los define igual: hechos según la prescripción individual de un médico u odontólogo, para un paciente identificado, sin publicidad ni uso general. El rótulo lleva fabricante, lote o serie, director técnico, nombre del paciente y del prescriptor, las características pedidas y la declaración de requisitos esenciales [67].',
            ] },
            { tipo: 'nota', tono: 'dato', texto: 'La Disposición ANMAT 9688/2019 figura vigente en el registro oficial de normas (consultado el 12/12/2026): el producto a medida está en su artículo 27 y el Anexo XIII; la Disposición 8671/2021 sólo reemplazó los artículos 22 y 23. Las normas cambian: antes de usarla, mirá el texto actualizado [67].' },
        ],
        preguntas: [
            { texto: '¿Alcanza un archivo de tomografía como «características de diseño» de un producto a medida en la UE?', opciones: ['Sí', 'No'], correcta: 1,
              porque: 'Las dimensiones solas, por ejemplo un DICOM, no alcanzan [64].' },
            { texto: '¿Cuánto tiempo se guarda la declaración de un producto a medida no implantable en la UE?', opciones: ['2 años', 'Al menos 10 años', 'No se guarda'], correcta: 1,
              porque: 'Al menos 10 años; 15 si es implantable [65].' },
        ],
    },
];

const R = (n: number, cita: string, url: string, abierto = false): Referencia => ({ n, cita, url, abierto });

export const REFERENCIAS: Referencia[] = [
    R(1, 'Bernauer SA, Zitzmann NU, Joda T. The Complete Digital Workflow in Fixed Prosthodontics Updated: A Systematic Review. Healthcare (Basel). 2023;11(5):679.', 'https://doi.org/10.3390/healthcare11050679', true),
    R(2, 'Siqueira R, et al. Intraoral scanning reduces procedure time and improves patient comfort in fixed prosthodontics and implant dentistry: a systematic review. Clin Oral Investig. 2021;25(12):6517-6531.', 'https://doi.org/10.1007/s00784-021-04157-3', true),
    R(3, 'Carreiro ADFP, et al. Digital era in oral rehabilitation: a scoping review of trends and implications for clinical practice. Braz Oral Res. 2026;40(suppl 1):e066.', 'https://doi.org/10.1590/1807-3107bor-2026.vol40suppl1066', true),
    R(4, 'Chen HT, et al. Cumulative Error in Digital Workflows for Full-Arch Implant Rehabilitation: A Narrative Review. Bioengineering (Basel). 2026;13(2):219.', 'https://doi.org/10.3390/bioengineering13020219', true),
    R(5, 'Eggmann F, Blatz MB. Recent Advances in Intraoral Scanners. J Dent Res. 2024;103(13):1349-1357.', 'https://doi.org/10.1177/00220345241271937', true),
    R(6, 'Fratila AM, et al. Enhancing Intraoral Scanning Accuracy: From the Influencing Factors to a Procedural Guideline. J Clin Med. 2025;14(10):3562.', 'https://doi.org/10.3390/jcm14103562', true),
    R(7, 'Kong L, Li Y, Liu Z. Digital versus conventional full-arch impressions in linear and 3D accuracy: a systematic review and meta-analysis of in vivo studies. Clin Oral Investig. 2022;26(9):5625-5642.', 'https://doi.org/10.1007/s00784-022-04607-6'),
    R(8, 'Ender A, Zimmermann M, Mehl A. Accuracy of complete- and partial-arch impressions of actual intraoral scanning systems in vitro. Int J Comput Dent. 2019;22(1):11-19.', 'https://pubmed.ncbi.nlm.nih.gov/30848250/'),
    R(9, 'Pesce P, et al. Accuracy of Full-Arch Intraoral Scans Versus Conventional Impression: A Systematic Review with a Meta-Analysis. J Clin Med. 2024;14(1):71.', 'https://doi.org/10.3390/jcm14010071', true),
    R(10, 'Alkadi L. A Comprehensive Review of Factors That Influence the Accuracy of Intraoral Scanners. Diagnostics (Basel). 2023;13(21):3291.', 'https://doi.org/10.3390/diagnostics13213291', true),
    R(11, 'Son YT, Son K, Lee KB. Trueness of intraoral scanners according to subgingival depth of abutment for fixed prosthesis. Sci Rep. 2022;12:20786.', 'https://doi.org/10.1038/s41598-022-23498-x', true),
    R(12, 'Revilla-León M, et al. Factors that influence the accuracy of maxillomandibular relationship at maximum intercuspation acquired by using intraoral scanners: A systematic review. J Dent. 2023;138:104718.', 'https://doi.org/10.1016/j.jdent.2023.104718'),
    R(13, 'Nakhaei M, et al. Occlusal Adjustment in Free-End Implant-Supported Restorations: Digital Scans Versus Conventional Impressions. Clin Exp Dent Res. 2026;12(5):e70454.', 'https://doi.org/10.1002/cre2.70454', true),
    R(14, 'Nulty AB. A Comparison of Full Arch Trueness and Precision of Nine Intra-Oral Digital Scanners and Four Lab Digital Scanners. Dent J (Basel). 2021;9(7):75.', 'https://doi.org/10.3390/dj9070075', true),
    R(15, 'Singh B, et al. Accuracy of Intraoral Scanners Compared with Extraoral/Desktop Scanners in Dental Arch Measurements: A Systematic Review and Meta-analysis. J Contemp Dent Pract. 2026;27(7):764-774.', 'https://doi.org/10.5005/jp-journals-10024-4099'),
    R(16, 'Schweiger J, Edelhoff D, Güth JF. 3D Printing in Digital Prosthetic Dentistry: An Overview of Recent Developments in Additive Manufacturing. J Clin Med. 2021;10(9):2010.', 'https://doi.org/10.3390/jcm10092010', true),
    R(17, 'Doan HT, et al. Comparison of stereolithography (STL) and polygon file format (PLY) for intraoral scans: From chairside to archive. J Dent. 2026;165:106253.', 'https://doi.org/10.1016/j.jdent.2025.106253'),
    R(18, 'DICOM Standards Committee. DICOM PS3.17 2024c, Annex RRRR: Encapsulated OBJ, 3D Model Grouping, & Color.', 'https://dicom.nema.org/medical/dicom/2024c/output/chtml/part17/chapter_RRRR.html', true),
    R(19, 'Yılmaz BK, Hocagil TA, Tamam E. Marginal and internal fit of CAD/CAM restorations with CAD-defined cement space: a meta-analysis of micro-CT studies. BMC Oral Health. 2026;26:1231.', 'https://doi.org/10.1186/s12903-026-08541-x', true),
    R(20, 'Pilecco RO, et al. Influence of CAD-CAM milling strategies on the outcome of indirect restorations: A scoping review. J Prosthet Dent. 2024;131(5):811.e1-811.e10.', 'https://doi.org/10.1016/j.prosdent.2024.02.021'),
    R(21, 'Sarhan MM, et al. Evaluation of the virtual cement gap parameter of different CAD software programs in designing a single crown restoration. J Prosthet Dent. 2023;129(5):777.e1-777.e7.', 'https://doi.org/10.1016/j.prosdent.2023.03.010'),
    R(22, 'Huong NTT, et al. Evaluation of the marginal and internal gaps in 3D-printed interim crowns using different finish line detection methods. PLoS One. 2026;21(1):e0340793.', 'https://doi.org/10.1371/journal.pone.0340793', true),
    R(23, 'Soulami S, Slot DE, van der Weijden F. Implant-abutment emergence angle and profile in relation to peri-implantitis: A systematic review. Clin Exp Dent Res. 2022;8(4):795-806.', 'https://doi.org/10.1002/cre2.594', true),
    R(24, 'Lin GH, et al. The influence of prosthetic designs on peri-implant bone loss: An AO/AAP systematic review and meta-analysis. J Periodontol. 2025;96(6):634-651.', 'https://doi.org/10.1002/jper.24-0144', true),
    R(25, 'Zarone F, et al. Current status on lithium disilicate and zirconia: a narrative review. BMC Oral Health. 2019;19:134.', 'https://doi.org/10.1186/s12903-019-0838-x', true),
    R(26, 'Špehar D, Jakovac M. Clinical Survival of Reduced-Thickness Monolithic Lithium-Disilicate Crowns: A 3-Year Randomized Controlled Trial. Acta Stomatol Croat. 2024;58(2):123-135.', 'https://doi.org/10.15644/asc58/2/2', true),
    R(27, 'Khorshed AM, Ghanem L, Shokry TE. Effect of connector size and configuration on the fracture resistance of a long-span implant-supported monolithic zirconia fixed partial denture. BMC Oral Health. 2025;25:1375.', 'https://doi.org/10.1186/s12903-025-06743-3', true),
    R(28, 'Guillén-Martínez AL, Alarcón-Sánchez MA. Criteria for choosing prosthetic biomaterials according to their physicochemical properties for anterior and posterior sectors. Rev Cient Odontol (Lima). 2024;12(1):e188.', 'https://doi.org/10.21142/2523-2754-1201-2024-188', true),
    R(29, 'Ordoñez Balladares A, et al. Connector Design and Pontic Span Length as Determinants of Mechanical Performance in Zirconia Fixed Dental Prostheses: A Systematic Review. Dent J (Basel). 2026;14(8):500.', 'https://doi.org/10.3390/dj14080500', true),
    R(30, 'Kim YJ, et al. Connector design effects on the in vitro fracture resistance of 3-unit monolithic prostheses produced from 4 CAD-CAM materials. J Prosthet Dent. 2022;128(6):1319.e1-1319.e10.', 'https://doi.org/10.1016/j.prosdent.2022.09.018'),
    R(31, 'Babiuc I, et al. Biomechanics of Tooth-Supported Fixed Dental Prostheses: A Systematic Review of In Vitro and Finite Element Evidence. Materials (Basel). 2026;19(13):2844.', 'https://doi.org/10.3390/ma19132844', true),
    R(32, 'Jain M, Abduo J. Accuracy of static and dynamic occlusion simulation of virtual articulation compared with a conventional articulator: A systematic review. J Prosthet Dent. 2026;136(1):e63-e69.', 'https://doi.org/10.1016/j.prosdent.2026.01.028'),
    R(33, 'Alfaifi MA. A Systematic Review of the Accuracy of Crowns Designed Using Artificial Intelligence Versus CAD/CAM and Traditional Methods. Medicina (Kaunas). 2026;62(3):567.', 'https://doi.org/10.3390/medicina62030567', true),
    R(34, 'Cesar PF, et al. Recent advances in dental zirconia: 15 years of material and processing evolution. Dent Mater. 2024;40(5):824-836.', 'https://doi.org/10.1016/j.dental.2024.02.026', true),
    R(35, 'Kongkiatkamon S, et al. Current classification of zirconia in dentistry: an updated review. PeerJ. 2023;11:e15669.', 'https://doi.org/10.7717/peerj.15669', true),
    R(36, 'Skorulska A, et al. Review on Polymer, Ceramic and Composite Materials for CAD/CAM Indirect Restorations in Dentistry. Materials (Basel). 2021;14(7):1592.', 'https://doi.org/10.3390/ma14071592', true),
    R(37, 'Cuzic C, et al. Clinician\'s Guide to Material Selection for All-Ceramics in Modern Digital Dentistry. Materials (Basel). 2025;18(10):2235.', 'https://doi.org/10.3390/ma18102235', true),
    R(38, 'Yang J, Li H. Accuracy of CAD-CAM milling versus conventional lost-wax casting for single metal copings: A systematic review and meta-analysis. J Prosthet Dent. 2024;132(1):51-58.', 'https://doi.org/10.1016/j.prosdent.2022.05.018'),
    R(39, 'Martani NS. Effect of simulated bur radius compensation on full-contour CAD crown morphology and trueness across tooth types. Saudi Dent J. 2026;38(5):60.', 'https://doi.org/10.1007/s44445-026-00169-5', true),
    R(40, 'Akınal MA, Ergünbaş B. Influence of repeated milling bur use on the marginal adaptation of monolithic zirconia crowns. J Adv Prosthodont. 2026;18(4):337-346.', 'https://doi.org/10.4047/jap.2026.18.4.337', true),
    R(41, 'Avrahami R, et al. The effect of burs wear during milling on accuracy of zirconia lithium silicate single crowns. BMC Oral Health. 2025;25:1319.', 'https://doi.org/10.1186/s12903-025-06679-8', true),
    R(42, 'Lavandoski Bringhenti I, et al. Adaptation, Marginal, and Occlusal Quality of Monolithic Zirconia Crowns: Effect of the CAD/CAM Milling Protocol. J Esthet Restor Dent. 2026;38(9):1840-1847.', 'https://doi.org/10.1111/jerd.70181', true),
    R(43, 'Coldea A, et al. Shrinkage Behavior of Strength-Gradient Multilayered Zirconia Materials. Materials (Basel). 2025;18(14):3217.', 'https://doi.org/10.3390/ma18143217', true),
    R(44, 'Ayres AP, et al. Intaglio Surface Accuracy of Temporary Crowns Fabricated by Additive Versus Subtractive CAD/CAM Methods. Materials (Basel). 2026;19(19):4109.', 'https://doi.org/10.3390/ma19194109', true),
    R(45, 'Etemad-Shahidi Y, et al. Accuracy of 3-Dimensionally Printed Full-Arch Dental Models: A Systematic Review. J Clin Med. 2020;9(10):3357.', 'https://doi.org/10.3390/jcm9103357', true),
    R(46, 'Ellakany P, et al. Influence of printing orientation on the accuracy, fit and mechanical properties of 3D-printed full-coverage prostheses: a systematic review. Front Oral Health. 2026;7:1789942.', 'https://doi.org/10.3389/froh.2026.1789942', true),
    R(47, 'Alper ES, et al. Effect of different washing and post-curing protocols on the fracture resistance of 3D-printed pediatric crowns after thermal cycling. Sci Rep. 2026;16:24571.', 'https://doi.org/10.1038/s41598-026-54905-2', true),
    R(48, 'Tozo-Burgos JG, et al. Effect of different post-curing times on the physicomechanical properties of 3D-printed resins intended for permanent restorations. J Clin Exp Dent. 2026;18(10):e1164-e1172.', 'https://doi.org/10.4317/jced.64561', true),
    R(49, 'Jain S, et al. Physical and Mechanical Properties of 3D-Printed Provisional Crowns and Fixed Dental Prosthesis Resins Compared to CAD/CAM Milled and Conventional Provisional Resins. Polymers (Basel). 2022;14(13):2691.', 'https://doi.org/10.3390/polym14132691', true),
    R(50, 'Pot GJ, et al. Mechanical Properties of Additive-Manufactured Composite-Based Resins for Permanent Indirect Restorations: A Scoping Review. Materials (Basel). 2024;17(16):3951.', 'https://doi.org/10.3390/ma17163951', true),
    R(51, 'Rachiotis I, et al. Three-Dimensional Printed Materials for Definitive Ceramic and Resin Restorations: A Scoping Review. Materials (Basel). 2026;19(17):3728.', 'https://doi.org/10.3390/ma19173728', true),
    R(52, 'Sengottaiyan AK, Bennani V, Veerasamy A. Marginal fit and internal adaptation of zirconia complete coverage fixed dental prostheses fabricated by milling versus 3D printing: a meta-analysis of in vitro studies. J Prosthet Dent. 2026;136(2):379-389.', 'https://doi.org/10.1016/j.prosdent.2026.02.051'),
    R(53, 'Reymus M, Hickel R, Keßler A. Accuracy of CAD/CAM-fabricated bite splints: milling vs 3D printing. Clin Oral Investig. 2020;24(12):4607-4615.', 'https://doi.org/10.1007/s00784-020-03329-x', true),
    R(54, 'Hammamy M, et al. Impact of Printing Orientation and Printer Type on the Accuracy of 3D-Printed Dental Splints. Materials (Basel). 2026;19(11):2266.', 'https://doi.org/10.3390/ma19112266', true),
    R(55, 'Schmeiser F, Baumert U, Stawarczyk B. Two-body wear of occlusal splint materials from subtractive computer-aided manufacturing and three-dimensional printing. Clin Oral Investig. 2022;26(9):5857-5866.', 'https://doi.org/10.1007/s00784-022-04543-5', true),
    R(56, 'Maleki T, et al. Mechanical and physical properties of splint materials for oral appliances produced by additive, subtractive and conventional manufacturing. Dent Mater. 2024;40(8):1171-1183.', 'https://doi.org/10.1016/j.dental.2024.05.030'),
    R(57, 'Gehrke P, et al. A systematic review of factors impacting intraoral scanning accuracy in implant dentistry with emphasis on scan bodies. Int J Implant Dent. 2024;10:20.', 'https://doi.org/10.1186/s40729-024-00543-0', true),
    R(58, 'Sun X, Li L, Wen C. Effects of inter-implant tooth loss and scan body material on digital impression accuracy: an in vitro study. BMC Oral Health. 2025;25:1502.', 'https://doi.org/10.1186/s12903-025-06937-9', true),
    R(59, 'Schmidt A, Wöstmann B, Schlenz MA. Accuracy of digital implant impressions in clinical studies: A systematic review. Clin Oral Implants Res. 2022;33(6):573-585.', 'https://doi.org/10.1111/clr.13951'),
    R(60, 'Taherzadeh S, Kalantari S. The Accuracy of Digital vs Conventional Impression among Patients Receiving Dental Implants: A Systematic Review and Meta Analysis of Clinical Studies. Galen Med J. 2026;15:e4212.', 'https://doi.org/10.31661/gmj.v15i.4212', true),
    R(61, 'Alawawda O, et al. Trueness of complete arch intraoral implant scans using splinted and non-splinted scan bodies: A systematic review and meta-analysis. J Prosthet Dent. 2026;136(2):e104-e114.', 'https://doi.org/10.1016/j.prosdent.2026.04.028'),
    R(62, 'Ahmed EM, Thabet YG, Farahat AMS. Passive fit and trueness of complete-arch implant-supported cobalt chromium frameworks manufactured using different digital techniques. BMC Oral Health. 2026;26:908.', 'https://doi.org/10.1186/s12903-026-08524-y', true),
    R(63, 'Luo T, et al. Accuracy of three digital waxing-guided trial restoration protocols for controlling the depths of tooth preparation for ceramic veneers. J Prosthet Dent. 2024;131(1):56-63.', 'https://doi.org/10.1016/j.prosdent.2021.12.029'),
    R(64, 'Medical Device Coordination Group. MDCG 2021-3: Questions and Answers on Custom-Made Devices. Comisión Europea, 2021.', 'https://health.ec.europa.eu/medical-devices-sector/new-regulations/guidance-mdcg-endorsed-documents-and-other-guidance_en', true),
    R(65, 'Reglamento (UE) 2017/745 sobre los productos sanitarios, Anexo XIII: procedimiento relativo a los productos a medida.', 'https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:32017R0745', true),
    R(66, 'Comisión Europea, DG SANTE. Custom-made devices.', 'https://health.ec.europa.eu/medical-devices-topics-interest/custom-made-devices_en', true),
    R(67, 'ANMAT. Disposición 9688/2019 (B.O. 3/12/2019), art. 27 y Anexo XIII: productos médicos confeccionados a medida (IF-2019-100497919-APN-ANMAT#MSYDS). Texto actualizado en el registro oficial de normas.', 'https://www.argentina.gob.ar/normativa/nacional/disposici%C3%B3n-9688-2019-332646/actualizacion', true),
    R(68, 'Tzigeris A, Gálfiová P, Kosnáč D, Thurzo A, Stanko P. Marginal Fit of Chairside CAD/CAM Ceramic Inlays: An In Vitro SEM Study. Dent J (Basel). 2026;14(2):98.', 'https://doi.org/10.3390/dj14020098'),
    R(69, 'Marchack BW, Futatsuki Y, Marchack CB, White SN. Customization of milled zirconia copings for all-ceramic crowns: a clinical report. J Prosthet Dent. 2008;99(3):169-173.', 'https://doi.org/10.1016/S0022-3913(08)00028-0'),
    R(70, 'Rosentritt M, Steiger D, Behr M, Handel G, Kolbeck C. Influence of substructure design and spacer settings on the in vitro performance of molar zirconia crowns. J Dent. 2009;37(12):978-983.', 'https://doi.org/10.1016/j.jdent.2009.08.003'),
    R(71, 'Çınar G, Demir N, Güven ME. Evaluation of model accuracy and implant analog position in stone and additively manufactured models with different resin viscosities. BMC Oral Health. 2025;25(1):1942.', 'https://doi.org/10.1186/s12903-025-07447-4', true),
    R(72, 'Farhan FA, Abdul Sahib AJ, Jassim MM, Khalaf BS, Fatalla AA. Accuracy of the emergence profile of dental implant restorations using different gingival mask techniques. J Clin Exp Dent. 2026;18(8):e1006-e1014.', 'https://doi.org/10.4317/jced.64279', true),
    R(73, 'Shenoy A, Maiti S, Nallaswamy D, Keskar V. An in vitro comparison of the marginal fit of provisional crowns using the virtual tooth preparation workflow against the traditional technique. J Indian Prosthodont Soc. 2023;23(4):391-397.', 'https://doi.org/10.4103/jips.jips_273_23', true),
    R(74, 'Palavicini J, Quin SL, Zakkour W, Zakkour K, Manafi Varkiani S, Xu X, Lawson NC, Nejat AH. Bond strength of reline materials to 3D-printed provisional crown resins. Polymers (Basel). 2023;15(18):3745.', 'https://doi.org/10.3390/polym15183745', true),
    R(75, 'Hjerppe J, Wenk S, Fukuba S, Mühlemann S, Jung RE, Thoma DS. Randomized controlled clinical trial comparing screw-retained monolithic zirconia implant crowns on standardized titanium base versus customized titanium abutments: 3-years data. Clin Oral Implants Res. 2026;37(11):1233-1248.', 'https://doi.org/10.1111/clr.70165', true),
    R(76, 'Kern M, Sasse M. Ten-year survival of anterior all-ceramic resin-bonded fixed dental prostheses. J Adhes Dent. 2011;13(5):407-410.', 'https://doi.org/10.3290/j.jad.a22096', false),
    R(77, 'Kern M, Passia N, Sasse M, Yazigi C. Ten-year outcome of zirconia ceramic cantilever resin-bonded fixed dental prostheses and the influence of the reasons for missing incisors. J Dent. 2017;65:51-55.', 'https://doi.org/10.1016/j.jdent.2017.07.003', false),
    R(78, 'Blatz MB, Rotondo T, Hant S, Prott LS. Optimizing hard and soft-tissue esthetics with anterior cantilever zirconia ceramic resin-bonded fixed dental prostheses. J Esthet Restor Dent. 2026;38(3):491-498.', 'https://doi.org/10.1111/jerd.70025', true),
    R(79, 'Hachami I, Amessegher FZ, Ben El Hammi N, Moussaoui H. Cantilever resin-bonded bridge as a solution for the replacement of a single missing anterior tooth: a case-based review. Cureus. 2025;17(10):e93702.', 'https://doi.org/10.7759/cureus.93702', true),
    R(80, 'Slutzky-Goldberg I, Slutzky H, Gorfil C, Smidt A. Restoration of endodontically treated teeth review and treatment recommendations. Int J Dent. 2009;2009:150251.', 'https://doi.org/10.1155/2009/150251', true),
    R(81, 'Alshabib A, Abid Althaqafi K, AlMoharib HS, Mirah M, AlFawaz YF, Algamaiah H. Dental Fiber-Post Systems: An In-Depth Review of Their Evolution, Current Practice and Future Directions. Bioengineering (Basel). 2023;10(5):551.', 'https://doi.org/10.3390/bioengineering10050551', true),
    R(82, 'Kamel A, Badr A, Fekry G, Tsoi J. Parameters Affecting the Retention Force of CAD/CAM Telescopic Crowns: A Focused Review of In Vitro Studies. J Clin Med. 2021;10(19):4429.', 'https://doi.org/10.3390/jcm10194429', true),
    R(83, 'Schimmel M, Walther M, Al-Haj Husain N, Igarashi K, Wittneben J, Abou-Ayash S. Retention forces between primary and secondary CAD/CAM manufactured telescopic crowns: an in vitro comparison of common material combinations. Clin Oral Investig. 2021;25(11):6297-6307.', 'https://doi.org/10.1007/s00784-021-03928-2', true),
    R(84, 'Tasopoulos T, Zoidis P, Shahin H, Kouveliotis G, Rizou V, Naka O. Snap-On PMMA Provisional Restorations in a Full Digital Workflow for the Rehabilitation of Worn Dentition: A Clinical Report. J Esthet Restor Dent. 2026;38(1):25-33.', 'https://doi.org/10.1111/jerd.70040', true),
    R(85, 'Samman M, Tashkandi A, Alsharif M, Ashi H, Bahanan L. User Insights into Fake Snap-on Veneers: Perceptions and Experiences. Clin Cosmet Investig Dent. 2024;16:419-429.', 'https://doi.org/10.2147/CCIDE.S489013', true),
    R(86, 'Liu Y, Fang M, Zhao R, Liu H, Li K, Tian M, Niu L, Xie R, Bai S. Clinical Applications of Polyetheretherketone in Removable Dental Prostheses: Accuracy, Characteristics, and Performance. Polymers (Basel). 2022;14(21):4615.', 'https://doi.org/10.3390/polym14214615', true),
    R(87, 'Abd Allah DAEM, Nawar NH, Abdelfattah AM. Effect of two esthetic digitally produced materials used in fabrication of extracoronal attachments on the strain of abutment teeth and residual ridge in distal extension removable partial dentures. BMC Oral Health. 2024;24:760.', 'https://doi.org/10.1186/s12903-024-04477-2', true),
    R(88, 'Deste Gokay G, Ozkir SE, Wolf TG, Gokcimen G, Ronay V, Bilhan H. The Effect of Denture Cleansing Solutions on the Retention of Precision Attachments: An In Vitro Study. Int J Environ Res Public Health. 2022;19(7):4345.', 'https://doi.org/10.3390/ijerph19074345', true),
    R(89, 'Feng Y, Feng Z, Li J, Chen J, et al. Expert consensus on digital restoration of complete dentures. Int J Oral Sci. 2025;17:58.', 'https://doi.org/10.1038/s41368-025-00388-2', true),
    R(90, 'Han W, Li Y, Zhang Y, Lv Y, et al. Design and fabrication of complete dentures using CAD/CAM technology. Medicine (Baltimore). 2017;96(1):e5435.', 'https://doi.org/10.1097/MD.0000000000005435', true),
    R(91, 'Zheng J, Aarts JM, Ma S, Waddell JN, Choi JJE. Fatigue behavior of removable partial denture cast and laser-sintered cobalt-chromium (CoCr) and polyetheretherketone (PEEK) clasp materials. Clin Exp Dent Res. 2022;8(6):1496-1504.', 'https://doi.org/10.1002/cre2.645', true),
    R(92, 'Vaddamanu SK, Alhamoudi FH, Chaturvedi S, et al. Retentive Forces and Deformation of Fitting Surface in RPD Clasp Made of Polyether-Ether-Ketone (PEEK). Polymers (Basel). 2023;15(4):956.', 'https://doi.org/10.3390/polym15040956', true),
    R(93, 'Tavakolizadeh S, Razaghi MJ, Pakravan P, et al. Effect of multiple pouring on the accuracy of casts made using 3D-printed custom trays with different spacer thicknesses: A research study. J Dent Res Dent Clin Dent Prospects. 2020;14(1):37-40.', 'https://doi.org/10.34172/joddd.2020.005', true),
    R(94, 'Guan X, Beh YH, Tew IM. Two- and Three-Dimensional Accuracy of Tooth Reduction Depths in Guided Versus Conventional Veneer Preparation: An In Vitro Study. Appl Sci. 2026;16(3):1488.', 'https://doi.org/10.3390/app16031488', true),
    R(95, 'Coachman C, Salama M, Garber D, Calamita M, Salama H, Cabral G. Prosthetic gingival reconstruction in a fixed partial restoration. Part 1: introduction to artificial gingiva as an alternative therapy. Int J Periodontics Restorative Dent. 2009;29(5):471-477.', 'https://pubmed.ncbi.nlm.nih.gov/19888490/', false),
    R(96, 'Coachman C, Salama M, Garber D, Calamita M, Salama H, Cabral G. Prosthetic gingival reconstruction in fixed partial restorations. Part 3: laboratory procedures and maintenance. Int J Periodontics Restorative Dent. 2010;30(1):19-29.', 'https://pubmed.ncbi.nlm.nih.gov/20224828/', false),
];
