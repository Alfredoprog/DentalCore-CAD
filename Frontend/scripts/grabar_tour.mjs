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
 * - HERO=<archivo.mp4> (flujo corona): un solo video para mostrar, de HERO_SEG segundos (26): margen, corona y oclusión
 *   de corrido, sin subtítulos ni los errores a propósito, acelerado; al final sólo el lienzo a pantalla completa, en
 *   «Realista», sin antagonista, con la corona girando a velocidad real (unos 8 s). La ventana entera, a 1440 de ancho.
 */
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT ?? 'playwright');
const [carpeta, verdadRuta] = process.argv.slice(2);
const HASTA = process.env.HASTA, DEPURAR = process.env.DEPURAR, DESDE = process.env.DESDE, FLUJO = process.env.FLUJO ?? 'corona';
const HERO = process.env.HERO, HERO_SEG = Number(process.env.HERO_SEG ?? 26);
let rapido = !!DESDE || !!HERO;   // hasta llegar a DESDE (o al margen, en HERO): se hace el flujo, sin grabar ni pausas
const OCC = JSON.parse(process.env.OCC), BUC = JSON.parse(process.env.BUC), GIRO = Number(process.env.GIRO ?? 0);
const verdad = JSON.parse(fs.readFileSync(verdadRuta, 'utf8'));
// En un caso de puente la verdad trae un margen por pilar: el «margen del banco» es el del primero
const margenBanco = verdad.margen_mm ?? verdad.pilares[verdad.pilares_fdi[0]].margen_mm;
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
          [data-tour="lienzo"] .bottom-3.right-3,[data-tour="lienzo"] .right-3[class*="bottom-[42px]"]{display:none}`;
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
// Chrome sin ventana resta a los cuadros del screencast el alto de una barra que no dibuja (87 px): la ventana va más
// alta que la página, para que el recorte (abajo) tenga la página entera.
{
    const { windowId } = await cdp.send('Browser.getWindowForTarget');
    await cdp.send('Browser.setWindowBounds', { windowId, bounds: { width: W, height: H + 200 } });
}
let cuadros = [], n = 0, grabando = false, saltado = 0;
/** Las esperas largas del Motor (pantalla quieta) se pasan rápido en el video: duran a lo sumo ESPERA_MAX s. */
const ESPERA_MAX = 2.5;
let tramos = [];
const aguardar = async (promesa) => { const a = Date.now() / 1000; await promesa; tramos.push([a, Date.now() / 1000]); };
const durar = (t0, t1) => {
    let d = t1 - t0;
    for (const [a, b] of tramos) {
        const solapa = Math.max(0, Math.min(t1, b) - Math.max(t0, a));
        if (solapa > 0 && b - a > ESPERA_MAX) d -= solapa * (1 - ESPERA_MAX / (b - a));
    }
    return Math.max(d, 0.001);
};
cdp.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
    const f = path.join(tmp, `c${String(n++).padStart(6, '0')}.jpg`);
    fs.writeFileSync(f, Buffer.from(data, 'base64'));
    cuadros.push({ f, t: metadata.timestamp - saltado });
    cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
});

const espera = (ms) => page.waitForTimeout(rapido ? Math.min(ms, 150) : HERO ? ms * 0.5 : ms);
const sub = (html) => (HERO ? Promise.resolve() : page.evaluate((h) => window.__subtitulo(h), html));
const rect = (sel) => page.evaluate((s) => {
    const r = document.querySelector(s).getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height };
}, sel);

/** Graba un clip: lienzo + panel derecho, recortado y a mp4. */
async function clip(nombre, cuerpo, { conPorton = false, conPasos = false } = {}) {
    if (HERO) return clipHero(nombre, cuerpo);
    if (nombre === DESDE) rapido = false;
    if (rapido) {
        try { await cuerpo(); } catch (e) {
            // la segunda línea de Playwright dice QUÉ elemento esperaba; sin ella «Timeout» no dice nada
            console.error(`${nombre} (sin grabar): ${e.message.split('\n').slice(0, 3).join(' · ')}`);
            if (DEPURAR) { fs.mkdirSync(DEPURAR, { recursive: true }); await page.screenshot({ path: path.join(DEPURAR, `${nombre}-FALLA.png`) }); }
            await navegador.close(); process.exit(1);
        }
        console.log(`${nombre}: hecho sin grabar`);
        return;
    }
    cuadros = []; tramos = [];
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: W, maxHeight: H + 200 });
    grabando = true;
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
    grabando = false;
    const fin = Date.now() / 1000 - saltado;
    const l = await rect('[data-tour="lienzo"]'), p = await rect('[data-tour="panel"]');
    const arriba = conPasos ? await rect('[data-tour="pasos"]') : l;
    // el portón vive en el panel del paso desde el 18/12: el recorte llega hasta el pie del panel (su «Confirmar»)
    const abajo = conPorton ? p : l;
    const x = Math.round(l.x) - 6, y = Math.round(arriba.y) - 6;
    const w = Math.round(p.x + p.w - l.x) + 12, h = Math.round(abajo.y + abajo.h - arriba.y) + 12;
    const lista = cuadros.map((c, i) => `file '${c.f}'\nduration ${durar(c.t, cuadros[i + 1]?.t ?? fin).toFixed(4)}`).join('\n')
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

/** HERO: un solo screencast del margen al final de la oclusión; ahí, la vista realista girando, y un mp4. */
async function clipHero(nombre, cuerpo) {
    if (nombre === 'herramientas') return;
    if (nombre === 'margen') {
        rapido = false; cuadros = []; tramos = [];
        await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: W, maxHeight: H + 200 });
        grabando = true;
    }
    try { await cuerpo(); } catch (e) {
        console.error(`${nombre}: ${e.message.split('\n').slice(0, 3).join(' · ')}`);
        if (DEPURAR) { fs.mkdirSync(DEPURAR, { recursive: true }); await page.screenshot({ path: path.join(DEPURAR, `${nombre}-FALLA.png`) }); }
        await navegador.close(); process.exit(1);
    }
    console.log(`${nombre}: ${rapido ? 'hecho sin grabar' : 'grabado'}`);
    if (nombre !== 'oclusion') return;
    // el cierre: sólo el lienzo, a pantalla completa, en «Realista», sin antagonista ni anclajes, y la corona girando
    await cdp.send('Page.stopScreencast');
    await clicEn(page.locator('#capas'));
    await clicEn(page.locator('#sombreado-realista'));
    await clicEn(page.locator('#capas'));
    await page.addStyleTag({ content: `
        .__vitrina [data-tour="lienzo"]{position:fixed!important;inset:0!important;z-index:9000!important;border-radius:0!important;margin:0!important}
        .__vitrina [data-tour="lienzo"]>:not(:first-child),.__vitrina #__cur,.__vitrina #__sub{display:none!important}` });
    await page.evaluate(() => document.documentElement.classList.add('__vitrina'));
    const ocultar = () => page.evaluate(() => {
        const w = window.__lienzoCAD.current;
        for (const o of [w.antagonista, w.anclajes, w.margen, w.medicion]) if (o) o.visible = false;
        // el yeso, gris frío: con el tono del esmalte la corona se pierde contra el modelo (sólo el color del video)
        for (const m of [w.malla?.material].flat()) if (m?.color) { m.color.set('#7d8799'); if (m.vertexColors) { m.vertexColors = false; m.needsUpdate = true; } }
    });
    const giro = (u) => { const a = -1.3 + 2.6 * (0.5 - 0.5 * Math.cos(Math.PI * u)); return mas([OCC, 0.9], [BUC, Math.cos(a)], [MES, Math.sin(a)]); };
    await ocultar(); await camara0(cm, giro(0), 36); await page.waitForTimeout(700);
    const tA = Date.now() / 1000 - saltado;
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: W, maxHeight: H + 200 });
    const PASOS = 150;
    for (let k = 0; k <= PASOS; k++) {
        const u = k / PASOS;   // arranca y frena suave, y se acerca un poco
        await ocultar();
        await camara0(cm, giro(u), 36 - 6 * u);
        await page.waitForTimeout(40);
    }
    await page.waitForTimeout(900);
    await cdp.send('Page.stopScreencast');
    const fin = Date.now() / 1000 - saltado;
    const d = cuadros.map((c, i) => durar(c.t, cuadros[i + 1]?.t ?? fin));
    const enA = cuadros.map((c) => c.t < tA);
    const durA = d.reduce((x, y, i) => x + (enA[i] ? y : 0), 0), durB = d.reduce((x, y, i) => x + (enA[i] ? 0 : y), 0);
    const f = Math.max(0.05, (HERO_SEG - durB) / durA);
    const lista = cuadros.map((c, i) => `file '${c.f}'\nduration ${(d[i] * (enA[i] ? f : 1)).toFixed(4)}`).join('\n')
        + `\nfile '${cuadros.at(-1).f}'\n`;
    fs.writeFileSync(path.join(tmp, 'lista.txt'), lista);
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(tmp, 'lista.txt'),
        '-vf', `crop=${W}:${H}:0:0,fps=30`, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-preset', 'slow',
        '-movflags', '+faststart', '-an', HERO]);
    for (const c of cuadros) fs.rmSync(c.f);
    console.log(`${HERO}: ${(fs.statSync(HERO).size / 1024).toFixed(0)} KB · trabajo ${durA.toFixed(1)} s → ${(durA * f).toFixed(1)} s (×${(1 / f).toFixed(1)}) · giro ${durB.toFixed(1)} s`);
    await navegador.close(); process.exit(0);
}

/** Un cálculo largo (minutos) no se graba: el subtítulo avisa que se adelantó y el video sigue con el resultado. */
async function sinGrabar(leyenda, hacer) {
    if (!grabando) return hacer();
    await sub(`${leyenda}<small>⏩ el video adelanta la espera</small>`);
    await espera(1800);
    await cdp.send('Page.stopScreencast');
    grabando = false;   // un sinGrabar adentro de otro sólo corre
    const t0 = Date.now() / 1000;
    try { await hacer(); } finally {
        saltado += Date.now() / 1000 - t0;
        await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: W, maxHeight: H + 200 });
        grabando = true;
        await espera(300);
    }
}

// ── La cámara y la proyección, por el gancho de desarrollo ──
const mas = (...vs) => vs.reduce((a, [v, k]) => a.map((x, i) => x + v[i] * k), [0, 0, 0]);
// El lienzo recarga la malla cuando cambia lo que muestra (modelo, troquel): se espera a que esté antes de usarla.
const conMalla = () => page.waitForFunction(() => !!window.__lienzoCAD?.current?.malla, null, { timeout: 120000 });
/** Si la malla se recarga entre la espera y el uso (después de editar el escaneo, sin pausas), reintenta: sin esto
 *  `matrixWorld` de null cortaba el flujo rápido en «margen». */
const reintentar = async (fn) => {
    for (let k = 0; ; k++) {
        await conMalla();
        try { return await fn(); } catch (e) { if (k >= 20 || !/matrixWorld|null/.test(e.message)) throw e; await page.waitForTimeout(500); }
    }
};
const camara = (...a) => reintentar(() => camara0(...a));
const camara0 = (centro, desde, dist) => page.evaluate(([c, d, k]) => {
    const w = window.__lienzoCAD.current, V = w.centro.constructor;
    const t = new V(...c).applyMatrix4(w.malla.matrixWorld);
    w.orbita.target.copy(t);
    w.camara.position.copy(t).add(new V(...d).normalize().multiplyScalar(k));
    // sin amortiguación por un cuadro: si no, lo que quedó de un giro anterior sigue moviendo la cámara después
    const amortigua = w.orbita.enableDamping; w.orbita.enableDamping = false; w.orbita.update(); w.orbita.enableDamping = amortigua;
}, [centro, desde, dist]);
const pantalla = (pts) => reintentar(() => pantalla0(pts));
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
/** De qué lado de la pieza se ve el margen: el marco no dice de qué lado está la cara oclusal. Se prueba ANTES del clip
 *  (si no, el video muestra la cámara mirando la base del escaneo). Devuelve hacia dónde queda «arriba». */
const ladoOclusal = async (M, c, occ, x, dist = 40) => {
    let mejor = null;
    for (const sg of [1, -1]) {
        const arriba = occ.map((v) => sg * v);
        await camara(c, mas([arriba, 1], [x, 0.12]), dist); await espera(700);
        const n = (await visibles(M)).filter(Boolean).length;
        console.error(`margen visible desde ${sg > 0 ? '+' : '−'}oclusal: ${n}/${M.length}`);
        if (!mejor || n > mejor.n) mejor = { arriba, n };
    }
    if (mejor.n < M.length * 0.6) throw new Error(`el margen no se ve: ${mejor.n}/${M.length}`);
    return mejor.arriba;
};
/** Con la cámara sobre la cara oclusal, N anclajes repartidos entre los puntos del margen que se ven. */
const marcarMargen = async (M, c, arriba, x, N, dist = 40) => {
    await camara(c, mas([arriba, 1], [x, 0.12]), dist); await espera(700);
    const ok = await visibles(M), idx = M.map((_, i) => i).filter((i) => ok[i]);
    for (const p of await pantalla(Array.from({ length: N }, (_, k) => M[idx[Math.floor(k * idx.length / N)]]))) { await clic(p); await espera(440); }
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
/** Lleva el cursor a un elemento del panel y espera. */
const señalar = async (loc, ms = 1800) => {
    await loc.scrollIntoViewIfNeeded();
    const b = await loc.boundingBox();
    await ir([b.x + b.width / 2, b.y + b.height / 2], 26);
    await espera(ms);
};

const cm = margenBanco.reduce((a, p) => a.map((x, i) => x + p[i] / margenBanco.length), [0, 0, 0]);
const MES = [OCC[1] * BUC[2] - OCC[2] * BUC[1], OCC[2] * BUC[0] - OCC[0] * BUC[2], OCC[0] * BUC[1] - OCC[1] * BUC[0]];

await page.goto('http://localhost:5281/');
await page.getByText('Arrastrá acá los archivos del caso').waitFor();
await espera(800);

if (FLUJO === 'carilla') await flujoCarilla(); else if (FLUJO === 'puente') await flujoPuente(); else if (FLUJO === 'incrustacion') await flujoIncrustacion(); else if (FLUJO === 'perno') await flujoPerno(); else if (FLUJO === 'telescopica') await flujoTelescopica(); else if (FLUJO === 'anclaje') await flujoAnclaje(); else {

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

// ═══ 2b. LAS HERRAMIENTAS DE LA VISTA (regla, corte, editar la malla) ═══
await clip('herramientas', async () => {
    await camara(cm, mas([OCC, 1], [BUC, 0.5]), 60);
    await espera(800);
    await sub('Tres herramientas sirven en cualquier paso. La <b>regla</b>: clic en dos puntos y mide la distancia');
    await clicEn(page.locator('#herr-medir'));
    const dot = (p) => p.reduce((a, x, i) => a + (x - cm[i]) * MES[i], 0);
    const orden = [...margenBanco].sort((p, q) => dot(p) - dot(q));
    const [pa, pb] = await pantalla([orden[0], orden.at(-1)]);
    await clic(pa); await espera(700); await clic(pb);
    await sub('El ancho del diente tallado, en mm<small>Con un tercer clic mide también el ángulo en el punto del medio</small>');
    await espera(3200);
    await clicEn(page.locator('#herr-medir'));
    await espera(600);
    await sub('El <b>corte</b>: un plano que deja ver adentro<small>Sólo cambia la vista: no modifica nada del escaneo</small>');
    await camara(cm, mas([BUC, 1], [OCC, 0.2]), 55);
    await clicEn(page.locator('#herr-corte'));
    await espera(1200);
    const r = await page.locator('#corte-profundidad').boundingBox();
    const yR = r.y + r.height / 2;
    await arrastrar([r.x + r.width / 2, yR], [[r.x + r.width * 0.25, yR, 40], [r.x + r.width * 0.7, yR, 60], [r.x + r.width * 0.5, yR, 40]]);
    await sub('Arrastrá la <b>profundidad</b> para pasar el plano por el diente');
    await espera(2400);
    await clicEn(page.locator('#herr-corte'));
    await espera(600);
    await sub('<b>Editar la malla</b>: para limpiar restos del escaneo (encía de más, migas, mejilla)');
    await camara(cm, mas([OCC, 1], [BUC, 0.6]), 60);
    await clicEn(page.locator('#herr-editar'));
    await espera(1400);
    await sub('Con <b>Polígono</b>: un clic por punto y <b>doble clic</b> para cerrar');
    const enc = (m, v) => mas([cm, 1], [BUC, 7 + v], [MES, m], [OCC, -2]);
    const poli = await pantalla([enc(-3, 0), enc(3, 0), enc(3, 3), enc(-3, 3)]);
    for (const p of poli.slice(0, -1)) { await clic(p); await espera(500); }
    await ir(poli.at(-1)); await espera(200); await page.mouse.dblclick(...poli.at(-1)); await espera(1400);
    await sub('Queda marcado lo de adentro. <b>Borrar</b>, <b>Quedarse</b> con eso o <b>Separar</b>lo a otra malla');
    const m = await page.locator('#editar-marcadas').boundingBox();
    await ir([m.x + m.width / 2, m.y + m.height / 2], 30);
    await espera(2400);
    await clicEn(page.locator('#editar-borrar'));
    await page.locator('#editar-deshacer:not([disabled])').waitFor({ timeout: 120000 });
    await espera(1800);
    await sub('¿Te equivocaste? <b>Deshacer</b> lo devuelve');
    await clicEn(page.locator('#editar-deshacer'));
    await page.locator('#editar-resultado').waitFor({ timeout: 120000 });
    await espera(1800);
    await clicEn(page.locator('#herr-editar'));
    await espera(800);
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
    // un error a propósito: un clic sobre la encía, y deshacer (no en HERO)
    if (!HERO) {
    const encia = margenBanco[Math.floor(margenBanco.length * 0.62)].map((x, i) => x + (x - cm[i]) * 0.9);
    const [pe] = await pantalla([encia]);
    await sub('Un clic <b>sobre la encía</b> está mal: el margen va en el diente');
    await clic(pe);
    await espera(1600);
    await sub('Con <b>deshacer</b> sacás el último anclaje');
    // (sin pausas, el clic sobre la encía puede caer antes de que la vista termine de moverse y no poner anclaje)
    const deshacer = page.locator('button[title="Deshacer el último anclaje"]');
    // (y si el programa ya lo sacó solo, el botón queda gris: no se espera)
    if (await deshacer.isEnabled()) await deshacer.click({ timeout: 3000 }).catch(() => {});
    await espera(1300);
    }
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
    const forma = page.locator('#corona-forma');
    await sub('Y la <b>forma</b>: nueve juegos de dientes de biblioteca<small>al lado, el ancho y el alto del 11 de cada una · probá y quedate con la que mejor siga a los vecinos</small>');
    await clicEn(forma);
    await forma.selectOption({ index: 2 });
    await sinCalculo('colocando…');
    await espera(2600);
    const b = await page.locator('[data-tour="lienzo"] input[type=range]').boundingBox();
    const xDe = (g) => b.x + 8 + (g / 355) * (b.width - 16), yR = b.y + b.height / 2;
    const malo = HERO ? 0 : (GIRO + 90) % 360;
    if (!HERO) {
    await sub('Con <b>Giro</b> orientás la corona: la cara vestibular hacia afuera');
    await arrastrar([xDe(0), yR], [[xDe(malo), yR, 30]]);
    await sinCalculo('colocando…');
    await sub('Así está <b>mal girada</b>: las cúspides y el ancho no siguen a los vecinos');
    await espera(2800);
    }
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
    if (!HERO) await confirmar('Si no hay avisos, <b>confirmá</b>');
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

// ═══ 6b. LA ESTRUCTURA PARA ESTRATIFICAR: REDUCIDA Y COFIA ═══
await clip('solido-estructura', async () => {
    await camara(cm, mas([BUC, 1], [OCC, 0.6]), 34);
    await sub('Si la corona se va a <b>estratificar</b>, se fresa sólo la estructura<small>Zirconio o metal abajo; la cerámica de recubrimiento se pone a mano encima</small>');
    await espera(3200);
    await sub('En <b>Estructura</b> elegí <b>Reducida</b>: la misma corona, achicada lo que va a ocupar la cerámica');
    await clicEn(page.locator('#estructura-reducida'));
    await espera(1400);
    await sub('Cuánto lugar le dejás a la cerámica, <b>con su fuente</b><small>Lo dice el fabricante de la cerámica de recubrimiento</small>');
    await escribir(page.locator('#estructura-fuente'), DEMO);
    await sub('Tocá <b>Generar sólido</b>');
    await clicEn(page.getByRole('button', { name: 'Generar sólido' }));
    await sinCalculo('Armando…');
    await espera(1200);
    await sub('El programa <b>mide el lugar que quedó para la cerámica</b><small>La estructura nunca baja del espesor mínimo del material: ahí la cerámica queda más fina</small>');
    const medida = page.locator('#estructura-capa-medida');
    await medida.waitFor({ timeout: 60000 });       // si el Motor no la midió, el clip falla: no se graba sin el número
    await medida.scrollIntoViewIfNeeded();
    const bm = await medida.boundingBox();
    await ir([bm.x + bm.width / 2, bm.y + 8], 30);
    await espera(3600);
    await camara(cm, mas([OCC, 1], [BUC, 0.4]), 34);
    await espera(2000);
    await sub('<b>Cofia</b>: una cáscara pareja del espesor mínimo; toda la forma la da la cerámica');
    await clicEn(page.locator('#estructura-cofia'));
    await clicEn(page.getByRole('button', { name: 'Generar sólido' }));
    await sinCalculo('Armando…');
    await camara(cm, mas([BUC, 1], [OCC, 0.6]), 34);
    await espera(3600);
});
// lo que sigue se graba sobre la corona anatómica, como antes
await page.locator('#estructura-anatomica').click();
await page.getByRole('button', { name: 'Generar sólido' }).click();
await sinCalculo('Armando…');

// ═══ 6c. EL PROVISORIO CÁSCARA (sólo con PROVISORIO=1, sobre un caso con el diente SIN tallar) ═══
if (process.env.PROVISORIO) {
    await clip('solido-provisorio', async () => {
        await camara(cm, mas([BUC, 1], [OCC, 0.6]), 34);
        await sub('El diente todavía <b>no está tallado</b>: el provisorio se hace antes, como una <b>cáscara</b><small>En el sillón se talla el diente y la cáscara se rebasa encima</small>');
        await espera(3200);
        await sub('Tildá <b>Diente sin tallar</b>: el programa talla el diente en la computadora');
        await clicEn(page.locator('#provisorio-activo'));
        await espera(1200);
        await sub('Por afuera, <b>Copiar el diente sano</b>: el provisorio tiene la forma del diente de hoy<small>O «La corona diseñada», si cambia la forma</small>');
        await señalar(page.locator('#provisorio-copiar'), 2600);
        await sub('Las <b>reducciones</b> de la preparación que vas a hacer, <b>con su fuente</b><small>axial, oclusal y convergencia: las del protocolo que uses</small>');
        await señalar(page.locator('#provisorio-axial'), 1600);
        await escribir(page.locator('#provisorio-fuente'), DEMO);
        await sub('Tocá <b>Generar sólido</b>');
        await clicEn(page.getByRole('button', { name: 'Generar sólido' }));
        await sinCalculo('Armando…');
        const medido = page.locator('#provisorio-medido');
        await medido.waitFor({ timeout: 120000 });
        await medido.scrollIntoViewIfNeeded();
        await sub('El programa <b>mide la reducción que talló</b>; la cáscara por adentro sigue esa preparación');
        await señalar(medido, 3400);
        await camara(cm, mas([OCC, 1], [BUC, 0.3]), 34);
        await sub('Por adentro, el <b>muñón tallado en la computadora</b>; por afuera, el diente sano<small>La pared queda del grueso de la reducción</small>');
        await espera(3400);
        await sub('La arcada tallada se baja como <b>guía para tallar</b> en la boca');
        await señalar(page.locator('#provisorio-stl'), 2600);
    });
    await page.locator('#provisorio-activo').click();
}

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

// ═══════════════ PUENTE ═══════════════
// Sobre un caso de puente del banco (verdad con `pilares`, `pilares_fdi` y `hueco`): cada pilar es una corona; el primero
// se graba entero, el segundo se adelanta, y al final «Armar puente».
async function flujoPuente() {
    const [p1, p2] = verdad.pilares_fdi.map(String);
    const ejes = (f) => { const R = verdad.pilares[f].marco_mundo_a_pieza; return { occ: R[2].slice(0, 3), buc: R[0].slice(0, 3) }; };
    const centroDe = (M) => M.reduce((a, p) => a.map((x, i) => x + p[i] / M.length), [0, 0, 0]);
    const hueco = verdad.hueco.centro, { occ, buc } = ejes(p1);
    const paso = async (t) => { await clicEn(page.locator('button.levita').filter({ hasText: new RegExp(`${t}$`) }).first()); await espera(900); };

    async function margen(f) {
        const M = verdad.pilares[f].margen_mm, e = ejes(f), c = centroDe(M);
        const vaciar = page.locator('button[title="Vaciar y empezar el margen de nuevo"]');
        if (await vaciar.isEnabled().catch(() => false)) { await clicEn(vaciar); await espera(500); }
        for (const s of [1, -1]) {
            await camara(c, e.occ.map((x, i) => s * x + 0.12 * e.buc[i]), 46); await espera(700);
            const ok = await visibles(M), idx = M.map((_, i) => i).filter((i) => ok[i]);
            if (idx.length >= M.length * 0.6) {
                for (const p of await pantalla(Array.from({ length: 8 }, (_, k) => M[idx[Math.floor(k * idx.length / 8)]]))) { await clic(p); await espera(500); }
                await sinCalculo('calculando…'); await espera(1500);
                return;
            }
        }
        throw new Error(`margen del ${f} no visible`);
    }
    async function corona(f) {
        await sinCalculo('colocando…');
        const sel = page.locator('[data-tour="lienzo"] select').first();
        await clicEn(sel); await sel.selectOption(f);
        await espera(1500); await sinCalculo('colocando…');
        await page.locator('#confirmar-giro').waitFor({ timeout: 240000 });
        await clicEn(page.locator('#confirmar-giro'));
        await espera(1200); await sinCalculo('colocando…');
    }
    async function oclusion(leyenda) {
        await escribir(page.locator('#ocl-antagonista_um'), 0);
        await escribir(page.locator('#ocl-vecino_um'), 0);
        await escribir(page.locator('#ocl-entrada_um'), 50);
        await escribir(page.locator('#ocl-fuente'), DEMO);
        await clicEn(page.getByRole('button', { name: 'Ajustar contactos' }));
        await sinGrabar(leyenda, () => sinCalculo('Ajustando…'));
    }
    async function guardarPilar() {
        await clicEn(page.locator('#tipo-corona')); await espera(800);
        // una zirconia: el disilicato de litio no admite un puente que llegue al primer molar, y el panel lo rechaza
        await page.locator('#mat-fabricante').selectOption({ label: 'Zirconia — IPS e.max ZirCAD Prime (anatómica)' });
        await page.locator('#puente-guardar:not([disabled])').waitFor({ timeout: 60000 });
        await clicEn(page.locator('#puente-guardar'));
        await espera(2200);
    }

    // el caso, sin grabar: ya lo muestra «Subir los archivos»
    await page.keyboard.press('Escape');
    await page.locator('input[type=file]:not([webkitdirectory])').first()
        .setInputFiles(['arcada_superior_preparada.stl', 'arcada_inferior.stl'].map((f) => path.join(carpeta, f)));
    await page.getByText('arcada_superior_preparada.stl').waitFor({ timeout: 180000 });
    await page.getByText('arcada_superior_preparada.stl').click();
    await page.getByText(/triángulos ·/).waitFor({ state: 'attached', timeout: 180000 });
    await espera(1500);
    await confirmar();

    await clip('puente-pilares', async () => {
        await camara(hueco, mas([occ, 1], [buc, 0.35]), 75);
        await sub(`Un <b>puente</b>: falta el ${verdad.ponticos.join(', ')} y se apoya en los dientes tallados de los costados, los <b>pilares</b>`);
        const [ph] = await pantalla([hueco]);
        await ir(ph, 30);
        for (let a = 0; a < 6.3; a += 0.4) await page.mouse.move(ph[0] + 60 * Math.cos(a), ph[1] + 45 * Math.sin(a));
        await espera(2200);
        await sub(`Cada pilar se diseña <b>como una corona</b>. Primero el ${p1}: su <b>margen</b>`);
        await margen(p1);
        await confirmar(`Margen del ${p1} cerrado: <b>confirmá</b>`);
        await sub(`En <b>Pieza</b>, el número del pilar: <b>${p1}</b><small>Los pónticos no se eligen: los agrega el programa al armar el puente</small>`);
        await corona(p1);
        await confirmar('Giro confirmado: <b>confirmá</b> el paso');
        await sub('Los <b>contactos</b>, con sus valores y de dónde salen');
        await oclusion('<b>Ajustar contactos</b>');
        await confirmar('<b>Confirmá</b> la oclusión');
        await sub('En «Sólido», el material<small>que admita un puente de este largo: si no, el panel lo rechaza citando al fabricante</small>');
        await guardarPilar();
        await sub(`…<b>Guardar el ${p1} como pilar</b>: queda en la lista del puente`);
        await ir([W - 220, H / 2], 40);
        await espera(3000);
        await sinGrabar(`El <b>${p2}</b> se hace igual: Margen → Corona → Oclusión → Guardar como pilar`, async () => {
            await paso('Margen'); await margen(p2); await confirmar();
            await corona(p2); await confirmar();
            await oclusion(''); await confirmar();
            await guardarPilar();
        });
        await sub(`Los dos pilares guardados: <b>${p1}</b> y <b>${p2}</b>. El panel dice si el plan del puente aprueba`);
        const pl = await page.locator('#puente-plan').boundingBox();
        await ir([pl.x + pl.width / 2, pl.y + pl.height / 2], 40);
        await espera(3600);
    });

    await clip('puente-armar', async () => {
        await sub('El <b>conector</b> (la unión entre dos piezas) es lo que más se rompe: su área mínima la da el fabricante');
        await page.locator('#puente-area').scrollIntoViewIfNeeded();
        const a = await page.locator('#puente-area').boundingBox();
        await ir([a.x + a.width / 2, a.y + a.height / 2], 40);
        await espera(3200);
        if (!(await page.locator('#puente-area-fuente').inputValue())) await escribir(page.locator('#puente-area-fuente'), DEMO);
        await sub('Con el material del fabricante se carga solo, <b>con su fuente</b>; si no, se escribe');
        const af = await page.locator('#puente-area-fuente').boundingBox();
        await ir([af.x + af.width / 2, af.y + af.height / 2], 30);
        await espera(2600);
        for (const [id, v] of [['#mat-espaciador_um', 60], ['#mat-margen_um', 20], ['#mat-rampa_mm', 1], ['#mat-fresa_mm', 0]]) await escribir(page.locator(id), v);
        await escribir(page.locator('#mat-fuente'), DEMO);
        await clicEn(page.locator('#puente-armar'));
        await sinGrabar('<b>Armar puente</b>: agrega el póntico, une con conectores y mide el puente entero', () =>
            page.waitForFunction(() => { const x = document.querySelector('#puente-armar'); return x && !x.disabled; }, null, { timeout: 590000, polling: 2000 }));
        await espera(1200);
        await sub('La lista dice <b>cada etapa</b> con ✓ o ✗ y su detalle');
        await page.locator('#puente-pasos').scrollIntoViewIfNeeded();
        const ps = await page.locator('#puente-pasos').boundingBox();
        await ir([ps.x + ps.width / 2, ps.y + 12], 40);
        await ir([ps.x + ps.width / 2, ps.y + ps.height - 8], 60);
        await espera(2400);
        await sub('Girá y mirá el puente entero: pilares, póntico y <b>conectores</b>');
        await camara(hueco, mas([buc, 1], [occ, 0.3]), 60);
        await espera(2600);
        await camara(hueco, mas([occ, 1], [buc, 0.2]), 55);
        await espera(2600);
        await sub('El panel de la derecha ahora mide <b>el puente</b>; «Confirmar» lo confirma a él');
        await ir([W - 200, H / 2 - 60], 40);
        await espera(3000);
    });

    await clip('puente-troqueles', async () => {
        await sinGrabar('<b>Confirmá</b> el puente y armá el <b>modelo</b> como en una corona', async () => {
            await confirmar();
            await escribir(page.locator('#mod-altura_total_mm'), 32);
            await escribir(page.locator('#mod-altura_minima_base_mm'), 2);
            await escribir(page.locator('#mod-fuente'), DEMO);
            await clicEn(page.locator('#mod-armar'));
            await sinCalculo('Armando…');
        });
        await sub('En un puente, <b>cada pilar lleva su troquel</b><small>el laboratorio los saca del modelo por separado</small>');
        await camara(hueco, mas([occ, 1], [buc, 0.3]), 75);
        await espera(2400);
        for (const [i, f] of [p1, p2].entries()) {
            const M = verdad.pilares[f].margen_mm, c = centroDe(M), e = ejes(f);
            await camara(c, mas([e.occ, 1], [e.buc, 0.12]), 46);
            await espera(900);
            if (i === 0) {
                await sub(`Tocá <b>Marcar el contorno</b> y hacé clics alrededor del <b>${f}</b>, por debajo del margen`);
                await clicEn(page.locator('#tq-marcar'));
            } else await sub(`Ahora el contorno del <b>${f}</b>`);
            const con = Array.from({ length: 8 }, (_, k) => M[Math.floor(k * M.length / 8)].map((x, j) => x + (x - c[j]) * 0.35));
            for (const q of await pantalla(con)) { await clic(q); await espera(420); }
            await escribir(page.locator('#tq-fdi'), f);
            if (i === 0) {
                await sub(`En <b>Pieza</b>, su número (${f}), y <b>Marcar otro troquel</b><small>así se llama el archivo y el laboratorio sabe dónde va</small>`);
                await clicEn(page.locator('#tq-otro'));
                await espera(1400);
            }
        }
        await escribir(page.locator('#tq-holgura_mm'), 0.6);
        await escribir(page.locator('#tq-fuente'), DEMO);
        await sub(`Holgura y fuente, y <b>Cortar</b>: salen los dos, el ${p1} y el ${p2}`);
        await clicEn(page.locator('#tq-cortar'));
        await sinGrabar('Cortando los dos troqueles…', () => sinCalculo('Cortando…'));
        await camara(hueco, mas([buc, 1], [occ, 0.3]), 70);
        await espera(2600);
        await clicEn(page.locator('#tq-separar'));
        await sub('<b>Sacar el troquel</b> los levanta en la vista, para ver sus paredes');
        await espera(3800);
        await clicEn(page.locator('#tq-separar'));
        await espera(1000);
    });
}

// ═══════════════ INCRUSTACIÓN ═══════════════
// Una Clase I tallada por `Motor/incrustacion_virtual.py` sobre un escaneo real (el banco no tiene incrustaciones
// escaneadas): el margen es el borde de la cavidad, todo sobre la cara oclusal.
async function flujoIncrustacion() {
    const M = verdad.margen_mm, R = verdad.marco_mundo_a_pieza;
    const occ = R[2].slice(0, 3), x = R[0].slice(0, 3);
    const c = M.reduce((a, p) => a.map((v, i) => v + p[i] / M.length), [0, 0, 0]);
    await page.keyboard.press('Escape');
    await page.locator('input[type=file]:not([webkitdirectory])').first()
        .setInputFiles(['arcada_superior_preparada.stl', 'arcada_inferior.stl'].map((f) => path.join(carpeta, f)));
    await page.getByText('arcada_superior_preparada.stl').waitFor({ timeout: 180000 });
    await page.getByText('arcada_superior_preparada.stl').click();
    await page.getByText(/triángulos ·/).waitFor({ state: 'attached', timeout: 180000 });
    await espera(1500);
    await confirmar();

    await clip('incrustacion-margen', async () => {
        await camara(c, mas([occ, 1], [x, 0.5]), 60);
        await sub('Una <b>incrustación</b>: el diente conserva su forma y tiene una <b>cavidad</b> tallada<small>Clase I, tallada por el programa sobre un escaneo real, con las medidas de un estudio publicado</small>');
        await espera(2600);
        await sub('Arriba, elegí <b>Incrustación</b>: el programa sabe que el margen es el borde de una cavidad');
        const bi = await page.locator('#disenar-incrustacion').boundingBox();
        await ir([bi.x + bi.width / 2, bi.y + bi.height / 2], 30);
        await espera(700);
        await page.locator('#disenar-incrustacion').click();
        await espera(1800);
        await camara(c, mas([occ, 1], [x, 0.15]), 30);
        await sub('El margen es el <b>borde de la cavidad</b>: donde termina la pared tallada y empieza el diente sano');
        const [pc] = await pantalla([c]);
        await ir(pc, 30);
        for (let a = 0; a < 6.3; a += 0.35) await page.mouse.move(pc[0] + 70 * Math.cos(a), pc[1] + 40 * Math.sin(a));
        await espera(1200);
        await sub('Clics sobre ese borde, dando la vuelta a la cavidad<small>acá el margen pasa por la cara oclusal, no por el cuello del diente</small>');
        const N = 10;
        for (const p of await pantalla(Array.from({ length: N }, (_, k) => M[Math.floor(k * M.length / N)]))) { await clic(p); await espera(520); }
        await sinCalculo('calculando…');
        await espera(1500);
        await sub('El programa cierra la curva siguiendo el borde; girá para revisarla');
        await camara(c, mas([occ, 1], [x, 0.6]), 34);
        await espera(2400);
        await camara(c, mas([occ, 1], [x, -0.6]), 34);
        await espera(2400);
        await confirmar('Si sigue el borde en toda la vuelta, <b>confirmá</b>');
    });
}

// ═══════════════ PERNO MUÑÓN ═══════════════
// Un escaneo real con la cámara pulpar abierta (ProsthoObjects3D, preparación para endocorona; CC BY 4.0): el escáner
// intraoral no llega a un conducto desobturado, así que acá el perno llena la cámara. La verdad trae el margen (el
// borde de la preparación) y el marco de la pieza.
async function flujoPerno() {
    const M = verdad.margen_mm, R = verdad.marco_mundo_a_pieza;
    const occ = R[2].slice(0, 3), x = R[0].slice(0, 3);
    const c = M.reduce((a, p) => a.map((v, i) => v + p[i] / M.length), [0, 0, 0]);
    await page.keyboard.press('Escape');
    await page.locator('input[type=file]:not([webkitdirectory])').first().setInputFiles([path.join(carpeta, verdad.archivo)]);
    await page.getByText(verdad.archivo).waitFor({ timeout: 180000 });
    await page.getByText(verdad.archivo).click();
    await page.getByText(/triángulos ·/).waitFor({ state: 'attached', timeout: 300000 });
    await espera(1500);
    await confirmar();

    const arriba = await ladoOclusal(M, c, occ, x, 32);

    await clip('perno-munon', async () => {
        await camara(c, mas([arriba, 1], [x, 0.5]), 55);
        await sub('Un diente con <b>tratamiento de conducto</b> al que le queda poca corona<small>Escaneo real de un banco público: la cámara pulpar abierta</small>');
        await espera(3000);
        await sub('Arriba, elegí <b>Perno muñón</b>: no lleva corona de biblioteca ni ajuste de contactos');
        await clicEn(page.locator('#disenar-perno'));
        await espera(1600);
        await sub('El <b>margen</b>: el borde de la preparación, donde va a terminar la corona');
        await marcarMargen(M, c, arriba, x, 10, 32);
        await aguardar(sinCalculo('calculando…'));
        await espera(1200);
        await confirmar('Si sigue el borde en toda la vuelta, <b>confirmá</b>');
        await sub('En <b>Sólido</b>, el perno muñón: el perno llena el conducto y el muñón arma la preparación arriba<small>Acá el escaneo llega a la cámara pulpar; con un conducto escaneado (del modelo o de la impresión), el perno entra en él</small>');
        await clicEn(page.locator('[data-tour="pasos"] button', { hasText: 'Sólido' }));
        await espera(2600);
        await sub('El <b>cemento</b> y el <b>muñón</b>: alto desde el margen, convergencia y cuánto se retira del margen<small>Cada valor con su fuente: sin ella no se diseña</small>');
        await señalar(page.locator('#perno-alto'), 1800);
        await escribir(page.locator('#perno-fuente-cemento'), DEMO);
        await escribir(page.locator('#perno-fuente-munon'), DEMO);
        await sub('Los <b>criterios</b> que se controlan: la férula mínima y el sellado apical<small>Si tenés la radiografía, el largo de la raíz desde el margen hasta el ápice</small>');
        await escribir(page.locator('#perno-fuente-criterios'), DEMO);
        await sub('Tocá <b>Armar perno muñón</b>');
        await clicEn(page.locator('#perno-armar'));
        await aguardar((async () => { await sinCalculo('Armando el perno muñón…'); await page.locator('#perno-medido').waitFor({ timeout: 600000 }); })());
        await espera(800);
        await sub('El programa <b>mide la pieza</b>: largo y diámetro del perno, el muñón, el cemento real<small>Y la <b>férula</b>: cuánto diente sano queda arriba del margen, cada 10° alrededor</small>');
        await señalar(page.locator('#perno-medido'), 3600);
        await camara(c, mas([arriba, 0.5], [x, 1]), 32);
        await sub('Una sola pieza: el perno abajo, el muñón arriba; la corona se diseña después sobre el muñón');
        await espera(3200);
        await camara(c, mas([arriba, 0.5], [x, -1]), 32);
        await espera(2600);
        await sub('Se baja como <b>STL</b> para colar o fresar');
        await señalar(page.locator('#perno-stl'), 2400);
    });
}

// ═══════════════ CORONA TELESCÓPICA ═══════════════
// Un pilar del banco (figshare 26965903, CC BY 4.0; el 16 del caso 012, tallado por el programa): la verdad trae su
// margen y su marco. La primaria y la secundaria se arman durante la grabación.
/** El anclaje de bola, en una corona del 16 junto al hueco del 15 (el caso 012 de la telescópica, tallado por el programa).
 *  La verdad trae también `antagonista`: la corona se coloca contra la arcada de enfrente. */
async function flujoAnclaje() {
    const M = verdad.margen_mm, R = verdad.marco_mundo_a_pieza;
    const occ = R[2].slice(0, 3), x = R[0].slice(0, 3);
    const c = M.reduce((a, p) => a.map((v, i) => v + p[i] / M.length), [0, 0, 0]);
    await page.keyboard.press('Escape');
    await page.locator('input[type=file]:not([webkitdirectory])').first().setInputFiles([path.join(carpeta, verdad.archivo), path.join(carpeta, verdad.antagonista)]);
    await page.getByText(verdad.archivo).waitFor({ timeout: 180000 });
    await page.getByText(verdad.archivo).click();
    await page.getByText(/triángulos ·/).waitFor({ state: 'attached', timeout: 300000 });
    await espera(1500);
    await confirmar();
    const arriba = await ladoOclusal(M, c, occ, x, 40);
    // la corona y su sólido, sin pausas (fuera de un clip no se graba): el video es el anclaje
    rapido = true;
    let paso = 'margen';
    const foto = async () => { if (DEPURAR) { fs.mkdirSync(DEPURAR, { recursive: true }); await page.screenshot({ path: path.join(DEPURAR, `anclaje-prep-${paso}.png`) }); } };
    try {
    await marcarMargen(M, c, arriba, x, 12);
    await sinCalculo('calculando…');
    await confirmar();
    paso = 'pieza';
    await sinCalculo('colocando…');
    await page.locator('[data-tour="lienzo"] select').first().selectOption('16');
    await sinCalculo('colocando…');
    await page.locator('[data-tour="lienzo"]').getByRole('button', { name: 'Confirmar', exact: true }).click();   // el giro propuesto
    await sinCalculo('colocando…');
    await confirmar();
    paso = 'oclusion';
    await page.locator('#ocl-antagonista_um').fill('0');
    await page.locator('#ocl-vecino_um').fill('0');
    await page.locator('#ocl-entrada_um').fill('50');
    await page.locator('#ocl-fuente').fill(DEMO);
    await page.locator('#ocl-sin-vecino').selectOption('mesial');                // el hueco del 15
    await page.getByRole('button', { name: 'Ajustar contactos' }).click();
    await sinCalculo('Ajustando…');
    await confirmar();
    paso = 'solido';
    await page.locator('[data-tour="pasos"] button', { hasText: 'Sólido' }).click();
    await espera(1500);
    await page.locator('#tipo-corona').click();
    await page.locator('#mat-preset').selectOption({ index: 1 });
    await page.locator('#mat-fuente').fill(DEMO);
    await page.locator('#mat-fuente-espesor').fill(DEMO);
    await page.getByRole('button', { name: 'Generar sólido' }).click();
    await sinCalculo('Armando…');
    } catch (e) { await foto(); throw e; }
    rapido = false;

    await clip('anclaje', async () => {
        await camara(c, mas([arriba, 0.7], [x, 1]), 45);
        await sub('Una <b>corona del 16</b> junto al hueco del 15, para una prótesis removible<small>Caso de un banco público de escaneos, tallado por el programa</small>');
        await espera(3000);
        await sub('Para <b>retener la removible</b> desde la corona: una bola sobre un cuello, en la cara que da al hueco');
        await señalar(page.locator('#anclaje'), 2200);
        await sub('El <b>lado</b>: el hueco del 15 queda hacia <b>mesial</b> del 16');
        await clicEn(page.locator('#anclaje-mesial'));
        await sub('Las medidas son las del <b>sistema</b> que uses: altura de la bola, diámetros, largo del cuello y lo que tiene que quedar libre sobre el reborde<small>' + DEMO + '</small>');
        for (const [k, v] of [['alto', '3,5'], ['bola', '2,2'], ['cuello', '1,4'], ['largo', '2,5'], ['separacion', '1']]) await escribir(page.locator(`#anclaje-${k}`), v);
        await escribir(page.locator('#anclaje-fuente'), DEMO);
        await sub('Tocá <b>Poner el anclaje</b>');
        await clicEn(page.locator('#anclaje-armar'));
        await aguardar(page.locator('#anclaje-medido').waitFor({ timeout: 300000 }));
        await espera(800);
        await camara(c, mas([x, 1], [arriba, 0.5]), 32);
        await sub('El programa <b>mide</b>: la retención (cuánto sobresale la bola del cuello), lo libre sobre el reborde y hasta el antagonista');
        await señalar(page.locator('#anclaje-medido'), 3800);
        if (await page.getByText('El anclaje aprueba').count()) {
            await sub('Corona y anclaje salen <b>en una sola pieza</b>: se baja el STL<small>la matriz va en la removible; no se copia la de ningún fabricante</small>');
            await señalar(page.locator('#anclaje-stl'), 2400);
        } else {
            await sub('Acá <b>no aprueba</b>: la bola se mete en el reborde, y subirla la lleva contra el antagonista<small>entre los dos no hay alto para este anclaje: el programa lo dice, y se elige otro sistema u otro plan</small>');
            await espera(5200);
        }
    });
}

async function flujoTelescopica() {
    const M = verdad.margen_mm, R = verdad.marco_mundo_a_pieza;
    const occ = R[2].slice(0, 3), x = R[0].slice(0, 3);
    const c = M.reduce((a, p) => a.map((v, i) => v + p[i] / M.length), [0, 0, 0]);
    await page.keyboard.press('Escape');
    await page.locator('input[type=file]:not([webkitdirectory])').first().setInputFiles([path.join(carpeta, verdad.archivo)]);
    await page.getByText(verdad.archivo).waitFor({ timeout: 180000 });
    await page.getByText(verdad.archivo).click();
    await page.getByText(/triángulos ·/).waitFor({ state: 'attached', timeout: 300000 });
    await espera(1500);
    await confirmar();

    const arriba = await ladoOclusal(M, c, occ, x, 40);

    await clip('telescopica', async () => {
        await camara(c, mas([arriba, 1], [x, 0.5]), 60);
        await sub('Un pilar para una <b>prótesis removible</b>: el 16 tallado<small>Caso de un banco público de escaneos, tallado por el programa</small>');
        await espera(2800);
        await sub('Arriba, elegí <b>Telescópica</b>: dos coronas, una dentro de la otra');
        await clicEn(page.locator('#disenar-telescopica'));
        await espera(1600);
        await sub('El <b>margen</b>: donde termina la preparación');
        await marcarMargen(M, c, arriba, x, 12);
        await aguardar(sinCalculo('calculando…'));
        await espera(1000);
        await confirmar('Si sigue el borde en toda la vuelta, <b>confirmá</b>');
        await clicEn(page.locator('[data-tour="pasos"] button', { hasText: 'Sólido' }));
        await espera(2000);
        await sub('La <b>primaria</b> se cementa en el diente: abajo un <b>collar</b> que sigue el diente, arriba una <b>pared fresada</b> que converge apenas<small>El hombro es el escalón donde va a terminar la secundaria</small>');
        await señalar(page.locator('#tele-conic'), 2400);
        await escribir(page.locator('#tele-fuente-primaria'), DEMO);
        await sub('La <b>secundaria</b> va dentro de la prótesis: el espacio entre las dos y su espesor<small>Si el espacio más el espesor dan el hombro, sigue el contorno del diente sin escalón</small>');
        await señalar(page.locator('#tele-espesor'), 2200);
        await escribir(page.locator('#tele-fuente-secundaria'), DEMO);
        await sub('Los <b>criterios</b>: el espesor mínimo de la primaria, el alto de la pared y la conicidad que acepta el material<small>Cada grupo con su fuente: sin ella no se diseña</small>');
        await escribir(page.locator('#tele-fuente-criterios'), DEMO);
        await sub('Tocá <b>Armar la telescópica</b>');
        await clicEn(page.locator('#tele-armar'));
        await aguardar((async () => { await sinCalculo('Armando las dos coronas…'); await page.locator('#tele-medido').waitFor({ timeout: 600000 }); })());
        await espera(800);
        await camara(c, mas([arriba, 0.6], [x, 1]), 30);
        await sub('La <b>primaria</b>: el collar abajo y la pared fresada arriba');
        await espera(3000);
        await sub('El programa <b>mide</b>: la conicidad y el alto de la pared, los espesores, el cemento, los espacios y el escalón<small>Lo que no llega, lo avisa con lo que hay que cambiar</small>');
        await señalar(page.locator('#tele-medido'), 3800);
        await sub('Acá <b>no aprueba</b>: este diente se talló para un puente y le falta reducción<small>Para una telescópica se talla más (la literatura usa un chamfer de 0,8 mm): la primaria y la secundaria tienen que caber adentro del contorno</small>');
        await espera(4200);
        await clicEn(page.locator('#tele-ver-secundaria'));
        await espera(600);
        await sub('La <b>secundaria</b>, encima: entra por el mismo eje y continúa el contorno del diente');
        await camara(c, mas([arriba, 0.6], [x, -1]), 30);
        await espera(3200);
        await sub('Las dos se bajan como <b>STL</b>: la primaria se fresa y se cementa; la secundaria va dentro de la prótesis');
        await señalar(page.locator('#tele-stl-primaria'), 1600);
        await señalar(page.locator('#tele-stl-secundaria'), 1800);
    });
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
