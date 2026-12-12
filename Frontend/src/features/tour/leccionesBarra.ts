import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DE LA BARRA SOBRE IMPLANTES (`PantallaBarra.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: ningún número sin fuente; la sección, el área del conector y la separación a la
 * encía son del fabricante de la barra, del material o del protocolo, y se explican así, sin valores de ejemplo. Los avisos
 * son del Motor (`barra.py`, `scanbody.py`).
 *
 * Los `videos` quedan vacíos hasta que se graben; el comentario de cada paso dice qué clips hacen falta.
 */

export interface ProgresoBarra {
    archivos: boolean;
    escaneo: boolean;
    implantes: number;
    cotasListas: boolean;
    disenada: boolean;
    aprueba: boolean;
}

export const pasoBarra = (p: ProgresoBarra) => (!p.escaneo ? 0 : p.implantes < 2 ? 1 : 2);

export const LECCIONES_BARRA: PasoGuia<ProgresoBarra>[] = [
    {
        titulo: 'Escaneo',
        icono: 'folder_open',
        objetivo: 'Cargar y abrir el escaneo de la encía con los implantes (o con sus scanbodies).',
        // videos (a grabar): «Cargar el caso y abrir el escaneo de los implantes» · «Revisar que se ven todas las plataformas»
        videos: [],
        queHacer: [
            { texto: 'Si el lienzo muestra el recuadro para soltar archivos, arrastrá ahí los escaneos (o tocá «Elegir archivos» o «Carpeta»). Si tenés el STL del scanbody del fabricante o un encerado de los dientes, cargalos también: se eligen después.',
              hecho: (p) => p.archivos },
            { texto: 'Tocá la ficha del escaneo de la encía con los implantes. A la izquierda aparece «1 · Escaneo» con el nombre del archivo.', hecho: (p) => p.escaneo },
            { texto: 'Girá el escaneo y comprobá que se ve entera cada plataforma de implante (o cada scanbody).' },
            { texto: 'Si elegiste mal, «Cambiar» vuelve a la lista de archivos.' },
        ],
        paraQue: [
            'Una barra sobre implantes es una estructura que une varios implantes; sobre ella se apoya y se sujeta una prótesis removible (sobredentadura). El programa la diseña con las medidas que declares y mide si se puede fabricar.',
            'El escaneo tiene que mostrar dónde está cada implante. Se escanea la plataforma directo o con un scanbody: una pieza atornillada al implante, de forma conocida, que el escáner lee mejor.',
            'El programa no trae scanbodies: los fabricantes publican sus archivos para uso propio de quien los baja, así que cada laboratorio carga el suyo.',
        ],
        conceptos: [
            { termino: 'Implante', def: 'Tornillo colocado en el hueso que reemplaza la raíz de un diente.' },
            { termino: 'Plataforma', def: 'La cara de arriba del implante, donde asienta lo que se atornilla encima.' },
            { termino: 'Scanbody', def: 'Pieza de forma conocida que se atornilla al implante para escanearlo. Con su archivo, el programa sabe exactamente dónde está el implante.' },
            { termino: 'Sobredentadura', def: 'Prótesis removible que se apoya y se traba sobre implantes (acá, sobre la barra).' },
        ],
        errores: [
            'Abrir el escaneo del encerado o de la arcada con dientes en vez del de la encía con los implantes.',
            'Seguir con un escaneo donde la encía tapa alguna plataforma: no hay dónde hacer clic.',
        ],
    },
    {
        titulo: 'Implantes',
        icono: 'ads_click',
        objetivo: 'Marcar cada implante, en orden de la arcada, para que el programa sepa dónde va cada pilar.',
        // videos (a grabar): «Marcar las plataformas en orden» · «Marcar con scanbody: completar sus datos y alinear»
        videos: [],
        queHacer: [
            { texto: 'Al abrir el escaneo ya se está marcando (el botón dice «Listo»).' },
            { texto: 'Sin scanbody: hacé clic en el centro de la plataforma de cada implante, en orden de la arcada, de un extremo al otro, sin saltear ninguno.',
              hecho: (p) => p.implantes >= 2 },
            { texto: 'Con scanbody (opcional): en el desplegable elegí su STL y completá los seis campos: dónde está la plataforma en ese archivo y el eje hacia la prótesis (tres números x y z cada uno) con su fuente, la tolerancia (mm) con su fuente, y el recorte de abajo. Esos datos los da el fabricante del scanbody o los mide el laboratorio. Después, clic en la punta de cada scanbody, en orden.' },
            { texto: 'Mirá los avisos: si un scanbody no coincide con el escaneo dentro de la tolerancia, ese implante no se agrega.' },
            { texto: '«Deshacer» saca el último implante; «Listo» termina de marcar. La línea que une los puntos es el recorrido de la barra.' },
        ],
        paraQue: [
            'Cada clic es un implante. El programa mide el eje de cada uno sobre la superficie alrededor del clic (o lo toma del scanbody alineado) y arma la barra por un eje común: la dirección en la que entra, de una sola pieza.',
            'El orden importa: la barra pasa por los implantes en el orden en que los marcaste. Uno desordenado hace que la barra cruce la arcada.',
            'Con scanbody, el programa acomoda el modelo del scanbody sobre el escaneo y de ahí saca la plataforma y el eje. Si no coincide, no lo usa: un implante mal ubicado es una barra que no asienta.',
        ],
        conceptos: [
            { termino: 'Eje común', def: 'La dirección en la que entra la barra entera. Sale de los ejes de todos los implantes.' },
            { termino: 'Divergencia', def: 'Cuánto se aparta el eje de un implante del eje común, en grados.' },
            { termino: 'Tolerancia de coincidencia', def: 'Cuánto puede separarse el scanbody alineado del escaneo para darlo por bueno. La declara el laboratorio, con su fuente.' },
            { termino: 'Recorte', def: 'Cuánto de la parte de abajo del scanbody no se usa para alinear (suele estar tapada por la encía).' },
        ],
        errores: [
            'Marcar los implantes en desorden.',
            'Hacer clic al costado de la plataforma: el eje se mide sobre la superficie de ahí y sale torcido.',
            'Cambiar el scanbody en el desplegable: borra los implantes ya marcados.',
            'Usar el archivo de un scanbody que no es el del implante del paciente.',
        ],
    },
    {
        titulo: 'Cotas',
        icono: 'tune',
        objetivo: 'Elegir la forma de la barra, escribir sus medidas con la fuente, diseñarla y revisar lo medido.',
        // videos (a grabar): «Elegir el perfil y completar las medidas» · «Perfil del catálogo» · «Estructura secundaria» · «Reducir desde el encerado» · «Diseñar y leer lo medido»
        videos: [],
        queHacer: [
            { texto: 'Elegí la forma del corte de la barra: Rectangular, Redonda, Ovalada, Hader o «Del catálogo» (pegás el contorno exacto del fabricante, un punto por línea: «lateral vertical» en mm).' },
            { texto: 'Completá las medidas (pasá el mouse para ver qué es cada una): alto y ancho de la sección (en la redonda, sólo el ancho), radio de las esquinas (sólo rectangular; vacío = esquinas vivas), separación a la encía, área mínima del conector y diámetro del pilar. En Hader, también el ancho del alma.' },
            { texto: 'En «Fuente» escribí de dónde salen (catálogo de la barra, instrucciones del material, literatura). Con todo completo se habilita «Diseñar».',
              hecho: (p) => p.cotasListas },
            { texto: 'Opcional: «Estructura secundaria» (la pieza que calza encima de la barra). Completá holgura, espesor y su fuente.' },
            { texto: 'Opcional: «Reducir desde el encerado». Elegí el archivo del encerado, escribí el espacio que necesitan los dientes y su base, elegí «plano» o «anatómico» y escribí la fuente.' },
            { texto: 'Tocá «Diseñar» (hace falta haber marcado al menos dos implantes).', hecho: (p) => p.disenada },
            { texto: 'Leé «La barra aprueba» o «La barra NO aprueba» y los avisos. En «Medido sobre la malla», la sección más chica contra la pedida, la separación a la encía, el largo y cuánto se aparta cada implante del eje común.',
              hecho: (p) => p.aprueba },
            { texto: 'Si aprueba, tocá «Descargar STL» (y «Descargar STL de la secundaria», si la pediste).' },
        ],
        paraQue: [
            'La sección es la forma del corte de la barra. Sus medidas salen del catálogo del fabricante de la barra; el área mínima del conector, del material. Ninguna trae valor: lo declara el fabricante.',
            'La separación a la encía deja lugar para limpiar debajo de la barra. La decide el profesional, con su fuente.',
            'Hader es un perfil con una cabeza redondeada arriba y un alma más angosta abajo, sobre el que se traba un clip de la prótesis.',
            'La estructura secundaria es la pieza que va dentro de la prótesis y calza sobre la barra. Sale por el mismo eje común, sin retenciones, con la holgura y el espesor que declares.',
            'Reducir desde el encerado: si tenés el encerado de los dientes de la prótesis, el techo de la barra se baja donde pasa por debajo de ellos, para dejarles lugar. «Plano» lo corta recto; «anatómico» sigue la forma del encerado.',
            'Todo lo que se informa se midió sobre la barra terminada, no es lo pedido.',
        ],
        conceptos: [
            { termino: 'Sección', def: 'La forma y las medidas del corte transversal de la barra.' },
            { termino: 'Conector', def: 'El tramo de barra entre dos pilares. Su área mínima la declara el fabricante del material.' },
            { termino: 'Pilar', def: 'El cilindro que asienta sobre cada implante y sostiene la barra.' },
            { termino: 'Alma', def: 'En el perfil Hader, la parte angosta que une la cabeza con la base.' },
            { termino: 'Encerado', def: 'La forma de los dientes de la prótesis, hecha antes. Acá sirve para saber cuánto lugar dejarles.' },
        ],
        errores: [
            'Inventar las medidas de la sección: si no tenés el catálogo de la barra, no la diseñes.',
            'Con «Del catálogo», un alto y un ancho que no coinciden con lo que ocupan los puntos pegados.',
            'Bajar el STL sin leer los avisos.',
            'Cambiar una medida y bajar el STL viejo: al cambiar un campo el diseño anterior se borra.',
        ],
    },
];
