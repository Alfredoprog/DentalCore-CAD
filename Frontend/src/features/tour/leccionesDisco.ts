import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DEL DISCO DE FRESADO (`PantallaDisco.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: el disco, la separación y los conectores son del fabricante del disco, de la fresa y
 * del laboratorio, con su fuente; no hay valores de ejemplo. Lo medido y los avisos son del Motor (`anidado.py`).
 *
 * Los `videos` quedan vacíos hasta que se graben; el comentario de cada paso dice qué clips hacen falta.
 */

export interface ProgresoDisco {
    casos: number;
    disco: boolean;
    fuente: boolean;
    acomodado: boolean;
    aprueba: boolean;
}

export const pasoDisco = (p: ProgresoDisco) => (p.casos === 0 ? 0 : 1);

export const LECCIONES_DISCO: PasoGuia<ProgresoDisco>[] = [
    {
        titulo: 'Casos',
        icono: 'checklist',
        objetivo: 'Elegir qué trabajos van a este disco.',
        // videos (a grabar): «Elegir los casos enviados» · «Sumar la carpeta de otro caso»
        videos: [],
        queHacer: [
            { texto: 'La lista muestra los casos que salieron por «Enviar» en la pantalla de diseño, en esta computadora. Tildá los que van en este disco.',
              hecho: (p) => p.casos > 0 },
            { texto: 'Para sumar uno que no está en la lista, escribí la carpeta del caso en «Carpeta de otro caso» y tocá «Sumar».' },
            { texto: 'Si la lista está vacía, primero terminá un caso en la pantalla de diseño (botón «Diseño», arriba a la izquierda) hasta el paso «Enviar».' },
        ],
        paraQue: [
            'En el laboratorio se fresan varias piezas juntas de un mismo disco de material. Antes hay que acomodarlas para que entren todas sin tocarse: eso se llama anidar.',
            'Cada pieza que sale por «Enviar» ya viene orientada en su eje de fresado. Acá sólo se ubica y se gira dentro del plano del disco: eso no cambia desde dónde se fresa.',
            'Un disco es de un solo material y color: juntá en él sólo trabajos que van en ese material.',
        ],
        conceptos: [
            { termino: 'CAM', def: 'La fabricación a partir del diseño: fresado o impresión.' },
            { termino: 'Disco', def: 'El bloque redondo de material del que la fresadora talla las piezas.' },
            { termino: 'Anidar', def: 'Acomodar varias piezas en el disco aprovechando el lugar, sin que se toquen.' },
            { termino: 'Eje de fresado', def: 'La dirección desde la que la fresa talla la pieza. Es el eje de inserción de la restauración.' },
        ],
        errores: [
            'Mezclar en un disco trabajos de distinto material o color.',
            'Buscar en la lista casos enviados desde otra computadora: la lista es de ésta. Esos se suman por su carpeta.',
        ],
    },
    {
        titulo: 'Disco',
        icono: 'album',
        objetivo: 'Declarar el disco y la separación, acomodar las piezas y revisar lo que midió el programa.',
        // videos (a grabar): «Completar el disco y la fuente» · «Conectores de sostén» · «Acomodar y leer el resultado»
        videos: [],
        queHacer: [
            { texto: 'Completá en mm el «Diámetro del disco» y el «Alto del disco» (los del disco que vas a usar) y la «Separación entre piezas» (la fresa más el conector de sostén).',
              hecho: (p) => p.disco },
            { texto: 'En «Fuente» escribí de dónde salen (el disco del fabricante, la fresa, el protocolo del laboratorio).', hecho: (p) => p.fuente },
            { texto: 'Opcional: tildá «Conectores de sostén» y completá cuántos por pieza, su diámetro y su largo afuera de la pieza, con la fuente (fresadora y material del laboratorio).' },
            { texto: 'Tocá «Acomodar en el disco».', hecho: (p) => p.acomodado },
            { texto: 'Leé el resultado: «Entran las …» o «Entran … de …». Si alguna no entra, el aviso dice cuál y por qué; esa va en otro disco.',
              hecho: (p) => p.aprueba },
            { texto: 'En «Medido después de acomodar» compará la separación más chica y la distancia al borde con lo que pediste. Girá el disco en el lienzo para verlo.' },
            { texto: 'Bajá «Descargar STL» y «Ubicaciones (JSON)» para el programa de la fresadora.' },
        ],
        paraQue: [
            'La separación es el lugar que necesita la fresa para pasar entre dos piezas, más el conector que las sostiene. Depende de la fresa y del laboratorio: lo declaran ellos.',
            'Una pieza más alta que el disco no entra en ese disco, por más lugar que haya.',
            'Los conectores de sostén son los puentecitos que dejan la pieza unida al disco mientras se fresa. Salen a la altura del mayor contorno, lejos del margen y de la cara de masticación.',
            'El JSON tiene dónde quedó cada pieza y cuánto se giró; con él el programa de la fresadora la ubica igual.',
            'Lo que se informa se midió después de acomodar: no es la separación pedida sino la que quedó.',
        ],
        conceptos: [
            { termino: 'Separación', def: 'Distancia mínima entre dos piezas en el disco, y entre una pieza y el borde.' },
            { termino: 'Conector de sostén', def: 'Unión fina entre la pieza y el disco que la sostiene durante el fresado; después se corta.' },
            { termino: 'Mayor contorno', def: 'La parte más ancha de la pieza vista desde el eje de fresado.' },
            { termino: 'JSON', def: 'Archivo de texto con datos ordenados. Acá, la posición y el giro de cada pieza.' },
        ],
        errores: [
            'Poner las medidas de otro disco: son las del disco que vas a usar (y su área útil, si el fabricante o la fresadora la declaran).',
            'Copiar la separación de otro laboratorio: depende de la fresa que uses.',
            'Mandar el disco sin mirar el aviso de las piezas que no entraron.',
        ],
    },
];
