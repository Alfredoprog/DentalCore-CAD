import React, { useEffect, useState } from 'react';
import { actualizar, versionNueva } from '../../motor';

/**
 * «Hay una versión nueva»: sólo en la app instalada. La ventana busca al abrir si se publicó una más nueva
 * (`Desktop/src-tauri/src/main.rs`, `buscar_version_nueva`); esto le pregunta dos veces —la búsqueda tarda lo que tarde
 * la red— y, si la hay, la ofrece. No se instala sola y pide confirmar: la app se cierra y se reabre, y un diseño a
 * medio hacer no se pierde sin que la persona lo decida.
 */
export const VersionNueva: React.FC = () => {
    const [nueva, setNueva] = useState<{ version: string; notas: string | null } | null>(null);
    const [paso, setPaso] = useState<'aviso' | 'confirmar' | 'instalando'>('aviso');
    const [error, setError] = useState('');
    const [cerrado, setCerrado] = useState(false);

    useEffect(() => {
        const mirar = () => versionNueva().then((v) => v?.nueva && setNueva(v.nueva));
        const t = [setTimeout(mirar, 8_000), setTimeout(mirar, 60_000)];
        return () => t.forEach(clearTimeout);
    }, []);
    if (!nueva || cerrado) return null;

    const instalar = async () => {
        setPaso('instalando');
        setError(await actualizar()); // si vuelve, falló: con éxito la app ya se reabrió
        setPaso('aviso');
    };

    return (
        <aside id="version-nueva" aria-label="Versión nueva"
               className="entra fixed top-[62px] right-5 z-[46] w-[290px] rounded-2xl p-3 bg-surface ring-1 ring-line shadow-2xl text-body">
            <div className="flex items-start gap-2">
                <span className="grid place-items-center w-8 h-8 rounded-xl bg-emerald-50 text-emerald-600 shrink-0">
                    <span className="material-symbols-outlined text-[19px]">system_update_alt</span>
                </span>
                <div className="min-w-0 flex-1">
                    <p className="text-[13px] font-bold">Versión {nueva.version} disponible</p>
                    {nueva.notas && <p className="mt-0.5 text-[11.5px] text-muted line-clamp-3" title={nueva.notas}>{nueva.notas}</p>}
                </div>
                {paso === 'aviso' && (
                    <button onClick={() => setCerrado(true)} title="Ahora no (se vuelve a ofrecer al abrir la app)"
                            className="grid place-items-center w-6 h-6 -mt-0.5 rounded-full text-muted hover:text-body hover:bg-surface-muted">
                        <span className="material-symbols-outlined text-[16px]">close</span>
                    </button>
                )}
            </div>
            {paso === 'confirmar' && (
                <p className="mt-2 text-[11.5px] text-aviso">La app se cierra y se vuelve a abrir. Guardá o enviá lo que estés diseñando antes.</p>
            )}
            {error && <p className="mt-2 text-[11.5px] text-red-600">{error}</p>}
            <div className="mt-2.5 flex justify-end gap-1.5">
                {paso === 'confirmar' && (
                    <button onClick={() => setPaso('aviso')} className="px-3 h-[28px] rounded-full text-[12px] font-bold text-muted hover:text-body">Cancelar</button>
                )}
                <button id="version-nueva-instalar" disabled={paso === 'instalando'}
                        onClick={() => (paso === 'aviso' ? setPaso('confirmar') : instalar())}
                        className="btn-primario px-3.5 h-[28px] rounded-full text-[12px] font-bold disabled:opacity-60">
                    {paso === 'instalando' ? 'Bajando e instalando…' : paso === 'confirmar' ? 'Sí, actualizar' : 'Actualizar'}
                </button>
            </div>
        </aside>
    );
};
