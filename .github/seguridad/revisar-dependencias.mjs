// LAS DEPENDENCIAS, REVISADAS ANTES DE INSTALAR NADA. Corre con node, sin paquetes:
//
//     node .github/seguridad/revisar-dependencias.mjs
//
// Casi todo el malware de npm entra por un script que corre al instalar (`preinstall`/`postinstall`). El CAD instala
// con esos scripts apagados (`Frontend/.npmrc`), y además acá se frena el cambio que intente colar uno:
//   · npm: todo del registro oficial por https, con suma sha512, y ningún paquete nuevo con script de instalación;
//   · package.json: sólo versiones del registro (ni git, ni url, ni archivo local);
//   · Cargo.lock: sólo crates.io (ni git ni otro registro);
//   · requisitos.txt: todo con versión exacta y sin índices ni urls de otro lado.
import fs from 'node:fs';

const fallas = [];
const falla = (donde, que) => fallas.push(`${donde}: ${que}`);

// Los únicos con script de instalación, revisados a mano (15/12/2026). Los dos funcionan con el script apagado:
// esbuild trae su binario en un paquete opcional (@esbuild/<plataforma>) y fsevents trae su .node ya compilado.
const CON_SCRIPT_REVISADOS = new Set(['esbuild', 'fsevents']);

const lock = JSON.parse(fs.readFileSync('Frontend/package-lock.json', 'utf8'));
if (lock.lockfileVersion < 2) falla('package-lock.json', `lockfileVersion ${lock.lockfileVersion}: hace falta 2 o más`);
for (const [ruta, p] of Object.entries(lock.packages ?? {})) {
    if (!ruta) continue;
    const nombre = ruta.slice(ruta.lastIndexOf('node_modules/') + 'node_modules/'.length);
    if (p.link) { falla('package-lock.json', `${nombre} es un enlace local`); continue; }
    if (!p.resolved?.startsWith('https://registry.npmjs.org/')) falla('package-lock.json', `${nombre} viene de ${p.resolved ?? '(ningún lado)'}`);
    if (!p.integrity?.startsWith('sha512-')) falla('package-lock.json', `${nombre} sin suma sha512`);
    if (p.hasInstallScript && !CON_SCRIPT_REVISADOS.has(nombre)) {
        falla('package-lock.json', `${nombre}@${p.version} corre un script al instalarse. Revisar qué hace antes de sumarlo a CON_SCRIPT_REVISADOS`);
    }
}

const pkg = JSON.parse(fs.readFileSync('Frontend/package.json', 'utf8'));
for (const grupo of ['dependencies', 'devDependencies', 'optionalDependencies', 'peerDependencies']) {
    for (const [n, v] of Object.entries(pkg[grupo] ?? {})) {
        if (!/^[\^~]?\d+\.\d+\.\d+([-+][\w.]+)?$/.test(v)) falla('package.json', `${n}: «${v}» no es una versión del registro`);
    }
}

for (const f of ['Geometria/Cargo.lock', 'Desktop/src-tauri/Cargo.lock', 'Integraciones/solidos/Cargo.lock']) {
    if (!fs.existsSync(f)) continue;
    for (const m of fs.readFileSync(f, 'utf8').matchAll(/name = "([^"]+)"\nversion = "([^"]+)"\nsource = "([^"]+)"/g)) {
        if (m[3] !== 'registry+https://github.com/rust-lang/crates.io-index') falla(f, `${m[1]} ${m[2]} viene de ${m[3]}`);
    }
}

for (const [i, linea] of fs.readFileSync('requisitos.txt', 'utf8').split('\n').entries()) {
    const l = linea.split('#')[0].trim();
    if (!l) continue;
    if (!/^[A-Za-z0-9._-]+==[A-Za-z0-9.]+$/.test(l)) falla(`requisitos.txt:${i + 1}`, `«${l}» no es «paquete==versión»`);
}

if (fallas.length) {
    console.error(`DEPENDENCIAS: ${fallas.length} problema(s)\n  ` + fallas.join('\n  '));
    process.exit(1);
}
console.log(`dependencias OK: ${Object.keys(lock.packages).length - 1} paquetes npm del registro oficial con su suma, crates sólo de crates.io, requisitos exactos`);
