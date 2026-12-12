/**
 * GRABA LOS VIDEOS DE LAS GUÍAS DE «TRABAJOS» (férula, barra, encerado, disco) con la app de verdad: un Chrome sin
 * ventana recorre la pantalla con cursor visible y subtítulos, y corta un mp4 por lección.
 *
 *   PLAYWRIGHT=<node_modules/playwright> [SOLO=<clip>] [DEPURAR=<carpeta>] \
 *     node scripts/grabar_trabajos.mjs <ferula|barra|encerado|disco> <archivo.stl> [más archivos…]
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
let cuadros = [], n = 0;
cdp.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
    const f = path.join(tmp, `c${String(n++).padStart(6, '0')}.jpg`);
    fs.writeFileSync(f, Buffer.from(data, 'base64'));
    cuadros.push({ f, t: metadata.timestamp });
    cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
});

let grabar = true;
const espera = (ms) => page.waitForTimeout(grabar ? ms : Math.min(ms, 150));
const sub = (html) => page.evaluate((h) => window.__subtitulo(h), html);

/** Un clip: toda la ventana (panel + lienzo), a mp4. Con SOLO, los demás se hacen igual pero sin grabar. */
async function clip(nombre, cuerpo) {
    grabar = !SOLO || SOLO === nombre;
    if (grabar) { cuadros = []; await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: W, maxHeight: H }); }
    await espera(300);
    try {
        await cuerpo();
    } catch (e) {
        console.error(`${nombre}: ${e.message.split('\n')[0]}`);
        if (DEPURAR) { fs.mkdirSync(DEPURAR, { recursive: true }); await page.screenshot({ path: path.join(DEPURAR, `${nombre}-FALLA.png`) }); }
        await navegador.close(); process.exit(1);
    }
    await sub('');
    if (!grabar) { console.log(`${nombre}: hecho sin grabar`); return; }
    await espera(400);
    await cdp.send('Page.stopScreencast');
    const fin = Date.now() / 1000;
    const lista = cuadros.map((c, i) => `file '${c.f}'\nduration ${((cuadros[i + 1]?.t ?? fin) - c.t).toFixed(4)}`).join('\n')
        + `\nfile '${cuadros.at(-1).f}'\n`;
    fs.writeFileSync(path.join(tmp, 'lista.txt'), lista);
    fs.mkdirSync(salida, { recursive: true });
    const destino = path.join(salida, `${nombre}.mp4`);
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(tmp, 'lista.txt'),
        '-vf', 'scale=1200:-2,fps=30', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '27', '-preset', 'slow',
        '-movflags', '+faststart', '-an', destino]);
    for (const c of cuadros) fs.rmSync(c.f);
    console.log(`${nombre}: ${(fs.statSync(destino).size / 1024).toFixed(0)} KB, ${(fin - cuadros[0].t).toFixed(1)} s`);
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
    w.orbita.update();
}, [dir, dist, up, off]);
const conMalla = () => page.waitForFunction(() => !!window.__lienzoCAD?.current?.malla, null, { timeout: 180000 });
/** Puntos de pantalla elegidos sobre una captura con la vista de `vista(...)` (la cámara queda siempre igual). */
const P = JSON.parse(process.env.PUNTOS ?? '{}');

await page.goto(trabajo === 'inicio' ? 'http://localhost:5281/' : `http://localhost:5281/?pantalla=${trabajo}`);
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
}

if (trabajo === 'encerado') {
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

if (trabajo === 'barra') {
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
        for (const [id, t] of [['ferula', 'la <b>férula</b>'], ['barra', 'la <b>barra sobre implantes</b>'], ['encerado', 'el <b>encerado diagnóstico</b>'], ['disco', 'el <b>disco de fresado</b>']]) {
            await sub(`Acá está ${t}: cada uno tiene su pantalla y su guía`);
            await señalar(page.locator(`#trabajo-${id}`), 1700);
        }
        await page.keyboard.press('Escape'); await page.mouse.click(700, 600); await espera(600);
        await sub('En cada pantalla, <b>Guía</b> abre las lecciones con sus videos<small>y el tour te muestra dónde está cada cosa</small>');
        await señalar(page.getByRole('button', { name: /Guía/ }).first(), 2600);
    });
}

await navegador.close();
console.log('listo');
