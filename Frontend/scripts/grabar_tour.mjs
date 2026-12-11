/**
 * GRABA LOS VIDEOS DEL TOUR con la app de verdad (no una animación): un Chrome sin ventana recorre el flujo entero del
 * CAD sobre un caso del banco, con cursor visible y subtítulos, y corta un mp4 por tema.
 *
 *   PLAYWRIGHT=<node_modules/playwright> OCC='[x,y,z]' BUC='[x,y,z]' GIRO=<°> [HASTA=<clip>] [DEPURAR=<carpeta>] \
 *     node scripts/grabar_tour.mjs <carpeta del caso> <verdad.json>
 *
 * - La carpeta del caso trae `maxilar_tallado.stl` y `mandibula.stl`. OCC y BUC: direcciones oclusal y vestibular de la
 *   pieza (en coordenadas del STL), GIRO: el giro correcto de la corona. Las tres se miden del banco, no se adivinan.
 * - Los valores de material, base, troquel y distancias son los de las pruebas del Motor, con la fuente
 *   «valores de banco de prueba, NO clínicos»: el video lo dice en pantalla.
 * - Necesita el servidor de desarrollo en :5281 (el gancho `__lienzoCAD` sólo existe en desarrollo) y ffmpeg.
 * - Sale en `public/tour/<clip>.mp4`. Una corrida a la vez: la notebook no aguanta dos cosas pesadas.
 */
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT ?? 'playwright');
const [carpeta, verdadRuta] = process.argv.slice(2);
const HASTA = process.env.HASTA, DEPURAR = process.env.DEPURAR, DESDE = process.env.DESDE, FLUJO = process.env.FLUJO ?? 'corona';
let rapido = !!DESDE;   // hasta llegar a DESDE: se hace el flujo, sin grabar ni pausas
const OCC = JSON.parse(process.env.OCC), BUC = JSON.parse(process.env.BUC), GIRO = Number(process.env.GIRO ?? 0);
const margenBanco = JSON.parse(fs.readFileSync(verdadRuta, 'utf8')).margen_mm;
const salida = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..', 'public', 'tour');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'tour-'));
const W = 1440, H = 900;
const DEMO = 'valores de banco de prueba, NO clínicos';

// ── El cursor y los subtítulos se dibujan EN la página: quedan en el video tal cual los ve un alumno ──
const decorado = () => {
    addEventListener('DOMContentLoaded', () => {
        const css = document.createElement('style');
        css.textContent = `
          #__cur{position:fixed;z-index:99999;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;pointer-events:none;
            background:rgb(13 61 158/.30);border:2.5px solid #fff;box-shadow:0 2px 10px rgb(0 0 0/.35);transition:transform .12s}
          #__cur.abajo{transform:scale(.7)} #__cur.der{background:rgb(219 39 119/.35)}
          .__onda{position:fixed;z-index:99998;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;pointer-events:none;
            border:3px solid #38bdf8;animation:__o .6s ease-out forwards}
          @keyframes __o{to{transform:scale(4);opacity:0}}
          #__sub{position:fixed;z-index:99999;transform:translateX(-50%);max-width:62%;padding:11px 20px;border-radius:14px;
            background:rgb(10 27 70/.88);color:#fff;font:600 18px/1.35 system-ui,sans-serif;text-align:center;pointer-events:none;
            box-shadow:0 10px 30px -10px rgb(0 0 0/.5);transition:opacity .25s}
          #__sub b{color:#7dd3fc} #__sub small{display:block;font-weight:500;font-size:14px;color:#cbd5e1;margin-top:3px}
          [data-tour="lienzo"] .bottom-3.right-3{display:none}`;
        document.head.append(css);
        const c = Object.assign(document.createElement('div'), { id: '__cur' });
        const s = Object.assign(document.createElement('div'), { id: '__sub' });
        s.style.opacity = '0';
        document.body.append(c, s);
        addEventListener('pointermove', (e) => { c.style.left = `${e.clientX}px`; c.style.top = `${e.clientY}px`; }, true);
        addEventListener('pointerdown', (e) => {
            c.classList.add('abajo'); if (e.button === 2) c.classList.add('der');
            const o = Object.assign(document.createElement('div'), { className: '__onda' });
            o.style.left = `${e.clientX}px`; o.style.top = `${e.clientY}px`;
            document.body.append(o); setTimeout(() => o.remove(), 700);
        }, true);
        addEventListener('pointerup', () => c.classList.remove('abajo', 'der'), true);
        window.__subtitulo = (html) => {
            const r = document.querySelector('[data-tour="lienzo"]').getBoundingClientRect();
            s.style.left = `${r.left + r.width / 2}px`; s.style.top = `${r.bottom - 96}px`;
            s.innerHTML = html; s.style.opacity = html ? '1' : '0';
        };
    });
    localStorage.clear();
    localStorage.setItem('cad.tour.visto', '1');
};

const navegador = await chromium.launch({ headless: true, channel: process.env.CANAL ?? 'chrome' });
const contexto = await navegador.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
await contexto.addInitScript(decorado);
const page = await contexto.newPage();
page.on('pageerror', (e) => console.error('página:', e.message));

// Los cuadros salen de Chrome por CDP (screencast) y los arma el ffmpeg del sistema (el video de Playwright pide bajar
// su propio ffmpeg). Chrome manda un cuadro sólo cuando la pantalla cambia, así que cada uno lleva su hora.
const cdp = await contexto.newCDPSession(page);
let cuadros = [], n = 0;
cdp.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
    const f = path.join(tmp, `c${String(n++).padStart(6, '0')}.jpg`);
    fs.writeFileSync(f, Buffer.from(data, 'base64'));
    cuadros.push({ f, t: metadata.timestamp });
    cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
});

const espera = (ms) => page.waitForTimeout(rapido ? Math.min(ms, 150) : ms);
const sub = (html) => page.evaluate((h) => window.__subtitulo(h), html);
const rect = (sel) => page.evaluate((s) => {
    const r = document.querySelector(s).getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height };
}, sel);

/** Graba un clip: lienzo + panel derecho, recortado y a mp4. */
async function clip(nombre, cuerpo, { conPorton = false, conPasos = false } = {}) {
    if (nombre === DESDE) rapido = false;
    if (rapido) {
        try { await cuerpo(); } catch (e) { console.error(`${nombre} (sin grabar): ${e.message.split('\n')[0]}`); await navegador.close(); process.exit(1); }
        console.log(`${nombre}: hecho sin grabar`);
        return;
    }
    cuadros = [];
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: W, maxHeight: H });
    await espera(300);
    try {
        await cuerpo();
    } catch (e) {
        console.error(`${nombre}: ${e.message.split('\n')[0]}`);
        if (DEPURAR) { fs.mkdirSync(DEPURAR, { recursive: true }); await page.screenshot({ path: path.join(DEPURAR, `${nombre}-FALLA.png`) }); }
        await navegador.close();
        process.exit(1);
    }
    await sub('');
    await espera(400);
    await cdp.send('Page.stopScreencast');
    const fin = Date.now() / 1000;
    const l = await rect('[data-tour="lienzo"]'), p = await rect('[data-tour="panel"]');
    const arriba = conPasos ? await rect('[data-tour="pasos"]') : l;
    const abajo = conPorton ? await rect('[data-tour="porton"]') : l;
    const x = Math.round(l.x) - 6, y = Math.round(arriba.y) - 6;
    const w = Math.round(p.x + p.w - l.x) + 12, h = Math.round(abajo.y + abajo.h - arriba.y) + 12;
    const lista = cuadros.map((c, i) => `file '${c.f}'\nduration ${((cuadros[i + 1]?.t ?? fin) - c.t).toFixed(4)}`).join('\n')
        + `\nfile '${cuadros.at(-1).f}'\n`;
    fs.writeFileSync(path.join(tmp, 'lista.txt'), lista);
    fs.mkdirSync(salida, { recursive: true });
    const destino = path.join(salida, `${nombre}.mp4`);
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(tmp, 'lista.txt'),
        '-vf', `crop=${w - (w % 2)}:${h - (h % 2)}:${x}:${y},scale=1200:-2,fps=30`,
        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '27', '-preset', 'slow', '-movflags', '+faststart', '-an', destino]);
    const dur = fin - cuadros[0].t;
    for (const c of cuadros) fs.rmSync(c.f);
    console.log(`${nombre}: ${(fs.statSync(destino).size / 1024).toFixed(0)} KB, ${dur.toFixed(1)} s`);
    if (DEPURAR) { fs.mkdirSync(DEPURAR, { recursive: true }); await page.screenshot({ path: path.join(DEPURAR, `${nombre}.png`) }); }
    if (HASTA === nombre) { await navegador.close(); process.exit(0); }
}

// ── La cámara y la proyección, por el gancho de desarrollo ──
const mas = (...vs) => vs.reduce((a, [v, k]) => a.map((x, i) => x + v[i] * k), [0, 0, 0]);
// El lienzo recarga la malla cuando cambia lo que muestra (modelo, troquel): se espera a que esté antes de usarla.
const conMalla = () => page.waitForFunction(() => !!window.__lienzoCAD?.current?.malla, null, { timeout: 120000 });
const camara = async (...a) => { await conMalla(); await camara0(...a); };
const camara0 = (centro, desde, dist) => page.evaluate(([c, d, k]) => {
    const w = window.__lienzoCAD.current, V = w.centro.constructor;
    const t = new V(...c).applyMatrix4(w.malla.matrixWorld);
    w.orbita.target.copy(t);
    w.camara.position.copy(t).add(new V(...d).normalize().multiplyScalar(k));
    w.orbita.update();
}, [centro, desde, dist]);
const pantalla = async (pts) => { await conMalla(); return pantalla0(pts); };
const pantalla0 = (pts) => page.evaluate((ps) => {
    const w = window.__lienzoCAD.current, V = w.centro.constructor;
    const r = document.querySelector('[data-tour="lienzo"] canvas').getBoundingClientRect();
    return ps.map((p) => {
        const v = new V(...p).applyMatrix4(w.malla.matrixWorld).project(w.camara);
        return [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height];
    });
}, pts);
/** Los puntos del margen que SE VEN desde la cámara: un rayo por su píxel tiene que tocar la malla a menos de 0,4 mm de
 *  ellos. Un punto tapado (proximal, detrás del muñón) mandaba el clic a otra superficie y la curva salía cruzada. */
const visibles = async (pts) => { await conMalla(); return page.evaluate((ps) => {
    const w = window.__lienzoCAD.current, T = window.__THREE, ray = new T.Raycaster();
    return ps.map((p) => {
        const v = new T.Vector3(...p).applyMatrix4(w.malla.matrixWorld);
        ray.setFromCamera(new T.Vector2().copy(v.clone().project(w.camara)), w.camara);
        const g = ray.intersectObject(w.malla, false)[0];
        return !!g && g.point.distanceTo(v) < 0.4;
    });
}, pts); };
/** N anclajes repartidos a lo largo del margen, sólo entre los que se ven. */
const anclajesVisibles = async (N) => {
    const ok = await visibles(margenBanco);
    const idx = margenBanco.map((_, i) => i).filter((i) => ok[i]);
    if (idx.length < margenBanco.length * 0.8) console.error(`ojo: se ve sólo ${idx.length}/${margenBanco.length} del margen`);
    return Array.from({ length: N }, (_, k) => margenBanco[idx[Math.floor(k * idx.length / N)]]);
};
const ir = ([x, y], pasos = 22) => page.mouse.move(x, y, { steps: pasos });
const clic = async (p) => { await ir(p); await espera(200); await page.mouse.down(); await page.mouse.up(); };
const clicEn = async (loc) => {
    await loc.scrollIntoViewIfNeeded();
    const b = await loc.boundingBox();
    await ir([b.x + b.width / 2, b.y + b.height / 2], 26); await espera(250);
    await loc.click();
};
/** Escribe en un campo como lo haría una persona: clic, borrar, tipear. */
const escribir = async (loc, texto) => {
    await clicEn(loc);
    await loc.press('ControlOrMeta+a');
    await loc.pressSequentially(String(texto), { delay: rapido ? 0 : 45 });
    await espera(250);
};
const arrastrar = async (desde, pasos, boton = 'left') => {
    await ir(desde, 16); await espera(150);
    await page.mouse.down({ button: boton });
    for (const [x, y, k] of pasos) await page.mouse.move(x, y, { steps: k });
    await page.mouse.up({ button: boton });
};
const sinCalculo = async (texto) => {
    await espera(500);
    await page.getByText(texto).first().waitFor({ state: 'detached', timeout: 180000 }).catch(() => {});
};
const confirmar = async (leyenda) => {
    if (leyenda) await sub(leyenda);
    const b = page.getByRole('button', { name: /^Confirmar (paso|propuesta)$/ });
    await page.waitForFunction(() => [...document.querySelectorAll('[data-tour="panel"] button')]
        .some((x) => /^Confirmar (paso|propuesta)$/.test(x.textContent.trim()) && !x.disabled), null, { timeout: 60000 });
    await clicEn(b);
    await espera(1400);
};
const lienzoCentro = async () => { const l = await rect('[data-tour="lienzo"]'); return [l.x + l.w / 2, l.y + l.h / 2]; };

const cm = margenBanco.reduce((a, p) => a.map((x, i) => x + p[i] / margenBanco.length), [0, 0, 0]);
const MES = [OCC[1] * BUC[2] - OCC[2] * BUC[1], OCC[2] * BUC[0] - OCC[0] * BUC[2], OCC[0] * BUC[1] - OCC[1] * BUC[0]];

await page.goto('http://localhost:5281/');
await page.getByText('Arrastrá acá los archivos del caso').waitFor();
await espera(800);

if (FLUJO === 'carilla') await flujoCarilla(); else {

// ═══ 1. SUBIR LOS ARCHIVOS ═══
await clip('caso-subir', async () => {
    await page.mouse.move(W / 2, H - 140);
    await sub('Empezá cargando los <b>escaneos del paciente</b><small>Se pueden arrastrar al recuadro o elegirlos con el botón</small>');
    await espera(2400);
    await sub('Tocá <b>Elegir archivos</b> y marcá la arcada tallada y la antagonista');
    const [fc] = await Promise.all([page.waitForEvent('filechooser'), clicEn(page.getByRole('button', { name: /Elegir archivos/ }))]);
    await espera(900);
    await fc.setFiles([path.join(carpeta, 'maxilar_tallado.stl'), path.join(carpeta, 'mandibula.stl')]);
    await page.getByText('maxilar_tallado.stl').waitFor({ timeout: 180000 });
    await espera(600);
    await sub('El programa dice <b>qué es cada archivo</b><small>«tallado superior»: la arcada con el diente preparado · «arcada inferior»: la antagonista</small>');
    const bm = await page.getByText('mandibula.stl').boundingBox();
    await ir([bm.x + 60, bm.y + 6], 30);
    await espera(3000);
    await sub('Abrí la <b>arcada tallada</b>: es sobre la que se diseña');
    await clicEn(page.getByText('maxilar_tallado.stl'));
    await page.getByText(/triángulos ·/).waitFor({ state: 'attached', timeout: 180000 });
    await espera(2500);
});

// ═══ 2. MOVERSE EN 3D ═══
await clip('caso-3d', async () => {
    const [cx, cy] = await lienzoCentro();
    await sub('<b>Botón izquierdo + arrastrar</b>: girar');
    await arrastrar([cx + 140, cy + 60], [[cx + 300, cy + 20, 50], [cx - 40, cy + 120, 70], [cx + 140, cy + 60, 40]]);
    await espera(600);
    await sub('<b>Botón derecho + arrastrar</b>: desplazar la vista');
    await arrastrar([cx + 140, cy + 40], [[cx + 40, cy - 30, 45], [cx + 140, cy + 40, 45]], 'right');
    await espera(600);
    await sub('<b>Rueda del mouse</b>: acercar y alejar<small>En el trackpad, pellizcá con dos dedos</small>');
    await ir([cx + 60, cy + 20], 14);
    for (let i = 0; i < 12; i++) { await page.mouse.wheel(0, -120); await espera(70); }
    await espera(500);
    for (let i = 0; i < 12; i++) { await page.mouse.wheel(0, 120); await espera(70); }
    await espera(700);
    await sub('Buscá el <b>diente preparado</b>: desgastado, más chico y liso que sus vecinos');
    await camara(cm, mas([OCC, 1], [BUC, 0.5]), 70);
    await espera(500);
    const [p] = await pantalla([cm]);
    await ir(p, 30);
    for (let a = 0; a < 6.3; a += 0.4) await page.mouse.move(p[0] + 55 * Math.cos(a), p[1] + 55 * Math.sin(a));
    await espera(1800);
    await confirmar('Si es la arcada correcta, <b>confirmá</b> el paso');
});

// ═══ 3. MARGEN ═══
await clip('margen', async () => {
    await camara(cm, mas([OCC, 1], [BUC, 0.12]), 46);
    await espera(700);
    const [centro] = await pantalla([cm]);
    await sub('Acercate al diente tallado. El <b>margen</b> es el borde entre lo tallado y lo sano');
    await ir(centro, 30);
    for (let a = 0; a < 6.3; a += 0.4) await page.mouse.move(centro[0] + 75 * Math.cos(a), centro[1] + 75 * Math.sin(a));
    await espera(1500);
    // un error a propósito: un clic sobre la encía, y deshacer
    const encia = margenBanco[Math.floor(margenBanco.length * 0.62)].map((x, i) => x + (x - cm[i]) * 0.9);
    const [pe] = await pantalla([encia]);
    await sub('Un clic <b>sobre la encía</b> está mal: el margen va en el diente');
    await clic(pe);
    await espera(1600);
    await sub('Con <b>deshacer</b> sacás el último anclaje');
    await clicEn(page.locator('button[title="Deshacer el último anclaje"]'));
    await espera(1300);
    await sub('Ahora sí: <b>clic, sin arrastrar</b>, sobre el borde de la preparación');
    const N = 8, px = await pantalla(await anclajesVisibles(N));
    for (let i = 0; i < N; i++) {
        if (i === 3) await sub('Dale la <b>vuelta completa</b>: vestibular, mesial, palatino, distal');
        await clic(px[i]);
        await espera(600);
    }
    await sub('El programa <b>cierra la curva</b> y la apoya en la superficie');
    await sinCalculo('calculando…');
    await espera(1800);
    await sub('<b>Girá</b> y comprobá que la línea sigue el borde en toda la vuelta');
    const [ox, oy] = [W / 2 + 120, H / 2 + 150];
    await arrastrar([ox, oy], [[ox + 60, oy + 45, 45], [ox - 60, oy + 45, 70], [ox - 20, oy + 25, 45]]);
    await espera(1200);
    await confirmar('Si sigue el borde en toda la vuelta, <b>confirmá</b>');
});

// ═══ 4. CORONA ═══
await clip('corona', async () => {
    await camara(cm, mas([OCC, 1], [BUC, 0.6]), 38);
    await sub('El programa trae un diente de <b>biblioteca</b> y lo apoya sobre el margen');
    await sinCalculo('colocando…');
    await espera(1500);
    const sel = page.locator('[data-tour="lienzo"] select').first();
    await sub('Elegí <b>qué pieza es</b>: 16 = primer molar superior derecho<small>Primer dígito: cuadrante · segundo: diente desde la línea media</small>');
    await clicEn(sel);
    await sel.selectOption('16');
    await espera(2400);
    const b = await page.locator('[data-tour="lienzo"] input[type=range]').boundingBox();
    const xDe = (g) => b.x + 8 + (g / 355) * (b.width - 16), yR = b.y + b.height / 2;
    const malo = (GIRO + 90) % 360;
    await sub('Con <b>Giro</b> orientás la corona: la cara vestibular hacia afuera');
    await arrastrar([xDe(0), yR], [[xDe(malo), yR, 30]]);
    await sinCalculo('colocando…');
    await sub('Así está <b>mal girada</b>: las cúspides y el ancho no siguen a los vecinos');
    await espera(2800);
    await arrastrar([xDe(malo), yR], [[xDe(GIRO), yR, 50]]);
    await sinCalculo('colocando…');
    await sub('Así sí: <b>alineada</b> con los vecinos');
    await espera(2400);
    await sub('Mirala <b>desde todos lados</b> antes de seguir');
    await camara(cm, mas([BUC, 1], [OCC, 0.35]), 50);
    await espera(1900);
    await camara(cm, mas([MES, 1], [OCC, 0.4]), 50);
    await espera(1900);
    await camara(cm, mas([OCC, 1], [BUC, 0.6]), 38);
    await espera(1000);
    await confirmar('Si está bien colocada, <b>confirmá</b>');
});

// ═══ 5. OCLUSIÓN ═══
await clip('oclusion', async () => {
    await camara(cm, mas([BUC, 1], [OCC, 0.25]), 48);
    await sub('Ahora se ajustan los <b>contactos</b>: con el antagonista y con los vecinos');
    await espera(2600);
    await sub('Cargá a qué distancia los querés<small>Acá, valores de prueba del banco. En un caso real: el protocolo del laboratorio o el pedido del profesional</small>');
    await escribir(page.locator('#ocl-antagonista_um'), 0);
    await escribir(page.locator('#ocl-vecino_um'), 0);
    await escribir(page.locator('#ocl-entrada_um'), 50);
    await sub('Y <b>de dónde salen</b> esos valores: sin fuente, el programa no trabaja');
    await escribir(page.locator('#ocl-fuente'), DEMO);
    await sub('Tocá <b>Ajustar contactos</b>');
    await clicEn(page.getByRole('button', { name: 'Ajustar contactos' }));
    await sinCalculo('Ajustando…');
    await sub('El panel de la derecha dice <b>cuánto se movió</b> la superficie y si hay algo para revisar');
    await ir([W - 200, H / 2 - 40], 40);
    await espera(3400);
    await confirmar('Si no hay avisos, <b>confirmá</b>');
});

// ═══ 6. SÓLIDO: EL MATERIAL ═══
await clip('solido-material', async () => {
    await sub('La corona era sólo una superficie. Ahora se arma la <b>pieza para fabricar</b>');
    await espera(2600);
    await clicEn(page.locator('#tipo-corona'));
    await sub('Las <b>cotas del material</b>: espacio para el cemento, espesor mínimo, fresa<small>Las da el fabricante en sus instrucciones de uso (IFU)</small>');
    await clicEn(page.locator('#mat-preset'));
    await page.locator('#mat-preset').selectOption({ index: 1 });
    await espera(2600);
    await sub('Los valores cargados de la lista vienen <b>sin fuente</b>: verificalos y declarala');
    await escribir(page.locator('#mat-fuente'), DEMO);
    await escribir(page.locator('#mat-fuente-espesor'), DEMO);
    await sub('Tocá <b>Generar sólido</b>');
    await clicEn(page.getByRole('button', { name: 'Generar sólido' }));
    await sinCalculo('Armando…');
    await sub('El programa <b>mide la pieza</b>: cemento real, paredes, si está cerrada');
    await ir([W - 200, H / 2], 40);
    await espera(3400);
});

// ═══ 7. SÓLIDO: INSPECCIONAR Y CORREGIR ═══
await clip('solido-inspeccion', async () => {
    await camara(cm, mas([BUC, 1], [OCC, 0.5]), 36);
    await sub('<b>Inspección → Espesor</b>: en colores, dónde la pared quedó fina');
    await clicEn(page.locator('#insp-espesor'));
    await espera(3600);
    await camara(cm, mas([OCC, 1], [BUC, 0.4]), 36);
    await espera(2200);
    const aviso = page.locator('[data-tour="panel"] .text-aviso').first();
    if (!(await page.getByRole('button', { name: 'Confirmar paso' }).isEnabled())) {
        await sub('Si algo no aprueba, el panel dice <b>qué pasa y por qué</b>: acá la pared quedó más fina que el mínimo del material');
        const b = await page.locator('[data-tour="panel"]').boundingBox();
        await ir([b.x + b.width / 2, b.y + b.height - 150], 40);
        await espera(4000);
        await sub('<b>Reforzar espesor</b> empuja hacia afuera sólo lo que quedó fino<small>No toca el intradós ni el borde del margen</small>');
        for (let k = 0; k < 4 && !(await page.getByRole('button', { name: 'Confirmar paso' }).isEnabled()); k++) {
            await clicEn(page.getByRole('button', { name: 'Reforzar espesor' }));
            await sinCalculo('Armando…');
            await espera(1500);
        }
        await sub('Medido de nuevo: <b>ahora aprueba</b>');
        await ir([b.x + b.width / 2, b.y + 260], 40);
        await espera(2600);
    }
    void aviso;
    await clicEn(page.locator('#insp-espesor'));
    await confirmar('Si todo aprueba, <b>confirmá</b>');
});

// ═══ 8. MODELO ═══
await clip('modelo', async () => {
    await sub('El escaneo es una cáscara abierta. El <b>modelo</b> lo cierra contra una base para imprimirlo');
    await espera(2800);
    await escribir(page.locator('#mod-altura_total_mm'), 32);
    await escribir(page.locator('#mod-altura_minima_base_mm'), 2);
    await sub('Altura total y base mínima, con su <b>fuente</b> (impresora o laboratorio)');
    await escribir(page.locator('#mod-fuente'), DEMO);
    await clicEn(page.locator('#mod-armar'));
    await sinCalculo('Armando…');
    await espera(800);
    await sub('Girá para ver la <b>base</b>');
    await camara(cm, mas([BUC, 1], [OCC, -0.25]), 110);
    await espera(2400);
    await camara(cm, mas([OCC, -1], [BUC, 0.5]), 110);
    await espera(2400);
});

// ═══ 9. TROQUEL ═══
await clip('troquel', async () => {
    await camara(cm, mas([OCC, 1], [BUC, 0.12]), 46);
    await sub('El <b>troquel</b> es el diente tallado, separado para poder sacarlo del modelo');
    await espera(2600);
    await sub('Tocá <b>Marcar el contorno</b> y hacé clics alrededor, <b>por debajo del margen</b>');
    await clicEn(page.locator('#tq-marcar'));
    const N = 8, con = Array.from({ length: N }, (_, i) => margenBanco[Math.floor(i * margenBanco.length / N)].map((x, k) => x + (x - cm[k]) * 0.35));
    for (const p of await pantalla(con)) { await clic(p); await espera(450); }
    await escribir(page.locator('#tq-holgura_mm'), 0.6);
    await sub('La <b>holgura</b> deja que entre y salga; depende de la impresora');
    await escribir(page.locator('#tq-fuente'), DEMO);
    await clicEn(page.locator('#tq-cortar'));
    await sinCalculo('Cortando…');
    await camara(cm, mas([BUC, 1], [OCC, 0.3]), 60);
    await espera(2800);
    await sub('<b>Sacar el troquel</b> lo levanta en la vista<small>Para ver sus paredes y la base sin cortar la imagen: no cambia nada del archivo</small>');
    await clicEn(page.locator('#tq-separar'));
    await camara(cm, mas([BUC, 1], [OCC, 0.15]), 70);
    await espera(3800);
    await clicEn(page.locator('#tq-separar'));
    await espera(1200);
    await confirmar('Revisá el panel y <b>confirmá</b>');
});

// ═══ 10. ENVIAR ═══
await clip('enviar', async () => {
    await sub('El último paso: armar el <b>paquete para el laboratorio</b>');
    await espera(2200);
    await clicEn(page.locator('#env-material'));
    await page.locator('#env-material').selectOption({ index: 1 });
    await escribir(page.locator('#env-detalle_material'), 'Demostración del tour');
    await escribir(page.locator('#env-color'), 'A2');
    await sub('Tocá <b>Armar el caso</b>');
    await clicEn(page.locator('#env-armar'));
    await sinCalculo('Armando…');
    await sub('Salió el caso: la corona, las arcadas, el modelo, el troquel y el <b>pedido en texto</b>');
    const b = await page.locator('[data-tour="panel"]').boundingBox();
    await ir([b.x + b.width / 2, b.y + 300], 40);
    await espera(3200);
    await sub('Abajo, los controles de salida en <b>verde</b><small>Si alguno queda en rojo, el archivo NO sale: el aviso dice qué corregir</small>');
    const pt = await page.locator('[data-tour="porton"]').boundingBox();
    await ir([pt.x + 160, pt.y + pt.height / 2], 40);
    await ir([pt.x + pt.width - 160, pt.y + pt.height / 2], 70);
    await espera(2400);
    await confirmar('<b>Confirmá</b>: el diseño está terminado');
    await espera(1200);
}, { conPorton: true });

}

// ═══════════════ CARILLA ═══════════════
async function flujoCarilla() {
    await clip('carilla-caso', async () => {
        await page.mouse.move(W / 2, H - 140);
        await sub('Para una <b>carilla</b>, elegí «Carilla» arriba<small>Corona y Oclusión no aplican: la carilla copia el diente de antes de tallar</small>');
        await clicEn(page.locator('#disenar-carilla'));
        await espera(2600);
        await sub('Subí la arcada tallada, la antagonista y el <b>Pre-Op</b>: el escaneo de antes de tallar');
        const [fc] = await Promise.all([page.waitForEvent('filechooser'), clicEn(page.getByRole('button', { name: /Elegir archivos/ }))]);
        await espera(900);
        await fc.setFiles(['maxilar_tallado.stl', 'mandibula.stl', 'maxilar_preop.stl'].map((f) => path.join(carpeta, f)));
        await page.getByText('maxilar_preop.stl').waitFor({ timeout: 180000 });
        await espera(600);
        await sub('«preop superior» es el diente <b>antes de tallar</b>: la carilla va a copiar esa forma');
        const bp = await page.getByText('maxilar_preop.stl').boundingBox();
        await ir([bp.x + 60, bp.y + 6], 30);
        await espera(3000);
        await sub('Abrí la <b>arcada tallada</b>');
        await clicEn(page.getByText('maxilar_tallado.stl'));
        await page.getByText(/triángulos ·/).waitFor({ state: 'attached', timeout: 180000 });
        await espera(1500);
        await camara(cm, mas([BUC, 1], [OCC, 0.25]), 45);
        await espera(600);
        const [p] = await pantalla([cm]);
        await sub('Preparación <b>en ventana</b>: se talló sólo la cara vestibular del diente');
        await ir(p, 30);
        for (let a = 0; a < 6.3; a += 0.4) await page.mouse.move(p[0] + 60 * Math.cos(a), p[1] + 60 * Math.sin(a));
        await espera(2200);
        await confirmar('<b>Confirmá</b> el paso');
    }, { conPasos: true });

    await clip('carilla-margen', async () => {
        await camara(cm, BUC, 34);
        await espera(700);
        await sub('El margen es la línea que <b>rodea la ventana</b> tallada');
        const N = 8, px = await pantalla(await anclajesVisibles(N));
        await ir(px[0], 30);
        await espera(800);
        await sub('<b>Clic, sin arrastrar</b>, dando la vuelta a la ventana');
        for (let i = 0; i < N; i++) { await clic(px[i]); await espera(600); }
        await sub('El programa <b>cierra la curva</b>');
        await sinCalculo('calculando…');
        await espera(1800);
        await sub('<b>Girá</b> y revisá que siga el borde, también en el borde incisal y en los proximales');
        const [ox, oy] = [W / 2 + 120, H / 2 + 150];
        await arrastrar([ox, oy], [[ox + 55, oy + 40, 45], [ox - 55, oy + 40, 70], [ox - 20, oy + 25, 45]]);
        await espera(1200);
        await confirmar('Al confirmar, salta directo a <b>Sólido</b>: Corona y Oclusión no aplican');
        await espera(2200);
    }, { conPasos: true });

    await clip('carilla-preop', async () => {
        await sub('La carilla sale del <b>Pre-Op</b>: primero hay que encajarlo sobre la arcada tallada');
        await espera(2600);
        await clicEn(page.locator('#preop-ruta'));
        await page.locator('#preop-ruta').selectOption({ index: 1 });
        await espera(800);
        await sub('El programa lo encaja usando lo que <b>no se talló</b><small>Los dientes vecinos y el resto del diente son iguales antes y después</small>');
        await clicEn(page.locator('#preop-registrar'));
        await sinCalculo('Registrando…');
        await page.locator('#preop-resultado').waitFor({ timeout: 180000 });
        await sub('<b>Registrado</b>: cuánto coincide con lo no tallado, medido en µm<small>Si no coincide, el programa no lo usa y lo dice</small>');
        const b = await page.locator('#preop-resultado').boundingBox();
        await ir([b.x + 60, b.y + 10], 40);
        await espera(3600);
    });

    await clip('carilla-solido', async () => {
        await sub('Las <b>cotas del material</b>, con su fuente<small>Acá, disilicato de litio de la lista y valores de prueba del banco</small>');
        await clicEn(page.locator('#mat-preset'));
        await page.locator('#mat-preset').selectOption({ index: 3 });
        await espera(1800);
        await escribir(page.locator('#mat-fuente'), DEMO);
        await escribir(page.locator('#mat-fuente-espesor'), DEMO);
        await sub('Tocá <b>Generar sólido</b>: la carilla copia el Pre-Op hasta el margen');
        await clicEn(page.getByRole('button', { name: 'Generar sólido' }));
        await sinCalculo('Armando…');
        await camara(cm, mas([BUC, 1], [OCC, 0.2]), 34);
        await sub('<b>Inspección → Espesor</b>: dónde la carilla quedó fina');
        await clicEn(page.locator('#insp-espesor'));
        await espera(3400);
        await camara(cm, mas([BUC, 1], [MES, 0.8]), 34);
        await espera(2000);
        await clicEn(page.locator('#insp-espesor'));
        await espera(600);
    });

    await clip('carilla-eje', async () => {
        await camara(cm, BUC, 34);
        await espera(500);
        const be = await page.locator('#eje-carilla').boundingBox();
        await sub('El <b>eje de inserción</b>: por dónde entra la carilla<small>El programa propone uno mirando la ventana tallada</small>');
        await ir([be.x + be.width / 2, be.y + 10], 40);
        await espera(3000);
        await sub('Las flechas lo inclinan <b>2° por toque</b>, hacia donde lo ves en pantalla');
        for (let k = 0; k < 3; k++) { await clicEn(page.locator('#eje-der')); await sinCalculo('Armando…'); await espera(900); }
        await sub('La carilla se vuelve a armar y se mide <b>contra el eje nuevo</b><small>Mirá «Socavado»: lo que retiene contra ese eje</small>');
        await clicEn(page.locator('#insp-socavado'));
        await espera(3200);
        await clicEn(page.locator('#insp-socavado'));
        await sub('O <b>desde la vista</b>: mirá la preparación desde donde va a entrar la carilla y tocá «Desde la vista»');
        await camara(cm, mas([BUC, 1], [MES, 0.12]), 34);
        await espera(1200);
        await clicEn(page.locator('#eje-vista'));
        await sinCalculo('Armando…');
        await espera(2200);
        await sub('Desde incisal esta ventana <b>tiene socavado</b>: la carilla no se arma y queda el eje anterior<small>El tallado sin solape incisal entra por vestibular</small>');
        await camara(cm, mas([BUC, 1], [OCC, 0.35]), 34);
        await espera(900);
        await clicEn(page.locator('#eje-vista'));
        await page.locator('#aviso-eje').waitFor({ timeout: 120000 });
        await sinCalculo('Armando…');
        await espera(3200);
        await sub('Y mirando desde atrás <b>se niega</b>: no da vuelta el eje callado');
        await camara(cm, mas([BUC, -1], [OCC, 0.2]), 34);
        await espera(900);
        await clicEn(page.locator('#eje-vista'));
        await page.getByText('mira la preparación desde atrás').first().waitFor({ timeout: 5000 });
        await espera(2600);
        await camara(cm, BUC, 34);
        await sub('<b>Propuesto</b> vuelve al eje del programa');
        await clicEn(page.locator('#eje-propuesto'));
        await sinCalculo('Armando…');
        await espera(2000);
    });

    await clip('carilla-reforzar', async () => {
        await camara(cm, mas([BUC, 1], [MES, 0.8]), 34);
        await espera(800);
        if (!(await page.getByRole('button', { name: 'Confirmar paso' }).isEnabled())) {
            await sub('Si algo no aprueba, el panel dice <b>qué y por qué</b>');
            const bp = await page.locator('[data-tour="panel"]').boundingBox();
            await ir([bp.x + bp.width / 2, bp.y + bp.height - 150], 40);
            await espera(3600);
            await sub('<b>Reforzar espesor</b> empuja hacia afuera sólo lo que quedó fino');
            for (let k = 0; k < 4 && !(await page.getByRole('button', { name: 'Confirmar paso' }).isEnabled()); k++) {
                await clicEn(page.getByRole('button', { name: 'Reforzar espesor' }));
                await sinCalculo('Armando…');
                await espera(1500);
            }
        }
        await confirmar('Si todo aprueba, <b>confirmá</b>. Modelo y Enviar son iguales que en la corona');
    });
}

await navegador.close();
fs.rmSync(tmp, { recursive: true, force: true });
