import type { PasoCadId } from '../diseno/pasosCad';

/**
 * EL MATERIAL DEL TOUR GUIADO, COMO DATOS.
 *
 * Pedido de Alfredo (08/12): que una facultad se lo pueda dar a sus alumnos y que **no tengan que preguntar nada**. Por
 * eso cada paso trae cuatro cosas: qué hacer (con casillas que se tildan solas mirando el estado real de la pantalla),
 * para qué sirve en la clínica, los conceptos que aparecen, y los errores que se cometen la primera vez.
 *
 * Regla de siempre: **ningún número sin fuente**. Los dos que aparecen acá ya están en el Motor con su cita (tolerancia del
 * margen en `linea_margen.py`, reducción de carilla en `carilla_virtual.py`). Lo que depende del material —espacio de
 * cemento, espesor mínimo, holguras— se explica como «lo declara el fabricante», nunca con un valor de ejemplo: un
 * alumno copia el ejemplo.
 */

/** Lo que la pantalla sabe del avance; cada casilla del «Qué hacer» mira una de estas. */
export interface Progreso {
    archivos: boolean;
    arcadaAbierta: boolean;
    anclajes: number;
    margenAprueba: boolean;
    piezaDeclarada: boolean;
    coronaColocada: boolean;
    contactosAjustados: boolean;
    fuenteMaterial: boolean;
    solidoGenerado: boolean;
    solidoAprueba: boolean;
    /** El perno muñón armado por el Motor (en «Sólido», con el tipo «Corona»). */
    pernoArmado: boolean;
    telescopicaArmada: boolean;
    anclajeArmado: boolean;
    modeloArmado: boolean;
    troquelCortado: boolean;
    pedidoCompleto: boolean;
    casoEnviado: boolean;
    /** Pasos confirmados con el botón del panel derecho. */
    confirmados: ReadonlySet<PasoCadId>;
}

/** `P` es lo que cada pantalla sabe de su avance: `Progreso` en el diseño; las otras pantallas traen el suyo. */
export interface Tarea<P = Progreso> {
    texto: string;
    /** Cómo se sabe que ya está. Sin esto la casilla no se tilda sola (es una indicación, no un control). */
    hecho?: (p: P) => boolean;
}

export interface Leccion<P = Progreso> {
    objetivo: string;
    /** Clips cortos de la app de verdad (`scripts/grabar_tour.mjs`), en `public/tour/`, en el orden en que se hacen. */
    videos?: { src: string; titulo: string }[];
    queHacer: Tarea<P>[];
    paraQue: string[];
    conceptos: { termino: string; def: string }[];
    errores: string[];
}

/** Un paso de las pantallas que no son el diseño (férula, barra, encerado, disco) y del capítulo «Desde cero»: la lección
 *  más el nombre que tiene en la pantalla. */
export interface PasoGuia<P> extends Leccion<P> {
    titulo: string;
    icono: string;
}

const confirmado = (id: PasoCadId) => (p: Progreso) => p.confirmados.has(id);

export const LECCIONES: Record<PasoCadId, Leccion> = {
    caso: {
        objetivo: 'Cargar los escaneos del paciente y decirle al programa qué es cada archivo.',
        videos: [{ src: 'tour/caso-subir.mp4', titulo: 'Subir los archivos' }, { src: 'tour/caso-3d.mp4', titulo: 'Moverse en 3D' }, { src: 'tour/herramientas.mp4', titulo: 'Regla, corte y editar la malla' }, { src: 'tour/carilla-caso.mp4', titulo: 'Carilla: el caso' }],
        queHacer: [
            { texto: 'Arriba, a la izquierda de los pasos, elegí qué vas a diseñar: «Corona», «Carilla», «Incrustación» u «Onlay». Con «Carilla», los pasos Corona y Oclusión no aplican y se saltean. La incrustación y el onlay siguen los mismos pasos que la corona.' },
            { texto: 'Puente: se diseña en esta misma pantalla, con «Corona», un pilar por vez (cada pilar es una corona). En el paso «Sólido» se guardan los pilares y se arma el puente. Férula, barra, encerado y disco están en el menú «Trabajos» de arriba.' },
            { texto: 'Arrastrá los archivos del escaneo intraoral al recuadro punteado, o tocá «Elegir archivos». También podés subir una carpeta entera con «Carpeta». Para una carilla, subí también el Pre-Op.',
              hecho: (p) => p.archivos },
            { texto: 'Mirá la lista: cada archivo aparece con lo que el programa cree que es (arcada superior, inferior, mordida, Pre-Op…). Lo que dice «propuesta» lo dedujo por la forma y no por el nombre: revisalo.' },
            { texto: 'Abrí la arcada TALLADA, la que tiene la preparación (un diente desgastado, más chico y liso que sus vecinos). Es sobre la que se diseña. Si en tu archivo todos los dientes están enteros, ese escaneo es el de antes de tallar (Pre-Op): con él no hay margen que marcar.',
              hecho: (p) => p.arcadaAbierta },
            { texto: 'Girala con el mouse y comprobá que es la correcta y que la preparación se ve completa.' },
            { texto: 'Si una ficha sale en rojo o dice «Ambiguo» (dos archivos reclaman el mismo lugar), el paso no se puede confirmar: renombrá los archivos con superior, inferior, mordida o preop (o sacá el que sobra) y volvé a cargarlos con «Empezar otro caso» (↻, al lado de «Carpeta»).' },
            { texto: 'Tocá «Confirmar paso», abajo del panel de la derecha.', hecho: confirmado('caso') },
        ],
        paraQue: [
            'El flujo digital tiene tres etapas: se escanea en boca (escáner intraoral), se diseña en un programa CAD (Computer-Aided Design, «diseño asistido por computadora») y se fabrica por fresado o impresión (CAM). Este programa es la etapa del medio.',
            'Un caso de corona necesita como mínimo la arcada con la preparación y la arcada antagonista. Con las dos, el programa sabe dónde está el muñón y contra qué va a morder la corona. El registro de mordida (un escaneo de las caras vestibulares con los dientes en oclusión) es lo que permite ubicar una arcada contra la otra.',
            'Para una carilla hace falta además el Pre-Op: el escaneo del diente ANTES de tallar, o un encerado diagnóstico. La carilla copia esa forma.',
            'Los escáneres exportan STL (o PLY/OBJ). Un STL es una malla: miles de triángulos que describen la superficie, sin color ni información clínica. Por eso el programa tiene que deducir qué es cada archivo.',
            'Una incrustación (inlay) rellena una cavidad tallada dentro del diente, sin cubrir cúspides; un onlay es lo mismo pero cubre una o más cúspides. Las dos se diseñan como una corona —pieza de biblioteca y ajuste de la oclusión— y cambia sólo cómo se arma la pieza en «Sólido».',
            'Un puente reemplaza dientes que faltan: se apoya en dientes tallados a cada lado (pilares) y lleva dientes de relleno entre ellos (pónticos), todo de una pieza.',
        ],
        conceptos: [
            { termino: 'STL', def: 'Formato de archivo 3D hecho de triángulos. Es lo que exporta casi cualquier escáner intraoral y lo que lee cualquier fresadora o impresora.' },
            { termino: 'Malla', def: 'La superficie del escaneo, formada por vértices (puntos) unidos en triángulos. Más triángulos = más detalle y archivos más pesados.' },
            { termino: 'Arcada antagonista', def: 'La arcada opuesta a la que tiene la preparación. Define dónde muerde la corona.' },
            { termino: 'Registro de mordida', def: 'Escaneo de las caras vestibulares con el paciente en oclusión. Toca las dos arcadas y sirve para ponerlas en su posición relativa.' },
            { termino: 'Pre-Op', def: 'Escaneo del diente antes de prepararlo. Sirve de molde para la forma final (sobre todo en carillas).' },
            { termino: 'Propuesta', def: 'Algo que el programa dedujo solo (por ejemplo, que un archivo es una mordida por su forma). Nunca avanza sin que una persona lo confirme.' },
        ],
        errores: [
            'Abrir la arcada sin tallar en vez de la tallada: después no hay margen que marcar.',
            'Subir sólo la arcada preparada: sin antagonista no se puede ajustar la oclusión.',
            'Aceptar una «propuesta» sin mirarla. Si el programa se equivocó de arcada, todo lo que sigue sale sobre la pieza equivocada.',
        ],
    },

    margen: {
        objetivo: 'Marcar la línea de terminación de la preparación, que es donde va a terminar la corona.',
        videos: [{ src: 'tour/margen.mp4', titulo: 'Marcar el margen' }, { src: 'tour/carilla-margen.mp4', titulo: 'Carilla: el margen' }, { src: 'tour/incrustacion-margen.mp4', titulo: 'Incrustación: el margen' }],
        queHacer: [
            { texto: 'Buscá el diente preparado: es el que fue desgastado para recibir la corona (más chico, liso, sin cúspides ni surcos). Si todos los dientes están enteros, abriste el escaneo equivocado: volvé a «Caso» y abrí la arcada tallada.' },
            { texto: 'Incrustación u onlay: el diente conserva parte de su forma y tiene una cavidad tallada. El margen es el borde de esa cavidad: la línea donde termina la pared tallada y empieza el diente sano. Puede pasar por la cara oclusal.' },
            { texto: 'Girá la arcada hasta ver bien la preparación. Acercate con la rueda del mouse.' },
            { texto: 'Hacé clic (sin arrastrar) sobre la línea de terminación para poner anclajes. Andá dando la vuelta al diente: vestibular, mesial, lingual o palatino, distal.',
              hecho: (p) => p.anclajes >= 3 },
            { texto: 'Poné al menos 3 anclajes; con 6 a 8 bien repartidos la curva se apoya mejor. En las zonas difíciles (interproximales: entre dos dientes, donde se tocan) conviene poner más.',
              hecho: (p) => p.anclajes >= 6 },
            { texto: 'Esperá que el programa cierre la curva. Esta casilla dice sólo que la curva quedó APOYADA sobre la superficie, no que esté en el lugar correcto: una curva que cruza la cara oclusal también se tilda. Si aparece un aviso, corregí los anclajes: no se arrastran; con la flecha ↶ (arriba a la izquierda del lienzo, al lado del contador de anclajes) sacás de a uno desde el último, y con el tacho los vaciás todos.',
              hecho: (p) => p.margenAprueba },
            { texto: 'Girá alrededor del diente y comprobá que la línea sigue el borde real en toda la vuelta. Después tocá «Confirmar paso».',
              hecho: confirmado('margen') },
            { texto: 'Puente: marcá el margen de UN pilar por vez. Cuando lo guardes como pilar (en «Sólido»), volvé acá, vaciá los anclajes con el tacho con rayas que está al lado de deshacer (al pasar el mouse dice «Vaciar y empezar el margen de nuevo») y marcá el margen del pilar siguiente.' },
        ],
        paraQue: [
            'El margen (línea de terminación) es el límite entre el diente tallado y el diente sano. La corona tiene que terminar EXACTAMENTE ahí: si termina corta queda diente expuesto; si se pasa, queda un escalón sobre la encía que acumula placa. La adaptación marginal es uno de los factores principales del éxito de una corona.',
            'Todo lo que viene después depende de esta línea: la corona se adapta a ella, el espacio de cemento se calcula desde ella, y el troquel del modelo se corta alrededor de ella. Un margen mal marcado arruina el caso aunque el resto esté perfecto.',
            'Vos ponés unos pocos anclajes y el programa traza la curva completa apoyada en la superficie del escaneo. El método «Apex» arma una curva suave que pasa por tus anclajes; «Geodésica» une los anclajes por el camino más corto sobre la malla. Están los dos para comparar; Apex dio menos error en las pruebas.',
            'En una incrustación o un onlay no hay muñón: hay una cavidad. El margen rodea la boca de la cavidad, y la pieza va a rellenarla hasta ese borde.',
            'En una carilla la preparación es «en ventana»: se talla sólo la cara vestibular, y el margen es la línea cerrada que rodea esa ventana (Castelnuovo y col., 2000, citado en el Motor).',
            'El programa mide cuánto se despega la curva de la superficie del escaneo («Se despega de la malla» en el panel derecho) y lo compara con 200 µm: la tolerancia que la literatura de extracción automática de márgenes usa como el error que un técnico considera aceptable. Ojo: eso mide que la curva esté apoyada en el diente, no que esté en el borde correcto. Eso lo verificás vos, girando.',
        ],
        conceptos: [
            { termino: 'Línea de terminación', def: 'El borde de la preparación. Puede ser en chamfer (chaflán), hombro, filo de cuchillo, etc., según el material y el diseño del tallado.' },
            { termino: 'Anclaje', def: 'Cada punto que marcás con un clic. La curva del margen pasa por todos.' },
            { termino: 'Supragingival / subgingival', def: 'Margen por encima o por debajo del borde de la encía. Los subgingivales son más difíciles de ver en el escaneo.' },
            { termino: 'µm (micrómetro)', def: 'La milésima parte de un milímetro. 200 µm = 0,2 mm.' },
            { termino: 'Cavidad', def: 'El hueco tallado dentro del diente para una incrustación o un onlay. Tiene piso y paredes; su borde es el margen.' },
        ],
        errores: [
            'Arrastrar en vez de hacer clic: arrastrar gira la vista y no pone anclaje (está hecho así a propósito).',
            'Marcar el borde de la encía en lugar del borde de la preparación.',
            'En una corona, marcar sobre un diente entero. La línea va en el escalón entre la parte tallada y la sana, siempre cerca del cuello del diente: nunca cruza la cara oclusal. (En una incrustación o un onlay sí puede: ahí el margen es el borde de la cavidad.)',
            'Puente: marcar los dos pilares en el mismo margen. Es uno por vez; el anterior queda guardado cuando lo guardás como pilar.',
            'En una carilla, dar la vuelta a todo el diente: el margen rodea sólo la ventana vestibular tallada; por palatino el diente está intacto y no hay margen.',
            'Poner todos los anclajes de un solo lado: la curva cruza por donde no hay anclajes y se aleja del borde real.',
            'No girar el modelo al final: desde una sola vista la línea parece bien y del otro lado está mal.',
        ],
    },

    corona: {
        objetivo: 'Elegir el diente de la biblioteca y colocarlo sobre la preparación.',
        videos: [{ src: 'tour/corona.mp4', titulo: 'Pieza y giro' }],
        queHacer: [
            { texto: 'Arriba a la izquierda del lienzo, elegí qué pieza es en «Pieza» (numeración FDI).' },
            { texto: 'Al lado está la forma («Forma 1» a «Forma 9»): el mismo diente con otro contorno —cambian las líneas de la cara vestibular, los ángulos incisales, los surcos de los molares—. Probá varias mirando cómo queda con los vecinos; la 1 es la de siempre. El número al lado es el tamaño de su 11, para tener una referencia.' },
            { texto: 'El programa propone un giro (dice «prop.»): la cara vestibular hacia afuera del arco, sacada del contorno de la arcada. Mirá la corona: si la cara vestibular quedó hacia afuera, tocá «Confirmar» al lado del control; si no, movés «Giro» hasta que quede. Con un escaneo de un solo cuadrante no hay propuesta y dice «sin declarar»: mové «Giro» hasta que la cara vestibular quede hacia afuera, y eso lo declara.',
              hecho: (p) => p.piezaDeclarada },
            { texto: 'El programa coloca la corona y la adapta al margen. Revisá en el lienzo que quedó sobre el muñón.',
              hecho: (p) => p.coronaColocada },
            { texto: 'Si el panel dice que no encontró el contacto con un vecino, tocá M (mesial) o D (distal), arriba del lienzo en «Contactos», y hacé un clic sobre el vecino donde toca: la corona se vuelve a colocar con ese ancho.' },
            { texto: 'Leé el panel derecho: lo medido y los avisos. Si está bien, tocá «Confirmar paso».', hecho: confirmado('corona') },
            { texto: 'Incrustación u onlay: también se elige la pieza y se confirma el giro. La corona de biblioteca entera da la forma de la cara de afuera; en «Sólido» se recorta en el borde de la cavidad.' },
            { texto: 'Puente: en «Pieza» elegí el número del pilar cuyo margen acabás de marcar. Los pónticos (los dientes que faltan) no se ponen acá: los agrega el programa al armar el puente.' },
        ],
        paraQue: [
            'No se diseña una corona desde cero: se parte de un diente «modelo» de una biblioteca (con su anatomía de cúspides, surcos y rebordes) y se lo adapta a la preparación del paciente.',
            'La adaptación es cervical: se estira el borde de la corona hasta el margen que marcaste, sin tocar la cara oclusal. Así se conserva la anatomía y sólo cambia lo que tiene que calzar.',
            'El giro lo confirma una persona porque con un giro equivocado la corona queda al revés y se ve como un diente normal: es un error fácil de no ver. La propuesta ayuda, pero no decide: si el escaneo está recortado o la pieza está muy fuera del arco, puede errar.',
            'El largo de un diente anterior no sale de la mordida: con resalte, el incisivo de abajo queda detrás del borde, no encima. El borde de un central se lleva al del otro central; el de un lateral o un canino, al de su contralateral espejado. Los dos lados de una boca no son idénticos: el aviso lo recuerda, y el largo final se decide mirando la sonrisa.',
            'El ancho de la corona sale de los puntos de contacto con los vecinos. Si el escáner «soldó» dos dientes donde se tocan, el contacto no aparece y el programa lo avisa: con los botones M y D (Contactos) marcás vos el punto sobre el vecino mesial o distal, y la corona se vuelve a colocar con ese ancho.',
        ],
        conceptos: [
            { termino: 'FDI', def: 'Numeración dental de dos dígitos: el primero es el cuadrante (1 superior derecho, 2 superior izquierdo, 3 inferior izquierdo, 4 inferior derecho) y el segundo el diente desde la línea media (1 incisivo central … 8 tercer molar). Ej.: 16 = primer molar superior derecho.' },
            { termino: 'Biblioteca de dientes', def: 'Colección de coronas con anatomía ideal, una por pieza, que sirven de punto de partida.' },
            { termino: 'Muñón', def: 'Lo que queda del diente después de tallarlo; la corona se cementa sobre él.' },
            { termino: 'Vestibular / lingual / palatino', def: 'Vestibular es la cara hacia los labios o mejillas; lingual (inferior) o palatino (superior), la cara hacia adentro.' },
        ],
        errores: [
            'Elegir la pieza contralateral (por ejemplo 26 en lugar de 16): la anatomía queda en espejo.',
            'Puente: dejar en «Pieza» el número del pilar anterior al pasar al siguiente.',
            'Confirmar el giro propuesto sin mirar la corona, o dejarlo sin declarar y avanzar.',
            'Juzgar la corona sólo de frente: mirala desde oclusal para ver si está alineada con los vecinos.',
            'Aceptar el largo de un anterior sin compararlo con el diente del otro lado y con la sonrisa.',
        ],
    },

    oclusion: {
        objetivo: 'Ajustar la corona para que toque bien al antagonista y a los dientes vecinos.',
        videos: [{ src: 'tour/oclusion.mp4', titulo: 'Ajustar los contactos' }],
        queHacer: [
            { texto: 'En «Distancias buscadas» (en el panel flotante a la izquierda del lienzo) completá los tres campos, en µm: la distancia al antagonista, a cada vecino, y la «Entrada al vecino antes de recortar» (cuánto puede meterse la corona en el vecino antes de que el programa la recorte). Vienen en 0, que ya quiere decir «contacto justo»: no los dejes así sin decidirlo. Son decisiones del profesional o del protocolo del laboratorio.' },
            { texto: 'Escribí la fuente de esas distancias (por ejemplo «protocolo del laboratorio, versión…» o «pedido del profesional»). Sin fuente el programa no trabaja.' },
            { texto: 'Tocá «Ajustar contactos».', hecho: (p) => p.contactosAjustados },
            { texto: 'Los otros controles de ese panel («También contra los movimientos del articulador», «Lado del póntico», «Con una corona nueva enfrente, se recorta») dejalos como están, salvo en un puente o con el articulador cargado.' },
            { texto: 'Mirá en el panel derecho cuánto se movió la superficie y si hay hallazgos (lo que el programa encontró para revisar). Después tocá «Confirmar paso».',
              hecho: confirmado('oclusion') },
            { texto: 'Puente: en cada pilar, en «Lado del póntico (sin vecino)» elegí de qué lado está el hueco (mesial o distal). Así el programa no estira la corona hacia el hueco buscando un vecino que no está.' },
        ],
        paraQue: [
            'Una corona que queda alta (toca antes que el resto de los dientes) obliga a desgastarla en boca, molesta al paciente y puede fracturarse o sobrecargar el diente. Una que queda baja no participa de la masticación y deja que el antagonista se extruya con el tiempo.',
            'Los contactos con los vecinos (puntos de contacto proximales) evitan que la comida se impacte entre los dientes y que los dientes se muevan. Muy apretados, la corona no entra; muy flojos, se empaqueta comida.',
            'El programa lleva la corona a la distancia que pediste sin aplastarla: corre la cúspide entera en vez de aplanarla, y no toca el borde junto al margen (que ya quedó adaptado en el paso anterior).',
        ],
        conceptos: [
            { termino: 'Oclusión', def: 'Cómo se relacionan los dientes superiores con los inferiores al cerrar la boca.' },
            { termino: 'Contacto oclusal', def: 'Donde la corona toca al antagonista al morder.' },
            { termino: 'Contacto proximal', def: 'Donde la corona toca a los dientes de al lado (mesial y distal).' },
            { termino: 'Retención (socavado)', def: 'Zona del vecino que queda «debajo» de su ecuador visto desde la dirección de inserción. La corona no puede meterse ahí porque no entraría.' },
            { termino: 'Mesial / distal', def: 'Mesial es el lado del diente que mira hacia la línea media de la arcada; distal, el que mira hacia atrás.' },
            { termino: 'Póntico', def: 'El diente de un puente que reemplaza al que falta. No apoya en un muñón: cuelga entre los pilares.' },
        ],
        errores: [
            'Copiar distancias de otro caso sin saber de dónde salen.',
            'No mirar el resultado: si la corona tuvo que moverse mucho, quizás el problema es la colocación o el giro del paso anterior.',
        ],
    },

    solido: {
        objetivo: 'Convertir la corona en una pieza fabricable: con espacio para el cemento y espesor suficiente.',
        videos: [{ src: 'tour/solido-material.mp4', titulo: 'El material' }, { src: 'tour/solido-estructura.mp4', titulo: 'Reducida y cofia, para estratificar' }, { src: 'tour/solido-provisorio.mp4', titulo: 'Provisorio cáscara, con el diente sin tallar' }, { src: 'tour/perno-munon.mp4', titulo: 'Perno muñón, en un diente con conducto' }, { src: 'tour/telescopica.mp4', titulo: 'Corona telescópica: primaria y secundaria' }, { src: 'tour/anclaje.mp4', titulo: 'Anclaje de bola, junto a un hueco' }, { src: 'tour/solido-inspeccion.mp4', titulo: 'Inspeccionar y corregir' }, { src: 'tour/carilla-preop.mp4', titulo: 'Carilla: el Pre-Op' }, { src: 'tour/carilla-solido.mp4', titulo: 'Carilla: el sólido' }, { src: 'tour/carilla-eje.mp4', titulo: 'Carilla: el eje' }, { src: 'tour/carilla-reforzar.mp4', titulo: 'Carilla: reforzar' }, { src: 'tour/puente-pilares.mp4', titulo: 'Puente: los pilares' }, { src: 'tour/puente-armar.mp4', titulo: 'Puente: armarlo' }],
        queHacer: [
            { texto: 'Las cotas de cada paso están en el panel flotante a la IZQUIERDA del lienzo (si no lo ves, tocá «Panel» arriba a la izquierda). Arriba de ese panel elegí el tipo: «Corona», «Carilla», «Incrustación» (inlay) u «Onlay». Para carilla, cargá el Pre-Op y tocá «Registrar contra la arcada tallada» (ver «Para qué sirve»).' },
            { texto: 'En «Espesor y conector del fabricante» elegí el material: carga el espesor mínimo y el conector de sus instrucciones de uso (IFU), con la página, para esta pieza. Si tu material no está en esa lista, completá el espesor a mano con su IFU y su fuente. La otra lista, «Cargar valores de un material (borrador, sin fuente)», sólo rellena números para que los verifiques: no trae fuente.' },
            { texto: 'Completá espaciador, espacio en el margen, rampa y radio de fresa: el fabricante no los da. Hay dos fuentes: «Fuente del espesor mínimo» y «Fuente del espaciador, margen, rampa y fresa»; escribí de dónde sale cada una (protocolo del laboratorio o literatura). «+ en el tercio oclusal o incisal» y «Junto al margen» son opcionales: completalos sólo si el fabricante pide más espesor ahí.', hecho: (p) => p.fuenteMaterial },
            { texto: 'Corona que se va a estratificar (zirconio o metal abajo, cerámica a mano encima): en «Estructura» elegí «Reducida» y escribí cuánto lugar le dejás a la cerámica, con su fuente (el fabricante de la cerámica de recubrimiento). «Cofia» deja sólo una cáscara pareja del espesor mínimo. Si se fresa entera, dejá «Anatómica».' },
            { texto: 'Provisorio cáscara (el diente todavía sin tallar): tildá «Diente sin tallar», elegí qué va por afuera («Copiar el diente sano» o «La corona diseñada»), escribí las reducciones de la preparación que vas a hacer (axial, oclusal, convergencia) con su fuente y generá el sólido. El programa talla el diente en la computadora, arma la cáscara por adentro de esa preparación y mide la reducción que talló. La arcada tallada se baja como guía.' },
            { texto: 'Perno muñón (diente con tratamiento de conducto, con el conducto escaneado): arriba elegí «Perno muñón» (no lleva Corona ni Oclusión), marcá el margen y en «Sólido» completá el cemento, el alto, la convergencia y el retiro del muñón con sus fuentes, y los criterios que se controlan (férula mínima, sellado apical) con la suya. Si tenés la radiografía, escribí el largo de la raíz desde el margen hasta el ápice. Tocá «Armar perno muñón» y leé lo medido.', hecho: (p) => p.pernoArmado },
            { texto: 'Corona telescópica (un pilar de una prótesis removible): arriba elegí «Telescópica» (no lleva Corona ni Oclusión), marcá el margen y en «Sólido» completá la primaria (cemento, alto, conicidad por pared, collar y hombro), la secundaria (los dos espacios y el espesor) y los criterios (espesor mínimo, alto mínimo de la pared y la conicidad que acepta el material), cada grupo con su fuente. Tocá «Armar la telescópica», leé lo medido y mirá las dos coronas con «Ver la primaria» y «Ver la secundaria». Con varios pilares, todos tienen que entrar por el mismo eje.', hecho: (p) => p.telescopicaArmada },
            { texto: 'Anclaje de bola (para retener una removible desde la corona): con la corona sólida medida, en «Anclaje extracoronal» elegí el lado (Mesial o Distal, el del hueco), escribí la altura del centro de la bola sobre el margen, los diámetros de la bola y del cuello, el largo del cuello y la separación mínima al reborde, con la fuente (el catálogo del sistema). Tocá «Poner el anclaje» y leé la retención y lo que queda al reborde y al antagonista.', hecho: (p) => p.anclajeArmado },
            { texto: 'Tocá «Generar sólido».', hecho: (p) => p.solidoGenerado },
            { texto: 'Usá «Inspección → Espesor» para ver en colores dónde la pared quedó fina. Si algo no aprueba, leé el aviso del panel derecho: dice qué corregir.',
              hecho: (p) => p.solidoAprueba },
            { texto: 'En carilla, revisá el «Eje de inserción»: el programa propone uno mirando la ventana tallada. Si hace falta, inclinalo con las flechas (hacia donde lo ves en pantalla) o mirá la preparación desde donde va a entrar la carilla y tocá «Desde la vista»; la carilla se vuelve a armar y se mide contra el eje nuevo. Si con ese eje hay socavado, no se arma y queda el anterior. Hacelo antes de reforzar o esculpir, porque eso se pierde al rearmar.' },
            { texto: 'Si querés retocar la forma usá «Herramientas sobre la cáscara» (suavizar, reforzar espesor, esculpir) y después «Terminar y medir». Al final, «Confirmar paso».',
              hecho: confirmado('solido') },
            { texto: 'Los pinceles de «Esculpir»: Agregar y Quitar (cera), Suavizar, Aplanar (lleva la zona al plano medio del pincel sin pasarlo: nivela una faceta o un contacto), Rellenar (una muesca, hasta el borde sano), Cuchillo (un surco en V), Morph (agarrar y arrastrar), Pintar y tirar (verde lo que se mueve, rojo lo quieto, banda elástica), Mover y Zonas. Ninguno baja del espesor mínimo. «Dejar fijo» protege las puntas de las cúspides y el ecuador; Shift invierte, Shift + rueda cambia el radio, Ctrl+Z / Ctrl+Y deshacen y rehacen.' },
            { texto: 'Puente: con el tipo «Corona» aparece a la derecha el panel «Puente». Con el pilar ya en oclusión, tocá «Guardar el … como pilar» (el número es el de «Pieza»).' },
            { texto: 'Puente: repetí Margen → Corona → Oclusión con el otro pilar y guardalo también. Los dientes entre dos pilares de la misma arcada son los pónticos; el panel dice si el programa aprueba ese tramo.' },
            { texto: 'Puente: completá «Área mínima del conector (mm²)» con su fuente (si elegiste el material del fabricante, se carga de sus instrucciones). Si el póntico apoya en la encía, tildá «Apoyar el póntico sobre la encía» y escribí la separación con su fuente.' },
            { texto: 'Puente: tocá «Armar puente» y leé la lista: cada etapa con ✓ o ✗ y su detalle. Con el puente armado, el panel derecho mide el puente entero y «Confirmar» lo confirma a él.' },
        ],
        paraQue: [
            'Hasta acá la corona era sólo una superficie exterior. Para fabricarla hace falta una pieza cerrada (sólida): la cara de afuera, la de adentro (intradós) que apoya sobre el muñón, y el cierre entre las dos en el margen.',
            'Entre el intradós y el muñón se deja un espacio para el cemento (espaciador). Cerca del margen ese espacio es menor, para que la corona selle bien; la «rampa» es la transición entre los dos. Los valores dependen del material y del cemento: los declara el fabricante.',
            'Cada material necesita un espesor mínimo para no fracturarse. Si el muñón está muy alto, la pared queda fina: el programa lo avisa, y lo que hay que corregir es el tallado, no la corona.',
            'Si se fresa, la fresa es redonda y no puede entrar en ángulos más finos que su radio: la «compensación de fresa» agranda esas zonas del intradós para que la corona calce igual.',
            'Estructura reducida y cofia: para estratificar se fresa sólo la estructura, y la cerámica de recubrimiento se pone a mano encima. La reducida es la misma corona achicada lo que va a ocupar la cerámica, así la capa queda pareja y apoyada en toda la pieza; la cofia es una cáscara pareja del espesor mínimo. El panel mide el lugar que quedó para la cerámica. La estructura nunca baja del espesor mínimo del material sobre el muñón: donde la reducción la dejaría más fina, queda el mínimo y ahí la cerámica es más fina.',
            'El provisorio cáscara se hace antes de tallar: por afuera es el diente sano copiado (o la corona diseñada, si cambia la forma) y por adentro la preparación que todavía no existe, tallada en la computadora. Sale más fino que el diente sano, así que no entra sobre él: en el sillón se talla el diente y la cáscara se rebasa encima.',
            'El perno muñón es para un diente con tratamiento de conducto al que le queda poca corona: una sola pieza que entra en el conducto, por donde retiene, y arma arriba el muñón sobre el que después va la corona. El programa mide el largo del perno desde el margen, su diámetro, el muñón y la FÉRULA (cuánto diente sano queda arriba del margen, cada 10° alrededor): manda el sector más bajo. Con el largo de la raíz de la radiografía calcula cuánta obturación queda hasta el ápice (el sellado apical).',
            'La corona telescópica (doble corona) sostiene una prótesis removible: la PRIMARIA se cementa en el muñón y la SECUNDARIA, que va dentro de la prótesis, entra encima por fricción. La primaria tiene abajo un collar que sigue el diente y arriba una pared fresada que converge apenas (1 a 6° por pared, según el material: con más, la secundaria no retiene; con menos, se traba). El hombro es el escalón donde termina la secundaria: si el espacio más el espesor de la secundaria igualan al hombro, la secundaria continúa el contorno del diente sin escalón. El programa mide la conicidad, el alto de la pared que retiene, los espesores, el cemento, los dos espacios y el escalón.',
            'Incrustación y onlay: el intradós sigue el piso y las paredes de la cavidad, con el espacio de cemento; la cara de afuera es la pieza de biblioteca ya en oclusión, recortada en el borde. El onlay cubre cúspides, y sobre ellas el espesor mínimo del material se levanta.',
            'Puente: cada pilar se arma como una corona y el programa agrega los pónticos, los une con conectores y mide el puente entero. El conector (la unión entre dos piezas) es lo que más se rompe: su área mínima la declara el fabricante del material.',
            'Carillas: la carilla copia el diente de antes de tallar. Por eso se registra el Pre-Op contra la arcada tallada usando las zonas que NO se tallaron; si el registro no aprueba, no se usa. La reducción vestibular habitual para carillas de porcelana es de 0,3 a 0,7 mm (Magne y Belser, 2002).',
        ],
        conceptos: [
            { termino: 'Cáscara', def: 'La corona ya como pieza sólida, con cara de afuera y de adentro (el intradós): lo que se mide, se retoca y se fabrica.' },
            { termino: 'Perno muñón', def: 'Una sola pieza que entra en el conducto de un diente tratado y arma arriba el muñón de la corona.' },
            { termino: 'Anclaje extracoronal', def: 'Una pieza que sale de la cara de la corona, del lado del hueco, y engancha una matriz que va en la prótesis removible; la más simple es una bola sobre un cuello.' },
            { termino: 'Corona telescópica', def: 'Dos coronas una dentro de la otra: la primaria, cementada en el diente, y la secundaria, que entra encima por fricción y va dentro de una prótesis removible.' },
            { termino: 'Conicidad', def: 'Cuánto se cierra cada pared hacia oclusal contra el eje de inserción, en grados. En una telescópica decide cuánto retiene la secundaria.' },
            { termino: 'Férula', def: 'El diente sano que queda arriba del margen, abrazado por la corona. Protege al diente con perno de fracturarse; la literatura pide 1,5 a 2 mm, pareja alrededor.' },
            { termino: 'Sellado apical', def: 'La obturación del conducto que tiene que quedar entre la punta del perno y el ápice (4 mm o más, según la literatura).' },
            { termino: 'Intradós', def: 'La cara interna de la corona, la que apoya sobre el muñón.' },
            { termino: 'Espaciador', def: 'Espacio que se deja entre el intradós y el muñón para el cemento.' },
            { termino: 'Espesor mínimo', def: 'El grosor por debajo del cual el material puede fracturarse. Lo indica el fabricante para cada material.' },
            { termino: 'IFU', def: 'Instructions For Use: las instrucciones de uso que publica el fabricante del material. Es la fuente de las cotas del material.' },
            { termino: 'Estanca', def: 'Malla cerrada, sin agujeros ni bordes sueltos. Es lo que una fresadora o impresora puede leer sin errores.' },
            { termino: 'Socavado', def: 'Zona que no se puede alcanzar desde la dirección de inserción. En el intradós impediría que la corona entre.' },
            { termino: 'Estratificar', def: 'Hacer la corona en dos partes: una estructura fresada (zirconio o metal) y encima la cerámica de recubrimiento, puesta a mano en capas.' },
            { termino: 'Provisorio cáscara', def: 'Corona provisoria hecha antes de tallar, con el adentro de la preparación planeada; se rebasa en la boca sobre el diente ya tallado.' },
            { termino: 'Cofia', def: 'Estructura de espesor parejo sobre el muñón, sin la forma del diente: toda la anatomía la da la cerámica de recubrimiento.' },
            { termino: 'Inlay / onlay', def: 'Inlay (incrustación): rellena la cavidad dentro de las paredes del diente. Onlay: además cubre una o más cúspides.' },
            { termino: 'Conector', def: 'La unión entre dos piezas de un puente. Su área mínima depende del material y la declara el fabricante.' },
            { termino: 'Pilar', def: 'Diente tallado (o implante) sobre el que apoya un puente.' },
            { termino: 'Eje de inserción', def: 'La dirección en la que la restauración entra y sale de la preparación. En la carilla depende del tallado: la ventana o el borde sin cubrir entran por vestibular; con solape incisal la carilla se asienta desde vestibular e incisal (Walls, Steele y Wassell, Br Dent J 2002, carillas de porcelana). Contra él se mide qué retiene (socavado) y cuánto cemento queda.' },
        ],
        errores: [
            'Usar los valores del borrador sin verificarlos: vienen sin fuente a propósito.',
            'Creer que el espesor mínimo cubre toda la pieza: algunos materiales piden más en el borde incisal u oclusal que en las paredes, y la cáscara mide un solo mínimo. La nota de la fuente lo dice; revisalo en el mapa de espesor.',
            'Intentar arreglar con la corona un muñón demasiado alto: si no hay espesor, el problema es la preparación.',
            'En carilla, seguir aunque el registro del Pre-Op no aprobó: la forma saldría corrida.',
            'En inlay u onlay, elegir el tipo antes de tener la pieza de «Corona»: los botones quedan grises hasta que la hay.',
            'Puente: querer cambiar el tipo con el puente armado. Queda bloqueado; quitá un pilar (la × al lado de su número) para soltarlo.',
            'Puente: pilares de arcadas distintas o sin ningún diente entre ellos. Eso no es un puente y el panel lo dice.',
        ],
    },

    modelo: {
        objetivo: 'Armar el modelo imprimible de la arcada y, si hace falta, el troquel removible.',
        videos: [{ src: 'tour/modelo.mp4', titulo: 'La base' }, { src: 'tour/troquel.mp4', titulo: 'El troquel' }, { src: 'tour/puente-troqueles.mp4', titulo: 'Puente: un troquel por pilar' }],
        queHacer: [
            { texto: 'En «Base del modelo» completá la altura total y la base mínima. Elegí si va macizo o hueco (hueco ahorra resina; lleva drenaje).' },
            { texto: 'Escribí la fuente (impresora o protocolo del laboratorio) y tocá «Armar modelo».', hecho: (p) => p.modeloArmado },
            { texto: 'Para el troquel: tocá «Marcar el contorno» y hacé clics alrededor del pilar, por debajo del margen.' },
            { texto: 'Puente: cada pilar lleva su troquel. Marcá el contorno del primero, poné su número en «Pieza» y tocá «Marcar otro troquel»; después marcá el siguiente.' },
            { texto: 'Completá la holgura (con su fuente), la base debajo y, si querés, los pines. Tocá «Cortar troquel».', hecho: (p) => p.troquelCortado },
            { texto: 'Revisá en el panel derecho que todo aprueba y tocá «Confirmar paso». Si el troquel no aprueba, casi siempre el contorno pasó por encima del margen: tocá «Marcar el contorno» de nuevo, más abajo, y volvé a cortar.', hecho: confirmado('modelo') },
        ],
        paraQue: [
            'El escaneo es sólo una cáscara abierta: no se puede imprimir así. El modelo la cierra contra una base plana para obtener un objeto sólido que el laboratorio usa para probar y terminar la corona (ajustar contactos, maquillar, glasear).',
            'El troquel es el diente preparado separado del resto del modelo, removible. Permite sacar el muñón para trabajar el margen de la corona desde todos los lados. Se corta con una holgura para que entre y salga, y los pines o la forma de su base hacen que vuelva siempre a la misma posición.',
        ],
        conceptos: [
            { termino: 'Modelo imprimible', def: 'La arcada convertida en un sólido cerrado con base, lista para impresión 3D.' },
            { termino: 'Troquel', def: 'El pilar recortado del modelo para que se pueda sacar y volver a poner.' },
            { termino: 'Holgura', def: 'El espacio entre el troquel y su alojamiento. Depende de la impresora y la resina; la declara el protocolo del laboratorio.' },
            { termino: 'Drenaje', def: 'Agujero en un modelo hueco para que salga la resina líquida que queda adentro al imprimir.' },
        ],
        errores: [
            'Marcar el contorno del troquel por encima del margen: el corte se come la terminación.',
            'Holgura cero: el troquel no entra o queda trabado.',
        ],
    },

    enviar: {
        objetivo: 'Generar el paquete para el laboratorio o la fresadora.',
        videos: [{ src: 'tour/enviar.mp4', titulo: 'Armar el caso' }],
        queHacer: [
            { texto: 'Completá material, marca y lote, y color del pedido.', hecho: (p) => p.pedidoCompleto },
            { texto: 'Tocá «Armar el caso». Después, «Abrir la carpeta del caso»: ahí están los STL y el pedido para mandar al laboratorio.', hecho: (p) => p.casoEnviado },
            { texto: 'Mirá la barra de abajo: Presupuesto, Pared mínima y Estanca tienen que estar en verde. Fresable queda en gris porque el programa todavía no lo calcula. Si Pared mínima o Estanca quedan en rojo, el archivo no sale: volvé a «Sólido» y corregí lo que dice el aviso.' },
            { texto: 'Tocá «Confirmar paso»: el diseño está terminado.', hecho: confirmado('enviar') },
        ],
        paraQue: [
            'Lo que sale es la corona (o puente) que aprobó la medición, las arcadas tal como llegaron, el modelo y el troquel si aprobaron, un manifiesto con lo que se midió y el pedido en texto.',
            'Si algo no aprueba, el STL NO sale. Es a propósito: un archivo con una advertencia al costado se termina fabricando igual, y el error aparece en la boca del paciente.',
            '«Presupuesto» compara lo que se escribió en el archivo contra lo que se midió en «Sólido» (leyendo el STL de vuelta): debería ser sólo el redondeo.',
        ],
        conceptos: [
            { termino: 'Presupuesto', def: 'No es un precio: la diferencia entre lo diseñado y el STL que se escribió, leído de vuelta (sólo el redondeo).' },
            { termino: 'Pared mínima', def: 'El espesor más fino de la pieza, medido en «Sólido». En rojo, no llega al mínimo declarado del material.' },
            { termino: 'CAM', def: 'Computer-Aided Manufacturing: la fabricación (fresado o impresión) a partir del diseño.' },
            { termino: 'Manifiesto', def: 'Archivo que acompaña al caso con lo que se midió y de dónde sale cada valor.' },
            { termino: 'Fresable', def: 'Que la fresa puede tallar la forma: sin rincones más finos que su radio ni socavados.' },
        ],
        errores: [
            'Pensar que el programa «no exporta» cuando en realidad algo no aprobó: el motivo está en el panel derecho.',
        ],
    },
};

/** El recorrido por la pantalla: cada parada señala una zona marcada con `data-tour`. */
export const RECORRIDO: { zona: string; titulo: string; texto: string }[] = [
    { zona: 'cabecera', titulo: 'La barra de arriba',
      texto: 'Muestra qué caso y qué archivo tenés abierto. A la derecha está el estado del Motor (el programa que hace los cálculos): verde quiere decir que está conectado.' },
    { zona: 'pasos', titulo: 'Los pasos del diseño',
      texto: 'A la izquierda elegís qué diseñás: Corona, Carilla, Incrustación u Onlay (los puentes se arman desde Corona). El diseño se hace en orden, de izquierda a derecha: Caso → Margen → Corona → Oclusión → Sólido → Modelo → Enviar (en una carilla, Corona y Oclusión no aplican). Un paso se habilita cuando confirmás el anterior, porque depende de él (sin margen no hay corona). Podés volver a un paso ya hecho tocándolo. El tilde verde marca los confirmados.' },
    { zona: 'herramientas', titulo: 'Herramientas de la vista',
      texto: 'Regla: hacé clic en dos puntos para medir una distancia, o en tres para medir el ángulo del medio. Tijera: corta la vista con un plano para ver adentro (sólo cambia lo que ves, no modifica nada). Curita: edita la malla — marcás una zona con un polígono (o un pedazo suelto) y la borrás, te quedás con ella o la separás; sirve para limpiar restos del escaneo, y «Deshacer» la devuelve.' },
    { zona: 'lienzo', titulo: 'El lienzo 3D',
      texto: 'Acá se ve el escaneo. Con el mouse: botón izquierdo y arrastrar = girar; botón derecho y arrastrar = desplazar; rueda = acercar o alejar. Un clic sin arrastrar marca puntos (por ejemplo, los anclajes del margen). En un trackpad: dos dedos para acercar.' },
    { zona: 'panel', titulo: 'El panel del paso',
      texto: 'Explica el paso actual y muestra lo que midió el programa. Los avisos dicen qué falta y qué corregir. Si un valor dice «falta declarar» es porque nadie indicó de dónde sale. Cuando todo está bien, el botón de abajo confirma el paso y te lleva al siguiente.' },
    { zona: 'porton', titulo: 'Los controles de salida',
      texto: 'Siempre a la vista: Presupuesto, Pared mínima, Fresable y Estanca. Gris = todavía no se midió (Fresable, por ahora, no se calcula); verde = aprueba; rojo = no aprueba. El caso no sale si alguno está en rojo.' },
    { zona: 'guia', titulo: 'La guía, siempre a mano',
      texto: 'Este botón abre la guía del paso en el que estés: qué hacer (se va tildando solo), para qué sirve, los conceptos y los errores frecuentes. Empezá por el paso «Caso».' },
];
