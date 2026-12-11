/**
 * LA BIBLIOTECA DE APEX, DIBUJADA (fase 0 de `docs/general-apex.md`). Prueba el camino entero con algo visible: el
 * núcleo de Rust (`Geometria/`, código de Apex DentalCraft) genera la corona de cada pieza FDI en WebAssembly y three.js
 * la dibuja. Se abre con `?pantalla=biblioteca`; la pantalla de diseño sigue siendo la de siempre.
 */
import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { pedir } from '../../motor';
import type { MallaPlana } from '../../geometria/geometria';

const ARRIBA = [18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28];
const ABAJO = [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38];

const Visor: React.FC<{ malla: MallaPlana | null }> = ({ malla }) => {
    const caja = useRef<HTMLDivElement>(null);
    const mundo = useRef<{ escena: THREE.Scene; camara: THREE.PerspectiveCamera; orbita: OrbitControls; pieza: THREE.Mesh | null } | null>(null);

    useEffect(() => {
        const el = caja.current!;
        const render = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        render.setPixelRatio(window.devicePixelRatio);
        el.appendChild(render.domElement);
        const escena = new THREE.Scene();
        escena.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 0.9));
        const camara = new THREE.PerspectiveCamera(35, 1, 0.1, 500);
        // La luz va con la cámara: se ilumina lo que se mira, desde cualquier lado (como en `LienzoCAD`).
        const frontal = new THREE.DirectionalLight(0xffffff, 0.7);
        frontal.position.set(0, 0, 1);
        camara.add(frontal);
        escena.add(camara);
        const orbita = new OrbitControls(camara, render.domElement);
        orbita.enableDamping = true;
        mundo.current = { escena, camara, orbita, pieza: null };
        const medir = () => {
            const { width, height } = el.getBoundingClientRect();
            // Con `false` el canvas queda a su tamaño en píxeles físicos: en retina, el doble, y se ve una esquina.
            render.setSize(width, height);
            camara.aspect = width / Math.max(1, height);
            camara.updateProjectionMatrix();
        };
        const ro = new ResizeObserver(medir);
        ro.observe(el);
        medir();
        let vivo = true;
        const cuadro = () => { if (!vivo) return; orbita.update(); render.render(escena, camara); requestAnimationFrame(cuadro); };
        cuadro();
        return () => { vivo = false; ro.disconnect(); orbita.dispose(); render.dispose(); el.removeChild(render.domElement); mundo.current = null; };
    }, []);

    useEffect(() => {
        const w = mundo.current;
        if (!w) return;
        if (w.pieza) { w.escena.remove(w.pieza); w.pieza.geometry.dispose(); (w.pieza.material as THREE.Material).dispose(); w.pieza = null; }
        if (!malla) return;
        const geo = new THREE.BufferGeometry();
        geo.setAttribute('position', new THREE.BufferAttribute(malla.posiciones, 3));
        geo.setAttribute('normal', new THREE.BufferAttribute(malla.normales, 3));
        geo.setIndex(new THREE.BufferAttribute(malla.indices, 1));
        geo.computeBoundingSphere();
        const pieza = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0xf3ead8, roughness: 0.45, metalness: 0.02 }));
        const esfera = geo.boundingSphere!;
        pieza.position.copy(esfera.center).multiplyScalar(-1);
        w.escena.add(pieza);
        w.pieza = pieza;
        const r = esfera.radius;
        w.camara.position.set(r * 1.6, r * 1.2, r * 2.6);
        w.orbita.target.set(0, 0, 0);
        w.orbita.update();
    }, [malla]);

    return <div ref={caja} className="absolute inset-0" />;
};

export const PantallaBibliotecaApex: React.FC = () => {
    const [fdi, setFdi] = useState(16);
    const [malla, setMalla] = useState<MallaPlana | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [version, setVersion] = useState<string>('');
    const [ms, setMs] = useState<number | null>(null);

    useEffect(() => { void pedir<string>('version_geometria').then((r) => (r.ok ? setVersion(r.resultado) : setError(r.error))); }, []);
    useEffect(() => {
        let vivo = true;
        const t0 = performance.now();
        void pedir<MallaPlana>('diente_biblioteca_apex', { fdi }).then((r) => {
            if (!vivo) return;
            if (r.ok) { setMalla(r.resultado); setError(null); setMs(performance.now() - t0); } else { setMalla(null); setError(r.error); }
        });
        return () => { vivo = false; };
    }, [fdi]);

    const fila = (piezas: number[]) => (
        <div className="grid grid-cols-16 gap-1">
            {piezas.map((p) => (
                <button key={p} onClick={() => setFdi(p)} aria-pressed={p === fdi}
                        className={`h-8 rounded-md text-[13px] font-bold tabular-nums ${p === fdi ? 'bg-primary text-white' : 'bg-surface text-muted hover:bg-surface-muted'}`}>
                    {p}
                </button>
            ))}
        </div>
    );

    return (
        <div className="fixed inset-0 bg-app text-body flex flex-col">
            <header className="flex items-center gap-3 px-4 h-[52px] shrink-0 border-b border-line">
                <span className="material-symbols-outlined text-2xl text-acento">dentistry</span>
                <h1 className="text-lg font-black tracking-tight">Biblioteca de piezas</h1>
                <span className="text-[13px] text-faint">{version || 'cargando el núcleo…'}</span>
            </header>
            <div className="px-4 py-3 space-y-1 shrink-0 max-w-3xl w-full mx-auto">{fila(ARRIBA)}{fila(ABAJO)}</div>
            <div className="relative flex-1 min-h-0">
                <Visor malla={malla} />
                <div className="absolute left-4 bottom-4 rounded-xl bg-surface/90 border border-line px-4 py-3 text-[13px]">
                    {error
                        ? <span className="text-riesgo">{error}</span>
                        : malla
                        ? <span><b className="text-[15px]">{fdi}</b> · {malla.vertices.toLocaleString('es-AR')} vértices · {malla.triangulos.toLocaleString('es-AR')} triángulos{ms != null && <> · {ms.toFixed(0)} ms</>}</span>
                        : 'Generando…'}
                    <div className="mt-1 text-faint text-[12px]">Generada por el núcleo de Apex DentalCraft (GPL-3.0), en WebAssembly.</div>
                </div>
            </div>
        </div>
    );
};
