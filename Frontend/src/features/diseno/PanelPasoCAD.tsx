import React from 'react';
import type { Cota, DefinicionPaso, ResultadoPaso } from './pasosCad';

/**
 * EL PANEL DEL PASO: lo que el motor midió, y lo que falta.
 *
 * ═══ TRES REGLAS, Y LAS TRES SALEN DEL MOTOR ═══
 *
 * 1. **Un número sin procedencia no se muestra como número.** El espesor mínimo por material,
 *    el espaciador de cemento y el diámetro de fresa son datos de terceros y en `ml/` tienen
 *    `fuente` OBLIGATORIA: los módulos se niegan a trabajar sin ella. En pantalla pasa lo
 *    mismo — sin fuente, el campo aparece como algo que hay que completar, no como un dato.
 *
 * 2. **El aviso lo escribe el módulo, no la pantalla.** Sale en castellano y con la
 *    consecuencia clínica, no con el síntoma técnico: «le faltan 600 µm de pared, lo que hay
 *    que corregir es el muñón, no la corona». Copiarlo acá garantiza que algún día digan
 *    cosas distintas, y la que se leería sería la copia.
 *
 * 3. **Lo que dedujo el programa no avanza solo.** Cuando el resultado viene marcado como
 *    propuesta, el botón dice «Confirmar» y no «Siguiente»: una persona acepta cada
 *    automatismo, que es lo que ya hace `piezas_caso` cuando reconoce una mordida por
 *    geometría en vez de por nombre.
 */

const COLOR: Record<NonNullable<Cota['estado']>, string> = {
    ok: 'text-ok',
    aviso: 'text-aviso',
    riesgo: 'text-riesgo',
};

const FilaCota: React.FC<{ c: Cota }> = ({ c }) => (
    <div className="flex items-baseline gap-2 py-[5px]">
        <span className="text-[12px] text-muted flex-1 min-w-0 truncate">{c.etiqueta}</span>
        {c.fuente ? (
            <span
                title={`De dónde sale: ${c.fuente}`}
                className={`text-[13px] font-bold tabular-nums ${c.estado ? COLOR[c.estado] : 'text-body'}`}
            >
                {c.valor}
            </span>
        ) : (
            // SIN FUENTE NO HAY NÚMERO. Es la misma negativa que el motor: un valor con pinta
            // clínica y sin respaldo es más peligroso que un campo vacío, porque el campo
            // vacío se ve.
            <span
                title={'Este valor depende del material, de la impresora o del laboratorio, '
                    + 'y todavía nadie declaró de dónde sale.'}
                className="flex items-center gap-1 text-[12px] font-bold text-aviso"
            >
                <span className="material-symbols-outlined text-[15px]">edit_note</span>
                falta declarar
            </span>
        )}
    </div>
);

/** Uno de los cuatro números del portón (presupuesto, pared mínima, fresable, estanca). `ok` null = todavía sin medir. */
export interface IndicadorPorton { t: string; v: string; d: string; ok: boolean | null }

const ICONO_PORTON = (ok: boolean | null) => (ok === null ? 'hourglass_empty' : ok ? 'check_circle' : 'error');
const COLOR_PORTON = (ok: boolean | null) => (ok === null ? 'text-faint' : ok ? 'text-ok' : 'text-riesgo');

interface Props {
    paso: DefinicionPaso;
    /** RGB del tono del paso, para el chip del ícono. */
    tono?: string;
    resultado: ResultadoPaso | null;
    bloqueo: string | null;
    confirmado: boolean;
    onConfirmar: () => void;
    /** EL PORTÓN: los cuatro números que deciden si se fabrica. Antes eran una fila de tarjetas debajo de todo; ahora van
     *  acá, y con el panel plegado quedan como cuatro puntos con su valor — siempre a la vista, en todos los pasos. */
    porton: IndicadorPorton[];
    /** Plegado: queda una pastilla con el paso, el portón y «Confirmar», y el modelo se ve entero. */
    plegado: boolean;
    onPlegar: (v: boolean) => void;
}

const PortonGrilla: React.FC<{ porton: IndicadorPorton[] }> = ({ porton }) => (
    <div data-tour="porton" className="isla !rounded-2xl p-1.5 grid grid-cols-2 gap-1 shrink-0" aria-label="Portón">
        {porton.map((m) => (
            <div key={m.t} title={m.d} className="flex items-center gap-2 px-2 py-1.5 rounded-xl bg-surface-muted/60">
                <span className={`material-symbols-outlined text-[17px] ${COLOR_PORTON(m.ok)}`}>{ICONO_PORTON(m.ok)}</span>
                <span className="min-w-0">
                    <span className="block text-[9.5px] font-bold uppercase tracking-[0.08em] text-faint truncate">{m.t}</span>
                    <span className={`block text-[13px] font-extrabold tabular-nums leading-tight truncate ${m.ok === null ? 'text-faint' : 'text-body'}`}>{m.v}</span>
                </span>
            </div>
        ))}
    </div>
);

const BotonConfirmar: React.FC<{ resultado: ResultadoPaso | null; confirmado: boolean; onConfirmar: () => void; chico?: boolean }> = ({
    resultado, confirmado, onConfirmar, chico,
}) => (
    <button
        id={chico ? 'confirmar-paso-plegado' : undefined}
        onClick={onConfirmar}
        disabled={!resultado?.aprueba || confirmado}
        className={`${chico ? 'h-[32px] px-3 rounded-xl text-[12px]' : 'h-[46px] rounded-2xl text-[14px]'} font-bold shrink-0 whitespace-nowrap transition-colors ${
            confirmado
                ? 'bg-emerald-50 text-ok ring-1 ring-emerald-200 cursor-default'
                : resultado?.aprueba
                    ? 'btn-primario'
                    : 'bg-white/60 text-faint ring-1 ring-line cursor-not-allowed'
        }`}
    >
        {confirmado ? 'Confirmado'
            : resultado?.esPropuesta ? (chico ? 'Confirmar' : 'Confirmar propuesta')
                : (chico ? 'Confirmar' : 'Confirmar paso')}
    </button>
);

export const PanelPasoCAD: React.FC<Props> = ({
    paso, tono, resultado, bloqueo, confirmado, onConfirmar, porton, plegado, onPlegar,
}) => plegado ? (
    // PLEGADO: arriba a la derecha, flotando sobre el lienzo (fuera del flujo: así la zona libre llega hasta el borde y la
    // cámara recentra), del tamaño de lo que dice. Los avisos no se pierden: el triángulo con su número
    // abre el panel.
    <aside data-tour="panel" className="entra absolute top-0 right-4 z-10 isla !rounded-[16px] flex items-center gap-2 p-1.5 pl-2"
           style={{ ['--tono' as string]: tono ?? '13 61 158' }}>
        <span className="chip-tono grid place-items-center w-8 h-8 rounded-xl">
            <span className="material-symbols-outlined text-[18px]">{paso.icono}</span>
        </span>
        <span className="text-[13px] font-extrabold tracking-tight">{paso.titulo}</span>
        {confirmado && <span className="material-symbols-outlined text-[16px] text-ok">check_circle</span>}
        <span data-tour="porton" className="flex items-center gap-1 px-1.5" aria-label="Portón">
            {porton.map((m) => (
                <span key={m.t} title={`${m.t}: ${m.v} — ${m.d}`} className={`material-symbols-outlined text-[16px] ${COLOR_PORTON(m.ok)}`}>
                    {ICONO_PORTON(m.ok)}
                </span>
            ))}
        </span>
        {!!resultado?.avisos.length && (
            <button onClick={() => onPlegar(false)} title="Hay avisos del paso: abrir el panel"
                    className="flex items-center gap-0.5 px-1.5 h-[26px] rounded-lg bg-amber-50 text-aviso text-[11px] font-bold">
                <span className="material-symbols-outlined text-[15px]">warning</span>{resultado.avisos.length}
            </button>
        )}
        {!bloqueo && <BotonConfirmar resultado={resultado} confirmado={confirmado} onConfirmar={onConfirmar} chico />}
        <button id="panel-paso-abrir" onClick={() => onPlegar(false)} title="Abrir el panel del paso"
                className="grid place-items-center w-8 h-8 rounded-xl text-muted hover:text-body hover:bg-surface-muted">
            <span className="material-symbols-outlined text-[19px]">right_panel_open</span>
        </button>
    </aside>
) : (
    <aside data-tour="panel" className="entra w-[310px] shrink-0 flex flex-col gap-3 min-h-0 pointer-events-none [&_*]:pointer-events-auto [&_.hueco]:pointer-events-none" style={{ animationDelay: '200ms' }}>
        <div key={paso.id} className="entra isla relative overflow-hidden p-4 shrink-0" style={{ ['--tono' as string]: tono ?? '13 61 158' }}>
            <div className="pointer-events-none absolute -top-10 -right-10 w-32 h-32 rounded-full blur-2xl" style={{ background: `rgb(${tono ?? '13 61 158'} / 0.16)` }} />
            <div className="relative flex items-center gap-3">
                <span className="chip-tono grid place-items-center w-10 h-10 rounded-2xl">
                    <span className="material-symbols-outlined text-[22px]">{paso.icono}</span>
                </span>
                <span className="text-[17px] font-extrabold tracking-tight flex-1">{paso.titulo}</span>
                {confirmado && (
                    <span className="material-symbols-outlined text-[18px] text-ok">
                        check_circle
                    </span>
                )}
                <button id="panel-paso-plegar" onClick={() => onPlegar(true)} title="Plegar el panel para ver el modelo entero"
                        className="grid place-items-center w-8 h-8 -mr-1 rounded-xl text-muted hover:text-body hover:bg-surface-muted">
                    <span className="material-symbols-outlined text-[19px]">right_panel_close</span>
                </button>
            </div>
            <p className="relative mt-3 text-[12px] leading-[1.5] text-muted">{paso.ayuda}</p>
            {/* Que se pueda rastrear un número hasta el código que lo produjo es la mitad de
                la confianza. Ningún CAD comercial lo muestra. */}
            <p className="relative mt-3 inline-flex px-2 py-0.5 rounded-md bg-surface-muted text-[10.5px] text-faint font-mono">{paso.modulo}</p>
        </div>

        {bloqueo ? (
            // EL BLOQUEO: estado + qué hacer. Nunca «no disponible».
            <div className="isla p-4 flex items-start gap-3">
                <span className="material-symbols-outlined text-[18px] text-muted shrink-0">
                    lock
                </span>
                <p className="text-[12px] leading-[1.5] text-muted">{bloqueo}</p>
            </div>
        ) : null}
        {bloqueo && (<><div className="hueco flex-1" /><PortonGrilla porton={porton} /></>)}
        {bloqueo ? null : (
            <div className="hueco flex-1 min-h-0 flex flex-col gap-3">
                {resultado && resultado.cotas.length > 0 && (
                    // se achica con su propio scroll: con muchas cotas y avisos empujaba «Confirmar» fuera de una
                    // ventana de 768 px de alto (Oclusión de un pilar de puente, 11/12)
                    <div className="isla px-4 py-3 min-h-[120px] shrink overflow-y-auto">
                        <div className="text-[10px] font-bold uppercase tracking-[0.1em] text-faint pb-1.5">
                            Medido
                        </div>
                        {resultado.cotas.map((c) => <FilaCota key={c.etiqueta} c={c} />)}
                    </div>
                )}

                {resultado && resultado.avisos.length > 0 && (
                    <div className="min-h-[96px] overflow-y-auto rounded-[20px] border border-amber-200 bg-gradient-to-br from-amber-50 to-orange-50/60 p-4 flex flex-col gap-2.5 shadow-[0_8px_24px_-12px_rgb(146_64_14/0.35)]">
                        {resultado.avisos.map((a, k) => (
                            <div key={k} className="flex items-start gap-2">
                                <span className="material-symbols-outlined text-[17px] text-aviso shrink-0">
                                    warning
                                </span>
                                {/* Textual del módulo. No se reescribe acá. */}
                                <p className="text-[12px] leading-[1.5] text-body">{a}</p>
                            </div>
                        ))}
                    </div>
                )}

                <div className="hueco flex-1" />

                {resultado?.esPropuesta && !confirmado && (
                    <p className="text-[11px] leading-[1.45] text-muted px-1">
                        Esto lo dedujo el programa. Revisalo antes de confirmar: lo que se
                        confirma acá es lo que se fabrica.
                    </p>
                )}

                <PortonGrilla porton={porton} />

                <BotonConfirmar resultado={resultado} confirmado={confirmado} onConfirmar={onConfirmar} />
            </div>
        )}
    </aside>
);
