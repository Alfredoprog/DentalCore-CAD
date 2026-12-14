import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DE LA FÉRULA (`PantallaFerula.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: ningún número sin fuente, y lo que depende del material o de la indicación se
 * explica como «lo declara el fabricante» o «lo decide el profesional», nunca con un valor de ejemplo. Los avisos son del
 * Motor (`ferula.py`, `mordida.py`): acá se explica qué quieren decir, no se repiten sus umbrales.
 *
 * Los `videos` son clips grabados con la app (scripts/grabar_trabajos.mjs); créditos en public/tour/CREDITOS.md.
 */

/** Lo que la pantalla de la férula ya sabe de su avance. */
export interface ProgresoFerula {
    archivos: boolean;
    arcada: boolean;
    antagonista: boolean;
    mordidaAsentada: boolean;
    eje: boolean;
    puntosBorde: number;
    cotasCompletas: boolean;
    fuente: boolean;
    disenada: boolean;
    aprueba: boolean;
}

/** El paso que la guía muestra sola: el primero que todavía falta. */
export const pasoFerula = (p: ProgresoFerula) => (!p.arcada ? 0 : !p.eje && !p.antagonista ? 0 : !p.eje || p.puntosBorde < 3 ? 1 : !p.disenada ? 2 : 3);

const CARGAR = 'Si el lienzo muestra el recuadro para soltar archivos, arrastrá ahí los escaneos del paciente, o tocá «Elegir archivos» o «Carpeta». Lo que abriste en la pantalla de diseño no pasa solo a ésta: hay que cargarlo acá.';

export const LECCIONES_FERULA: PasoGuia<ProgresoFerula>[] = [
    {
        titulo: 'Arcada y antagonista',
        icono: 'folder_open',
        objetivo: 'Cargar los escaneos, elegir la arcada que va a llevar la férula y, si lo tenés, el antagonista.',
        videos: [{ src: 'tour/ferula-arcada.mp4', titulo: 'Cargar la arcada, el antagonista y apoyar la mordida' }],
        queHacer: [
            { texto: CARGAR, hecho: (p) => p.archivos },
            { texto: 'Tocá la ficha de la arcada que va a llevar la férula (la que la tiene puesta, no la de enfrente). A la izquierda aparece «1 · Arcada y antagonista».',
              hecho: (p) => p.arcada },
            { texto: 'En el desplegable «Antagonista» elegí la arcada de enfrente. Es opcional, pero sin ella la férula sale sin la marca de los dientes de enfrente y no se puede usar el articulador.',
              hecho: (p) => p.antagonista },
            { texto: 'Con el antagonista abierto, asentá la mordida: «Bajar hasta tocar» lo corre recto hasta el primer contacto; «Apoyar la mordida» baja y gira hasta quedar apoyado en tres puntos. Compará «Como vino» con «Ahora».',
              hecho: (p) => p.mordidaAsentada },
            { texto: 'Si elegiste mal, «Cambiar» vuelve a la lista de archivos. Sin antagonista, seguí directo con el paso 2.' },
        ],
        paraQue: [
            'Una férula oclusal (placa) es una lámina rígida que cubre las caras de masticación de una arcada. Si está indicada y cómo es, lo decide el profesional; el programa construye la forma que se le pide y mide si se puede fabricar.',
            'Se diseña sobre el escaneo de la arcada que la va a llevar. El antagonista sirve para que la cara de arriba tenga la marca de los dientes de enfrente (impronta): así, al cerrar, apoyan todos parejo.',
            'El escáner registra la mordida con un pequeño error: las arcadas pueden venir metidas una en la otra, separadas o apoyadas de un solo lado. Diseñar contra esa mordida da una férula alta o con la marca corrida; por eso se asienta antes.',
        ],
        conceptos: [
            { termino: 'Férula oclusal', def: 'Placa rígida, removible, que cubre las caras oclusales de una arcada.' },
            { termino: 'Antagonista', def: 'La arcada de enfrente. En la férula deja su marca en la cara de arriba.' },
            { termino: 'Impronta', def: 'La marca de los dientes de enfrente en la cara de arriba de la férula.' },
            { termino: 'Metidas / holgura', def: '«Metidas» quiere decir que una arcada entra en la otra (un error del escaneo); «holgura», que quedan separadas. «Tocando» es el contacto justo.' },
            { termino: 'Bajar / apoyar', def: '«Bajar» corre el antagonista recto, sin girarlo: confía en la mordida escaneada. «Apoyar» lo deja caer y girar hasta que apoya en tres contactos.' },
        ],
        errores: [
            'Abrir como arcada la de enfrente: la férula queda sobre los dientes equivocados.',
            'Elegir como antagonista el registro de mordida (sólo las caras de afuera) en vez de la arcada completa.',
            'Seguir sin mirar «Como vino»: si las arcadas venían metidas, la impronta sale corrida.',
        ],
    },
    {
        titulo: 'Eje y borde',
        icono: 'straighten',
        objetivo: 'Decidir por dónde entra la férula (el eje de inserción) y hasta dónde baja sobre los dientes (el borde).',
        videos: [{ src: 'tour/ferula-eje.mp4', titulo: 'Proponer eje y borde, y revisarlo' }],
        queHacer: [
            { texto: 'El campo «Bajo las cúspides» (en mm) es hasta dónde baja el borde que se propone, medido desde las puntas de las cúspides. Viene vacío a propósito: poné el que pida tu protocolo (el programa acepta de 0,5 a 10 mm). «Proponer» se habilita cuando lo completás.' },
            { texto: 'Tocá «Proponer». El programa deduce el eje del plano de la arcada (y del antagonista, si está) y propone un borde. Si hay un aviso, leelo.',
              hecho: (p) => p.eje },
            { texto: 'Girá la arcada y seguí la línea del borde en toda la vuelta, sobre todo donde falta un diente o la encía está alta: la propuesta sale de la altura y no distingue diente de encía.' },
            { texto: 'Si el borde no te convence, tocá «Marcar a mano» (borra el propuesto) y hacé clics sobre la arcada, en orden, dando la vuelta. Se cierra solo. «Deshacer» saca el último punto; «Listo» termina.',
              hecho: (p) => p.puntosBorde >= 3 },
            { texto: 'Si al diseñar la férula aparece del lado de la encía en vez de sobre los dientes, el eje quedó al revés: tocá «Invertir» y volvé a diseñar.' },
        ],
        paraQue: [
            'El eje de inserción es la dirección en la que la férula entra y sale de la boca. Todo lo que queda «debajo» de los dientes mirando desde esa dirección (las retenciones) se rellena antes de diseñar: si no, la férula no entraría.',
            'El borde es la línea donde termina la férula sobre los dientes. Dónde va lo decide el profesional; el programa sólo propone uno para no empezar de cero.',
            'Sin eje no se diseña: «Diseñar» queda gris hasta que hay eje y un borde de al menos tres puntos.',
        ],
        conceptos: [
            { termino: 'Eje de inserción', def: 'La dirección en la que la férula entra y sale. Contra él se mide qué retiene.' },
            { termino: 'Retención (socavado)', def: 'La parte del diente que queda debajo de su ecuador, vista desde el eje. Ahí la férula se agarra, o se bloquea para que no se agarre.' },
            { termino: 'Ecuador', def: 'La línea de mayor contorno del diente, vista desde el eje de inserción.' },
            { termino: 'Bloqueo', def: 'Rellenar virtualmente las retenciones antes de diseñar, para que la férula pueda entrar.' },
            { termino: 'Propuesta', def: 'Algo que el programa calculó solo. Siempre se revisa: puede equivocarse.' },
        ],
        errores: [
            'Aceptar el borde propuesto sin girar la arcada: puede cortar sobre la encía o saltear un diente.',
            'Marcar a mano salteando zonas o en desorden: la línea se cruza.',
            'Cambiar el eje o el borde y bajar el STL viejo: cualquier cambio borra el diseño, hay que tocar «Diseñar» de nuevo.',
        ],
    },
    {
        titulo: 'Cotas',
        icono: 'tune',
        objetivo: 'Escribir las medidas de la férula, cada una del material y de la indicación, con su fuente.',
        videos: [{ src: 'tour/ferula-cotas.mp4', titulo: 'Completar las cotas y su fuente' }],
        queHacer: [
            { texto: 'Completá los seis campos en mm: Separador, Retención, Espesor oclusal, Espesor periférico, Impronta y Mínimo del material. Pasá el mouse sobre cada uno para ver qué es. Ninguno trae valor: salen de las instrucciones del fabricante del material, de la literatura o del protocolo de tu laboratorio.',
              hecho: (p) => p.cotasCompletas },
            { texto: 'En «Fuente» escribí de dónde salen (por ejemplo, el documento del fabricante y su versión).', hecho: (p) => p.fuente },
            { texto: 'Opcionales (vacíos no se aplican): «Ángulo de bloqueo», «Alisado de la base», «Alisado de arriba» y «Fresa del intradós (Ø)», este último sólo si la férula se fresa en vez de imprimirse.' },
            { texto: 'Opcional: «Aplanar el posterior». Tocá «Marcar» y hacé dos clics sobre la arcada, uno de cada lado, donde empiezan los dientes de atrás.' },
            { texto: 'Opcional, con antagonista: «Cerrar por el arco del articulador» hace que el antagonista cierre girando, como la boca, en vez de bajar recto. Pide «La férula va en», el Lado de Bonwill y el Ángulo de Balkwill con la fuente del montaje; con «Apertura incisal» cierra sólo hasta esa medida.' },
            { texto: 'La «Rampa canina» y «Comprobar con el articulador» se usan con la férula ya diseñada: están en el paso 4.' },
        ],
        paraQue: [
            'Separador: el espacio entre el diente y el interior de la férula, para que asiente sin forzar. Retención: cuánto se deja entrar la férula por debajo del ecuador del diente para que quede sujeta (0 = todo bloqueado).',
            'Espesor oclusal (en vertical, sobre las cúspides) y periférico (en horizontal, las paredes): el grosor de la placa. «Mínimo del material» es el grosor por debajo del cual la férula no aprueba.',
            'Impronta: cuánto se hunden los dientes de enfrente en la cara de arriba (0 = sólo apoyan).',
            'Todo eso depende del material y de la indicación: lo declara el fabricante o lo decide el profesional. Por eso el programa no trae valores: un número de ejemplo termina copiado en un paciente.',
            'Fresa del intradós: si la férula se fresa, la fresa no entra en rincones más finos que ella; el programa alivia esas zonas para que asiente. Vacío = impresa, sin compensar.',
            'Alisados: el de la base hace que la férula no entre en surcos finos (cambia cómo asienta, no el grosor); el de arriba rellena surcos de la cara de arriba.',
        ],
        conceptos: [
            { termino: 'Aplanar el posterior', def: 'En los dientes de atrás, la cara de arriba de la férula sube hasta un plano: las cúspides de enfrente apoyan parejo en una superficie lisa, sin quedar trabadas.' },
            { termino: 'Apertura incisal', def: 'Cuánto quedan separados los incisivos con la férula puesta. Vacío = cierra hasta el contacto.' },
            { termino: 'Intradós', def: 'La cara interna de la férula, la que apoya sobre los dientes.' },
            { termino: 'Separador', def: 'Espacio entre el diente y el intradós.' },
            { termino: 'IFU', def: 'Instrucciones de uso del fabricante del material. Es la fuente de sus medidas.' },
            { termino: 'Ángulo de bloqueo', def: 'Cuánto se abren las paredes del bloqueo respecto del eje. Vacío = paredes paralelas al eje.' },
            { termino: 'Articulador', def: 'Aparato (acá, virtual) que reproduce cómo se mueve la mandíbula respecto del maxilar.' },
            { termino: 'Bonwill / Balkwill', def: 'Medidas que ubican los dientes respecto de las articulaciones en el articulador: el lado del triángulo de Bonwill y el ángulo de Balkwill. Se toman del paciente o de valores medios publicados, con su fuente.' },
        ],
        errores: [
            'Copiar las medidas de otro caso o de otro material sin saber de dónde salen.',
            'Dejar «Fuente» vacía: «Diseñar» no se habilita.',
            'Confundir Separador (espacio para que asiente) con Retención (cuánto se deja agarrar debajo del ecuador).',
            'Poner un diámetro de fresa cuando la férula se va a imprimir: agranda el interior donde no hace falta.',
        ],
    },
    {
        titulo: 'Diseñar',
        icono: 'verified',
        objetivo: 'Generar la férula, leer lo que midió el programa y bajar el STL.',
        videos: [{ src: 'tour/ferula-disenar.mp4', titulo: 'Diseñar, leer los avisos y bajar el STL' },
                 { src: 'tour/ferula-articulador.mp4', titulo: 'Comprobar con el articulador' },
                 { src: 'tour/ferula-rampa.mp4', titulo: 'Rampa canina propuesta con el articulador' },
                 { src: 'tour/sonrisa-removible.mp4', titulo: 'Sonrisa removible: el encerado por fuera' }],
        queHacer: [
            { texto: 'Tocá «4 · Diseñar». Si está gris, falta algo: el eje («Proponer»), un borde de al menos 3 puntos, alguna de las seis medidas o la fuente. Tarda unos segundos.',
              hecho: (p) => p.disenada },
            { texto: 'Leé el recuadro de avisos: dice «La férula aprueba» o «La férula NO aprueba» y, debajo, qué pasó. Esos textos los escribe el Motor: corregí lo que indican y volvé a diseñar.',
              hecho: (p) => p.aprueba },
            { texto: 'En «Medido sobre la malla» compará lo medido con lo que pediste: el espesor más fino contra el mínimo del material, el separador, cuánto entra en la retención y cuánto abre o cierra el antagonista.' },
            { texto: 'Girá la férula en el lienzo. Con «Capas» (arriba a la derecha) bajás la opacidad del escaneo o del antagonista para verla mejor.' },
            { texto: 'Opcional, rampa canina: en «Rampa canina» tocá «Marcar» y hacé dos clics SOBRE LA FÉRULA: primero donde apoya el canino de enfrente, después hacia dónde se va al mover la mandíbula de costado. Completá el ángulo (°), el ancho (mm) y la fuente de la inclinación, y volvé a diseñar.' },
            { texto: 'Opcional, con antagonista: tildá «Comprobar con el articulador», completá Guía condílea, Ángulo de Bennett y Recorrido lateral con la fuente de los cóndilos (además del montaje), y diseñá. Debajo aparece, para cada lado, si lo que no es rampa se separa.' },
            { texto: 'Con el articulador cargado y un solo clic de rampa aparece «Proponer con el articulador»: elegí el lado, el recorrido y cuánto más larga querés la rampa («sobra») con su fuente; con el ángulo escrito, el programa sigue al canino y propone los dos puntos.' },
            { texto: 'Sonrisa removible (una cáscara estética que entra a presión sobre los dientes): primero armá el encerado en «Encerado» sobre ESTA misma arcada. Acá, en «2 · Eje y borde», tildá «Sonrisa removible» ANTES de «Proponer»: lejos del encerado el borde queda a los mm que escribiste bajo las cúspides, y cerca baja hasta el borde cervical del encerado, para que la cáscara lo copie entero. Después diseñá: la cara de afuera pasa a ser el encerado.' },
            { texto: 'Cuando aprueba, tocá «Descargar STL».' },
        ],
        paraQue: [
            'El programa construye la férula y después la mide sobre la malla terminada: lo que ves es lo medido, no lo pedido. Si algo queda por debajo de lo que declaraste, no aprueba.',
            '«Estanca» quiere decir que la malla es cerrada, sin agujeros: es lo que una impresora o una fresadora pueden leer.',
            'La rampa canina es una subida en la zona del canino: cuando la mandíbula se mueve de costado, el canino de enfrente sube por ella y separa los dientes de atrás. La inclinación la decide el profesional.',
            'La comprobación con el articulador mueve la mandíbula con la férula puesta y mide si, fuera de la rampa, algo sigue tocando.',
            'La sonrisa removible es la misma construcción con otra cara de afuera: por dentro asienta igual (bloqueo, retención permitida y separador) y por fuera copia el encerado. Donde el encerado deja menos que el separador más el espesor (sobre todo en las retenciones del cuello, que se bloquean), manda el espesor y la cáscara queda más gruesa que el encerado: el programa dice cuánto. Debajo del encerado siempre está la cáscara mínima: donde el encerado termina en filo (su borde cervical), la cáscara no queda más fina que el mínimo.',
        ],
        conceptos: [
            { termino: 'Lateralidad', def: 'El movimiento de la mandíbula hacia un costado.' },
            { termino: 'Separarse (desoclusión)', def: 'Que los dientes de atrás dejen de tocar durante el movimiento, porque otro diente (acá, la rampa) los guía.' },
            { termino: 'Guía condílea / Bennett', def: 'Ángulos que describen cómo se mueven las articulaciones de la mandíbula. Salen de un registro del paciente o de valores medios publicados, con su fuente.' },
            { termino: 'Estanca', def: 'Malla cerrada, sin agujeros ni bordes sueltos: la que se puede fabricar.' },
            { termino: 'Sonrisa removible', def: 'Cáscara estética removible que copia el encerado y se retiene a presión en las retenciones de los dientes, sin tallarlos.' },
        ],
        errores: [
            'Bajar el STL sin leer los avisos.',
            'Marcar la rampa sobre el escaneo: va encima de la férula ya diseñada.',
            'Cambiar una medida y no volver a diseñar: al cambiar un campo el diseño anterior se borra.',
            'Tomar la «sobra» de la rampa como un detalle: si queda corta, los dientes vecinos del canino también la montan. Si el programa calcula otra sobra, lo dice en el aviso; la tuya no se cambia sola.',
        ],
    },
];
