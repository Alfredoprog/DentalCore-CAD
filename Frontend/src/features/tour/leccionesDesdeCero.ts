import type { PasoGuia } from './leccionesCad';

/**
 * «DESDE CERO»: el capítulo para quien nunca usó un programa de diseño dental. Se abre desde la bienvenida y desde la
 * «Guía» de cada pantalla.
 *
 * No hay nada que tildar solo (no depende del estado de ninguna pantalla), y las mismas reglas que `leccionesCad.ts`:
 * ningún número clínico, lo que depende del material «lo declara el fabricante», y ningún nombre de otro programa.
 *
 * Los `videos` son clips grabados con la app (scripts/grabar_tour.mjs); créditos en public/tour/CREDITOS.md.
 */

export const DESDE_CERO: PasoGuia<null>[] = [
    {
        titulo: 'Qué es el CAD/CAM dental',
        icono: 'school',
        objetivo: 'Entender qué hace este programa y en qué parte del trabajo entra.',
        videos: [{ src: 'tour/inicio-trabajos.mp4', titulo: 'Las pantallas del programa y el menú Trabajos' }],
        queHacer: [
            { texto: 'Leé «Para qué sirve»: en tres líneas está todo el camino de un trabajo.' },
            { texto: 'Mirá la barra de arriba de la pantalla de diseño: los pasos (Caso, Margen, Corona, Oclusión, Sólido, Modelo, Enviar) se hacen de izquierda a derecha.' },
            { texto: 'Abrí el menú «Trabajos» (arriba) para ver las otras pantallas: Férula, Barra sobre implantes, Esquelético, Cubeta individual, Prótesis total, Encerado diagnóstico y Disco de fresado. Desde cada una, «Diseño» te devuelve.' },
            { texto: '¿No sabés dónde está algo? «Buscar» (o ⌘K / Ctrl+K, desde cualquier pantalla): escribí «cubeta», «carilla» o «margen» y Enter te lleva al trabajo, al tipo de diseño o al capítulo del manual.' },
            { texto: 'En cada pantalla, el botón «Guía» abre los pasos de esa pantalla. Las casillas de color se tildan solas cuando hacés lo que piden.' },
        ],
        paraQue: [
            'Un trabajo digital tiene tres etapas: se escanea la boca (escáner intraoral), se diseña la pieza en la computadora (CAD, diseño asistido por computadora) y se fabrica con una fresadora o una impresora 3D (CAM, fabricación asistida por computadora).',
            'Este programa es la etapa del medio: recibe los archivos del escáner y entrega los archivos que lee la máquina, con lo que se midió.',
            'No reemplaza el criterio clínico: dónde va el margen, qué material, qué medidas, lo decide una persona. El programa construye, mide y avisa.',
        ],
        conceptos: [
            { termino: 'CAD', def: 'Diseño asistido por computadora: dibujar la pieza en 3D.' },
            { termino: 'CAM', def: 'Fabricación asistida por computadora: fresar o imprimir la pieza diseñada.' },
            { termino: 'Escáner intraoral', def: 'Cámara que se pasa por la boca y arma un modelo 3D de los dientes y la encía.' },
            { termino: 'Motor', def: 'La parte del programa que hace los cálculos y las mediciones. Es la que escribe los avisos.' },
        ],
        errores: [
            'Pensar que el programa decide el tratamiento: sólo construye lo que se le pide y dice si se puede fabricar.',
            'Saltear pasos: cada uno trabaja sobre lo que sale del anterior.',
        ],
    },
    {
        titulo: 'El escaneo y el archivo STL',
        icono: 'deployed_code',
        objetivo: 'Saber qué archivos llegan del escáner y cuál es cuál.',
        videos: [{ src: 'tour/caso-subir.mp4', titulo: 'Cargar los archivos del caso y ver cuál es cuál' }],
        queHacer: [
            { texto: 'Pedí al consultorio (o exportá del escáner) la carpeta del caso: suele traer una arcada superior, una inferior y uno o más registros de mordida.' },
            { texto: 'Cargala en la pantalla que vas a usar: arrastrá los archivos al recuadro, o «Elegir archivos» o «Carpeta».' },
            { texto: 'Mirá la ficha de cada archivo: dice qué cree el programa que es. Si dice «propuesta», lo dedujo por la forma y no por el nombre: confirmalo vos mirándolo.' },
        ],
        paraQue: [
            'El escáner exporta cada arcada como un archivo 3D, casi siempre STL (a veces PLY u OBJ). Un STL es una superficie hecha de miles de triángulos: no tiene nombre de paciente, ni qué diente es, ni color clínico.',
            'Por eso el programa tiene que deducir qué es cada archivo, y por eso te pide que lo confirmes.',
            'El registro de mordida es un escaneo de las caras de afuera de los dientes con la boca cerrada. Sirve para poner una arcada contra la otra en la posición correcta.',
        ],
        conceptos: [
            { termino: 'STL / PLY / OBJ', def: 'Formatos de archivo 3D. STL es el más común en odontología: lo leen el escáner, el programa y la fresadora.' },
            { termino: 'Malla', def: 'La superficie del escaneo, hecha de puntos (vértices) unidos en triángulos.' },
            { termino: 'Arcada', def: 'Todos los dientes de arriba (maxilar) o de abajo (mandíbula), con su encía.' },
            { termino: 'Registro de mordida', def: 'Escaneo de las caras de afuera con la boca cerrada. Ubica las dos arcadas una contra otra.' },
            { termino: 'Pre-Op', def: 'Escaneo de los dientes antes de tallarlos. Para carillas, es la forma que se copia.' },
        ],
        errores: [
            'Abrir el registro de mordida como si fuera una arcada: es sólo una franja de las caras de afuera.',
            'Confiar en el nombre del archivo: cada escáner los nombra distinto. Miralo en 3D.',
        ],
    },
    {
        titulo: 'Moverse en 3D',
        icono: '3d_rotation',
        objetivo: 'Girar, desplazar y acercar el modelo con el mouse o el trackpad, y no confundir girar con marcar.',
        videos: [{ src: 'tour/caso-3d.mp4', titulo: 'Girar, desplazar y acercar el modelo' }],
        queHacer: [
            { texto: 'Mouse: botón izquierdo y arrastrar = girar. Botón derecho y arrastrar = desplazar. Rueda = acercar y alejar.' },
            { texto: 'Trackpad: apretá y arrastrá con un dedo = girar. Dos dedos hacia arriba o abajo, o pellizcar = acercar y alejar. Mantené Mayúscula (Shift) apretada y arrastrá = desplazar.' },
            { texto: 'Un clic SIN arrastrar marca un punto (un anclaje del margen, un implante, el borde de la férula), sólo cuando la pantalla está esperando puntos. Arrastrar nunca marca: siempre gira.' },
            { texto: 'Con «Capas» (arriba a la derecha del lienzo) ocultás o volvés transparente el escaneo, el antagonista o la pieza. Sólo cambia lo que ves, no ninguna medida.' },
            { texto: 'En «Capas», el sombreado: «Suave» para trabajar, «Facetas» y «Malla» para ver el triangulado, y «Realista» —esmalte con brillo y encía rosa— para mostrarle el diseño al paciente o al laboratorio. Tampoco cambia ninguna medida.' },
            { texto: 'En la pantalla de diseño, a la izquierda del lienzo: la regla mide (dos clics, distancia; tres, el ángulo del medio) y la tijera corta la vista con un plano para mirar adentro.' },
        ],
        paraQue: [
            'Un diseño se juzga girándolo: una línea que se ve perfecta de frente puede estar mal del otro lado. Acostumbrate a dar la vuelta completa antes de confirmar.',
            'Acercarse mucho ayuda a marcar puntos finos; alejarse, a ver si la pieza está bien ubicada en la arcada.',
        ],
        conceptos: [
            { termino: 'Girar (orbitar)', def: 'Rotar la vista alrededor del modelo.' },
            { termino: 'Desplazar', def: 'Correr la vista de costado o arriba-abajo sin girar.' },
            { termino: 'Opacidad', def: 'Cuánto tapa un objeto. Bajarla lo vuelve transparente para ver lo que hay detrás.' },
        ],
        errores: [
            'Arrastrar cuando querías marcar un punto: no marca, gira. Hacé un clic quieto.',
            'Decidir mirando desde un solo lado.',
            'Perder el modelo de vista por alejarte o desplazarte de más: acercá con la rueda y girá hasta encontrarlo.',
        ],
    },
    {
        titulo: 'Qué trabajo es cada uno',
        icono: 'dentistry',
        objetivo: 'Saber para qué sirve cada trabajo y en qué pantalla se hace.',
        videos: [{ src: 'tour/inicio-trabajos.mp4', titulo: 'Dónde se elige cada trabajo' }],
        queHacer: [
            { texto: 'Corona, carilla, incrustación y onlay: pantalla de diseño, eligiendo el tipo arriba a la izquierda de los pasos.' },
            { texto: 'Puente: pantalla de diseño, con «Corona»; cada pilar se diseña como una corona y en «Sólido» se arma el puente.' },
            { texto: 'Modelo y troquel: pantalla de diseño, paso «Modelo».' },
            { texto: 'Férula, barra sobre implantes, esquelético, cubeta, llave de reducción, prótesis total, encerado diagnóstico y disco de fresado: menú «Trabajos», arriba (o «Buscar», ⌘K).' },
            { texto: 'Mirá la pestaña «Conceptos» de esta lección: hay una línea por trabajo.' },
        ],
        paraQue: [
            'Cada trabajo resuelve un problema distinto: reponer la parte de un diente que se perdió (corona, incrustación, onlay), cambiar la cara visible de un diente (carilla), reponer dientes que faltan (puente, barra con su prótesis), proteger los dientes (férula), planear antes de tallar (encerado) o fabricar (modelo, troquel, disco).',
            'Cuál conviene en cada paciente lo decide el profesional. Acá se aprende a diseñarlos.',
        ],
        conceptos: [
            { termino: 'Corona', def: 'Cubre todo el diente tallado (el muñón), como un capuchón.' },
            { termino: 'Carilla', def: 'Lámina fina pegada en la cara de afuera de un diente anterior, para cambiar su forma o su color.' },
            { termino: 'Incrustación (inlay)', def: 'Rellena una cavidad tallada dentro del diente, sin cubrir cúspides.' },
            { termino: 'Onlay', def: 'Como la incrustación, pero cubre una o más cúspides.' },
            { termino: 'Puente', def: 'Repone dientes que faltan apoyándose en dientes tallados a los lados (pilares); los de relleno se llaman pónticos.' },
            { termino: 'Férula', def: 'Placa rígida y removible que cubre las caras de masticación de una arcada.' },
            { termino: 'Barra sobre implantes', def: 'Estructura que une varios implantes; sobre ella se traba una prótesis removible.' },
            { termino: 'Encerado diagnóstico', def: 'La forma final propuesta, hecha antes de tallar, para mostrarla y probarla en boca.' },
            { termino: 'Modelo y troquel', def: 'El modelo es la arcada impresa; el troquel, el diente tallado recortado para sacarlo y ponerlo.' },
            { termino: 'Disco', def: 'El bloque de material de donde la fresadora talla las piezas; acá se acomodan varias juntas.' },
        ],
        errores: [
            'Buscar la férula o la barra en los pasos de la pantalla de diseño: están en el menú «Trabajos».',
            'Elegir «Carilla» para un diente que necesita cubrirse entero: eso es una corona.',
        ],
    },
    {
        titulo: 'Cómo piensa el programa',
        icono: 'rule',
        objetivo: 'Entender por qué pide fuentes, qué es una propuesta y qué hacer con un aviso.',
        videos: [{ src: 'tour/ferula-cotas.mp4', titulo: 'Cotas con su fuente: nada viene cargado' }, { src: 'tour/barra-cotas.mp4', titulo: 'Leer un aviso: qué no aprobó y por qué' }],
        queHacer: [
            { texto: 'Cuando un campo de medida está vacío, no es un error del programa: esa medida la tenés que escribir vos, con su fuente.' },
            { texto: 'Cuando algo dice «propuesta» o «prop.», miralo y confirmalo o corregilo.' },
            { texto: 'Cuando aparece un aviso, leelo entero: dice qué pasa y qué corregir. Corregí y volvé a tocar el botón del paso.' },
        ],
        paraQue: [
            'Las medidas que dependen del material, de la fresa o del laboratorio (espacio de cemento, grosor mínimo, holguras) no vienen cargadas: las declara el fabricante o el protocolo, y vos escribís de dónde salen. Un número de ejemplo termina copiado en un paciente; un campo vacío se ve.',
            'Una propuesta es algo que el programa calculó solo (qué archivo es cada uno, el giro de una corona, el borde de una férula). Ayuda a no empezar de cero, pero puede equivocarse, y nunca avanza sin que una persona la confirme.',
            'Los avisos los escribe el Motor junto con lo que midió. Si algo no aprueba, el archivo para fabricar no sale: un archivo con una advertencia al costado se termina fabricando igual.',
        ],
        conceptos: [
            { termino: 'Fuente', def: 'De dónde sale un número: las instrucciones del fabricante, un artículo, el protocolo del laboratorio.' },
            { termino: 'Propuesta', def: 'Algo calculado por el programa que espera tu confirmación.' },
            { termino: 'Aprueba', def: 'Que lo medido cumple todo lo que se declaró. Si no aprueba, no se exporta.' },
            { termino: 'Aviso', def: 'Texto del Motor que dice qué pasó y qué corregir.' },
        ],
        errores: [
            'Escribir cualquier cosa en «Fuente» para que se habilite el botón: la fuente queda en el archivo que recibe el laboratorio.',
            'Copiar medidas de otro caso o de otro material.',
            'Pensar que el programa «no exporta» por una falla: casi siempre algo no aprobó, y el motivo está escrito.',
        ],
    },
    {
        titulo: 'Glosario',
        icono: 'menu_book',
        objetivo: 'Las palabras que vas a ver en el programa, en una sola lista.',
        // videos: no hacen falta
        videos: [],
        queHacer: [
            { texto: 'Abrí la pestaña «Conceptos»: están ordenadas alfabéticamente.' },
            { texto: 'Cada paso de cada pantalla tiene además sus conceptos propios, en la misma pestaña de su guía.' },
        ],
        paraQue: [
            'Volvé acá cada vez que una palabra no te suene. Si falta alguna, avisanos con «Reportar / sugerir» (arriba, en la pantalla de diseño).',
        ],
        conceptos: [
            { termino: 'Anclaje', def: 'Cada punto que marcás con un clic; una curva (el margen, el borde) pasa por todos.' },
            { termino: 'Antagonista', def: 'La arcada de enfrente.' },
            { termino: 'Arcada', def: 'Los dientes de arriba (maxilar) o de abajo (mandíbula), con su encía.' },
            { termino: 'Cúspide', def: 'Cada punta de la cara de masticación de un diente posterior.' },
            { termino: 'Eje de inserción', def: 'La dirección en la que una pieza entra y sale.' },
            { termino: 'Espaciador', def: 'El espacio que se deja para el cemento entre la pieza y el diente.' },
            { termino: 'Estanca', def: 'Malla cerrada, sin agujeros: la que una máquina puede fabricar.' },
            { termino: 'FDI', def: 'Numeración de dos dígitos: cuadrante (1 a 4) y diente desde la línea media (1 a 8). Ej.: 16 = primer molar superior derecho.' },
            { termino: 'Fresa', def: 'La herramienta que gira y talla la pieza en la fresadora.' },
            { termino: 'IFU', def: 'Instrucciones de uso del fabricante de un material.' },
            { termino: 'Intradós', def: 'La cara interna de una pieza, la que apoya sobre el diente.' },
            { termino: 'Malla', def: 'Superficie 3D hecha de triángulos.' },
            { termino: 'Lienzo', def: 'El área grande del centro de la pantalla, donde se ve y se gira el modelo 3D.' },
            { termino: 'Interproximal', def: 'Entre dos dientes vecinos, donde se tocan. Es la zona más difícil de escanear y de marcar.' },
            { termino: 'Cáscara', def: 'La corona ya como pieza sólida, con cara de afuera y de adentro: lo que se mide, se retoca y se fabrica.' },
            { termino: 'Margen', def: 'La línea donde termina la preparación y donde tiene que terminar la pieza.' },
            { termino: 'Mesial / distal', def: 'Hacia la línea media de la arcada / hacia atrás.' },
            { termino: 'Muñón', def: 'Lo que queda del diente después de tallarlo para una corona.' },
            { termino: 'Oclusal / incisal', def: 'La cara de masticación de un posterior / el borde de corte de un anterior.' },
            { termino: 'Oclusión', def: 'Cómo se tocan los dientes de arriba y de abajo al cerrar.' },
            { termino: 'Pilar', def: 'Diente o implante sobre el que apoya un puente o una barra.' },
            { termino: 'Póntico', def: 'Diente de un puente que reemplaza al que falta.' },
            { termino: 'Preparación (tallado)', def: 'El desgaste que se le hace al diente para recibir la pieza.' },
            { termino: 'Retención (socavado)', def: 'Zona que queda escondida debajo del ecuador del diente, vista desde el eje de inserción.' },
            { termino: 'Sólido', def: 'La pieza cerrada, con cara de afuera y de adentro, lista para fabricar.' },
            { termino: 'Troquel', def: 'El diente tallado recortado del modelo para sacarlo y volver a ponerlo.' },
            { termino: 'µm (micrómetro)', def: 'La milésima parte de un milímetro.' },
            { termino: 'Vestibular / lingual / palatino', def: 'La cara hacia el labio o la mejilla / hacia la lengua (abajo) / hacia el paladar (arriba).' },
        ],
        errores: [
            'Confundir mesial con vestibular: mesial es hacia la línea media; vestibular, hacia afuera.',
        ],
    },
];
