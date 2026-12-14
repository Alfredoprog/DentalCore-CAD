import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DEL ENCERADO DIAGNÓSTICO (`PantallaEncerado.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: ningún número sin fuente (la base del modelo es de la impresora o del laboratorio).
 * Los avisos y lo medido son del Motor (`encerado.py`, `modelo_imprimible.py`).
 *
 * Los `videos` son clips grabados con la app (scripts/grabar_trabajos.mjs); créditos en public/tour/CREDITOS.md.
 */

export interface ProgresoEncerado {
    archivos: boolean;
    arcada: boolean;
    antagonista: boolean;
    piezas: number;
    medido: boolean;
    modelo: boolean;
    modeloAprueba: boolean;
    maryland: boolean;
    marylandAprueba: boolean;
}

export const pasoEncerado = (p: ProgresoEncerado) => (!p.arcada ? 0 : p.piezas === 0 ? 1 : !p.medido ? 2 : 4);

export const LECCIONES_ENCERADO: PasoGuia<ProgresoEncerado>[] = [
    {
        titulo: 'Arcada y antagonista',
        icono: 'folder_open',
        objetivo: 'Cargar los escaneos y elegir la arcada que se va a encerar.',
        videos: [{ src: 'tour/encerado-arcada.mp4', titulo: 'Cargar la arcada y la vista oclusal' }],
        queHacer: [
            { texto: 'Si el lienzo muestra el recuadro para soltar archivos, arrastrá ahí los escaneos (o tocá «Elegir archivos» o «Carpeta»). Lo que abriste en la pantalla de diseño no pasa solo a ésta.',
              hecho: (p) => p.archivos },
            { texto: 'Tocá la ficha de la arcada que vas a encerar. En la grilla de dientes, arriba están los superiores (17 a 27) y abajo los inferiores (47 a 37): elegí los de la arcada que abriste.', hecho: (p) => p.arcada },
            { texto: 'Opcional: en «Antagonista» elegí la arcada de enfrente. Sirve para medir si las piezas nuevas se meten en los dientes de abajo.',
              hecho: (p) => p.antagonista },
            { texto: 'Si elegiste mal, «Cambiar» vuelve a la lista. Si ya encerabas, antes guardá (paso 2).' },
        ],
        paraQue: [
            'Un encerado diagnóstico es la forma propuesta de los dientes, hecha antes de tocar al paciente. Sirve para mostrarle el resultado y para hacer una llave de silicona con la que se prueba esa forma en la boca (mock-up).',
            'Acá se hace con dientes de biblioteca que se ponen sobre el escaneo y se mueven, giran y agrandan a mano.',
            'Sin antagonista se puede encerar igual, pero no se mide si una pieza nueva choca con los dientes de enfrente.',
        ],
        conceptos: [
            { termino: 'Encerado diagnóstico', def: 'La forma final propuesta, hecha sobre el modelo antes del tratamiento.' },
            { termino: 'Mock-up', def: 'Prueba en boca de esa forma, con un material provisorio cargado en una llave.' },
            { termino: 'Llave de silicona', def: 'Molde tomado del modelo con el encerado. Se carga con el material provisorio y se lleva a la boca.' },
        ],
        errores: [
            'Elegir dientes de la otra arcada: si cargaste la inferior, poné piezas de la fila de abajo (31 a 47).',
            'Abrir el registro de mordida (sólo las caras de afuera) en vez de la arcada completa.',
        ],
    },
    {
        titulo: 'Poner piezas',
        icono: 'add_circle',
        objetivo: 'Poner los dientes de biblioteca sobre la arcada, de a uno o de a pares.',
        videos: [{ src: 'tour/encerado-poner.mp4', titulo: 'Poner una pieza con simetría y guardar' },
                 { src: 'tour/encerado-linea-media.mp4', titulo: 'Corregir la línea media' }],
        queHacer: [
            { texto: 'Elegí la pieza en la grilla (numeración FDI). Las que ya pusiste quedan sombreadas.' },
            { texto: 'Debajo de la grilla, elegí la forma de los dientes (el mismo diente con otro contorno) ANTES de poner el primero: todo el encerado va con la misma forma, y para cambiarla hay que quitar las piezas.' },
            { texto: '«Simetría bilateral» viene tildada: al poner una pieza pone también la del otro lado (por ejemplo, el 11 y el 21). La primera vez tarda unos segundos.' },
            { texto: 'Tocá «Poner la …: clic en su cara incisal u oclusal» y hacé UN clic sobre el borde incisal o la cara de masticación de ese diente en el escaneo. Un clic sobre una cara lateral no sirve y se rechaza.',
              hecho: (p) => p.piezas > 0 },
            { texto: 'Si la pieza queda adentro del diente y no se ve, abrí «Capas» (arriba a la derecha) y bajá la opacidad del escaneo.' },
            { texto: 'Si la línea media de los dientes no coincide con el centro de la arcada, tocá «Marcar la línea media» y hacé un clic entre los dos centrales: las piezas del otro lado se rehacen.' },
            { texto: '«Quitar la …» saca la pieza elegida. «Guardar el encerado» lo guarda al lado del archivo de la arcada; «Abrir el guardado» lo recupera, sólo sobre esa misma arcada.' },
        ],
        paraQue: [
            'La pieza de biblioteca se pone a su tamaño original, con la punta a la altura del clic: es un punto de partida, no una propuesta clínica.',
            'Con simetría, la pieza del otro lado sale de reflejar la arcada sobre sí misma. El espejo refleja la arcada, no la sonrisa: si la línea media de los dientes está corrida, la del otro lado sale corrida, y para eso está «Marcar la línea media».',
        ],
        conceptos: [
            { termino: 'FDI', def: 'Numeración de dos dígitos: cuadrante (1 superior derecho, 2 superior izquierdo, 3 inferior izquierdo, 4 inferior derecho) y diente desde la línea media (1 central … 7 segundo molar). Ej.: 11 = central superior derecho.' },
            { termino: 'Contralateral', def: 'El mismo diente del otro lado (el 21 es el contralateral del 11).' },
            { termino: 'Simetría bilateral', def: 'Poner y mover la pieza del otro lado en espejo, automáticamente.' },
            { termino: 'Línea media', def: 'La línea entre los dos incisivos centrales.' },
            { termino: 'Incisal / oclusal', def: 'Incisal es el borde de corte de un diente anterior; oclusal, la cara de masticación de un posterior.' },
        ],
        errores: [
            'Hacer clic sobre la cara de afuera o de adentro del diente: el clic tiene que caer arriba, en el borde o la cara de masticación.',
            'Salir de la pantalla sin «Guardar el encerado».',
            'Intentar abrir un encerado guardado sobre otra arcada: está atado a ese archivo y no se abre.',
        ],
    },
    {
        titulo: 'Mover',
        icono: 'open_with',
        objetivo: 'Ajustar la posición, el giro, el tamaño y la forma de la pieza elegida.',
        videos: [{ src: 'tour/encerado-mover.mp4', titulo: 'Mover, cambiar el tamaño, cadena y pincel' }],
        queHacer: [
            { texto: 'Este bloque («3 · Mover la …») aparece cuando la pieza elegida en la grilla ya está puesta. Para mover otra, elegila en la grilla.' },
            { texto: 'En «Paso» escribí cuánto se mueve cada toque. El mismo número vale como milímetros al correr; multiplicado por 10, como grados al girar y como porcentaje al cambiar el tamaño.' },
            { texto: 'Cada fila mueve en una dirección: «Vestibular» (hacia el labio), «Mesial» (hacia la línea media) y «Oclusal» (hacia la mordida); + va en esa dirección y − en la contraria. ↺ ↻ la giran en su eje; «Tamaño» − + la achica o la agranda.' },
            { texto: '«En cadena» mueve todas las piezas juntas. Con simetría, la del otro lado se mueve en espejo.' },
            { texto: 'Esculpir: elegí «agregar», «quitar» o «alisar», ajustá el radio y la fuerza (o cuánto, al alisar) y hacé clic sobre la pieza: cada clic es un toque. Tocá otra vez el pincel elegido para soltarlo.' },
        ],
        paraQue: [
            'Una pieza de biblioteca casi nunca calza a la primera: hay que llevarla a la posición, el largo y el ancho que pide el caso.',
            'El pincel mueve sólo la cara del lado donde tocás, para no deformar la de enfrente en un diente fino. Con simetría, la del otro lado recibe el mismo toque reflejado.',
        ],
        conceptos: [
            { termino: 'Vestibular / mesial / oclusal', def: 'Hacia el labio o la mejilla / hacia la línea media / hacia la mordida.' },
            { termino: 'Escala', def: 'Agrandar o achicar la pieza entera, sin cambiar su forma.' },
            { termino: 'En cadena', def: 'El mismo movimiento aplicado a todas las piezas a la vez.' },
            { termino: 'Pincel', def: 'Herramienta de esculpido: agrega, quita o alisa material donde hacés clic, con una caída suave hasta el radio.' },
        ],
        errores: [
            'Usar un paso grande: la pieza salta. Empezá con uno chico y agrandalo si hace falta.',
            'Olvidarse de soltar el pincel: mientras está elegido, cada clic sobre la pieza la modifica.',
            'Juzgar la forma sólo de frente: girá la arcada y mirala desde incisal y de costado.',
        ],
    },
    {
        titulo: 'Medir y exportar',
        icono: 'straighten',
        objetivo: 'Medir lo que agrega cada pieza, si choca con el antagonista o con sus vecinas, y bajar los STL.',
        videos: [{ src: 'tour/encerado-medir.mp4', titulo: 'Cargar el antagonista, medir y bajar los STL' }],
        queHacer: [
            { texto: 'Tocá «4 · Medir y exportar».', hecho: (p) => p.medido },
            { texto: 'En «Medido sobre la malla», por cada pieza: cuánto agrega sobre el escaneo y, con antagonista, si se mete en él.' },
            { texto: 'Debajo, cada par de piezas vecinas: si «se pisan» o qué espacio queda entre ellas (tronera).' },
            { texto: 'Si una pieza dice «NO estanca», no sirve para fabricar: revisala antes de seguir.' },
            { texto: 'Bajá el STL de cada pieza o «Todas en un STL».' },
        ],
        paraQue: [
            '«Agrega» es cuánto sobresale la pieza del diente que hay: es lo que va a ocupar el material del mock-up.',
            'Si una pieza se mete en el antagonista, en boca el paciente no podría cerrar con ese mock-up.',
            'Dos piezas que se pisan no pueden existir así: una de las dos tiene que moverse o achicarse.',
        ],
        conceptos: [
            { termino: 'Tronera', def: 'El espacio en forma de V entre dos dientes vecinos, por debajo del punto donde se tocan.' },
            { termino: 'Estanca', def: 'Malla cerrada, sin agujeros: la que se puede imprimir.' },
        ],
        errores: [
            'Medir y después seguir moviendo: lo medido es de antes. Volvé a medir.',
            'Bajar los STL sin mirar si alguna pieza se mete en el antagonista o pisa a su vecina.',
        ],
    },
    {
        titulo: 'Modelo con el encerado',
        icono: 'view_in_ar',
        objetivo: 'Armar el modelo imprimible con las piezas unidas, para hacer la llave del mock-up.',
        videos: [{ src: 'tour/encerado-modelo.mp4', titulo: 'Armar el modelo con el encerado' }],
        queHacer: [
            { texto: 'Completá «Altura total» y «Base mínima» en mm. Salen de la impresora o del protocolo del laboratorio; pasá el mouse sobre cada una para ver qué es.' },
            { texto: 'Escribí la fuente (impresora, laboratorio…) y tocá «Armar el modelo».', hecho: (p) => p.modelo },
            { texto: 'Leé «El modelo aprueba» o «El modelo NO aprueba» y los avisos.', hecho: (p) => p.modeloAprueba },
            { texto: 'Tocá «Descargar STL».' },
        ],
        paraQue: [
            'El escaneo es una cáscara abierta: no se puede imprimir así. El modelo la cierra contra una base plana y le suma las piezas del encerado, para tener un objeto sólido.',
            'Sobre ese modelo impreso se toma la llave de silicona del mock-up.',
            'Va a un archivo aparte: el modelo del caso no cambia.',
        ],
        conceptos: [
            { termino: 'Modelo imprimible', def: 'La arcada convertida en un sólido cerrado con base, lista para impresión 3D.' },
            { termino: 'Base mínima', def: 'El grosor mínimo que tiene que quedar de base debajo del escaneo.' },
        ],
        errores: [
            'Dejar la fuente vacía: «Armar el modelo» no se habilita.',
            'Cambiar el encerado y usar el modelo de antes: armalo de nuevo.',
        ],
    },
    {
        titulo: 'Puente adhesivo (Maryland)',
        icono: 'link',
        objetivo: 'Convertir una pieza del encerado en un póntico pegado con un ala a la cara de adentro del diente vecino.',
        videos: [{ src: 'tour/encerado-maryland.mp4', titulo: 'Marcar el ala, completar con fuente y armar el puente' }],
        queHacer: [
            { texto: 'Poné con el encerado la pieza que falta (por ejemplo el 12), con un clic en el reborde del hueco. Ésa va a ser el póntico: el diente de mentira que llena el espacio. Sacá la simetría si el del otro lado está.' },
            { texto: 'En un hueco el clic cae en la encía y la pieza queda hundida (se pone con la punta a la altura del clic): subila con «Oclusal +» hasta la altura de sus vecinos.' },
            { texto: 'En «6 · Puente adhesivo (Maryland)» elegí el póntico en la lista.' },
            { texto: 'Tocá «Marcar dónde va el ala» y hacé UN clic sobre la cara de adentro (palatina arriba, lingual abajo) del diente vecino, a media altura. Girá la arcada para verla: desde adelante no se ve.' },
            { texto: 'Si el caso pide dos alas (un retenedor en cada vecino), tocá «Sumar un ala en el otro vecino» y hacé un clic en la cara de adentro del otro diente. Con un ala alcanza en la mayoría de los anteriores: duran más (ver «Un ala o dos»).' },
            { texto: 'Completá la extensión del ala (cuánto se aleja del clic), su espesor y el cemento, y el conector por área o por alto × ancho, como lo dé la fuente. Cada uno con su fuente: el fabricante del material o la literatura. Sin fuente no se arma.' },
            { texto: 'Si querés la base del póntico sobre el reborde, escribí a qué distancia (negativa la comprime: el póntico ovoide, sobre un reborde que se preparó para recibirlo) y su fuente. Vacío, queda como en el encerado.' },
            { texto: 'Tocá «Armar el puente adhesivo» (medio minuto).', hecho: (p) => p.maryland },
            { texto: 'Leé lo medido: la superficie de adhesión, el espesor del ala, el cemento real, la sección más angosta del conector y si es una sola pieza cerrada.', hecho: (p) => p.marylandAprueba },
            { texto: 'Bajá el STL.' },
        ],
        paraQue: [
            'Reemplaza un diente que falta sin tallar los vecinos, o casi: el ala se pega al esmalte de la cara de adentro de UN diente. Es la opción para un incisivo que falta en un paciente joven, o cuando no se puede poner un implante.',
            'El programa arma el ala siguiendo la cara del diente donde hiciste clic, pero no la deja subir al borde ni dar la vuelta por los costados (ahí la superficie gira y el ala se cortaría con la mordida o tocaría la encía).',
            'El conector no va recto: una recta del ala al póntico pasaría por adentro del diente. Rodea el ángulo del diente a una distancia igual a su radio más el cemento, por adentro del punto de contacto.',
            'Nada del ala ni del conector se mete en el diente: todo lo que quedaría a menos del cemento se recorta, y la sección del conector se mide DESPUÉS del recorte. Si el recorte le comió sección, lo dice.',
        ],
        conceptos: [
            { termino: 'Puente adhesivo (Maryland)', def: 'Prótesis fija que reemplaza un diente pegándose con alas al esmalte de los vecinos, sin coronas.' },
            { termino: 'Póntico ovoide', def: 'La base redondeada que se mete un poco en el reborde y simula que el diente sale de la encía. El programa mueve sólo la base (lo de arriba y los contactos no) y mide a qué distancia quedó.' },
            { termino: 'Un ala o dos', def: 'Con un ala sola (el póntico colgado de un vecino) el puente dura más que con dos: a 10 años sobrevivió el 94,4 % contra el 73,9 %; con dos alas se fracturaban los conectores (Kern y Sasse, 2011; ver el manual).' },
            { termino: 'Póntico', def: 'El diente artificial que ocupa el lugar del que falta.' },
            { termino: 'Conector', def: 'La unión entre el ala y el póntico. Es la parte que más se carga: su sección mínima la da el material, como área (mm²) o como alto × ancho (por ejemplo 3 × 2 mm en zirconia). El alto va en sentido ocluso-gingival.' },
            { termino: 'Cemento', def: 'El espacio entre el ala y el diente, que ocupa el cemento de resina.' },
        ],
        errores: [
            'Hacer clic en la cara de afuera del diente: el ala tiene que ir por dentro.',
            'Hacer clic junto al borde incisal: el ala queda corta.',
            'Poner valores sin la fuente de ESE material: la zirconia y el disilicato de litio piden conectores distintos.',
            'Marcar la segunda ala en el mismo diente: se niega; va en el otro vecino del póntico.',
            'Marcar el clic cerca de la punta del canino o pegado al póntico: el ala pasa el borde o se ve por la tronera. El programa mide cuánto se ve desde vestibular y avisa: marcalo más hacia la encía y más lejos del póntico, o achicá la extensión.',
        ],
    },
];
