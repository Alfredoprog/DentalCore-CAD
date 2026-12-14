import type { PasoGuia } from './leccionesCad';

/**
 * LA GUÍA DE LA BARRA SOBRE IMPLANTES (`PantallaBarra.tsx`): un paso por cada bloque numerado de la pantalla.
 *
 * Mismas reglas que `leccionesCad.ts`: ningún número sin fuente; la sección, el área del conector y la separación a la
 * encía son del fabricante de la barra, del material o del protocolo, y se explican así, sin valores de ejemplo. Los avisos
 * son del Motor (`barra.py`, `scanbody.py`).
 *
 * Los `videos` son clips grabados con la app (scripts/grabar_trabajos.mjs); créditos en public/tour/CREDITOS.md.
 */

export interface ProgresoBarra {
    archivos: boolean;
    escaneo: boolean;
    implantes: number;
    cotasListas: boolean;
    disenada: boolean;
    aprueba: boolean;
    /** el modelo con análogos armado (paso 4) */
    modeloAnalogos: boolean;
    /** el pilar personalizado armado (paso 5) */
    pilar: boolean;
}

export const pasoBarra = (p: ProgresoBarra) => (!p.escaneo ? 0 : p.disenada ? 3 : p.implantes < 2 ? 1 : 2);

export const LECCIONES_BARRA: PasoGuia<ProgresoBarra>[] = [
    {
        titulo: 'Escaneo',
        icono: 'folder_open',
        objetivo: 'Cargar y abrir el escaneo de la encía con los implantes (o con sus scanbodies).',
        videos: [{ src: 'tour/barra-escaneo.mp4', titulo: 'Cargar el escaneo con los implantes' }],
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
        videos: [{ src: 'tour/barra-implantes.mp4', titulo: 'Marcar los implantes en orden' }, { src: 'tour/barra-scanbody.mp4', titulo: 'Con el STL del scanbody' }],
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
        videos: [{ src: 'tour/barra-cotas.mp4', titulo: 'Perfil, cotas, diseñar y leer los avisos' }],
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
    {
        titulo: 'Modelo con análogos',
        icono: 'view_in_ar',
        objetivo: 'Armar el modelo que se imprime con el alojamiento del análogo en cada implante, y si hace falta la máscara de encía.',
        videos: [{ src: 'tour/barra-analogos.mp4', titulo: 'Análogos y máscara de encía' }],
        queHacer: [
            { texto: 'Marcá los implantes CON el scanbody (paso 2): el modelo toma de ahí la plataforma, el eje y el scanbody que tiene que sacar. Marcados con un clic sin scanbody, no alcanza.' },
            { texto: 'En «4 · Modelo con análogos» completá el análogo con los datos de su fabricante: diámetro, profundidad del alojamiento, holgura por lado y, si se fija con tornillo por abajo, el diámetro del canal. Escribí la fuente.' },
            { texto: 'Completá la base del modelo: altura total, base mínima y la fuente (tu impresora y tu resina).' },
            { texto: 'Opcional: tildá «Máscara de encía» y completá el radio alrededor del implante, cuánto baja por debajo de la plataforma, la holgura y la fuente del material blando.' },
            { texto: 'Tocá «Armar el modelo». El lienzo pasa a mostrar el modelo con los agujeros (y la máscara encima, si la pediste).', hecho: (p) => p.modeloAnalogos },
            { texto: 'Leé lo medido: el diámetro y la profundidad de cada agujero, la pared más fina alrededor y si el canal llega a la base. Si el agujero queda afuera del modelo o la máscara sale en más pedazos que implantes, los avisos lo dicen.' },
            { texto: 'Bajá el modelo y, si la pediste, la máscara: son dos archivos.' },
        ],
        paraQue: [
            'En el laboratorio la prótesis sobre implantes se prueba sobre un modelo. En la boca hay un implante; en el modelo va un análogo: una pieza de metal con la misma conexión, que se calza en un agujero del modelo impreso.',
            'El agujero se arma donde estaba el implante, por su eje, con las medidas que publica el fabricante del análogo. El scanbody se saca del modelo: en el escaneo sobresalía de la encía, y en el modelo su lugar lo ocupa el análogo.',
            'La máscara de encía es la encía alrededor de cada implante impresa aparte, en material blando: se saca para ver cómo asienta el pilar sobre el análogo y se vuelve a poner para ver el perfil de la encía.',
            'La traba antirrotacional del análogo (la forma que impide que gire) todavía no se dibuja: hace falta la forma exacta de cada fabricante.',
        ],
        conceptos: [
            { termino: 'Análogo', def: 'Réplica del implante (su plataforma y su conexión) que va en el modelo en lugar del implante.' },
            { termino: 'Alojamiento', def: 'El agujero del modelo donde entra el análogo.' },
            { termino: 'Canal del tornillo', def: 'El túnel desde el fondo del alojamiento hasta la base, por donde entra el tornillo que fija el análogo.' },
            { termino: 'Máscara de encía', def: 'La encía alrededor del implante como pieza aparte y removible, en material blando.' },
        ],
        errores: [
            'Usar el diámetro del implante en vez del del análogo: son piezas distintas.',
            'Armar el modelo con implantes marcados sin scanbody: no hay eje medido ni scanbody que sacar.',
            'Un radio de máscara tan grande que toma un diente vecino: sale en más de una pieza y el aviso lo dice.',
        ],
    },
    {
        titulo: 'Pilar personalizado',
        icono: 'hardware',
        objetivo: 'Armar el pilar a medida que va sobre la base de titanio del implante, y dejar la arcada lista para diseñar la corona encima.',
        videos: [{ src: 'tour/barra-pilar.mp4', titulo: 'El pilar personalizado' }],
        queHacer: [
            { texto: 'Marcá el implante CON el scanbody (paso 2): el pilar toma de ahí la plataforma, el eje y el scanbody, que hace falta para ver dónde está la encía alrededor.' },
            { texto: 'En «5 · Pilar personalizado» completá la ti-base con los datos de su fabricante: diámetro, alto, el espacio para el cemento y el diámetro del canal del tornillo, con la fuente.' },
            { texto: 'Completá la forma del pilar: el ancho en el margen (mesiodistal y vestibulolingual), cuánto va el margen por debajo de la encía, el hombro (el lugar de la corona en el margen), el alto del muñón, la convergencia y la pared mínima del material, con su fuente.' },
            { texto: 'Tocá «Armar el pilar». El pilar aparece en el lienzo, encima del escaneo.', hecho: (p) => p.pilar },
            { texto: 'Leé lo medido: la altura de la encía alrededor, el ángulo de emergencia (avisa por encima de 30°) y la pared más fina alrededor de la ti-base. Si algo no da, el aviso dice qué cambiar.' },
            { texto: 'Bajá el pilar y la arcada con el pilar. La corona se diseña en «Corona» abriendo esa arcada: el margen se marca sobre el pilar, como en un diente tallado.' },
        ],
        paraQue: [
            'Sobre un implante la corona no va pegada directo: va sobre un pilar. El de fábrica es redondo y de una altura; el personalizado copia lo que haría un diente: sale de la encía con su forma (más ancho de mesial a distal que de vestibular a lingual en un molar) y deja el margen de la corona apenas por debajo de la encía, donde se puede limpiar el cemento.',
            'La base de titanio es la pieza del fabricante que calza en el implante; el pilar de zirconio u otro material se pega encima. Por eso su agujero se arma con las medidas de esa ti-base y un espacio para el cemento.',
            'El programa mide la encía alrededor del scanbody en 72 direcciones, pone el margen a la profundidad que pediste y sube la emergencia recta desde el cuello de la ti-base. El ángulo de esa emergencia importa: por encima de 30° se asoció con más periimplantitis.',
            'La traba antirrotacional de la ti-base todavía no se dibuja; el pilar se orienta al pegarlo.',
        ],
        conceptos: [
            { termino: 'Pilar personalizado', def: 'Pieza a medida entre el implante y la corona, con la forma de salida de la encía de ese paciente.' },
            { termino: 'Ti-base', def: 'Base de titanio del fabricante que calza en la conexión del implante; el pilar se pega encima.' },
            { termino: 'Perfil de emergencia', def: 'La forma con que la restauración sale del implante hasta la encía.' },
            { termino: 'Ángulo de emergencia', def: 'Cuánto se abre esa salida respecto del eje del implante.' },
        ],
        errores: [
            'Pedir un pilar muy ancho con la encía baja: el ángulo de emergencia se dispara y el aviso lo dice. Más angosto o el margen más profundo.',
            'Un muñón corto sobre una ti-base alta: la ti-base sale por arriba, o la pared queda fina. El programa no lo arma o avisa.',
            'Usar las medidas del implante en vez de las de la ti-base: el agujero del pilar es para la ti-base.',
        ],
    },
];
