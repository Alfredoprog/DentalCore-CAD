import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { Plugin, ViteDevServer } from 'vite';
import type { IncomingMessage, ServerResponse } from 'node:http';

/**
 * EL MOTOR, ARRANCADO POR VITE MIENTRAS SE DESARROLLA.
 *
 * ═══ POR QUÉ ACÁ ADENTRO Y NO UN SERVIDOR APARTE ═══
 *
 * Porque el transporte de producción NO es HTTP. La ventana de Tauri arranca
 * `Motor/servidor.py` como proceso hijo y le habla por las tuberías: ningún puerto abierto en
 * la máquina de un consultorio. En desarrollo el navegador no puede hablarle a un proceso, así
 * que hace falta un intermediario — y el que ya está abierto es Vite.
 *
 * O sea que **el protocolo es el mismo en los dos lados**: línea JSON adentro, línea JSON
 * afuera. Lo que cambia es quién sostiene la tubería. El día que exista `Desktop/`, este
 * archivo desaparece y no se toca ni una línea del Motor ni del cliente.
 *
 * ═══ NO SE LE PONE `host: true` AL SERVIDOR DE VITE ═══
 *
 * Vite escucha en localhost por defecto y así tiene que quedarse: `/motor` abre archivos por
 * ruta absoluta y ejecuta geometría, o sea que exponerlo a la red local es dar un lector de
 * archivos arbitrario a cualquiera en el mismo wifi. Es de desarrollo y se queda en la máquina.
 *
 * ═══ NO HAY TIEMPO LÍMITE, A PROPÓSITO ═══
 *
 * Voxelizar una corona a 0,05 mm son minutos. Un tiempo límite cortaría el trabajo bueno y
 * dejaría al proceso calculando algo que ya nadie espera. Lo que sí se detecta es que el
 * proceso se MUERA —quedarse sin memoria lo mata desde afuera y no hay excepción que atajar—,
 * y ahí toda petición pendiente se rechaza con las últimas líneas de stderr, que es donde está
 * la razón.
 */

interface Pendiente {
    ok: (r: unknown) => void;
    fallo: (e: Error) => void;
}

class Puente {
    private proc: ChildProcessWithoutNullStreams | null = null;
    private pendientes = new Map<number, Pendiente>();
    private resto = '';
    private ultimoError: string[] = [];
    private n = 0;
    readonly salida = fs.mkdtempSync(path.join(os.tmpdir(), 'dentalcore-cad-'));

    constructor(private readonly raiz: string) {}

    private arrancar(): ChildProcessWithoutNullStreams {
        if (this.proc) return this.proc;
        // El entorno propio del CAD, el mismo que corre las pruebas. No se cae a `python3` del
        // sistema si falta: `potpourri3d` —la geodésica del margen— no está ahí, y el fallo
        // aparecería recién en el paso del margen, con un ImportError sin contexto.
        const py = path.join(this.raiz, '.venv', 'bin', 'python');
        if (!fs.existsSync(py)) {
            throw new Error(
                `falta el entorno del Motor en ${py} — python3 -m venv --system-site-packages `
                + `.venv && .venv/bin/pip install -r requisitos.txt`);
        }
        const p = spawn(py, ['Motor/servidor.py', '--salida', this.salida], {
            cwd: this.raiz, stdio: ['pipe', 'pipe', 'pipe'],
        });
        p.stdout.setEncoding('utf8');
        p.stdout.on('data', (t: string) => this.recibir(t));
        p.stderr.setEncoding('utf8');
        p.stderr.on('data', (t: string) => {
            // Se reenvía a la terminal Y se guarda: cuando el proceso muere, el motivo está
            // en las últimas líneas y es lo único que se puede contar del otro lado.
            process.stderr.write(t.replace(/^/gm, '  motor │ '));
            this.ultimoError = [...this.ultimoError, ...t.split('\n')].slice(-40);
        });
        p.on('exit', (cod, sig) => {
            const causa = sig === 'SIGKILL'
                ? 'lo mató el sistema, casi seguro por memoria'
                : `terminó con código ${cod}`;
            const e = new Error(`el Motor ${causa}.\n${this.ultimoError.join('\n')}`);
            for (const q of this.pendientes.values()) q.fallo(e);
            this.pendientes.clear();
            this.proc = null;
        });
        this.proc = p;
        return p;
    }

    private recibir(texto: string): void {
        this.resto += texto;
        let corte: number;
        while ((corte = this.resto.indexOf('\n')) >= 0) {
            const linea = this.resto.slice(0, corte);
            this.resto = this.resto.slice(corte + 1);
            if (!linea.trim()) continue;
            const r = JSON.parse(linea) as { id: number };
            const q = this.pendientes.get(r.id);
            this.pendientes.delete(r.id);
            q?.ok(r);
        }
    }

    pedir(op: string, args: unknown): Promise<unknown> {
        const p = this.arrancar();
        const id = ++this.n;
        return new Promise((ok, fallo) => {
            this.pendientes.set(id, { ok, fallo });
            p.stdin.write(`${JSON.stringify({ id, op, args })}\n`);
        });
    }

    /** Mata el proceso; el siguiente pedido levanta uno nuevo. */
    reiniciar(): void {
        this.proc?.stdin.end();
        this.proc?.kill();
        this.proc = null;
        this.resto = '';
    }

    cerrar(): void {
        this.reiniciar();
        fs.rmSync(this.salida, { recursive: true, force: true });
    }
}

// SÓLO LA PANTALLA DEL CAD LE HABLA AL MOTOR (15/12). Escuchar en localhost no alcanza: cualquier página abierta en el
// mismo navegador puede mandar un POST «simple» a http://localhost:5281/motor (sin preflight de CORS) y el Motor abre,
// exporta o escribe lo que le pidan; la página no lee la respuesta, pero el efecto ya ocurrió. El navegador marca
// cada pedido con `Sec-Fetch-Site` y, en un POST, con `Origin`: se acepta sólo lo que viene de esta misma página.
// Sin esas cabeceras (curl, las pruebas) se acepta: no es un navegador y el puerto sigue siendo sólo local.
function deOtroSitio(req: IncomingMessage): boolean {
    const sitio = req.headers['sec-fetch-site'];
    if (sitio && sitio !== 'same-origin' && sitio !== 'none') return true;
    const origen = req.headers.origin;
    return !!origen && origen !== `http://${req.headers.host}`;
}

function rechazar(res: ServerResponse) {
    res.statusCode = 403;
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify({ ok: false, error: 'pedido de otra página: el Motor sólo atiende a la pantalla del CAD' }));
}


// ══ EL PUENTE DEL CHAT ══════════════════════════════════════════════════════════════════════
//
// El conector del asistente (`Integraciones/mcp/`) le habla al MISMO Motor que la pantalla, así lo que se pide en el
// chat aparece en la ventana. Lo encuentra en `puente.json`, en la carpeta de datos de la app (la misma que usa la app
// de escritorio, que escribe el suyo): la dirección y una clave al azar que cambia en cada arranque. Sólo el usuario
// puede leer ese archivo; sin la clave, el Motor no atiende. Y un pedido con `Origin` es de una página, no del
// conector: se rechaza aunque traiga la clave.
export function carpetaDeDatos(): string {
    const id = 'app.dentalcore.cad';
    if (process.platform === 'darwin') return path.join(os.homedir(), 'Library', 'Application Support', id);
    if (process.platform === 'win32') return path.join(process.env.APPDATA ?? path.join(os.homedir(), 'AppData', 'Roaming'), id);
    return path.join(process.env.XDG_DATA_HOME ?? path.join(os.homedir(), '.local', 'share'), id);
}

function escribirPuente(base: string, clave: string): string {
    const carpeta = carpetaDeDatos();
    fs.mkdirSync(carpeta, { recursive: true });
    const archivo = path.join(carpeta, 'puente.json');
    fs.writeFileSync(archivo, JSON.stringify({ base, clave, origen: 'desarrollo', pid: process.pid }), { mode: 0o600 });
    fs.chmodSync(archivo, 0o600);
    return archivo;
}

function claveValida(req: IncomingMessage, clave: string): boolean {
    const dada = Buffer.from(String(req.headers.authorization ?? '').replace(/^Bearer /, ''));
    const esperada = Buffer.from(clave);
    return !req.headers.origin && dada.length === esperada.length && crypto.timingSafeEqual(dada, esperada);
}

export function motor(raiz: string): Plugin {
    const puente = new Puente(raiz);
    return {
        name: 'dentalcore-motor',
        configureServer(server: ViteDevServer) {
            server.httpServer?.on('close', () => puente.cerrar());

            // EDITAR EL MOTOR TIENE QUE LLEGAR A LA PANTALLA. El Motor es un proceso largo y
            // Vite sólo mira el front, así que agregar una operación y recargar el navegador
            // daba «no es una operación de este Motor» sin ninguna pista de por qué: el
            // proceso viejo seguía vivo con el código viejo.
            //
            // Se lo mata y el próximo pedido levanta uno nuevo. **Las mallas cargadas se
            // pierden**, y está bien que se pierdan: el paso siguiente dice «no está cargada,
            // se carga con abrir_malla», que es exactamente lo que hay que hacer.
            const motorDir = path.join(raiz, 'Motor');
            server.watcher.add(motorDir);
            server.watcher.on('change', (f) => {
                if (!f.startsWith(motorDir) || !f.endsWith('.py')) return;
                process.stderr.write(`  motor │ cambió ${path.basename(f)}, reiniciando\n`);
                puente.reiniciar();
            });

            server.middlewares.use('/motor/archivos', (req, res, siguiente) => {
                if (deOtroSitio(req)) return rechazar(res);
                // Lo que el Motor escribió: los `.drc` que el lienzo va a mostrar. Se sirve
                // sólo el nombre del archivo, sin subcarpetas, para que un `../` no salga del
                // directorio de salida.
                const nombre = path.basename(decodeURIComponent(req.url ?? ''));
                const f = path.join(puente.salida, nombre);
                if (!nombre || !fs.existsSync(f)) return siguiente();
                res.setHeader('Content-Type', 'application/octet-stream');
                fs.createReadStream(f).pipe(res);
            });

            // SUBIR ARCHIVOS DEL CASO (08/12). Alfredo: «¿en qué cabeza cabe que tenga que escribir la ruta?». El
            // navegador no da rutas de archivos, da sus bytes: se escriben en una carpeta del caso dentro de la salida y
            // `catalogar` lee esa carpeta. En la ventana de Tauri lo mismo lo hará el diálogo nativo, que sí da rutas.
            //   POST /motor/subir?caso=<id>&nombre=<archivo>   cuerpo = los bytes   → { carpeta }
            // Sólo el nombre del archivo (sin subcarpetas) y un id de caso alfanumérico: nada sale de la salida.
            server.middlewares.use('/motor/subir', (req, res) => {
                if (deOtroSitio(req)) return rechazar(res);
                const q = new URL(req.url ?? '', 'http://x').searchParams;
                const caso = q.get('caso') ?? '';
                const nombre = path.basename(q.get('nombre') ?? '');
                res.setHeader('Content-Type', 'application/json');
                if (req.method !== 'POST' || !/^[A-Za-z0-9_-]{1,64}$/.test(caso) || !nombre || nombre.startsWith('.')) {
                    res.end(JSON.stringify({ ok: false, error: 'subida inválida: falta el caso o el nombre del archivo' }));
                    return;
                }
                const carpeta = path.join(puente.salida, 'casos', caso);
                fs.mkdirSync(carpeta, { recursive: true });
                const destino = fs.createWriteStream(path.join(carpeta, nombre));
                req.pipe(destino);
                destino.on('finish', () => res.end(JSON.stringify({ ok: true, resultado: { carpeta } })));
                destino.on('error', (e) => res.end(JSON.stringify({ ok: false, error: e.message })));
            });

            // El chat: `POST /motor/chat` con la clave de `puente.json`. Pasa al Motor igual que un pedido de la pantalla,
            // y la pantalla se entera (op, argumentos y respuesta) para mostrarlo.
            const clave = crypto.randomBytes(32).toString('hex');
            let archivoPuente: string | null = null;
            server.httpServer?.once('listening', () => {
                const dir = server.httpServer?.address();
                const puerto = typeof dir === 'object' && dir ? dir.port : 5281;
                archivoPuente = escribirPuente(`http://localhost:${puerto}`, clave);
            });
            server.httpServer?.on('close', () => {
                // sólo se borra si sigue siendo el nuestro: la app de escritorio pudo haber escrito el suyo después
                try {
                    if (archivoPuente && JSON.parse(fs.readFileSync(archivoPuente, 'utf8')).clave === clave) fs.rmSync(archivoPuente);
                } catch { /* ya no está */ }
            });
            server.middlewares.use('/motor/chat', (req, res) => {
                res.setHeader('Content-Type', 'application/json');
                if (req.method !== 'POST' || !claveValida(req, clave)) {
                    res.statusCode = 403;
                    res.end(JSON.stringify({ ok: false, error: 'el puente del chat pide la clave de puente.json' }));
                    return;
                }
                const trozos: Buffer[] = [];
                req.on('data', (c: Buffer) => trozos.push(c));
                req.on('end', async () => {
                    let pedido: { op?: string; args?: Record<string, unknown> };
                    try { pedido = JSON.parse(Buffer.concat(trozos).toString() || '{}'); } catch (e) {
                        res.end(JSON.stringify({ ok: false, error: `pedido ilegible: ${(e as Error).message}` }));
                        return;
                    }
                    const { op, args = {} } = pedido;
                    let r: unknown;
                    try { r = await puente.pedir(String(op), args); } catch (e) { r = { ok: false, error: (e as Error).message }; }
                    server.ws.send({ type: 'custom', event: 'dentalcore:chat', data: { op, args, respuesta: r } });
                    res.end(JSON.stringify(r));
                });
            });

            server.middlewares.use('/motor', (req, res) => {
                if (deOtroSitio(req)) return rechazar(res);
                const trozos: Buffer[] = [];
                req.on('data', (c: Buffer) => trozos.push(c));
                req.on('end', async () => {
                    const { op, args } = JSON.parse(Buffer.concat(trozos).toString() || '{}');
                    res.setHeader('Content-Type', 'application/json');
                    try {
                        res.end(JSON.stringify(await puente.pedir(op, args)));
                    } catch (e) {
                        // 200 y no 500: el fallo del Motor ya viaja con su texto adentro, y un
                        // código de error haría que el cliente lo tape con «Internal Error».
                        res.end(JSON.stringify({ ok: false, error: (e as Error).message }));
                    }
                });
            });
        },
    };
}
