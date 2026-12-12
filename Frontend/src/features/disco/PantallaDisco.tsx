/**
 * EL DISCO (`?pantalla=disco`): los casos que salieron por «Enviar», acomodados en el disco de fresado.
 *
 * Cada corona ya sale con su marco de fresado (el eje de inserción). Acá se eligen los casos, se declara el disco
 * (diámetro y alto, del disco que se va a usar) y la separación entre piezas (la fresa más el conector de sostén), con
 * su fuente: sin valores por defecto. El Motor (`anidar`) las ubica y devuelve lo MEDIDO después de ubicar; la pantalla
 * lo muestra tal cual, y las que no entran, con su motivo.
 */
import { useState } from 'react';
import { VolverAlDiseno } from '../navegacion/pantallas';
import { archivoDelMotor, pedir, type DiscoAnidado } from '../../motor';
import { LienzoCAD } from '../diseno/LienzoCAD';
import { BotonGuia, GuiaTrabajo, useGuiaAbierta } from '../tour/GuiaTrabajo';
import { LECCIONES_DISCO, pasoDisco, type ProgresoDisco } from '../tour/leccionesDisco';

const mm = (x: number | null | undefined, d = 2) => (x == null ? '—' : `${x.toFixed(d).replace('.', ',')} mm`);
const num = (t: string) => Number(t.replace(',', '.'));

export function PantallaDisco() {
    const [enviados] = useState<string[]>(() => {
        try {
            const x: unknown = JSON.parse(localStorage.getItem('cad.enviados') ?? '[]');
            return Array.isArray(x) ? x.filter((d): d is string => typeof d === 'string') : [];
        } catch { return []; }
    });
    const [elegidos, setElegidos] = useState<string[]>([]);
    const [otra, setOtra] = useState('');
    const [disco, setDisco] = useState({ diametro: '', alto: '', separacion: '', fuente: '' });
    const [conConectores, setConConectores] = useState(false);
    const [con, setCon] = useState({ cantidad: '', diametro: '', largo: '', fuente: '' });
    const [ocupado, setOcupado] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [r, setR] = useState<DiscoAnidado | null>(null);

    const listo = elegidos.length > 0 && [disco.diametro, disco.alto, disco.separacion].every((t) => t.trim() !== '' && Number.isFinite(num(t)))
        && disco.fuente.trim() !== ''
        && (!conConectores || ([con.cantidad, con.diametro, con.largo].every((t) => t.trim() !== '' && Number.isFinite(num(t))) && con.fuente.trim() !== ''));
    const anidar = async () => {
        setOcupado(true); setError(null); setR(null);
        const x = await pedir<DiscoAnidado>('anidar', {
            carpetas: elegidos, separacion_mm: num(disco.separacion),
            disco: { diametro_mm: num(disco.diametro), alto_mm: num(disco.alto), fuente: disco.fuente },
            ...(conConectores ? { conectores: { cantidad: num(con.cantidad), diametro_mm: num(con.diametro), largo_mm: num(con.largo), fuente: con.fuente } } : {}),
        });
        setOcupado(false);
        if (x.ok) setR(x.resultado); else setError(x.error);
    };
    const alternar = (d: string) => { setElegidos((e) => (e.includes(d) ? e.filter((y) => y !== d) : [...e, d])); setR(null); };
    const casos = [...new Set([...enviados, ...elegidos])];
    const [guia, setGuia] = useGuiaAbierta('disco');
    const progresoGuia: ProgresoDisco = {
        casos: elegidos.length, disco: [disco.diametro, disco.alto, disco.separacion].every((t) => t.trim() !== '' && Number.isFinite(num(t))),
        fuente: disco.fuente.trim() !== '', acomodado: !!r, aprueba: !!r?.aprueba,
    };

    return (
        <div className="h-screen flex bg-app text-ink text-[13px]">
            <div className="w-[360px] shrink-0 p-4 space-y-3 overflow-auto border-r border-line">
                <VolverAlDiseno actual="disco" />
                <div className="flex items-center gap-2">
                    <div className="flex-1 font-extrabold text-[16px]">Disco de fresado</div>
                    <BotonGuia abierta={guia} onClick={() => setGuia(!guia)} />
                </div>

                <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                    <div className="font-bold">1 · Casos</div>
                    {casos.length === 0 && <div className="text-muted">Todavía no salió ningún caso por «Enviar». También se puede pegar la carpeta de uno.</div>}
                    {casos.map((d) => (
                        <label key={d} className="flex gap-2 items-center cursor-pointer" title={d}>
                            <input type="checkbox" checked={elegidos.includes(d)} onChange={() => alternar(d)} />
                            <span className="truncate">{d.split('/').pop()}</span>
                        </label>
                    ))}
                    <div className="flex gap-1.5">
                        <input id="disco-carpeta" value={otra} placeholder="Carpeta de otro caso" onChange={(e) => setOtra(e.target.value)}
                               className="flex-1 min-w-0 h-7 rounded-md bg-app border border-line px-1.5" />
                        <button disabled={!otra.trim()} onClick={() => { alternar(otra.trim()); setOtra(''); }}
                                className="h-7 px-2 rounded-md border border-line disabled:opacity-40">Sumar</button>
                    </div>
                </div>

                <div className="p-3 rounded-xl bg-surface border border-line space-y-1.5">
                    <div className="font-bold">2 · Disco</div>
                    <div className="text-muted">Sin valores por defecto: el disco que se va a usar y la fresa más el conector.</div>
                    {([['diametro', 'Diámetro del disco'], ['alto', 'Alto del disco'], ['separacion', 'Separación entre piezas']] as const).map(([k, et]) => (
                        <div key={k} className="flex gap-1.5 items-center">
                            <span className="text-muted flex-1">{et}</span>
                            <input id={`disco-${k}`} value={disco[k]} placeholder="mm" onChange={(e) => { setDisco((d) => ({ ...d, [k]: e.target.value })); setR(null); }}
                                   className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                            <span className="text-muted w-7">mm</span>
                        </div>
                    ))}
                    <input id="disco-fuente" value={disco.fuente} placeholder="Fuente (disco del fabricante, fresa, protocolo del lab…)"
                           onChange={(e) => { setDisco((d) => ({ ...d, fuente: e.target.value })); setR(null); }}
                           className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                    <label className="flex gap-2 items-center cursor-pointer pt-1">
                        <input id="disco-conectores" type="checkbox" checked={conConectores} onChange={(e) => { setConConectores(e.target.checked); setR(null); }} />
                        <span>Conectores de sostén</span>
                    </label>
                    {conConectores && (
                        <div className="space-y-1">
                            <div className="text-muted">Salen a la altura del mayor contorno, lejos del margen y de la cara oclusal; el primero perpendicular al eje largo.</div>
                            {([['cantidad', 'Por pieza', ''], ['diametro', 'Diámetro', 'mm'], ['largo', 'Largo afuera de la pieza', 'mm']] as const).map(([k, et, u]) => (
                                <div key={k} className="flex gap-1.5 items-center">
                                    <span className="text-muted flex-1">{et}</span>
                                    <input id={`disco-con-${k}`} value={con[k]} placeholder={u || 'n'} onChange={(e) => { setCon((c) => ({ ...c, [k]: e.target.value })); setR(null); }}
                                           className="w-20 h-7 rounded-md bg-app border border-line px-1.5 tabular-nums" />
                                    <span className="text-muted w-7">{u}</span>
                                </div>
                            ))}
                            <input id="disco-con-fuente" value={con.fuente} placeholder="Fuente (fresadora y material del lab)"
                                   onChange={(e) => { setCon((c) => ({ ...c, fuente: e.target.value })); setR(null); }}
                                   className="w-full h-7 rounded-md bg-app border border-line px-1.5" />
                        </div>
                    )}
                    <button id="disco-anidar" disabled={ocupado || !listo} onClick={() => void anidar()}
                            className="w-full h-8 rounded-md bg-acento text-white font-bold disabled:opacity-50">{ocupado ? 'Acomodando…' : 'Acomodar en el disco'}</button>
                </div>

                {error && <div className="p-2 rounded-md border border-amber-500">{error}</div>}
                {r && (
                    <div id="disco-avisos" className={`p-2 rounded-md border ${r.aprueba ? 'border-green-600' : 'border-amber-500'}`}>
                        <div className="font-semibold">{r.aprueba ? `Entran las ${r.puestas.length}` : `Entran ${r.puestas.length} de ${r.puestas.length + r.no_entran.length}`}</div>
                        {r.avisos.map((a) => <div key={a} className="text-[12px] mt-1">· {a}</div>)}
                    </div>
                )}
                {r && r.puestas.length > 0 && (
                    <div id="disco-medidas" className="p-3 rounded-xl bg-surface border border-line space-y-1 tabular-nums">
                        <div className="font-bold">Medido después de acomodar</div>
                        <div>Separación entre piezas, la menor: {mm(r.medido.separacion_min_mm)} (pedida {mm(r.separacion_mm)})</div>
                        <div>Al borde del disco, lo menor: {mm(r.medido.al_borde_min_mm)}</div>
                        {r.conectores && (
                            <div id="disco-conectores-medidas">
                                Conectores: {r.conectores.piezas.reduce((n, x) => n + x.conectores.length, 0)} de Ø{mm(r.conectores.cotas.diametro_mm)};
                                libre hasta otra pieza, lo menor: {mm(r.conectores.medido.libre_min_mm)}; al borde: {mm(r.conectores.medido.al_borde_min_mm)} ({r.conectores.cotas.fuente})
                            </div>
                        )}
                        {r.puestas.map((q) => (
                            <div key={q.nombre} className="text-[12px] text-muted truncate" title={q.nombre}>
                                {q.nombre} · {mm(q.alto_mm)} de alto · girada {q.giro_grados.toFixed(0)}°
                            </div>
                        ))}
                        <div className="text-muted text-[11px]">Disco: {r.disco.fuente}. Motor/anidado.py, a paso {mm(r.medido.paso_mm)} y {r.medido.giros} giros.</div>
                        <div className="flex gap-3">
                            {r.stl && <a id="disco-stl" href={archivoDelMotor(r.stl)} download className="text-acento font-bold">Descargar STL</a>}
                            <a id="disco-json" href={archivoDelMotor(r.json)} download className="text-acento font-bold">Ubicaciones (JSON)</a>
                        </div>
                    </div>
                )}
            </div>
            {guia && <GuiaTrabajo titulo="Disco" lecciones={LECCIONES_DISCO} progreso={progresoGuia} sugerido={pasoDisco(progresoGuia)}
                                  onCerrar={() => setGuia(false)} />}
            <div className="flex-1 relative">
                {r?.archivo
                    ? <LienzoCAD url={archivoDelMotor(r.archivo)} onClic={null} />
                    : <div className="h-full grid place-items-center text-muted">Elegí los casos y el disco.</div>}
            </div>
        </div>
    );
}
