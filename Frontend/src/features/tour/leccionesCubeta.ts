import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DE LA CUBETA INDIVIDUAL (`PantallaCubeta.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: ningún número sin fuente. El espaciador y la pared dependen del material de
 * impresión y de la resina, y se explican como «lo decide el profesional» o «lo declara el fabricante». Los avisos son
 * del Motor (`cubeta.py`): acá se explica qué quieren decir.
 */

export interface ProgresoCubeta {
    archivos: boolean;
    arcada: boolean;
    eje: boolean;
    puntosBorde: number;
    medidas: boolean;
    topes: number;
    mango: boolean;
    cubeta: boolean;
    aprueba: boolean;
}

export const pasoCubeta = (p: ProgresoCubeta) => (!p.arcada ? 0 : !p.eje || p.puntosBorde < 3 ? 1 : !p.medidas ? 2 : !p.cubeta ? 3 : 4);

export const LECCIONES_CUBETA: PasoGuia<ProgresoCubeta>[] = [
    {
        titulo: 'La arcada',
        icono: 'folder_open',
        objetivo: 'Cargar el escaneo (o el modelo escaneado) de la arcada a la que se le va a tomar la impresión.',
        videos: [{ src: 'tour/cubeta.mp4', titulo: 'Cubeta individual, de punta a punta' }],
        queHacer: [
            { texto: 'Arrastrá el escaneo al recuadro punteado, o tocá «Elegir archivos».', hecho: (p) => p.archivos },
            { texto: 'Tocá la ficha del escaneo. A la izquierda aparece «1 · Arcada».', hecho: (p) => p.arcada },
            { texto: 'Si el escaneo tiene agujeros, cerralos antes con el editor de mallas (pantalla de diseño): debajo de un agujero la cubeta copia el borde del agujero y el Motor lo avisa.' },
        ],
        paraQue: [
            'Una cubeta individual es una cubeta de impresión hecha a la medida de la boca del paciente, sobre un modelo previo. A diferencia de la cubeta de stock (la de metal o plástico, en talles), deja el mismo espesor de material en todos lados: el material se contrae parejo y la impresión es más fiel.',
            'Se usa para la impresión definitiva de una prótesis total, de un esquelético, de implantes o de una rehabilitación grande. En el flujo digital se diseña sobre el escaneo y se imprime en resina.',
        ],
        conceptos: [
            { termino: 'Cubeta de stock', def: 'La cubeta de fábrica, en talles: el material queda grueso en unos lugares y fino en otros.' },
            { termino: 'Impresión', def: 'El molde de la boca con un material que fragua (silicona, poliéter, alginato). De ahí sale el modelo.' },
        ],
        errores: ['Diseñar sobre un escaneo con agujeros grandes: la cubeta copia sus bordes y no asienta igual en la boca.'],
    },
    {
        titulo: 'Vía de salida y borde',
        icono: 'border_outer',
        objetivo: 'Que el programa proponga hacia dónde sale la cubeta y hasta dónde llega.',
        queHacer: [
            { texto: 'Escribí cuántos mm adentro del borde del escaneo termina la cubeta y tocá «Proponer». El programa dibuja el contorno: la huella del escaneo, achicada eso.', hecho: (p) => p.eje },
            { texto: 'Girá el modelo y mirá el contorno: tiene que cubrir los dientes y la encía que hace falta copiar, sin llegar al fondo del surco. Si no, «Marcar a mano»: clic por clic, en orden, dando la vuelta.', hecho: (p) => p.puntosBorde >= 3 },
            { texto: 'Si el escaneo llega al fondo del surco, el borde puede salir de ahí: «Marcar el fondo», clic en el fondo del surco dando la vuelta, escribí cuántos mm antes del fondo termina y su fuente, y tocá «Borde desde el surco». Cada punto sube por la pendiente esos mm, medidos a lo largo de la vía de salida. En el paladar no hay pendiente: ahí el borde queda donde marcás (la línea de vibración). Si un punto choca contra una pared (el recorte del modelo), lo avisa.' },
            { texto: 'La vía de salida es hacia dónde se saca la cubeta de la boca (hacia oclusal). En un modelo cerrado sin base plana el programa la saca del lado áspero (dientes y cúspides; abajo queda la tapa lisa). Si igual quedó dado vuelta, «Invertir».' },
        ],
        paraQue: [
            'Los socavados —las zonas debajo de lo más ancho del diente— se rellenan a lo largo de la vía de salida: la cubeta nunca entra debajo de ellos, y sale sin trabarse. El material de impresión sí entra, y ese es el detalle que copia.',
            'Por lo general la cubeta termina unos milímetros antes del fondo del surco: el borde lo completa el material (o el modelado con compuesto) y no lastima la mucosa. Si el retiro es menor que el espaciador más la pared, donde termina el escaneo el filo de la cubeta queda fino: el Motor mide la pared lejos del borde y aparte el filo.',
        ],
        conceptos: [
            { termino: 'Vía de salida', def: 'La dirección en la que la cubeta sale de la boca. Todo lo que quedaría trabado en esa dirección se rellena.' },
            { termino: 'Socavado', def: 'La zona del diente debajo de su parte más ancha, vista desde la vía de salida.' },
            { termino: 'Fondo del surco', def: 'El punto más profundo del vestíbulo, donde la encía del reborde se da vuelta hacia el labio o la mejilla. La cubeta termina unos milímetros antes, para que el material y el recortado muscular copien el borde.' },
        ],
        errores: ['Marcar el fondo del surco sobre un modelo recortado al ras: el escaneo no tiene el surco y el punto choca contra la pared del recorte (lo avisa).', 'Un retiro tan grande que el contorno deja afuera las caras de los dientes: la cubeta tiene que pasar por la encía para que el material las copie.'],
    },
    {
        titulo: 'Espaciador y pared',
        icono: 'straighten',
        objetivo: 'Declarar el lugar del material de impresión y el espesor de la cubeta.',
        queHacer: [
            { texto: 'El espaciador: cuántos mm de material quedan entre el tejido y la cubeta. Depende del material y de la técnica: los estudios no se ponen de acuerdo (de 1 a 5 mm).', hecho: (p) => p.medidas },
            { texto: 'La pared y el mínimo del material: los da el fabricante de la resina de impresión, en sus instrucciones.' },
            { texto: 'La fuente: de dónde salen los números (el material de impresión y su técnica, el fabricante de la resina). Sin fuente el programa no arma la cubeta.' },
        ],
        paraQue: [
            'Un espaciador parejo es la razón de ser de la cubeta individual: el material se contrae al fraguar, y si tiene el mismo espesor en todos lados la deformación es pareja. En un estudio con cubetas impresas, con 2 y 4 mm de espaciador las medidas de los modelos no cambiaron de forma significativa.',
        ],
        conceptos: [
            { termino: 'Espaciador', def: 'El espacio para el material de impresión. En el yeso se hacía con una lámina de cera; acá es una distancia exacta.' },
        ],
        errores: ['Una pared más fina que el mínimo de la resina: el programa no la arma (la cubeta se dobla al sacarla y la impresión se deforma).'],
    },
    {
        titulo: 'Topes, mango, apoyos, perforaciones y ventanas',
        icono: 'push_pin',
        objetivo: 'Agregar lo que hace a la cubeta usable: que asiente siempre igual, que se pueda tomar, que retenga el material y, en implantes, que deje salir los transferentes.',
        videos: [{ src: 'tour/cubeta-abierta.mp4', titulo: 'La cubeta abierta, para implantes' }],
        queHacer: [
            { texto: 'Topes: escribí su diámetro, tocá «Marcar topes» y hacé clic en las puntas de cúspide o los bordes incisales donde va a apoyar (tres o cuatro, repartidos).', hecho: (p) => p.topes > 0 },
            { texto: 'Mango: escribí largo, ancho y espesor, tocá «Marcar el mango» y hacé clic en el borde incisal de adelante. Sale hacia afuera de la arcada, a la altura del techo, con las esquinas redondeadas. Si escribís «Brazo que sube», en la punta se levanta un brazo a lo largo de la vía de salida (el mango en L), para tomarla por fuera de los labios.', hecho: (p) => p.mango },
            { texto: 'Apoyos para los dedos: escribí el diámetro y cuánto sobresalen, tocá «Marcar apoyos» y hacé clic sobre los premolares, uno de cada lado. Son discos planos arriba donde se aprieta para que la cubeta asiente pareja; si el borde corta uno, avisa.' },
            { texto: 'Perforaciones: escribí el diámetro y cada cuántos mm. Se hacen perpendiculares a la superficie, sólo donde atraviesan la pared entera.' },
            { texto: 'Implantes con cubeta abierta: escribí el diámetro de la ventana, tocá «Marcar ventanas» y hacé clic arriba de cada transferente (o scanbody). Cada ventana atraviesa la cubeta por la vía de salida, para desatornillar el transferente con la cubeta puesta.' },
        ],
        paraQue: [
            'Los topes son columnas que cruzan el espaciador y apoyan en el diente: sin ellos la cubeta se puede hundir de un lado al tomar la impresión, y el espesor deja de ser parejo.',
            'Las perforaciones dejan que el material salga por los agujeros y quede trabado: es una de las formas de retenerlo (la otra es el adhesivo de cubeta).',
            'En la impresión de implantes con cubeta abierta, el tornillo largo de cada transferente sale por una ventana: con el material fraguado se desatornilla desde arriba y el transferente sale dentro de la impresión. El Motor mide que la ventana quede libre de lado a lado y que la cubeta la rodee: si la ventana corta el borde, avisa y no aprueba (la impresión se rasga ahí).',
        ],
        conceptos: [
            { termino: 'Tope', def: 'Un apoyo de la cubeta sobre el diente, que fija su posición a la distancia del espaciador.' },
            { termino: 'Cubeta abierta', def: 'La de implantes con una ventana sobre cada transferente: el tornillo se afloja con la cubeta en boca y el transferente sale con la impresión.' },
        ],
        errores: [
            'Un tope en una ladera: el bloqueo sube la cubeta ahí y el tope no llega al techo. El Motor lo avisa: moverlo a una punta de cúspide.',
            'Una ventana pegada al borde: entre la ventana y el borde queda menos que el mínimo del material y se rompe. Achicar la ventana o llevar el borde más afuera.',
            'Marcar la ventana con el modelo girado: si el clic cae en el agujero del tornillo o en el costado del transferente, la ventana se corre. Mirar el modelo desde arriba, por la vía de salida, antes de marcar.',
        ],
    },
    {
        titulo: 'Armar y leer lo medido',
        icono: 'fact_check',
        objetivo: 'Que el programa arme la cubeta y medir lo que salió.',
        queHacer: [
            { texto: 'Tocá «Armar la cubeta». Tarda alrededor de un minuto.', hecho: (p) => p.cubeta },
            { texto: 'Leé lo medido: el espaciador real, la pared lejos del borde (y aparte el filo), los topes, el mango (cuánto sale y cuánto sube el brazo), los apoyos, cuántas perforaciones atraviesan y si las ventanas quedaron abiertas y rodeadas de pared.', hecho: (p) => p.aprueba },
            { texto: 'Si aprueba, bajá el STL para imprimir.' },
        ],
        paraQue: [
            'El programa no muestra lo que pediste: muestra lo que midió sobre la cubeta armada. Si algo no aprueba, el aviso dice qué pasa y qué hacer.',
        ],
        conceptos: [{ termino: 'Estanca', def: 'Cerrada, sin agujeros en la malla: la impresora sabe qué es adentro y qué es afuera.' }],
        errores: ['Imprimir una que no aprueba: si quedó en dos partes o la pared no llega al mínimo, se rompe o no asienta.'],
    },
];
