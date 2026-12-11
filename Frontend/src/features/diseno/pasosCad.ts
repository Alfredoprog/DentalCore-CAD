/**
 * EL FLUJO DEL CAD COMO DATOS.
 *
 * ═══ POR QUÉ PASOS Y NO UN TABLERO DE BOTONES ═══
 *
 * Es la misma razón que ya está escrita en `PasosPlan.tsx` para el implante, y acá vale igual
 * o más: **el orden importa porque las dependencias son duras**. Sin margen no hay recorte,
 * sin recorte no hay ahuecado, sin ahuecado no hay espesor que medir. Un tablero plano invita
 * a apretar «exportar» primero y a descubrir el problema tres pantallas después.
 *
 * Otros CAD lo resuelven al revés —comandos sueltos por módulo, orden libre, y un
 * motivo por cada botón que todavía no se puede apretar—, y el otro extremo es un
 * asistente rígido de decenas de pasos donde para cambiar una cosa hay que rehacer el resto. Acá:
 * pasos como columna vertebral, comandos adentro de cada paso, y se puede volver a uno
 * anterior sin perder los que siguen si no dependen de él.
 *
 * ═══ EL DATO CLAVE: ESTO ESPEJA LO QUE DEVUELVE EL MOTOR ═══
 *
 * `ResultadoPaso` no es una invención de la interfaz. Es la forma que ya tienen los diez
 * módulos de `ml/`: `aprueba`, `avisos`, los números medidos, y `fuente` en cada cota que vino
 * de un tercero. Sostener durante diez módulos la regla de **negarse en vez de inventar**
 * terminó produciendo, sin buscarlo, la estructura de datos de una pantalla honesta.
 *
 * Consecuencia práctica: el texto de un aviso NO se escribe acá. Sale del módulo, en
 * castellano y con la consecuencia clínica, y la pantalla lo muestra. Escribirlo dos veces
 * garantiza que algún día digan cosas distintas — y la que se leería es la copia.
 */

export type PasoCadId =
    | 'caso' | 'margen' | 'corona' | 'oclusion' | 'solido' | 'modelo' | 'enviar';

/** Una cota medida, con de dónde salió. Sin `fuente`, no se muestra como número. */
export interface Cota {
    etiqueta: string;
    valor: string;
    /** De dónde salió. Los datos de terceros —espesor por material, diámetro de fresa,
     *  espaciador— lo tienen OBLIGATORIO en el motor, y acá también. */
    fuente?: string;
    estado?: 'ok' | 'aviso' | 'riesgo';
}

export interface ResultadoPaso {
    aprueba: boolean;
    /** Textual del módulo. Estado + qué hacer, como en los CAD de laboratorio. */
    avisos: string[];
    cotas: Cota[];
    /** `true` cuando lo calculó el programa y falta que una persona lo acepte: un paso de
     *  «Confirmar» después de cada automatismo. */
    esPropuesta?: boolean;
}

export interface DefinicionPaso {
    id: PasoCadId;
    titulo: string;
    /** Qué módulo de `ml/` lo sostiene. Va a la vista: que se pueda rastrear un número hasta
     *  el código que lo produjo es la mitad de la confianza. */
    modulo: string;
    /** Qué tiene que estar listo antes. Con esto, el motivo de un paso bloqueado se arma
     *  solo y no hay que escribir un mensaje por combinación. */
    requiere: PasoCadId[];
    icono: string;
    /** Qué se hace en este paso, en una línea. Va en la caja de ayuda. */
    ayuda: string;
    /** La misma línea cuando se diseña una carilla, si el paso cambia. */
    ayudaCarilla?: string;
}

export const PASOS: DefinicionPaso[] = [
    {
        id: 'caso', titulo: 'Caso', modulo: 'piezas_caso.py', requiere: [], icono: 'folder_open',
        ayuda: 'Qué es cada archivo que llegó. Lo que el nombre no dice y la geometría propone '
            + 'queda marcado como propuesta, para confirmar.',
    },
    {
        id: 'margen', titulo: 'Margen', modulo: 'Geometria/margin.rs (Apex) · linea_margen.py', requiere: ['caso'],
        icono: 'draw',
        ayuda: 'La línea de terminación, dibujada sobre la malla: una curva cerrada que pasa por los anclajes y se '
            + 'apoya en la superficie (Apex). El Motor la valida antes de guardarla. La geodésica de antes queda '
            + 'para comparar.',
    },
    {
        id: 'corona', titulo: 'Corona', modulo: 'colocar_corona.py · adaptar_corona.py',
        requiere: ['margen'], icono: 'dentistry',
        ayuda: 'La pieza de biblioteca colocada y adaptada al margen. La cara oclusal no se '
            + 'toca: la adaptación es cervical.',
    },
    {
        id: 'oclusion', titulo: 'Oclusión', modulo: 'ajustar_contactos.py · contactos.py',
        requiere: ['corona'], icono: 'compare_arrows',
        ayuda: 'La corona llevada a la distancia buscada del antagonista y de cada vecino, sin perder la forma: la '
            + 'cúspide se corre entera en vez de aplanarse, y el vecino se bloquea en sus retenciones antes de '
            + 'adaptar. El borde junto al margen no se toca.',
    },
    {
        // La cáscara se arma sobre la corona YA ajustada: la de «Corona» todavía penetra al antagonista.
        id: 'solido', titulo: 'Sólido', modulo: 'Geometria/crown.rs (Apex) · medir_solido',
        requiere: ['oclusion'], icono: 'deployed_code',
        ayuda: 'La cáscara de la corona: intradós con espacio de cemento, cierre en el margen y compensación de '
            + 'fresa (Apex). El Motor mide el cemento REAL contra el muñón: el declarado no alcanza.',
        ayudaCarilla: 'La cáscara de la carilla: copia el Pre-Op registrado, recortado en el margen de la ventana, con '
            + 'espacio de cemento y compensación de fresa. El Motor mide el cemento REAL contra el tallado y el espesor '
            + 'contra el mínimo del material.',
    },
    {
        id: 'modelo', titulo: 'Modelo', modulo: 'modelo_imprimible.py',
        requiere: ['solido'], icono: 'view_in_ar',
        ayuda: 'La arcada cerrada contra una base plana, maciza o hueca con un drenaje por bolsa: lo que se imprime. '
            + 'Con el modelo armado, el troquel: clics alrededor del pilar, holgura con fuente y, si queda base debajo, pines.',
    },
    {
        id: 'enviar', titulo: 'Enviar', modulo: 'exportar_caso.py',
        requiere: ['modelo'], icono: 'outbox',
        ayuda: 'El portón. Sale la corona que midió y aprobó «Sólido», o el puente que aprobó su medida (no otro), con las '
            + 'arcadas como llegaron, el modelo y el troquel si aprobaron, el manifiesto y el pedido en texto. Si algo no '
            + 'aprueba, no sale el STL: un archivo con un aviso al costado se fabrica igual.',
    },
];

/**
 * Por qué un paso todavía no se puede abrir, en el formato de los CAD de laboratorio: **estado + qué hacer**.
 *
 * Nunca «no disponible»: siempre qué falta.
 */
export function motivoBloqueo(
    paso: DefinicionPaso,
    listos: ReadonlySet<PasoCadId>,
): string | null {
    const faltan = paso.requiere.filter((r) => !listos.has(r));
    if (faltan.length === 0) return null;
    const nombres = faltan.map((f) => PASOS.find((p) => p.id === f)!.titulo.toLowerCase());
    const lista = nombres.length === 1 ? nombres[0]
        : `${nombres.slice(0, -1).join(', ')} y ${nombres[nombres.length - 1]}`;
    return `Falta confirmar ${lista}. Este paso trabaja sobre lo que sale de ahí.`;
}
