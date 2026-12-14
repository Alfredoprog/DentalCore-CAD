/**
 * GRABA LOS VIDEOS DE LAS GUÍAS DE «TRABAJOS» (férula, barra, encerado, disco) con la app de verdad: un Chrome sin
 * ventana recorre la pantalla con cursor visible y subtítulos, y corta un mp4 por lección.
 *
 *   PLAYWRIGHT=<node_modules/playwright> [SOLO=<clip>] [DEPURAR=<carpeta>] \
 *     node scripts/grabar_trabajos.mjs <ferula|barra|encerado|disco|protesis|encia|esqueletico|cubeta|llave> <archivo.stl> [más archivos…]
 *   (encerado con MARYLAND='{…}': el clip del puente adhesivo, sobre un caso con el diente que falta; ver el bloque)
 *
 * - Los escaneos son de datasets abiertos CC BY 4.0 (ningún paciente de una clínica): arcada y antagonista del «3D multimodal
 *   dental dataset based on CBCT and oral scan» (Figshare, DOI 10.6084/m9.figshare.26965903) y los implantes de
 *   ProsthoObjects3D (Zenodo 18488594).
 * - Los números que se tipean son los de las pruebas del Motor, con la leyenda «valores de banco de prueba, NO clínicos»
 *   en pantalla: el video enseña DÓNDE va cada cosa, no qué valor usar.
 * - Necesita el servidor de desarrollo en :5281 (trae el Motor) y ffmpeg. Una corrida a la vez.
 * - Sale en `public/tour/<clip>.mp4`.
 */
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT ?? 'playwright');
const [trabajo, ...archivos] = process.argv.slice(2);
const SOLO = process.env.SOLO, DEPURAR = process.env.DEPURAR;
const salida = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..', 'public', 'tour');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'trabajos-'));
const W = 1440, H = 900;
const DEMO = '<small>valores de banco de prueba, NO clínicos</small>';

const decorado = () => {
    addEventListener('DOMContentLoaded', () => {
        const css = document.createElement('style');
        css.textContent = `
          #__cur{position:fixed;z-index:99999;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;pointer-events:none;
            background:rgb(13 61 158/.30);border:2.5px solid #fff;box-shadow:0 2px 10px rgb(0 0 0/.35);transition:transform .12s}
          #__cur.abajo{transform:scale(.7)}
          .__onda{position:fixed;z-index:99998;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;pointer-events:none;
            border:3px solid #38bdf8;animation:__o .6s ease-out forwards}
          @keyframes __o{to{transform:scale(4);opacity:0}}
          #__sub{position:fixed;z-index:99999;left:62%;bottom:44px;transform:translateX(-50%);max-width:52%;padding:11px 20px;
            border-radius:14px;background:rgb(10 27 70/.88);color:#fff;font:600 18px/1.35 system-ui,sans-serif;text-align:center;
            pointer-events:none;box-shadow:0 10px 30px -10px rgb(0 0 0/.5);transition:opacity .25s}
          #__sub b{color:#7dd3fc} #__sub small{display:block;font-weight:500;font-size:14px;color:#cbd5e1;margin-top:3px}`;
        document.head.append(css);
        const c = Object.assign(document.createElement('div'), { id: '__cur' });
        const s = Object.assign(document.createElement('div'), { id: '__sub' });
        s.style.opacity = '0';
        document.body.append(c, s);
        addEventListener('pointermove', (e) => { c.style.left = `${e.clientX}px`; c.style.top = `${e.clientY}px`; }, true);
        addEventListener('pointerdown', (e) => {
            c.classList.add('abajo');
            const o = Object.assign(document.createElement('div'), { className: '__onda' });
            o.style.left = `${e.clientX}px`; o.style.top = `${e.clientY}px`;
            document.body.append(o); setTimeout(() => o.remove(), 700);
        }, true);
        addEventListener('pointerup', () => c.classList.remove('abajo'), true);
        window.__subtitulo = (html) => { s.innerHTML = html; s.style.opacity = html ? '1' : '0'; };
    });
    localStorage.clear();
    localStorage.setItem('cad.tour.visto', '1');
    for (const p of ['ferula', 'barra', 'encerado', 'disco']) localStorage.setItem(`cad.guia.${p}`, '0');
};

const navegador = await chromium.launch({ headless: true, channel: process.env.CANAL ?? 'chrome' });
const contexto = await navegador.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1, acceptDownloads: true });
await contexto.addInitScript(decorado);
const page = await contexto.newPage();
page.on('pageerror', (e) => console.error('página:', e.message));
const cdp = await contexto.newCDPSession(page);
// Chrome sin ventana resta a los cuadros del screencast el alto de una barra que no dibuja (87 px con Chrome 14x): la
// ventana va más alta que la página y ffmpeg recorta los W × H de arriba (la página empieza en el borde de arriba).
{
    const { windowId } = await cdp.send('Browser.getWindowForTarget');
    await cdp.send('Browser.setWindowBounds', { windowId, bounds: { width: W, height: H + 200 } });
}
let cuadros = [], n = 0;
cdp.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
    const f = path.join(tmp, `c${String(n++).padStart(6, '0')}.jpg`);
    fs.writeFileSync(f, Buffer.from(data, 'base64'));
    cuadros.push({ f, t: metadata.timestamp });
    cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
});

let grabar = true;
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
const espera = (ms) => page.waitForTimeout(grabar ? ms : Math.min(ms, 150));
const sub = (html) => page.evaluate((h) => window.__subtitulo(h), html);

/** Un clip: toda la ventana (panel + lienzo), a mp4. Con SOLO, los demás se hacen igual pero sin grabar. */
async function clip(nombre, cuerpo) {
    grabar = !SOLO || SOLO === nombre;
    if (grabar) { cuadros = []; tramos = []; await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: W, maxHeight: H + 200 }); }
    await espera(300);
    try {
        await cuerpo();
    } catch (e) {
        console.error(`${nombre}: ${e.message.split('\n')[0]}`); if (process.env.TRAZA) console.error(e.stack);
        if (DEPURAR) { fs.mkdirSync(DEPURAR, { recursive: true }); await page.screenshot({ path: path.join(DEPURAR, `${nombre}-FALLA.png`) }); }
        await navegador.close(); process.exit(1);
    }
    await sub('');
    if (!grabar) { console.log(`${nombre}: hecho sin grabar`); return; }
    await espera(400);
    await cdp.send('Page.stopScreencast');
    const fin = Date.now() / 1000;
    const lista = cuadros.map((c, i) => `file '${c.f}'\nduration ${durar(c.t, cuadros[i + 1]?.t ?? fin).toFixed(4)}`).join('\n')
        + `\nfile '${cuadros.at(-1).f}'\n`;
    fs.writeFileSync(path.join(tmp, 'lista.txt'), lista);
    fs.mkdirSync(salida, { recursive: true });
    const destino = path.join(salida, `${nombre}.mp4`);
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(tmp, 'lista.txt'),
        '-vf', `crop=${W}:${H}:0:0,scale=1200:-2,fps=30`, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '27', '-preset', 'slow',
        '-movflags', '+faststart', '-an', destino]);
    for (const c of cuadros) fs.rmSync(c.f);
    console.log(`${nombre}: ${(fs.statSync(destino).size / 1024).toFixed(0)} KB, ${(fin - cuadros[0].t).toFixed(1)} s grabados`);
    if (DEPURAR) { fs.mkdirSync(DEPURAR, { recursive: true }); await page.screenshot({ path: path.join(DEPURAR, `${nombre}.png`) }); }
    if (SOLO === nombre) { await navegador.close(); console.log('listo'); process.exit(0); }
}

const ir = ([x, y], pasos = 22) => page.mouse.move(x, y, { steps: grabar ? pasos : 1 });
const clic = async (p) => { await ir(p); await espera(200); await page.mouse.down(); await page.mouse.up(); };
let ultimo = 'body';
const clicEn = async (loc) => {
    ultimo = await loc.evaluate((e) => (e.id ? `#${e.id}` : 'body'));
    await loc.scrollIntoViewIfNeeded();
    const b = await loc.boundingBox();
    await ir([b.x + b.width / 2, b.y + b.height / 2], 26); await espera(250);
    await loc.click();
};
const escribir = async (loc, texto) => {
    await clicEn(loc);
    await loc.press('ControlOrMeta+a');
    await loc.pressSequentially(String(texto), { delay: grabar ? 45 : 0 });
    await espera(250);
};
const señalar = async (loc, ms = 1800) => {
    await loc.scrollIntoViewIfNeeded();
    const b = await loc.boundingBox();
    await ir([b.x + b.width / 2, b.y + b.height / 2], 26);
    await espera(ms);
};
const lienzo = async () => {
    const b = await page.locator('canvas').first().boundingBox();
    return { x: b.x, y: b.y, w: b.width, h: b.height, c: [b.x + b.width / 2, b.y + b.height / 2] };
};
const arrastrar = async (desde, pasos, boton = 'left') => {
    await ir(desde, 16); await espera(150);
    await page.mouse.down({ button: boton });
    for (const [x, y, k] of pasos) await page.mouse.move(x, y, { steps: grabar ? k : 2 });
    await page.mouse.up({ button: boton });
};
const girarVista = async () => {
    const { c: [cx, cy] } = await lienzo();
    await arrastrar([cx + 120, cy + 40], [[cx + 300, cy, 50], [cx + 10, cy + 110, 70]]);
};
/** Espera a que termine lo que el Motor está calculando (el panel muestra el cartel de ocupado). */
const sinOcupado = async () => {
    await espera(400);
    await page.waitForFunction(() => !/…\s*$/.test(document.querySelector('.animate-pulse')?.textContent ?? ''), null, { timeout: 300000 }).catch(() => {});
    // el botón que se tocó queda deshabilitado mientras el Motor trabaja (ojo: «Diseñar» también lo está si faltan cotas)
    await page.waitForFunction((t) => !document.querySelector(t)?.disabled, ultimo, { timeout: 300000 }).catch(() => {});
};
/** Sube los archivos con «Elegir archivos» y espera a que el programa los catalogue. */
async function subir(textoIntro) {
    await page.mouse.move(W / 2, H / 2);
    await sub(textoIntro);
    await espera(2200);
    await sub('Tocá <b>Elegir archivos</b> y marcá los escaneos del caso<small>También se pueden arrastrar al recuadro</small>');
    const [fc] = await Promise.all([page.waitForEvent('filechooser'), clicEn(page.getByRole('button', { name: /Elegir archivos/ }))]);
    await espera(700);
    await fc.setFiles(archivos);
    await page.getByText(path.basename(archivos[0])).first().waitFor({ timeout: 180000 });
    await espera(1500);
}
/** Elige en un desplegable la opción cuyo texto contiene `parte`. */
async function elegir(sel, parte) {
    const loc = page.locator(sel);
    await señalar(loc, 600);
    const v = await loc.evaluate((e, t) => [...e.options].find((o) => o.textContent.includes(t))?.value, parte);
    if (!v) throw new Error(`${sel}: no hay opción con «${parte}»`);
    await loc.selectOption(v);
    await espera(800);
}
async function abrir(nombre, leyenda) {
    await sub(leyenda);
    await clicEn(page.getByText(nombre).first());
    await page.locator('canvas').first().waitFor({ timeout: 180000 });
    await espera(2500);
}

/** Cámara por el gancho de desarrollo: mira el centro de la malla desde `dir` (coordenadas del STL), a `dist` mm. */
const vista = (dir, dist, up, off = [0, 0, 0]) => page.evaluate(([d, k, u, o]) => {
    const w = window.__lienzoCAD.current, T = window.__THREE;
    const c = new T.Box3().setFromObject(w.malla).getCenter(new T.Vector3()).add(new T.Vector3(...o));
    w.orbita.target.copy(c); w.camara.position.copy(c).add(new T.Vector3(...d).normalize().multiplyScalar(k));
    if (u) w.camara.up.set(...u);
    // sin amortiguación por un cuadro: si no, lo que quedó de un giro anterior sigue moviendo la cámara después
    const amortigua = w.orbita.enableDamping; w.orbita.enableDamping = false; w.orbita.update(); w.orbita.enableDamping = amortigua;
}, [dir, dist, up, off]);
const conMalla = () => page.waitForFunction(() => !!window.__lienzoCAD?.current?.malla, null, { timeout: 180000 });
/** Puntos de pantalla elegidos sobre una captura con la vista de `vista(...)` (la cámara queda siempre igual). */
const P = JSON.parse(process.env.PUNTOS ?? '{}');

// un punto del STL en la pantalla, con la cámara de ahora (la malla puede venir corrida: se aplica su matriz)
const pantallaDe = (p) => page.evaluate((q) => {
    const w = window.__lienzoCAD.current, T = window.__THREE;
    const r = document.querySelector('canvas').getBoundingClientRect();
    const v = new T.Vector3(...q).applyMatrix4(w.malla.matrixWorld).project(w.camara);
    return [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height];
}, p);

await page.goto(trabajo === 'inicio' ? 'http://localhost:5281/' : `http://localhost:5281/?pantalla=${trabajo === 'sonrisa' ? 'encerado' : trabajo === 'encia' ? 'protesis' : trabajo === 'cubeta-abierta' ? 'cubeta' : trabajo}`);
if (trabajo === 'inicio') await page.locator('#menu-trabajos').waitFor({ timeout: 60000 }); else if (trabajo !== 'disco') await page.getByRole('button', { name: /Elegir archivos/ }).waitFor({ timeout: 60000 }); else await page.locator('#disco-carpeta').waitFor({ timeout: 60000 });
await espera(800);
const base = archivos[0] ? path.basename(archivos[0]) : '';

if (trabajo === 'ferula') {
    await clip('ferula-arcada', async () => {
        await subir('<b>Férula</b>: empezá cargando el escaneo de la arcada<small>la que va a llevar la férula</small>');
        await abrir(base, 'Abrí la <b>arcada</b> sobre la que va la férula');
        await sub('Girá para revisarla: <b>botón izquierdo + arrastrar</b>');
        await girarVista();
        await espera(600);
        await sub('Elegí el <b>antagonista</b> en esta lista<small>Con él el programa sabe de qué lado muerde, y la férula puede llevar la impronta</small>');
        await elegir('#ferula-antagonista', path.basename(archivos[1]));
        await page.getByText('Antagonista abierto').waitFor({ timeout: 180000 });
        await espera(1500);
        await sub('<b>Apoyar la mordida</b>: lo baja y lo gira hasta que apoya en tres contactos<small>el escaneo puede venir separado o metido</small>');
        await clicEn(page.getByRole('button', { name: 'Apoyar la mordida' }));
        await page.getByText('Ahora').first().waitFor({ timeout: 300000 });
        await espera(2800);
    });
    await clip('ferula-eje', async () => {
        await sub('<b>Eje y borde</b>: por dónde entra la férula y hasta dónde baja');
        await señalar(page.locator('#ferula-profundidad'), 1800);
        await sub(`Escribí cuántos mm <b>bajo las cúspides</b> llega el borde${DEMO}`);
        await escribir(page.locator('#ferula-profundidad'), '3');
        await sub('Tocá <b>Proponer</b>: el programa deduce el eje y dibuja el borde');
        await clicEn(page.locator('#ferula-proponer'));
        await sinOcupado();
        await page.getByText(/Borde: \d+ puntos/).waitFor({ timeout: 300000 });
        await espera(1200);
        await sub('Girá y revisá que el <b>borde</b> (la línea) pase por donde lo querés');
        await girarVista();
        await espera(800);
        await sub('Si no te convence, <b>Marcar a mano</b>: clic en orden, dando la vuelta<small>el borde se cierra solo</small>');
        await señalar(page.locator('#ferula-marcar'), 2400);
    });
    await clip('ferula-cotas', async () => {
        await sub('<b>Cotas</b>: vienen vacías a propósito<small>cada una sale del material y de la indicación</small>');
        await señalar(page.locator('#ferula-separador_mm'), 2200);
        const v = { separador_mm: '0,1', retencion_mm: '0', espesor_oclusal_mm: '2', espesor_periferico_mm: '1,5', impronta_mm: '0', espesor_minimo_mm: '1' };
        await sub(`Completá las seis medidas${DEMO}`);
        for (const [k, x] of Object.entries(v)) await escribir(page.locator(`#ferula-${k}`), x);
        await sub('Y la <b>fuente</b>: de dónde salen esos valores<small>las instrucciones del material, el protocolo del laboratorio</small>');
        await escribir(page.locator('#ferula-fuente'), 'Valores de banco de prueba del programa');
        await espera(1200);
    });
    await clip('ferula-disenar', async () => {
        await sub('Con eje, borde y cotas, <b>Diseñar</b> se habilita');
        await clicEn(page.locator('#ferula-disenar'));
        await sub('El programa arma la férula<small>unos segundos por arcada</small>');
        await page.locator('#ferula-medidas').waitFor({ timeout: 600000 });
        await espera(1200);
        await sub('Leé los <b>avisos</b> y lo que <b>midió</b>: espesores, volumen, si es estanca');
        await señalar(page.locator('#ferula-avisos'), 2400);
        await señalar(page.locator('#ferula-medidas'), 2400);
        await sub('Girá para revisarla sobre la arcada');
        await girarVista();
        await espera(800);
        await sub('Si aprueba, <b>Descargar STL</b> para imprimirla o fresarla');
        await señalar(page.locator('#ferula-stl'), 2400);
    });
    await clip('ferula-articulador', async () => {
        await sub('<b>Comprobar con el articulador</b>: mueve la mandíbula con la férula puesta<small>y mide si, de costado, lo que no es rampa se separa</small>');
        await page.locator('#ferula-articulador').scrollIntoViewIfNeeded();
        await clicEn(page.locator('#ferula-articulador'));
        await espera(1200);
        await sub('Dónde va la férula y el <b>montaje</b>: lado de Bonwill y ángulo de Balkwill, con su fuente');
        await page.locator('#ferula-art-en').selectOption('maxilar');
        await escribir(page.locator('#ferula-art-bonwill'), '105');
        await escribir(page.locator('#ferula-art-balkwill'), '25');
        await escribir(page.locator('#ferula-art-fmontaje'), 'valores de banco de prueba, NO clínicos');
        await sub('Y los <b>cóndilos</b> del paciente: guía condílea, Bennett y cuánto se mueve de costado<small>salen del registro del paciente; acá, valores de prueba</small>');
        await escribir(page.locator('#ferula-art-guia'), '30');
        await escribir(page.locator('#ferula-art-bennett'), '15');
        await escribir(page.locator('#ferula-art-recorrido'), '5');
        await escribir(page.locator('#ferula-art-fcondilos'), 'valores de banco de prueba, NO clínicos');
        await sub('<b>Diseñar</b> otra vez: ahora también mueve la mandíbula');
        await clicEn(page.locator('#ferula-disenar'));
        await page.locator('#ferula-desoclusion-lateral_derecha').waitFor({ timeout: 600000 });
        await espera(1200);
        await sub('Para <b>cada lado</b>: si lo que no es rampa se separa en la lateralidad, y desde cuántos mm de recorrido<small>si sigue tocando, dice cuántos puntos: se corrige con la rampa canina</small>');
        await señalar(page.locator('#ferula-desoclusion-lateral_izquierda'), 2400);
        await señalar(page.locator('#ferula-desoclusion-lateral_derecha'), 2800);
    });
    await clip('ferula-rampa', async () => {
        await sub('<b>Rampa canina</b>: guía la mandíbula con el canino en la lateralidad<small>se marca sobre la férula ya diseñada</small>');
        await vista(JSON.parse(process.env.OCLUSAL), 95, JSON.parse(process.env.ARRIBA));
        await espera(1500);
        if (DEPURAR) await page.screenshot({ path: path.join(DEPURAR, 'ferula-rampa-vista.png') });
        await page.locator('#ferula-rampa').scrollIntoViewIfNeeded();
        await clicEn(page.locator('#ferula-rampa'));
        await sub('Un clic donde apoya el <b>canino de enfrente</b><small>con el articulador cargado alcanza con uno: el programa propone el otro</small>');
        await clic(P.pCanino);
        await espera(800);
        await sub(`La <b>inclinación</b> y el ancho de la rampa, con su fuente${DEMO}`);
        await escribir(page.locator('#ferula-rampa-angulo'), '30');
        await escribir(page.locator('#ferula-rampa-ancho'), '5');
        await escribir(page.locator('#ferula-rampa-fuente'), 'valores de banco de prueba, NO clínicos');
        await sub('<b>Proponer con el articulador</b>: el lado, el recorrido y cuánto más larga que el camino del canino');
        await page.locator('#ferula-prop-mov').selectOption(process.env.LADO ?? 'lateral_derecha');
        await escribir(page.locator('#ferula-prop-recorrido'), '5');
        await escribir(page.locator('#ferula-prop-sobra'), '1');
        await escribir(page.locator('#ferula-prop-fuente'), 'valores de banco de prueba, NO clínicos');
        await clicEn(page.locator('#ferula-prop-rampa'));
        await sinOcupado();
        await page.getByText('Rampa canina: marcada').waitFor({ timeout: 300000 });
        await espera(1200);
        await sub('El programa siguió al canino y puso el <b>segundo punto</b>: <b>Diseñar</b> otra vez');
        await clicEn(page.locator('#ferula-disenar'));
        await page.locator('#ferula-rampa-resultado').waitFor({ timeout: 600000 });
        await espera(1200);
        await sub('La rampa: su <b>ángulo</b>, su largo y cuánto sube<small>y, con el articulador, si ahora lo que no es rampa se separa</small>');
        await señalar(page.locator('#ferula-rampa-resultado'), 2800);
        await señalar(page.locator('#ferula-desoclusion-lateral_derecha'), 2400);
        await vista(JSON.parse(process.env.OCLUSAL), 80, JSON.parse(process.env.ARRIBA));
        await espera(2400);
    });
}

if (trabajo === 'encerado' && !process.env.MARYLAND) {
    const OCLUSAL = JSON.parse(process.env.OCLUSAL), ARRIBA = JSON.parse(process.env.ARRIBA), ACERCAR = JSON.parse(process.env.ACERCAR);
    const LATERAL = JSON.parse(process.env.LATERAL), ARRIBA2 = JSON.parse(process.env.ARRIBA2);
    await clip('encerado-arcada', async () => {
        await subir('<b>Encerado diagnóstico</b>: cargá la arcada y, si lo tenés, el antagonista');
        await abrir(base, 'Abrí la <b>arcada</b> donde van las piezas');
        await sub('El <b>antagonista</b> se elige acá<small>hace falta para medir: avisa si una pieza se mete en él</small>');
        await señalar(page.locator('#encerado-antagonista'), 2200);
        await sub('Para poner piezas conviene la <b>vista oclusal</b>: de frente a las caras que muerden');
        await conMalla(); await vista(OCLUSAL, 95, ARRIBA);
        await espera(2500);
    });
    await clip('encerado-poner', async () => {
        await sub('Elegí la pieza en la grilla: <b>arriba las superiores</b>, abajo las inferiores');
        await clicEn(page.locator('#encerado-fdi-11'));
        await sub('Antes de la primera pieza, la <b>forma</b>: nueve juegos de los 32 dientes<small>al lado, el ancho y el alto del 11 de cada una · todo el encerado usa la misma</small>');
        await elegir('#encerado-forma', 'Forma 3');
        await espera(1600);
        await sub('Con <b>Simetría</b>, al poner la 11 el programa pone también la 21, espejada');
        await señalar(page.locator('#encerado-simetria'), 1800);
        await clicEn(page.locator('#encerado-colocar'));
        await sub('Clic en la <b>cara incisal</b> de la 11<small>en un hueco, donde iría el diente</small>');
        await clic(P.p11);
        await page.getByRole('button', { name: 'Quitar la 11' }).waitFor({ timeout: 300000 });
        await espera(1200);
        await sub('Ahí están la <b>11</b> y su espejo, la <b>21</b>');
        await vista(LATERAL, 70, ARRIBA2);
        await espera(2400);
        await sub('Lo que queda adentro del diente no se ve: <b>Capas</b> baja la opacidad del escaneo');
        await señalar(page.getByText('Capas').first(), 2200);
        await sub('<b>Guardar el encerado</b> lo deja al lado de la arcada, para seguir otro día');
        await clicEn(page.locator('#encerado-guardar'));
        await sinOcupado(); await espera(1500);
    });
    await clip('encerado-mover', async () => {
        await sub('<b>Mover la 11</b>: cada botón la corre un <b>paso</b> hacia ese lado');
        await señalar(page.locator('#encerado-paso'), 1600);
        await sub('<b>Vestibular +</b>: hacia el labio');
        for (let i = 0; i < 2; i++) { await clicEn(page.locator('#encerado-vestibular-mas')); await sinOcupado(); await espera(700); }
        await sub('<b>Tamaño +</b>: un poco más grande<small>la 21 acompaña por la simetría</small>');
        await clicEn(page.getByText('Tamaño').locator('..').getByRole('button', { name: '+' }));
        await sinOcupado(); await espera(1800);
        await sub('<b>En cadena</b> mueve todas juntas; <b>Esculpir</b> agrega, quita o alisa con un pincel');
        await señalar(page.locator('#encerado-cadena'), 1500);
        await señalar(page.locator('#encerado-pincel-agregar'), 2000);
    });
    await clip('encerado-linea-media', async () => {
        await sub('Si la <b>línea media</b> del encerado no coincide con la de la cara, se corre<small>la simetría espeja sobre esa línea</small>');
        await vista(OCLUSAL, 95, ARRIBA);
        await espera(1200);
        await clicEn(page.locator('#encerado-linea-media'));
        await sub('Un clic <b>entre los dos centrales</b>, donde va la línea media');
        await clic(P.pLM);
        await sinOcupado(); await espera(1500);
        await sub('Las piezas del otro lado se rehacen, <b>espejadas sobre la línea nueva</b>');
        await vista(LATERAL, 70, ARRIBA2);
        await espera(2600);
    });
    await clip('encerado-medir', async () => {
        await sub('Para medir, cargá el <b>antagonista</b>');
        await elegir('#encerado-antagonista', path.basename(archivos[1]));
        await espera(1500);
        await vista(LATERAL, 80, ARRIBA2);
        await espera(1200);
        await sub('<b>Medir y exportar</b>: cuánto agrega cada pieza y si choca con el antagonista');
        await clicEn(page.locator('#encerado-medir'));
        await page.locator('#encerado-medidas').waitFor({ timeout: 300000 });
        await espera(1200);
        await señalar(page.locator('#encerado-medidas'), 3200);
        await sub('Bajá los STL: <b>todas en un archivo</b> o una por una');
        await señalar(page.locator('#encerado-stl'), 2200);
    });
    await clip('encerado-modelo', async () => {
        await sub('<b>Modelo con el encerado</b>: la arcada con las piezas puestas, lista para imprimir');
        await escribir(page.locator('#encerado-modelo-total'), '26');
        await sub(`Altura total y base mínima, con su fuente${DEMO}`);
        await escribir(page.locator('#encerado-modelo-minima'), '2');
        await escribir(page.locator('#encerado-modelo-fuente'), 'Valores de banco de prueba del programa');
        await clicEn(page.locator('#encerado-modelo'));
        await page.locator('#encerado-modelo-resultado').waitFor({ timeout: 300000 });
        await espera(1500);
        await señalar(page.locator('#encerado-modelo-resultado'), 2600);
        await sub('<b>Descargar STL</b> del modelo para la impresora');
        await señalar(page.locator('#encerado-modelo-stl'), 2000);
    });
}

// LA SONRISA REMOVIBLE: el encerado (11 y su espejo, la 21) y, en la férula, la cáscara con el encerado por fuera.
// SONRISA = en coordenadas del STL: {p11: la punta incisal del 11, oclusal/arriba: la vista oclusal, frente/arribaFrente}
if (trabajo === 'sonrisa') {
    const S = JSON.parse(process.env.SONRISA);
    await clip('sonrisa-removible', async () => {
        await subir('<b>Sonrisa removible</b>: una cáscara con la forma del encerado que entra a presión<small>primero, el encerado en su pantalla</small>');
        await abrir(base, 'Abrí la <b>arcada</b> donde va la sonrisa');
        await conMalla(); await vista(S.oclusal, 95, S.arriba);
        await espera(1200);
        await clicEn(page.locator('#encerado-fdi-11'));
        await elegir('#encerado-forma', 'Forma 3');
        await sub('Con <b>Simetría</b>, al poner la 11 el programa pone también la 21');
        await señalar(page.locator('#encerado-simetria'), 1400);
        await clicEn(page.locator('#encerado-colocar'));
        await sub('Clic en el borde incisal de la <b>11</b><small>acá los dientes están: el encerado va encima</small>');
        await clic(await pantallaDe(S.p11));
        await aguardar(page.getByRole('button', { name: 'Quitar la 11' }).waitFor({ timeout: 300000 }));
        await espera(800);
        await vista(S.frente, 70, S.arribaFrente);
        await espera(2200);
        await sub('<b>Guardar el encerado</b>: la férula lo toma de ahí');
        await clicEn(page.locator('#encerado-guardar'));
        await aguardar(sinOcupado()); await espera(1200);
        await sub('Ahora la <b>Férula</b>: el botón del escudo, arriba');
        await clicEn(page.locator('button[title="Férula"]'));
        await page.getByRole('button', { name: /Elegir archivos/ }).waitFor({ timeout: 60000 });
        await espera(900);
        const [fc] = await Promise.all([page.waitForEvent('filechooser'), clicEn(page.getByRole('button', { name: /Elegir archivos/ }))]);
        await fc.setFiles(archivos);
        await aguardar(page.getByText(base).first().waitFor({ timeout: 180000 }));
        await abrir(base, 'La <b>misma arcada</b>, y el antagonista');
        await elegir('#ferula-antagonista', path.basename(archivos[1]));
        await aguardar(page.getByText('Antagonista abierto').waitFor({ timeout: 180000 }));
        await sub('Tildá <b>Sonrisa removible</b> antes de proponer: la cara de afuera pasa a ser el encerado');
        await clicEn(page.locator('#ferula-encerado'));
        await espera(700);
        await sub(`<b>Proponer</b>: lejos del encerado el borde queda a 2 mm bajo las cúspides, y cerca baja hasta su borde cervical${DEMO}`);
        await escribir(page.locator('#ferula-profundidad'), '2');
        await clicEn(page.locator('#ferula-proponer'));
        await aguardar(page.getByText(/Borde: \d+ puntos/).waitFor({ timeout: 300000 }));
        await vista(S.frente, 75, S.arribaFrente);
        await espera(2600);
        const v = { separador_mm: '0,1', retencion_mm: '0,25', espesor_oclusal_mm: '0,6', espesor_periferico_mm: '0,6', impronta_mm: '0', espesor_minimo_mm: '0,6' };
        await sub(`Las cotas: la <b>retención</b> que puede tomar el material para quedar a presión${DEMO}`);
        for (const [k, x] of Object.entries(v)) await escribir(page.locator(`#ferula-${k}`), x);
        await escribir(page.locator('#ferula-fuente'), 'valores de banco de prueba, NO clínicos');
        await clicEn(page.locator('#ferula-disenar'));
        await sub('El programa arma la cáscara: por dentro asienta, por fuera copia el encerado');
        await aguardar(page.locator('#ferula-encerado-resultado').waitFor({ timeout: 600000 }));
        await espera(1000);
        await sub('Cuánto <b>copia</b> el encerado y dónde la cáscara lo <b>pasa</b><small>donde el encerado deja menos que el espesor, manda el espesor</small>');
        await señalar(page.locator('#ferula-encerado-resultado'), 3200);
        await sub('Y los <b>avisos</b>, como en toda férula<small>acá, donde termina el encerado (su borde cervical, en filo) la cáscara termina fina: el programa lo mide</small>');
        await señalar(page.locator('#ferula-avisos'), 3200);
        await sub('');
        await vista(S.frente, 70, S.arribaFrente);
        await espera(2400);
        await vista(S.oclusal, 85, S.arriba);
        await espera(2400);
    });
}

// El puente adhesivo, sobre un caso con el diente que falta de verdad. MARYLAND = en coordenadas del STL:
// {fdi: el que falta, vecino: el del ala, hueco: el reborde donde va, ala: la cara palatina del vecino, alto: cuánto sube
// desde el reborde (con «Oclusal +»), y las vistas: oclusal/arriba, frente/arribaFrente/offFrente, palatino/arribaPal/offPal}
if (trabajo === 'encerado' && process.env.MARYLAND) {
    const M = JSON.parse(process.env.MARYLAND);
    const pantalla = (ps) => page.evaluate((ps) => {
        const w = window.__lienzoCAD.current, T = window.__THREE;
        const r = document.querySelector('[data-tour="lienzo"] canvas, canvas').getBoundingClientRect();
        return ps.map((p) => { const v = new T.Vector3(...p).applyMatrix4(w.malla.matrixWorld).project(w.camara);
            return [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height]; });
    }, ps);
    await clip('encerado-maryland', async () => {
        await subir(`<b>Puente adhesivo (Maryland)</b>: un maxilar al que le falta el <b>${M.fdi}</b><small>caso de un banco público de escaneos</small>`);
        await abrir(base, 'Abrí la arcada');
        await conMalla(); await vista(M.oclusal, 75, M.arriba);
        await sub(`El hueco del <b>${M.fdi}</b>, entre el central y el canino`);
        await espera(2200);
        await sub(`Primero el <b>póntico</b>: el ${M.fdi} del encerado, puesto en el hueco<small>sin simetría: el del otro lado está</small>`);
        await clicEn(page.locator(`#encerado-fdi-${M.fdi}`));
        await clicEn(page.locator('#encerado-simetria'));
        await clicEn(page.locator('#encerado-colocar'));
        const [h] = await pantalla([M.hueco]);
        await clic(h);
        await page.getByRole('button', { name: `Quitar la ${M.fdi}` }).waitFor({ timeout: 300000 });
        await espera(1000);
        await vista(M.frente, 58, M.arribaFrente, M.offFrente);
        await sub('En un hueco el clic cae en la encía: la pieza queda hundida. <b>Oclusal +</b> la sube hasta la altura de sus vecinos');
        await espera(1800);
        await escribir(page.locator('#encerado-paso'), (M.alto / 3).toFixed(2).replace('.', ','));
        for (let i = 0; i < 3; i++) { await clicEn(page.locator('#encerado-oclusal-mas')); await sinOcupado(); await espera(900); }
        await espera(1200);
        await sub(`<b>6 · Puente adhesivo</b>: el ${M.fdi} hace de póntico`);
        await señalar(page.locator('#encerado-maryland'), 2200);
        await vista(M.palatino, 34, M.arribaPal, M.offPal);
        await sub(`<b>Marcar dónde va el ala</b> y un clic en la <b>cara palatina del ${M.vecino}</b>, a media altura<small>la arcada girada: desde adelante esa cara no se ve</small>`);
        await clicEn(page.locator('#maryland-marcar'));
        const [a] = await pantalla([M.ala]);
        await clic(a);
        await espera(1500);
        if (M.ala2) {
            await sub(`Si el caso pide <b>dos alas</b>, la segunda va en el otro vecino: el <b>${M.vecino2}</b><small>en los anteriores dura más un ala sola: ver el manual</small>`);
            // la vista palatina va centrada en el 21: el 23 queda al borde y el clic no cae en la cara. Centrada en el 23
            await vista(M.palatino, 34, M.arribaPal, M.offPal.map((x, i) => x + M.ala2[i] - M.ala[i])); await espera(700);
            await clicEn(page.locator('#maryland-marcar-segunda'));
            const [a2] = await pantalla([M.ala2]);
            await clic(a2);
            await espera(1500);
            await vista(M.palatino, 34, M.arribaPal, M.offPal);
        }
        await sub(`El ala: cuánto se extiende desde el clic, su espesor y el cemento, con la fuente del material${DEMO}`);
        for (const [k, v] of [['radio', '3'], ['espesor', '0,7'], ['cemento', '0,05']]) await escribir(page.locator(`#maryland-${k}`), v);
        await escribir(page.locator('#maryland-fuente-ala'), 'valores de banco de prueba, NO clínicos');
        await sub(`El <b>conector</b> como lo da la fuente: por área o por <b>alto × ancho</b> (3 × 2 en zirconia), con su fuente${DEMO}`);
        await clicEn(page.locator('#maryland-conector-por'));
        await page.locator('#maryland-conector-por').selectOption('alto_ancho');
        await escribir(page.locator('#maryland-alto'), '3');
        await escribir(page.locator('#maryland-ancho'), '2');
        await escribir(page.locator('#maryland-fuente-conector'), 'valores de banco de prueba, NO clínicos');
        await sub('<b>Armar el puente adhesivo</b><small>medio minuto: el ala sigue la cara del diente y el conector rodea su ángulo</small>');
        await clicEn(page.locator('#maryland-armar'));
        await aguardar(page.locator('#maryland-medidas').waitFor({ timeout: 600000 }));
        await espera(1500);
        await sub('Lo <b>medido</b>, por ala: superficie de adhesión, espesor, el cemento real y la sección más angosta del conector con su alto y ancho, y si el ala se ve de frente<small>después de recortar todo lo que quedaría dentro del diente</small>');
        await señalar(page.locator('#maryland-medidas'), 4200);
        // si un ala se ve desde vestibular, lo que hace el odontólogo: achicar la extensión y volver a armar
        const seVe = async () => /se ve desde vestibular/.test(await page.locator('#maryland-medidas').textContent());
        if (M.ala2 && /segunda ala se ve desde vestibular/.test(await page.locator('#maryland-medidas').textContent())) {
            await sub(`<b>No aprueba</b>: el ala del ${M.vecino2} se ve desde vestibular. Se saca: con <b>un ala sola</b> el puente dura más<small>94,4 % contra 73,9 % a diez años: ver el manual</small>`);
            await clicEn(page.locator('#maryland-quitar-segunda'));
            await clicEn(page.locator('#maryland-armar'));
            await page.locator('#maryland-medidas').waitFor({ state: 'detached', timeout: 60000 }).catch(() => {});
            await aguardar(page.locator('#maryland-medidas').waitFor({ timeout: 600000 }));
            await espera(1500);
            await señalar(page.locator('#maryland-medidas'), 3000);
        }
        for (const radio of ['2,5', '2']) {
            if (!(await seVe())) break;
            await sub(`<b>No aprueba</b>: el ala se ve desde vestibular. Se achica la extensión a ${radio} mm y se vuelve a armar`);
            await escribir(page.locator('#maryland-radio'), radio);
            await clicEn(page.locator('#maryland-armar'));
            await page.locator('#maryland-medidas').waitFor({ state: 'detached', timeout: 60000 }).catch(() => {});
            await aguardar(page.locator('#maryland-medidas').waitFor({ timeout: 600000 }));
            await espera(1500);
            await señalar(page.locator('#maryland-medidas'), 3000);
        }
        if (DEPURAR) console.error('maryland:', (await page.locator('#maryland-medidas').textContent()).slice(0, 160));
        const dosAlas = (await page.locator('#maryland-medidas').textContent()).includes('Ala 2');
        await sub(dosAlas ? `Por palatino: un <b>ala</b> sobre el ${M.vecino} y otra sobre el ${M.vecino2}, cada una con su <b>conector</b> hasta el póntico`
            : `Por palatino: el <b>ala</b> sobre el ${M.vecino} y el <b>conector</b> que da la vuelta hasta el póntico`);
        await espera(3000);
        await girarVista();
        await espera(1500);
        await vista(M.frente, 58, M.arribaFrente, M.offFrente);
        await sub(dosAlas ? `De frente sólo se ve el <b>${M.fdi}</b>: las alas quedan escondidas detrás del ${M.vecino} y del ${M.vecino2}`
            : `De frente sólo se ve el <b>${M.fdi}</b>: el ala queda escondida detrás del ${M.vecino}`);
        await espera(3000);
        await sub('<b>Descargar STL</b> del puente');
        await señalar(page.locator('#maryland-stl'), 2000);
    });
}

if (trabajo === 'barra' && !process.env.PUNTAS) {
    const OCLUSAL = JSON.parse(process.env.OCLUSAL), ARRIBA = JSON.parse(process.env.ARRIBA);
    const LATERAL = JSON.parse(process.env.LATERAL), ARRIBA2 = JSON.parse(process.env.ARRIBA2);
    await clip('barra-escaneo', async () => {
        await subir('<b>Barra sobre implantes</b>: cargá el escaneo con los implantes (o los scanbodies) a la vista');
        await abrir(base, 'Abrí el <b>escaneo</b>: es la encía con los implantes');
        await conMalla(); await vista(OCLUSAL, 95, ARRIBA);
        await sub('Revisá que se vean <b>todas las plataformas</b>, enteras y sin agujeros');
        await espera(2600);
    });
    await clip('barra-implantes', async () => {
        await sub('Con el <b>STL del scanbody</b> del fabricante, elegilo acá: el programa baja solo hasta la plataforma y toma el eje');
        await señalar(page.locator('#barra-sb'), 2600);
        await sub('Este escaneo de muestra no trae ese STL: para ver el flujo marcamos <b>arriba de cada scanbody</b><small>la barra queda a esa altura: en un caso real, usá el STL o marcá la plataforma</small>');
        await espera(3200);
        await sub('<b>Un clic en cada implante</b>, en orden de la arcada, de un extremo al otro');
        for (const [i, q] of P.implantes.entries()) {
            await sub(`Implante <b>${i + 1}</b> de ${P.implantes.length}<small>el eje se mide sobre la superficie donde hacés clic</small>`);
            await clic(q); await espera(1300);
        }
        await sub('La línea que los une es el <b>recorrido de la barra</b>. «Deshacer» saca el último');
        await espera(2200);
        await clicEn(page.locator('#barra-marcar'));
        await espera(800);
    });
    await clip('barra-cotas', async () => {
        await sub('Elegí la <b>forma de la sección</b>: la del catálogo de la barra');
        await clicEn(page.locator('#barra-perfil-rectangular'));
        await sub(`Completá las medidas y su <b>fuente</b>${DEMO}`);
        const v = { alto_mm: '4', ancho_mm: '2', separacion_encia_mm: '0,5', area_conector_mm2: '6', diametro_pilar_mm: '4' };
        for (const [k, x] of Object.entries(v)) await escribir(page.locator(`#barra-${k}`), x);
        await escribir(page.locator('#barra-fuente'), 'Valores de banco de prueba del programa');
        await sub('<b>Diseñar</b>: el programa arma la barra por un eje común');
        await clicEn(page.locator('#barra-disenar'));
        await page.locator('#barra-medidas').waitFor({ timeout: 600000 });
        await espera(1000);
        await vista(LATERAL, 95, ARRIBA2);
        await sub('Leé los <b>avisos</b> y lo <b>medido</b>: sección, separación de la encía, divergencia de cada implante');
        await señalar(page.locator('#barra-avisos'), 2600);
        await señalar(page.locator('#barra-medidas'), 2600);
        await sub('Si aprueba, <b>Descargar STL</b>');
        await señalar(page.locator('#barra-stl'), 1800);
    });
}

// El scanbody alineado, sobre una escena de prueba que arma el Motor (encía plana y tres scanbodies en D de medida
// conocida, los de `Motor/pruebas/scanbody.py`): el CAD no trae STL de scanbodies y el escaneo abierto de la barra no
// tiene el suyo. PUNTAS = la punta de cada uno, en coordenadas del STL.
if (trabajo === 'barra' && process.env.PUNTAS) {
    const PUNTAS = JSON.parse(process.env.PUNTAS);
    const pantalla = (ps) => page.evaluate((ps) => {
        const w = window.__lienzoCAD.current, T = window.__THREE;
        const r = document.querySelector('[data-tour="lienzo"] canvas, canvas').getBoundingClientRect();
        return ps.map((p) => { const v = new T.Vector3(...p).applyMatrix4(w.malla.matrixWorld).project(w.camara);
            return [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height]; });
    }, ps);
    await clip('barra-scanbody', async () => {
        await subir('<b>Con scanbody</b>: subí el escaneo y el <b>STL del scanbody</b> que da el fabricante<small>escena de prueba: encía plana y tres scanbodies de medida conocida</small>');
        await abrir(path.basename(archivos[0]), 'Abrí el escaneo con los scanbodies');
        await conMalla(); await vista([0, -0.55, 1], 70, [0, 1, 0]);
        await espera(1500);
        await sub('En «Con scanbody», elegí su STL');
        await elegir('#barra-sb', path.basename(archivos[1]));
        await sub('Dónde está la <b>plataforma</b> en ese STL y hacia dónde va el <b>eje</b>, con su fuente<small>lo dice el fabricante; acá, los de la pieza de prueba</small>');
        for (const [k, v] of [['plataforma', '0 0 0'], ['eje', '0 0 1'], ['fuente', 'STL de prueba: plataforma en el origen, eje +Z'],
                              ['tol', '0,05'], ['fuenteTol', 'valores de banco de prueba, NO clínicos'], ['recorte', '2']]) {
            await escribir(page.locator(`#barra-sb-${k}`), v);
        }
        await sub('La <b>tolerancia</b>: cuánto puede separarse del escaneo para darlo por bueno · el <b>recorte</b>: lo de abajo, que tapa la encía');
        await señalar(page.locator('#barra-sb-tol'), 2600);
        // al abrir el escaneo, «Marcar» ya está prendido (el botón dice «Listo»)
        await page.getByRole('button', { name: 'Listo' }).waitFor({ timeout: 10000 });
        await sub('<b>Un clic en la punta</b> de cada scanbody, en orden de la arcada');
        await espera(1600);
        const px = await pantalla(PUNTAS);
        for (const [i, q] of px.entries()) {
            await sub(`Scanbody <b>${i + 1}</b> de ${px.length}<small>el programa encaja el STL sobre el escaneo y toma de ahí la plataforma y el eje</small>`);
            await clic(q);
            await page.waitForFunction((n) => document.querySelector('#barra-implantes')?.textContent.startsWith(String(n)), i + 1, { timeout: 120000 })
                .catch(async (e) => { console.error('panel:', (await page.locator('aside, [class*=overflow-y-auto]').first().innerText()).replace(/\s+/g, ' ').slice(0, 1500)); throw e; });
            await espera(1400);
        }
        await sub('Tres implantes con su <b>plataforma y eje medidos</b>, no adivinados: si el STL no encaja dentro de la tolerancia, no se marca y el aviso lo dice');
        await señalar(page.locator('#barra-implantes'), 3200);
        await clicEn(page.locator('#barra-marcar'));
        await vista([0.9, -0.6, 0.45], 75, [0, 0, 1]);
        await sub('Desde el costado: los puntos son las <b>plataformas</b>, debajo de la encía, donde la tapaba el escaneo<small>sin el STL habría que adivinarlas haciendo clic arriba</small>');
        await espera(3000);
    });
    // sigue en la misma sesión: los implantes ya están alineados. La escena tiene que ser CERRADA (encía maciza abierta
    // sólo por abajo) para que salga un modelo: la del clip anterior es una lámina y no se puede imprimir
    await clip('barra-analogos', async () => {
        await sub('<b>Modelo con análogos</b>: el modelo que se imprime, con un agujero para el <b>análogo</b> donde estaba cada scanbody');
        await señalar(page.locator('#barra-modelo-analogos'), 2600);
        await sub(`El <b>análogo</b>: diámetro, profundidad, holgura y el canal del tornillo, con la fuente del fabricante${DEMO}`);
        for (const [k, v] of [['diametro', '3,5'], ['profundidad', '8'], ['holgura', '0,05'], ['canal', '2']])
            await escribir(page.locator(`#analogo-${k}`), v);
        await escribir(page.locator('#analogo-fuente'), 'valores de banco de prueba, NO clínicos');
        await sub(`La <b>base</b> del modelo: altura total y base mínima, con la fuente de tu impresora${DEMO}`);
        await escribir(page.locator('#analogo-total'), '22');
        await escribir(page.locator('#analogo-base'), '4');
        await escribir(page.locator('#analogo-fuente-base'), 'valores de banco de prueba, NO clínicos');
        await sub('<b>Máscara de encía</b> (opcional): la encía alrededor de cada implante sale aparte, para imprimirla en material blando');
        await clicEn(page.locator('#analogo-mascara'));
        for (const [k, v] of [['mRadio', '4'], ['mProf', '1,5'], ['mHolgura', '0,1'], ['mFuente', 'valores de banco de prueba, NO clínicos']])
            await escribir(page.locator(`#analogo-${k}`), v);
        await sub('Tocá <b>Armar el modelo</b>');
        await clicEn(page.locator('#analogo-armar'));
        await page.locator('#analogo-medidas').waitFor({ timeout: 600000 });
        await espera(1500);
        await sub('<b>Medido sobre el modelo</b>: el agujero de cada análogo, la pared más fina alrededor y si el canal llega a la base');
        await señalar(page.locator('#analogo-medidas'), 3600);
        await conMalla(); await vista([0.2, -0.9, 0.75], 70, [0, 0, 1]);
        await sub('Los scanbodies ya no están: en su lugar, el <b>alojamiento</b> del análogo; encima, la <b>máscara</b> que se saca');
        await espera(3000);
        await girarVista();
        await sub('Se bajan los dos archivos: el <b>modelo</b> y la <b>máscara</b>');
        await señalar(page.locator('#analogo-stl'), 1800);
        await señalar(page.locator('#analogo-mascara-stl'), 1800);
    });

    // el pilar personalizado del implante del medio (el 2): la encía de la escena está 2 mm sobre la plataforma
    await clip('barra-pilar', async () => {
        await sub('<b>Pilar personalizado</b>: la pieza a medida entre la <b>base de titanio</b> del implante y la corona');
        await señalar(page.locator('#barra-pilar'), 2600);
        if (await page.locator('#pilar-implante').count()) await page.locator('#pilar-implante').selectOption('1');
        await sub(`La <b>ti-base</b>: diámetro, alto, espacio para el cemento y canal del tornillo, con la fuente del fabricante${DEMO}`);
        for (const [k, v] of [['diametro', '3,5'], ['alto', '4'], ['holgura', '0,03'], ['canal', '2,2']])
            await escribir(page.locator(`#pilar-${k}`), v);
        await escribir(page.locator('#pilar-fuente-tb'), 'valores de banco de prueba, NO clínicos');
        await sub('La <b>forma</b>: el ancho al salir de la encía, cuánto va el margen por debajo, el hombro para la corona, el alto del muñón, la convergencia y la pared mínima');
        for (const [k, v] of [['md', '6'], ['vl', '5,6'], ['subg', '0,5'], ['hombro', '0,4'], ['munon', '5'], ['conv', '4'], ['pared', '0,5']])
            await escribir(page.locator(`#pilar-${k}`), v);
        await escribir(page.locator('#pilar-fuente'), 'valores de banco de prueba, NO clínicos');
        await sub('Tocá <b>Armar el pilar</b><small>el programa mide la encía alrededor del scanbody en 72 direcciones</small>');
        await clicEn(page.locator('#pilar-armar'));
        await page.locator('#pilar-medidas').waitFor({ timeout: 600000 });
        await espera(1500);
        await sub('<b>Medido</b>: la altura de la encía, el <b>ángulo de emergencia</b> (avisa por encima de 30°) y la pared más fina alrededor de la ti-base');
        await señalar(page.locator('#pilar-medidas'), 4200);
        await conMalla(); await vista([0.35, -0.85, 0.6], 40, [0, 0, 1]);
        await sub('El pilar sale de la encía con su forma y arriba es un <b>muñón</b>: la corona se diseña encima como sobre un diente tallado');
        await espera(3200);
        await girarVista();
        await sub('Se baja el <b>pilar</b> y la <b>arcada con el pilar</b>, para diseñar la corona en «Corona»');
        await señalar(page.locator('#pilar-stl'), 1800);
        await señalar(page.locator('#pilar-arcada'), 2000);
    });
}

if (trabajo === 'disco') {
    // las carpetas «Enviar» de muestra: coronas naturales recortadas de escaneos CC BY 4.0, con su marco de fresado calculado
    await clip('disco-anidar', async () => {
        await sub('<b>Disco de fresado</b>: junta varias coronas que ya salieron por «Enviar» en un solo disco');
        await espera(2000);
        await sub('Los casos enviados aparecen solos; para otro, pegá su <b>carpeta</b> y tocá <b>Sumar</b><small>acá: coronas de muestra de escaneos abiertos</small>');
        for (const c of archivos) {
            await escribir(page.locator('#disco-carpeta'), c);
            await clicEn(page.getByRole('button', { name: 'Sumar' }));
            await espera(500);
        }
        await sub(`El <b>disco</b>: diámetro, alto y separación entre piezas, con su fuente${DEMO}`);
        await escribir(page.locator('#disco-diametro'), '98');
        await escribir(page.locator('#disco-alto'), '12');
        await escribir(page.locator('#disco-separacion'), '2');
        await escribir(page.locator('#disco-fuente'), 'Valores de banco de prueba del programa');
        await sub('<b>Anidar</b>: cada corona entra por su eje de inserción, separadas y adentro del disco');
        await clicEn(page.locator('#disco-anidar'));
        await page.locator('#disco-medidas').waitFor({ timeout: 600000 });
        await espera(1500);
        await señalar(page.locator('#disco-avisos'), 2400);
        await señalar(page.locator('#disco-medidas'), 2600);
    });
    await clip('disco-conectores', async () => {
        await sub('Los <b>conectores</b> sostienen cada pieza al disco mientras se fresa');
        await clicEn(page.locator('#disco-conectores'));
        await sub(`Cuántos por pieza, su diámetro y su largo, con la fuente de tu fresadora${DEMO}`);
        await escribir(page.locator('#disco-con-cantidad'), '2');
        await escribir(page.locator('#disco-con-diametro'), '1,5');
        await escribir(page.locator('#disco-con-largo'), '1');
        await escribir(page.locator('#disco-con-fuente'), 'Valores de banco de prueba del programa');
        await clicEn(page.locator('#disco-anidar'));
        await page.locator('#disco-conectores-medidas').waitFor({ timeout: 600000 });
        await espera(1500);
        await señalar(page.locator('#disco-conectores-medidas'), 2600);
        await sub('Bajá el <b>disco en STL</b> y las <b>ubicaciones</b> para el programa de la fresadora');
        await señalar(page.locator('#disco-stl'), 1800);
        await señalar(page.locator('#disco-json'), 1800);
    });
}

if (trabajo === 'inicio') {
    await clip('inicio-trabajos', async () => {
        await sub('Esta es la <b>pantalla de diseño</b>: corona, carilla, incrustación, onlay, puente, modelo y troquel');
        await espera(2800);
        await sub('A la izquierda, los <b>pasos</b> en orden; en el centro, el <b>lienzo 3D</b>');
        await espera(2600);
        await sub('Los otros trabajos están en el menú <b>Trabajos</b>, arriba');
        await clicEn(page.locator('#menu-trabajos'));
        await espera(900);
        for (const [id, t] of [['ferula', 'la <b>férula</b>'], ['barra', 'la <b>barra sobre implantes</b>'], ['esqueletico', 'el <b>esquelético</b>'], ['cubeta', 'la <b>cubeta individual</b>'], ['llave', 'la <b>llave de reducción</b>'], ['protesis', 'la <b>prótesis total</b>'], ['encerado', 'el <b>encerado diagnóstico</b>'], ['disco', 'el <b>disco de fresado</b>']]) {
            await sub(`Acá está ${t}: cada uno tiene su pantalla y su guía`);
            await señalar(page.locator(`#trabajo-${id}`), 1400);
        }
        // el menú se cierra con su botón (un clic suelto en la pantalla puede caer en algo y cambiar de pantalla)
        await page.keyboard.press('Escape');
        if (await page.locator('#trabajo-ferula').isVisible()) await page.locator('#menu-trabajos').click();
        await espera(600);
        await sub('¿No sabés dónde está algo? <b>Buscar</b><small>o ⌘K / Ctrl+K, desde cualquier pantalla</small>');
        await clicEn(page.locator('#boton-buscar'));
        await page.locator('#buscador-texto').waitFor();
        await espera(600);
        await page.locator('#buscador-texto').pressSequentially('ferula', { delay: grabar ? 90 : 0 });
        await sub('Escribí, con o sin acentos<small>aparecen el trabajo, el tipo de diseño o el capítulo del manual</small>');
        await espera(2600);
        await page.keyboard.press('ControlOrMeta+a'); await page.locator('#buscador-texto').pressSequentially('cubeta', { delay: grabar ? 90 : 0 });
        await espera(1200);
        await sub('<b>Enter</b> te lleva');
        await espera(900);
        await page.keyboard.press('Enter');
        await page.getByRole('button', { name: /Elegir archivos/ }).waitFor({ timeout: 30000 });
        await espera(1800);
        await sub('Y <b>Diseño</b> te devuelve a la pantalla de diseño');
        await clicEn(page.locator('#volver-al-diseno'));
        await page.locator('#menu-trabajos').waitFor();
        await espera(900);
        await sub('En cada pantalla, <b>Guía</b> abre las lecciones con sus videos<small>y el tour te muestra dónde está cada cosa</small>');
        await señalar(page.getByRole('button', { name: /Guía/ }).first(), 2600);
    });
}

// La prótesis total, sobre una escena de prueba: un reborde sintético de cresta conocida (la herradura de la prueba del
// Motor). Todavía no hay un reborde desdentado real con licencia que deje mostrarlo.
if (trabajo === 'protesis') {
    await clip('protesis-total', async () => {
        await subir('<b>Prótesis total</b>: los dientes sobre la cresta y la base con la encía<small>escena de prueba: un reborde de forma conocida, no un paciente</small>');
        await abrir(base, 'Abrí el escaneo del <b>reborde desdentado</b>');
        await conMalla(); await vista([0, 0.9, 1], 120, [0, 0, 1]);
        await espera(1200);
        await sub('<b>Superior</b> cubre el paladar; <b>inferior</b> es una herradura');
        await señalar(page.locator('#protesis-arcada'), 1600);
        await sub(`El borde: hasta dónde baja la base por fuera de la cresta${DEMO}`);
        await escribir(page.locator('#protesis-vestibular'), '6');
        await clicEn(page.locator('#protesis-proponer'));
        await aguardar(page.getByText(/Borde: \d+ puntos/).waitFor({ timeout: 300000 }));
        await sub('El programa encuentra la <b>cresta</b> y propone el borde<small>si no te convence, «Marcar a mano» por el fondo del vestíbulo</small>');
        await espera(2600);
        await sub(`El montaje: la altura de los dientes sobre la cresta, adelante y atrás, y cuánto se corren los anteriores${DEMO}`);
        for (const [k, x] of [['altura_anterior_mm', '14'], ['altura_posterior_mm', '11'], ['adelante_anterior_mm', '2']]) await escribir(page.locator(`#protesis-${k}`), x);
        await sub(`Opcional: el radio de la <b>curva de compensación</b>; vacío, van sobre un plano${DEMO}`);
        await escribir(page.locator('#protesis-radio-curva'), '100');
        await escribir(page.locator('#protesis-fuente-montaje'), 'valores de banco de prueba, NO clínicos');
        await clicEn(page.locator('#protesis-montar'));
        await aguardar(page.locator('#protesis-montaje-medido').waitFor({ timeout: 300000 }));
        await sub('Los 14 dientes en contacto, con las puntas sobre la <b>esfera</b> (Spee y Wilson)<small>quedan como encerado: se corren o giran en «Encerado diagnóstico»</small>');
        await vista([0, 0.9, 0.6], 110, [0, 0, 1]);
        await señalar(page.locator('#protesis-montaje-medido'), 3200);
        await sub(`La base: su espesor, el mínimo de la resina, el alivio y cuánta encía sube sobre el cuello${DEMO}`);
        for (const [k, x] of [['espesor_mm', '2'], ['espesor_minimo_mm', '1,5'], ['alivio_mm', '0'], ['encia_cervical_mm', '1,5']]) await escribir(page.locator(`#protesis-${k}`), x);
        await escribir(page.locator('#protesis-fuente-base'), 'valores de banco de prueba, NO clínicos');
        await sub('Arriba, opcional: el <b>post-dam</b>, el cierre de atrás sobre el paladar blando<small>se marca de una escotadura a la otra</small>');
        await clicEn(page.locator('#protesis-marcar-postdam'));
        await page.getByText('Listo', { exact: true }).waitFor();
        await vista([0, 0, 1], 110, [0, 1, 0]); await espera(800);
        for (const x of [-16, -8, 0, 8, 16]) { await clic(await pantallaDe([x, -11, 2])); await espera(500); }
        await clicEn(page.locator('#protesis-marcar-postdam'));
        for (const [k, x] of [['profundidad_mm', '1'], ['ancho_mm', '4']]) await escribir(page.locator(`#protesis-pd-${k}`), x);
        await escribir(page.locator('#protesis-fuente-postdam'), 'valores de banco de prueba, NO clínicos');
        await sub('Y las <b>zonas de alivio</b>: donde el tejido no tiene que cargar (papila, rafe, torus)<small>la base se separa un poco más</small>');
        await clicEn(page.locator('#protesis-marcar-alivio'));
        await espera(600);
        for (const [x, y] of [[-4, 2], [4, 2], [4, 10], [-4, 10]]) { await clic(await pantallaDe([x, y, 2])); await espera(450); }
        await clicEn(page.locator('#protesis-marcar-alivio'));
        for (const [k, x] of [['alivio_mm', '0,5'], ['rampa_mm', '1']]) await escribir(page.locator(`#protesis-al-${k}`), x);
        await escribir(page.locator('#protesis-fuente-alivio'), 'valores de banco de prueba, NO clínicos');
        await clicEn(page.locator('#protesis-base'));
        await aguardar(page.locator('#protesis-medidas').waitFor({ timeout: 600000 }));
        await sub('El post-dam y la zona de alivio, <b>medidos</b> en la base terminada');
        await señalar(page.locator('#protesis-postdam-medido'), 2600);
        await sub('El programa <b>mide</b> lo que hizo: espesor, encía, distancia al reborde<small>y dice si aprueba; los tres STL se bajan abajo</small>');
        await señalar(page.locator('#protesis-medidas'), 3000);
        await girarVista(); await espera(1500);
    });
}

// La encía del puente fijo sobre la misma escena de prueba que la prótesis total (la herradura de cresta conocida): los
// dientes los monta el programa sobre la cresta. El 311 de ProsthoObjects3D no sirve (un modelo cerrado con los
// scanbodies: no hay cresta); el reborde real espera los de Mendeley.
if (trabajo === 'encia') {
    await clip('encia-puente', async () => {
        await subir('<b>Encía del puente</b>: la encía rosa de una prótesis fija sobre implantes<small>escena de prueba: un reborde de forma conocida, no un paciente</small>');
        await abrir(base, 'Abrí el escaneo del <b>reborde</b>');
        await conMalla(); await vista([0, 0.9, 1], 120, [0, 0, 1]);
        await espera(1000);
        await sub(`El programa encuentra la <b>cresta</b> (el borde de la base no se usa en la fija)${DEMO}`);
        await escribir(page.locator('#protesis-vestibular'), '6');
        await clicEn(page.locator('#protesis-proponer'));
        await aguardar(page.getByText(/Borde: \d+ puntos/).waitFor({ timeout: 300000 }));
        await sub(`Los dientes, como en la prótesis total: el plano oclusal y los anteriores${DEMO}`);
        for (const [k, x] of [['altura_anterior_mm', '14'], ['altura_posterior_mm', '11'], ['adelante_anterior_mm', '2']]) await escribir(page.locator(`#protesis-${k}`), x);
        await escribir(page.locator('#protesis-fuente-montaje'), 'valores de banco de prueba, NO clínicos');
        await clicEn(page.locator('#protesis-montar'));
        await aguardar(page.locator('#protesis-montaje-medido').waitFor({ timeout: 300000 }));
        await vista([0, 0.9, 0.35], 105, [0, 0, 1]);
        await sub('Sin encía, los dientes quedan largos y con <b>espacios negros</b>: el hueso y la encía se perdieron');
        await espera(3000);
        await sub('En el paso 4: <b>Fija, sobre implantes</b>');
        await clicEn(page.locator('#protesis-fija'));
        await sub(`Cuánto del cuello cubre la encía y la <b>separación al reborde</b>, para higienizar debajo${DEMO}`);
        for (const [k, x] of [['cubre_mm', '3'], ['separacion_mm', '1']]) await escribir(page.locator(`#protesis-${k}`), x);
        await escribir(page.locator('#protesis-fuente-encia'), 'valores de banco de prueba, NO clínicos');
        await clicEn(page.locator('#protesis-encia'));
        await aguardar(page.locator('#protesis-medidas-encia').waitFor({ timeout: 900000 }));
        await sub('La encía llena las <b>troneras</b> y llega hasta el reborde, a la separación pedida');
        await espera(3000);
        await vista([0, 0.25, -1], 105, [0, 1, 0]);
        await sub('Por abajo queda el espacio para el cepillo<small>el programa mide la separación real, lo que apoya y si salió en una pieza</small>');
        await señalar(page.locator('#protesis-medidas-encia'), 3600);
        await vista([0, 0.9, 0.35], 105, [0, 0, 1]);
        await sub('En «Capas», el sombreado <b>Realista</b>: esmalte con brillo y encía rosa<small>sólo cambia lo que se ve: para mostrárselo al paciente o al laboratorio</small>');
        await clicEn(page.locator('#capas'));
        await clicEn(page.locator('#sombreado-realista'));
        await clicEn(page.locator('#capas'));
        await espera(2000);
        await girarVista(); await espera(1500);
    });
}

// El esquelético, sobre una escena de prueba: una losa con dos pilares de forma conocida (la de la prueba del Motor).
if (trabajo === 'esqueletico') {
    await clip('esqueletico', async () => {
        const zA = (r) => 3 + 4 * (1 - (r / 5) ** 2) ** 0.25;        // la cara de arriba del pilar de prueba
        await subir('<b>Esquelético</b>: apoyos, retenedores, conectores y malla, en una sola pieza de metal<small>escena de prueba: dos pilares de forma conocida, no un paciente</small>');
        await abrir(base, 'Abrí la <b>arcada parcial</b>');
        await conMalla(); await vista([-0.4, -0.7, 1], 75, [0, 0, 1]);
        await espera(1000);
        await sub('<b>Proponer</b> la vía de inserción: la dirección en que entra la prótesis');
        await clicEn(page.locator('#esq-eje'));
        await aguardar(page.getByText(/Vía \(/).waitFor({ timeout: 120000 }));
        const via = await page.getByText(/Vía \(/).textContent();
        if (/,\s*-[\d.]+\)/.test(via)) {
            await sub('Si la vía apunta hacia la encía, <b>Invertir</b>');
            await clicEn(page.getByRole('button', { name: 'Invertir' }));
        }
        await sub(`Antes de los pilares, el <b>socavado</b> donde termina el retenedor (como con la galga)${DEMO}`);
        const v = {
            brazo: { profundidad_socavado_mm: '0,25', ancho_base_mm: '2', ancho_punta_mm: '1', espesor_base_mm: '1,2' },
            apoyo: { largo_mm: '2,5', ancho_mm: '2,5', espesor_mm: '1,5' },
            conector: { espesor_mm: '1', espesor_minimo_mm: '0,8', ancho_menor_mm: '3' },
            silla: { alivio_mm: '1', espesor_mm: '1', agujero_mm: '1,2', barra_mm: '1' },
        };
        await escribir(page.locator('#esq-brazo-profundidad_socavado_mm'), '0,25');
        await sub('<b>Agregar pilar</b> y clic en el centro de su cara de arriba: aparecen el <b>ecuador</b> y la línea del socavado');
        await clicEn(page.locator('#esq-pilar'));
        await clic(await pantallaDe([-10, 8, 7]));
        await aguardar(page.waitForFunction(() => !document.querySelector('.animate-pulse'), null, { timeout: 120000 }).catch(() => {}));
        await espera(2200);
        await sub('El <b>apoyo</b>: clic en el reborde marginal, del lado de la brecha');
        await clic(await pantallaDe([-6.5, 8, zA(3.5)])); await espera(900);
        await sub('Dónde termina el <b>retentivo</b>: su punta baja hasta el socavado');
        await clic(await pantallaDe([-13.88, 9.41, 6])); await espera(900);
        await sub('Y el <b>recíproco</b>, del otro lado: va sobre el ecuador y no deja que el diente se mueva');
        await clic(await pantallaDe([-13.16, 5.35, 6])); await espera(1200);
        await sub('El otro pilar, igual; acá <b>sin recíproco</b>');
        await clicEn(page.locator('#esq-pilar'));
        await clic(await pantallaDe([10, 8, 7]));
        await aguardar(page.waitForFunction(() => !document.querySelector('.animate-pulse'), null, { timeout: 120000 }).catch(() => {}));
        await espera(1200);
        await clic(await pantallaDe([6.5, 8, zA(3.5)])); await espera(700);
        await clic(await pantallaDe([13.88, 9.41, 6])); await espera(700);
        await clicEn(page.getByRole('button', { name: 'Sin recíproco' }));
        await vista([0, -0.35, 1], 80, [0, 0, 1]); await espera(1200);
        await sub('El <b>conector mayor</b>: clic alrededor, en orden, y <b>Listo</b>');
        await clicEn(page.locator('#esq-conector'));
        for (const p of [[-14, -6, 0], [14, -6, 0], [14, 1, 0], [-14, 1, 0]]) { await clic(await pantallaDe(p)); await espera(350); }
        await clicEn(page.locator('#esq-listo'));
        await sub('La <b>silla</b> sobre la brecha: ahí va la malla que retiene el acrílico');
        await clicEn(page.locator('#esq-silla'));
        for (const p of [[-4.5, -1, 0], [4.5, -1, 0], [4.5, 13, 0], [-4.5, 13, 0]]) { await clic(await pantallaDe(p)); await espera(350); }
        await clicEn(page.locator('#esq-listo'));
        await sub(`Las medidas dependen de la aleación: sin valores por defecto, cada grupo con su <b>fuente</b>${DEMO}`);
        for (const [g, campos] of Object.entries(v)) {
            for (const [k, x] of Object.entries(campos)) if (!(g === 'brazo' && k === 'profundidad_socavado_mm')) await escribir(page.locator(`#esq-${g}-${k}`), x);
            await escribir(page.locator(`#esq-fuente-${g}`), 'valores de banco de prueba, NO clínicos');
        }
        await sub('<b>Armar el esquelético</b>: una sola pieza, medida');
        await clicEn(page.locator('#esq-armar'));
        await aguardar(page.locator('#esq-medidas').waitFor({ timeout: 900000 }));
        await vista([-0.4, -0.7, 1], 70, [0, 0, 1]);
        await sub('El programa <b>mide</b>: la punta en el socavado, el espesor del conector, la malla<small>si algo queda fino o suelto, no aprueba y lo dice</small>');
        await señalar(page.locator('#esq-medidas'), 3200);
        await girarVista(); await espera(1500);
    });
}

// La cubeta individual, sobre la arcada inferior del caso 012 (banco público CC BY) con sus agujeros cerrados por el
// editor de mallas del programa.
if (trabajo === 'cubeta') {
    await clip('cubeta', async () => {
        await subir('<b>Cubeta individual</b>: la cubeta de impresión hecha a la medida de la arcada<small>arcada inferior de un banco público de escaneos (CC BY), con sus agujeros cerrados</small>');
        await abrir(base, 'Abrí el escaneo de la <b>arcada</b>');
        await conMalla(); await vista([-0.114, 0.96, -0.255], 125, [0, 0, 1]);
        await espera(1200);
        await sub(`El borde: cuántos mm adentro del borde del escaneo termina la cubeta${DEMO}`);
        await escribir(page.locator('#cubeta-retiro'), '2,5');
        await clicEn(page.locator('#cubeta-proponer'));
        await aguardar(page.getByText(/Borde: \d+ puntos/).waitFor({ timeout: 300000 }));
        await sub('El programa propone la <b>vía de salida</b> y el contorno<small>si no te convence, «Marcar a mano»</small>');
        await espera(2600);
        await sub(`El <b>espaciador</b> (el lugar del material de impresión), la pared y el mínimo de la resina, con su fuente${DEMO}`);
        for (const [k, x] of [['espaciador_mm', '2'], ['espesor_mm', '2,5'], ['espesor_minimo_mm', '2']]) await escribir(page.locator(`#cubeta-${k}`), x);
        await escribir(page.locator('#cubeta-fuente'), 'valores de banco de prueba, NO clínicos');
        await sub('Los <b>topes</b>: columnas que apoyan en las cúspides, para que asiente siempre igual');
        await escribir(page.locator('#cubeta-tope_mm'), '2');
        await clicEn(page.locator('#cubeta-marcar-topes'));
        for (const p of [[25.86, -9.6, -17.73], [-18.51, -5.08, 10.62]]) { await clic(await pantallaDe(p)); await espera(500); }
        await clicEn(page.locator('#cubeta-marcar-topes'));
        await sub('El <b>mango</b>: sale del borde incisal hacia afuera, y con un <b>brazo que sube</b> queda en L<small>para tomarla por fuera de los labios</small>');
        for (const [k, x] of [['mango_largo_mm', '12'], ['mango_ancho_mm', '10'], ['mango_espesor_mm', '3'], ['mango_alto_mm', '10']]) await escribir(page.locator(`#cubeta-${k}`), x);
        await clicEn(page.locator('#cubeta-marcar-mango'));
        await clic(await pantallaDe([-2.99, -0.97, 18.01]));
        await espera(600);
        await sub('Los <b>apoyos para los dedos</b>: discos planos donde se aprieta para asentarla pareja<small>uno de cada lado</small>');
        for (const [k, x] of [['apoyo_mm', '5'], ['apoyo_alto_mm', '3']]) await escribir(page.locator(`#cubeta-${k}`), x);
        await clicEn(page.locator('#cubeta-marcar-apoyos'));
        for (const p of [[19.82, -8.42, 0.33], [-11.63, -10.63, 11.87]]) { await clic(await pantallaDe(p)); await espera(500); }
        await clicEn(page.locator('#cubeta-marcar-apoyos'));
        await sub('Las <b>perforaciones</b>: retienen el material; se hacen perpendiculares a la superficie');
        for (const [k, x] of [['perforacion_mm', '1,5'], ['perforacion_paso_mm', '5']]) await escribir(page.locator(`#cubeta-${k}`), x);
        await sub('<b>Armar la cubeta</b>');
        await clicEn(page.locator('#cubeta-armar'));
        await aguardar(page.locator('#cubeta-medidas').waitFor({ timeout: 900000 }));
        await vista([0.3, 1, 0.9], 120, [0, 1, 0]);
        await sub('El programa <b>mide</b>: el espaciador real, la pared lejos del borde, los topes, el mango, los apoyos y las perforaciones<small>si algo no aprueba, lo dice</small>');
        await señalar(page.locator('#cubeta-medidas'), 3600);
        await girarVista(); await espera(1500);
    });
}

// La cubeta abierta sobre el modelo 469 de ProsthoObjects3D (CC BY): seis scanbodies hacen de transferentes. Es un modelo
// cerrado sin zócalo plano: la vía de salida sale del lado áspero. Las ventanas: el centro de la cara de arriba de cada
// scanbody (segmentación del banco), en coordenadas del STL.
if (trabajo === 'cubeta-abierta') {
    if (DEPURAR) page.on('request', (q) => { const d = q.postData(); if (q.url().endsWith('/motor') && d?.includes('"cubeta"')) fs.writeFileSync(path.join(DEPURAR, 'pedido-cubeta.json'), d); });
    await clip('cubeta-abierta', async () => {
        await subir('<b>Cubeta abierta</b>: la de implantes, con una ventana sobre cada transferente<small>modelo de un banco público (ProsthoObjects3D, CC BY): los scanbodies hacen de transferentes</small>');
        await abrir(base, 'Abrí el <b>modelo</b> con los implantes');
        await conMalla(); await vista([0.25, -0.55, -1], 120, [0, 1, 0]);
        await espera(1200);
        await sub(`El borde, casi al filo del modelo: las ventanas necesitan pared alrededor${DEMO}`);
        await escribir(page.locator('#cubeta-retiro'), '0,2');
        await clicEn(page.locator('#cubeta-proponer'));
        await aguardar(page.getByText(/Borde: \d+ puntos/).waitFor({ timeout: 300000 }));
        await sub('Un modelo cerrado sin base plana: la <b>vía de salida</b> sale del lado de los dientes<small>abajo está la tapa lisa con que se cerró el escaneo</small>');
        await espera(2400);
        await sub(`Espaciador, pared y mínimo de la resina, con su fuente${DEMO}`);
        for (const [k, x] of [['espaciador_mm', '2'], ['espesor_mm', '2,5'], ['espesor_minimo_mm', '2']]) await escribir(page.locator(`#cubeta-${k}`), x);
        await escribir(page.locator('#cubeta-fuente'), 'valores de banco de prueba, NO clínicos');
        await sub('Las <b>ventanas</b>: el diámetro y un clic arriba de cada transferente');
        await escribir(page.locator('#cubeta-ventana_mm'), '5');
        // mirando derecho por la vía de salida y de lejos: el centro de la cara de arriba de un scanbody es el agujero del
        // tornillo, y el clic cae al fondo; con la cámara cerca y en perspectiva eso corría la ventana 1,5 mm hacia el borde
        await vista([0.018, -0.027, -1], 400, [0, 1, 0]); await espera(600);
        await clicEn(page.locator('#cubeta-marcar-ventanas'));
        for (const p of [[-18.0, 6.4, 9.87], [-17.23, 3.14, 9.86], [-13.54, -5.06, 9.71], [17.32, -11.87, 11.94], [20.41, -4.07, 11.51], [25.96, 9.48, 11.57]]) {
            await clic(await pantallaDe(p)); await espera(450);
        }
        await clicEn(page.locator('#cubeta-marcar-ventanas'));
        await sub('<b>Armar la cubeta</b>');
        await clicEn(page.locator('#cubeta-armar'));
        await aguardar(page.locator('#cubeta-medidas').waitFor({ timeout: 900000 }));
        await vista([0.2, -0.5, -1], 115, [0, 1, 0]);
        await sub('El programa <b>mide</b> cada ventana: abierta de lado a lado y con pared alrededor<small>si una corta el borde, avisa y no aprueba</small>');
        await señalar(page.locator('#cubeta-ventanas-medido'), 3600);
        await girarVista(); await espera(1500);
    });
}

// La llave de reducción sobre el caso 001 del banco público (CC BY): el maxilar sano es el objetivo (la carilla repite la
// forma del 11) y el mismo maxilar con la preparación de carilla de 0,5 mm es lo tallado.
if (trabajo === 'llave') {
    await clip('llave', async () => {
        await subir('<b>Llave de reducción</b>: la guía impresa para tallar, con ranuras<small>maxilar de un banco público de escaneos (CC BY): sano y con una carilla tallada en el 11</small>');
        await abrir(base, 'El <b>objetivo</b>: la forma final (acá el diente sano, porque la carilla repite su forma)');
        await conMalla(); await vista([0, -1, 0.15], 95, [0, 0, 1]);
        await sub('Y el escaneo con el diente ya <b>tallado</b>, para medir la reducción<small>opcional: sin él, la llave sale igual</small>');
        await clicEn(page.locator(`[id="llave-tallada-${path.basename(archivos[1])}"]`));
        await page.getByText(/Lo tallado:/).waitFor();
        await espera(1200);
        await sub(`La <b>vía de entrada</b>: el programa la propone${DEMO}`);
        await escribir(page.locator('#llave-retiro'), '1,5');
        await clicEn(page.locator('#llave-proponer'));
        await aguardar(page.getByText(/Borde: \d+ puntos/).waitFor({ timeout: 300000 }));
        await vista([0, -1, 0.15], 95, [0, 0, 1]);
        await espera(1500);
        await sub('El borde, a mano: los dientes que se tallan y uno o dos vecinos de cada lado, donde <b>apoya</b>');
        await clicEn(page.locator('#llave-marcar'));
        for (const p of [[2.29, -7.32, 33.28], [8.56, -7.22, 31.51], [14.8, -7.84, 29.67], [20.13, -7.5, 25.64], [21.25, -5.43, 19.87],
            [15.81, 3.5, 16.11], [9.69, 9.09, 15.22], [3.85, 11.26, 14.48], [-2.74, 5.08, 17.12], [-7.61, -3.31, 21.61],
            [-9.49, -5.19, 27.24], [-3.5, -7.62, 29.68]]) { await clic(await pantallaDe(p)); await espera(250); }
        await clicEn(page.locator('#llave-marcar'));
        await espera(800);
        await sub(`La <b>holgura</b> para que asiente, la pared, el mínimo de la resina y el ancho de la ranura, con su fuente${DEMO}`);
        for (const [k, x] of [['holgura_mm', '0,1'], ['espesor_mm', '2'], ['espesor_minimo_mm', '1,5'], ['ranura_mm', '1,6']]) await escribir(page.locator(`#llave-${k}`), x);
        await escribir(page.locator('#llave-fuente'), 'valores de banco de prueba, NO clínicos');
        await sub('La <b>ranura</b>: un clic en el borde incisal del diente que se talla<small>del lado vestibular, para ver la cara de la carilla</small>');
        await clicEn(page.locator('#llave-marcar-ranuras'));
        await clic(await pantallaDe([7.48, -7.89, 32.7]));
        await espera(600);
        await clicEn(page.locator('#llave-marcar-ranuras'));
        await sub('Una ranura <b>horizontal</b>: corta sólo la pared vestibular, a la altura del clic<small>se ve la reducción de la cara de lado a lado</small>');
        await clicEn(page.locator('#llave-tipo-horizontal'));
        await escribir(page.locator('#llave-ranura_largo_mm'), '6');
        await vista([0.05, -0.3, 1], 60, [0, 1, 0], [7, -5, 31]);
        await espera(800);
        await clicEn(page.locator('#llave-marcar-ranuras'));
        await clic(await pantallaDe([7.18, -3.94, 33.59]));
        await espera(600);
        await clicEn(page.locator('#llave-marcar-ranuras'));
        await sub(`Un <b>canal para la fresa</b>: con su tope, la punta entra justo la profundidad pedida${DEMO}`);
        for (const [k, x] of [['canal_fresa_mm', '1'], ['canal_fresa_largo_mm', '6'], ['canal_profundidad_mm', '0,5']]) await escribir(page.locator(`#llave-${k}`), x);
        await escribir(page.locator('#llave-fuente-canal'), 'valores de banco de prueba, NO clínicos');
        await clicEn(page.locator('#llave-marcar-canales'));
        await clic(await pantallaDe([7.2, -4.97, 33.62]));
        await espera(600);
        await clicEn(page.locator('#llave-marcar-canales'));
        await sub('<b>Armar la llave</b>');
        await clicEn(page.locator('#llave-armar'));
        await aguardar(page.locator('#llave-medidas').waitFor({ timeout: 900000 }));
        await vista([0.1, -0.35, 1], 48, [0, 1, 0], [5, -6, 27]);
        await sub('La llave apoya en los vecinos; en la <b>ranura</b> se ve el perfil final<small>con la llave puesta, el hueco hasta el diente tallado es la reducción</small>');
        await espera(3200);
        await sub('Y el programa <b>mide</b>: la reducción en cada ranura (la de la carilla, 0,5 mm) y el tope de cada canal<small>hacia el margen baja a cero: ahí termina la preparación</small>');
        await señalar(page.locator('#llave-medidas'), 4200);
        await girarVista(); await espera(1500);
    });
}

await navegador.close();
console.log('listo');
