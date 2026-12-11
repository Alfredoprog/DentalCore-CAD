import React, { useState } from 'react';

/**
 * «Reportar / sugerir»: el canal del odontólogo y del técnico, sin cuenta de GitHub ni saber programar.
 *
 * Arma el reporte con lo que dice la persona más el contexto técnico mínimo (paso, versión, sistema, estado del
 * Motor) y lo entrega por el canal que haya. **Nunca adjunta el nombre del archivo ni la malla**: el nombre del caso
 * suele ser el del paciente.
 *
 * Tres salidas: el repositorio (abre el issue con la plantilla ya llena; pide cuenta de GitHub), el correo del equipo
 * (no pide nada) y copiar el reporte para pegarlo donde haga falta.
 */
const REPO_PUBLICO: string | null = 'Alfredoditullio/DentalCore-CAD';
const CORREO_EQUIPO: string | null = 'hola@dentalcore.app';
export const VERSION_CAD = '0.9.0-beta';

type Tipo = 'error' | 'funcionalidad' | 'sugerencia';
const TIPOS: { id: Tipo; titulo: string; icono: string; ayuda: string; plantilla: string }[] = [
    { id: 'error', titulo: 'Algo falla', icono: 'bug_report', ayuda: 'Qué hiciste, qué esperabas y qué pasó.', plantilla: 'error.yml' },
    { id: 'funcionalidad', titulo: 'Me falta algo', icono: 'add_circle', ayuda: 'Contá la situación clínica o de laboratorio antes que la solución.', plantilla: 'funcionalidad.yml' },
    { id: 'sugerencia', titulo: 'Una idea', icono: 'lightbulb', ayuda: 'Cualquier cosa que haría el CAD más fácil o más seguro.', plantilla: 'funcionalidad.yml' },
];
const ROLES = ['Odontólogo/a', 'Técnico/a dental', 'Desarrollador/a', 'Otro'];

export const ReportarCAD: React.FC<{ paso: string; motor: string; onCerrar: () => void }> = ({ paso, motor, onCerrar }) => {
    const [tipo, setTipo] = useState<Tipo>('error');
    const [rol, setRol] = useState(ROLES[0]);
    const [texto, setTexto] = useState('');
    const [copiado, setCopiado] = useState(false);
    const t = TIPOS.find((x) => x.id === tipo)!;

    const contexto = `Paso: ${paso} · Versión: ${VERSION_CAD} · Sistema: ${navigator.platform} · Motor: ${motor}`;
    const titulo = `[${t.titulo}] ${texto.trim().split('\n')[0].slice(0, 70)}`;
    const cuerpo = `${texto.trim()}\n\n— ${rol}\n${contexto}`;
    const listo = texto.trim().length >= 10;

    const copiar = async () => {
        await navigator.clipboard.writeText(`${titulo}\n\n${cuerpo}`);
        setCopiado(true);
    };
    const urlGithub = REPO_PUBLICO && `https://github.com/${REPO_PUBLICO}/issues/new?${new URLSearchParams({
        template: t.plantilla, title: titulo, rol, ...(tipo === 'error' ? { pasos: texto.trim(), version: contexto } : { problema: texto.trim() }),
    })}`;
    const urlCorreo = CORREO_EQUIPO && `mailto:${CORREO_EQUIPO}?${new URLSearchParams({ subject: titulo, body: cuerpo }).toString().replace(/\+/g, '%20')}`;

    return (
        <div className="fixed inset-0 z-[60] grid place-items-center bg-[rgb(8_20_52/0.45)]" onClick={onCerrar}>
            <div className="entra w-[520px] max-w-[92vw] rounded-[22px] bg-surface p-5 shadow-[var(--sombra-flota)]" onClick={(e) => e.stopPropagation()}
                 role="dialog" aria-label="Reportar o sugerir">
                <div className="flex items-center gap-2">
                    <span className="material-symbols-outlined text-acento">forum</span>
                    <h3 className="text-[17px] font-extrabold tracking-tight text-body">Reportar o sugerir</h3>
                    <div className="flex-1" />
                    <button onClick={onCerrar} title="Cerrar" className="grid place-items-center w-7 h-7 rounded-lg text-muted hover:bg-surface-muted">
                        <span className="material-symbols-outlined text-[18px]">close</span>
                    </button>
                </div>
                <p className="mt-1 text-[12.5px] text-muted">El CAD es de código abierto y lo mejora la comunidad. No hace falta saber programar.</p>

                <div className="mt-4 grid grid-cols-3 gap-2" role="group" aria-label="Tipo">
                    {TIPOS.map((x) => (
                        <button key={x.id} onClick={() => setTipo(x.id)} aria-pressed={tipo === x.id}
                                className={`flex flex-col items-center gap-1 py-2.5 rounded-xl text-[12.5px] font-bold ring-1 ${
                                    tipo === x.id ? 'bg-sky-50 text-acento ring-acento' : 'text-muted ring-line hover:bg-surface-muted'}`}>
                            <span className="material-symbols-outlined text-[20px]">{x.icono}</span>{x.titulo}
                        </button>
                    ))}
                </div>

                <label className="mt-4 block text-[12px] font-bold text-muted">Sos…</label>
                <select value={rol} onChange={(e) => setRol(e.target.value)} className="mt-1 w-full h-9 px-2 rounded-lg bg-surface-muted text-[13px] text-body">
                    {ROLES.map((r) => <option key={r}>{r}</option>)}
                </select>

                <label className="mt-3 block text-[12px] font-bold text-muted">{t.ayuda}</label>
                <textarea value={texto} onChange={(e) => { setTexto(e.target.value); setCopiado(false); }} rows={5} autoFocus
                          className="mt-1 w-full p-2.5 rounded-lg bg-surface-muted text-[13px] text-body resize-none" />

                <p className="mt-2 text-[11.5px] text-muted">
                    Se agrega solo: {contexto}. <b>No se envían el escaneo ni el nombre del caso.</b> No escribas datos del paciente.
                </p>

                <div className="mt-4 flex items-center gap-2">
                    <div className="flex-1" />
                    <button onClick={copiar} disabled={!listo}
                            className="h-9 px-3 rounded-xl text-[13px] font-bold ring-1 ring-line text-body hover:bg-surface-muted disabled:opacity-40">
                        {copiado ? 'Copiado' : 'Copiar el reporte'}
                    </button>
                    {urlCorreo && (
                        <a href={listo ? urlCorreo : undefined} aria-disabled={!listo}
                           className={`h-9 px-3 grid place-items-center rounded-xl text-[13px] font-bold ring-1 ring-line text-body ${listo ? 'hover:bg-surface-muted' : 'opacity-40'}`}>
                            Enviar por correo
                        </a>
                    )}
                    {urlGithub && (
                        <a href={listo ? urlGithub : undefined} target="_blank" rel="noreferrer" aria-disabled={!listo}
                           className={`h-9 px-4 grid place-items-center rounded-xl text-[13px] font-bold bg-acento text-white ${listo ? '' : 'opacity-40'}`}>
                            Abrir en GitHub
                        </a>
                    )}
                </div>
            </div>
        </div>
    );
};
