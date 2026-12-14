import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DEL ESQUELÉTICO (`PantallaEsqueletico.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: ningún número sin fuente; la profundidad del socavado, los anchos y espesores
 * dependen de la aleación y del diente y se explican como «lo decide el profesional». Los avisos son del Motor
 * (`esqueletico.py`): acá se explica qué quieren decir.
 */

export interface ProgresoEsqueletico {
    archivos: boolean;
    arcada: boolean;
    eje: boolean;
    pilares: number;
    pilaresCompletos: number;
    puntosConector: number;
    sillas: number;
    armado: boolean;
    aprueba: boolean;
}

export const pasoEsqueletico = (p: ProgresoEsqueletico) =>
    !p.arcada ? 0 : !p.eje ? 1 : p.pilaresCompletos < 1 ? 2 : p.puntosConector < 3 ? 3 : 4;

export const LECCIONES_ESQUELETICO: PasoGuia<ProgresoEsqueletico>[] = [
    {
        titulo: 'La arcada',
        icono: 'folder_open',
        objetivo: 'Cargar el escaneo de la arcada con los dientes que quedan y las brechas.',
        videos: [{ src: 'tour/esqueletico.mp4', titulo: 'El esquelético, de punta a punta' }],
        queHacer: [
            { texto: 'Arrastrá el escaneo al recuadro punteado, o tocá «Elegir archivos». Tiene que verse cada pilar entero, con su cuello, y el reborde de las brechas.', hecho: (p) => p.archivos },
            { texto: 'Tocá la ficha del escaneo. A la izquierda aparece «1 · Arcada».', hecho: (p) => p.arcada },
        ],
        paraQue: [
            'El esquelético es la estructura de metal de una prótesis parcial removible: se apoya en los dientes que quedan (los pilares) y lleva, sobre las brechas, la base de resina con los dientes.',
            'Sus partes son el conector mayor (la placa o barra que une los dos lados), los apoyos (que la sostienen sobre los pilares), los retenedores (los brazos que la sujetan) y la malla donde se agarra la resina.',
        ],
        conceptos: [
            { termino: 'Pilar', def: 'Un diente que sostiene la prótesis: lleva un apoyo y un retenedor.' },
            { termino: 'Brecha', def: 'El espacio donde faltan dientes. Sobre ella va la silla.' },
        ],
        errores: ['Un escaneo cortado justo debajo del cuello del pilar: el programa no ve dónde está su parte más ancha.'],
    },
    {
        titulo: 'La vía de inserción',
        icono: 'straighten',
        objetivo: 'Decidir en qué dirección entra y sale la prótesis.',
        queHacer: [
            { texto: 'Tocá «Proponer»: el programa toma la dirección perpendicular al plano de la arcada.', hecho: (p) => p.eje },
            { texto: 'Si el modelo quedó dado vuelta (la vía apunta hacia la encía), «Invertir». Al cambiarla cambian el ecuador de cada pilar y dónde quedan las retenciones.' },
        ],
        paraQue: [
            'La prótesis entra siempre en la misma dirección. Respecto de esa dirección, cada pilar tiene una línea donde es más ancho —el ecuador— y por debajo una zona que queda escondida: el socavado. El brazo retentivo termina ahí; el resto del metal no puede pasar por ahí, porque la prótesis no entraría.',
            'Es lo que hace el paralelígrafo en el modelo de yeso: con el modelo inclinado de una manera, la varilla vertical marca el ecuador de cada diente.',
        ],
        conceptos: [
            { termino: 'Vía de inserción', def: 'La dirección en que la prótesis entra y sale de la boca.' },
            { termino: 'Ecuador', def: 'La línea donde el pilar es más ancho, mirado en la vía de inserción.' },
            { termino: 'Socavado', def: 'Lo que queda por debajo del ecuador: escondido desde arriba. Se mide en mm hacia adentro con una galga.' },
        ],
        errores: ['Cambiar la vía después de marcar los pilares: el ecuador de cada uno cambia, y hay que volver a marcarlos.'],
    },
    {
        titulo: 'Los pilares',
        icono: 'pan_tool',
        objetivo: 'En cada pilar, marcar el centro, dónde va el apoyo y hasta dónde llegan los brazos.',
        queHacer: [
            { texto: 'Tocá «Agregar pilar» y hacé clic en el centro de la cara de arriba del diente. El programa dibuja su ecuador.', hecho: (p) => p.pilares > 0 },
            { texto: 'Clic en el reborde marginal del lado de la brecha: ahí va el apoyo, y de ahí nacen los brazos y la placa que baja a la brecha.' },
            { texto: 'Antes de agregar el pilar, elegí el retenedor: circunferencial (el brazo por el lado corto), anular (la vuelta larga, para el molar inclinado con el socavado del lado del apoyo) o barra en I (entra desde la encía; con un apoyo mesial es el RPI).' },
            { texto: 'Clic donde termina el brazo retentivo (del lado de afuera, en general). La punta baja hasta el socavado que escribas. En la barra, el clic es dónde va la punta, después otro sobre la encía adentro de la silla (donde se une) y, para el RPI, otro arriba de la cara proximal del lado de la brecha: la placa.' },
            { texto: 'Si querés recíproco, clic donde termina (del otro lado). Corre entero por encima del ecuador.', hecho: (p) => p.pilaresCompletos > 0 },
        ],
        paraQue: [
            'El apoyo transmite la fuerza de la masticación al diente, a lo largo de su eje, y evita que la prótesis se hunda en la encía.',
            'El brazo retentivo es flexible: pasa por encima del ecuador y en su último tercio baja al socavado, donde se traba. El recíproco va del otro lado, rígido, por encima del ecuador: sostiene el diente mientras el retentivo se abre al entrar.',
        ],
        conceptos: [
            { termino: 'Apoyo oclusal', def: 'La cuchara de metal sobre el reborde marginal del pilar.' },
            { termino: 'Brazo retentivo', def: 'El brazo que se flexiona al entrar y termina en el socavado: es lo que sujeta.' },
            { termino: 'Brazo recíproco', def: 'El brazo rígido del lado opuesto, todo por encima del ecuador.' },
            { termino: 'Barra en I', def: 'Un retenedor que sube desde la encía, separado de ella, y toca el diente sólo cerca de la punta, en el socavado. Muestra menos metal y se usa en el RPI.' },
            { termino: 'Placa proximal', def: 'La placa que apoya sobre el plano guía de la cara del pilar que da a la brecha. Debajo del ecuador va derecha (bloqueada): si no, la prótesis no entra. El programa dice dónde apoya y cuánto queda separada.' },
            { termino: 'Anular', def: 'Un brazo que rodea casi todo el pilar, para el molar inclinado cuyo socavado queda del mismo lado que el apoyo.' },
        ],
        errores: [
            '«La punta no llega a un socavado de… mm»: de ese lado el diente no tiene esa retención. Probá otra profundidad, el otro lado del diente u otra vía de inserción.',
        ],
    },
    {
        titulo: 'Conector y sillas',
        icono: 'polyline',
        objetivo: 'Dibujar el conector mayor y, sobre cada brecha, la silla con su malla.',
        queHacer: [
            { texto: 'Tocá «Marcar el conector» y hacé clic alrededor de la zona que cubre (paladar o lingual), en orden, dando la vuelta.', hecho: (p) => p.puntosConector >= 3 },
            { texto: 'Para cada brecha, «Nueva silla» y clic alrededor de la brecha. Que se toque con el conector y con las placas que bajan de los apoyos.', hecho: (p) => p.sillas > 0 },
        ],
        paraQue: [
            'El conector mayor une las dos mitades y reparte la fuerza; tiene que ser rígido. La silla es una malla separada del reborde: la resina de la base pasa por debajo y por los agujeros y queda agarrada.',
        ],
        conceptos: [
            { termino: 'Conector mayor', def: 'La placa o barra que une un lado con el otro.' },
            { termino: 'Conector menor', def: 'La placa que baja del apoyo por la cara del pilar hasta el conector o la silla.' },
            { termino: 'Alivio', def: 'El espacio que se deja debajo de la malla para la resina.' },
        ],
        errores: ['Una silla que no toca el conector ni la placa del apoyo: queda suelta y el programa lo avisa.'],
    },
    {
        titulo: 'Armar y revisar',
        icono: 'construction',
        objetivo: 'Escribir las medidas con su fuente, armar el esquelético y bajarlo.',
        queHacer: [
            { texto: 'Escribí las medidas del brazo, del apoyo, del conector y de la malla, cada grupo con su fuente (las indicaciones de la aleación o la literatura).' },
            { texto: 'Tocá «Armar el esquelético». Leé lo medido: dónde termina cada punta, los espesores y si alguna pieza quedó suelta.', hecho: (p) => p.armado },
            { texto: 'Si aprueba, bajá el STL.', hecho: (p) => p.aprueba },
        ],
        paraQue: [
            'El programa arma las cáscaras sobre el modelo con los socavados bloqueados —así ninguna parte rígida traba la entrada— y suma los brazos y los apoyos tal cual, porque son más finos que la grilla.',
        ],
        conceptos: [
            { termino: 'Bloqueo', def: 'Rellenar los socavados del modelo antes de diseñar: el metal rígido no entra en ellos.' },
        ],
        errores: [
            '«… no toca el armazón»: el apoyo o el brazo quedó flotando. Revisá que la placa proximal llegue (el apoyo sobre el reborde marginal del lado de la brecha) o alargá el borde del conector.',
        ],
    },
];
