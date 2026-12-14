import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DE LA PRÓTESIS TOTAL (`PantallaProtesis.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: ningún número sin fuente; las alturas del plano y los espesores dependen del
 * paciente y del material y se explican como «lo decide el profesional» o «lo declara el fabricante». Los avisos son del
 * Motor (`protesis_total.py`): acá se explica qué quieren decir.
 */

export interface ProgresoProtesis {
    archivos: boolean;
    arcada: boolean;
    eje: boolean;
    puntosBorde: number;
    montada: boolean;
    montajeAprueba: boolean;
    base: boolean;
    aprueba: boolean;
}

export const pasoProtesis = (p: ProgresoProtesis) => (!p.arcada ? 0 : !p.eje || p.puntosBorde < 3 ? 1 : !p.montada ? 2 : 3);

export const LECCIONES_PROTESIS: PasoGuia<ProgresoProtesis>[] = [
    {
        titulo: 'La arcada desdentada',
        icono: 'folder_open',
        objetivo: 'Cargar el escaneo del reborde sin dientes y decir si es la arcada de arriba o la de abajo.',
        videos: [{ src: 'tour/protesis-total.mp4', titulo: 'Prótesis total, de punta a punta' }],
        queHacer: [
            { texto: 'Arrastrá el escaneo al recuadro punteado, o tocá «Elegir archivos». Tiene que ser el reborde entero, con el fondo del vestíbulo; en la superior, también el paladar.', hecho: (p) => p.archivos },
            { texto: 'Tocá la ficha del escaneo. A la izquierda aparece «1 · Arcada».', hecho: (p) => p.arcada },
            { texto: 'Elegí «Superior» o «Inferior». Cambia el borde (arriba cubre el paladar, abajo es una herradura) y los números de los dientes.' },
        ],
        paraQue: [
            'Una prótesis total (dentadura completa) reemplaza todos los dientes de una arcada. Se apoya en el reborde —lo que queda del hueso cubierto de encía— y se sostiene por el contacto con la mucosa y el sellado de su borde.',
            'En el flujo digital se diseña sobre el escaneo del reborde: el programa propone el borde a partir de lo que reconoce y el profesional lo ajusta.',
        ],
        conceptos: [
            { termino: 'Reborde', def: 'Lo que queda del hueso que sostenía los dientes, cubierto de encía. Con los años se reabsorbe y baja.' },
            { termino: 'Cresta', def: 'La línea más alta del reborde, de un extremo al otro de la arcada.' },
        ],
        errores: ['Cargar un escaneo con dientes: el programa busca la cresta del reborde y no la encuentra.'],
    },
    {
        titulo: 'Eje y borde',
        icono: 'border_outer',
        objetivo: 'Que el programa encuentre la cresta y proponga hasta dónde llega la base.',
        queHacer: [
            { texto: 'Escribí cuántos mm por fuera de la cresta baja el borde (y, en la inferior, cuántos por dentro) y tocá «Proponer». El programa dibuja el borde sobre el escaneo.', hecho: (p) => p.eje },
            { texto: 'Si el programa dice que no encuentra la cresta (o que sale despareja), tocá «Marcar la cresta»: clic sobre lo más alto del reborde, en orden, de un extremo de atrás al otro pasando por adelante, al menos 4 puntos; «Listo» y otra vez «Proponer». El montaje usa esa misma cresta.' },
            { texto: 'Girá el modelo y mirá que el borde quede en el fondo del vestíbulo, sin pasarse. Si no, «Marcar a mano»: clic por clic, en orden, dando la vuelta; arriba, la línea de atrás va por donde el paladar duro se vuelve blando (el post-dam).', hecho: (p) => p.puntosBorde >= 3 },
            { texto: 'El eje es hacia dónde mira la boca. Si el modelo quedó dado vuelta, «Invertir».' },
        ],
        paraQue: [
            'El borde decide la retención: una base más extendida es más estable, pero no puede trabar los movimientos de los músculos ni del labio. El programa propone una línea pareja a partir de la cresta; el borde verdadero lo dicta la anatomía del paciente, y por eso se revisa.',
        ],
        conceptos: [
            { termino: 'Vestíbulo', def: 'El surco entre la encía y el labio o la mejilla. El borde de la base termina en su fondo.' },
            { termino: 'Post-dam', def: 'La línea de atrás de la prótesis de arriba, donde el paladar duro pasa a blando: ahí la base sella.' },
        ],
        errores: ['Dejar la propuesta sin mirarla: en un escaneo corto, el borde puede quedar en el borde del archivo y no en el vestíbulo.'],
    },
    {
        titulo: 'Montaje de los dientes',
        icono: 'grid_view',
        objetivo: 'Poner los catorce dientes sobre la cresta, uno al lado del otro, con las puntas en el plano oclusal.',
        queHacer: [
            { texto: 'Escribí a qué altura de la cresta va el plano oclusal adelante (en la línea media) y atrás (donde termina el último diente), y cuántos mm por vestibular de la cresta van los anteriores. Con su fuente: el registro del paciente o el rodete. Opcional: el radio de la curva de compensación; vacío, los dientes van sobre un plano.' },
            { texto: 'Tocá «Montar los dientes». El programa los pone desde la línea media hacia atrás, cada uno corrido sobre la cresta hasta tocar al anterior.', hecho: (p) => p.montada },
            { texto: 'Leé lo medido: todas las puntas sobre el plano y, entre vecinos, la separación. Para correr o girar un diente, abrí la misma arcada en «Encerado diagnóstico»: los dientes quedan ahí, como su encerado.', hecho: (p) => p.montajeAprueba },
        ],
        paraQue: [
            'Los programas de prótesis ubican los dientes sobre la forma de la arcada y después se ajusta la posición de los anteriores (respecto de la papila incisiva y los caninos) para la estética. Acá los posteriores van sobre la cresta y los anteriores corridos por vestibular lo que se declare.',
            'Las tres medidas dependen del paciente —el labio, la dimensión vertical, cuánto se reabsorbió el reborde— y el escaneo no las trae: por eso no hay valores puestos.',
        ],
        conceptos: [
            { termino: 'Plano oclusal', def: 'El plano donde se encuentran los dientes de arriba con los de abajo. Acá, el que tocan todas las puntas.' },
            { termino: 'Montaje', def: 'Colocar los dientes artificiales sobre la base, en su lugar.' },
            { termino: 'Curva de compensación', def: 'En vez de un plano, las puntas siguen una esfera: de adelante atrás (curva de Spee) y de lado a lado (curva de Wilson). Ayuda a que la prótesis no se despegue de atrás cuando la mandíbula avanza.' },
        ],
        errores: ['Un plano muy bajo: los dientes quedan pegados al reborde y debajo no entra la base (el paso siguiente lo avisa).'],
    },
    {
        titulo: 'Base y encía',
        icono: 'layers',
        objetivo: 'Armar la base debajo de los dientes, con la encía, y bajar los archivos para fabricar.',
        queHacer: [
            { texto: 'Escribí el espesor de la base, el mínimo del material, el alivio y cuánto del cuello del diente cubre la encía, con su fuente (las instrucciones de la resina de base).' },
            { texto: 'En la superior, si querés el post-dam: «Marcar el post-dam» y clic sobre el paladar por la línea de vibración, de una escotadura hamular a la otra; «Listo», y escribí la profundidad y el ancho con su fuente. Es opcional: sin marcar, la base no lo lleva.' },
            { texto: 'Si hay zonas que no tienen que cargar (la papila incisiva, el rafe, un torus): «Marcar una zona», clic alrededor dando la vuelta y «Listo»; se pueden marcar varias. Escribí cuánto más se separa la base adentro y la rampa desde el contorno, con su fuente.' },
            { texto: 'Opcional, la papila: con ella el borde de la encía deja de ser recto y hace el festoneado, igual que en la encía del puente.' },
            { texto: 'Opcional, la eminencia: cuánto sobresale cada raíz por vestibular. Nace en la línea de la encía, es máxima a mitad de camino a la vertiente del reborde y se desvanece.' },
            { texto: 'Opcional, la depresión entre las raíces: cuánto se hunde la tronera por vestibular, con el mismo perfil. El programa mide cuánto se hundió cada una y cuánta base queda debajo del fondo; si queda menos que el mínimo del material, no aprueba.' },
            { texto: 'Tocá «Armar la base». Leé lo medido: el espesor más fino, la encía sobre cada cuello y la distancia de cada diente al reborde.', hecho: (p) => p.base },
            { texto: 'Si aprueba, bajá la base (con los alvéolos), los dientes y la prótesis entera.', hecho: (p) => p.aprueba },
        ],
        paraQue: [
            'La base copia el reborde por dentro y lleva la encía por fuera. Se puede fabricar en una pieza o en dos —la base y los dientes por separado, pegados después—; por eso el programa entrega los dos archivos y la prótesis entera.',
            'Debajo de cada diente tiene que entrar el mínimo del material. Si no entra, el aviso dice cuál diente y qué hacer: subir el plano oclusal o desgastar el diente por cervical.',
        ],
        conceptos: [
            { termino: 'Alvéolo', def: 'El hueco de la base donde va pegado cada diente.' },
            { termino: 'Depresión entre las raíces', def: 'El hundido de la encía entre dos eminencias, en la tronera por vestibular: junto con las eminencias hace que la base se vea como encía y no como una pared lisa.' },
            { termino: 'Alivio', def: 'Un espacio entre el reborde y la base, para no apretar la mucosa.' },
        ],
        errores: ['Copiar un espesor de otro material: cada resina declara el suyo.'],
    },
    {
        titulo: 'O fija: la encía del puente',
        icono: 'dentistry',
        objetivo: 'Si la prótesis va atornillada sobre implantes, armar la encía rosa del puente en vez de la base.',
        videos: [{ src: 'tour/encia-puente.mp4', titulo: 'La encía del puente, de punta a punta' }],
        queHacer: [
            { texto: 'En el paso 4 tocá «Fija, sobre implantes».' },
            { texto: 'Escribí cuánto del cuello cubre la encía y la separación al reborde (0 = apoya), con su fuente (el protocolo del laboratorio, la literatura).' },
            { texto: 'Opcional, la papila: cuánto sube la encía entre diente y diente. Con ella la línea deja de ser recta y hace el festoneado: baja en el medio de cada diente y sube en punta en cada tronera, hasta el contacto si los dientes se tocan más abajo.' },
            { texto: 'Opcional, la eminencia de las raíces: cuánto sobresale cada raíz por vestibular, a mitad de camino entre la línea de la encía y el reborde. El programa mide cuánto quedó en cada diente.' },
            { texto: 'Opcional, la depresión entre las raíces: cuánto se hunde la tronera por vestibular entre dos raíces, con el mismo perfil que la eminencia. El programa mide cuánto se hundió cada tronera.' },
            { texto: 'Tocá «Armar la encía». Leé lo medido: la encía sobre cada cuello, la separación real al reborde, lo que apoya y si salió en una sola pieza.', hecho: (p) => p.base },
            { texto: 'Si aprueba, bajá la encía sola (para estratificarla en rosa), los dientes o el puente entero en una pieza (para fresarlo monolítico).', hecho: (p) => p.aprueba },
        ],
        paraQue: [
            'Cuando se perdió hueso y encía, los dientes del puente quedarían largos y con espacios negros entre ellos. La encía artificial repone ese tejido: llena las troneras y llega hasta el reborde.',
            'Por abajo no copia la mucosa como una base: queda a la separación que se pide, para poder limpiar debajo del puente. El programa mide esa separación de verdad y avisa si algún diente queda más cerca del reborde que eso.',
        ],
        conceptos: [
            { termino: 'Tronera', def: 'El espacio en forma de V entre dos dientes vecinos, debajo del punto de contacto; en la boca la llena la papila.' },
            { termino: 'Híbrida', def: 'Prótesis fija atornillada sobre implantes que repone dientes y encía.' },
            { termino: 'Monolítico', def: 'Fresado de un solo bloque de material, sin estratificar.' },
        ],
        errores: ['Separación 0 en un puente atornillado: apoya en toda la mucosa y no se puede higienizar debajo. Si va así, que sea a propósito y con su fuente.'],
    },
];
