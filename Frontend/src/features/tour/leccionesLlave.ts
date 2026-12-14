import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DE LA LLAVE DE REDUCCIÓN (`PantallaLlave.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: ningún número sin fuente. La holgura, la pared y el ancho de la ranura dependen de
 * la resina y de la impresora; la reducción mínima, del material de la restauración. Los avisos son del Motor
 * (`llave_reduccion.py`): acá se explica qué quieren decir.
 */

export interface ProgresoLlave {
    archivos: boolean;
    objetivo: boolean;
    tallada: boolean;
    eje: boolean;
    puntosBorde: number;
    medidas: boolean;
    ranuras: number;
    llave: boolean;
    aprueba: boolean;
}

export const pasoLlave = (p: ProgresoLlave) => (!p.objetivo ? 0 : !p.eje || p.puntosBorde < 3 ? 1 : !p.medidas ? 2 : !p.llave ? 3 : 4);

export const LECCIONES_LLAVE: PasoGuia<ProgresoLlave>[] = [
    {
        titulo: 'El objetivo y lo tallado',
        icono: 'folder_open',
        objetivo: 'Cargar la forma final (el encerado sobre la arcada) y, si ya está, el escaneo de los dientes tallados.',
        videos: [{ src: 'tour/llave.mp4', titulo: 'Llave de reducción, de punta a punta' }],
        queHacer: [
            { texto: 'Arrastrá los escaneos al recuadro punteado, o tocá «Elegir archivos».', hecho: (p) => p.archivos },
            { texto: 'Tocá la ficha del objetivo: el modelo del encerado (de «Encerado diagnóstico» → modelo) o el escaneo sano si la restauración repite la forma del diente.', hecho: (p) => p.objetivo },
            { texto: 'Opcional: si ya tallaste, elegí abajo el escaneo con los dientes tallados. Con él, la llave mide la reducción en cada ranura.', hecho: (p) => p.tallada },
        ],
        paraQue: [
            'Una llave de reducción (o guía de tallado) es una pieza que se apoya en los dientes y muestra dónde va a quedar la cara de afuera de la restauración. Con ella puesta sobre el diente tallado, el espacio que queda es el lugar del material: si es poco, la restauración queda fina o sobrecontorneada.',
            'Antes se hacía con silicona sobre el encerado de yeso, cortada en el medio. Acá se diseña sobre el encerado digital y se imprime.',
        ],
        conceptos: [
            { termino: 'Objetivo', def: 'La forma final que se busca: el encerado, o el diente sano si se restaura igual.' },
            { termino: 'Reducción', def: 'Cuánto se talla el diente: el espacio que va a ocupar el material de la restauración.' },
        ],
        errores: ['Usar como objetivo el escaneo con los dientes ya tallados: la llave copia lo tallado y no muestra nada.'],
    },
    {
        titulo: 'Vía de entrada y borde',
        icono: 'border_outer',
        objetivo: 'Que el programa proponga desde dónde entra la llave y hasta dónde llega.',
        queHacer: [
            { texto: 'Escribí cuántos mm adentro del borde del escaneo termina la llave y tocá «Proponer».', hecho: (p) => p.eje },
            { texto: 'Mirá el contorno: tiene que abarcar los dientes que se tallan y uno o dos vecinos de cada lado (ahí apoya). Si no, «Marcar a mano».', hecho: (p) => p.puntosBorde >= 3 },
            { texto: 'La vía de entrada es desde dónde se pone la llave (desde oclusal o incisal). Si quedó dada vuelta, «Invertir».' },
        ],
        paraQue: [
            'La llave apoya en los dientes que NO se tallan: por eso tiene que llegar a los vecinos. Sobre los que se tallan, su cara de adentro es el contorno final, y ahí no apoya.',
            'Los socavados se rellenan a lo largo de la vía de entrada, para que la llave entre y salga sin trabarse.',
        ],
        conceptos: [{ termino: 'Vía de entrada', def: 'La dirección en la que la llave se pone y se saca.' }],
        errores: ['Un borde que sólo cubre el diente a tallar: sin vecinos no hay dónde apoyar, y la llave se mueve.'],
    },
    {
        titulo: 'Medidas',
        icono: 'straighten',
        objetivo: 'Declarar la holgura, la pared y el ancho de la ranura, con su fuente.',
        queHacer: [
            { texto: 'Holgura de asiento: el espacio entre la llave y el objetivo para que entre sin forzar (depende de la resina y de la impresora). La pared y el mínimo, del fabricante de la resina.', hecho: (p) => p.medidas },
            { texto: 'Ancho de la ranura: por donde vas a mirar o meter la sonda.' },
            { texto: 'Opcional: la reducción mínima del material de la restauración (con su fuente). Si se carga y hay escaneo tallado, el programa avisa donde la reducción queda por debajo.' },
        ],
        paraQue: [
            'Con la sonda en la ranura se lee la reducción MÁS la holgura: por eso la holgura se declara y se mide.',
            'En un estudio de laboratorio, las guías impresas de pared de 2 mm con ventanas en la cara vestibular dieron reducciones más exactas que tallar a mano.',
        ],
        conceptos: [{ termino: 'Holgura de asiento', def: 'Lo que se deja entre la pieza impresa y el diente para que entre: la impresión nunca es exacta.' }],
        errores: ['Holgura cero: la llave impresa no entra, o entra forzada y se levanta, y entonces toda la medida está corrida.'],
    },
    {
        titulo: 'Las ranuras y los canales',
        icono: 'vertical_split',
        objetivo: 'Marcar dónde se corta la llave para ver la reducción.',
        queHacer: [
            { texto: 'Elegí el lado (vestibular para carillas y la cara de adelante; lingual para mirar por atrás) y tocá «Marcar ranuras».' },
            { texto: 'Elegí la forma. Vertical: clic en el borde incisal (o el surco central) de cada diente que se talla. Horizontal o cruz: escribí el largo y hacé clic sobre la cara, a la altura que querés ver.', hecho: (p) => p.ranuras > 0 },
            { texto: 'Opcional, los canales para la fresa: escribí el diámetro de la fresa, su largo del tope a la punta (del fabricante) y la profundidad con su fuente; tocá «Marcar canales» y hacé clic sobre la cara donde va cada uno.' },
            { texto: 'Tocá «Armar la llave».' },
        ],
        paraQue: [
            'Cada ranura corta la llave en el plano del medio del diente, de adelante hacia atrás, desde un poco más allá del borde incisal hasta afuera. En el corte se ve el perfil del contorno final; con la llave puesta, el hueco hasta el diente es lo que falta tallar (o lo que ya se talló).',
            'La otra mitad queda sin cortar y sostiene la llave en una pieza.',
            'La horizontal corta sólo la pared del lado elegido, en una banda a la altura del clic: se ve la reducción de la cara de lado a lado. La cruz suma una vertical del mismo largo, también sólo en esa pared: el techo queda.',
            'Cada canal es un agujero perpendicular a la cara con una torre alrededor: con el tope de la fresa apoyado arriba de la torre, la punta entra en el diente justo la profundidad pedida. Si la pared ya está más lejos que eso, la fresa no llega y el programa lo dice.',
        ],
        conceptos: [{ termino: 'Ranura', def: 'Un corte angosto en la llave por donde se ve el perfil o entra la sonda.' },
            { termino: 'Canal con tope', def: 'Un agujero guía para la fresa cuya cara de arriba frena su cuello: la profundidad del surco de orientación queda fija.' }],
        errores: ['Marcar la ranura sobre un diente que no se talla: ahí no hay nada que medir, y si hay escaneo tallado el Motor lo avisa.'],
    },
    {
        titulo: 'Armar y leer lo medido',
        icono: 'fact_check',
        objetivo: 'Que el programa arme la llave y medir lo que salió.',
        queHacer: [
            { texto: 'Leé lo medido: la holgura real y, si cargaste lo tallado, la reducción en cada ranura (caras oclusales o incisales y axiales).', hecho: (p) => p.llave },
            { texto: 'Si aprueba, bajá el STL para imprimir.', hecho: (p) => p.aprueba },
        ],
        paraQue: [
            'La reducción se informa con su mediana, su rango y lo que pasa el 90 % de los puntos: hacia el margen siempre baja a cero (ahí termina la preparación), así que el mínimo solo no dice nada.',
        ],
        conceptos: [{ termino: 'Mediana', def: 'El valor del medio: la mitad de los puntos tiene más, la otra mitad menos.' }],
        errores: ['Leer la reducción mínima como un error: es el borde de la preparación. Mirá la mediana y el 90 %.'],
    },
    {
        titulo: 'Guías por etapa (carilla)',
        icono: 'stacks',
        objetivo: 'Una guía por cada paso del tallado de una carilla, cada una con la ventana de lo que se talla en ese paso.',
        queHacer: [
            { texto: 'Con la vía de entrada, el borde y las medidas listas, escribí el ancho de cada ventana (el del diente a lo largo de la arcada).' },
            { texto: 'Marcá tres puntos del diente: el borde incisal, la división de la cara vestibular (donde se separan los dos planos) y el margen.' },
            { texto: 'Escribí la profundidad de cada etapa que vas a hacer y su fuente: incisal, vestibular mitad incisal, vestibular mitad cervical y margen. Las que quedan vacías no se arman.' },
            { texto: 'Tocá «Armar las guías»: sale una llave por etapa, con su número de orden grabado en hueco sobre el techo, encima del vecino (si la pared no alcanza para el hueco más el mínimo del material, no lo graba y avisa). Tocá cada una para verla y bajá su STL.' },
        ],
        paraQue: [
            'Es el método de las plantillas por etapa: cada una asienta sola sobre el modelo con la vía de entrada y guía un paso (Guan X y col., Appl Sci 2025;15(9):4975). Con guías así, la profundidad tallada salió más cerca de la pedida que a mano alzada, con la llave de silicona o con una guía en cruz (Guan X y col., Appl Sci 2026;16(3):1488, in vitro).',
            'La incisal es una ventana de lado a lado: su piso queda a la profundidad pedida debajo del borde. Las vestibulares sacan sólo la pared de su mitad, así que la cara se talla en dos planos que siguen la curva del diente. La del margen es una banda angosta sobre él.',
            'Si cargaste el escaneo tallado, cada guía mide la reducción en su ventana (la incisal en las caras incisales, las demás en las axiales) contra la pedida y avisa si quedó menos.',
        ],
        conceptos: [{ termino: 'Dos planos vestibulares', def: 'La cara vestibular de un incisivo es curva: se talla en una mitad incisal y una cervical con distinta inclinación, para que la reducción sea pareja.' }],
        errores: ['Usar la misma guía para todos los pasos: la ventana de un paso deja tallar de más en el siguiente.', 'Marcar la división más cerca del borde que la reducción incisal: la guía se niega, porque la ventana incisal se comería la mitad vestibular.'],
    },
];
