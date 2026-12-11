/**
 * EL MARGEN CON EL CÓDIGO DE APEX (fase 1 de `docs/general-apex.md`), antes de llevarlo al paso «Margen» del diseño.
 *
 * Se abre con `?pantalla=margen`. Trabaja sobre la preparación, en el marco de la pieza (Z = eje de inserción):
 *   · clic sobre la malla → nodo (con el imán prendido, se engancha a la cresta cervical);
 *   · arrastrar un nodo → lo mueve; Shift + clic sobre un nodo → lo borra;
 *   · «Proponer» → los 16 nodos de la detección automática, para corregir (en el banco erra ~0,7 mm: es un borrador).
 * En los casos del banco dibuja el margen verdadero y mide el error de la curva en vivo, con la misma medida que
 * `Motor/medir_banco.py` (distancia simétrica entre las dos curvas, densificadas).
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { geometria } from '../../geometria/geometria';
import type { ControladorMargen } from '../../geometria/pkg/dentalcore_cad_geometria.js';

const CASOS = ['011_16', '012_21', '013_14'];
const ACEPTACION = { media_um: 50, max_um: 200 };   // la de `Motor/medir_banco.py` (ACEPTACION['margen'])

type P3 = [number, number, number];
const ternas = (a: ArrayLike<number>): P3[] => Array.from({ length: a.length / 3 }, (_, i) => [a[3 * i], a[3 * i + 1], a[3 * i + 2]]);

/** Una curva cerrada, con un punto cada `paso` mm (como `densificar` del banco). */
function densificar(p: P3[], paso = 0.02): P3[] {
    const out: P3[] = [];
    for (let i = 0; i < p.length; i++) {
        const a = p[i], b = p[(i + 1) % p.length];
        const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) / paso));
        for (let k = 0; k < n; k++) out.push([a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, a[2] + (b[2] - a[2]) * k / n]);
    }
    return out;
}

/** Media y máximo (µm) de la distancia simétrica entre dos curvas cerradas (`distancia_curvas` del banco). */
function errorCurvas(a: P3[], b: P3[]): { media: number; max: number } {
    const da = densificar(a), db = densificar(b);
    const cerca = (p: P3, q: P3[]) => { let m = Infinity; for (const r of q) { const d = (p[0] - r[0]) ** 2 + (p[1] - r[1]) ** 2 + (p[2] - r[2]) ** 2; if (d < m) m = d; } return Math.sqrt(m); };
    const ds = [...da.map((p) => cerca(p, db)), ...db.map((p) => cerca(p, da))];
    return { media: 1000 * ds.reduce((s, x) => s + x, 0) / ds.length, max: 1000 * Math.max(...ds) };
}

export const PantallaMargenApex: React.FC = () => {
    const caja = useRef<HTMLDivElement>(null);
    const ctl = useRef<ControladorMargen | null>(null);
    const w = useRef<{ escena: THREE.Scene; camara: THREE.PerspectiveCamera; orbita: OrbitControls; render: THREE.WebGLRenderer;
        malla: THREE.Mesh | null; nodos: THREE.Group; curva: THREE.LineLoop | null; verdad: THREE.LineLoop | null } | null>(null);
    const [caso, setCaso] = useState<string | null>(CASOS[0]);
    const [iman, setIman] = useState(true);
    const [insertar, setInsertar] = useState(true);
    const [info, setInfo] = useState<{ nodos: number; error?: { media: number; max: number } }>({ nodos: 0 });
    const [aviso, setAviso] = useState<string | null>(null);
    const verdad = useRef<P3[] | null>(null);
    const imanRef = useRef(iman); imanRef.current = iman;
    const insertarRef = useRef(insertar); insertarRef.current = insertar;

    // ── la escena ──────────────────────────────────────────────────────────────────────────────────────────────
    useEffect(() => {
        const el = caja.current!;
        const render = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        render.setPixelRatio(window.devicePixelRatio);
        el.appendChild(render.domElement);
        const escena = new THREE.Scene();
        escena.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 0.9));
        const camara = new THREE.PerspectiveCamera(35, 1, 0.1, 500);
        const frontal = new THREE.DirectionalLight(0xffffff, 0.7);
        frontal.position.set(0, 0, 1);
        camara.add(frontal);
        escena.add(camara);
        camara.up.set(0, 0, 1);   // Z es el eje de inserción: la pieza se ve parada
        const orbita = new OrbitControls(camara, render.domElement);
        orbita.enableDamping = true;
        const nodos = new THREE.Group();
        escena.add(nodos);
        w.current = { escena, camara, orbita, render, malla: null, nodos, curva: null, verdad: null };
        const medir = () => { const r = el.getBoundingClientRect(); render.setSize(r.width, r.height); camara.aspect = r.width / Math.max(1, r.height); camara.updateProjectionMatrix(); };
        const ro = new ResizeObserver(medir); ro.observe(el); medir();
        let vivo = true;
        const cuadro = () => { if (!vivo) return; orbita.update(); render.render(escena, camara); requestAnimationFrame(cuadro); };
        cuadro();
        return () => { vivo = false; ro.disconnect(); orbita.dispose(); render.dispose(); el.removeChild(render.domElement); w.current = null; };
    }, []);

    /** Redibuja nodos y curva desde el controlador, y mide contra la verdad si hay. */
    const redibujar = useCallback(() => {
        const m = w.current, c = ctl.current;
        if (!m || !c) return;
        m.nodos.clear();
        const nodos = ternas(c.nodos());
        const geoNodo = new THREE.SphereGeometry(0.12, 16, 12);
        nodos.forEach((p, i) => {
            const s = new THREE.Mesh(geoNodo, new THREE.MeshBasicMaterial({ color: 0x1d4ed8, depthTest: false }));
            s.renderOrder = 3;
            s.position.set(...p);
            s.userData.indice = i;
            m.nodos.add(s);
        });
        if (m.curva) { m.escena.remove(m.curva); m.curva.geometry.dispose(); m.curva = null; }
        const curva = ternas(c.curva());
        if (curva.length >= 3) {
            const g = new THREE.BufferGeometry().setFromPoints(curva.map((p) => new THREE.Vector3(...p)));
            // Por encima de la malla (sin prueba de profundidad): una línea sobre la superficie se tapa con ella misma.
            m.curva = new THREE.LineLoop(g, new THREE.LineBasicMaterial({ color: 0xe11d48, depthTest: false }));
            m.curva.renderOrder = 2;
            m.escena.add(m.curva);
        }
        setInfo({ nodos: nodos.length, error: verdad.current && curva.length >= 3 ? errorCurvas(curva, verdad.current) : undefined });
    }, []);

    /** Carga una preparación (bytes de un STL) con su marco, si lo tiene. */
    const cargar = useCallback(async (bytes: Uint8Array, marco: number[] | null, margenMundo: number[][] | null) => {
        const m = w.current;
        if (!m) return;
        setAviso(null);
        try {
            const rs = await geometria();
            ctl.current?.free();
            ctl.current = new rs.ControladorMargen(bytes, marco ? new Float32Array(marco) : undefined);
            const malla = ctl.current.malla();
            const geo = new THREE.BufferGeometry();
            geo.setAttribute('position', new THREE.BufferAttribute(malla.posiciones, 3));
            geo.setAttribute('normal', new THREE.BufferAttribute(malla.normales, 3));
            geo.setIndex(new THREE.BufferAttribute(malla.indices, 1));
            malla.free();
            geo.computeBoundingSphere();
            if (m.malla) { m.escena.remove(m.malla); m.malla.geometry.dispose(); }
            // De los dos lados: una preparación abierta (o con caras orientadas al revés) se vería con huecos.
            m.malla = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0xd8cfc0, roughness: 0.6, side: THREE.DoubleSide }));
            m.escena.add(m.malla);
            // La verdad del banco, llevada al mismo marco (filas: p · M[:3,:3]ᵀ + M[:3,3]).
            if (m.verdad) { m.escena.remove(m.verdad); m.verdad.geometry.dispose(); m.verdad = null; }
            verdad.current = null;
            if (marco && margenMundo) {
                const M = marco;
                verdad.current = margenMundo.map(([x, y, z]) => [
                    M[0] * x + M[1] * y + M[2] * z + M[3], M[4] * x + M[5] * y + M[6] * z + M[7], M[8] * x + M[9] * y + M[10] * z + M[11]] as P3);
                const g = new THREE.BufferGeometry().setFromPoints(verdad.current.map((p) => new THREE.Vector3(...p)));
                m.verdad = new THREE.LineLoop(g, new THREE.LineDashedMaterial({ color: 0x10b981, dashSize: 0.25, gapSize: 0.15, depthTest: false }));
                m.verdad.renderOrder = 1;
                m.verdad.computeLineDistances();
                m.escena.add(m.verdad);
            }
            const s = geo.boundingSphere!;
            m.orbita.target.copy(s.center);
            m.camara.position.copy(s.center).add(new THREE.Vector3(s.radius * 1.4, -s.radius * 2.2, s.radius * 1.6));
            m.orbita.update();
            redibujar();
        } catch (e) {
            setAviso(e instanceof Error ? e.message : String(e));
        }
    }, [redibujar]);

    useEffect(() => {
        if (!caso) return;
        void (async () => {
            const [stl, v] = await Promise.all([
                fetch(`/_banco/${caso}/preparacion.stl`).then((r) => r.arrayBuffer()),
                fetch(`/_banco/${caso}/verdad.json`).then((r) => r.json() as Promise<{ marco: number[][]; margen_mm: number[][] }>),
            ]);
            await cargar(new Uint8Array(stl), v.marco.flat(), v.margen_mm);
        })().catch((e) => setAviso(`No se pudo abrir el caso ${caso}: ${(e as Error).message}`));
    }, [caso, cargar]);

    // ── el mouse: clic agrega, arrastrar mueve, Shift + clic borra ─────────────────────────────────────────────
    useEffect(() => {
        const m = w.current;
        if (!m) return;
        const el = m.render.domElement;
        const rayo = new THREE.Raycaster();
        const ndc = (e: PointerEvent) => { const r = el.getBoundingClientRect(); return new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); };
        const sobreMalla = (e: PointerEvent) => { if (!m.malla) return null; rayo.setFromCamera(ndc(e), m.camara); return rayo.intersectObject(m.malla, false)[0]?.point ?? null; };
        const sobreNodo = (e: PointerEvent) => { rayo.setFromCamera(ndc(e), m.camara); const h = rayo.intersectObjects(m.nodos.children, false)[0]; return h ? (h.object.userData.indice as number) : null; };
        let desde: [number, number] | null = null;
        let arrastrando: number | null = null;
        const abajo = (e: PointerEvent) => {
            desde = [e.clientX, e.clientY];
            const i = sobreNodo(e);
            if (i != null && !e.shiftKey) { arrastrando = i; m.orbita.enabled = false; el.setPointerCapture(e.pointerId); }
        };
        const mover = (e: PointerEvent) => {
            if (arrastrando == null || !ctl.current) return;
            const p = sobreMalla(e);
            if (p) { ctl.current.mover(arrastrando, p.x, p.y, p.z, imanRef.current); redibujar(); }
        };
        const arriba = (e: PointerEvent) => {
            const d0 = desde; desde = null;
            if (arrastrando != null) { arrastrando = null; m.orbita.enabled = true; return; }
            if (!d0 || Math.hypot(e.clientX - d0[0], e.clientY - d0[1]) > 4 || !ctl.current) return;   // fue un giro
            const i = sobreNodo(e);
            if (e.shiftKey) { if (i != null) { ctl.current.borrar(i); redibujar(); } return; }
            const p = sobreMalla(e);
            if (p) { ctl.current.agregar(p.x, p.y, p.z, imanRef.current, insertarRef.current); redibujar(); }
        };
        el.addEventListener('pointerdown', abajo);
        el.addEventListener('pointermove', mover);
        el.addEventListener('pointerup', arriba);
        return () => { el.removeEventListener('pointerdown', abajo); el.removeEventListener('pointermove', mover); el.removeEventListener('pointerup', arriba); };
    }, [redibujar]);

    const abrirArchivo = async (f: File) => { setCaso(null); await cargar(new Uint8Array(await f.arrayBuffer()), null, null); };
    const e = info.error;
    const aprueba = e && e.media <= ACEPTACION.media_um && e.max <= ACEPTACION.max_um;

    return (
        <div className="fixed inset-0 bg-app text-body flex flex-col">
            <header className="flex items-center gap-3 px-4 h-[52px] shrink-0 border-b border-line flex-wrap">
                <span className="material-symbols-outlined text-2xl text-acento">draw</span>
                <h1 className="text-lg font-black tracking-tight">Margen</h1>
                <select value={caso ?? ''} onChange={(ev) => setCaso(ev.target.value || null)} aria-label="Caso del banco"
                        className="h-8 rounded-md bg-surface border border-line px-2 text-[13px]">
                    {CASOS.map((c) => <option key={c} value={c}>Banco {c}</option>)}
                    {!caso && <option value="">Archivo propio</option>}
                </select>
                <label className="h-8 px-3 rounded-md bg-surface border border-line text-[13px] font-semibold inline-flex items-center gap-1.5 cursor-pointer">
                    <span className="material-symbols-outlined text-[18px]">upload_file</span>Abrir STL
                    <input type="file" accept=".stl" className="hidden" onChange={(ev) => { const f = ev.target.files?.[0]; if (f) void abrirArchivo(f); }} />
                </label>
                <div className="flex-1" />
                <label className="text-[13px] inline-flex items-center gap-1.5"><input type="checkbox" checked={iman} onChange={(ev) => setIman(ev.target.checked)} />Imán</label>
                <label className="text-[13px] inline-flex items-center gap-1.5"><input type="checkbox" checked={insertar} onChange={(ev) => setInsertar(ev.target.checked)} />Insertar en el tramo más cercano</label>
                <button onClick={() => { ctl.current?.proponer(); redibujar(); }} className="h-8 px-3 rounded-md bg-primary text-white text-[13px] font-bold">Proponer</button>
                <button onClick={() => { ctl.current?.limpiar(); redibujar(); }} className="h-8 px-3 rounded-md bg-surface border border-line text-[13px] font-semibold">Limpiar</button>
            </header>
            <div className="relative flex-1 min-h-0">
                <div ref={caja} className="absolute inset-0" />
                <div className="absolute left-4 bottom-4 max-w-md rounded-xl bg-surface/90 border border-line px-4 py-3 text-[13px] space-y-1">
                    {aviso && <div className="text-riesgo">{aviso}</div>}
                    <div><b>{info.nodos}</b> nodos · clic agrega, arrastrar mueve, Shift + clic borra.</div>
                    {e && (
                        <div className={aprueba ? 'text-ok' : 'text-aviso'}>
                            Contra el margen verdadero (punteado verde): {Math.round(e.media)} µm de media, {Math.round(e.max)} µm de máximo
                            {' '}(aceptación: {ACEPTACION.media_um} y {ACEPTACION.max_um} µm).
                        </div>
                    )}
                    <div className="text-faint text-[12px]">Curva y detección: código de Apex DentalCraft (GPL-3.0), en WebAssembly. «Proponer» es un borrador para corregir.</div>
                </div>
            </div>
        </div>
    );
};
